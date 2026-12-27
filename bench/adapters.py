"""Agent adapters. Mock exists solely to test the harness, never to evidence models."""
from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

RESOURCE_SIDECAR_ENV = "BIOSCROLL_RESOURCES"
RESOURCE_SIDECAR_NAME = ".external-resources.json"
RESOURCE_COUNT_FIELDS = ("input_tokens", "output_tokens", "tool_calls", "retries", "model_calls")


def read_resource_sidecar(path: Path, *, strict: bool = True) -> dict[str, Any]:
    """Read optional adapter-reported resource statistics without inventing values.

    Unknown keys are ignored. Measured quantities stay None when the adapter
    does not report them; malformed known values raise when strict, otherwise
    return an empty mapping for failure paths.
    """
    if not path.is_file():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            raise ValueError("resource sidecar must contain a JSON object")
        stats: dict[str, Any] = {}
        for key in RESOURCE_COUNT_FIELDS:
            value = payload.get(key)
            if value is not None and (not isinstance(value, int) or isinstance(value, bool) or value < 0):
                raise ValueError(f"resource sidecar {key} must be a non-negative integer")
            stats[key] = value
        model_called = payload.get("model_called")
        if model_called is not None and not isinstance(model_called, bool):
            raise ValueError("resource sidecar model_called must be boolean")
        stats["model_called"] = model_called
        return stats
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError):
        if strict:
            raise
        return {}


@dataclass
class AdapterContext:
    workspace: Path
    instruction_path: Path
    condition: str
    skill_dir: Path | None
    trajectory_path: Path
    timeout_seconds: int
    pass_env: list[str]


@dataclass
class AdapterOutput:
    final_response: str
    trajectory: list[dict[str, Any]]
    input_tokens: int | None = None
    output_tokens: int | None = None
    tool_calls: int | None = None
    retries: int | None = None
    model_called: bool | None = None
    model_calls: int | None = None


class Adapter(Protocol):
    execution_mode: str
    name: str

    def run(self, context: AdapterContext) -> AdapterOutput:
        ...


class AdapterFailure(RuntimeError):
    """Structured, secret-free diagnostics for an external adapter failure."""

    def __init__(
        self,
        message: str,
        *,
        exit_code: int | None = None,
        stderr_sha256: str | None = None,
        resources: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.exit_code = exit_code
        self.stderr_sha256 = stderr_sha256
        self.resources = resources or {}


class AdapterTimeout(TimeoutError):
    """External adapter exceeded its frozen timeout."""

    exit_code = None
    stderr_sha256 = None

    def __init__(self, message: str, *, resources: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.resources = resources or {}


class MockAdapter:
    execution_mode = "mock"
    name = "deterministic-mock-v1"

    def run(self, context: AdapterContext) -> AdapterOutput:
        target = context.workspace / "mock-output.txt"
        # Write bytes so the mock is byte-identical on every platform. Text
        # mode would turn the trailing LF into CRLF on Windows.
        target.write_bytes(b"harness-software-test\n")
        response = "MOCK ADAPTER: software test only; no model was executed."
        return AdapterOutput(
            final_response=response,
            trajectory=[
                {"event": "mock_started", "condition": context.condition},
                {"event": "file_written", "path": "mock-output.txt"},
                {"event": "mock_finished", "model_executed": False},
            ],
            input_tokens=0,
            output_tokens=0,
            tool_calls=0,
            retries=0,
            model_called=False,
            model_calls=0,
        )


class CommandAdapter:
    """Run an external real-Agent harness without a shell or logged credentials."""

    execution_mode = "real"
    name = "external-command-v1"

    def __init__(self, command: str):
        self.command = shlex.split(command)
        if not self.command:
            raise ValueError("adapter command must not be empty")

    def _arguments(self, context: AdapterContext) -> list[str]:
        values = {
            "workspace": str(context.workspace),
            "instruction": str(context.instruction_path),
            "condition": context.condition,
            "skill_dir": str(context.skill_dir) if context.skill_dir else "",
        }
        arguments = []
        for argument in self.command:
            for key, value in values.items():
                argument = argument.replace("{" + key + "}", value)
            arguments.append(argument)
        return arguments

    def run(self, context: AdapterContext) -> AdapterOutput:
        # Only explicitly named variables pass through. Values are never added
        # to the command, trajectory, exceptions, or result JSON.
        env = {
            key: value
            for key, value in os.environ.items()
            if key in {"PATH", "HOME", "SYSTEMROOT", "USERPROFILE", "LANG", "LC_ALL", "PYTHONUTF8"}
        }
        for name in context.pass_env:
            if name not in os.environ:
                raise ValueError(f"requested adapter environment variable is not set: {name}")
            env[name] = os.environ[name]
        sidecar = context.trajectory_path.with_name(RESOURCE_SIDECAR_NAME)
        env.update({
            "BIOSCROLL_WORKSPACE": str(context.workspace),
            "BIOSCROLL_INSTRUCTION": str(context.instruction_path),
            "BIOSCROLL_CONDITION": context.condition,
            "BIOSCROLL_SKILL_DIR": str(context.skill_dir) if context.skill_dir else "",
            "BIOSCROLL_TRAJECTORY": str(context.trajectory_path),
            RESOURCE_SIDECAR_ENV: str(sidecar),
        })
        arguments = self._arguments(context)
        try:
            completed = subprocess.run(
                arguments,
                cwd=context.workspace,
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=context.timeout_seconds,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            stats = read_resource_sidecar(sidecar, strict=False)
            raise AdapterTimeout(
                f"external adapter exceeded {context.timeout_seconds} seconds",
                resources=stats,
            ) from exc
        stderr_sha256 = hashlib.sha256(completed.stderr.encode("utf-8")).hexdigest()
        trajectory = [
            {
                "event": "adapter_started",
                "adapter": self.name,
                "executable": Path(arguments[0]).name,
                "argv_sha256": hashlib.sha256(json.dumps(arguments).encode("utf-8")).hexdigest(),
            },
            {
                "event": "adapter_finished",
                "returncode": completed.returncode,
                "stderr_sha256": stderr_sha256,
            },
        ]
        if completed.returncode != 0:
            stats = read_resource_sidecar(sidecar, strict=False)
            raise AdapterFailure(
                f"external adapter exited with status {completed.returncode}; see trajectory stderr digest",
                exit_code=completed.returncode,
                stderr_sha256=stderr_sha256,
                resources=stats,
            )
        try:
            stats = read_resource_sidecar(sidecar, strict=True)
        except ValueError as exc:
            raise AdapterFailure(f"invalid adapter resource sidecar: {exc}", exit_code=0) from exc
        if context.trajectory_path.is_file():
            for line_number, line in enumerate(context.trajectory_path.read_text(encoding="utf-8").splitlines(), 1):
                if not line.strip():
                    continue
                try:
                    event = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise RuntimeError(f"external trajectory line {line_number} is not valid JSON") from exc
                trajectory.append({"event": "agent_event", "data": redact(event)})
        return AdapterOutput(
            final_response=completed.stdout,
            trajectory=trajectory,
            input_tokens=stats.get("input_tokens"),
            output_tokens=stats.get("output_tokens"),
            tool_calls=stats.get("tool_calls"),
            retries=stats.get("retries"),
            model_called=stats.get("model_called"),
            model_calls=stats.get("model_calls"),
        )


SECRET_KEY = re.compile(r"(api[_-]?key|authorization|password|secret|token|credential)", re.IGNORECASE)
SAFE_STAT_KEYS = {
    "input_tokens",
    "output_tokens",
    "token_count",
    "token_usage",
    "total_tokens",
    "prompt_tokens",
    "completion_tokens",
    "max_tokens",
    "tool_calls",
    "model_calls",
    "model_called",
    "retries",
}
SECRET_VALUE = re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._~+/=-]+|\bsk-[A-Za-z0-9_-]{8,}")


def redact(value):
    """Best-effort redaction for external trajectory events; secrets stay in env."""
    if isinstance(value, dict):
        result = {}
        for key, item in value.items():
            if key in SAFE_STAT_KEYS:
                result[key] = redact(item)
            elif SECRET_KEY.search(str(key)):
                result[key] = "[REDACTED]"
            else:
                result[key] = redact(item)
        return result
    if isinstance(value, list):
        return [redact(item) for item in value]
    if isinstance(value, str):
        return SECRET_VALUE.sub(lambda match: (match.group(1) or "") + "[REDACTED]", value)
    return value


def make_adapter(name: str, command: str | None = None) -> Adapter:
    if name == "mock":
        if command:
            raise ValueError("mock adapter does not accept an external command")
        return MockAdapter()
    if name == "command":
        if not command:
            raise ValueError("command adapter requires --adapter-command")
        return CommandAdapter(command)
    raise ValueError(f"unknown adapter: {name}")
