"""1.9.0: project-level commands share the same missing-target guard and exit contract."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "bio_scroll"))

import bio_scroll.cli as cli_module
from bio_scroll.core.errors import classify_error

# (command, argument list) that treat the final positional target as a project directory.
PROJECT_COMMANDS: list[tuple[str, list[str]]] = [
    ("list", ["list", "<dir>"]),
    ("search", ["search", "<dir>", "term"]),
    ("doctor", ["doctor", "<dir>"]),
    ("handoff", ["handoff", "<dir>"]),
    ("ledger check", ["ledger", "check", "<dir>"]),
    ("history --project", ["history", "--project", "<dir>"]),
    ("validate", ["validate", "<dir>"]),
]


class ProjectTargetGuardTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.missing = str(Path(self.tmp.name) / "missing-project")

    def _argv(self, argv: list[str]) -> list[str]:
        return [self.missing if token == "<dir>" else token for token in argv]

    def test_each_project_command_reports_project_not_found(self) -> None:
        for label, argv in PROJECT_COMMANDS:
            with self.subTest(command=label):
                with self.assertRaises(ValueError) as ctx:
                    cli_module.run(self._argv(argv))
                code, _message, _recoverable = classify_error(ctx.exception)
                self.assertEqual(code, "PROJECT_NOT_FOUND", msg=str(ctx.exception))

    def test_missing_target_exits_one_with_envelope(self) -> None:
        for label, argv in [("history", ["history", "--project", "<dir>"]), ("validate", ["validate", "<dir>"])]:
            with self.subTest(command=label):
                completed = subprocess.run(
                    [sys.executable, "-m", "bio_scroll", *self._argv(argv), "--json"],
                    cwd=ROOT,
                    check=False,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(completed.returncode, 1, msg=completed.stderr)
                payload = json.loads(completed.stdout)
                self.assertEqual(payload["error"], "PROJECT_NOT_FOUND")

    def test_regular_file_is_rejected_as_missing_project(self) -> None:
        file_path = Path(self.tmp.name) / "not-a-project.md"
        file_path.write_text("# record\n", encoding="utf-8")
        for label, argv in [
            ("search", ["search", str(file_path), "term"]),
            ("doctor", ["doctor", str(file_path)]),
        ]:
            with self.subTest(command=label):
                with self.assertRaises(ValueError) as ctx:
                    cli_module.run(argv)
                code, _message, _ = classify_error(ctx.exception)
                self.assertEqual(code, "PROJECT_NOT_FOUND", msg=str(ctx.exception))

    def test_empty_directory_is_a_valid_project_target(self) -> None:
        empty_dir = Path(self.tmp.name) / "empty-project"
        empty_dir.mkdir()
        self.assertEqual(cli_module.run(["list", str(empty_dir)]), 0)


if __name__ == "__main__":
    unittest.main()
