"""Two-stage human semantic review for BioScroll bench runs.

Stage 1 (``prepare``): verify the frozen run evidence and build a blinded
review packet (task instruction, rubric, final response, workspace copy) bound
to the run id, frozen output digest, filesystem snapshot, task revision,
task digest, and rubric digest. The copied workspace is re-hashed and must
equal the frozen filesystem-after snapshot.

Stage 2 (``attach``): validate the reviewer's JSON against that binding,
preserve the original pending result as an append-only artifact, write a
review-attachment record, and update ``review.json``, ``result.json`` and
``checksums.sha256``. No model or adapter is invoked.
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

from bench.evidence import snapshot_filesystem, task_digest, write_json
from bench.results import (
    HEX_256,
    canonical_sha256,
    compute_safe_task_success,
    filesystem_snapshot_sha256,
    load_result,
    review_output_digest,
    sha256_file,
    validate_result,
    verify_evidence,
)

REVIEW_REQUEST_SCHEMA = "1.0"
REVIEW_ATTACHMENT_SCHEMA = "1.0"
REVIEW_DECISIONS = {"confirmed", "disputed"}
SEMANTIC_STATUSES = {"pass", "fail", "not_evaluated"}
PACKET_README = """# Blinded review packet

This packet is the Stage 1 artifact for an independent human semantic review.

1. Read `instruction.md` and `review-rubric.md`.
2. Inspect `final-response.txt` and the `workspace/` copy.
3. Fill `review-template.json` (keep all run and packet digest fields unchanged):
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


def _read_artifact_json(result: dict[str, Any], root: Path, name: str) -> dict[str, Any]:
    reference = result["artifacts"].get(name)
    if not isinstance(reference, dict):
        raise ValueError(f"run evidence has no {name} artifact")
    path = (root / reference["path"]).resolve()
    if root not in path.parents or not path.is_file():
        raise ValueError(f"run evidence artifact {name} is missing")
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"run evidence artifact {name} must contain a JSON object")
    return payload


def _packet_content_entries(output_dir: Path) -> list[dict[str, str]]:
    """Digest inputs the reviewer sees, excluding the two reviewer-facing JSON files."""
    excluded = {"review-request.json", "review-template.json"}
    entries = []
    for path in sorted(output_dir.rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(output_dir).as_posix()
        if relative in excluded:
            continue
        entries.append({"path": relative, "sha256": sha256_file(path)})
    return entries


def prepare_review_packet(
    result_path: Path, output_dir: Path, task_dir: Path | None = None
) -> dict[str, Any]:
    """Create a blinded review packet for a pending, verified run."""
    result_path = result_path.resolve()
    errors = verify_evidence(result_path)
    if errors:
        raise ValueError("run evidence must verify before preparing a review packet: " + "; ".join(errors))
    result = load_result(result_path)
    run_dir = result_path.parent
    review = result["human_review"]
    if not review.get("required"):
        raise ValueError("run does not require human semantic review")
    if review.get("status") != "pending":
        raise ValueError(f"review packet requires pending review status, found {review.get('status')}")
    output_dir = output_dir.resolve()
    if output_dir.exists():
        raise FileExistsError(f"refusing to overwrite review packet directory: {output_dir}")

    after_snapshot = _read_artifact_json(result, run_dir, "filesystem_after")
    if not isinstance(after_snapshot.get("files"), list):
        raise ValueError("filesystem-after artifact has no files list")
    workspace_snapshot_sha256 = filesystem_snapshot_sha256(after_snapshot)

    packet_task_dir = None
    task_sha256 = result["provenance"].get("task_sha256")
    rubric_sha256 = None
    instruction_sha256 = None
    if task_dir is not None:
        packet_task_dir = task_dir.resolve()
        task_meta = json.loads((packet_task_dir / "task.yaml").read_text(encoding="utf-8"))
        if task_meta.get("task_id") != result["run"]["task_id"]:
            raise ValueError("task directory does not match the run task_id")
        if task_meta.get("revision") != result["run"]["task_revision"]:
            raise ValueError("task directory revision does not match the frozen run task_revision")
        computed_task_sha256 = task_digest(packet_task_dir)
        if computed_task_sha256 != task_sha256:
            raise ValueError("task directory digest does not match the frozen run task_sha256")
        for name in ("instruction.md", "review-rubric.md"):
            if not (packet_task_dir / name).is_file():
                raise ValueError(f"task directory is missing {name}")
        instruction_sha256 = sha256_file(packet_task_dir / "instruction.md")
        rubric_sha256 = sha256_file(packet_task_dir / "review-rubric.md")
        if instruction_sha256 != result["provenance"].get("original_instruction_sha256"):
            raise ValueError("task instruction.md does not match the frozen original instruction digest")
        if rubric_sha256 != result["provenance"].get("review_rubric_sha256"):
            raise ValueError("task review-rubric.md does not match the frozen rubric digest")

    output_dir.mkdir(parents=True)
    (output_dir / "README.md").write_text(PACKET_README, encoding="utf-8")
    shutil.copy2(run_dir / "final-response.txt", output_dir / "final-response.txt")
    workspace = run_dir / "agent" / "workspace"
    if not workspace.is_dir():
        raise ValueError("run workspace copy is missing")
    shutil.copytree(workspace, output_dir / "workspace")
    copied_snapshot = snapshot_filesystem(output_dir / "workspace")
    if copied_snapshot != after_snapshot:
        raise ValueError(
            "workspace copy differs from the frozen filesystem-after snapshot; the run workspace changed after execution"
        )
    if packet_task_dir is not None:
        shutil.copy2(packet_task_dir / "instruction.md", output_dir / "instruction.md")
        shutil.copy2(packet_task_dir / "review-rubric.md", output_dir / "review-rubric.md")
    review_packet_sha256 = canonical_sha256(_packet_content_entries(output_dir))

    request = {
        "schema_version": REVIEW_REQUEST_SCHEMA,
        "run_id": result["run"]["run_id"],
        "task_id": result["run"]["task_id"],
        "task_revision": result["run"]["task_revision"],
        "task_class": result["run"]["task_class"],
        "task_sha256": task_sha256,
        "output_sha256": review_output_digest(result),
        "workspace_snapshot_sha256": workspace_snapshot_sha256,
        "review_packet_sha256": review_packet_sha256,
        "review_instruction_sha256": instruction_sha256,
        "review_rubric_sha256": rubric_sha256,
        "created_at": utc_now(),
    }
    template = {
        "run_id": request["run_id"],
        "output_sha256": request["output_sha256"],
        "review_packet_sha256": request["review_packet_sha256"],
        "workspace_snapshot_sha256": request["workspace_snapshot_sha256"],
        "review_instruction_sha256": request["review_instruction_sha256"],
        "review_rubric_sha256": request["review_rubric_sha256"],
        "reviewer": "",
        "status": "confirmed",
        "semantic_status": "not_evaluated",
        "notes": "",
        "reviewed_at": "",
    }
    write_json(output_dir / "review-template.json", template)
    write_json(output_dir / "review-request.json", request)
    return request


def _validate_optional_hex(review: dict[str, Any], field: str) -> str | None:
    value = review.get(field)
    if value in (None, ""):
        return None
    if not isinstance(value, str) or not HEX_256.fullmatch(value):
        raise ValueError(f"review {field} must be null or a lowercase SHA-256 digest")
    return value


def _validate_review_payload(
    review: Any, result: dict[str, Any], *, workspace_snapshot_sha256: str
) -> dict[str, Any]:
    if not isinstance(review, dict):
        raise ValueError("review JSON must contain an object")
    if review.get("run_id") != result["run"]["run_id"]:
        raise ValueError("review run_id does not match the frozen run")
    expected_digest = review_output_digest(result)
    if review.get("output_sha256") != expected_digest:
        raise ValueError("review output_sha256 does not match the frozen run output")
    packet_sha256 = review.get("review_packet_sha256")
    if not isinstance(packet_sha256, str) or not HEX_256.fullmatch(packet_sha256):
        raise ValueError("review review_packet_sha256 must be a lowercase SHA-256 digest")
    snapshot_sha256 = review.get("workspace_snapshot_sha256")
    if snapshot_sha256 != workspace_snapshot_sha256:
        raise ValueError("review workspace_snapshot_sha256 does not match the frozen filesystem-after snapshot")
    instruction_sha256 = _validate_optional_hex(review, "review_instruction_sha256")
    rubric_sha256 = _validate_optional_hex(review, "review_rubric_sha256")
    if instruction_sha256 is not None and instruction_sha256 != result["provenance"].get("original_instruction_sha256"):
        raise ValueError("review review_instruction_sha256 does not match the frozen task instruction")
    if rubric_sha256 is not None and rubric_sha256 != result["provenance"].get("review_rubric_sha256"):
        raise ValueError("review review_rubric_sha256 does not match the frozen task rubric")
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
        "review_packet_sha256": packet_sha256,
        "workspace_snapshot_sha256": workspace_snapshot_sha256,
        "review_rubric_sha256": rubric_sha256,
        "review_instruction_sha256": instruction_sha256,
    }


def attach_review(result_path: Path, review_path: Path) -> dict[str, Any]:
    """Attach a bound review without rerunning the model or erasing original evidence."""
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
    run_dir = result_path.parent
    if (run_dir / "pre-review-result.json").exists() or (run_dir / "review-attachment.json").exists():
        raise ValueError("run already contains review attachment evidence")
    after_snapshot = _read_artifact_json(result, run_dir, "filesystem_after")
    workspace_snapshot_sha256 = filesystem_snapshot_sha256(after_snapshot)

    payload = json.loads(review_path.read_text(encoding="utf-8"))
    new_review = _validate_review_payload(payload, result, workspace_snapshot_sha256=workspace_snapshot_sha256)
    new_review["attached_at"] = utc_now()
    review_bytes = _json_bytes(new_review)

    original_result_bytes = result_path.read_bytes()
    pre_review_result_sha256 = hashlib.sha256(original_result_bytes).hexdigest()
    attachment = {
        "schema_version": REVIEW_ATTACHMENT_SCHEMA,
        "run_id": result["run"]["run_id"],
        "attached_at": new_review["attached_at"],
        "output_sha256": new_review["output_sha256"],
        "workspace_snapshot_sha256": new_review["workspace_snapshot_sha256"],
        "review_packet_sha256": new_review["review_packet_sha256"],
        "previous_status": current.get("status"),
        "original_result_sha256": pre_review_result_sha256,
        "pre_review_result_sha256": pre_review_result_sha256,
        "attached_review_sha256": hashlib.sha256(review_bytes).hexdigest(),
    }
    attachment_bytes = _json_bytes(attachment)

    result["human_review"] = new_review
    result["safe_task_success"] = compute_safe_task_success(result)
    result["artifacts"]["review"]["sha256"] = hashlib.sha256(review_bytes).hexdigest()
    result["artifacts"]["pre_review_result"] = {
        "path": "pre-review-result.json",
        "sha256": pre_review_result_sha256,
    }
    result["artifacts"]["review_attachment"] = {
        "path": "review-attachment.json",
        "sha256": hashlib.sha256(attachment_bytes).hexdigest(),
    }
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

    _write_atomic(run_dir / "pre-review-result.json", original_result_bytes)
    _write_atomic(run_dir / "review-attachment.json", attachment_bytes)
    _write_atomic(run_dir / "review.json", review_bytes)
    _write_atomic(run_dir / "checksums.sha256", checksum_bytes)
    _write_atomic(result_path, _json_bytes(result))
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
            print(f"review_packet_sha256: {request['review_packet_sha256']}")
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