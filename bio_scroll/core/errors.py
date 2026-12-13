"""Shared machine-readable error envelope for CLI failures."""
from __future__ import annotations

import json
import re
from typing import Any

CODE_RE = re.compile(r"^([A-Z][A-Z0-9_]*):\s*(.*)$", re.DOTALL)


def classify_error(exc: BaseException) -> tuple[str, str, bool]:
    """Extract a stable error code and readable message from an exception."""
    if isinstance(exc, ValueError):
        match = CODE_RE.match(str(exc))
        if match:
            return match.group(1), match.group(2), True
        return "VALUE_ERROR", str(exc), True
    if isinstance(exc, FileNotFoundError):
        return "FILE_NOT_FOUND", str(exc), True
    if isinstance(exc, FileExistsError):
        return "OUTPUT_EXISTS", str(exc), True
    if isinstance(exc, UnicodeError):
        return "TEXT_ENCODING_ERROR", str(exc), True
    if isinstance(exc, json.JSONDecodeError):
        return "JSON_INVALID", str(exc), True
    if isinstance(exc, OSError):
        return "FILE_SYSTEM_ERROR", str(exc), True
    if isinstance(exc, RuntimeError):
        return "RUNTIME_ERROR", str(exc), False
    return "INTERNAL_ERROR", str(exc), False


def error_payload(
    exc: BaseException,
    location: str = "",
    details: list[str] | None = None,
    *,
    module: str = "",
    field: str = "",
    hint: str = "",
    suggestion: str = "",
) -> dict[str, Any]:
    code, message, recoverable = classify_error(exc)
    return {
        "schema_version": "1.0",
        "passed": False,
        "error": code,
        "message": message,
        "location": location,
        "module": module,
        "field": field,
        "recoverable": recoverable,
        "hint": hint,
        "suggestion": suggestion,
        "details": details or [],
    }


def format_error_json(payload: dict[str, Any]) -> str:
    return json.dumps(payload, ensure_ascii=False, indent=2)
