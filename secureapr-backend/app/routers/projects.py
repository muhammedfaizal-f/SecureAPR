import ast
import hashlib
import io
import re
import zipfile
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..models import ApprovalRecord, Bug, Project, ProjectFile, RepairAttempt, TestRun, User
from ..schemas import (ApprovalIn, BugOut, ProjectDetailOut, ProjectFileOut, ProjectOut,
                       RepairOut, ScanOut, TestRunOut)
from ..security import get_current_user
from ..services.analysis import analyze_bugs
from ..services.decision import apply_decision, refresh_project_status
from ..services.llm import llm_configured
from ..services.logs import log_event
from ..services.ratelimit import limit_user
from ..services.repair import make_work_copy, propose_patch
from ..services.sandbox import SandboxError, docker_status
from ..services.scanner import scan_project
from ..services.storage import delete_project_files, project_dir, read_limited, save_upload
from ..services.testing import run_pytest

router = APIRouter(prefix="/projects", tags=["projects"])


def to_out(p: Project) -> ProjectOut:
    out = ProjectOut.model_validate(p)
    out.file_count = len(p.files)
    out.bug_count = len(p.bugs)
    return out


def get_owned(db: Session, project_id: int, user: User) -> Project:
    p = db.get(Project, project_id)
    if not p or p.user_id != user.id:
        raise HTTPException(404, "Project not found")
    return p


# ---------------------------------------------------------------- projects
@router.get("", response_model=list[ProjectOut])
def list_projects(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.scalars(select(Project).where(Project.user_id == user.id)
                      .order_by(Project.created_at.desc())).all()
    return [to_out(p) for p in rows]


@router.post("", response_model=ProjectDetailOut, status_code=201,
             dependencies=[Depends(limit_user("upload", 20, 3600))])
async def create_project(
    name: str = Form(..., min_length=2, max_length=150),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    project = Project(user_id=user.id, project_name=name.strip())
    db.add(project)
    db.flush()  # get project.id
    try:
        info = await save_upload(file, user.id, project.id)
        db.add(ProjectFile(project_id=project.id, **info))
        db.commit()
        db.refresh(project)
    except Exception:
        db.rollback()
        delete_project_files(user.id, project.id)
        raise
    out = ProjectDetailOut.model_validate(project)
    out.file_count = len(project.files)
    out.bug_count = len(project.bugs)
    return out


@router.get("/{project_id}", response_model=ProjectDetailOut)
def get_project(project_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    p = get_owned(db, project_id, user)
    out = ProjectDetailOut.model_validate(p)
    out.file_count = len(p.files)
    out.bug_count = len(p.bugs)
    return out


@router.delete("/{project_id}", status_code=204)
def delete_project(project_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    p = get_owned(db, project_id, user)
    db.delete(p)
    db.commit()
    delete_project_files(user.id, project_id)
    return None


# ---------------------------------------------------------------- 1. scan
@router.post("/{project_id}/scan", response_model=ScanOut,
             dependencies=[Depends(limit_user("scan", 30, 3600))])
def scan(project_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    p = get_owned(db, project_id, user)
    src = project_dir(user.id, p.id) / "src"
    if not src.exists():
        raise HTTPException(404, "Project files not found")

    p.status = "Scanning"
    db.commit()
    try:
        issues, warnings = scan_project(src)
    except Exception:
        p.status = "Failed"
        db.commit()
        raise HTTPException(500, "Scan failed")

    db.execute(delete(Bug).where(Bug.project_id == p.id))   # re-scan replaces old results
    db.add_all([Bug(project_id=p.id, **i) for i in issues])
    log_event(db, p.id, "Code Scanner", f"Scanned project: {len(issues)} issue(s) found")
    p.status = "Scanned" if issues else "Clean"
    db.commit()

    bugs = db.scalars(select(Bug).where(Bug.project_id == p.id).order_by(Bug.id)).all()
    return ScanOut(status=p.status, bug_count=len(bugs), warnings=warnings,
                   bugs=[BugOut.model_validate(b) for b in bugs])


@router.get("/{project_id}/bugs", response_model=list[BugOut])
def list_bugs(project_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    p = get_owned(db, project_id, user)
    return db.scalars(select(Bug).where(Bug.project_id == p.id).order_by(Bug.id)).all()


# ---------------------------------------------------------------- 2. analyze
@router.post("/{project_id}/analyze", response_model=ScanOut,
             dependencies=[Depends(limit_user("analyze", 20, 3600))])
def analyze(project_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    p = get_owned(db, project_id, user)
    bugs = db.scalars(select(Bug).where(Bug.project_id == p.id).order_by(Bug.id)).all()
    if not bugs:
        raise HTTPException(400, "No issues to analyze. Run a scan first.")

    warnings = analyze_bugs(db, list(bugs), project_dir(user.id, p.id) / "src")
    log_event(db, p.id, "Bug Analysis", f"Explained {len(bugs)} issue(s)")
    p.status = "Analyzed"
    db.commit()
    return ScanOut(status=p.status, bug_count=len(bugs), warnings=warnings,
                   bugs=[BugOut.model_validate(b) for b in bugs])


# ---------------------------------------------------------------- 3. repair
@router.post("/{project_id}/repair", response_model=list[RepairOut],
             dependencies=[Depends(limit_user("repair", 15, 3600))])
def repair(project_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    p = get_owned(db, project_id, user)
    if not llm_configured():
        raise HTTPException(400, "No AI provider configured. Set the LLM_* values in .env and restart the backend")
    bugs = db.scalars(select(Bug).where(Bug.project_id == p.id).order_by(Bug.id)).all()
    if not bugs:
        raise HTTPException(400, "No issues to repair. Run a scan first.")

    base = project_dir(user.id, p.id)
    src = (base / "src").resolve()
    by_file: dict[str, list[Bug]] = {}
    for b in bugs:
        by_file.setdefault(b.file_name, []).append(b)

    created = []
    for file_name, items in by_file.items():
        last = db.scalar(select(RepairAttempt).where(
            RepairAttempt.project_id == p.id, RepairAttempt.file_name == file_name
        ).order_by(RepairAttempt.id.desc()).limit(1))
        # a file that already passed is done, unless the reviewer rejected that patch
        if last and last.decision == "pass" and last.approval != "rejected":
            continue
        used = db.scalar(select(func.count()).select_from(RepairAttempt).where(
            RepairAttempt.project_id == p.id, RepairAttempt.file_name == file_name)) or 0
        if used >= settings.MAX_REPAIR_ATTEMPTS:
            continue
        path = (src / file_name).resolve()
        if src not in path.parents or not path.is_file():
            continue

        # Retry with feedback: previous patch, why it failed, reviewer comment and the failing test log
        feedback = None
        if last and (last.decision == "retry" or last.approval == "rejected"):
            run_ = db.scalar(select(TestRun).where(TestRun.repair_attempt_id == last.id,
                                                   TestRun.kind == "patched"))
            feedback = {
                "patch": (last.patch_text or "")[:4000],
                "reason": last.decision_reason or "",
                "comment": last.approval_comment or "",
                "log": run_.log[-4000:] if run_ else "",
            }

        code = path.read_text(encoding="utf-8", errors="replace")
        payload = [{"line": b.line_number, "category": b.category, "description": b.description,
                    "rule": b.rule, "explanation": b.explanation} for b in items]
        try:
            r = propose_patch(file_name, code, payload, feedback)
        except Exception as e:
            r = {"status": "Error", "note": f"AI request failed: {str(e)[:250]}", "summary": "", "patched": code, "patch": ""}

        a = RepairAttempt(project_id=p.id, file_name=file_name, attempt_number=used + 1,
                          status=r["status"], summary=r["summary"], note=r["note"],
                          original_code=code, patched_code=r["patched"], patch_text=r["patch"],
                          model=settings.LLM_MODEL)
        db.add(a)
        db.flush()
        if r["status"] == "Proposed":
            a.work_dir = str(make_work_copy(src, base / "work" / str(a.id), file_name, r["patched"]))
        created.append(a)
        log_event(db, p.id, "Code Repair", f"{file_name} attempt {a.attempt_number}: {a.status}",
                  "done" if a.status == "Proposed" else "warning")
        if r["status"] != "Proposed":
            apply_decision(db, p, a)

    if not created:
        raise HTTPException(400, f"Nothing to repair (files already passed or max {settings.MAX_REPAIR_ATTEMPTS} attempts reached)")
    p.status = refresh_project_status(db, p)
    db.commit()
    return created


@router.get("/{project_id}/attempts", response_model=list[RepairOut])
def list_attempts(project_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    p = get_owned(db, project_id, user)
    return db.scalars(select(RepairAttempt).where(RepairAttempt.project_id == p.id)
                      .order_by(RepairAttempt.id.desc())).all()


# ---------------------------------------------------------------- 4. tests
@router.post("/{project_id}/tests", response_model=ProjectFileOut, status_code=201,
             dependencies=[Depends(limit_user("upload", 20, 3600))])
async def upload_tests(
    project_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    p = get_owned(db, project_id, user)
    name = Path(file.filename or "").name
    if not re.fullmatch(r"(test_\w+|\w+_test)\.py", name):
        raise HTTPException(400, "Test file must be named test_*.py or *_test.py")
    data = await read_limited(file)
    try:
        ast.parse(data.decode("utf-8"))
    except (SyntaxError, UnicodeDecodeError):
        raise HTTPException(400, "Test file is not valid Python")

    src = project_dir(user.id, p.id) / "src"
    if not src.exists():
        raise HTTPException(404, "Project files not found")
    (src / name).write_bytes(data)

    pf = ProjectFile(project_id=p.id, stored_path=str(src / name), original_filename=name,
                     size_bytes=len(data), checksum=hashlib.sha256(data).hexdigest())
    db.add(pf)
    db.commit()
    db.refresh(pf)
    return pf


@router.post("/{project_id}/attempts/{attempt_id}/test", response_model=list[TestRunOut],
             dependencies=[Depends(limit_user("test", 30, 3600))])
def test_attempt(project_id: int, attempt_id: int, db: Session = Depends(get_db),
                 user: User = Depends(get_current_user)):
    p = get_owned(db, project_id, user)
    a = db.get(RepairAttempt, attempt_id)
    if not a or a.project_id != p.id:
        raise HTTPException(404, "Attempt not found")
    if a.status != "Proposed":
        raise HTTPException(400, "Only proposed patches can be tested")
    s = docker_status()
    if not (s["docker_available"] and s["image_ready"]):
        raise HTTPException(503, s["detail"])

    base = project_dir(user.id, p.id)
    src = base / "src"
    # Rebuild the working copy so test files uploaded later are included
    work = make_work_copy(src, base / "work" / str(a.id), a.file_name, a.patched_code)
    a.work_dir = str(work)
    try:
        before = run_pytest(src)       # original code
        after = run_pytest(work)       # patched copy
    except SandboxError as e:
        raise HTTPException(500, str(e))

    db.execute(delete(TestRun).where(TestRun.repair_attempt_id == a.id))
    rows = [TestRun(project_id=p.id, repair_attempt_id=a.id, kind="baseline", **before),
            TestRun(project_id=p.id, repair_attempt_id=a.id, kind="patched", **after)]
    db.add_all(rows)
    log_event(db, p.id, "Automated Testing",
              f"{a.file_name} attempt {a.attempt_number}: before={before['outcome']}, after={after['outcome']}")
    db.flush()
    apply_decision(db, p, a)
    p.status = refresh_project_status(db, p)
    db.commit()
    for r in rows:
        db.refresh(r)
    return rows


@router.get("/{project_id}/test-results", response_model=list[TestRunOut])
def list_test_results(project_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    p = get_owned(db, project_id, user)
    return db.scalars(select(TestRun).where(TestRun.project_id == p.id).order_by(TestRun.id)).all()


# ---------------------------------------------------------------- 5. human approval
@router.post("/{project_id}/attempts/{attempt_id}/approval", response_model=RepairOut)
def decide_patch(project_id: int, attempt_id: int, data: ApprovalIn,
                 db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    p = get_owned(db, project_id, user)
    a = db.get(RepairAttempt, attempt_id)
    if not a or a.project_id != p.id:
        raise HTTPException(404, "Attempt not found")
    if a.decision != "pass":
        raise HTTPException(400, "Only patches that passed the tests can be approved or rejected")
    if a.approval:
        raise HTTPException(409, "Already decided")
    newest = db.scalar(select(func.max(RepairAttempt.id)).where(
        RepairAttempt.project_id == p.id, RepairAttempt.file_name == a.file_name))
    if newest != a.id:
        raise HTTPException(400, "A newer attempt exists for this file")

    if data.decision == "approved":
        out_dir = (project_dir(user.id, p.id) / "approved").resolve()
        target = (out_dir / a.file_name).resolve()
        if out_dir not in target.parents:
            raise HTTPException(400, "Unsafe path")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(a.patched_code.encode("utf-8"))   # exact bytes, no \n -> \r\n on Windows; src/ stays untouched

    a.approval = data.decision
    a.approval_comment = data.comment
    db.add(ApprovalRecord(repair_attempt_id=a.id, user_id=user.id,
                          decision=data.decision, comment=data.comment))
    log_event(db, p.id, "Human Review", f"{a.file_name} attempt {a.attempt_number}: {data.decision}")
    p.status = refresh_project_status(db, p)
    db.commit()
    db.refresh(a)
    return a


@router.get("/{project_id}/download")
def download_fixed(project_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    p = get_owned(db, project_id, user)
    base = project_dir(user.id, p.id)
    approved = base / "approved"
    overlay = ({f.relative_to(approved).as_posix(): f for f in approved.rglob("*") if f.is_file()}
               if approved.is_dir() else {})
    if not overlay:
        raise HTTPException(400, "No approved patches to download")

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for f in (base / "src").rglob("*"):
            if f.is_file():
                rel = f.relative_to(base / "src").as_posix()
                if rel not in overlay:
                    z.write(f, rel)
        for rel, f in overlay.items():
            z.write(f, rel)
    name = re.sub(r"[^\w.-]", "_", p.project_name) + "_fixed.zip"
    return Response(buf.getvalue(), media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})