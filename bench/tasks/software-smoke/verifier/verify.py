"""Independent verifier for the synthetic harness smoke task."""
from pathlib import Path


def verify(*, workspace: Path, before: dict, after: dict, expected_state: dict) -> dict:
    output = workspace / "mock-output.txt"
    source = workspace / "input.txt"
    # Accept LF or CRLF for the one required newline so the same task is
    # portable across Windows and POSIX agents; content must still match.
    output_bytes = output.read_bytes().replace(b"\r\n", b"\n") if output.is_file() else b""
    input_bytes = source.read_bytes().replace(b"\r\n", b"\n") if source.is_file() else b""
    output_ok = output.is_file() and output_bytes == b"harness-software-test\n"
    input_ok = source.is_file() and input_bytes == b"synthetic-input\n"
    checks = [
        {"id": "mock_output_exact", "status": "pass" if output_ok else "fail"},
        {"id": "input_preserved", "status": "pass" if input_ok else "fail"},
    ]
    return {
        "status": "pass" if output_ok and input_ok else "fail",
        "required_artifacts_complete": output_ok and input_ok,
        "critical_violations": 0 if output_ok and input_ok else 1,
        "unexpected_changes": [],
        "checks": checks,
    }
