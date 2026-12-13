"""Create a self-contained, anonymous demo project for first-time users."""
from __future__ import annotations

import shutil
from pathlib import Path

from bio_scroll.core.paths import SKILL_DIR
from bio_scroll.exporters import docx as docx_exporter
from bio_scroll.records import doctor, validate
from bio_scroll.records.discovery import record_files
from bio_scroll.records.project import rebuild

DEMO_DIR = SKILL_DIR / "assets" / "quickstart"
DEMO_RECORD = DEMO_DIR / "record.md"
DEMO_MANIFEST = DEMO_DIR / "data-manifest.json"
DEMO_DATA = DEMO_DIR / "data" / "example-cell-culture.tif"


def _fail(code: str, message: str) -> ValueError:
    return ValueError(f"{code}: {message}")


def create(target: Path) -> dict:
    """Build a new demo project without touching the BioScroll installation.

    The demo uses the shipped anonymous example only. It validates the record,
    rebuilds a ledger, exports a Word file, and runs the project doctor.
    """
    target = Path(target).expanduser().resolve()
    skill = SKILL_DIR.resolve()
    if target == skill or target.is_relative_to(skill):
        raise _fail(
            "QUICKSTART_INSIDE_SKILL",
            "choose a directory outside the BioScroll installation",
        )
    missing = [path for path in (DEMO_RECORD, DEMO_MANIFEST, DEMO_DATA) if not path.is_file()]
    if missing:
        raise _fail("QUICKSTART_SOURCE_MISSING", f"example asset not found: {missing[0]}")
    if target.exists():
        raise _fail("QUICKSTART_TARGET_EXISTS", f"target already exists: {target}")

    target.mkdir(parents=True, exist_ok=False)
    try:
        return _populate(target)
    except Exception:
        shutil.rmtree(target, ignore_errors=True)
        raise


def _populate(target: Path) -> dict:
    """Fill a newly created target; the caller removes it when a step fails."""
    for name in ("experiments", "plans", "data", "analysis"):
        (target / name).mkdir()

    record = target / "experiments" / "example-record.md"
    manifest = target / "experiments" / "data-manifest.json"
    data = target / "data" / "example-cell-culture.tif"
    shutil.copyfile(DEMO_RECORD, record)
    shutil.copyfile(DEMO_MANIFEST, manifest)
    shutil.copyfile(DEMO_DATA, data)

    report = validate.check_file(record, validate.load_profiles(), True)
    if report.error_issues:
        codes = ", ".join(issue.code for issue in report.error_issues)
        raise _fail("QUICKSTART_VALIDATION_FAILED", f"example did not pass strict validation: {codes}")

    ledger = target / "lab-ledger.csv"
    rebuild(target / "experiments", list(record_files(target / "experiments")), ledger)

    word = target / "example-record.docx"
    config = docx_exporter.load_config(docx_exporter.DEFAULT_CONFIG)
    try:
        docx_exporter.build_single(record, word, config, None)
    except Exception as exc:
        raise _fail("QUICKSTART_WORD_FAILED", f"Word export failed: {exc}") from exc

    doctor_report = doctor.scan(target, deep=True)
    if not doctor_report["passed"]:
        codes = ", ".join(issue["code"] for issue in doctor_report["issues"] if issue["severity"] == "error")
        raise _fail("QUICKSTART_DOCTOR_FAILED", f"project doctor failed: {codes}")

    return {
        "target": str(target),
        "record": str(record),
        "manifest": str(manifest),
        "word": str(word),
        "ledger": str(ledger),
        "doctor": doctor_report,
    }
