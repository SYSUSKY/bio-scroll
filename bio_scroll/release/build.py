#!/usr/bin/env python3
"""Build deterministic minimal-Agent and complete source release archives.

Source archives run the complete development suite. Agent archives instead run
runtime-only smoke checks after tests, evals, bench, oracles, verifiers, and
caches have been removed. The two verification paths are deliberately distinct.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from bio_scroll.core.paths import SKILL_DIR as SOURCE_ROOT
from bio_scroll.release import json_check, links

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

DEFAULT_OUTPUT = SOURCE_ROOT / "release-dist"
PUBLIC_FILES = "scripts/release-files.txt"
SOURCE_FILES = "scripts/source-release-files.txt"
EXCLUDE_SUFFIXES = {".pyc", ".pyo"}
EXCLUDE_NAMES = {".DS_Store"}
PRIVATE_DIRS = (
    "records/",
    "experiments/",
    "plans/",
    "data/",
    "analysis/",
    ".bioscroll/",
    ".bioscroll-record.lock/",
    "assets/institution/templates/",
    "bench/runs/",
    "bench/results/",
    "bench/evidence/",
    "bench/output/",
    "evals/runs/",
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
AGENT_MANIFEST = "agent-payload-manifest.json"
AGENT_EXACT_EXCLUDES = {
    "bio_scroll/release/build.py",
    "bio_scroll/release/json_check.py",
    "bio_scroll/release/links.py",
    "scripts/build_release.py",
    "scripts/check_evals.py",
    "scripts/check_json.py",
    "scripts/check_links.py",
    "scripts/benchmark_project.py",
    "docs/eval-evidence.md",
}
AGENT_PREFIX_EXCLUDES = ("tests/", "evals/", "bench/", "docs/benchmarks/")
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
        return "private lab data, local run evidence, or templates are never distributed"
    if lowered in PRIVATE_NAME_PARTS or filename in PRIVATE_NAME_PARTS or filename.startswith(".env"):
        return "credential-like files are never distributed"
    if any(filename.endswith(suffix) for suffix in PRIVATE_SUFFIXES):
        return "credential-like files are never distributed"
    return None


def agent_exclude_reason(name: str) -> str | None:
    posix = name.replace("\\", "/").strip("/")
    if posix in AGENT_EXACT_EXCLUDES or posix.startswith(AGENT_PREFIX_EXCLUDES):
        return "development-only tests, evaluation, benchmark, or release tooling"
    if any(part in {"oracle", "verifier", "__pycache__"} for part in Path(posix).parts):
        return "oracle, verifier, or cache content"
    return None


def _copy_release_file(source: Path, target: Path) -> None:
    """Copy a release file with canonical LF endings for known text types."""
    data = source.read_bytes()
    if (
        source.suffix.lower() in {".py", ".md", ".json", ".txt", ".yaml", ".yml", ".toml", ".cff", ".cfg", ".ini", ".sh"}
        or source.name in {"VERSION", "requirements.txt", ".gitignore", ".gitattributes", "LICENSE"}
    ) and b"\x00" not in data:
        data = data.replace(b"\r\n", b"\n")
    target.write_bytes(data)
    shutil.copymode(source, target)


def clean_copy(source: Path, destination: Path, whitelist: str = PUBLIC_FILES, package_type: str = "agent") -> None:
    """Copy a whitelist while applying private-data and package-boundary vetoes."""
    if package_type not in {"agent", "source"}:
        raise ValueError("package_type must be agent or source")
    names = (source / whitelist).read_text(encoding="utf-8").splitlines()
    destination.mkdir(parents=True, exist_ok=False)
    for raw_name in names:
        name = raw_name.strip()
        if not name:
            continue
        rel = Path(name)
        if rel.is_absolute() or ".." in rel.parts or not (source / rel).resolve().is_relative_to(source.resolve()):
            raise RuntimeError(f"Invalid release entry: {name}")
        reason = private_reason(name)
        if reason:
            raise RuntimeError(f"Release whitelist entry is private ({reason}): {name}")
        source_path = source / rel
        # Excluded directories still need a recursive privacy scan: dropping an
        # eval directory must never hide an unknown behavior result or secret.
        if package_type == "agent" and source_path.is_file() and agent_exclude_reason(name):
            continue
        if name.startswith("assets/institution/templates/") and rel.name != ".gitkeep":
            raise RuntimeError("Private templates are never distributed")
        if source_path.is_symlink():
            raise RuntimeError(f"Release input contains a symlink: {name}")
        if not source_path.exists():
            raise RuntimeError(f"Release whitelist entry is missing from source: {name}")
        if source_path.is_dir():
            for child in sorted(source_path.rglob("*")):
                child_rel = child.relative_to(source)
                child_posix = child_rel.as_posix()
                if not child.is_file():
                    if child.is_symlink():
                        raise RuntimeError(f"Release input contains a symlink: {child_posix}")
                    continue
                if child.is_symlink():
                    raise RuntimeError(f"Release input contains a symlink: {child_posix}")
                if "__pycache__" in child.parts or child.name in EXCLUDE_NAMES or child.suffix in EXCLUDE_SUFFIXES:
                    continue
                child_reason = private_reason(child_posix)
                if child_reason:
                    raise RuntimeError(f"Release input contains a private file ({child_reason}): {child_posix}")
                if package_type == "agent" and agent_exclude_reason(child_posix):
                    continue
                child_target = destination / child_rel
                child_target.parent.mkdir(parents=True, exist_ok=True)
                _copy_release_file(child, child_target)
            continue
        target = destination / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if name == "assets/institution/config.json":
            target.write_text(PUBLIC_CONFIG, encoding="utf-8", newline="\n")
        else:
            _copy_release_file(source_path, target)


def clean_caches(root: Path) -> None:
    for path in sorted(root.rglob("__pycache__"), reverse=True):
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


def _license_for(relative: str) -> str:
    if relative.startswith("assets/protocol-library/"):
        return "see docs/NOTICE.md and assets/protocol-library license metadata"
    if relative.endswith((".py", ".json", ".yaml", ".yml", ".toml")) or relative in {"VERSION", "requirements.txt", "requirements-dev.txt"}:
        return "Apache-2.0"
    return "CC-BY-4.0"


def _runtime_required(relative: str) -> bool:
    if relative.startswith(("bio_scroll/", "assets/", "references/")):
        return not relative.endswith(".md") or relative.startswith(("references/", "assets/protocol-library/corpus/"))
    if relative.startswith("scripts/"):
        return relative.endswith(".py") or relative == PUBLIC_FILES
    if relative.startswith("agents/"):
        return True
    return relative in {"SKILL.md", "VERSION", "requirements.txt"}


def _payload_entries(root: Path) -> list[dict[str, object]]:
    entries = []
    # Sort by the POSIX relative path, not by ``Path``: WindowsPath ordering
    # is case-insensitive, which made the manifest order OS-dependent.
    for path in sorted(root.rglob("*"), key=lambda item: item.relative_to(root).as_posix()):
        if not path.is_file() or path.name == AGENT_MANIFEST or "__pycache__" in path.parts or path.suffix in EXCLUDE_SUFFIXES:
            continue
        relative = path.relative_to(root).as_posix()
        entries.append({
            "path": relative,
            "size_bytes": path.stat().st_size,
            "sha256": sha256_file(path),
            "license": _license_for(relative),
            "runtime_required": _runtime_required(relative),
        })
    return entries


def write_agent_payload_manifest(root: Path) -> Path:
    entries = _payload_entries(root)
    identity = [{"path": entry["path"], "sha256": entry["sha256"]} for entry in entries]
    payload = {
        "schema_version": "1.0",
        "package_type": "minimal-agent",
        "skill_version": (root / "VERSION").read_text(encoding="utf-8").strip(),
        "payload_sha256": hashlib.sha256(json.dumps(identity, separators=(",", ":")).encode("utf-8")).hexdigest(),
        "file_count": len(entries),
        "files": entries,
        "excluded_categories": ["tests", "evals", "bench", "benchmarks", "oracle", "verifier", "development caches"],
        "notes": "Runtime necessity describes normal Agent use, not whether a documentation file may be redistributed. No behavior result is included.",
    }
    target = root / AGENT_MANIFEST
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    return target


def validate_agent_payload(root: Path) -> list[str]:
    errors = []
    manifest_path = root / AGENT_MANIFEST
    if not manifest_path.is_file():
        return ["agent-payload-manifest.json is missing"]
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"agent payload manifest is invalid: {exc}"]
    if manifest.get("schema_version") != "1.0" or manifest.get("package_type") != "minimal-agent":
        errors.append("agent payload manifest identity is invalid")
    entries = manifest.get("files")
    if not isinstance(entries, list):
        return ["agent payload manifest files must be an array"]
    declared = {}
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("path"), str):
            errors.append("agent payload manifest contains an invalid file entry")
            continue
        relative = entry["path"]
        declared[relative] = entry
        reason = agent_exclude_reason(relative) or private_reason(relative)
        if reason:
            errors.append(f"forbidden Agent payload file {relative}: {reason}")
        path = root / relative
        if not path.is_file():
            errors.append(f"manifest file is missing: {relative}")
            continue
        if entry.get("sha256") != sha256_file(path) or entry.get("size_bytes") != path.stat().st_size:
            errors.append(f"manifest digest or size mismatch: {relative}")
        if not isinstance(entry.get("runtime_required"), bool) or not isinstance(entry.get("license"), str):
            errors.append(f"manifest license/runtime metadata missing: {relative}")
    actual = {
        path.relative_to(root).as_posix()
        for path in root.rglob("*")
        if path.is_file() and path.name != AGENT_MANIFEST and "__pycache__" not in path.parts and path.suffix not in EXCLUDE_SUFFIXES
    }
    for relative in sorted(actual - declared.keys()):
        errors.append(f"unmanifested Agent payload file: {relative}")
        reason = agent_exclude_reason(relative) or private_reason(relative)
        if reason:
            errors.append(f"forbidden Agent payload file {relative}: {reason}")
    for relative in sorted(declared.keys() - actual):
        errors.append(f"manifest entry is not present exactly once: {relative}")
    if manifest.get("file_count") != len(entries):
        errors.append("agent payload file_count does not match files")
    identity = [{"path": entry["path"], "sha256": entry.get("sha256")} for entry in entries]
    digest = hashlib.sha256(json.dumps(identity, separators=(",", ":")).encode("utf-8")).hexdigest()
    if manifest.get("payload_sha256") != digest:
        errors.append("agent payload_sha256 does not match its file entries")
    return errors


def require_test_dependencies() -> None:
    """Fail before test discovery when the release-test toolchain is incomplete."""
    try:
        import jsonschema  # noqa: F401
    except ImportError as exc:
        raise SystemExit(
            "Release build requires test dependencies. "
            "Install them with: python -m pip install -r requirements-dev.txt"
        ) from exc


def test_source_skill(skill_dir: Path) -> None:
    require_test_dependencies()
    run([sys.executable, "scripts/validate_configs.py"], skill_dir)
    run([sys.executable, "scripts/check_evals.py"], skill_dir)
    run([sys.executable, "scripts/check_links.py"], skill_dir)
    run([sys.executable, "scripts/check_json.py"], skill_dir)
    run([sys.executable, "-m", "compileall", "-q", "scripts", "bio_scroll", "bench"], skill_dir)
    run([sys.executable, "-m", "unittest", "discover", "-s", "tests"], skill_dir)
    run([sys.executable, "tests/run_regression.py"], skill_dir)


def test_agent_skill(skill_dir: Path) -> None:
    """Runtime-only verification; do not expect development files to exist."""
    errors = links.collect_errors(skill_dir) + json_check.collect_errors(skill_dir) + validate_agent_payload(skill_dir)
    if errors:
        raise RuntimeError("Agent package validation failed: " + "; ".join(errors))
    run([sys.executable, "scripts/validate_configs.py"], skill_dir)
    run([sys.executable, "-m", "compileall", "-q", "scripts", "bio_scroll"], skill_dir)
    run([sys.executable, "-m", "bio_scroll", "--help"], skill_dir)
    with tempfile.TemporaryDirectory(prefix="bio-scroll-agent-smoke-") as tmp:
        run([sys.executable, "-m", "bio_scroll", "quickstart", str(Path(tmp) / "demo")], skill_dir)


def test_skill(skill_dir: Path) -> None:
    """Backward-compatible name for the complete source-package test path."""
    test_source_skill(skill_dir)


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
            # Pin the ZIP creator field so Windows and POSIX builds produce
            # the same bytes. ``ZipInfo`` defaults to FAT (0) on Windows and
            # Unix (3) elsewhere, which otherwise changes the archive hash.
            info.create_system = 3
            info.external_attr = ARCHIVE_FILE_MODE << 16
            archive.writestr(info, file.read_bytes())


def _build(version: str, output_dir: Path, artifact_kind: str) -> Path:
    expected = (SOURCE_ROOT / "VERSION").read_text(encoding="utf-8").strip()
    if version.removeprefix("v") != expected:
        raise RuntimeError(f"Release name and VERSION disagree ({expected})")
    output_dir.mkdir(parents=True, exist_ok=True)
    tag = f"v{version}" if not version.startswith("v") else version
    with tempfile.TemporaryDirectory(prefix=f"bio-scroll-{artifact_kind}-") as tmp:
        staging = Path(tmp) / "bio-scroll"
        if artifact_kind == "agent":
            clean_copy(SOURCE_ROOT, staging)
            write_agent_payload_manifest(staging)
            test_agent_skill(staging)
            clean_caches(staging)
            write_agent_payload_manifest(staging)
            errors = validate_agent_payload(staging)
            if errors:
                raise RuntimeError("Agent payload validation failed: " + "; ".join(errors))
            test_function = test_agent_skill
        else:
            clean_copy(SOURCE_ROOT, staging, SOURCE_FILES, "source")
            test_source_skill(staging)
            clean_caches(staging)
            test_function = test_source_skill
        zip_path = output_dir / f"bio-scroll-{tag}-{artifact_kind}.zip"
        create_zip(staging, zip_path)
        checksum_path = output_dir / f"{zip_path.name}.sha256"
        checksum_path.write_text(f"{sha256_file(zip_path)}  {zip_path.name}\n", encoding="utf-8")
        with tempfile.TemporaryDirectory(prefix=f"bio-scroll-{artifact_kind}-verify-") as verify_tmp:
            with zipfile.ZipFile(zip_path) as archive:
                archive.extractall(verify_tmp)
            verify_root = Path(verify_tmp) / "bio-scroll"
            test_function(verify_root)
            clean_caches(verify_root)
    print(f"{artifact_kind.title()} archive: {zip_path}")
    print(f"Checksum file: {checksum_path}")
    print(f"SHA-256: {sha256_file(zip_path)}")
    return zip_path


def build_release(version: str, output_dir: Path) -> Path:
    """Build the default minimal Agent archive (the 2.0 public contract)."""
    return _build(version, output_dir, "agent")


def build_source_release(version: str, output_dir: Path) -> Path:
    """Build the complete public source, test, and independent bench archive."""
    return _build(version, output_dir, "source")


def build_compatibility_archive(agent_zip: Path, version: str, output_dir: Path) -> Path:
    """Emit the byte-identical ``-release.zip`` asset used by 1.x updaters.

    The 1.10.1 updater only looks for ``bio-scroll-*-release.zip``.  Keeping a
    second copy under that name avoids a second build path: the compatibility
    asset is the Agent archive, byte for byte, with its own checksum sidecar.
    """
    tag = version if version.startswith("v") else f"v{version}"
    compatibility = output_dir / f"bio-scroll-{tag}-release.zip"
    shutil.copyfile(agent_zip, compatibility)
    checksum_path = output_dir / f"{compatibility.name}.sha256"
    checksum_path.write_text(f"{sha256_file(compatibility)}  {compatibility.name}\n", encoding="utf-8")
    print(f"Compatibility archive: {compatibility}")
    print(f"Checksum file: {checksum_path}")
    return compatibility


def main() -> int:
    parser = argparse.ArgumentParser(description="Build tested BioScroll Agent and source archives")
    parser.add_argument("--version", help="Release version; defaults to VERSION file")
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT), help="Release output directory")
    parser.add_argument("--artifact", choices=("agent", "source", "all"), default="all")
    args = parser.parse_args()
    version = args.version or (SOURCE_ROOT / "VERSION").read_text(encoding="utf-8").strip()
    output_dir = Path(args.output_dir).expanduser().resolve()
    try:
        agent_zip: Path | None = None
        if args.artifact in {"agent", "all"}:
            agent_zip = build_release(version, output_dir)
        if args.artifact in {"source", "all"}:
            build_source_release(version, output_dir)
        if agent_zip is not None:
            build_compatibility_archive(agent_zip, version, output_dir)
    except RuntimeError as exc:
        print(f"Release build failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
