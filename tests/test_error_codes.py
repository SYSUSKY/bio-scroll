"""1.8.3: emitted project-level error codes must be documented in the registry."""
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CODE_PATTERN = re.compile(r'"((?:TRANSACTION|HISTORY|LEDGER|MANIFEST|FINAL)_[A-Z0-9_]+)"')


def emitted_codes() -> set[str]:
    codes: set[str] = set()
    for base in ("bio_scroll", "scripts"):
        for path in (ROOT / base).rglob("*.py"):
            if "__pycache__" in path.parts:
                continue
            codes.update(CODE_PATTERN.findall(path.read_text(encoding="utf-8")))
    return codes


class ErrorCodeRegistryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.registry = (ROOT / "docs/error-codes.md").read_text(encoding="utf-8")

    def test_emitted_codes_are_registered(self) -> None:
        missing = sorted(code for code in emitted_codes() if code not in self.registry)
        self.assertEqual(missing, [])

    def test_registry_is_linked_from_doctor_doc(self) -> None:
        doctor_doc = (ROOT / "docs/project-doctor.md").read_text(encoding="utf-8")
        self.assertIn("error-codes.md", doctor_doc)


if __name__ == "__main__":
    unittest.main()
