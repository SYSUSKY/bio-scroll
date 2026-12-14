"""1.9.2: end-to-end handoff, restore and external backup acceptance checks."""
from __future__ import annotations

import csv
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from bio_scroll.records import doctor, handoff, history, project

FIXTURES = Path(__file__).parent / "fixtures"
RID = "LAB-20261212-01"
TITLE = "20261212——示例细胞系换液与状态观察"


class HandoffRecovery192Tests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.root = self.home / "项目 1"
        self.record = self.root / "experiments" / "中文 记录.md"
        self.manifest = self.root / "experiments" / "data-manifest.json"
        self.ledger = self.root / "lab-ledger.csv"
        project.init_project(self.root)
        self.record.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(FIXTURES / "records/good-cell-culture.md", self.record)
        shutil.copyfile(FIXTURES / "records/data-manifest.json", self.manifest)
        shutil.copytree(FIXTURES / "data", self.root / "data", dirs_exist_ok=True)
        # Exercise the legacy alias and a CRLF record without changing the fixture.
        text = self.record.read_text(encoding="utf-8").replace(
            "manifest: data-manifest.json", "manifest_path: data-manifest.json"
        )
        self.record.write_bytes(text.replace("\n", "\r\n").encode("utf-8"))
        self._write_ledger()
        history.snapshot(self.record, "匿名维护者", "旧版修订")

    def _write_ledger(self):
        header = ["记录编号", "日期", "实验类型", "实验名称", "实验人", "状态", "文件路径", "备注", "自定义列"]
        row = [RID, "2026-12-12", "细胞培养", TITLE, "匿名记录人", "草稿",
               "experiments/中文 记录.md", "人工备注，保留", "自定义值"]
        with self.ledger.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(header)
            writer.writerow(row)

    def _archive(self, name="项目 备份.zip"):
        path = self.home / name
        project.backup(self.root, path)
        return path

    def _run_cli(self, *args):
        return subprocess.run(
            [sys.executable, "-m", "bio_scroll.cli", *args],
            check=False, cwd=Path(__file__).resolve().parents[1], text=True, capture_output=True,
        )

    def test_cli_handoff_exit_codes_follow_backup_state(self):
        archive = self.home / "cli-backup.zip"
        proc = self._run_cli("backup", str(self.root), "--out", str(archive))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        proc = self._run_cli("handoff", str(self.root), "--backup", str(archive), "--strict", "--json")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["sections"]["backup"]["status"], "verified")

        (self.root / "experiments" / "extra.txt").write_text("extra\n", encoding="utf-8")
        proc = self._run_cli("handoff", str(self.root), "--backup", str(archive), "--strict", "--json")
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["sections"]["backup"]["status"], "outdated")

        bad = self.home / "bad.zip"
        bad.write_bytes(b"not a zip")
        proc = self._run_cli("handoff", str(self.root), "--backup", str(bad), "--strict", "--json")
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["sections"]["backup"]["status"], "invalid")

    def test_verified_handoff_and_restore_preserve_bytes_and_custom_ledger(self):
        archive = self._archive()
        report = handoff.build_report(self.root, backup_path=archive, strict=True)
        self.assertTrue(report["passed"], report["issues"])
        self.assertEqual(report["sections"]["backup"]["status"], "verified")
        self.assertTrue(report["summary"]["scan_complete"])

        restored = self.home / "恢复 副本"
        project.restore(archive, restored)
        self.assertTrue(doctor.scan(restored, deep=True, strict=True)["passed"])

        restored_report = handoff.build_report(restored, backup_path=archive, strict=True)
        self.assertTrue(restored_report["passed"], restored_report["issues"])
        self.assertEqual(restored_report["sections"]["backup"]["status"], "verified")
        for relative in (
            "experiments/中文 记录.md",
            "experiments/data-manifest.json",
            "lab-ledger.csv",
            "data/example-cell-culture.tif",
        ):
            self.assertEqual((restored / relative).read_bytes(), (self.root / relative).read_bytes())

        with (restored / "lab-ledger.csv").open(encoding="utf-8-sig", newline="") as handle:
            row = next(csv.DictReader(handle))
        self.assertEqual(row["备注"], "人工备注，保留")
        self.assertEqual(row["自定义列"], "自定义值")

    def test_outdated_backup_fails_strict_handoff(self):
        archive = self._archive()
        restored = self.home / "恢复 副本"
        project.restore(archive, restored)
        (restored / "新增 文件.txt").write_bytes(b"new")
        report = handoff.build_report(restored, backup_path=archive, strict=True)
        self.assertFalse(report["passed"])
        self.assertEqual(report["sections"]["backup"]["status"], "outdated")
        self.assertIn("BACKUP_OUTDATED", {issue["code"] for issue in report["issues"]})

    def test_invalid_and_unchecked_backup_states(self):
        bad = self.home / "bad.zip"
        bad.write_bytes(b"not a zip")
        report = handoff.build_report(self.root, backup_path=bad, strict=True)
        self.assertFalse(report["passed"])
        self.assertEqual(report["sections"]["backup"]["status"], "invalid")
        self.assertIn("BACKUP_INVALID", {issue["code"] for issue in report["issues"]})

        report = handoff.build_report(self.root, strict=True)
        self.assertTrue(report["passed"])
        self.assertEqual(report["sections"]["backup"]["status"], "unchecked")

    def test_runtime_member_is_ignored_during_external_verification(self):
        archive = self._archive("runtime.zip")
        payload = b"stale lock"
        with zipfile.ZipFile(archive) as source:
            entries = [(info, source.read(info.filename)) for info in source.infolist()]
        manifest = next(data for info, data in entries if info.filename == "backup-manifest.json")
        manifest = json.loads(manifest)
        manifest["files"].append({
            "path": ".bioscroll-record.lock",
            "size_bytes": len(payload),
            "sha256": hashlib.sha256(payload).hexdigest(),
        })
        staging = self.home / "runtime-staging.zip"
        with zipfile.ZipFile(staging, "w", zipfile.ZIP_DEFLATED) as target:
            for info, data in entries:
                if info.filename == "backup-manifest.json":
                    data = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
                target.writestr(info, data)
            target.writestr(".bioscroll-record.lock", payload)
        os.replace(staging, archive)

        report = handoff.build_report(self.root, backup_path=archive, strict=True)
        self.assertTrue(report["passed"], report["issues"])
        self.assertEqual(report["sections"]["backup"]["status"], "verified")
