#!/usr/bin/env python3
"""Check for a newer bio-scroll release and optionally install it.

The update source defaults to the configured GitHub repository. If the
network, GitHub CLI, authentication, or release asset cannot be reached, the
script reports that the check failed and returns a non-zero status instead of
claiming the local copy is current.

Usage:
    python scripts/update_skill.py --check
    python scripts/update_skill.py --apply
    python scripts/update_skill.py --cleanup-legacy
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
    # 2.0 prefers the minimal Agent asset. The legacy pattern keeps upgrades
    # from pre-2.0 releases working without downloading the source/bench pack.
    for pattern in ("bio-scroll-*-agent.zip", "bio-scroll-*-release.zip"):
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
                pattern,
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if list(dest.glob(pattern)):
            break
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
    zips = sorted(dest.glob("bio-scroll-*-agent.zip")) or sorted(dest.glob("bio-scroll-*-release.zip"))
    if not zips:
        raise RuntimeError("Minimal Agent or legacy release archive was not downloaded")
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


PACK_SNAPSHOT = re.compile(r"^pack-validation-\d+\.\d+\.\d+\.json$")


def is_stale_pack_snapshot(rel: Path) -> bool:
    """Structural eval snapshots are release artifacts, not user data."""
    return len(rel.parts) == 3 and rel.parts[:2] == ("evals", "results") and bool(PACK_SNAPSHOT.match(rel.parts[2]))


def prune_stale_pack_snapshots(stage: Path, version: str) -> None:
    """Keep only the current pack-validation snapshot in an install stage."""
    results = stage / "evals" / "results"
    if not results.is_dir():
        return
    current = f"pack-validation-{version}.json"
    for path in results.glob("pack-validation-*.json"):
        if path.name != current:
            path.unlink()


RETIRED_DEVELOPMENT_FILES = {
    "bio_scroll/release/build.py",
    "bio_scroll/release/json_check.py",
    "bio_scroll/release/links.py",
    "scripts/build_release.py",
    "scripts/check_evals.py",
    "scripts/check_json.py",
    "scripts/check_links.py",
    "scripts/benchmark_project.py",
    "docs/eval-evidence.md",
    "assets/eval-run.schema.json",
    "assets/eval-evidence.schema.json",
}
LEGACY_MANIFEST_VERSION = "1.10.1"


def is_retired_development_file(rel: Path) -> bool:
    posix = rel.as_posix()
    return (
        posix in RETIRED_DEVELOPMENT_FILES
        or rel.parts[0] in {"tests", "evals", "bench"}
        or posix.startswith("docs/benchmarks/")
    )


def _remove_empty_parents(path: Path, root: Path) -> None:
    """Remove empty directories left behind by a retired file."""
    parent = path.parent
    while parent != root and parent.is_dir():
        try:
            parent.rmdir()
        except OSError:
            break
        parent = parent.parent


def prune_retired_development_files(target: Path, stage: Path, copy: bool = True) -> set[str]:
    """Retire unmodified official 1.x development files during a 2.0 update.

    Only files authenticated by the previous install inventory or a bundled
    legacy manifest are removed.  Unknown files, private behavior results, and
    locally modified files remain.
    """
    previous = official_hashes(target)
    retired = set()
    for rel, expected in previous.items():
        path = Path(rel)
        source = target / path
        if not is_retired_development_file(path) or not source.is_file():
            continue
        if expected != _sha256(source):
            continue
        retired.add(rel)
        if copy:
            staged = stage / path
            staged.unlink(missing_ok=True)
            _remove_empty_parents(staged, stage)
    return retired


def cleanup_retired_development_files(target: Path, *, dry_run: bool = False) -> list[str]:
    """Remove untouched official 1.x development files from a live install.

    This is the explicit repair path for an installation that was first
    replaced by the legacy 1.10.1 updater.  That updater writes a 2.x inventory
    containing only the new whitelist, so the stale development files are no
    longer visible through ``whitelist_files``.  The bundled 1.10.1 manifest
    still authenticates them; unknown, private, and locally modified files are
    left untouched.
    """
    removed: list[str] = []
    for rel, expected in sorted(official_hashes(target).items()):
        path = Path(rel)
        if path.is_absolute() or ".." in path.parts:
            continue
        source = target / path
        if not is_retired_development_file(path) or not source.is_file() or source.is_symlink():
            continue
        if expected != _sha256(source):
            continue
        removed.append(rel)
        if not dry_run:
            source.unlink()
            _remove_empty_parents(source, target)
    if removed and not dry_run and (target / INSTALL_INVENTORY).exists():
        write_install_inventory(target)
    return removed


def preserve_local_files(target: Path, stage: Path, copy: bool = True) -> list[str]:
    """Copy local-only files into the stage and return what was preserved.

    ``copy=False`` lists the same files without touching the stage, which keeps
    a dry run read-only.
    """
    preserved: list[str] = []
    for path in sorted(target.rglob("*")):
        rel = path.relative_to(target)
        if any(part in SKIP_TREES for part in rel.parts):
            continue
        if path.is_symlink():
            raise RuntimeError(f"Review local symlink before update: {rel}")
        if not path.is_file() or path.suffix in {".pyc", ".pyo"}:
            continue
        if is_stale_pack_snapshot(rel):
            continue
        dest = stage / rel
        private = (
            rel.as_posix() == "assets/institution/config.json"
            or rel.as_posix().startswith("assets/institution/templates/")
            or rel.as_posix() == LOCAL_INVENTORY
        )
        if dest.exists() and not private:
            continue
        if copy:
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, dest)
        preserved.append(rel.as_posix())
    return preserved


INSTALL_INVENTORY = ".bioscroll/install-manifest.json"


def _current_version(root: Path) -> str:
    version_file = root / "VERSION"
    return version_file.read_text(encoding="utf-8").strip() if version_file.is_file() else "0.0.0"


def build_install_inventory(root: Path, files: set[str]) -> dict[str, object]:
    entries = []
    for rel in sorted(files):
        path = root / rel
        if not path.is_file():
            continue
        entries.append({
            "path": rel,
            "sha256": _sha256(path),
            "size_bytes": path.stat().st_size,
        })
    return {
        "schema_version": "1.0",
        "version": _current_version(root),
        "files": entries,
    }


def read_install_inventory(root: Path) -> dict[str, object] | None:
    path = root / INSTALL_INVENTORY
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def _inventory_hashes(data: dict[str, object]) -> dict[str, dict[str, object]]:
    files = data.get("files")
    if not isinstance(files, list):
        return {}
    result = {}
    for entry in files:
        if isinstance(entry, dict) and isinstance(entry.get("path"), str):
            result[entry["path"]] = entry
    return result


def read_legacy_manifest(version: str) -> dict[str, str]:
    """Return official pre-2.0 file hashes bundled with the updater.

    The old release archives did not contain an install inventory.  A small
    committed manifest lets the updater distinguish an untouched official
    file from a local edit without guessing.
    """
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        return {}
    path = Path(__file__).with_name(f"legacy-{version}.json")
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return {}
    files = data.get("files") if isinstance(data, dict) else None
    if not isinstance(files, dict):
        return {}
    return {
        relative: digest
        for relative, digest in files.items()
        if isinstance(relative, str)
        and isinstance(digest, str)
        and re.fullmatch(r"[0-9a-f]{64}", digest)
    }


def official_hashes(root: Path) -> dict[str, str]:
    """Return hashes for files known to belong to the installed release."""
    inventory = _inventory_hashes(read_install_inventory(root) or {})
    if inventory:
        hashes = {
            relative: entry["sha256"]
            for relative, entry in inventory.items()
            if isinstance(entry.get("sha256"), str)
        }
        # A legacy 1.10.1 updater overwrites the inventory with only the new
        # whitelist.  Keep the old manifest as an authentication source for
        # files that the inventory no longer mentions, so a later --apply or
        # --cleanup-legacy can still retire them safely.
        for relative, digest in read_legacy_manifest(LEGACY_MANIFEST_VERSION).items():
            hashes.setdefault(relative, digest)
        return hashes
    return read_legacy_manifest(read_local_version(root))


def whitelist_files(root: Path) -> set[str]:
    """Expand scripts/release-files.txt into the relative files a release ships."""
    whitelist = root / "scripts" / "release-files.txt"
    if not whitelist.is_file():
        return set()
    files: set[str] = set()
    for line in whitelist.read_text(encoding="utf-8").splitlines():
        name = line.strip()
        if not name:
            continue
        rel = Path(name)
        path = root / rel
        if path.is_dir():
            for child in path.rglob("*"):
                if not child.is_file() or "__pycache__" in child.parts or child.suffix in {".pyc", ".pyo"}:
                    continue
                child_rel = child.relative_to(root)
                if child_rel.parts[:2] == ("evals", "results"):
                    current_snapshot = f"pack-validation-{_current_version(root)}.json"
                    if child.name.lower() not in {"template.md", "behavior-template.json", current_snapshot}:
                        continue
                files.add(child_rel.as_posix())
        elif path.is_file():
            files.add(rel.as_posix())
    return files


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def release_diff(stage: Path, target: Path) -> dict[str, object]:
    """Describe what an install would add, retire, overwrite, or preserve.

    ``removed`` only contains files that are both official and safe to retire
    as development-only files.  An old official file that is not in the new
    release is preserved unless it is explicitly classified as retired; this
    keeps the dry-run report aligned with what ``install_skill`` actually does.
    """
    new_files = whitelist_files(stage)
    old_files = whitelist_files(target)
    common = new_files & old_files
    official = official_hashes(target)
    changed: list[str] = []
    overwritten: list[str] = []
    modified_official: list[str] = []
    unchanged = 0
    for rel in sorted(common):
        old_hash = _sha256(target / rel)
        if _sha256(stage / rel) == old_hash:
            unchanged += 1
            continue
        changed.append(rel)
        expected = official.get(rel)
        if expected and old_hash != expected:
            modified_official.append(rel)
        else:
            overwritten.append(rel)

    removed: list[str] = []
    removed_modified: list[str] = []
    preserved: list[str] = []
    for rel in sorted(old_files - new_files):
        old_hash = _sha256(target / rel)
        expected = official.get(rel)
        if expected and old_hash != expected:
            removed_modified.append(rel)
        if expected and old_hash == expected and is_retired_development_file(Path(rel)):
            removed.append(rel)
        else:
            preserved.append(rel)

    return {
        "added": sorted(new_files - old_files),
        "removed": removed,
        "removed_modified": removed_modified,
        "changed": changed,
        "modified": modified_official,
        "modified_official": modified_official,
        "overwritten": overwritten,
        "preserved": preserved,
        "unchanged": unchanged,
        "total": len(new_files),
    }


def prune_old_backups(target: Path, keep: int) -> list[tuple[str, int]]:
    """Delete all but the newest ``keep`` backup directories beside target."""
    if keep < 0:
        raise RuntimeError("--prune-backups must be zero or greater")
    pattern = re.compile(rf"^{re.escape(target.name)}\.backup-(\d+)$")
    backups: list[tuple[int, Path]] = []
    for entry in target.parent.iterdir():
        match = pattern.match(entry.name)
        if match and entry.is_dir() and not entry.is_symlink():
            backups.append((int(match.group(1)), entry))
    backups.sort()
    victims = backups if keep == 0 else backups[:-keep]
    removed: list[tuple[str, int]] = []
    for _, path in victims:
        size = sum(item.stat().st_size for item in path.rglob("*") if item.is_file())
        shutil.rmtree(path)
        removed.append((path.name, size))
    return removed


def print_dry_run(
    target: Path,
    version: str,
    diff: dict[str, object],
    preserved: list[str],
    backup_hint: str,
) -> None:
    added = diff["added"]
    removed = diff["removed"]
    changed = diff["changed"]
    modified = diff["modified"]
    overwritten = diff["overwritten"]
    retired_or_preserved = diff["preserved"]
    print(f"Dry run: would install v{version} into {target}")
    print(
        f"Release files: {diff['total']} (added {len(added)}, retired {len(removed)}, "
        f"overwritten {len(overwritten)}, modified official {len(modified)}, "
        f"changed {len(changed)}, unchanged {diff['unchanged']})"
    )
    labels = (
        ("add", added),
        ("retire", removed),
        ("overwrite", overwritten),
        ("modified official", modified),
        ("preserve old", retired_or_preserved),
    )
    for label, items in labels:
        for rel in items[:10]:
            print(f"  {label}: {rel}")
        if len(items) > 10:
            print(f"  {label}: ... and {len(items) - 10} more")
    if modified:
        print(
            "WARNING: locally modified official files were detected. "
            "The update will stop before changing this installation unless "
            "--accept-official-overwrites is supplied."
        )
    preserved_set = set(retired_or_preserved)
    local_only = [rel for rel in preserved if rel not in preserved_set]
    unknown = [rel for rel in local_only if not is_known_local(Path(rel))]
    print(f"Local files kept: {len(local_only) - len(unknown)} known, {len(unknown)} unknown")
    for rel in unknown:
        print(f"  keep: {rel}")
    print(f"Backup would be created at: {backup_hint}")
    print("Dry run only. Nothing was changed.")


def verify_stage(stage: Path) -> None:
    """Refuse to swap in a stage that is missing files every install needs."""
    if not (stage / "VERSION").exists():
        raise RuntimeError("Staged update is missing VERSION")
    missing = [name for name in REQUIRED_FILES if not (stage / name).exists()]
    if missing:
        raise RuntimeError("Staged update is missing required files: " + ", ".join(missing))


def write_install_inventory(root: Path) -> None:
    files = whitelist_files(root) - {INSTALL_INVENTORY}
    inventory = build_install_inventory(root, files)
    sidecar = root / INSTALL_INVENTORY
    sidecar.parent.mkdir(parents=True, exist_ok=True)
    sidecar.write_text(
        json.dumps(inventory, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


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


def install_skill(
    source_root: Path,
    target: Path,
    *,
    dry_run: bool = False,
    prune_backups: int | None = None,
    version: str | None = None,
    accept_official_overwrites: bool = False,
) -> list[str]:
    """Install source_root over target, preserving local files; return unknown ones."""
    if target.resolve().is_relative_to(source_root.resolve()) or source_root.resolve().is_relative_to(target.resolve()):
        raise RuntimeError("Installation and staging directories must be separate")
    if (target / ".git").exists():
        raise RuntimeError("A Git checkout must be updated through version control")
    target.parent.mkdir(parents=True, exist_ok=True)
    version = version or read_local_version(source_root)
    backup = target.parent / f"{target.name}.backup-{time.time_ns()}"
    preserved: list[str] = []
    with tempfile.TemporaryDirectory(dir=target.parent, prefix=".bio-stage-") as tmp:
        stage = Path(tmp) / "install"
        shutil.copytree(source_root, stage, ignore=make_ignore_install(source_root))
        # Check the release itself before merging local files, so a broken
        # release cannot be masked by leftover copies in the live directory.
        verify_stage(stage)
        prune_stale_pack_snapshots(stage, version)
        diff = release_diff(stage, target) if target.exists() else None
        if diff and diff["modified"]:
            names = ", ".join(diff["modified"][:10])
            more = "" if len(diff["modified"]) <= 10 else f" (and {len(diff['modified']) - 10} more)"
            if not accept_official_overwrites and not dry_run:
                raise RuntimeError(
                    "Locally modified official files would be overwritten: "
                    f"{names}{more}. Move customizations to .local files or re-run with "
                    "--accept-official-overwrites; the pre-update backup retains the old bytes."
                )
            if accept_official_overwrites:
                print(
                    "Warning: replacing locally modified official files; "
                    f"the pre-update backup retains their old bytes: {names}{more}"
                )
        if target.exists():
            preserved = preserve_local_files(target, stage, copy=not dry_run)
            retired = prune_retired_development_files(target, stage, copy=not dry_run)
            preserved = [rel for rel in preserved if rel not in retired]
            if retired and diff is not None:
                diff["removed"] = sorted(set(diff["removed"]) | retired)
                diff["preserved"] = [rel for rel in diff["preserved"] if rel not in retired]
        if dry_run:
            unknown = [rel for rel in preserved if not is_known_local(Path(rel))]
            if diff is None:
                print(f"Dry run: would create a new installation of v{version} at {target}")
                print(f"Release files: {len(whitelist_files(stage))}")
                print("Dry run only. Nothing was changed.")
            else:
                hint = str(target.parent / f"{target.name}.backup-<timestamp>")
                print_dry_run(target, version, diff, preserved, hint)
            return unknown
        moved = target.exists()
        if moved:
            target.rename(backup)
        try:
            stage.rename(target)
            post_install_smoke(target)
            write_install_inventory(target)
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
    if prune_backups is not None:
        try:
            removed = prune_old_backups(target, prune_backups)
        except Exception as exc:
            print(f"Update installed, but backup pruning failed: {exc}", file=sys.stderr)
        else:
            if removed:
                print(f"Pruned {len(removed)} old backup(s):")
                for name, size in removed:
                    print(f"  - {name} ({size} bytes)")
            else:
                print("No backup directories were pruned.")
    return unknown


def apply_update(
    repo: str,
    tag: str,
    install_dir: Path,
    *,
    dry_run: bool = False,
    prune_backups: int | None = None,
    accept_official_overwrites: bool = False,
) -> None:
    with tempfile.TemporaryDirectory(prefix="bio-scroll-update-") as tmp:
        tmp_path = Path(tmp)
        zip_path, checksum_path = download_release(repo, tag, tmp_path)
        verify_checksum(zip_path, checksum_path)
        source_root = extract_skill_root(zip_path, tmp_path / "extracted")
        if read_local_version(source_root) != tag.lstrip("vV"):
            raise RuntimeError("Downloaded VERSION differs from release tag")
        install_skill(
            source_root,
            install_dir,
            dry_run=dry_run,
            prune_backups=prune_backups,
            version=tag.lstrip("vV"),
            accept_official_overwrites=accept_official_overwrites,
        )


def print_legacy_cleanup(removed: list[str], *, dry_run: bool = False) -> None:
    if not removed:
        print("No untouched official 1.x development files were found.")
        return
    verb = "Would retire" if dry_run else "Retired"
    print(f"{verb} {len(removed)} untouched official 1.x development file(s).")
    for rel in removed[:10]:
        print(f"  - {rel}")
    if len(removed) > 10:
        print(f"  ... and {len(removed) - 10} more")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check or install the latest bio-scroll release")
    parser.add_argument("--repo", default=DEFAULT_REPO, help="GitHub owner/repository")
    parser.add_argument("--install-dir", default=str(SKILL_DIR), help="Skill directory to update")
    parser.add_argument("--check", action="store_true", help="Only check for a newer release")
    parser.add_argument("--apply", action="store_true", help="Download and install the newer release")
    parser.add_argument(
        "--cleanup-legacy",
        action="store_true",
        help="Remove untouched official 1.x development files from the installed tree",
    )
    parser.add_argument("--dry-run", action="store_true", help="Show what an update would change without installing")
    parser.add_argument(
        "--accept-official-overwrites",
        action="store_true",
        help="Allow replacing locally modified official files after keeping a backup",
    )
    parser.add_argument(
        "--prune-backups",
        type=int,
        metavar="N",
        help="Keep the newest N backup directories; alone, prune without updating",
    )
    parser.add_argument("--verbose", action="store_true", help="Print failure details when the update check cannot complete")
    args = parser.parse_args(argv)

    if args.dry_run and args.check:
        parser.error("--dry-run and --check cannot be combined")
    if args.accept_official_overwrites and args.check:
        parser.error("--accept-official-overwrites cannot be combined with --check")
    if args.cleanup_legacy and (
        args.check or args.apply or args.accept_official_overwrites or args.prune_backups is not None
    ):
        parser.error("--cleanup-legacy cannot be combined with update or backup-pruning flags")
    if args.prune_backups is not None and (args.dry_run or args.check):
        parser.error("--prune-backups cannot be combined with --dry-run or --check")

    install_dir = Path(args.install_dir).expanduser().resolve()
    local_version = read_local_version(install_dir)
    if args.cleanup_legacy:
        if not install_dir.is_dir():
            print(f"Install directory does not exist: {install_dir}", file=sys.stderr)
            return 1
        removed = cleanup_retired_development_files(install_dir, dry_run=args.dry_run)
        print_legacy_cleanup(removed, dry_run=args.dry_run)
        return 0
    if args.prune_backups is not None and not args.apply:
        removed = prune_old_backups(install_dir, args.prune_backups)
        if removed:
            print(f"Pruned {len(removed)} backup(s); kept the newest {args.prune_backups}.")
        else:
            print(f"No backup directories pruned; the keep limit of {args.prune_backups} is already satisfied.")
        return 0

    try:
        remote_tag = remote_latest_tag(args.repo)
        remote_version = remote_tag.lstrip("vV")
        if not is_newer(remote_version, local_version):
            if version_tuple(local_version) > version_tuple(remote_version):
                print(f"Local version v{local_version} is ahead of the latest release {remote_tag}.")
            else:
                print(f"Already on the latest version: {remote_tag}")
            if args.apply:
                removed = cleanup_retired_development_files(install_dir, dry_run=args.dry_run)
                print_legacy_cleanup(removed, dry_run=args.dry_run)
            return 0
        print(f"Update available: {remote_tag} (current: v{local_version})")
        if args.check:
            return 0
        if args.dry_run:
            apply_update(args.repo, remote_tag, install_dir, dry_run=True)
            return 0
        if args.apply:
            apply_update(
                args.repo,
                remote_tag,
                install_dir,
                prune_backups=args.prune_backups,
                accept_official_overwrites=args.accept_official_overwrites,
            )
            return 0
        print("Re-run with --apply to install this update.")
        return 0
    except BrokenPipeError:
        # Downstream of a closed pipe should not print a traceback or failure banner.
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
