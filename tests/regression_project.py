#!/usr/bin/env python3
"""Project archive and update regression checks."""
from __future__ import annotations

import io
import json
import sys
import tempfile
import zipfile
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import update_skill as updater
from regression_support import SKILL_DIR, run


def check_project_and_update(failures: list[str]) -> None:
    # 15. Manifest initialization resolves relative paths against the record directory.
    with tempfile.TemporaryDirectory() as tmp:
        record_dir = Path(tmp) / "record"
        data_dir = Path(tmp) / "data"
        record_dir.mkdir()
        data_dir.mkdir()
        source_data = SKILL_DIR / "tests/fixtures/data/example-cell-culture.tif"
        local_data = data_dir / "example-cell-culture.tif"
        local_data.write_bytes(source_data.read_bytes())
        record = record_dir / "record.md"
        record.write_text(
            "---\nrecord_id: LAB-TEST-01\nsample_ids: S-01\n---\n\n# Test\n\nRaw file: ../data/example-cell-culture.tif\n",
            encoding="utf-8",
        )
        manifest_path = record_dir / "data-manifest.json"
        r = run(["scripts/manifest.py", "init", "--record", str(record), "--out", str(manifest_path)])
        print(r.stdout)
        if r.returncode != 0:
            failures.append("Relative manifest initialization failed")
        else:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            entries = manifest.get("entries", [])
            if len(entries) != 1 or entries[0].get("size_bytes") is None or not entries[0].get("sha256"):
                failures.append("Manifest relative path did not resolve and hash the local file")
            verify = run(["scripts/manifest.py", "verify", "--manifest", str(manifest_path)])
            print(verify.stdout)
            if verify.returncode != 0:
                failures.append("Relative manifest verification failed")

    # 16. Update helper compares semantic versions without relying on network access.
    if not updater.is_newer("0.8.2", "0.8.1"):
        failures.append("Update helper did not recognize a newer remote version")
    if updater.is_newer("0.8.1", "0.8.1"):
        failures.append("Update helper treated the same version as newer")
    if updater.is_newer("0.8.1", "0.8.2"):
        failures.append("Update helper treated an older remote version as newer")

    # 16a. A failed update check is reported as a failure, not as "up to date".
    local_version = updater.read_local_version(SKILL_DIR)
    original_remote_latest = updater.remote_latest_tag
    original_argv = sys.argv[:]
    updater.remote_latest_tag = lambda _repo: (_ for _ in ()).throw(RuntimeError("offline"))
    sys.argv = ["update_skill.py", "--check"]
    check_output = io.StringIO()
    try:
        with redirect_stdout(check_output):
            check_status = updater.main()
    finally:
        updater.remote_latest_tag = original_remote_latest
        sys.argv = original_argv
    output = check_output.getvalue()
    if check_status == 0:
        failures.append("Failed update check returned a success status")
    if "Update check could not be completed" not in output:
        failures.append("Failed update check did not explain the failure")
    if f"Current version: v{local_version}" not in output:
        failures.append("Failed update check did not report the current version")
    if "Already on the latest" in output:
        failures.append("Failed update check claimed the skill was up to date")

    # 16b. Update extraction rejects archive members that escape the target directory.
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp) / "unsafe.zip"
        with zipfile.ZipFile(archive, "w") as zf:
            zf.writestr("../escape.txt", "x")
        try:
            updater.extract_skill_root(archive, Path(tmp) / "out")
        except RuntimeError:
            pass
        else:
            failures.append("Update helper extracted an archive member outside the target directory")

    # 16c. Install keeps shipped documentation and nested indexes, drops caches.
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp) / "release.zip"
        with zipfile.ZipFile(archive, "w") as zf:
            zf.writestr("bio-scroll/VERSION", "1.4.6")
            zf.writestr("bio-scroll/SKILL.md", "---\nname: bio-scroll\n---\n")
            zf.writestr("bio-scroll/README.md", "root readme")
            zf.writestr("bio-scroll/README.en.md", "root readme en")
            zf.writestr("bio-scroll/requirements.txt", "python-docx==1.2.0\n")
            zf.writestr("bio-scroll/references/foundations/README.md", "nested index")
            zf.writestr("bio-scroll/references/foundations/01-note.md", "note")
            zf.writestr("bio-scroll/references/foundations/__pycache__/x.pyc", "cache")
        source_root = updater.extract_skill_root(archive, Path(tmp) / "extracted")
        target = Path(tmp) / "installed" / "bio-scroll"
        updater.install_skill(source_root, target)
        if not (target / "README.md").exists():
            failures.append("Update install dropped the root README.md")
        if not (target / "README.en.md").exists():
            failures.append("Update install dropped the root README.en.md")
        if not (target / "references/foundations/README.md").exists():
            failures.append("Update install dropped the nested foundations README.md")
        if not (target / "references/foundations/01-note.md").exists():
            failures.append("Update install dropped a nested theory note")
        if (target / "references/foundations/__pycache__").exists():
            failures.append("Update install kept a nested __pycache__ directory")

        # Install the real tree and validate the installed configuration.
        actual_target = Path(tmp) / "actual" / "bio-scroll"
        updater.install_skill(SKILL_DIR, actual_target)
        if not (actual_target / "references/foundations/README.md").exists():
            failures.append("Full-tree install dropped references/foundations/README.md")
        config_check = run(["scripts/validate_configs.py"], cwd=actual_target)
        if config_check.returncode != 0:
            failures.append("Installed skill failed configuration validation")
