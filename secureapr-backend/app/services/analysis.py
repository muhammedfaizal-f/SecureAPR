from collections import defaultdict
from pathlib import Path
from sqlalchemy.orm import Session
from ..config import settings
from ..models import Bug
from .llm import explain_file, llm_configured
from .rules import rule_explanation


def analyze_bugs(db: Session, bugs: list[Bug], src_dir: Path) -> list[str]:
    warnings = []
    src_root = src_dir.resolve()
    by_file = defaultdict(list)
    for b in bugs:
        by_file[b.file_name].append(b)

    for file_name, items in by_file.items():
        llm_map = {}
        if llm_configured():
            path = (src_root / file_name).resolve()
            if src_root in path.parents and path.is_file():
                try:
                    code = path.read_text(encoding="utf-8", errors="replace")
                    payload = [{"id": b.id, "line": b.line_number, "category": b.category,
                                "description": b.description, "rule": b.rule} for b in items]
                    llm_map = explain_file(file_name, code, payload)
                except Exception as e:
                    warnings.append(f"AI analysis failed for {file_name} ({str(e)[:200]}); rule-based explanations used")
        else:
            warnings.append("No AI provider configured; rule-based explanations used")

        for b in items:
            if b.id in llm_map:
                b.explanation, b.root_cause = llm_map[b.id].explanation, llm_map[b.id].root_cause
                b.analysis_source = "llm"
            else:
                b.explanation, b.root_cause = rule_explanation(b.rule, b.description)
                b.analysis_source = "rules"
    db.commit()
    return list(dict.fromkeys(warnings))