from types import SimpleNamespace as NS
from app.services.decision import decide


def attempt(n=1, status="Proposed", note=None):
    return NS(attempt_number=n, status=status, note=note)


def run(outcome, passed=0, failed=0, error=0):
    return NS(outcome=outcome, passed_tests=passed, failed_tests=failed, error_tests=error,
              total_tests=passed + failed + error)


def test_pass_when_baseline_failed_and_patch_passes():
    assert decide(attempt(), run("failed", 1, 1), run("passed", 2)).decision == "pass"

def test_retry_when_still_failing_and_attempts_left():
    assert decide(attempt(1), run("failed", 1, 1), run("failed", 1, 1)).decision == "retry"

def test_manual_review_at_retry_limit():
    assert decide(attempt(3), run("failed", 1, 1), run("failed", 1, 1)).decision == "manual_review"

def test_manual_review_when_no_tests():
    assert decide(attempt(), run("no_tests"), run("no_tests")).decision == "manual_review"

def test_regression_is_not_a_pass():
    assert decide(attempt(), run("passed", 5), run("passed", 3)).decision == "retry"

def test_invalid_patch_retries_then_reviews():
    assert decide(attempt(1, "Invalid"), None, None).decision == "retry"
    assert decide(attempt(3, "Invalid"), None, None).decision == "manual_review"

def test_untested_patch_has_no_decision_yet():
    assert decide(attempt(), None, None) is None