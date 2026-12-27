"""Central registry of project-level relationship error codes.

These codes cover the lifecycle, history, ledger, manifest, transaction, and
plan relationship checks reported through the CLI envelope. Record-content
validator codes (missing sections, placeholders, vague procedure text, and so
on) are not listed here; they are documented with the record rules instead.

The test suite keeps this constant set, the emitted source literals, and the
documented registry in `docs/error-codes.md` three-way aligned.
"""
from __future__ import annotations

from typing import Final

#: Prefixes that identify a project-level relationship error code.
CODE_PREFIXES: Final = ("FINAL", "HISTORY", "LEDGER", "MANIFEST", "TRANSACTION", "PLAN")

#: Registered codes that do not follow a ``PREFIX_*`` family pattern.
STANDALONE_CODES: Final = ("FINALIZATION_BLOCKED",)

#: Stable project-level error codes in this registry.
PROJECT_ERROR_CODES: Final[frozenset[str]] = frozenset(
    {
        "FINALIZATION_BLOCKED",
        "FINAL_HASH_MISMATCH",
        "FINAL_MANIFEST_MISMATCH",
        "FINAL_MARKER_INVALID",
        "FINAL_MARKER_MISSING",
        "FINAL_MARKER_ORPHAN",
        "FINAL_STATUS_MISMATCH",
        "HISTORY_HASH_MISMATCH",
        "HISTORY_HASH_MISSING",
        "HISTORY_ID_MISMATCH",
        "HISTORY_MANIFEST_MISMATCH",
        "HISTORY_MARKER_UNLINKED",
        "HISTORY_METADATA_INVALID",
        "HISTORY_METADATA_MISSING",
        "HISTORY_MISSING",
        "HISTORY_MISSING_INTERMEDIATE",
        "HISTORY_ORPHAN",
        "HISTORY_STATE_INVALID",
        "HISTORY_TRANSACTION_ABORTED",
        "HISTORY_TRANSACTION_PENDING",
        "HISTORY_VERIFICATION_FAILED",
        "HISTORY_VERSION_AMBIGUOUS",
        "HISTORY_VERSION_NOT_FOUND",
        "LEDGER_CONFLICT",
        "LEDGER_DATE_MISMATCH",
        "LEDGER_DUPLICATE_ID",
        "LEDGER_FIELD_CONFLICT",
        "LEDGER_HEADER_DUPLICATE",
        "LEDGER_HEADER_INCOMPLETE",
        "LEDGER_ID_MISSING",
        "LEDGER_ID_UNKNOWN",
        "LEDGER_INVALID",
        "LEDGER_MISSING",
        "LEDGER_MULTIPLE",
        "LEDGER_PATH_ABSOLUTE",
        "LEDGER_PATH_CONFLICT",
        "LEDGER_PATH_MISMATCH",
        "LEDGER_PATH_MISSING",
        "LEDGER_READ_ERROR",
        "LEDGER_RECONCILE_CONFLICT",
        "LEDGER_RECONCILE_STALE",
        "LEDGER_RECORDER_MISMATCH",
        "LEDGER_ROW_INVALID",
        "LEDGER_STATUS_MISMATCH",
        "MANIFEST_ALREADY_LINKED",
        "MANIFEST_CHANGED",
        "MANIFEST_DUPLICATE_PATH",
        "MANIFEST_EMPTY",
        "MANIFEST_EXISTS",
        "MANIFEST_FORMAT",
        "MANIFEST_ID_MISMATCH",
        "MANIFEST_ID_MISSING",
        "MANIFEST_INVALID",
        "MANIFEST_MANUAL_CONFLICT",
        "MANIFEST_MISSING",
        "MANIFEST_OUTPUT_INPUT_CONFLICT",
        "MANIFEST_PATH_MISMATCH",
        "MANIFEST_READ_ERROR",
        "MANIFEST_REFRESH_FINALIZED",
        "MANIFEST_REFRESH_TARGET",
        "MANIFEST_SAMPLE_UNRESOLVED",
        "MANIFEST_UNLINKED",
        "MANIFEST_UNREADABLE",
        "MANIFEST_UNRESOLVED",
        "PLAN_DATE_INVALID",
        "PLAN_SOURCE_NOT_FOUND",
        "TRANSACTION_CONFLICT",
        "TRANSACTION_FORMAT",
        "TRANSACTION_MANIFEST_INVALID",
        "TRANSACTION_MANIFEST_MISSING",
        "TRANSACTION_NOT_COMPLETABLE",
        "TRANSACTION_NOT_FOUND",
        "TRANSACTION_PENDING",
        "TRANSACTION_STATE_INVALID",
    }
)


def project_error(code: str, message: str) -> ValueError:
    """Build a :class:`ValueError` carrying a stable code for the shared envelope."""
    if code not in PROJECT_ERROR_CODES:
        raise ValueError(f"INTERNAL_ERROR: unknown project error code {code!r}")
    return ValueError(f"{code}: {message}")
