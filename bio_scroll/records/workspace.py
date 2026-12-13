"""Shared project boundaries, ledger and write lock for record commands."""
from __future__ import annotations

import csv
import io
from contextlib import contextmanager
from pathlib import Path

from bio_scroll.core.lifecycle import atomic_write_bytes

LEDGER_NAME = "lab-ledger.csv"
LEDGER_HEADER = ["记录编号", "日期", "实验类型", "实验名称", "实验人", "状态", "文件路径", "备注"]
PROJECT_DIRS = ("experiments", "plans", "data", "analysis")


def project_root(directory: Path) -> Path:
    """Prefer an initialized project over an old ledger inside experiments/."""
    directory = directory.resolve()
    nearest = None
    for parent in (directory, *directory.parents):
        ledger = (parent / LEDGER_NAME).is_file()
        if (parent / "experiments").is_dir() and (
            ledger or all((parent / name).is_dir() for name in PROJECT_DIRS)
        ):
            return parent
        if nearest is None and ledger:
            nearest = parent
    return nearest or directory


@contextmanager
def project_lock(root: Path):
    lock = root / ".bioscroll-record.lock"
    try:
        lock.mkdir()
    except FileExistsError as exc:
        raise ValueError(f"Another writer may be active. Retry, or inspect an abandoned lock: {lock}") from exc
    try:
        yield
    finally:
        lock.rmdir()


def sync_status(root: Path, record_id: str, status: str) -> None:
    """Refresh an existing ledger row while keeping notes and custom columns."""
    path = root / LEDGER_NAME
    if not path.is_file():
        return
    raw = path.read_bytes()
    rows = list(csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline="")))
    if not rows or "记录编号" not in rows[0] or "状态" not in rows[0]:
        return
    key, value = rows[0].index("记录编号"), rows[0].index("状态")
    matches = [r for r in rows[1:] if len(r) > key and r[key].strip() == record_id]
    if not matches:
        return
    if len(matches) != 1 or len(matches[0]) <= value:
        raise ValueError(f"LEDGER_INVALID: check the row for {record_id} before changing status")
    if matches[0][value] == status:
        return
    matches[0][value] = status
    out = io.StringIO(newline="")
    csv.writer(out).writerows(rows)
    encoding = "utf-8-sig" if raw.startswith(b"\xef\xbb\xbf") else "utf-8"
    atomic_write_bytes(path, out.getvalue().encode(encoding))
