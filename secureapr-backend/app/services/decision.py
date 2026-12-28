from dataclasses import dataclass
from sqlalchemy import select
from sqlalchemy.orm import Session
from ..config import settings
from ..models import RepairAttempt, TestRun
from .logs import log_event


@dataclass
class Decision:
    decision: str   # pass | retry | manual_review
    reason: str


def decide(attempt, baseline, patched) -> Decision | None:
    """baseline = tests on original code, patched = tests on patched copy. None = not decidable yet."""
    max_a = settings.MAX_REPAIR_ATTEMPTS
    n = attempt.attempt_number

    def retry_or_review(reason: str) -> Decision:
        if n < max_a:
            return Decision("retry", f"{reason} Attempt {n} of {max_a} used, so another attempt is allowed.")
        return Decision("manual_review", f"{reason} Retry limit reached ({max_a} attempts); a person must review this file.")

    # 1. No usable patch
    if attempt.status != "Proposed":
        if attempt.status == "Skipped":
            return Decision("manual_review", "File is too large for AI repair; review it manually.")
        extra = f": {attempt.note}" if attempt.note else ""
        return retry_or_review(f"No usable patch ({attempt.status}{extra}).")

    # 2. Patch exists but was not tested yet
    if baseline is None or patched is None:
        return None

    # 3. Judge the actual test results
    if patched.outcome == "no_tests":
        return Decision("manual_review", "No tests were found, so the patch cannot be validated. Add tests or review it manually.")

    if patched.outcome == "timeout":
        if baseline.outcome == "timeout":
            return Decision("manual_review", "Tests time out even on the original code, so the patch cannot be judged.")
        return retry_or_review("Tests timed out with the patch.")

    if patched.outcome == "error":
        if baseline.outcome == "error":
            return Decision("manual_review", "Tests cannot run even on the original code (import error or missing dependency?). Fix the project setup first.")
        return retry_or_review("The patch broke test collection or execution.")

    if patched.outcome == "failed":
        bad = patched.failed_tests + patched.error_tests
        return retry_or_review(f"{bad} test(s) still failing after the patch.")

    # outcome == "passed"
    if patched.passed_tests < baseline.passed_tests:
        return retry_or_review(f"Regression: {patched.passed_tests} tests pass now vs {baseline.passed_tests} before.")

    if baseline.outcome == "passed":
        return Decision("pass", f"All {patched.total_tests} available tests pass. They also passed before the patch, "
                                "so they do not show that the patch fixed anything. Human approval required.")
    return Decision("pass", f"All {patched.total_tests} available tests pass (before the patch: {baseline.outcome}). "
                            "This does not prove the code is bug-free. Human approval required.")


def apply_decision(db: Session, project, attempt: RepairAttempt) -> Decision | None:
    db.flush()   # autoflush is off, so make new rows visible first
    runs = db.scalars(select(TestRun).where(TestRun.repair_attempt_id == attempt.id)).all()
    baseline = next((r for r in runs if r.kind == "baseline"), None)
    patched = next((r for r in runs if r.kind == "patched"), None)
    d = decide(attempt, baseline, patched)
    if d:
        attempt.decision, attempt.decision_reason = d.decision, d.reason
        log_event(db, project.id, "Decision Agent",
                  f"{attempt.file_name} attempt {attempt.attempt_number}: {d.decision.replace('_', ' ')}")
    return d


def refresh_project_status(db: Session, project) -> str:
    """Project status comes from the latest attempt of each file."""
    db.flush()
    attempts = db.scalars(select(RepairAttempt).where(RepairAttempt.project_id == project.id)
                          .order_by(RepairAttempt.id)).all()
    latest = {a.file_name: a for a in attempts}

    states = []
    for a in latest.values():
        if a.approval == "approved":
            states.append("approved")
        elif a.approval == "rejected":      # reviewer said no: retry if attempts remain
            states.append("retry" if a.attempt_number < settings.MAX_REPAIR_ATTEMPTS else "manual_review")
        else:
            states.append(a.decision)       # None = patch waiting for tests
    if not states:
        return project.status
    if None in states:
        return "Patched"
    if "manual_review" in states:
        return "Manual Review"
    if "retry" in states:
        return "Retry"
    if "pass" in states:
        return "Passed"                     # passed tests, waiting for human approval
    return "Approved"