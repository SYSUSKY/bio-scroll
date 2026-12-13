"""Contract checks: real CLI JSON output must satisfy the documented schemas."""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests/fixtures/records/good-cell-culture.md"
SCHEMAS = {
    "project-index": ROOT / "assets/project-index.schema.json",
    "project-search": ROOT / "assets/project-search.schema.json",
    "validation-report": ROOT / "assets/validation-report.schema.json",
    "doctor-report": ROOT / "assets/doctor-report.schema.json",
}


def resolve(schema: dict, root: dict) -> dict:
    """Follow a local ``#/$defs/...`` reference."""
    ref = schema.get("$ref")
    if not ref:
        return schema
    node = root
    for part in ref.removeprefix("#/").split("/"):
        node = node[part]
    return node


def check(instance, schema: dict, root: dict, path: str = "$") -> list[str]:
    """Validate the JSON Schema subset these contracts actually use."""
    schema = resolve(schema, root)
    errors: list[str] = []
    if "const" in schema and instance != schema["const"]:
        errors.append(f"{path}: expected const {schema['const']!r}, got {instance!r}")
    if "enum" in schema and instance not in schema["enum"]:
        errors.append(f"{path}: {instance!r} not in {schema['enum']}")
    expected = schema.get("type")
    if expected:
        matches = {
            "object": lambda value: isinstance(value, dict),
            "array": lambda value: isinstance(value, list),
            "string": lambda value: isinstance(value, str),
            "boolean": lambda value: isinstance(value, bool),
            "integer": lambda value: isinstance(value, int) and not isinstance(value, bool),
            "number": lambda value: isinstance(value, (int, float)) and not isinstance(value, bool),
        }[expected](instance)
        if not matches:
            errors.append(f"{path}: expected {expected}, got {type(instance).__name__}")
            return errors
    if isinstance(instance, dict):
        for key in schema.get("required", []):
            if key not in instance:
                errors.append(f"{path}: missing required field {key!r}")
        for key, subschema in schema.get("properties", {}).items():
            if key in instance:
                errors.extend(check(instance[key], subschema, root, f"{path}.{key}"))
    if isinstance(instance, list) and "items" in schema:
        for index, item in enumerate(instance):
            errors.extend(check(item, schema["items"], root, f"{path}[{index}]"))
    if (
        isinstance(instance, int)
        and not isinstance(instance, bool)
        and "minimum" in schema
        and instance < schema["minimum"]
    ):
        errors.append(f"{path}: {instance} below minimum {schema['minimum']}")
    if isinstance(instance, str) and "pattern" in schema and not re.search(schema["pattern"], instance):
        errors.append(f"{path}: {instance!r} does not match {schema['pattern']}")
    return errors


def run_json(*args: str, expect: int = 0) -> dict:
    completed = subprocess.run(
        [sys.executable, "-m", "bio_scroll", *args],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
        capture_output=True,
        check=False,
    )
    if completed.returncode != expect:
        raise AssertionError(f"unexpected exit {completed.returncode}: {completed.stderr or completed.stdout}")
    return json.loads(completed.stdout)


class JsonContracts(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def load(self, name: str) -> dict:
        return json.loads(SCHEMAS[name].read_text(encoding="utf-8"))

    def project(self, name: str = "project", record: bool = True) -> Path:
        target = self.root / name
        target.mkdir()
        if record:
            (target / "记录.md").write_text(FIXTURE.read_text(encoding="utf-8"), encoding="utf-8")
            # The fixture record references this manifest, which in turn points
            # at ../data/, so keep the fixture layout that strict checks expect.
            (target / "data-manifest.json").write_text(
                (ROOT / "tests/fixtures/records/data-manifest.json").read_text(encoding="utf-8"),
                encoding="utf-8",
            )
            data = target.parent / "data"
            data.mkdir(exist_ok=True)
            image = ROOT / "tests/fixtures/data/example-cell-culture.tif"
            if not (data / image.name).exists():
                (data / image.name).write_bytes(image.read_bytes())
        return target

    def test_list_matches_project_index_schema(self):
        payload = run_json("list", str(self.project()), "--json")
        schema = self.load("project-index")
        self.assertEqual(check(payload, schema, schema), [])
        self.assertEqual(payload["summary"]["records"], 1)
        self.assertEqual(len(payload["records"]), 1)

    def test_list_empty_project_and_unicode_path(self):
        empty = self.root / "空 项目"
        empty.mkdir()
        payload = run_json("list", str(empty), "--json")
        schema = self.load("project-index")
        self.assertEqual(check(payload, schema, schema), [])
        self.assertEqual(payload["records"], [])
        self.assertIn("空 项目", payload["root"])

    def test_search_matches_search_schema_and_caps_excerpt(self):
        payload = run_json("search", str(self.project()), "细胞", "--json")
        schema = self.load("project-search")
        self.assertEqual(check(payload, schema, schema), [])
        self.assertGreaterEqual(len(payload["matches"]), 1)
        for match in payload["matches"]:
            self.assertGreaterEqual(match["line"], 1)
            self.assertLessEqual(len(match["excerpt"]), 240)

    def test_search_without_match_still_satisfies_schema(self):
        payload = run_json("search", str(self.project()), "没有这个关键词", "--json")
        schema = self.load("project-search")
        self.assertEqual(check(payload, schema, schema), [])
        self.assertEqual(payload["matches"], [])
        self.assertEqual(payload["summary"]["matches"], 0)

    def test_validate_valid_record(self):
        payload = run_json("validate", str(self.project()), "--json")
        schema = self.load("validation-report")
        self.assertEqual(check(payload, schema, schema), [])
        self.assertTrue(payload["passed"])
        self.assertEqual(payload["summary"]["errors"], 0)

    def test_validate_empty_project_reports_error_contract(self):
        empty = self.root / "empty"
        empty.mkdir()
        payload = run_json("validate", str(empty), "--json", expect=1)
        schema = self.load("validation-report")
        self.assertEqual(check(payload, schema, schema), [])
        self.assertFalse(payload["passed"])
        self.assertEqual(payload["error"], "NO_RECORDS")
        self.assertEqual(payload["records"], [])

    def test_validate_invalid_record_emits_documented_issue_codes(self):
        broken = self.root / "broken"
        broken.mkdir()
        text = FIXTURE.read_text(encoding="utf-8").replace("# ", "#", 1)
        (broken / "broken.md").write_text(text, encoding="utf-8")
        payload = run_json("validate", str(broken), "--json", expect=1)
        schema = self.load("validation-report")
        self.assertEqual(check(payload, schema, schema), [])
        self.assertFalse(payload["passed"])
        codes = [issue["code"] for record in payload["records"] for issue in record["errors"]]
        self.assertIn("TITLE_MISSING", codes)
        self.assertTrue(all(re.fullmatch(r"[A-Z][A-Z0-9_]*", code) for code in codes))

    def test_doctor_matches_schema_with_warning(self):
        payload = run_json("doctor", str(self.project()), "--json")
        schema = self.load("doctor-report")
        self.assertEqual(check(payload, schema, schema), [])
        self.assertTrue(payload["passed"])
        self.assertGreaterEqual(payload["summary"]["warnings"], 1)
        for issue in payload["issues"]:
            self.assertTrue(re.fullmatch(r"[A-Z][A-Z0-9_]*", issue["code"]))

    def test_doctor_empty_project_and_unicode_path(self):
        empty = self.root / "空 项目"
        empty.mkdir()
        payload = run_json("doctor", str(empty), "--json")
        schema = self.load("doctor-report")
        self.assertEqual(check(payload, schema, schema), [])
        self.assertEqual(payload["issues"], [])
        self.assertIn("空 项目", payload["root"])

    def test_doctor_strict_warning_becomes_failure(self):
        target = self.project()
        payload = run_json("doctor", str(target), "--strict", "--json", expect=1)
        schema = self.load("doctor-report")
        self.assertEqual(check(payload, schema, schema), [])
        self.assertFalse(payload["passed"])

    def test_doctor_deep_manifest_mismatch_keeps_schema(self):
        target = self.project()
        image = target.parent / "data" / "example-cell-culture.tif"
        image.write_bytes(image.read_bytes() + b"tampered")
        payload = run_json("doctor", str(target), "--deep", "--json", expect=1)
        schema = self.load("doctor-report")
        self.assertEqual(check(payload, schema, schema), [])
        self.assertGreaterEqual(payload["summary"]["errors"], 1)
        self.assertTrue(payload["issues"])


if __name__ == "__main__":
    unittest.main()
