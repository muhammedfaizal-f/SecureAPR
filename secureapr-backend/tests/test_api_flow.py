"""End-to-end API tests. The AI call and Docker are replaced by fakes, everything else is real:
FastAPI routes, database, scanner (real Pylint + AST), decision logic, approval, reports, ZIP download."""
import io
import itertools
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from app.routers import projects as projects_router
from app.services import repair as repair_mod

BUGGY = "def total(items):\n    return sum(itms)\n"
FIXED = "def total(items):\n    return sum(items)\n"
TESTS = "from calc import total\n\n\ndef test_total():\n    assert total([1, 2, 3]) == 6\n"

_counter = itertools.count(1)


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setattr(settings, "RATE_LIMITS_ENABLED", False)
    with TestClient(app) as c:
        yield c


def make_user(client):
    n = next(_counter)
    email = f"user{n}@secureapr.dev"
    r = client.post("/api/auth/register", json={"name": "Test User", "email": email, "password": "password123"})
    assert r.status_code == 201, r.text
    r = client.post("/api/auth/login", json={"email": email, "password": "password123"})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


def make_zip(files: dict) -> io.BytesIO:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)
    buf.seek(0)
    return buf


def upload(client, headers, name="demo", files=None):
    z = make_zip(files or {"calc.py": BUGGY, "test_calc.py": TESTS})
    r = client.post("/api/projects", headers=headers, data={"name": name},
                    files={"file": ("demo.zip", z, "application/zip")})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def fake_run(passed: bool, total=1):
    return {"outcome": "passed" if passed else "failed", "total_tests": total,
            "passed_tests": total if passed else 0, "failed_tests": 0 if passed else total,
            "error_tests": 0, "exit_code": 0 if passed else 1, "duration_s": 0.1, "timed_out": False,
            "log": "FAKE LOG: all good" if passed else "FAKE LOG: assert 1 == 6 FAILED"}


@pytest.fixture()
def fakes(monkeypatch):
    """Fake AI + fake Docker. 'work' folders contain the patched code, so they get the 'patched' result."""
    state = {"patch_ok": True, "feedbacks": []}

    def fake_propose(file_name, code, bugs, feedback=None):
        state["feedbacks"].append(feedback)
        fixed = FIXED if state["patch_ok"] else code.replace("itms", "itms  # still wrong")
        return repair_mod._result("Proposed", code, "", "Fixed the undefined variable", fixed)

    def fake_pytest(work_dir):
        in_work = "work" in Path(work_dir).parts
        return fake_run(passed=in_work and state["patch_ok"])

    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setattr(projects_router, "propose_patch", fake_propose)
    monkeypatch.setattr(projects_router, "run_pytest", fake_pytest)
    monkeypatch.setattr(projects_router, "docker_status",
                        lambda: {"docker_available": True, "image_ready": True, "detail": "fake"})
    return state


# ---------------------------------------------------------------- auth
def test_health_and_auth_rules(client):
    assert client.get("/api/health").json() == {"status": "ok"}
    assert client.get("/api/projects").status_code in (401, 403)
    assert client.get("/api/projects", headers={"Authorization": "Bearer nonsense"}).status_code == 401
    email = f"dup{next(_counter)}@secureapr.dev"
    body = {"name": "Dup User", "email": email, "password": "password123"}
    assert client.post("/api/auth/register", json=body).status_code == 201
    assert client.post("/api/auth/register", json=body).status_code == 409
    assert client.post("/api/auth/login", json={"email": email, "password": "wrong-password"}).status_code == 401
    short = {"name": "Dup User", "email": f"s{next(_counter)}@secureapr.dev", "password": "short"}
    assert client.post("/api/auth/register", json=short).status_code == 422


def test_users_cannot_see_each_others_projects(client):
    a, b = make_user(client), make_user(client)
    pid = upload(client, a)
    assert client.get(f"/api/projects/{pid}", headers=b).status_code == 404
    assert client.post(f"/api/projects/{pid}/scan", headers=b).status_code == 404
    assert client.delete(f"/api/projects/{pid}", headers=b).status_code == 404
    assert client.get(f"/api/reports/{pid}/download", headers=b).status_code == 404


# ---------------------------------------------------------------- upload validation
def test_upload_validation(client):
    h = make_user(client)
    r = client.post("/api/projects", headers=h, data={"name": "bad"},
                    files={"file": ("notes.txt", b"hello", "text/plain")})
    assert r.status_code == 400
    evil = make_zip({"../evil.py": "x = 1"})
    r = client.post("/api/projects", headers=h, data={"name": "evil"},
                    files={"file": ("e.zip", evil, "application/zip")})
    assert r.status_code == 400
    assert client.get("/api/projects", headers=h).json() == []     # failed uploads leave nothing behind


# ---------------------------------------------------------------- the full flow
def test_full_flow_scan_to_approved_download_and_delete(client, fakes):
    h = make_user(client)
    pid = upload(client, h)

    scan = client.post(f"/api/projects/{pid}/scan", headers=h).json()
    assert scan["bug_count"] >= 1
    assert any(b["rule"] == "undefined-variable" for b in scan["bugs"])   # real Pylint ran

    ana = client.post(f"/api/projects/{pid}/analyze", headers=h)
    assert ana.status_code == 200 and ana.json()["status"] == "Analyzed"

    rep = client.post(f"/api/projects/{pid}/repair", headers=h)
    assert rep.status_code == 200, rep.text
    attempt = rep.json()[0]
    assert attempt["status"] == "Proposed" and "sum(items)" in attempt["patched_code"]
    assert fakes["feedbacks"] == [None]                                   # first attempt has no feedback

    tr = client.post(f"/api/projects/{pid}/attempts/{attempt['id']}/test", headers=h)
    assert tr.status_code == 200, tr.text
    kinds = {r["kind"]: r["outcome"] for r in tr.json()}
    assert kinds == {"baseline": "failed", "patched": "passed"}

    attempts = client.get(f"/api/projects/{pid}/attempts", headers=h).json()
    assert attempts[0]["decision"] == "pass"
    assert client.get(f"/api/projects/{pid}", headers=h).json()["status"] == "Passed"

    ok = client.post(f"/api/projects/{pid}/attempts/{attempt['id']}/approval", headers=h,
                     json={"decision": "approved", "comment": "looks right"})
    assert ok.status_code == 200 and ok.json()["approval"] == "approved"
    assert client.post(f"/api/projects/{pid}/attempts/{attempt['id']}/approval", headers=h,
                       json={"decision": "approved"}).status_code == 409
    assert client.get(f"/api/projects/{pid}", headers=h).json()["status"] == "Approved"

    dl = client.get(f"/api/projects/{pid}/download", headers=h)
    assert dl.status_code == 200
    z = zipfile.ZipFile(io.BytesIO(dl.content))
    assert z.read("calc.py").decode() == FIXED and "test_calc.py" in z.namelist()
    src = Path(settings.UPLOAD_DIR).resolve()
    original = next(src.rglob(f"{pid}/src/calc.py"))
    assert "itms" in original.read_text()                                 # original is untouched

    rep_md = client.get(f"/api/reports/{pid}/download", headers=h)
    assert rep_md.status_code == 200
    assert "SecureAPR Report" in rep_md.text and "Decision Agent" in rep_md.text and "approved" in rep_md.text
    stats = client.get("/api/reports/stats", headers=h).json()
    assert stats["patch_pass_rate"] == 100.0 and stats["patches_approved"] == 1
    rows = client.get("/api/reports", headers=h).json()
    assert rows[0]["approved"] == 1

    # deleting a project that has bugs, attempts, test runs, approvals and logs must work
    assert client.delete(f"/api/projects/{pid}", headers=h).status_code == 204
    assert client.get(f"/api/projects/{pid}", headers=h).status_code == 404
    assert not list(src.rglob(f"{pid}/src"))


def test_retry_gets_feedback_then_manual_review_at_limit(client, fakes):
    fakes["patch_ok"] = False
    h = make_user(client)
    pid = upload(client, h)
    client.post(f"/api/projects/{pid}/scan", headers=h)

    for n in range(1, settings.MAX_REPAIR_ATTEMPTS + 1):
        rep = client.post(f"/api/projects/{pid}/repair", headers=h)
        assert rep.status_code == 200, rep.text
        aid = rep.json()[0]["id"]
        client.post(f"/api/projects/{pid}/attempts/{aid}/test", headers=h)
        latest = client.get(f"/api/projects/{pid}/attempts", headers=h).json()[0]
        expected = "retry" if n < settings.MAX_REPAIR_ATTEMPTS else "manual_review"
        assert latest["decision"] == expected, latest

    # attempts 2 and 3 received the failing test log as feedback
    assert fakes["feedbacks"][0] is None
    assert all(f and "FAKE LOG" in f["log"] for f in fakes["feedbacks"][1:])
    assert client.get(f"/api/projects/{pid}", headers=h).json()["status"] == "Manual Review"
    assert client.post(f"/api/projects/{pid}/repair", headers=h).status_code == 400      # limit reached
    last = client.get(f"/api/projects/{pid}/attempts", headers=h).json()[0]
    assert client.post(f"/api/projects/{pid}/attempts/{last['id']}/approval", headers=h,
                       json={"decision": "approved"}).status_code == 400                  # cannot approve a failed patch


def test_reject_then_retry_passes_reviewer_comment(client, fakes):
    h = make_user(client)
    pid = upload(client, h)
    client.post(f"/api/projects/{pid}/scan", headers=h)
    a1 = client.post(f"/api/projects/{pid}/repair", headers=h).json()[0]
    client.post(f"/api/projects/{pid}/attempts/{a1['id']}/test", headers=h)
    r = client.post(f"/api/projects/{pid}/attempts/{a1['id']}/approval", headers=h,
                    json={"decision": "rejected", "comment": "keep the variable names"})
    assert r.status_code == 200
    assert client.get(f"/api/projects/{pid}", headers=h).json()["status"] == "Retry"
    a2 = client.post(f"/api/projects/{pid}/repair", headers=h)
    assert a2.status_code == 200 and a2.json()[0]["attempt_number"] == 2
    assert fakes["feedbacks"][-1]["comment"] == "keep the variable names"


def test_repair_needs_api_key_and_scan(client, monkeypatch):
    h = make_user(client)
    pid = upload(client, h)
    assert client.post(f"/api/projects/{pid}/repair", headers=h).status_code == 400   # no key
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "test-key")
    assert client.post(f"/api/projects/{pid}/repair", headers=h).status_code == 400   # nothing scanned yet


def test_test_files_upload_and_naming(client):
    h = make_user(client)
    pid = upload(client, h, files={"calc.py": BUGGY})
    bad = client.post(f"/api/projects/{pid}/tests", headers=h, files={"file": ("calc2.py", TESTS, "text/x-python")})
    assert bad.status_code == 400
    ok = client.post(f"/api/projects/{pid}/tests", headers=h, files={"file": ("test_calc.py", TESTS, "text/x-python")})
    assert ok.status_code == 201


# ---------------------------------------------------------------- orchestrator
def test_one_click_pipeline(client, fakes):
    h = make_user(client)
    pid = upload(client, h)
    r = client.post(f"/api/projects/{pid}/run", headers=h)
    assert r.status_code == 200, r.text
    body = r.json()
    states = [s["state"] for s in body["steps"]]
    assert states[:2] == ["SCAN", "ANALYZE"] and "REPAIR" in states and "TEST" in states and states[-1] == "DECIDE"
    assert body["status"] == "Passed" and body["stopped"] is False       # stops before human approval
    again = client.post(f"/api/projects/{pid}/run", headers=h)             # file already passed: stops cleanly
    assert again.status_code == 200 and again.json()["stopped"] is True


def test_pipeline_on_clean_project(client, fakes):
    h = make_user(client)
    pid = upload(client, h, files={"ok.py": "def f(a):\n    return a\n"})
    body = client.post(f"/api/projects/{pid}/run", headers=h).json()
    assert body["steps"][-1]["state"] == "DONE" and body["status"] == "Clean"