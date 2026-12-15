#!/usr/bin/env python3
"""Validate Agent and source release archives before publishing.

This is a local preflight, not a replacement for the full CI matrix.  It checks
the contracts that are easy to break during a release: sidecar hashes, the
minimal Agent boundary, the manifest, and the presence/absence of source-only
or private files.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bio_scroll.release import build

AGENT_REQUIRED = (
    "SKILL.md",
    "VERSION",
    "README.md",
    "README.en.md",
    "requirements.txt",
    "scripts/update_skill.py",
    "scripts/release-files.txt",
    "agent-payload-manifest.json",
)
SOURCE_REQUIRED = (
    "VERSION",
    "SKILL.md",
    "README.md",
    "README.en.md",
    "requirements.txt",
    "requirements-dev.txt",
    "scripts/source-release-files.txt",
    "tests/test_migration_200.py",
    "bench/tasks/software-smoke/task.yaml",
    ".github/actions/test-python/action.yml",
    ".github/workflows/ci.yml",
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def check_sidecar(zip_path: Path) -> list[str]:
    sidecar = zip_path.with_name(f"{zip_path.name}.sha256")
    if not sidecar.is_file():
        return [f"missing checksum sidecar: {sidecar.name}"]
    lines = [line.strip() for line in sidecar.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not lines:
        return [f"empty checksum sidecar: {sidecar.name}"]
    expected = lines[0].split()[0]
    actual = sha256_file(zip_path)
    if expected != actual:
        return [f"checksum mismatch for {zip_path.name}: expected {expected}, got {actual}"]
    return []


def compatibility_required(version: str) -> bool:
    """The 1.x updater asset is part of the contract from 2.0.1 onward."""
    match = re.match(r"^(\d+)\.(\d+)\.(\d+)", version.lstrip("vV"))
    if not match:
        return False
    return tuple(int(part) for part in match.groups()) >= (2, 0, 1)


def check_compatibility(agent: Path, compatibility: Path) -> list[str]:
    """Require the legacy asset to be byte-identical to the Agent archive."""
    errors = check_sidecar(compatibility)
    if not agent.is_file():
        return errors
    if compatibility.stat().st_size != agent.stat().st_size or sha256_file(compatibility) != sha256_file(agent):
        errors.append(f"{compatibility.name}: must be byte-identical to {agent.name}")
    return errors


def safe_extract(archive: zipfile.ZipFile, destination: Path) -> None:
    root = destination.resolve()
    for member in archive.infolist():
        target = (destination / member.filename).resolve()
        if target != root and root not in target.parents:
            raise RuntimeError(f"unsafe archive member: {member.filename}")
    archive.extractall(destination)


def check_agent(zip_path: Path, version: str) -> list[str]:
    errors: list[str] = []
    with tempfile.TemporaryDirectory(prefix="bio-scroll-agent-check-") as temporary:
        destination = Path(temporary)
        with zipfile.ZipFile(zip_path) as archive:
            safe_extract(archive, destination)
        roots = list(destination.rglob("SKILL.md"))
        if len(roots) != 1:
            return [f"{zip_path.name}: expected exactly one SKILL.md, found {len(roots)}"]
        root = roots[0].parent
        relative_files = {path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file()}
        for required in AGENT_REQUIRED:
            if required not in relative_files:
                errors.append(f"{zip_path.name}: missing required Agent file {required}")
        version_file = root / "VERSION"
        if version_file.is_file() and version_file.read_text(encoding="utf-8").strip() != version:
            errors.append(f"{zip_path.name}: VERSION does not match {version}")
        errors.extend(f"{zip_path.name}: {error}" for error in build.validate_agent_payload(root))
        manifest_path = root / "agent-payload-manifest.json"
        if manifest_path.is_file():
            try:
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                errors.append(f"{zip_path.name}: invalid Agent manifest: {exc}")
            else:
                if manifest.get("skill_version") != version:
                    errors.append(f"{zip_path.name}: manifest skill_version is not {version}")
                if manifest.get("file_count") != len(manifest.get("files", [])):
                    errors.append(f"{zip_path.name}: manifest file_count does not match files")
    return errors


def check_source(zip_path: Path, version: str) -> list[str]:
    errors: list[str] = []
    version_text = None
    snapshot_text = None
    workflow_text = None
    with zipfile.ZipFile(zip_path) as archive:
        names = {name for name in archive.namelist() if not name.endswith("/")}
        prefixes = {name.split("/", 1)[0] for name in names}
        if len(prefixes) == 1:
            prefix = f"{next(iter(prefixes))}/"
            version_name = f"{prefix}VERSION"
            if version_name in names:
                version_text = archive.read(version_name).decode("utf-8")
            snapshot_name = f"{prefix}evals/results/pack-validation-{version}.json"
            if snapshot_name in names:
                snapshot_text = archive.read(snapshot_name).decode("utf-8")
            workflow_name = f"{prefix}.github/workflows/ci.yml"
            if workflow_name in names:
                workflow_text = archive.read(workflow_name).decode("utf-8")
    prefixes = {name.split("/", 1)[0] for name in names}
    if len(prefixes) != 1:
        return [f"{zip_path.name}: expected one top-level source directory, found {sorted(prefixes)}"]
    prefix = f"{next(iter(prefixes))}/"
    for required in SOURCE_REQUIRED:
        if f"{prefix}{required}" not in names:
            errors.append(f"{zip_path.name}: missing required source file {required}")
    if workflow_text is not None:
        seen_actions: set[str] = set()
        for match in re.finditer(r"uses:\s+\./([^\s#]+)", workflow_text):
            action = match.group(1).strip()
            expected = action if action.endswith((".yml", ".yaml")) else f"{action}/action.yml"
            if expected in seen_actions:
                continue
            seen_actions.add(expected)
            if f"{prefix}{expected}" not in names:
                errors.append(f"{zip_path.name}: missing local Action referenced by workflow: {expected}")
    version_name = f"{prefix}VERSION"
    if version_name not in names:
        errors.append(f"{zip_path.name}: missing VERSION")
    elif version_text is None or version_text.strip() != version:
        errors.append(f"{zip_path.name}: VERSION does not match {version}")
    current_snapshot = f"{prefix}evals/results/pack-validation-{version}.json"
    if current_snapshot not in names:
        errors.append(f"{zip_path.name}: missing current pack snapshot {current_snapshot}")
    elif snapshot_text is None:
        errors.append(f"{zip_path.name}: current pack snapshot could not be read")
    else:
        try:
            snapshot = json.loads(snapshot_text)
        except json.JSONDecodeError as exc:
            errors.append(f"{zip_path.name}: invalid current pack snapshot: {exc}")
        else:
            if snapshot.get("skill_version") != version:
                errors.append(f"{zip_path.name}: pack snapshot skill_version is not {version}")
    for name in sorted(names):
        if name.startswith(f"{prefix}evals/results/pack-validation-") and name != current_snapshot:
            errors.append(f"{zip_path.name}: stale pack snapshot is shipped: {name}")
        if any(part in {"__pycache__"} or name.endswith((".pyc", ".pyo")) for part in name.split("/")):
            errors.append(f"{zip_path.name}: cache file is shipped: {name}")
        if name.startswith((f"{prefix}bench/runs/", f"{prefix}bench/results/", f"{prefix}bench/evidence/", f"{prefix}evals/runs/")):
            errors.append(f"{zip_path.name}: private run evidence is shipped: {name}")
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate local BioScroll release archives")
    parser.add_argument("--dist", default="release-dist", type=Path, help="directory containing release archives")
    parser.add_argument("--version", default=None, help="expected version; defaults to VERSION")
    parser.add_argument("--tag", default=None, help="release tag to compare with VERSION")
    parser.add_argument("--agent", type=Path, help="Agent archive path")
    parser.add_argument("--source", type=Path, help="source archive path")
    parser.add_argument(
        "--compat",
        type=Path,
        help="legacy 1.x compatibility archive; defaults to bio-scroll-v<version>-release.zip",
    )
    args = parser.parse_args(argv)

    version = args.version or (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    if args.tag and args.tag.lstrip("vV") != version:
        print(f"Release check failed: tag {args.tag} does not match VERSION {version}", file=sys.stderr)
        return 1
    dist = args.dist.expanduser().resolve()
    agent = args.agent or dist / f"bio-scroll-v{version}-agent.zip"
    source = args.source or dist / f"bio-scroll-v{version}-source.zip"
    compatibility = args.compat or dist / f"bio-scroll-v{version}-release.zip"
    errors: list[str] = []
    for archive in (agent, source):
        if not archive.is_file():
            errors.append(f"missing archive: {archive}")
            continue
        errors.extend(check_sidecar(archive))
    if agent.is_file():
        errors.extend(check_agent(agent, version))
    if source.is_file():
        errors.extend(check_source(source, version))
    if compatibility.is_file():
        errors.extend(check_compatibility(agent, compatibility))
        errors.extend(check_agent(compatibility, version))
    elif compatibility_required(version):
        errors.append(f"missing compatibility archive: {compatibility}")
    if errors:
        print("Release check failed:", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1
    print(
        f"Release check passed: v{version} Agent, compatibility, and source archives are consistent."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())