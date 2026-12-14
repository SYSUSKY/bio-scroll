"""BioScroll 2.0 minimal-Agent payload and updater asset contracts."""
from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from bio_scroll.release import build, update

ROOT = Path(__file__).resolve().parents[1]


class AgentPayload200(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def stage_agent(self, name="agent"):
        stage = self.root / name
        build.clean_copy(ROOT, stage)
        build.write_agent_payload_manifest(stage)
        self.assertEqual(build.validate_agent_payload(stage), [])
        return stage

    def test_agent_payload_excludes_development_and_evaluation_files(self):
        stage = self.stage_agent()
        files = {path.relative_to(stage).as_posix() for path in stage.rglob("*") if path.is_file()}
        for relative in files:
            parts = Path(relative).parts
            self.assertNotIn("tests", parts)
            self.assertNotIn("evals", parts)
            self.assertNotIn("bench", parts)
            self.assertNotIn("oracle", parts)
            self.assertNotIn("verifier", parts)
            self.assertNotIn("__pycache__", parts)
        for forbidden in (
            "scripts/check_evals.py",
            "scripts/check_json.py",
            "scripts/check_links.py",
            "scripts/build_release.py",
            "scripts/benchmark_project.py",
            "bio_scroll/release/build.py",
            "bio_scroll/release/links.py",
            "bio_scroll/release/json_check.py",
            "docs/eval-evidence.md",
            "assets/eval-run.schema.json",
        ):
            self.assertNotIn(forbidden, files)
        for required in (
            "SKILL.md",
            "VERSION",
            "bio_scroll/__main__.py",
            "scripts/update_skill.py",
            "scripts/release-files.txt",
            "docs/package-boundary.md",
            "docs/migration-2.0.md",
            "agent-payload-manifest.json",
        ):
            self.assertIn(required, files)
        preview = (stage / "docs/PREVIEW.md").read_text(encoding="utf-8")
        self.assertNotIn("tests/fixtures/", preview)
        self.assertIn("## Source-only assistant evaluation", preview)
        self.assertIn("## Source-only re-verification", preview)
        boundary = (stage / "docs/package-boundary.md").read_text(encoding="utf-8")
        self.assertIn("previous install inventory", boundary)
        self.assertIn("Locally modified files", boundary)

    def test_manifest_is_deterministic_and_complete(self):
        first = self.stage_agent("first")
        second = self.stage_agent("second")
        self.assertEqual(
            (first / "agent-payload-manifest.json").read_bytes(),
            (second / "agent-payload-manifest.json").read_bytes(),
        )
        manifest = json.loads((first / "agent-payload-manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["package_type"], "minimal-agent")
        self.assertEqual(manifest["skill_version"], "2.0.0")
        self.assertEqual(manifest["file_count"], len(manifest["files"]))
        for entry in manifest["files"]:
            self.assertEqual(len(entry["sha256"]), 64)
            self.assertIsInstance(entry["runtime_required"], bool)
            self.assertTrue(entry["license"])

    def test_manifest_detects_tampering_and_unlisted_files(self):
        stage = self.stage_agent()
        version = stage / "VERSION"
        version.write_text("2.0.0-tampered\n", encoding="utf-8")
        self.assertTrue(any("VERSION" in error for error in build.validate_agent_payload(stage)))
        version.write_text("2.0.0\n", encoding="utf-8")
        (stage / "tests").mkdir()
        (stage / "tests" / "secret-test.py").write_text("# forbidden\n", encoding="utf-8")
        errors = build.validate_agent_payload(stage)
        self.assertTrue(any("unmanifested" in error for error in errors))
        self.assertTrue(any("forbidden" in error for error in errors))

    def test_private_run_evidence_is_vetoed_even_from_source_build(self):
        self.assertIsNotNone(build.private_reason("bench/runs/real/result.json"))
        self.assertIsNotNone(build.private_reason("evals/runs/real/trajectory.jsonl"))
        self.assertIsNone(build.private_reason("bench/tasks/software-smoke/verifier/verify.py"))

    def test_source_whitelist_retains_research_infrastructure(self):
        entries = (ROOT / "scripts/source-release-files.txt").read_text(encoding="utf-8").splitlines()
        self.assertIn("bench/", entries)
        self.assertIn("tests/test_bench_200.py", entries)
        self.assertIn("evals/results/pack-validation-2.0.0.json", entries)
        self.assertIn("docs/evaluation-2.0.md", entries)
        self.assertIn("scripts/bioscroll_bench.py", entries)

    def test_runtime_does_not_import_bench(self):
        for path in (ROOT / "bio_scroll").rglob("*.py"):
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("from bench", text, path)
            self.assertNotIn("import bench", text, path)

    def test_updater_prefers_agent_asset_and_keeps_legacy_fallback(self):
        calls = []

        def fake_run(command, **kwargs):
            calls.append(command)
            pattern = command[command.index("--pattern") + 1]
            if pattern == "bio-scroll-*-agent.zip":
                (self.root / "bio-scroll-v2.0.0-agent.zip").write_bytes(b"agent")
            elif pattern == "*.sha256":
                (self.root / "bio-scroll-v2.0.0-agent.zip.sha256").write_text("abc  bio-scroll-v2.0.0-agent.zip\n", encoding="utf-8")
            return mock.Mock(returncode=0)

        with mock.patch.object(update.subprocess, "run", side_effect=fake_run):
            archive, checksum = update.download_release("SYSUSKY/bio-scroll", "v2.0.0", self.root)
        self.assertEqual(archive.name, "bio-scroll-v2.0.0-agent.zip")
        self.assertEqual(checksum.name, "bio-scroll-v2.0.0-agent.zip.sha256")
        first_pattern = calls[0][calls[0].index("--pattern") + 1]
        self.assertEqual(first_pattern, "bio-scroll-*-agent.zip")
        self.assertFalse(any("bio-scroll-*-release.zip" in call for call in calls))

    def test_payload_hash_covers_paths_and_content(self):
        stage = self.stage_agent()
        manifest_path = stage / "agent-payload-manifest.json"
        before = json.loads(manifest_path.read_text(encoding="utf-8"))["payload_sha256"]
        # Byte-level write keeps this contract test identical on Windows,
        # where text mode would otherwise insert CRLF into VERSION.
        (stage / "VERSION").write_bytes(b"2.0.0\n")
        build.write_agent_payload_manifest(stage)
        after = json.loads(manifest_path.read_text(encoding="utf-8"))["payload_sha256"]
        self.assertEqual(before, after)
        self.assertEqual(len(hashlib.sha256(manifest_path.read_bytes()).hexdigest()), 64)


if __name__ == "__main__":
    unittest.main()
