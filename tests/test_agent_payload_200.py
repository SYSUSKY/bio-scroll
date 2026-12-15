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
VERSION = (ROOT / "VERSION").read_text(encoding="utf-8").strip()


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
            "bio_scroll/release/legacy-1.10.1.json",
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
        self.assertIn("Locally modified official files", boundary)
        self.assertIn("bundled 1.10.1 official-file hash manifest", boundary)
        self.assertIn("--accept-official-overwrites", boundary)

    def test_release_metadata_and_asset_names_match_version(self):
        readme_zh = (ROOT / "README.md").read_text(encoding="utf-8")
        readme_en = (ROOT / "README.en.md").read_text(encoding="utf-8")
        self.assertIn(f"**{VERSION} · 工程稳定版**", readme_zh)
        self.assertIn(f"**{VERSION} · Engineering stable**", readme_en)
        self.assertNotIn("工程候选版", readme_zh)
        self.assertNotIn("Engineering candidate", readme_en)
        boundary = (ROOT / "docs/package-boundary.md").read_text(encoding="utf-8")
        self.assertIn(f"# BioScroll {VERSION} package boundary", boundary)
        self.assertIn(f"bio-scroll-v{VERSION}-agent.zip", boundary)
        self.assertIn(f"bio-scroll-v{VERSION}-source.zip", boundary)
        self.assertNotIn("builds both", boundary)
        self.assertIn("--accept-official-overwrites", boundary)
        migration = (ROOT / "docs/migration-2.0.md").read_text(encoding="utf-8")
        self.assertIn(f"# Migration to BioScroll {VERSION}", migration)
        changelog = (ROOT / "docs/CHANGELOG.md").read_text(encoding="utf-8")
        self.assertIn(f"## {VERSION} —", changelog)
        citation = (ROOT / "CITATION.cff").read_text(encoding="utf-8")
        self.assertIn(f'version: "{VERSION}"', citation)
        status = json.loads((ROOT / "bench/study-status.json").read_text(encoding="utf-8"))
        self.assertEqual(status["skill_version"], VERSION)
        self.assertEqual(status["release_behavior_gate"], "hold")

    def test_manifest_is_deterministic_and_complete(self):
        first = self.stage_agent("first")
        second = self.stage_agent("second")
        self.assertEqual(
            (first / "agent-payload-manifest.json").read_bytes(),
            (second / "agent-payload-manifest.json").read_bytes(),
        )
        manifest = json.loads((first / "agent-payload-manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["package_type"], "minimal-agent")
        self.assertEqual(manifest["skill_version"], VERSION)
        self.assertEqual(manifest["file_count"], len(manifest["files"]))
        paths = [entry["path"] for entry in manifest["files"]]
        self.assertEqual(paths, sorted(paths))
        for entry in manifest["files"]:
            self.assertEqual(len(entry["sha256"]), 64)
            self.assertIsInstance(entry["runtime_required"], bool)
            self.assertTrue(entry["license"])

    def test_manifest_detects_tampering_and_unlisted_files(self):
        stage = self.stage_agent()
        version = stage / "VERSION"
        version.write_text(f"{VERSION}-tampered\n", encoding="utf-8")
        self.assertTrue(any("VERSION" in error for error in build.validate_agent_payload(stage)))
        version.write_text(f"{VERSION}\n", encoding="utf-8")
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
        self.assertIn(f"evals/results/pack-validation-{VERSION}.json", entries)
        self.assertIn("docs/evaluation-2.0.md", entries)
        self.assertIn("scripts/bioscroll_bench.py", entries)
        self.assertIn("scripts/generate_legacy_manifest.py", entries)
        self.assertIn("scripts/release_check.py", entries)
        self.assertIn("scripts/check_cross_platform_hashes.py", entries)

    def test_source_whitelist_covers_local_workflow_actions(self):
        entries = (ROOT / "scripts/source-release-files.txt").read_text(encoding="utf-8").splitlines()
        workflow = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        local_actions = []
        for line in workflow.splitlines():
            if "uses: ./" not in line:
                continue
            local_actions.append(line.split("uses: ./", 1)[1].split()[0].strip())
        self.assertTrue(local_actions, "workflow should exercise at least one local composite Action")
        for action in local_actions:
            expected = action if action.endswith((".yml", ".yaml")) else f"{action}/action.yml"
            self.assertIn(expected, entries, f"source whitelist does not cover {expected}")
            self.assertTrue((ROOT / expected).is_file(), f"local Action file is missing: {expected}")

    def test_source_whitelist_covers_release_test_dependencies(self):
        entries = (ROOT / "scripts/source-release-files.txt").read_text(encoding="utf-8").splitlines()
        self.assertIn("requirements-dev.txt", entries)
        requirements = (ROOT / "requirements-dev.txt").read_text(encoding="utf-8")
        self.assertIn("-r requirements.txt", requirements)
        self.assertIn("jsonschema==", requirements)
        release_check = (ROOT / "scripts/release_check.py").read_text(encoding="utf-8")
        self.assertIn('"requirements-dev.txt"', release_check)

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
                (self.root / f"bio-scroll-v{VERSION}-agent.zip").write_bytes(b"agent")
            elif pattern == "*.sha256":
                (self.root / f"bio-scroll-v{VERSION}-agent.zip.sha256").write_text(f"abc  bio-scroll-v{VERSION}-agent.zip\n", encoding="utf-8")
            return mock.Mock(returncode=0)

        with mock.patch.object(update.subprocess, "run", side_effect=fake_run):
            archive, checksum = update.download_release("SYSUSKY/bio-scroll", f"v{VERSION}", self.root)
        self.assertEqual(archive.name, f"bio-scroll-v{VERSION}-agent.zip")
        self.assertEqual(checksum.name, f"bio-scroll-v{VERSION}-agent.zip.sha256")
        first_pattern = calls[0][calls[0].index("--pattern") + 1]
        self.assertEqual(first_pattern, "bio-scroll-*-agent.zip")
        self.assertFalse(any("bio-scroll-*-release.zip" in call for call in calls))

    def test_payload_hash_covers_paths_and_content(self):
        stage = self.stage_agent()
        manifest_path = stage / "agent-payload-manifest.json"
        before = json.loads(manifest_path.read_text(encoding="utf-8"))["payload_sha256"]
        # Byte-level write keeps this contract test identical on Windows,
        # where text mode would otherwise insert CRLF into VERSION.
        (stage / "VERSION").write_bytes(f"{VERSION}\n".encode())
        build.write_agent_payload_manifest(stage)
        after = json.loads(manifest_path.read_text(encoding="utf-8"))["payload_sha256"]
        self.assertEqual(before, after)
        self.assertEqual(len(hashlib.sha256(manifest_path.read_bytes()).hexdigest()), 64)


if __name__ == "__main__":
    unittest.main()
