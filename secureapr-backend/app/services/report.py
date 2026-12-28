from datetime import datetime, timezone


def cell(x) -> str:
    return str("" if x is None else x).replace("|", "\\|").replace("\n", " ")[:300]


def block(text: str, lang: str = "") -> str:
    fence = "```"
    while fence in text:          # untrusted text can never break out of the code block
        fence += "`"
    return f"{fence}{lang}\n{text.rstrip()}\n{fence}"


def build_report(project, user, bugs, attempts, runs, logs) -> str:
    out = []
    add = out.append
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    add(f"# SecureAPR Report: {project.project_name}")
    add(f"Generated: {now}  \nOwner: {user.name}  \nProject status: **{project.status}**\n")

    add("## 1. Summary")
    for f in project.files:
        add(f"- File: `{f.original_filename}` ({f.size_bytes} bytes, SHA-256 `{f.checksum}`)")
    sev = {s: sum(1 for b in bugs if b.severity == s) for s in ("High", "Medium", "Low")}
    add(f"- Issues found: **{len(bugs)}** (High {sev['High']}, Medium {sev['Medium']}, Low {sev['Low']})")
    add(f"- Repair attempts: **{len(attempts)}**")
    add(f"- Approved patches: **{sum(1 for a in attempts if a.approval == 'approved')}**\n")

    add("## 2. Findings")
    if bugs:
        add("| File | Line | Type | Severity | Description | Explanation |\n|---|---|---|---|---|---|")
        for b in bugs:
            add(f"| {cell(b.file_name)} | {b.line_number} | {b.category} | {b.severity} | "
                f"{cell(b.description)} | {cell(b.explanation)} |")
    else:
        add("No issues found in the supported categories. This does not prove the code is bug-free.")
    add("")

    add("## 3. Repair history")
    if not attempts:
        add("No repair attempts yet.\n")
    runs_by_attempt = {}
    for r in runs:
        runs_by_attempt.setdefault(r.repair_attempt_id, {})[r.kind] = r
    for a in attempts:
        add(f"### {a.file_name}, attempt {a.attempt_number} ({a.status})")
        if a.summary:
            add(f"**AI summary:** {cell(a.summary)}\n")
        if a.note:
            add(f"**Note:** {cell(a.note)}\n")
        if a.decision:
            add(f"**Decision Agent:** {a.decision.replace('_', ' ').upper()}. {cell(a.decision_reason)}\n")
        if a.approval:
            add(f"**Human review:** {a.approval}" + (f" (comment: {cell(a.approval_comment)})" if a.approval_comment else "") + "\n")
        if a.status == "Proposed" and a.patch_text:
            add("**Patch (unified diff):**\n")
            add(block(a.patch_text, "diff") + "\n")
        tr = runs_by_attempt.get(a.id, {})
        if tr:
            add("| Version | Result | Total | Passed | Failed | Errors | Time |\n|---|---|---|---|---|---|---|")
            for kind, label in (("baseline", "Original"), ("patched", "Patched copy")):
                r = tr.get(kind)
                if r:
                    add(f"| {label} | {r.outcome} | {r.total_tests} | {r.passed_tests} | {r.failed_tests} | "
                        f"{r.error_tests} | {r.duration_s}s |")
            add("")
            for kind, label in (("baseline", "Original"), ("patched", "Patched copy")):
                r = tr.get(kind)
                if r:
                    add(f"<details><summary>Test log: {label}</summary>\n")
                    add(block(r.log[-3000:]) + "\n\n</details>\n")

    add("## 4. Activity log")
    if logs:
        add("| Time | Agent | Activity | Status |\n|---|---|---|---|")
        for l in logs:
            add(f"| {l.timestamp:%Y-%m-%d %H:%M:%S} | {l.agent_name} | {cell(l.activity)} | {l.status} |")
    add("")

    add("## 5. Limitations")
    add("- Static analysis cannot find every logical bug; only the supported categories are checked.")
    add("- AI-generated patches may be wrong or insecure and are treated as untrusted.")
    add("- Passing tests does not prove that a program is bug-free.")
    add("- Uploaded code ran only in a disposable Docker sandbox (non-root, no network, read-only filesystem, resource limits).")
    add("- Source code and issue text are sent to the Anthropic API for explanations and patch proposals.")
    add("- Original files are preserved; no patch is applied without human approval.")
    add("- Source code and issue text are sent to the configured AI provider for explanations and patch proposals (nothing leaves the computer when a local model is used).")
    return "\n".join(out) + "\n"