#!/usr/bin/env python3
"""Build a clean, tested bio-record release archive.

The script stages a copy of the skill, runs validation and regression tests,
removes Python caches, creates a ZIP archive with SHA-256 checksum, then
repeats validation and tests from an extracted copy.
"""
from __future__ import annotations

import argparse
import hashlib
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

SOURCE_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = SOURCE_ROOT / "release-dist"
EXCLUDE_DIRS = {
    ".git",
    ".github",
    "__pycache__",
    "release-dist",
    "build",
    "dist",
    ".venv",
    "venv",
}
EXCLUDE_SUFFIXES = {".pyc", ".pyo", ".DS_Store"}


def run(command: list[str], cwd: Path) -> None:
    completed = subprocess.run(command, cwd=cwd, capture_output=True, text=True, check=False)
    if completed.stdout:
        print(completed.stdout)
    if completed.stderr:
        print(completed.stderr, file=sys.stderr)
    if completed.returncode != 0:
        raise RuntimeError(f"Command failed in {cwd}: {' '.join(command)}")


def clean_copy(source: Path, destination: Path) -> None:
    if destination.exists():
        shutil.rmtree(destination)
    destination.mkdir(parents=True, exist_ok=True)
    for item in source.iterdir():
        if item.name in EXCLUDE_DIRS:
            continue
        target = destination / item.name
        if item.is_dir():
            shutil.copytree(item, target, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo", ".DS_Store"))
        elif item.suffix not in EXCLUDE_SUFFIXES:
            shutil.copy2(item, target)


def clean_caches(root: Path) -> None:
    for path in root.rglob("__pycache__"):
        shutil.rmtree(path, ignore_errors=True)
    for suffix in EXCLUDE_SUFFIXES:
        for path in root.rglob(f"*{suffix}"):
            path.unlink(missing_ok=True)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def test_skill(skill_dir: Path) -> None:
    run([sys.executable, "scripts/validate_configs.py"], skill_dir)
    run([sys.executable, "-m", "compileall", "-q", "scripts"], skill_dir)
    run([sys.executable, "tests/run_regression.py"], skill_dir)


def create_zip(staging_root: Path, zip_path: Path) -> None:
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as archive:
        for file in staging_root.rglob("*"):
            if file.is_file():
                archive.write(file, arcname=Path("bio-record") / file.relative_to(staging_root))


def build_release(version: str, output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    tag = f"v{version}" if not version.startswith("v") else version
    with tempfile.TemporaryDirectory(prefix="bio-record-release-") as tmp:
        staging = Path(tmp) / "bio-record"
        clean_copy(SOURCE_ROOT, staging)
        test_skill(staging)
        clean_caches(staging)

        zip_path = output_dir / f"bio-record-{tag}-release.zip"
        create_zip(staging, zip_path)
        checksum_path = output_dir / f"bio-record-{tag}-release.zip.sha256"
        checksum_path.write_text(
            f"{sha256_file(zip_path)}  {zip_path.name}\n",
            encoding="utf-8",
        )

        with tempfile.TemporaryDirectory(prefix="bio-record-release-verify-") as verify_tmp:
            with zipfile.ZipFile(zip_path) as archive:
                archive.extractall(verify_tmp)
            verify_root = Path(verify_tmp) / "bio-record"
            test_skill(verify_root)

    print(f"Release archive: {zip_path}")
    print(f"Checksum file: {checksum_path}")
    print(f"SHA-256: {sha256_file(zip_path)}")
    return zip_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Build a tested bio-record release archive")
    parser.add_argument("--version", help="Release version; defaults to VERSION file")
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT), help="Release output directory")
    args = parser.parse_args()

    version = args.version or (SOURCE_ROOT / "VERSION").read_text(encoding="utf-8").strip()
    output_dir = Path(args.output_dir).expanduser().resolve()
    try:
        build_release(version, output_dir)
    except RuntimeError as exc:
        print(f"Release build failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
