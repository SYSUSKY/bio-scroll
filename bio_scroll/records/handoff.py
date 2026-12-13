"""Read-only project handoff report for local CLI use."""
from __future__ import annotations

from pathlib import Path

from bio_scroll.records import doctor
from bio_scroll.records.association import scan_manifests
from bio_scroll.records.discovery import discover_records
from bio_scroll.records.history_chain import project_chain
from bio_scroll.records.ledger_reconcile import plan_reconcile
from bio_scroll.records.transactions import list_transactions

ATTACHMENT_CODES = {"FILE_MISSING", "PATH_MISSING", "HASH_MISMATCH", "SIZE_MISMATCH", "FILE_UNREADABLE", "MANIFEST_MISSING"}
PENDING_STATES = {"pending", "recovery_required", "unknown"}


def build_report(directory: Path, *, strict: bool = False) -> dict[str, object]:
    root = directory.expanduser().resolve()
    if not root.is_dir():
        raise ValueError(f"PROJECT_NOT_FOUND: {root}")

    doctor_report = doctor.scan(root, strict=strict)
    chain = project_chain(root)
    ledger_plan = plan_reconcile(root)
    manifests = scan_manifests(root)
    transactions = list_transactions(root)

    discovery = discover_records(root)
    records = discovery["records"]
    finalized = sum((fm.get("status") or "").strip() == "定稿" for _, fm in records)
    drafts = sum((fm.get("status") or "").strip() == "草稿" for _, fm in records)
    other = len(records) - finalized - drafts

    issues: list[dict[str, object]] = list(doctor_report["issues"])
    issues.extend(chain["issues"])
    issues.extend(ledger_plan["conflicts"])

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
    if not actions:
        actions.append("No blocking handoff issue was reported by the read-only checks.")

    passed = errors == 0 and (not strict or warnings == 0)

    return {
        "schema_version": "1.0",
        "root": str(root),
        "passed": passed,
        "strict": strict,
        "summary": {
            "records": len(records),
            "finalized": finalized,
            "drafts": drafts,
            "other": other,
            "manifests": len(manifests["associated"]) + len(manifests["loose"]),
            "snapshots": chain["summary"]["snapshots"],
            "pending_transactions": len(pending_transactions),
            "ledger_conflicts": len(ledger_plan["conflicts"]),
            "attachment_issues": len(attachment_issues),
            "orphan_sidecars": len(orphan_issues),
            "errors": errors,
            "warnings": warnings,
            "infos": infos,
        },
        "sections": {
            "doctor": doctor_report,
            "history_chain": chain,
            "ledger": ledger_plan,
            "manifests": manifests,
            "transactions": transactions,
        },
        "issues": issues,
        "actions": actions,
    }
