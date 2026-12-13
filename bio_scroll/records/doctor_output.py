"""Human-readable formatting for project doctor reports."""
from __future__ import annotations

from pathlib import Path

_SEVERITY_ORDER = {"error": 0, "warning": 1, "info": 2}
_SEVERITY_LABEL = {"error": "Error", "warning": "Warning", "info": "Info"}
_SUMMARY_LABEL = {
    "records": ("record", "records"),
    "errors": ("error", "errors"),
    "warnings": ("warning", "warnings"),
    "infos": ("info", "info"),
}


def quote_path(value: str) -> str:
    """Quote a path for both POSIX shells and Windows cmd."""
    return '"' + value.replace('"', '\\"') + '"'


def _path_from_location(root: str, location: str) -> str:
    if not location:
        return root
    path = Path(location)
    return str(path if path.is_absolute() else Path(root) / path)


def _next_command(code: str, root: str, location: str) -> str:
    """Return a safe, copyable next step for common doctor failures."""
    path = _path_from_location(root, location)
    quoted = quote_path(path)
    if location.endswith(".md"):
        if code in {"RECORD_ID_MISSING", "RECORD_ID_FORMAT", "RECORD_DATE_MISMATCH", "DUPLICATE_ID"}:
            return f"python -m bio_scroll validate {quoted} --strict"
        if code == "FINAL_HASH_MISMATCH":
            return (
                f"python -m bio_scroll amend {quoted} --author <name> "
                "--reason <reason> --accept-drift"
            )
        if code == "FINAL_MARKER_MISSING":
            return f"python -m bio_scroll finalize {quoted} --author <name> --reason <reason>"
        if code.startswith("HISTORY_"):
            return f"python -m bio_scroll history {quoted} --verify"
    if code == "LEDGER_MISSING":
        experiments = Path(root) / "experiments"
        ledger = Path(root) / "lab-ledger.csv"
        return (
            f"python -m bio_scroll rebuild {quote_path(str(experiments))} "
            f"--out {quote_path(str(ledger))}"
        )
    if code in {"MANIFEST_MISSING", "MANIFEST_INVALID", "MANIFEST_ID_MISMATCH"}:
        return "Fix the manifest path or record_id, then rerun doctor --deep"
    if code in {"HASH_MISMATCH", "SIZE_MISMATCH", "FILE_MISSING", "FILE_UNREADABLE"}:
        return "Re-check the original file; do not edit the manifest just to pass"
    return ""


def _group_label(issue: dict) -> str:
    location = (issue.get("location") or "").replace("\\", "/")
    code = issue.get("code", "")
    if location.endswith(".md"):
        return f"Record: {location}"
    if code.startswith("LEDGER"):
        return "Ledger"
    if code.startswith(("HISTORY", "FINAL")) or location.startswith(".bioscroll/"):
        return "Lifecycle"
    if "/" in location:
        parent = location.rsplit("/", 1)[0]
        if parent and not parent.startswith("."):
            return f"Area: {parent}"
    return "Project"


def _summary(summary: dict) -> str:
    parts = []
    for key, (singular, plural) in _SUMMARY_LABEL.items():
        count = summary.get(key, 0)
        parts.append(f"{count} {singular if count == 1 else plural}")
    return ", ".join(parts)


def format_report(report: dict) -> str:
    """Render a doctor report with errors first and actionable hints."""
    lines = [f"Doctor: {report['root']}", f"Summary: {_summary(report['summary'])}"]
    issues = report.get("issues", [])
    if not issues:
        lines.append("No issues found.")
        return "\n".join(lines)

    groups: dict[str, list[dict]] = {}
    for issue in issues:
        groups.setdefault(_group_label(issue), []).append(issue)

    def group_key(item: tuple[str, list[dict]]) -> tuple[int, str]:
        label, items = item
        first = min(_SEVERITY_ORDER.get(issue.get("severity", ""), 9) for issue in items)
        return first, label.casefold()

    for label, items in sorted(groups.items(), key=group_key):
        lines.append("")
        lines.append(label)
        items.sort(
            key=lambda issue: (
                _SEVERITY_ORDER.get(issue.get("severity", ""), 9),
                issue.get("code", ""),
                issue.get("location", ""),
            )
        )
        for issue in items:
            location = issue.get("location", "")
            suffix = f" ({location})" if location else ""
            severity = _SEVERITY_LABEL.get(issue.get("severity", ""), "Info")
            lines.append(
                f"  [{severity}] {issue.get('code', 'UNKNOWN')}: "
                f"{issue.get('message', '')}{suffix}"
            )
            hint = issue.get("hint", "")
            if hint:
                lines.append(f"    hint: {hint}")
            command = _next_command(issue.get("code", ""), report["root"], location)
            if command:
                lines.append(f"    next: {command}")
    return "\n".join(lines)
