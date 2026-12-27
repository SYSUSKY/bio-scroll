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
from contextlib import nullcontext
from pathlib import Path

from bio_scroll.core.frontmatter import RECORD_ID, parse_frontmatter
from bio_scroll.core.lifecycle import (
    atomic_write_bytes,
    final_marker_path,
    remove_final_marker,
)
from bio_scroll.records.workspace import project_lock, project_root, sync_status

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


def _load_transaction_manifest(root: Path, transaction_id: str) -> tuple[Path, dict]:
    manifest = txn_directory(root) / f"{transaction_id}.json"
    if not manifest.is_file():
        raise ValueError(f"TRANSACTION_MANIFEST_MISSING: {transaction_id}")
    try:
        payload = _read_json(manifest)
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
        raise ValueError(f"TRANSACTION_MANIFEST_INVALID: {manifest.name}: {exc}") from exc
    return manifest, payload


def update_transaction_state(root: Path, transaction_id: str, state: str, *, completed: bool = False) -> None:
    """Update a transaction manifest, failing loudly when it cannot be confirmed."""
    if state not in VALID_STATES:
        raise ValueError("TRANSACTION_STATE_INVALID: invalid transaction state")
    manifest, payload = _load_transaction_manifest(root, transaction_id)
    payload["state"] = state
    if completed:
        payload["completed_at"] = dt.datetime.now(dt.UTC).isoformat()
    atomic_write_bytes(manifest, (json.dumps(payload, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))


def update_transaction_intended(root: Path, transaction_id: str, intended_state: dict) -> None:
    """Fill the intended post-transaction state after the lifecycle transition completes."""
    manifest, payload = _load_transaction_manifest(root, transaction_id)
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


def committed_versions(root: Path) -> dict[str, list[tuple[str, str]]]:
    """Index history references by project-relative record path."""
    grouped: dict[str, list[tuple[str, str]]] = {}
    for path in sorted(txn_directory(root).glob("*.json")):
        try:
            payload = _read_json(path)
        except (OSError, ValueError):
            continue
        if payload.get("state") != "committed":
            continue
        relative = str(payload.get("record_path", "")).replace("\\", "/")
        refs = payload.get("snapshots", [])
        if not isinstance(refs, list):
            continue
        for ref in refs:
            if isinstance(ref, dict) and ref.get("version"):
                grouped.setdefault(relative, []).append(
                    (str(payload.get("transaction_id", path.stem)), str(ref["version"]))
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


def _checked_revision(manifest: dict, snapshots: list[dict], role: str, rid: str) -> bytes:
    """Return exactly the bytes authenticated by the revision and transaction."""
    refs = manifest.get("snapshots")
    if not isinstance(refs, list):
        raise ValueError("TRANSACTION_CONFLICT: missing snapshot references")
    refs = [ref for ref in refs if isinstance(ref, dict) and ref.get("role") == role]
    if len(refs) != 1:
        raise ValueError(f"TRANSACTION_CONFLICT: expected one {role} snapshot reference")
    ref = refs[0]
    matches = [item for item in snapshots if item["version"] == ref.get("version") and item["record_id"] == rid]
    if len(matches) != 1:
        raise ValueError(f"TRANSACTION_CONFLICT: missing or ambiguous {role} snapshot")
    item = matches[0]
    state = manifest["pre_state" if role == "pre" else "intended_state"]
    path = Path(item["path"])
    data = path.read_bytes()
    if not (_sha256_bytes(data) == item["record_sha256"] == ref.get("record_sha256") == state.get("record_sha256")):
        raise ValueError(f"TRANSACTION_CONFLICT: {role} snapshot checksum mismatch")
    digest = ref.get("manifest_sha256", "")
    if digest != item["manifest_sha256"] or (digest and (
        digest != state.get("manifest_sha256") or digest != _sha256_file(path.parent / "manifest.json")
    )):
        raise ValueError(f"TRANSACTION_CONFLICT: {role} manifest snapshot checksum mismatch")
    return data


def _pre_marker(pre: dict) -> bytes:
    try:
        raw = base64.b64decode(str(pre.get("marker_bytes_b64", "")), validate=True)
    except ValueError as exc:
        raise ValueError("TRANSACTION_CONFLICT: invalid pre-transaction marker") from exc
    if (_sha256_bytes(raw) if raw else "") != pre.get("marker_sha256", ""):
        raise ValueError("TRANSACTION_CONFLICT: pre-transaction marker checksum mismatch")
    return raw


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
        operation = manifest.get("operation")
        rollback_possible = complete_possible = False
        try:
            if manifest.get("record_path") != _relative(root, record_path):
                raise ValueError("TRANSACTION_CONFLICT: transaction belongs to another record path")
            pre_available = bool(_checked_revision(manifest, entry["snapshots"], "pre", rid))
            _pre_marker(pre)
            rollback_possible = pre_available and live_matches in {"pre", "intended"}
        except (OSError, ValueError) as exc:
            issues.append({"code": "TRANSACTION_CONFLICT", "severity": "error", "message": str(exc)})
        if operation == "finalize":
            try:
                post_available = bool(_checked_revision(manifest, entry["snapshots"], "post", rid))
                complete_possible = post_available and matches_intended and bool(live_marker_sha)
            except (OSError, ValueError) as exc:
                issues.append({"code": "TRANSACTION_CONFLICT", "severity": "error", "message": str(exc)})
        elif operation == "amend":
            complete_possible = matches_intended and live_marker is None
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
    rid = str(inspection["record_id"])
    manifest = _read_json(txn_directory(root) / f"{txn_id}.json")
    record_bytes = _checked_revision(manifest, snapshots, "pre", rid)
    marker_bytes = _pre_marker(pre)
    marker = final_marker_path(record_path, rid)
    previous = record_path.read_bytes()
    if _sha256_bytes(previous) != inspection["live"]["record_sha256"]:
        raise ValueError("TRANSACTION_CONFLICT: record changed during recovery")
    atomic_write_bytes(record_path, record_bytes)
    try:
        if marker_bytes:
            atomic_write_bytes(marker, marker_bytes)
        else:
            remove_final_marker(record_path, rid)
    except OSError:
        atomic_write_bytes(record_path, previous)
        raise

    # Keep the ledger status aligned with the restored pre-transaction record.
    # A ledger problem must not leave the record half-rolled back or abort the
    # recovery after the record and marker were already restored.
    warnings: list[str] = []
    fm, _ = parse_frontmatter(record_bytes.decode("utf-8"))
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
    with project_lock(project_root(record_path.parent)) if apply else nullcontext():
        return _rollback(record_path, transaction_id, apply)


def _rollback(record_path: Path, transaction_id: str, apply: bool) -> dict[str, object]:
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
    with project_lock(project_root(record_path.parent)) if apply else nullcontext():
        return _complete(record_path, transaction_id, apply)


def _complete(record_path: Path, transaction_id: str, apply: bool) -> dict[str, object]:
    inspection = inspect_transaction(record_path, transaction_id)
    if inspection["source"] != "manifest":
        raise ValueError("TRANSACTION_MANIFEST_MISSING: legacy snapshot-only transactions cannot be completed")
    if not inspection["complete_possible"]:
        raise ValueError("TRANSACTION_NOT_COMPLETABLE: live state does not match the intended committed state")
    if apply:
        root = project_root(record_path.parent)
        fm, _ = parse_frontmatter(record_path.read_text(encoding="utf-8"))
        sync_status(root, inspection["record_id"], fm.get("status", ""))
        for snapshot in inspection["snapshots"]:
            _mark_snapshot_state(Path(snapshot["path"]), "committed")
        update_transaction_state(root, transaction_id, "committed", completed=True)
        inspection["state"] = "committed"
    inspection["action"] = "complete"
    inspection["applied"] = apply
    return inspection
