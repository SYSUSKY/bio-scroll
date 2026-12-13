#!/usr/bin/env python3
"""Check for a newer bio-scroll release and optionally install it.

The update source defaults to the configured GitHub repository. If the
network, GitHub CLI, authentication, or release asset cannot be reached, the
script reports that the check failed and returns a non-zero status instead of
claiming the local copy is current.

Usage:
    python scripts/update_skill.py --check
    python scripts/update_skill.py --apply
    python scripts/update_skill.py --repo SYSUSKY/bio-scroll --apply
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

from bio_scroll.core.paths import SKILL_DIR

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

DEFAULT_REPO = "SYSUSKY/bio-scroll"
UPDATE_CHECK_FAILED = (
    "Update check could not be completed. Current version: v{version}. "
    "A newer version may exist; check network, authentication, GitHub CLI, and release assets. "
    "Use a browser release download or Git checkout if the CLI cannot run."
)
# Never staged into a live skill directory: version-control metadata and local
# build output belong to the checkout, not to an installed copy.
PACKAGING_EXCLUDES = {".git", ".github", "release-dist", "build", "dist"}
# Trees that never participate in an update: private caches and local venvs.
SKIP_TREES = {".git", "__pycache__", ".venv", "venv"}
# Every installable copy must keep these; a release that drops one is broken.
REQUIRED_FILES = ("VERSION", "SKILL.md", "README.md", "README.en.md", "requirements.txt")
LOCAL_INVENTORY = "references/institution/lab-inventory.local.md"
# Local files that are preserved on purpose and therefore not reported as unknown.
KNOWN_LOCAL_PATHS = {
    "assets/institution/config.json",
    LOCAL_INVENTORY,
}
KNOWN_LOCAL_PREFIXES = (
    "assets/institution/templates/",
    "records/",
    "experiments/",
    "plans/",
    "data/",
    "analysis/",
    ".bioscroll/",
    "release-dist/",
    "build/",
    "dist/",
    ".github/",
)
KNOWN_LOCAL_FILES = {"lab-ledger.csv", "data-manifest.json", ".bioscroll-record.lock"}
# Source files the installer must be able to smoke-test when present.
CLI_ENTRY = "bio_scroll/__main__.py"
CONFIG_VALIDATOR = "scripts/validate_configs.py"


def read_local_version(skill_dir: Path) -> str:
    version_file = skill_dir / "VERSION"
    if not version_file.exists():
        return "0.0.0"
    return version_file.read_text(encoding="utf-8").strip()


def version_tuple(version: str) -> tuple[int, ...]:
    match = re.search(r"(\d+(?:\.\d+)*)", version)
    if not match:
        return (0,)
    numeric = tuple(int(part) for part in match.group(1).split("."))
    candidate = re.fullmatch(r"[-.]?rc(\d+)", version[match.end():], re.IGNORECASE)
    return numeric + ((0, int(candidate[1])) if candidate else (1, 0))


def is_newer(remote: str, local: str) -> bool:
    return version_tuple(remote) > version_tuple(local)


def remote_latest_tag(repo: str) -> str:
    completed = subprocess.run(
        ["gh", "api", f"repos/{repo}/releases?per_page=20"],
        capture_output=True,
        text=True,
        check=False,
    )
    if completed.returncode != 0:
        raise RuntimeError(completed.stderr.strip() or completed.stdout.strip() or "GitHub release list failed")
    releases = json.loads(completed.stdout)
    candidates: list[tuple[tuple[int, ...], str]] = []
    for release in releases:
        if release.get("draft") or release.get("prerelease"):
            continue
        tag = str(release.get("tag_name", "")).strip()
        if tag:
            candidates.append((version_tuple(tag), tag))
    if not candidates:
        raise RuntimeError("No published release was found")
    return max(candidates, key=lambda item: item[0])[1]


def download_release(repo: str, tag: str, dest: Path) -> tuple[Path, Path | None]:
    subprocess.run(
        [
            "gh",
            "release",
            "download",
            tag,
            "--repo",
            repo,
            "--dir",
            str(dest),
            "--pattern",
            "bio-scroll-*-release.zip",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    subprocess.run(
        [
            "gh",
            "release",
            "download",
            tag,
            "--repo",
            repo,
            "--dir",
            str(dest),
            "--pattern",
            "*.sha256",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    zips = sorted(dest.glob("bio-scroll-*-release.zip"))
    if not zips:
        raise RuntimeError("Release archive was not downloaded")
    checksums = sorted(dest.glob("*.sha256"))
    checksum = next((path for path in checksums if path.name == f"{zips[0].name}.sha256"), None)
    if checksum is None and checksums:
        checksum = checksums[0]
    return zips[0], checksum


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_checksum(zip_path: Path, checksum_path: Path | None) -> None:
    if checksum_path is None:
        raise RuntimeError("SHA-256 checksum asset is missing")
    expected = ""
    for line in checksum_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            expected = line.split()[0]
            break
    actual = sha256_file(zip_path)
    if not expected or actual != expected:
        raise RuntimeError("Release archive SHA-256 does not match the checksum asset")


def extract_skill_root(zip_path: Path, dest: Path) -> Path:
    with zipfile.ZipFile(zip_path) as archive:
        root = dest.resolve()
        for member in archive.infolist():
            target = (dest / member.filename).resolve()
            if target != root and root not in target.parents:
                raise RuntimeError(f"Release archive contains an unsafe path: {member.filename}")
        archive.extractall(dest)
    for candidate in dest.rglob("SKILL.md"):
        return candidate.parent
    raise RuntimeError("Extracted archive does not contain a SKILL.md")


def make_ignore_install(source_root: Path):
    """Exclude packaging files and caches from the staged copy.

    Shipped documentation such as README.md is deliberately not excluded: it
    must move forward with the release. Excluding it here used to delete the
    installed README, because the file was neither staged nor preserved.
    """
    source_root = source_root.resolve()

    def ignore_install(path: Path, names: list[str]) -> set[str]:
        ignored: set[str] = set()
        at_root = Path(path).resolve() == source_root
        local_inventory = (source_root / LOCAL_INVENTORY).resolve()
        for name in names:
            candidate = (Path(path) / name).resolve()
            if (
                name == "__pycache__"
                or name.endswith(".pyc")
                or candidate == local_inventory
                or (at_root and name in PACKAGING_EXCLUDES)
            ):
                ignored.add(name)
        return ignored

    return ignore_install


def is_known_local(rel: Path) -> bool:
    """Return True for local files BioScroll preserves on purpose."""
    posix = rel.as_posix()
    return (
        posix in KNOWN_LOCAL_PATHS
        or posix in KNOWN_LOCAL_FILES
        or posix.startswith(KNOWN_LOCAL_PREFIXES)
        or posix.endswith("/lab-inventory.local.md")
    )


def preserve_local_files(target: Path, stage: Path) -> list[str]:
    """Copy local-only files into the stage and return what was preserved."""
    preserved: list[str] = []
    for path in sorted(target.rglob("*")):
        rel = path.relative_to(target)
        if any(part in SKIP_TREES for part in rel.parts):
            continue
        if path.is_symlink():
            raise RuntimeError(f"Review local symlink before update: {rel}")
        if not path.is_file() or path.suffix in {".pyc", ".pyo"}:
            continue
        dest = stage / rel
        private = (
            rel.as_posix() == "assets/institution/config.json"
            or rel.as_posix().startswith("assets/institution/templates/")
            or rel.as_posix() == LOCAL_INVENTORY
        )
        if dest.exists() and not private:
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, dest)
        preserved.append(rel.as_posix())
    return preserved


def verify_stage(stage: Path) -> None:
    """Refuse to swap in a stage that is missing files every install needs."""
    if not (stage / "VERSION").exists():
        raise RuntimeError("Staged update is missing VERSION")
    if not (stage / "SKILL.md").exists():
        return
    missing = [name for name in REQUIRED_FILES if not (stage / name).exists()]
    if missing:
        raise RuntimeError("Staged update is missing required files: " + ", ".join(missing))


def post_install_smoke(target: Path) -> None:
    """Run the installed CLI and config check; raise if either fails."""
    checks = []
    if (target / CLI_ENTRY).exists():
        # The CLI imports python-docx eagerly; without it the package still
        # has to import, so fall back to a dependency-free import check.
        if importlib.util.find_spec("docx") is not None:
            checks.append(([sys.executable, "-m", "bio_scroll", "--help"], "CLI smoke test"))
        else:
            checks.append(([sys.executable, "-c", "import bio_scroll.core.paths"], "package import"))
    if (target / CONFIG_VALIDATOR).exists():
        checks.append(([sys.executable, CONFIG_VALIDATOR], "configuration validation"))
    for command, label in checks:
        completed = subprocess.run(
            command,
            cwd=target,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=120,
            check=False,
        )
        if completed.returncode != 0:
            detail = (completed.stderr or completed.stdout).strip()
            raise RuntimeError(f"Installed {label} failed: {detail}")


def install_skill(source_root: Path, target: Path) -> list[str]:
    """Install source_root over target, preserving local files; return unknown ones."""
    if target.resolve().is_relative_to(source_root.resolve()) or source_root.resolve().is_relative_to(target.resolve()):
        raise RuntimeError("Installation and staging directories must be separate")
    if (target / ".git").exists():
        raise RuntimeError("A Git checkout must be updated through version control")
    target.parent.mkdir(parents=True, exist_ok=True)
    backup = target.parent / f"{target.name}.backup-{time.time_ns()}"
    preserved: list[str] = []
    with tempfile.TemporaryDirectory(dir=target.parent, prefix=".bio-stage-") as tmp:
        stage = Path(tmp) / "install"
        shutil.copytree(source_root, stage, ignore=make_ignore_install(source_root))
        # Check the release itself before merging local files, so a broken
        # release cannot be masked by leftover copies in the live directory.
        verify_stage(stage)
        if target.exists():
            preserved = preserve_local_files(target, stage)
        moved = target.exists()
        if moved:
            target.rename(backup)
        try:
            stage.rename(target)
            post_install_smoke(target)
        except Exception:
            if target.exists():
                shutil.rmtree(target, ignore_errors=True)
            if moved and backup.exists():
                backup.rename(target)
            raise
    unknown = [rel for rel in preserved if not is_known_local(Path(rel))]
    print(f"Installed update to: {target}")
    if unknown:
        print("Preserved local files that are not part of this release:")
        for rel in unknown:
            print(f"  - {rel}")
    if backup.exists():
        print(f"Backup retained at: {backup}")
    return unknown


def apply_update(repo: str, tag: str, install_dir: Path) -> None:
    with tempfile.TemporaryDirectory(prefix="bio-scroll-update-") as tmp:
        tmp_path = Path(tmp)
        zip_path, checksum_path = download_release(repo, tag, tmp_path)
        verify_checksum(zip_path, checksum_path)
        source_root = extract_skill_root(zip_path, tmp_path / "extracted")
        if read_local_version(source_root) != tag.lstrip("vV"):
            raise RuntimeError("Downloaded VERSION differs from release tag")
        install_skill(source_root, install_dir)


def main() -> int:
    parser = argparse.ArgumentParser(description="Check or install the latest bio-scroll release")
    parser.add_argument("--repo", default=DEFAULT_REPO, help="GitHub owner/repository")
    parser.add_argument("--install-dir", default=str(SKILL_DIR), help="Skill directory to update")
    parser.add_argument("--check", action="store_true", help="Only check for a newer release")
    parser.add_argument("--apply", action="store_true", help="Download and install the newer release")
    parser.add_argument("--verbose", action="store_true", help="Print failure details when the update check cannot complete")
    args = parser.parse_args()

    install_dir = Path(args.install_dir).expanduser().resolve()
    local_version = read_local_version(install_dir)

    try:
        remote_tag = remote_latest_tag(args.repo)
        remote_version = remote_tag.lstrip("vV")
        if not is_newer(remote_version, local_version):
            if version_tuple(local_version) > version_tuple(remote_version):
                print(f"Local version v{local_version} is ahead of the latest release {remote_tag}.")
            else:
                print(f"Already on the latest version: {remote_tag}")
            return 0
        print(f"Update available: {remote_tag} (current: v{local_version})")
        if args.check:
            return 0
        if args.apply:
            apply_update(args.repo, remote_tag, install_dir)
            return 0
        print("Re-run with --apply to install this update.")
        return 0
    except Exception as exc:
        if args.apply and not args.check and "remote_tag" in locals():
            print(f"Update could not be installed: {exc}", file=sys.stderr)
        else:
            print(UPDATE_CHECK_FAILED.format(version=local_version))
        if args.verbose:
            print(f"Details: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
