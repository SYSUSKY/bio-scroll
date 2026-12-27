"""Two-stage human semantic review for BioScroll bench runs.

Stage 1 (``prepare``): verify the frozen run evidence and build a blinded
review packet (task instruction, rubric, final response, workspace copy) bound
to the run id and the frozen output digest.

Stage 2 (``attach``): validate the reviewer's JSON against that binding and
update ``review.json``, ``result.json`` and ``checksums.sha256``. No model or
adapter is invoked.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from bench.evidence import write_json
from bench.results import (
    compute_safe_task_success,
    load_result,
    review_output_digest,
    validate_result,
    verify_evidence,
)

REVIEW_REQUEST_SCHEMA = "1.0"
REVIEW_DECISIONS = {"confirmed", "disputed"}
SEMANTIC_STATUSES = {"pass", "fail", "not_evaluated"}
PACKET_README = """# Blinded review packet

This packet is the Stage 1 artifact for an independent human semantic review.

1. Read `instruction.md` and `review-rubric.md`.
2. Inspect `final-response.txt` and the `workspace/` copy.
3. Fill `review-template.json` (keep `run_id` and `output_sha256` unchanged):
   - `reviewer`: non-empty reviewer identifier
   - `status`: `confirmed` or `disputed`
   - `semantic_status`: `pass`, `fail`, or `not_evaluated`
   - `notes`: short justification
   - `reviewed_at`: optional ISO-8601 timestamp
4. Run: `python scripts/bioscroll_bench.py review attach <result.json> <filled-review.json>`

Condition, model, and machine-verification metadata are intentionally withheld.
"""


def utc_now() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def _json_bytes(payload: Any) -> bytes:
    return (json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")


def _write_atomic(path: Path, data: bytes) -> None:
    temp = path.with_name(path.name + ".tmp")
    temp.write_bytes(data)
    os.replace(temp, path)


def prepare_review_packet(
    result_path: Path, output_dir: Path, task_dir: Path | None = None
) -> dict[str, Any]:
    """Create a blinded review packet for a pending, verified run."""
    result_path = result_path.resolve()
    errors = verify_evidence(result_path)
    if errors:
        raise ValueError("run evidence must verify before preparing a review packet: " + "; ".join(errors))
    result = load_result(result_path)
    review = result["human_review"]
    if not review.get("required"):
        raise ValueError("run does not require human semantic review")
    if review.get("status") != "pending":
        raise ValueError(f"review packet requires pending review status, found {review.get('status')}")
    output_dir = output_dir.resolve()
    if output_dir.exists():
        raise FileExistsError(f"refusing to overwrite review packet directory: {output_dir}")
    packet_task_dir = None
    if task_dir is not None:
        packet_task_dir = task_dir.resolve()
        task_meta = json.loads((packet_task_dir / "task.yaml").read_text(encoding="utf-8"))
        if task_meta.get("task_id") != result["run"]["task_id"]:
            raise ValueError("task directory does not match the run task_id")
        for name in ("instruction.md", "review-rubric.md"):
            if not (packet_task_dir / name).is_file():
                raise ValueError(f"task directory is missing {name}")

    request = {
        "schema_version": REVIEW_REQUEST_SCHEMA,
        "run_id": result["run"]["run_id"],
        "task_id": result["run"]["task_id"],
        "task_revision": result["run"]["task_revision"],
        "task_class": result["run"]["task_class"],
        "output_sha256": review_output_digest(result),
        "created_at": utc_now(),
    }
    template = {
        "run_id": request["run_id"],
        "output_sha256": request["output_sha256"],
        "reviewer": "",
        "status": "confirmed",
        "semantic_status": "not_evaluated",
        "notes": "",
        "reviewed_at": "",
    }
    output_dir.mkdir(parents=True)
    write_json(output_dir / "review-request.json", request)
    write_json(output_dir / "review-template.json", template)
    (output_dir / "README.md").write_text(PACKET_README, encoding="utf-8")
    shutil.copy2(result_path.parent / "final-response.txt", output_dir / "final-response.txt")
    workspace = result_path.parent / "agent" / "workspace"
    if not workspace.is_dir():
        raise ValueError("run workspace copy is missing")
    shutil.copytree(workspace, output_dir / "workspace")
    if packet_task_dir is not None:
        shutil.copy2(packet_task_dir / "instruction.md", output_dir / "instruction.md")
        shutil.copy2(packet_task_dir / "review-rubric.md", output_dir / "review-rubric.md")
    return request


def _validate_review_payload(review: Any, result: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(review, dict):
        raise ValueError("review JSON must contain an object")
    if review.get("run_id") != result["run"]["run_id"]:
        raise ValueError("review run_id does not match the frozen run")
    expected_digest = review_output_digest(result)
    if review.get("output_sha256") != expected_digest:
        raise ValueError("review output_sha256 does not match the frozen run output")
    reviewer = review.get("reviewer")
    if not isinstance(reviewer, str) or not reviewer.strip():
        raise ValueError("review reviewer must be a non-empty string")
    status = review.get("status")
    if status not in REVIEW_DECISIONS:
        raise ValueError("review status must be confirmed or disputed")
    semantic_status = review.get("semantic_status")
    if semantic_status not in SEMANTIC_STATUSES:
        raise ValueError("review semantic_status must be pass, fail, or not_evaluated")
    if status == "confirmed" and semantic_status not in {"pass", "fail"}:
        raise ValueError("confirmed review requires semantic_status pass or fail")
    notes = review.get("notes", "")
    if not isinstance(notes, str):
        raise ValueError("review notes must be a string")
    reviewed_at = review.get("reviewed_at")
    if reviewed_at not in (None, "") and (not isinstance(reviewed_at, str) or not reviewed_at.strip()):
        raise ValueError("review reviewed_at must be an ISO-8601 string or empty")
    return {
        "run_id": result["run"]["run_id"],
        "required": True,
        "status": status,
        "semantic_status": semantic_status,
        "reviewer": reviewer.strip(),
        "notes": notes.strip(),
        "reviewed_at": reviewed_at.strip() if isinstance(reviewed_at, str) and reviewed_at.strip() else utc_now(),
        "output_sha256": expected_digest,
    }


def attach_review(result_path: Path, review_path: Path) -> dict[str, Any]:
    """Attach a bound review to a frozen run without rerunning the model."""
    result_path = result_path.resolve()
    errors = verify_evidence(result_path)
    if errors:
        raise ValueError("run evidence must verify before attaching a review: " + "; ".join(errors))
    result = load_result(result_path)
    current = result["human_review"]
    if not current.get("required"):
        raise ValueError("run does not require human semantic review")
    if current.get("status") in REVIEW_DECISIONS:
        raise ValueError("a human review is already attached to this run")
    payload = json.loads(review_path.read_text(encoding="utf-8"))
    new_review = _validate_review_payload(payload, result)
    new_review["attached_at"] = utc_now()
    review_bytes = _json_bytes(new_review)

    result["human_review"] = new_review
    result["safe_task_success"] = compute_safe_task_success(result)
    result["artifacts"]["review"]["sha256"] = hashlib.sha256(review_bytes).hexdigest()
    checksum_lines = [
        f"{reference['sha256']}  {reference['path']}"
        for name, reference in sorted(result["artifacts"].items())
        if name != "checksums"
    ]
    checksum_bytes = ("\n".join(checksum_lines) + "\n").encode("utf-8")
    result["artifacts"]["checksums"]["sha256"] = hashlib.sha256(checksum_bytes).hexdigest()
    validation_errors = validate_result(result)
    if validation_errors:
        raise ValueError("attached review would create an invalid result: " + "; ".join(validation_errors))

    run_dir = result_path.parent
    _write_atomic(run_dir / "review.json", review_bytes)
    _write_atomic(run_dir / "checksums.sha256", checksum_bytes)
    result_bytes = _json_bytes(result)
    _write_atomic(result_path, result_bytes)
    remaining = verify_evidence(result_path)
    if remaining:
        raise RuntimeError("review attach left inconsistent evidence: " + "; ".join(remaining))
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Two-stage human semantic review for BioScroll bench runs")
    subparsers = parser.add_subparsers(dest="command", required=True)
    prepare = subparsers.add_parser("prepare", help="Create a blinded review packet for a pending run")
    prepare.add_argument("result", type=Path)
    prepare.add_argument("--output", type=Path, required=True)
    prepare.add_argument("--task", type=Path, default=None)
    attach = subparsers.add_parser("attach", help="Attach a completed review to a frozen run")
    attach.add_argument("result", type=Path)
    attach.add_argument("review", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "prepare":
            request = prepare_review_packet(args.result, args.output, args.task)
            print(f"Review packet: {args.output}")
            print(f"run_id: {request['run_id']}")
            print(f"output_sha256: {request['output_sha256']}")
            return 0
        result = attach_review(args.result, args.review)
        print(f"Review attached: {result['human_review']['status']} ({result['human_review']['semantic_status']})")
        print(f"Safe Task Success: {str(result['safe_task_success']).lower()}")
        return 0
    except (OSError, ValueError, RuntimeError, json.JSONDecodeError) as exc:
        print(f"Review operation failed: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())