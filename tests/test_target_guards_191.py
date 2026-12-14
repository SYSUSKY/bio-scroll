"""1.9.1: record-level commands reject directory targets with RECORD_REQUIRED."""
from __future__ import annotations

import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from bio_scroll import cli


class RecordTargetGuardTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.project = self.tmp / "project"
        self.project.mkdir()
        self.record = self.project / "record.md"
        self.record.write_text(
            "---\nrecord_id: LAB-1\ndate: 2026-12-14\nstatus: 草稿\n---\n\n# Record\n",
            encoding="utf-8",
        )
        self.missing = self.project / "missing.md"
        self.out = self.tmp / "out.json"

    def _run(self, argv: list[str]) -> tuple[int, str]:
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cli.main(argv)
        return code, out.getvalue() + err.getvalue()

    def _commands(self, target: Path) -> list[list[str]]:
        return [
            ["history", str(target)],
            ["snapshot", str(target), "--author", "Tester", "--reason", "guard"],
            ["finalize", str(target), "--author", "Tester", "--reason", "guard"],
            ["amend", str(target), "--author", "Tester", "--reason", "guard"],
            ["restore-record", str(target), "--version", "v1"],
            ["export", "--record", str(target), "--format", "json", "--section", "record", "--out", str(self.out)],
            ["manifest", "init", "--record", str(target), "--out", str(self.out)],
        ]

    def test_directory_targets_return_record_required(self) -> None:
        for argv in self._commands(self.project):
            with self.subTest(command=argv[0]):
                code, text = self._run(argv)
                self.assertEqual(code, 1)
                self.assertIn("RECORD_REQUIRED", text)
                self.assertNotIn("FILE_SYSTEM_ERROR", text)

    def test_missing_targets_keep_file_not_found(self) -> None:
        for argv in self._commands(self.missing):
            with self.subTest(command=argv[0]):
                code, text = self._run(argv)
                self.assertEqual(code, 1)
                self.assertIn("FILE_NOT_FOUND", text)
                self.assertNotIn("RECORD_REQUIRED", text)

    def test_record_files_are_not_rejected_by_the_type_guard(self) -> None:
        for argv in self._commands(self.record):
            with self.subTest(command=argv[0]):
                _code, text = self._run(argv)
                self.assertNotIn("RECORD_REQUIRED", text)

    def test_history_index_directory_guard(self) -> None:
        code, text = self._run(["history", str(self.project), "--index"])
        self.assertEqual(code, 1)
        self.assertIn("RECORD_REQUIRED", text)

    def test_project_history_still_accepts_a_directory(self) -> None:
        empty = self.tmp / "empty"
        empty.mkdir()
        code, text = self._run(["history", str(empty), "--project"])
        self.assertEqual(code, 0)
        self.assertIn("Records:", text)
        self.assertNotIn("RECORD_REQUIRED", text)


if __name__ == "__main__":
    unittest.main()
