import re
from .sandbox import run_in_sandbox

# "python -m" puts /workspace on sys.path, so tests can import the project's modules
PYTEST_CMD = ["python", "-m", "pytest", "-q", "-p", "no:cacheprovider", "--tb=short", "--maxfail=20"]
COUNT = re.compile(r"(\d+) (passed|failed|errors?|skipped|xfailed|xpassed)")


def parse_summary(output: str) -> dict:
    counts = {"passed": 0, "failed": 0, "error": 0}
    for line in reversed(output.strip().splitlines()):
        if re.search(r" in [\d.]+s", line):          # e.g. "2 failed, 3 passed in 0.12s"
            for n, word in COUNT.findall(line):
                key = "error" if word.startswith("error") else word
                if key in counts:
                    counts[key] = int(n)
            break
    return counts


def run_pytest(work_dir) -> dict:
    r = run_in_sandbox(work_dir, PYTEST_CMD, timeout=30)
    c = parse_summary(r["output"])

    if r["timed_out"]:
        outcome = "timeout"
    elif r["exit_code"] == 0:
        outcome = "passed"
    elif r["exit_code"] == 1:
        outcome = "failed"
    elif r["exit_code"] == 5:
        outcome = "no_tests"
    else:
        outcome = "error"      # collection errors, crashes, Docker problems

    log = r["output"] + ("\n[output truncated]" if r["truncated"] else "")
    return {
        "outcome": outcome,
        "total_tests": c["passed"] + c["failed"] + c["error"],
        "passed_tests": c["passed"],
        "failed_tests": c["failed"],
        "error_tests": c["error"],
        "exit_code": r["exit_code"],
        "duration_s": r["duration_s"],
        "timed_out": r["timed_out"],
        "log": log,
    }