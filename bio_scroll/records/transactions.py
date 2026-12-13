"""Local, dependency-free transaction inspection and safe recovery helpers.

The transaction manifest is an append-only JSON record under the project's
``.bioscroll/transactions`` directory. It is not a database: every operation is
still represented by Markdown, JSON, or CSV files, and recovery commands stay
read-only unless an explicit ``--apply`` flag is supplied.
"""
from __future__ import annotations

import base64
import datetime as dt
import hashlib
import json
import os
from pathlib import Path

from bio_scroll.core.frontmatter import RECORD_ID, parse_frontmatter
from bio_scroll.core.lifecycle import (
    atomic_write_bytes,
    final_marker_path,
    remove_final_marker,
)
from bio_scroll.records.workspace import project_root

VALID_STATES = {"committed", "pending", "aborted", "recovery_required"}
TXN_DIR = Path(".bioscroll") / "transactions"


def _relative(base: Path, target: Path) -> str:
    try:
        return os.path.relpath(target, base).replace("\\", "/")
    except ValueError:
        return target.as_posix()


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _read_json(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError("TRANSACTION_FORMAT: transaction manifest must be a JSON object")
    return data


def txn_directory(root: Path) -> Path:
    return root / TXN_DIR


def _sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _marker_state(marker: Path) -> dict:
    if not marker.exists():
        return {"present": False, "sha256": "", "marker_bytes_b64": ""}
    raw = marker.read_bytes()
    return {
        "present": True,
        "sha256": hashlib.sha256(raw).hexdigest(),
        "marker_bytes_b64": base64.b64encode(raw).decode("ascii"),
    }


def save_transaction(
    root: Path,
    record_path: Path,
    transaction_id: str,
    operation: str,
    author: str,
    reason: str,
    *,
    pre_state: dict,
    intended_state: dict,
    snapshots: list[dict],
) -> Path:
    """Persist a transaction manifest for a new finalize or amend operation."""
    root = root.expanduser().resolve()
    record_path = record_path.expanduser().resolve()
    manifest = txn_directory(root) / f"{transaction_id}.json"
    payload = {
        "schema_version": "1.0",
        "transaction_id": transaction_id,
        "root": _relative(root, root),
        "record_path": _relative(root, record_path),
        "operation": operation,
        "author": author,
        "reason": reason,
        "started_at": dt.datetime.now(dt.UTC).isoformat(),
        "completed_at": None,
        "state": "pending",
        "pre_state": pre_state,
        "intended_state": intended_state,
        "snapshots": snapshots,
        "conflicts": [],
    }
    manifest.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_bytes(manifest, (json.dumps(payload, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    return manifest


def update_transaction_state(root: Path, transaction_id: str, state: str, *, completed: bool = False) -> None:
    """Best-effort state update for a manifest created by BioScroll 1.6.0+."""
    if state not in VALID_STATES:
        raise ValueError("TRANSACTION_STATE_INVALID: invalid transaction state")
    manifest = txn_directory(root) / f"{transaction_id}.json"
    if not manifest.is_file():
        return
    try:
        payload = _read_json(manifest)
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError):
        return
    payload["state"] = state
    if completed:
        payload["completed_at"] = dt.datetime.now(dt.UTC).isoformat()
    atomic_write_bytes(manifest, (json.dumps(payload, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))


def update_transaction_intended(root: Path, transaction_id: str, intended_state: dict) -> None:
    """Fill the intended post-transaction state after the lifecycle transition completes."""
    manifest = txn_directory(root) / f"{transaction_id}.json"
    if not manifest.is_file():
        return
    try:
        payload = _read_json(manifest)
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError):
        return
    payload["intended_state"] = intended_state
    atomic_write_bytes(manifest, (json.dumps(payload, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))


def _snapshot_entries(root: Path) -> dict[str, list[dict]]:
    """Group history snapshots by transaction_id, including legacy manifests."""
    grouped: dict[str, list[dict]] = {}
    history_roots = [path for path in root.rglob(".bioscroll/history") if path.is_dir()]
    for history_root in history_roots:
        for record_dir in sorted(history_root.iterdir()):
            if not record_dir.is_dir():
                continue
            for folder in sorted(record_dir.iterdir()):
                if not folder.is_dir():
                    continue
                info_path = folder / "revision.json"
                record_path = folder / "record.md"
                if not info_path.is_file() or not record_path.is_file():
                    continue
                try:
                    info = _read_json(info_path)
                except (OSError, UnicodeError, json.JSONDecodeError, ValueError):
                    continue
                txn_id = str(info.get("transaction_id", "")).strip()
                if not txn_id:
                    continue
                grouped.setdefault(txn_id, []).append(
                    {
                        "version": folder.name,
                        "record_id": str(info.get("record_id", "")),
                        "operation": str(info.get("operation", "")),
                        "state": str(info.get("state", "committed")),
                        "record_sha256": str(info.get("sha256", "")),
                        "manifest_sha256": str(info.get("manifest_sha256", "")),
                        "path": record_path.as_posix(),
                    }
                )
    return grouped


def list_transactions(root: Path) -> dict[str, object]:
    """List transaction manifests and snapshot-derived transaction IDs."""
    root = root.expanduser().resolve()
    snapshot_groups = _snapshot_entries(root)
    manifests: dict[str, dict] = {}
    txn_dir = txn_directory(root)
    if txn_dir.is_dir():
        for path in sorted(txn_dir.glob("*.json")):
            try:
                payload = _read_json(path)
            except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
                manifests[path.stem] = {
                    "transaction_id": path.stem,
                    "state": "unknown",
                    "source": "manifest",
                    "issues": [{"code": "TRANSACTION_MANIFEST_INVALID", "severity": "error", "message": str(exc)}],
                    "snapshots": [],
                }
                continue
            txn_id = str(payload.get("transaction_id", path.stem))
            manifests[txn_id] = {
                "transaction_id": txn_id,
                "record_path": str(payload.get("record_path", "")),
                "operation": str(payload.get("operation", "")),
                "state": str(payload.get("state", "unknown")),
                "source": "manifest",
                "started_at": str(payload.get("started_at", "")),
                "completed_at": payload.get("completed_at"),
                "snapshots": snapshot_groups.get(txn_id, []),
                "conflicts": list(payload.get("conflicts", [])),
            }

    result: list[dict] = []
    for txn_id, snapshots in snapshot_groups.items():
        if txn_id in manifests:
            continue
        result.append(
            {
                "transaction_id": txn_id,
                "record_path": "",
                "operation": snapshots[0].get("operation", ""),
                "state": snapshots[0].get("state", "unknown"),
                "source": "snapshot",
                "snapshots": snapshots,
                "conflicts": [],
            }
        )
    result.extend(manifests.values())
    result.sort(key=lambda item: str(item.get("started_at") or item["transaction_id"]))
    return {"schema_version": "1.0", "root": str(root), "transactions": result}


def inspect_transaction(record_path: Path, transaction_id: str) -> dict[str, object]:
    """Inspect one interrupted transaction without changing project files."""
    record_path = record_path.expanduser().resolve()
    root = project_root(record_path.parent)
    raw_record = record_path.read_bytes()
    data = raw_record.decode("utf-8")
    fm, _ = parse_frontmatter(data)
    rid = (fm.get("record_id") or "").strip()
    if not RECORD_ID.fullmatch(rid):
        raise ValueError("VALID_RECORD_ID_REQUIRED: inspecting a transaction needs a valid record_id")

    listing = list_transactions(root)
    matches = [item for item in listing["transactions"] if item["transaction_id"] == transaction_id]
    if not matches:
        raise ValueError(f"TRANSACTION_NOT_FOUND: {transaction_id}")
    entry = matches[0]

    marker = final_marker_path(record_path, rid)
    live_marker = _marker_state(marker) if marker.exists() else None
    linked = None
    declared = (fm.get("manifest") or fm.get("manifest_path") or "").strip()
    if declared:
        linked = (record_path.parent / declared).resolve()

    issues: list[dict[str, str]] = []
    live_record_sha = _sha256_bytes(raw_record)
    live_marker_sha = live_marker["sha256"] if live_marker is not None else ""
    live_manifest_sha = hashlib.sha256(linked.read_bytes()).hexdigest() if linked and linked.is_file() else ""
    live = {
        "record_sha256": live_record_sha,
        "marker_sha256": live_marker_sha,
        "manifest_sha256": live_manifest_sha,
    }

    if entry["source"] == "manifest":
        manifest_path = txn_directory(root) / f"{transaction_id}.json"
        manifest = _read_json(manifest_path)
        intended = manifest.get("intended_state", {})
        pre = manifest.get("pre_state", {})
        matches_pre = _state_matches(live, pre)
        matches_intended = _state_matches(live, intended)
        if matches_intended:
            live_matches = "intended"
        elif matches_pre:
            live_matches = "pre"
        else:
            live_matches = "neither"
            issues.append({
                "code": "TRANSACTION_CONFLICT",
                "severity": "error",
                "message": "Live record, marker, or manifest differs from both pre-state and intended state.",
            })
        pre_available = any(
            str(snapshot.get("record_sha256", "")) == str(pre.get("record_sha256", ""))
            for snapshot in entry.get("snapshots", [])
        )
        rollback_possible = bool(pre.get("record_sha256")) and pre_available and live_matches in {"pre", "intended"}
        # A finalize or amend transaction is complete only after its marker exists.
        complete_possible = matches_intended and bool(str(intended.get("marker_sha256", "")).strip())
    else:
        issues.append({
            "code": "TRANSACTION_MANIFEST_MISSING",
            "severity": "warning",
            "message": "Legacy snapshot-only transaction cannot be rolled back or completed from a manifest.",
        })
        rollback_possible = False
        complete_possible = False
        live_matches = ""
        pre = {}
        intended = {}

    return {
        "schema_version": "1.0",
        "root": str(root),
        "record": str(record_path),
        "record_id": rid,
        "transaction_id": transaction_id,
        "operation": entry.get("operation", ""),
        "state": entry.get("state", "unknown"),
        "source": entry["source"],
        "live": live,
        "live_matches": live_matches,
        "pre_state": pre,
        "intended_state": intended,
        "snapshots": entry.get("snapshots", []),
        "issues": issues,
        "rollback_possible": rollback_possible,
        "complete_possible": complete_possible,
    }


def _state_matches(live: dict[str, str], state: dict) -> bool:
    return (
        str(live.get("record_sha256", "")) == str(state.get("record_sha256", ""))
        and str(live.get("marker_sha256", "")) == str(state.get("marker_sha256", ""))
        and str(live.get("manifest_sha256", "")) == str(state.get("manifest_sha256", ""))
    )


def _apply_rollback(inspection: dict[str, object]) -> list[str]:
    record_path = Path(inspection["record"])
    root = project_root(record_path.parent)
    txn_id = inspection["transaction_id"]
    pre = inspection["pre_state"]
    snapshots = inspection["snapshots"]
    pre_snapshots = [item for item in snapshots if item.get("record_sha256") == pre.get("record_sha256")]
    if not pre_snapshots:
        raise ValueError("TRANSACTION_CONFLICT: pre-transaction snapshot is unavailable; refusing rollback")
    source = Path(pre_snapshots[0]["path"])
    if not source.is_file():
        raise ValueError("TRANSACTION_CONFLICT: pre-transaction snapshot file is missing")
    record_bytes = source.read_bytes()
    atomic_write_bytes(record_path, record_bytes)

    marker_b64 = str(pre.get("marker_bytes_b64", ""))
    rid = str(inspection["record_id"])
    marker = final_marker_path(record_path, rid)
    if marker_b64:
        atomic_write_bytes(marker, base64.b64decode(marker_b64))
    else:
        remove_final_marker(record_path, rid)

    # Keep the ledger status aligned with the restored pre-transaction record.
    # A ledger problem must not leave the record half-rolled back or abort the
    # recovery after the record and marker were already restored.
    from bio_scroll.records.workspace import sync_status

    warnings: list[str] = []
    fm, _ = parse_frontmatter(record_path.read_text(encoding="utf-8"))
    try:
        sync_status(root, rid, str(fm.get("status", "")))
    except (OSError, ValueError) as exc:
        warnings.append(f"Ledger status was not synchronized: {exc}")
    update_transaction_state(root, txn_id, "aborted")
    for snapshot in snapshots:
        _mark_snapshot_state(Path(snapshot["path"]), "aborted")
    return warnings


def _mark_snapshot_state(record_snapshot: Path, state: str) -> None:
    info_path = record_snapshot.parent / "revision.json"
    if not info_path.is_file():
        return
    try:
        info = _read_json(info_path)
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError):
        return
    info["state"] = state
    atomic_write_bytes(info_path, (json.dumps(info, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))


def rollback_transaction(record_path: Path, transaction_id: str, *, apply: bool = False) -> dict[str, object]:
    inspection = inspect_transaction(record_path, transaction_id)
    if inspection["source"] != "manifest":
        raise ValueError("TRANSACTION_MANIFEST_MISSING: legacy snapshot-only transactions cannot be rolled back")
    if inspection.get("live_matches") == "neither":
        raise ValueError("TRANSACTION_CONFLICT: live files differ from both pre-state and intended state")
    if not inspection["rollback_possible"]:
        raise ValueError("TRANSACTION_CONFLICT: pre-transaction state is unavailable")
    if apply:
        inspection["warnings"] = _apply_rollback(inspection)
        inspection["state"] = "aborted"
    inspection["action"] = "rollback"
    inspection["applied"] = apply
    return inspection


def complete_transaction(record_path: Path, transaction_id: str, *, apply: bool = False) -> dict[str, object]:
    inspection = inspect_transaction(record_path, transaction_id)
    if inspection["source"] != "manifest":
        raise ValueError("TRANSACTION_MANIFEST_MISSING: legacy snapshot-only transactions cannot be completed")
    if not inspection["complete_possible"]:
        raise ValueError("TRANSACTION_NOT_COMPLETABLE: live state does not match the intended committed state")
    if apply:
        root = project_root(record_path.parent)
        update_transaction_state(root, transaction_id, "committed", completed=True)
        for snapshot in inspection["snapshots"]:
            _mark_snapshot_state(Path(snapshot["path"]), "committed")
        inspection["state"] = "committed"
    inspection["action"] = "complete"
    inspection["applied"] = apply
    return inspection
