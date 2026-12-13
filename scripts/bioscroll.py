#!/usr/bin/env python3
"""Local project commands. Existing record and export commands remain available."""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import difflib
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import zipfile

from record_io import record_files, RECORD_ID, parse_frontmatter
from new_record import LEDGER_HEADER

BASE = Path(__file__).resolve().parent


def snapshot(path: Path, author: str, reason: str) -> Path:
    if not author.strip() or not reason.strip():
        raise ValueError("Specify author and reason")
    data = path.read_bytes()
    fm, _ = parse_frontmatter(data.decode("utf-8"))
    rid = fm.get("record_id", "")
    if not RECORD_ID.fullmatch(rid):
        raise ValueError("Valid record_id required")
    now = dt.datetime.now(dt.timezone.utc)
    folder = path.parent / ".bioscroll" / "history" / rid / now.strftime("%Y%m%dT%H%M%S%fZ")
    folder.mkdir(parents=True, exist_ok=False)
    (folder / "record.md").write_bytes(data)
    info = {"author": author, "reason": reason, "time_utc": now.isoformat(),
            "record_id": rid, "status": fm.get("status"), "source": path.name,
            "sha256": hashlib.sha256(data).hexdigest()}
    (folder / "revision.json").write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    return folder / "record.md"


def backup(root: Path, output: Path) -> None:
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
    seen, rows = set(), []
    for path, fm in records:
        rid = fm.get("record_id", "")
        if not RECORD_ID.fullmatch(rid) or rid in seen:
            raise ValueError(f"Invalid or duplicate record_id at {path}")
        seen.add(rid)
        title = next((line[2:].strip().split("——", 1)[-1] for line in
                      path.read_text(encoding="utf-8").splitlines() if line.startswith("# ")), "")
        rows.append([rid, fm.get("date"), fm.get("experiment_type"), title, fm.get("recorder"),
                     fm.get("status"), path.relative_to(directory).as_posix(), ""])
    with output.open("x", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(LEDGER_HEADER)
        writer.writerows(rows)


def run(argv: list[str]) -> int:
    if argv and argv[0] in {"new", "export", "word", "manifest"}:
        script = {"new": "new_record", "export": "export_metadata",
                  "word": "build_docx", "manifest": "manifest"}[argv[0]]
        return subprocess.call([sys.executable, str(BASE / (script + ".py")), *argv[1:]])
    parser = argparse.ArgumentParser(description="BioScroll projects. Also use new, export, word or manifest --help.")
    sub = parser.add_subparsers(dest="cmd", required=True)
    for cmd in ("init", "list", "search", "validate", "rebuild", "backup"):
        p = sub.add_parser(cmd)
        p.add_argument("directory", type=Path)
        if cmd == "search":
            p.add_argument("query")
        if cmd == "validate":
            p.add_argument("--json", action="store_true")
        if cmd in ("backup", "rebuild"):
            p.add_argument("--out", type=Path, required=True)
    p = sub.add_parser("snapshot")
    p.add_argument("record", type=Path)
    p.add_argument("--author", required=True)
    p.add_argument("--reason", required=True)
    p = sub.add_parser("diff")
    p.add_argument("before", type=Path)
    p.add_argument("after", type=Path)
    p = sub.add_parser("restore")
    p.add_argument("archive", type=Path)
    p.add_argument("destination", type=Path)
    args = parser.parse_args(argv)
    if args.cmd == "init":
        for name in ["experiments", "plans", "data", "analysis"]:
            (args.directory / name).mkdir(parents=True, exist_ok=True)
    elif args.cmd == "snapshot":
        print(snapshot(args.record, args.author, args.reason))
    elif args.cmd == "diff":
        a, b = args.before, args.after
        print("\n".join(difflib.unified_diff(a.read_text(encoding="utf-8").splitlines(),
              b.read_text(encoding="utf-8").splitlines(), str(a), str(b), lineterm="")))
    elif args.cmd == "backup":
        backup(args.directory, args.out)
    elif args.cmd == "restore":
        restore(args.archive, args.destination)
    else:
        if not args.directory.is_dir():
            raise ValueError("Missing record directory")
        records = list(record_files(args.directory))
        if args.cmd == "validate":
            if not records:
                print('{"passed":false,"records":[],"error":"NO_RECORDS"}' if args.json else "No records")
                return 1
            flags = ["--strict"] + (["--json"] if args.json else [])
            return subprocess.call([sys.executable, str(BASE / "check_record.py"), *flags,
                                    *(str(path) for path, _ in records)])
        if args.cmd == "rebuild":
            rebuild(args.directory, records, args.out)
        else:
            for path, fm in records:
                if args.cmd == "search" and args.query.casefold() not in path.read_text(encoding="utf-8").casefold():
                    continue
                print(f"{fm.get('record_id', '-')}\t{fm.get('status', '-')}\t{path}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(run(sys.argv[1:]))
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        raise SystemExit(str(exc))
