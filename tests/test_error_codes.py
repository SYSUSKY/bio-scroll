"""1.9.0: project-level error codes are aligned across source, constants, and docs."""
from __future__ import annotations

import re
import unittest
from pathlib import Path

from bio_scroll.core.codes import CODE_PREFIXES, PROJECT_ERROR_CODES

ROOT = Path(__file__).resolve().parents[1]

_PREFIX = "|".join(CODE_PREFIXES)
CODE_PATTERN = re.compile(rf'"((?:{_PREFIX})_[A-Z0-9_]+)"')
DOC_CODE_PATTERN = re.compile(rf"`((?:{_PREFIX})_[A-Z0-9_]+)`")


def emitted_codes() -> set[str]:
    codes: set[str] = set()
    for base in ("bio_scroll", "scripts"):
        for path in (ROOT / base).rglob("*.py"):
            if "__pycache__" in path.parts:
                continue
            codes.update(CODE_PATTERN.findall(path.read_text(encoding="utf-8")))
    return codes


def documented_codes() -> set[str]:
    registry = (ROOT / "docs/error-codes.md").read_text(encoding="utf-8")
    return set(DOC_CODE_PATTERN.findall(registry))


class ErrorCodeRegistryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.emitted = emitted_codes()
        self.constants = set(PROJECT_ERROR_CODES)
        self.documented = documented_codes()

    def test_emitted_codes_match_constants(self) -> None:
        missing = sorted(self.emitted - self.constants)
        extra = sorted(self.constants - self.emitted)
        self.assertEqual(missing, [], "emitted codes missing from constant registry")
        self.assertEqual(extra, [], "constants never emitted from source")

    def test_constants_match_documentation(self) -> None:
        missing = sorted(self.constants - self.documented)
        extra = sorted(self.documented - self.constants)
        self.assertEqual(missing, [], "constant codes missing from documentation")
        self.assertEqual(extra, [], "documented codes missing from constant registry")

    def test_emitted_codes_match_documentation(self) -> None:
        self.assertEqual(sorted(self.emitted), sorted(self.documented))

    def test_registry_is_linked_from_doctor_doc(self) -> None:
        doctor_doc = (ROOT / "docs/project-doctor.md").read_text(encoding="utf-8")
        self.assertIn("error-codes.md", doctor_doc)


if __name__ == "__main__":
    unittest.main()
