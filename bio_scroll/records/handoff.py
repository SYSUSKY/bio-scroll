"""Read-only project handoff report for local CLI use."""
from __future__ import annotations

import datetime as dt
import re
import zipfile
from pathlib import Path

from bio_scroll.records import doctor
from bio_scroll.records.association import scan_manifests
from bio_scroll.records.history_chain import project_chain
from bio_scroll.records.ledger_reconcile import plan_reconcile
from bio_scroll.records.manifest import EXTERNAL, load_manifest
from bio_scroll.records.project import verify_project_backup
from bio_scroll.records.project_snapshot import load_snapshot
from bio_scroll.records.transactions import list_transactions

ATTACHMENT_CODES = {"FILE_MISSING", "PATH_MISSING", "HASH_MISMATCH", "SIZE_MISMATCH", "FILE_UNREADABLE", "MANIFEST_MISSING"}
PENDING_STATES = {"pending", "recovery_required", "unknown"}
BACKUP_DIR = Path(".bioscroll") / "backups"


def _dedupe(issues: list[dict[str, object]]) -> list[dict[str, object]]:
    seen: set[tuple[str, str, str]] = set()
    result: list[dict[str, object]] = []
    for issue in issues:
        key = (
            str(issue.get("code", "")),
            str(issue.get("location", "")),
            str(issue.get("message", "")),
        )
        if key in seen:
            continue
        seen.add(key)
        result.append(issue)
    return result


def _ledger_issue(conflict: dict[str, object]) -> dict[str, object]:
    return {
        "code": str(conflict.get("code", "LEDGER_CONFLICT")),
        "severity": "error",
        "field": str(conflict.get("field", "ledger")),
        "message": str(conflict.get("message", "Ledger conflict")),
        "location": str(conflict.get("location", "")),
        "hint": "Resolve this row-level conflict before applying `ledger reconcile`.",
    }


def _manifest_details(root: Path, manifests: dict[str, list[dict[str, object]]]) -> tuple[list[dict[str, object]], list[dict[str, object]], list[dict[str, object]]]:
    unresolved: list[dict[str, object]] = []
    external: list[dict[str, object]] = []
    issues: list[dict[str, object]] = []
    paths = {
        str(item["path"]): item
        for group in ("associated", "loose")
        for item in manifests.get(group, [])
    }
    for relative, item in sorted(paths.items()):
        try:
            data = load_manifest(root / relative)
        except (OSError, ValueError):
            continue
        for entry in data.get("entries", []):
            if not isinstance(entry, dict):
                continue
            name = str(entry.get("file_path", ""))
            if name.lower().startswith(EXTERNAL):
                external.append({"manifest": relative, "file_path": name})
                continue
            if not str(entry.get("sample_id", "")).strip():
                unresolved.append({"manifest": relative, "file_path": name, "record_id": str(data.get("record_id", ""))})
    for item in unresolved:
        issues.append({
            "code": "MANIFEST_SAMPLE_UNRESOLVED",
            "severity": "warning",
            "field": "sample_id",
            "message": f"Manifest entry has no sample_id: {item['file_path']}",
            "location": str(item["manifest"]),
            "hint": "Assign an explicit sample_id before treating the manifest as verified.",
        })
    return unresolved, external, issues


def _backup_status(root: Path) -> dict[str, object]:
    directory = root / BACKUP_DIR
    state: dict[str, object] = {
        "configured": directory.is_dir(),
        "directory": BACKUP_DIR.as_posix(),
        "archives": 0,
        "sidecars": 0,
        "latest": "",
        "latest_at": "",
    }
    if not directory.is_dir():
        return state
    archives = sorted(directory.glob("*.zip"))
    sidecars = list(directory.glob("*.sha256"))
    state["archives"] = len(archives)
    state["sidecars"] = len(sidecars)
    if archives:
        latest = max(archives, key=lambda path: path.stat().st_mtime)
        state["latest"] = latest.name
        state["latest_at"] = dt.datetime.fromtimestamp(latest.stat().st_mtime, dt.UTC).isoformat()
    return state


def _build_brief(
    *,
    passed: bool,
    strict: bool,
    issues: list[dict[str, object]],
    actions: list[str],
    review_records: list[dict[str, str]],
    summary: dict[str, object],
) -> dict[str, object]:
    """Derive the short handoff brief from the report that was already built."""
    blocking = [
        issue
        for issue in issues
        if issue.get("severity") == "error" or (strict and issue.get("severity") == "warning")
    ]
    groups: dict[str, dict[str, object]] = {}
    for issue in blocking:
        code = str(issue.get("code", "ISSUE"))
        group = groups.setdefault(
            code,
            {
                "code": code,
                "severity": str(issue.get("severity", "error")),
                "count": 0,
                "message": str(issue.get("message", "")),
                "paths": [],
            },
        )
        group["count"] = int(group["count"]) + 1
        location = str(issue.get("location", "")).strip()
        paths = group["paths"]
        if location and location not in paths and len(paths) < 3:  # type: ignore[arg-type]
            paths.append(location)  # type: ignore[union-attr]
    blockers = sorted(groups.values(), key=lambda item: (-int(item["count"]), str(item["code"])))
    verdict = "blocked" if not passed else ("review" if summary["warnings"] else "ready")
    return {
        "verdict": verdict,
        "blockers": blockers,
        "review_required": review_records,
        "actions": list(actions),
        "counts": {
            "records": summary["records"],
            "finalized": summary["finalized"],
            "drafts": summary["drafts"],
            "review_required": summary["review_required"],
            "snapshots": summary["snapshots"],
            "transactions": summary["transactions"],
            "pending_transactions": summary["pending_transactions"],
            "errors": summary["errors"],
            "warnings": summary["warnings"],
            "infos": summary["infos"],
        },
    }


_ACTION_ZH = {
    "Resolve ledger conflicts before applying `ledger reconcile --apply`.": "先解决台账冲突，再执行 `ledger reconcile --apply`。",
    "Inspect unfinished transactions with `transaction inspect`.": "用 `transaction inspect` 查看未完成的事务。",
    "Review missing or tampered attachments before handoff.": "交接前复核缺失或被篡改的附件。",
    "Assign sample_id values to manifest entries before treating them as verified.": "先给清单条目补上 sample_id，再视为已核验。",
    "Check an external project archive with handoff --backup <archive.zip>.": "用 `handoff --backup <archive.zip>` 核对一份外部项目归档。",
    "Create and verify a current project backup before handoff.": "交接前创建并核验当前项目的备份。",
    "No blocking handoff issue was reported by the read-only checks.": "只读检查未发现阻断项。",
}
_REVIEW_ACTION = re.compile(r"^Finish review for (\d+) record\(s\) marked 待复核\.$")


def action_text(action: str) -> str:
    """Render one report action in Chinese, keeping the original text as a fallback."""
    if action in _ACTION_ZH:
        return _ACTION_ZH[action]
    match = _REVIEW_ACTION.match(action)
    if match:
        return f"完成 {match.group(1)} 条“待复核”记录的复核。"
    return action


def brief_text(report: dict[str, object]) -> str:
    """Render the short Chinese handoff summary from an existing report."""
    brief = report["brief"]
    counts = brief["counts"]
    verdict = {"ready": "可交接", "review": "可交接，但有警告", "blocked": "不可交接"}[brief["verdict"]]
    lines = [
        f"交接结论：{verdict}（错误 {counts['errors']}，警告 {counts['warnings']}）",
        (
            f"记录 {counts['records']} 条：定稿 {counts['finalized']}、草稿 {counts['drafts']}、"
            f"待复核 {counts['review_required']}；快照 {counts['snapshots']}；"
            f"事务 {counts['transactions']}（未完成 {counts['pending_transactions']}）"
        ),
    ]
    if brief["blockers"]:
        lines.append(f"阻断项（{len(brief['blockers'])} 类）：")
        for group in brief["blockers"][:4]:
            paths = group["paths"]
            where = "、".join(paths) or group["message"]
            hidden = int(group["count"]) - len(paths)
            if paths and hidden > 0:
                where = f"{where}（共 {group['count']} 处）"
            lines.append(f"  - {group['code']} ×{group['count']}：{where}")
        if len(brief["blockers"]) > 4:
            lines.append(f"  - 另有 {len(brief['blockers']) - 4} 类，见 --json 的 blockers")
    else:
        lines.append("阻断项：无")

    if brief["review_required"]:
        lines.append(f"需人工确认（{len(brief['review_required'])} 条）：")
        for item in brief["review_required"][:3]:
            lines.append(f"  - {item['record_id']}：{item['path']}")
        if len(brief["review_required"]) > 3:
            lines.append(f"  - 另有 {len(brief['review_required']) - 3} 条，见 --json 的 review_required")
    else:
        lines.append("需人工确认：无")

    lines.append("建议动作：")
    for number, action in enumerate(brief["actions"][:4], 1):
        lines.append(f"  {number}. {action_text(action)}")
    if len(brief["actions"]) > 4:
        lines.append(f"  {5}. 其余 {len(brief['actions']) - 4} 项见 report.actions")
    return "\n".join(lines)


def build_report(
    directory: Path,
    *,
    strict: bool = False,
    backup_path: Path | None = None,
    snapshot=None,
) -> dict[str, object]:
    root = directory.expanduser().resolve()
    if not root.is_dir():
        raise ValueError(f"PROJECT_NOT_FOUND: {root}")

    if snapshot is None:
        snapshot = load_snapshot(root, body_policy="text")
    chain = project_chain(root, snapshot=snapshot)
    manifests = scan_manifests(root, snapshot=snapshot)
    doctor_report = doctor.scan(
        root, deep=True, strict=strict, snapshot=snapshot, manifests=manifests,
        chains={item["path"]: item for item in chain["records"]},
    )
    ledger_plan = plan_reconcile(root, snapshot=snapshot)
    transactions = list_transactions(root)
    backup = _backup_status(root)
    unresolved_samples, external_links, manifest_issues = _manifest_details(root, manifests)

    records = snapshot.records
    finalized = sum(record.fm.get("status", "").strip() == "定稿" for record in records)
    drafts = sum(record.fm.get("status", "").strip() == "草稿" for record in records)
    review_required = sum(record.fm.get("status", "").strip() == "待复核" for record in records)
    review_records = [
        {"record_id": record.fm.get("record_id", "").strip(), "path": record.relative_path}
        for record in records
        if record.fm.get("status", "").strip() == "待复核"
    ]
    other = len(records) - finalized - drafts - review_required

    issues: list[dict[str, object]] = list(doctor_report["issues"])
    issues.extend(chain["issues"])
    issues.extend(_ledger_issue(item) for item in ledger_plan["conflicts"])
    issues.extend(manifest_issues)
    backup["status"] = "unchecked"
    if backup_path is not None:
        try:
            backup.update(verify_project_backup(root, backup_path))
        except (OSError, ValueError, RuntimeError, zipfile.BadZipFile) as exc:
            backup.update({"status": "invalid", "archive": backup_path.name})
            issues.append({
                "code": "BACKUP_INVALID", "severity": "error", "field": "backup",
                "message": str(exc), "location": backup_path.name,
            })
        if backup["status"] == "outdated":
            issues.append({
                "code": "BACKUP_OUTDATED", "severity": "warning", "field": "backup",
                "message": f"Backup differs from the project at {backup['differences']} path(s).",
                "location": backup_path.name,
            })

    pending_transactions = [
        item for item in transactions["transactions"] if item.get("state") in PENDING_STATES
    ]
    for item in pending_transactions:
        issues.append({
            "code": "TRANSACTION_PENDING",
            "severity": "warning",
            "field": "transaction",
            "message": f"Unfinished transaction {item['transaction_id']} ({item.get('operation', '')})",
            "location": item.get("record_path", ""),
        })

    issues = _dedupe(issues)
    attachment_issues = [issue for issue in issues if issue.get("code") in ATTACHMENT_CODES]
    orphan_issues = [issue for issue in issues if issue.get("code") in {"FINAL_MARKER_ORPHAN", "HISTORY_ORPHAN"}]
    errors = sum(issue.get("severity") == "error" for issue in issues)
    warnings = sum(issue.get("severity") == "warning" for issue in issues)
    infos = sum(issue.get("severity") == "info" for issue in issues)

    actions: list[str] = []
    if ledger_plan["conflicts"]:
        actions.append("Resolve ledger conflicts before applying `ledger reconcile --apply`.")
    if pending_transactions:
        actions.append("Inspect unfinished transactions with `transaction inspect`.")
    if attachment_issues:
        actions.append("Review missing or tampered attachments before handoff.")
    if review_required:
        actions.append(f"Finish review for {review_required} record(s) marked 待复核.")
    if unresolved_samples:
        actions.append("Assign sample_id values to manifest entries before treating them as verified.")
    if backup["status"] == "unchecked":
        actions.append("Check an external project archive with handoff --backup <archive.zip>.")
    elif backup["status"] != "verified":
        actions.append("Create and verify a current project backup before handoff.")
    if not actions:
        actions.append("No blocking handoff issue was reported by the read-only checks.")

    passed = errors == 0 and (not strict or warnings == 0)
    brief = _build_brief(
        passed=passed,
        strict=strict,
        issues=issues,
        actions=actions,
        review_records=review_records,
        summary={
            "records": len(records),
            "finalized": finalized,
            "drafts": drafts,
            "review_required": review_required,
            "snapshots": chain["summary"]["snapshots"],
            "transactions": len(transactions["transactions"]),
            "pending_transactions": len(pending_transactions),
            "errors": errors,
            "warnings": warnings,
            "infos": infos,
        },
    )

    return {
        "schema_version": "1.0",
        "root": str(root),
        "passed": passed,
        "strict": strict,
        "summary": {
            "records": len(records),
            "finalized": finalized,
            "drafts": drafts,
            "review_required": review_required,
            "other": other,
            "manifests": len(manifests["associated"]) + len(manifests["loose"]),
            "unlinked_manifests": len(manifests["loose"]),
            "invalid_manifests": len(manifests["invalid"]),
            "snapshots": chain["summary"]["snapshots"],
            "transactions": len(transactions["transactions"]),
            "pending_transactions": len(pending_transactions),
            "ledger_conflicts": len(ledger_plan["conflicts"]),
            "attachment_issues": len(attachment_issues),
            "unresolved_sample_ids": len(unresolved_samples),
            "external_links": len(external_links),
            "orphan_sidecars": len(orphan_issues),
            "backups": backup["archives"] + int(backup["status"] in {"verified", "outdated"}),
            "verified_backups": int(backup["status"] == "verified"),
            "files_scanned": doctor_report["summary"].get("files_scanned", 0),
            "files_failed": doctor_report["summary"].get("files_failed", 0),
            "scan_complete": doctor_report["summary"].get("scan_complete", True),
            "errors": errors,
            "warnings": warnings,
            "infos": infos,
        },
        "sections": {
            "doctor": doctor_report,
            "history_chain": chain,
            "ledger": ledger_plan,
            "manifests": manifests,
            "unresolved_sample_ids": unresolved_samples,
            "external_links": external_links,
            "transactions": transactions,
            "backup": backup,
            "review_required": review_records,
        },
        "issues": issues,
        "actions": actions,
        "brief": brief,
    }
