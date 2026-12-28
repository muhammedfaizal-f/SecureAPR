import ast
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

PYLINT_TIMEOUT = 60
SECURITY_RULES = {"eval-used", "exec-used"}


def issue(file, line, category, severity, description, source, rule=""):
    return {
        "file_name": file, "line_number": line or 0, "category": category,
        "severity": severity, "description": description, "source": source, "rule": rule,
    }


# ---------- AST scanner (syntax + a few logic checks) ----------
class AstChecker(ast.NodeVisitor):
    def __init__(self, rel):
        self.rel = rel
        self.issues = []

    def visit_BinOp(self, node):
        if (isinstance(node.op, (ast.Div, ast.FloorDiv, ast.Mod))
                and isinstance(node.right, ast.Constant) and node.right.value == 0):
            self.issues.append(issue(self.rel, node.lineno, "Logic", "High",
                                     "Division by zero (constant divisor is 0)", "ast", "division-by-zero"))
        self.generic_visit(node)

    def visit_Compare(self, node):
        for op, comp in zip(node.ops, node.comparators):
            if isinstance(op, (ast.Eq, ast.NotEq)) and isinstance(comp, ast.Constant) and comp.value is None:
                self.issues.append(issue(self.rel, node.lineno, "Lint", "Low",
                                         "Comparison to None should use 'is' / 'is not'", "ast", "none-comparison"))
        self.generic_visit(node)


def ast_scan(src_dir: Path):
    issues, syntax_failed = [], set()
    for path in sorted(src_dir.rglob("*.py")):
        rel = path.relative_to(src_dir).as_posix()
        try:
            tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"), filename=rel)
        except SyntaxError as e:
            syntax_failed.add(rel)
            issues.append(issue(rel, e.lineno, "Syntax", "High", f"Syntax error: {e.msg}", "ast", "syntax-error"))
            continue
        checker = AstChecker(rel)
        checker.visit(tree)
        issues.extend(checker.issues)
    return issues, syntax_failed


# ---------- Pylint (static only: errors + warnings) ----------
def pylint_scan(src_dir: Path, skip_files: set):
    warnings = []
    with tempfile.TemporaryDirectory() as tmp:
        # Our own rcfile so config files inside the uploaded project are never loaded
        rc = Path(tmp) / "pylintrc"
        rc.write_text("[MASTER]\npersistent=no\n")
        cmd = [sys.executable, "-m", "pylint", "--recursive=y", "--rcfile", str(rc),
               "--output-format=json", "--disable=C,R,I", "--score=n", str(src_dir)]
        # Minimal environment: no DB URL / secret key leaks into the subprocess
        env = {"PATH": os.environ.get("PATH", ""), "SYSTEMROOT": os.environ.get("SYSTEMROOT", "")}
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=PYLINT_TIMEOUT, cwd=tmp, env=env)
            messages = json.loads(proc.stdout or "[]")
        except subprocess.TimeoutExpired:
            return [], ["Pylint timed out; only AST results are shown"]
        except json.JSONDecodeError:
            return [], ["Pylint output could not be read"]

    issues = []
    for m in messages:
        try:
            rel = Path(m["path"]).resolve().relative_to(src_dir.resolve()).as_posix()
        except ValueError:
            rel = m["path"]
        if rel in skip_files or m.get("symbol") == "syntax-error":
            continue
        symbol = m.get("symbol", "")
        if symbol in SECURITY_RULES:
            category, severity = "Security", "High"
        elif m["type"] in ("error", "fatal"):
            category, severity = "Logic", "High"
        else:
            category, severity = "Lint", "Medium"
        issues.append(issue(rel, m.get("line"), category, severity, m["message"], "pylint", symbol))
    return issues, warnings


def scan_project(src_dir: Path):
    ast_issues, syntax_failed = ast_scan(src_dir)
    pylint_issues, warnings = pylint_scan(src_dir, syntax_failed)
    order = {"High": 0, "Medium": 1, "Low": 2}
    all_issues = sorted(ast_issues + pylint_issues,
                        key=lambda i: (order[i["severity"]], i["file_name"], i["line_number"]))
    return all_issues, warnings