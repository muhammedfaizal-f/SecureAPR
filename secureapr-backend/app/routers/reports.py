import re
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import AgentLog, Bug, Project, RepairAttempt, TestRun, User
from ..schemas import ReportRow
from ..security import get_current_user
from ..services.report import build_report

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("", response_model=list[ReportRow])
def list_reports(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    projects = db.scalars(select(Project).where(Project.user_id == user.id)
                          .order_by(Project.created_at.desc())).all()
    rows = []
    for p in projects:
        atts = sorted(p.attempts, key=lambda a: a.id)
        latest = {a.file_name: a for a in atts}
        rows.append(ReportRow(
            id=p.id, project_name=p.project_name, status=p.status, created_at=p.created_at,
            bug_count=len(p.bugs), attempts=len(atts),
            approved=sum(1 for a in latest.values() if a.approval == "approved"),
            last_decision=atts[-1].decision if atts else None,
        ))
    return rows


@router.get("/stats")
def stats(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    pids = list(db.scalars(select(Project.id).where(Project.user_id == user.id)))
    cats = dict(db.execute(select(Bug.category, func.count()).where(Bug.project_id.in_(pids))
                           .group_by(Bug.category)).all())
    sevs = dict(db.execute(select(Bug.severity, func.count()).where(Bug.project_id.in_(pids))
                           .group_by(Bug.severity)).all())
    attempts = db.scalars(select(RepairAttempt).where(RepairAttempt.project_id.in_(pids))).all()
    patched = db.scalars(select(TestRun).where(TestRun.project_id.in_(pids), TestRun.kind == "patched")).all()

    tested_ids = {r.repair_attempt_id for r in patched}
    tested = [a for a in attempts if a.id in tested_ids]
    passed = [a for a in tested if a.decision == "pass"]

    first_pass = {}
    for a in sorted(attempts, key=lambda x: x.id):
        if a.decision == "pass":
            first_pass.setdefault((a.project_id, a.file_name), a.attempt_number)
    retries = [n - 1 for n in first_pass.values()]

    def avg(xs):
        return round(sum(xs) / len(xs), 2) if xs else None

    return {
        "projects": len(pids),
        "issues_total": sum(cats.values()),
        "issues_by_category": cats,
        "issues_by_severity": sevs,
        "attempts_total": len(attempts),
        "patches_tested": len(tested),
        "patches_passed": len(passed),
        # pass rate against the AVAILABLE tests only, not a universal repair success rate
        "patch_pass_rate": round(100 * len(passed) / len(tested), 1) if tested else None,
        "patches_approved": sum(1 for a in attempts if a.approval == "approved"),
        "patches_rejected": sum(1 for a in attempts if a.approval == "rejected"),
        "avg_retries_before_pass": avg(retries),
        "avg_test_seconds": avg([r.duration_s for r in patched]),
        "avg_tests_per_run": avg([r.total_tests for r in patched]),
    }


@router.get("/{project_id}/download")
def download_report(project_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    p = db.get(Project, project_id)
    if not p or p.user_id != user.id:
        raise HTTPException(404, "Project not found")
    bugs = db.scalars(select(Bug).where(Bug.project_id == p.id).order_by(Bug.id)).all()
    attempts = db.scalars(select(RepairAttempt).where(RepairAttempt.project_id == p.id)
                          .order_by(RepairAttempt.id)).all()
    runs = db.scalars(select(TestRun).where(TestRun.project_id == p.id)).all()
    logs = db.scalars(select(AgentLog).where(AgentLog.project_id == p.id).order_by(AgentLog.id)).all()

    md = build_report(p, user, bugs, attempts, runs, logs)
    name = re.sub(r"[^\w.-]", "_", p.project_name) + "_report.md"
    return Response(md, media_type="text/markdown; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})