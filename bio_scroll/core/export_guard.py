"""Preflight checks shared by record export commands."""
from __future__ import annotations

from pathlib import Path

from bio_scroll.core.frontmatter import parse_frontmatter
from bio_scroll.core.lifecycle import (
    file_sha256,
    final_marker_path,
    manifest_drift,
    read_final_marker,
)


class ExportGuardError(ValueError):
    """A finalized record cannot be exported as a verified final copy."""


def check_exportable(path: Path, *, allow_unverified: bool = False) -> dict[str, object]:
    """Return export status, or block an unverified finalized export by default."""
    record = Path(path).expanduser().resolve()
    text = record.read_text(encoding="utf-8")
    fm, _ = parse_frontmatter(text)
    rid = (fm.get("record_id") or "").strip()
    status = (fm.get("status") or "").strip()
    marker_path = final_marker_path(record, rid) if rid else None
    marker = None
    issues: list[str] = []

    if status != "定稿":
        return {"status": "unfinalized", "fm": fm, "marker": None, "issues": issues}
    if marker_path is None or not marker_path.exists():
        issues.append("FINAL_MARKER_MISSING: finalized record has no final marker")
        if not allow_unverified:
            raise ExportGuardError("; ".join(issues))
        return {"status": "legacy_unverified", "fm": fm, "marker": None, "issues": issues}

    marker = read_final_marker(record, rid)
    if str(marker.get("record_id", "")) != rid:
        issues.append("FINAL_MARKER_INVALID: marker record_id does not match the record")
    if str(marker.get("sha256", "")).lower() != file_sha256(record):
        issues.append("FINAL_HASH_MISMATCH: record bytes do not match the final marker")
    if manifest_drift(record, fm, marker):
        issues.append("FINAL_MANIFEST_MISMATCH: manifest differs from the finalized version")

    if issues and not allow_unverified:
        raise ExportGuardError("; ".join(issues))
    return {
        "status": "unverified_copy" if issues else "verified",
        "fm": fm,
        "marker": marker,
        "issues": issues,
    }
