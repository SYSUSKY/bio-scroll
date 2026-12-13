#!/usr/bin/env python3
"""Build a clean, tested bio-scroll release archive.

The script stages a copy of the skill, runs validation and regression tests,
removes Python caches, creates a ZIP archive with SHA-256 checksum, then
repeats validation and tests from an extracted copy.
"""
from __future__ import annotations

import argparse
import hashlib
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from bio_scroll.core.paths import SKILL_DIR as SOURCE_ROOT

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

DEFAULT_OUTPUT = SOURCE_ROOT / "release-dist"
PUBLIC_FILES = "scripts/release-files.txt"
EXCLUDE_SUFFIXES = {".pyc", ".pyo"}
# Finder metadata has no suffix (``Path('.DS_Store').suffix`` is empty), so it
# is matched by name instead of being listed in EXCLUDE_SUFFIXES.
EXCLUDE_NAMES = {".DS_Store"}
# Paths that must never be distributed, even if someone adds them to the
# whitelist by mistake. The whitelist decides what ships; this list vetoes.
PRIVATE_DIRS = (
    "records/",
    "experiments/",
    "plans/",
    "data/",
    "analysis/",
    ".bioscroll/",
    ".bioscroll-record.lock/",
    "assets/institution/templates/",
)
PRIVATE_FILES = {
    "lab-ledger.csv",
    "data-manifest.json",
    "references/institution/lab-inventory.local.md",
    "assets/institution/templates",
}
PRIVATE_NAME_PARTS = {"id_rsa", "id_dsa", "id_ecdsa", "id_ed25519", ".netrc", ".git-credentials", "credentials.json"}
PRIVATE_SUFFIXES = {".env", ".key", ".pem", ".p12", ".pfx", ".keystore"}
PUBLIC_EVAL_RESULTS = {"template.md", "behavior-template.json"}
PACK_SNAPSHOT = re.compile(r"^pack-validation-(\d+)\.(\d+)\.(\d+)\.json$")
ARCHIVE_FILE_MODE = 0o644
PUBLIC_CONFIG = "{\n  \"institution\": \"示例机构\",\n  \"org_line\": \"\",\n  \"font_body\": \"宋体\",\n  \"font_heading\": \"宋体\",\n  \"size_body\": 12,\n  \"size_title\": 16,\n  \"line_spacing\": 1.5,\n  \"margin_cm\": {\n    \"top\": 2.54,\n    \"bottom\": 2.54,\n    \"left\": 3.17,\n    \"right\": 3.17\n  },\n  \"show_header\": false,\n  \"show_page_number\": false,\n  \"footer_text\": \"\",\n  \"templates_dir\": \"templates\",\n  \"extra_fields\": {}\n}\n"


def run(command: list[str], cwd: Path) -> None:
    completed = subprocess.run(command, cwd=cwd, capture_output=True, text=True, encoding="utf-8", check=False)
    if completed.stdout:
        print(completed.stdout)
    if completed.stderr:
        print(completed.stderr, file=sys.stderr)
    if completed.returncode != 0:
        raise RuntimeError(f"Command failed in {cwd}: {' '.join(command)}")


def private_reason(name: str) -> str | None:
    """Return why a whitelist entry is private, or None when it may ship."""
    posix = name.replace("\\", "/").strip("/")
    lowered = posix.lower()
    filename = posix.rsplit("/", 1)[-1].lower()
    version_file = SOURCE_ROOT / "VERSION"
    current_version = version_file.read_text(encoding="utf-8").strip() if version_file.is_file() else ""
    if posix.startswith("evals/results/"):
        match = PACK_SNAPSHOT.match(filename)
        public = filename in PUBLIC_EVAL_RESULTS or (
            bool(match) and filename == f"pack-validation-{current_version}.json"
        )
        if not public:
            return "reviewed model results or private evaluation evidence are never distributed"
    if posix == "assets/institution/templates/.gitkeep":
        return None
    if (
        posix in PRIVATE_FILES
        or filename == "lab-inventory.local.md"
        or any(posix == folder.rstrip("/") or posix.startswith(folder) for folder in PRIVATE_DIRS)
    ):
        return "private lab data or templates are never distributed"
    if lowered in PRIVATE_NAME_PARTS or filename in PRIVATE_NAME_PARTS or filename.startswith(".env"):
        return "credential-like files are never distributed"
    if any(filename.endswith(suffix) for suffix in PRIVATE_SUFFIXES):
        return "credential-like files are never distributed"
    return None


def clean_copy(source: Path, destination: Path) -> None:
    names = (source / PUBLIC_FILES).read_text(encoding="utf-8").splitlines()
    destination.mkdir(parents=True, exist_ok=False)
    for name in names:
        rel = Path(name)
        if not name or rel.is_absolute() or ".." in rel.parts or not (source / rel).resolve().is_relative_to(source.resolve()):
            raise RuntimeError(f"Invalid release entry: {name}")
        reason = private_reason(name)
        if reason:
            raise RuntimeError(f"Release whitelist entry is private ({reason}): {name}")
        if name.startswith("assets/institution/templates/") and rel.name != ".gitkeep":
            raise RuntimeError("Private templates are never distributed")
        source_path = source / rel
        if source_path.is_symlink():
            raise RuntimeError(f"Release input contains a symlink: {name}")
        if not source_path.exists():
            raise RuntimeError(f"Release whitelist entry is missing from source: {name}")
        if source_path.is_dir():
            for child in sorted(source_path.rglob("*")):
                child_rel = child.relative_to(source)
                child_posix = child_rel.as_posix()
                # Directory entries are not copied; only files can leak content.
                if not child.is_file():
                    if child.is_symlink():
                        raise RuntimeError(f"Release input contains a symlink: {child_posix}")
                    continue
                if child.is_symlink():
                    raise RuntimeError(f"Release input contains a symlink: {child_posix}")
                if "__pycache__" in child.parts or child.name in EXCLUDE_NAMES or child.suffix in EXCLUDE_SUFFIXES:
                    continue
                # Directory entries in the whitelist must not smuggle private
                # files: apply the same veto to every child path.
                child_reason = private_reason(child_posix)
                if child_reason:
                    raise RuntimeError(f"Release input contains a private file ({child_reason}): {child_posix}")
                child_target = destination / child_rel
                child_target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(child, child_target)
                shutil.copymode(child, child_target)
            continue
        target = destination / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if name == "assets/institution/config.json":
            target.write_text(PUBLIC_CONFIG, encoding="utf-8", newline="\n")
        else:
            shutil.copyfile(source_path, target)
            shutil.copymode(source_path, target)


def clean_caches(root: Path) -> None:
    for path in root.rglob("__pycache__"):
        shutil.rmtree(path, ignore_errors=True)
    for suffix in EXCLUDE_SUFFIXES:
        for path in root.rglob(f"*{suffix}"):
            path.unlink(missing_ok=True)
    for name in EXCLUDE_NAMES:
        for path in root.rglob(name):
            path.unlink(missing_ok=True)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def test_skill(skill_dir: Path) -> None:
    run([sys.executable, "scripts/validate_configs.py"], skill_dir)
    run([sys.executable, "scripts/check_evals.py"], skill_dir)
    run([sys.executable, "scripts/check_links.py"], skill_dir)
    run([sys.executable, "scripts/check_json.py"], skill_dir)
    run([sys.executable, "-m", "compileall", "-q", "scripts", "bio_scroll"], skill_dir)
    run([sys.executable, "-m", "unittest", "discover", "-s", "tests"], skill_dir)
    run([sys.executable, "tests/run_regression.py"], skill_dir)


def create_zip(staging_root: Path, zip_path: Path) -> None:
    if zip_path.exists():
        zip_path.unlink()
    files = sorted(
        (path for path in staging_root.rglob("*") if path.is_file()),
        key=lambda path: path.relative_to(staging_root).as_posix(),
    )
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for file in files:
            arcname = Path("bio-scroll") / file.relative_to(staging_root)
            info = zipfile.ZipInfo(arcname.as_posix(), date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            # Normalize member modes explicitly so Windows and Linux checkouts
            # produce the same archive metadata and SHA-256.
            info.external_attr = ARCHIVE_FILE_MODE << 16
            archive.writestr(info, file.read_bytes())


def build_release(version: str, output_dir: Path) -> Path:
    expected = (SOURCE_ROOT / "VERSION").read_text(encoding="utf-8").strip()
    if version.removeprefix("v") != expected:
        raise RuntimeError(f"Release name and VERSION disagree ({expected})")
    output_dir.mkdir(parents=True, exist_ok=True)
    tag = f"v{version}" if not version.startswith("v") else version
    with tempfile.TemporaryDirectory(prefix="bio-scroll-release-") as tmp:
        staging = Path(tmp) / "bio-scroll"
        clean_copy(SOURCE_ROOT, staging)
        test_skill(staging)
        clean_caches(staging)

        zip_path = output_dir / f"bio-scroll-{tag}-release.zip"
        create_zip(staging, zip_path)
        checksum_path = output_dir / f"bio-scroll-{tag}-release.zip.sha256"
        checksum_path.write_text(
            f"{sha256_file(zip_path)}  {zip_path.name}\n",
            encoding="utf-8",
        )

        with tempfile.TemporaryDirectory(prefix="bio-scroll-release-verify-") as verify_tmp:
            with zipfile.ZipFile(zip_path) as archive:
                archive.extractall(verify_tmp)
            verify_root = Path(verify_tmp) / "bio-scroll"
            test_skill(verify_root)

    print(f"Release archive: {zip_path}")
    print(f"Checksum file: {checksum_path}")
    print(f"SHA-256: {sha256_file(zip_path)}")
    return zip_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Build a tested bio-scroll release archive")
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
