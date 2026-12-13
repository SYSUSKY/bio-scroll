"""Record-level revision snapshots."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
from pathlib import Path

from bio_scroll.core.frontmatter import RECORD_ID, parse_frontmatter


def snapshot(path: Path, author: str, reason: str) -> Path:
    """Write an immutable copy of a record and its revision metadata."""
    if not author.strip() or not reason.strip():
        raise ValueError("Specify author and reason")
    data = path.read_bytes()
    fm, _ = parse_frontmatter(data.decode("utf-8"))
    rid = fm.get("record_id", "")
    if not RECORD_ID.fullmatch(rid):
        raise ValueError("Valid record_id required")
    now = dt.datetime.now(dt.timezone.utc)
    history_root = path.parent / ".bioscroll" / "history" / rid
    stamp = now.strftime("%Y%m%dT%H%M%S%fZ")
    folder = history_root / stamp
    collision = 1
    while folder.exists():
        collision += 1
        folder = history_root / f"{stamp}-{collision}"
    folder.mkdir(parents=True, exist_ok=False)
    (folder / "record.md").write_bytes(data)
    info = {
        "author": author,
        "reason": reason,
        "time_utc": now.isoformat(),
        "record_id": rid,
        "status": fm.get("status"),
        "source": path.name,
        "sha256": hashlib.sha256(data).hexdigest(),
    }
    (folder / "revision.json").write_text(
        json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return folder / "record.md"
