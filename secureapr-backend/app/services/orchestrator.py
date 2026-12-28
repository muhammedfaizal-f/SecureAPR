import logging
import threading
from fastapi import HTTPException
from sqlalchemy.orm import Session
from ..config import settings
from ..models import Project, User
from ..routers import projects as api   # reuses the endpoint logic, no duplicate code
from .logs import log_event

log = logging.getLogger("secureapr")
_running: set[int] = set()
_lock = threading.Lock()


class Busy(Exception):
    pass


def run_pipeline(db: Session, user: User, project: Project) -> dict:
    """SCAN -> ANALYZE -> REPAIR -> TEST -> DECIDE -> (RETRY -> REPAIR ...) -> stop before human approval."""
    pid = project.id
    with _lock:
        if pid in _running:
            raise Busy()
        _running.add(pid)

    steps, stopped = [], False

    def step(state: str, detail: str):
        steps.append({"state": state, "detail": detail})
        log_event(db, pid, "Orchestrator", f"{state}: {detail}")
        db.commit()

    try:
        scan = api.scan(pid, db, user)
        step("SCAN", f"{scan.bug_count} issue(s) found")
        if scan.bug_count == 0:
            step("DONE", "No issues in the supported categories")
        else:
            api.analyze(pid, db, user)
            step("ANALYZE", "Issues explained")
            for round_no in range(1, settings.MAX_REPAIR_ATTEMPTS + 1):
                created = api.repair(pid, db, user)
                step("REPAIR", f"Round {round_no}: {len(created)} patch attempt(s)")
                for a in created:
                    if a.status == "Proposed":
                        api.test_attempt(pid, a.id, db, user)
                        step("TEST", f"{a.file_name} attempt {a.attempt_number} tested in sandbox")
                db.refresh(project)
                if project.status != "Retry":      # Passed / Manual Review: stop looping
                    break
            step("DECIDE", f"Final project status: {project.status}")
    except HTTPException as e:
        db.rollback()
        stopped = True
        step("STOP", str(e.detail))
    except Exception:
        db.rollback()
        stopped = True
        log.exception("pipeline failed")
        step("STOP", "Unexpected error (see server log)")
    finally:
        with _lock:
            _running.discard(pid)

    db.refresh(project)
    return {"status": project.status, "stopped": stopped, "steps": steps}