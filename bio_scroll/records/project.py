"""Project-level backup, restore, and ledger rebuild helpers."""
from __future__ import annotations

import csv
import zipfile
from pathlib import Path

from bio_scroll.core.frontmatter import RECORD_ID
from bio_scroll.records.create import LEDGER_HEADER


def backup(root: Path, output: Path) -> None:
    """Create a ZIP backup outside the project root."""
    root, output = root.resolve(), output.resolve()
    if not root.is_dir() or output.is_relative_to(root):
        raise ValueError("Use a project directory and a new archive outside it")
    files = sorted(root.rglob("*"))
    if any(path.is_symlink() for path in files):
        raise ValueError("Review symbolic links before creating a project backup")
    with zipfile.ZipFile(output, "x", zipfile.ZIP_DEFLATED) as archive:
        for path in files:
            if path.is_file():
                archive.write(path, path.relative_to(root).as_posix())


def restore(archive: Path, dest: Path) -> None:
    """Extract a verified backup into a new directory."""
    dest = dest.resolve()
    with zipfile.ZipFile(archive) as source:
        if source.testzip() is not None:
            raise ValueError("Backup failed CRC verification")
        for name in source.namelist():
            if not (dest / name).resolve().is_relative_to(dest):
                raise ValueError("Invalid backup member")
        dest.mkdir(parents=True, exist_ok=False)
        source.extractall(dest)


def rebuild(directory: Path, records: list, output: Path) -> None:
    """Rebuild the ledger CSV from discovered records."""
    seen, rows = set(), []
    for path, fm in records:
        rid = fm.get("record_id", "")
        if not RECORD_ID.fullmatch(rid) or rid in seen:
            raise ValueError(f"Invalid or duplicate record_id at {path}")
        seen.add(rid)
        title = next(
            (
                line[2:].strip().split("——", 1)[-1]
                for line in path.read_text(encoding="utf-8").splitlines()
                if line.startswith("# ")
            ),
            "",
        )
        rows.append(
            [
                rid,
                fm.get("date"),
                fm.get("experiment_type"),
                title,
                fm.get("recorder"),
                fm.get("status"),
                path.relative_to(directory).as_posix(),
                "",
            ]
        )
    with output.open("x", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(LEDGER_HEADER)
        writer.writerows(rows)
