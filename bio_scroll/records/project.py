"""Project-level backup, restore, and ledger rebuild helpers."""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import json
import zipfile
from pathlib import Path

from bio_scroll.core.frontmatter import RECORD_ID
from bio_scroll.records.workspace import LEDGER_HEADER, PROJECT_DIRS

BACKUP_MANIFEST = "backup-manifest.json"
BACKUP_SCHEMA = "1.0"


def init_project(directory: Path) -> dict:
    """Create the project layout and an empty ledger without overwriting files."""
    root = Path(directory).expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    for name in PROJECT_DIRS:
        (root / name).mkdir(exist_ok=True)
    ledger = root / "lab-ledger.csv"
    created = not ledger.exists()
    if created:
        with ledger.open("x", encoding="utf-8-sig", newline="") as handle:
            csv.writer(handle).writerow(LEDGER_HEADER)
    return {
        "root": str(root),
        "ledger": str(ledger),
        "ledger_created": created,
    }


def _sha256_stream(handle) -> str:
    digest = hashlib.sha256()
    for chunk in iter(lambda: handle.read(1024 * 1024), b""):
        digest.update(chunk)
    return digest.hexdigest()


def backup(root: Path, output: Path) -> None:
    """Create a ZIP backup outside the project root with a per-file manifest."""
    root, output = root.resolve(), output.resolve()
    if not root.is_dir() or output.is_relative_to(root):
        raise ValueError("Use a project directory and a new archive outside it")
    if (root / BACKUP_MANIFEST).exists():
        raise ValueError(f"Project already contains reserved file: {BACKUP_MANIFEST}")
    members = sorted(root.rglob("*"))
    files = [path for path in members if path.is_file()]
    if any(path.is_symlink() for path in members):
        raise ValueError("Review symbolic links before creating a project backup")
    entries = []
    with zipfile.ZipFile(output, "x", zipfile.ZIP_DEFLATED) as archive:
        for path in files:
            relative = path.relative_to(root).as_posix()
            info = zipfile.ZipInfo(relative)
            info.compress_type = zipfile.ZIP_DEFLATED
            digest = hashlib.sha256()
            size = 0
            with path.open("rb") as source, archive.open(info, "w", force_zip64=True) as target:
                for chunk in iter(lambda: source.read(1024 * 1024), b""):
                    digest.update(chunk)
                    target.write(chunk)
                    size += len(chunk)
            entries.append(
                {
                    "path": relative,
                    "size_bytes": size,
                    "sha256": digest.hexdigest(),
                }
            )
        manifest = {
            "schema_version": BACKUP_SCHEMA,
            "created_at": dt.datetime.now(dt.UTC).isoformat(),
            "files": entries,
            "directories": [path.relative_to(root).as_posix() for path in members if path.is_dir()],
        }
        archive.writestr(BACKUP_MANIFEST, json.dumps(manifest, ensure_ascii=False, indent=2))


def _verify_backup_manifest(source: zipfile.ZipFile, names: set[str]) -> list[Path]:
    """Verify an embedded manifest and return the optional directory list."""
    if BACKUP_MANIFEST not in names:
        return []
    try:
        data = json.loads(source.read(BACKUP_MANIFEST).decode("utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"BACKUP_MANIFEST_INVALID: {exc}") from exc
    if not isinstance(data, dict) or data.get("schema_version") != BACKUP_SCHEMA:
        raise ValueError("BACKUP_MANIFEST_INVALID: unsupported schema")
    files = data.get("files")
    if not isinstance(files, list):
        raise ValueError("BACKUP_MANIFEST_INVALID: files must be a list")
    expected: dict[str, dict] = {}
    for row in files:
        if not isinstance(row, dict):
            raise ValueError("BACKUP_MANIFEST_INVALID: file entry must be an object")
        path = row.get("path")
        size = row.get("size_bytes")
        digest = row.get("sha256")
        if not isinstance(path, str) or not path:
            raise ValueError("BACKUP_MANIFEST_INVALID: file path is missing")
        relative = Path(path)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("BACKUP_MANIFEST_INVALID: unsafe file path")
        if not isinstance(size, int) or size < 0 or not isinstance(digest, str) or len(digest) != 64:
            raise ValueError("BACKUP_MANIFEST_INVALID: size or sha256 is malformed")
        expected[relative.as_posix()] = row
    actual = names - {BACKUP_MANIFEST}
    if set(expected) != actual:
        missing = sorted(set(expected) - actual)
        extra = sorted(actual - set(expected))
        raise ValueError(
            "BACKUP_MANIFEST_MISMATCH: "
            f"missing={missing[:3]} extra={extra[:3]}"
        )
    for name, row in expected.items():
        info = source.getinfo(name)
        if row["size_bytes"] != info.file_size:
            raise ValueError(f"BACKUP_SIZE_MISMATCH: {name}")
        with source.open(name) as handle:
            actual_hash = _sha256_stream(handle)
        if actual_hash != row["sha256"].lower():
            raise ValueError(f"BACKUP_HASH_MISMATCH: {name}")
    directories = data.get("directories", [])
    if not isinstance(directories, list):
        raise ValueError("BACKUP_MANIFEST_INVALID: directories must be a list")
    result = []
    file_paths = {Path(name) for name in names}
    for entry in directories:
        if not isinstance(entry, str) or not entry:
            raise ValueError("BACKUP_MANIFEST_INVALID: invalid directory")
        relative = Path(entry)
        if (relative.anchor or not relative.parts or ".." in relative.parts
                or any(p in file_paths for p in (relative, *relative.parents))):
            raise ValueError("BACKUP_MANIFEST_INVALID: invalid directory")
        result.append(relative)
    return result


def restore(archive: Path, dest: Path) -> None:
    """Extract a verified backup into a new directory."""
    dest = Path(dest).expanduser().resolve()
    with zipfile.ZipFile(archive) as source:
        if source.testzip() is not None:
            raise ValueError("Backup failed CRC verification")
        infos = [info for info in source.infolist() if not info.is_dir()]
        names = {info.filename for info in infos}
        if len(infos) != len(names):
            raise ValueError("Backup contains duplicate members")
        for name in names:
            member = Path(name)
            if member.is_absolute() or not (dest / name).resolve().is_relative_to(dest):
                raise ValueError("Invalid backup member")
        directories = _verify_backup_manifest(source, names)
        for relative in directories:
            if not (dest / relative).resolve().is_relative_to(dest):
                raise ValueError("Invalid backup directory")
        dest.mkdir(parents=True, exist_ok=False)
        for relative in directories:
            (dest / relative).mkdir(parents=True, exist_ok=True)
        for info in infos:
            if info.filename == BACKUP_MANIFEST:
                continue
            source.extract(info, dest)



def rebuild(directory: Path, records: list, output: Path) -> None:
    """Rebuild the ledger CSV from discovered records."""
    seen, rows = set(), []
    base = output.parent if directory.resolve().is_relative_to(output.parent.resolve()) else directory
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
                path.resolve().relative_to(base.resolve()).as_posix(),
                "",
            ]
        )
    with output.open("x", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(LEDGER_HEADER)
        writer.writerows(rows)
