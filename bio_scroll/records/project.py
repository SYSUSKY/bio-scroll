"""Project-level backup, restore, and ledger rebuild helpers."""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import json
import os
import shutil
import tempfile
import zipfile
from pathlib import Path

from bio_scroll.core.frontmatter import RECORD_ID
from bio_scroll.records.workspace import LEDGER_HEADER, PROJECT_DIRS, project_lock

BACKUP_MANIFEST = "backup-manifest.json"
BACKUP_SCHEMA = "1.1"
LEGACY_BACKUP_SCHEMAS = {"1.0"}
RUNTIME_LOCK = ".bioscroll-record.lock"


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


def _is_runtime_name(name: str) -> bool:
    """Return True for a write lock or an in-progress transaction directory."""
    parts = Path(name).parts
    return any(
        part == RUNTIME_LOCK or part.startswith((".bioscroll-txn-", ".revision-"))
        for part in parts
    )


def _project_members(root: Path) -> list[Path]:
    members = sorted(
        path for path in root.rglob("*")
        if not _is_runtime_name(path.relative_to(root).as_posix())
    )
    if any(path.is_symlink() for path in members):
        raise ValueError("Review symbolic links before verifying or creating a project backup")
    return members


def backup(root: Path, output: Path) -> None:
    """Create a complete ZIP backup, then atomically publish it."""
    root, output = root.resolve(), output.resolve()
    if not root.is_dir() or output.is_relative_to(root):
        raise ValueError("Use a project directory and a new archive outside it")
    if (root / BACKUP_MANIFEST).exists():
        raise ValueError(f"Project already contains reserved file: {BACKUP_MANIFEST}")
    if output.exists():
        raise FileExistsError(f"Backup already exists: {output}")

    output.parent.mkdir(parents=True, exist_ok=True)
    with project_lock(root):
        members = _project_members(root)
        files = [path for path in members if path.is_file()]

        fd, temp_name = tempfile.mkstemp(
            prefix=f".{output.name}.", suffix=".partial", dir=output.parent
        )
        os.close(fd)
        temp = Path(temp_name)
        try:
            entries = []
            with zipfile.ZipFile(temp, "w", zipfile.ZIP_DEFLATED) as archive:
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
                    "format": "bioscroll-backup",
                    "complete": True,
                    "created_at": dt.datetime.now(dt.UTC).isoformat(),
                    "files": entries,
                    "directories": [
                        path.relative_to(root).as_posix()
                        for path in members
                        if path.is_dir()
                    ],
                }
                archive.writestr(
                    BACKUP_MANIFEST,
                    json.dumps(manifest, ensure_ascii=False, indent=2),
                )

            with zipfile.ZipFile(temp) as archive:
                if archive.testzip() is not None:
                    raise ValueError("Backup failed CRC verification")
                names = {info.filename for info in archive.infolist() if not info.is_dir()}
                _verify_backup_manifest(archive, names)

            if output.exists():
                raise FileExistsError(f"Backup already exists: {output}")
            os.replace(temp, output)
        except BaseException:
            temp.unlink(missing_ok=True)
            raise


def _verify_backup_manifest(
    source: zipfile.ZipFile,
    names: set[str],
    ignored: frozenset[str] = frozenset(),
) -> list[Path]:
    """Verify an embedded manifest and return the optional directory list."""
    if BACKUP_MANIFEST not in names:
        raise ValueError(
            "BACKUP_MANIFEST_MISSING: this archive has no manifest. "
            "Use an explicit legacy restore only after reviewing the file list."
        )
    try:
        data = json.loads(source.read(BACKUP_MANIFEST).decode("utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"BACKUP_MANIFEST_INVALID: {exc}") from exc
    if not isinstance(data, dict) or data.get("schema_version") not in (
        {BACKUP_SCHEMA} | LEGACY_BACKUP_SCHEMAS
    ):
        raise ValueError("BACKUP_MANIFEST_INVALID: unsupported schema")
    if data.get("schema_version") == BACKUP_SCHEMA and data.get("complete") is not True:
        raise ValueError("BACKUP_MANIFEST_INVALID: backup is not marked complete")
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
        if path in ignored or _is_runtime_name(path):
            continue
        if not isinstance(size, int) or size < 0 or not isinstance(digest, str) or len(digest) != 64:
            raise ValueError("BACKUP_MANIFEST_INVALID: size or sha256 is malformed")
        if relative.as_posix() in expected:
            raise ValueError("BACKUP_MANIFEST_INVALID: duplicate file entry")
        expected[relative.as_posix()] = row
    actual = names - {BACKUP_MANIFEST} - set(ignored)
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
        if _is_runtime_name(entry):
            continue
        relative = Path(entry)
        if (relative.anchor or not relative.parts or ".." in relative.parts
                or any(p in file_paths for p in (relative, *relative.parents))):
            raise ValueError("BACKUP_MANIFEST_INVALID: invalid directory")
        result.append(relative)
    return result


def verify_project_backup(root: Path, archive: Path) -> dict:
    """Check one external archive and compare its inventory without extracting it."""
    root, archive = root.resolve(), archive.expanduser().resolve()
    if archive.is_relative_to(root):
        raise ValueError("Choose the backup archive outside the project")
    with zipfile.ZipFile(archive) as source:
        files = [info.filename for info in source.infolist() if not info.is_dir()]
        if len(files) != len(set(files)):
            raise ValueError("Backup contains duplicate members")
        runtime = frozenset(name for name in files if _is_runtime_name(name))
        directories = _verify_backup_manifest(source, set(files), ignored=runtime)
        manifest = json.loads(source.read(BACKUP_MANIFEST))
    members = _project_members(root)
    current = {p.relative_to(root).as_posix(): p for p in members if p.is_file()}
    expected = {
        Path(item["path"]).as_posix(): item["sha256"].lower()
        for item in manifest["files"]
        if not _is_runtime_name(item["path"])
    }
    changed = set(current) ^ set(expected)
    for name in current.keys() & expected.keys():
        with current[name].open("rb") as handle:
            if _sha256_stream(handle) != expected[name]:
                changed.add(name)
    if "directories" in manifest:
        changed.update(
            {path.relative_to(root).as_posix() for path in members if path.is_dir()}
            ^ {path.as_posix() for path in directories if not _is_runtime_name(path.as_posix())}
        )
    return {
        "archive": archive.name, "created_at": manifest.get("created_at", ""),
        "status": "outdated" if changed else "verified",
        "differences": len(changed),
    }


def restore(archive: Path, dest: Path, allow_legacy: bool = False) -> None:
    """Extract a verified backup into a new directory.

    A manifest is mandatory for archives created by current BioScroll versions.
    Legacy archives without a manifest require ``allow_legacy=True`` because
    there is no way to verify their file list or hashes.
    """
    archive, dest = Path(archive).expanduser().resolve(), Path(dest).expanduser().resolve()
    if not archive.is_file():
        raise ValueError(f"BACKUP_NOT_FOUND: {archive}")
    if dest.exists():
        raise FileExistsError(f"Restore destination already exists: {dest}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    temp = Path(tempfile.mkdtemp(prefix=f".{dest.name}.restore-", dir=dest.parent))
    try:
        with zipfile.ZipFile(archive) as source:
            if source.testzip() is not None:
                raise ValueError("Backup failed CRC verification")
            infos = [info for info in source.infolist() if not info.is_dir()]
            names = {info.filename for info in infos}
            if len(infos) != len(names):
                raise ValueError("Backup contains duplicate members")
            for name in names:
                member = Path(name)
                if member.is_absolute() or not (temp / name).resolve().is_relative_to(temp):
                    raise ValueError("Invalid backup member")
            runtime = frozenset(name for name in names if _is_runtime_name(name))
            if runtime:
                print(
                    "[Warning] Skipped runtime lock/transaction entries: "
                    + ", ".join(sorted(runtime))
                    + ". Review the source archive before restoring; stale locks or "
                    "in-progress transaction directories should not be treated as records."
                )
            if BACKUP_MANIFEST not in names:
                if not allow_legacy:
                    raise ValueError(
                        "BACKUP_MANIFEST_MISSING: this is an unverified legacy archive. "
                        "Review its contents, then rerun restore with --allow-legacy."
                    )
                directories = []
            else:
                directories = _verify_backup_manifest(
                    source, names, ignored=runtime
                )
            for relative in directories:
                if not (temp / relative).resolve().is_relative_to(temp):
                    raise ValueError("Invalid backup directory")
            for relative in directories:
                (temp / relative).mkdir(parents=True, exist_ok=True)
            for info in infos:
                if info.filename == BACKUP_MANIFEST or info.filename in runtime:
                    continue
                source.extract(info, temp)
        if dest.exists():
            raise FileExistsError(f"Restore destination already exists: {dest}")
        os.replace(temp, dest)
    except BaseException:
        shutil.rmtree(temp, ignore_errors=True)
        raise



def rebuild(directory: Path, records: list, output: Path) -> None:
    """Rebuild the ledger CSV from discovered records."""
    seen, rows = set(), []
    base = output.parent if directory.resolve().is_relative_to(output.parent.resolve()) else directory
    for record in records:
        if hasattr(record, "title"):
            path, fm = record.path, record.fm
            title = record.title()
        else:
            path, fm = record
            title = next(
                (
                    line[2:].strip().split("——", 1)[-1]
                    for line in path.read_text(encoding="utf-8").splitlines()
                    if line.startswith("# ")
                ),
                "",
            )
        rid = fm.get("record_id", "")
        if not RECORD_ID.fullmatch(rid) or rid in seen:
            raise ValueError(f"Invalid or duplicate record_id at {path}")
        seen.add(rid)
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
