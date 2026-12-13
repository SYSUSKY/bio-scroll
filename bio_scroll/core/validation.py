"""Structured validation issues shared by record checks and exporters."""
from __future__ import annotations

import re
from dataclasses import dataclass, replace

DEFAULT_CODE = "RECORD_VALIDATION"

CODE_FIELDS: dict[str, str] = {
    "FILE_NOT_FOUND": "path",
    "FRONTMATTER_MISSING": "frontmatter",
    "FRONTMATTER_DUPLICATE_KEY": "frontmatter",
    "DATE_MISSING": "date",
    "DATE_INVALID": "date",
    "DATE_FUTURE": "date",
    "EXPERIMENT_TYPE_MISSING": "experiment_type",
    "RECORDER_MISSING": "recorder",
    "STATUS_INVALID": "status",
    "RECORD_ID_MISSING": "record_id",
    "RECORD_ID_FORMAT": "record_id",
    "RECORD_DATE_MISMATCH": "record_id",
    "TITLE_MISSING": "title",
    "TITLE_FORMAT": "title",
    "TITLE_DATE_MISMATCH": "title",
    "INFO_LINE_MISSING": "body.info_line",
    "INFO_RECORDER_MISMATCH": "body.info_line",
    "INFO_DATE_INVALID": "body.info_line",
    "INFO_DATE_EARLIER": "body.info_line",
    "INFO_LOCATION_MISMATCH": "body.info_line",
    "RESOURCE_FIELDS_MISSING": "resources",
    "SECTION_MISSING": "sections",
    "MULTIDAY_DATE_INVALID": "sections",
    "MULTIDAY_DATE_ORDER": "sections",
    "MULTIDAY_DATE_EARLY": "sections",
    "PURPOSE_MISSING": "sections.purpose",
    "PURPOSE_EMPTY": "sections.purpose",
    "PROCEDURE_MISSING": "sections.procedure",
    "PROCEDURE_TOO_SHORT": "sections.procedure",
    "PROCEDURE_VALUES": "sections.procedure",
    "PROCEDURE_VAGUE": "sections.procedure",
    "DISCUSSION_TOO_SHORT": "sections.discussion",
    "DISCUSSION_NO_PROTOCOL": "sections.discussion",
    "RESULT_EMPTY": "sections.result",
    "RESULT_NOT_OBSERVABLE": "sections.result",
    "SUMMARY_EMPTY": "sections.summary",
    "DISCUSSION_EMPTY": "sections.discussion",
    "SECTION_ORDER": "sections",
    "PLACEHOLDER_PENDING": "placeholders",
    "PLACEHOLDER_UNNAMED": "placeholders",
    "SPECIALIZED_TABLE_EMPTY": "tables",
    "KEY_TABLE_EMPTY": "tables",
    "MANIFEST_ID_MISMATCH": "manifest.record_id",
    "ENTRY_ID_MISMATCH": "manifest.entries.record_id",
    "SAMPLE_MISMATCH": "manifest.sample_id",
    "SAMPLE_UNRESOLVED": "manifest.sample_id",
    "MANIFEST_PATH_MISMATCH": "manifest",
    "MANIFEST_MISSING": "manifest",
    "MANIFEST_INVALID": "manifest",
    "MANIFEST_EMPTY": "manifest.entries",
    "MANIFEST_FORMAT": "manifest",
    "MANIFEST_ID_MISSING": "manifest.record_id",
    "MANIFEST_READ_ERROR": "manifest",
    "PATH_MISSING": "manifest.entries.file_path",
    "HASH_MISSING": "manifest.entries.sha256",
    "HASH_MISMATCH": "manifest.entries.sha256",
    "SIZE_MISMATCH": "manifest.entries.size_bytes",
    "FILE_MISSING": "manifest.entries.file_path",
    "FILE_UNREADABLE": "manifest.entries.file_path",
    "DUPLICATE_ID": "record_id",
    "RECORD_READ_ERROR": "path",
    "RECORD_SCAN_ERROR": "path",
    "FINAL_HASH_MISMATCH": "status",
    "FINAL_MANIFEST_MISMATCH": "manifest",
    "HISTORY_MANIFEST_MISMATCH": "history.manifest",
    "FINAL_MARKER_MISSING": "status",
    "FINAL_MARKER_ORPHAN": "status",
    "HISTORY_METADATA_MISSING": "history.metadata",
    "HISTORY_METADATA_INVALID": "history.metadata",
    "HISTORY_MISSING": "history",
    "HISTORY_ID_MISMATCH": "history.record_id",
    "HISTORY_HASH_MISSING": "history.sha256",
    "HISTORY_HASH_MISMATCH": "history.sha256",
    "HISTORY_VERIFICATION_FAILED": "history",
    "HISTORY_STATE_INVALID": "history.state",
    "HISTORY_TRANSACTION_PENDING": "history.state",
    "HISTORY_TRANSACTION_ABORTED": "history.state",
    "HISTORY_ORPHAN": "history.record_id",
    "LEDGER_MISSING": "ledger",
    "LEDGER_INVALID": "ledger",
    "LEDGER_HEADER_INCOMPLETE": "ledger",
    "LEDGER_ROW_INVALID": "ledger",
    "LEDGER_READ_ERROR": "ledger",
    "LEDGER_ID_MISSING": "ledger.record_id",
    "LEDGER_ID_UNKNOWN": "ledger.record_id",
    "LEDGER_DUPLICATE_ID": "ledger.record_id",
    "LEDGER_PATH_MISSING": "ledger.file_path",
    "LEDGER_PATH_MISMATCH": "ledger.file_path",
    "LEDGER_PATH_ABSOLUTE": "ledger.file_path",
    "LEDGER_STATUS_MISMATCH": "ledger.status",
    "LEDGER_DATE_MISMATCH": "ledger.date",
    "LEDGER_RECORDER_MISMATCH": "ledger.recorder",
    "LEDGER_MULTIPLE": "ledger",
    "TITLE_TOO_LONG": "title",
    "MATERIALS_EMPTY": "sections.materials",
    "RESOURCE_COLUMN_MISSING": "resources",
    "KEY_TABLE_ROWS_MISSING": "tables",
    "SPECIALIZED_TABLE_MISSING": "tables",
    "ANOMALIES_WEAK": "sections.anomalies",
    "ANOMALIES_MISSING": "sections.anomalies",
    "ANOMALIES_EMPTY": "sections.anomalies",
    "RESULT_CAUSAL": "sections.result",
    "SUMMARY_TOO_SHORT": "sections.summary",
    "SUMMARY_CAUSAL": "sections.summary",
    "DISCUSSION_NO_ANALYSIS": "sections.discussion",
    "STATS_MISSING": "design.statistics",
    "TEMPERATURE_SYMBOLS": "body.units",
    "BACKFILL_REASON_MISSING": "body.backfill",
    "FINAL_MARKER_INVALID": "status",
    "FINAL_STATUS_MISMATCH": "status",
    "ALREADY_FINALIZED": "status",
    "AMEND_REQUIRES_FINAL": "status",
    "FINALIZATION_BLOCKED": "status",
    "PROFILE_ITEM_MISSING": "profile",
    "RAW_DATA_MISSING": "data.raw",
    "VAGUE_AMOUNT": "body.amounts",
    "UNIT_NONSTANDARD": "body.units",
}

_CODE_RE = re.compile(r"^([A-Z][A-Z0-9_]*):\s*(.*)$", re.DOTALL)


@dataclass(frozen=True)
class ValidationIssue:
    """One machine-readable validation finding."""

    code: str
    message: str
    severity: str
    field: str = ""
    location: str = ""
    hint: str = ""
    raw: str = ""

    def __str__(self) -> str:
        """Keep human output compatible with the pre-1.2 message strings."""
        return self.raw or self.message

    def to_dict(self) -> dict[str, str]:
        data = {
            "code": self.code,
            "severity": self.severity,
            "field": self.field,
            "message": self.message,
        }
        if self.location:
            data["location"] = self.location
        if self.hint:
            data["hint"] = self.hint
        return data


def make_issue(
    message: str,
    severity: str = "error",
    *,
    code: str | None = None,
    field: str | None = None,
    location: str = "",
    hint: str = "",
) -> ValidationIssue:
    """Build an issue, accepting legacy ``CODE: message`` strings."""
    parsed_code = ""
    detail = message
    match = _CODE_RE.match(message)
    if match:
        parsed_code, detail = match.group(1), match.group(2).strip()
    resolved_code = code or parsed_code or DEFAULT_CODE
    resolved_field = field if field is not None else CODE_FIELDS.get(resolved_code, "")
    return ValidationIssue(
        code=resolved_code,
        message=message if code else detail,
        severity=severity,
        field=resolved_field,
        location=location,
        hint=hint,
        raw=message,
    )


def promote_warnings(issues: list[ValidationIssue]) -> list[ValidationIssue]:
    """Return warning issues with error severity for strict mode."""
    return [replace(issue, severity="error") for issue in issues]
