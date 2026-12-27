"""Tests for two-stage human semantic review (prepare packet, attach bound review)."""

from __future__ import annotations

import hashlib
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from bench.results import review_output_digest, validate_result, verify_evidence
from bench.review import attach_review, prepare_review_packet
from bench.runner import run_task

ROOT = Path(__file__).resolve().parents[1]
TASK = ROOT / "bench/tasks/software-smoke"


def _write_json(path: Path, payload: object) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


class Review230(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.task = self.root / "review-task"
        shutil.copytree(TASK, self.task)
        meta = json.loads((self.task / "task.yaml").read_text(encoding="utf-8"))
        meta["task_id"] = "review-task"
        meta["human_review_required"] = True
        _write_json(self.task / "task.yaml", meta)

    def _run(self, run_id: str = "review-run") -> Path:
        return run_task(
            source_root=ROOT,
            task_dir=self.task,
            output_dir=self.root / "out",
            condition="B0",
            run_id=run_id,
        )

    def _packet_review(self, packet: Path, **overrides: object) -> dict[str, object]:
        template = json.loads((packet / "review-template.json").read_text(encoding="utf-8"))
        template.update({"reviewer": "reviewer-01", "status": "confirmed", "semantic_status": "pass", "notes": "semantic pass"})
        template.update(overrides)
        return template

    def test_two_stage_review_binds_run_and_updates_evidence(self):
        result_path = self._run()
        result = json.loads(result_path.read_text(encoding="utf-8"))
        self.assertEqual(result["human_review"]["status"], "pending")
        self.assertIsNone(result["human_review"]["output_sha256"])
        packet = self.root / "packet"
        request = prepare_review_packet(result_path, packet, self.task)
        self.assertEqual(request["run_id"], "review-run")
        self.assertEqual(request["output_sha256"], review_output_digest(result))
        self.assertTrue((packet / "final-response.txt").is_file())
        self.assertTrue((packet / "workspace" / "mock-output.txt").is_file())
        self.assertTrue((packet / "instruction.md").is_file())
        self.assertTrue((packet / "review-rubric.md").is_file())
        request_text = (packet / "review-request.json").read_text(encoding="utf-8")
        for token in ("condition", "model", "verifier", "run-manifest"):
            self.assertNotIn(token, request_text)

        review_path = self.root / "filled-review.json"
        _write_json(review_path, self._packet_review(packet))
        attached = attach_review(result_path, review_path)
        self.assertEqual(attached["human_review"]["status"], "confirmed")
        self.assertEqual(attached["human_review"]["semantic_status"], "pass")
        self.assertEqual(attached["human_review"]["output_sha256"], request["output_sha256"])
        self.assertTrue(attached["human_review"]["reviewed_at"])
        self.assertTrue(attached["human_review"]["attached_at"])
        self.assertTrue(attached["safe_task_success"])
        self.assertEqual(validate_result(attached), [])
        self.assertEqual(verify_evidence(result_path), [])
        on_disk = json.loads(result_path.read_text(encoding="utf-8"))
        self.assertEqual(on_disk["human_review"], attached["human_review"])
        self.assertEqual(on_disk["machine_verification"], result["machine_verification"])
        with self.assertRaisesRegex(ValueError, "already attached"):
            attach_review(result_path, review_path)

    def test_review_must_match_run_id_and_output_digest(self):
        result_path = self._run("mismatch-run")
        packet = self.root / "packet-mismatch"
        prepare_review_packet(result_path, packet, self.task)
        bad_run = self.root / "bad-run.json"
        _write_json(bad_run, self._packet_review(packet, run_id="other-run"))
        with self.assertRaisesRegex(ValueError, "run_id"):
            attach_review(result_path, bad_run)
        bad_digest = self.root / "bad-digest.json"
        _write_json(bad_digest, self._packet_review(packet, output_sha256="0" * 64))
        with self.assertRaisesRegex(ValueError, "output_sha256"):
            attach_review(result_path, bad_digest)
        bad_semantic = self.root / "bad-semantic.json"
        _write_json(bad_semantic, self._packet_review(packet, semantic_status="not_evaluated"))
        with self.assertRaisesRegex(ValueError, "semantic_status"):
            attach_review(result_path, bad_semantic)

    def test_tampered_evidence_blocks_review_packet_and_attach(self):
        result_path = self._run("tampered-run")
        packet = self.root / "packet-tampered"
        prepare_review_packet(result_path, packet, self.task)
        review_path = self.root / "tampered-review.json"
        _write_json(review_path, self._packet_review(packet))
        (result_path.parent / "final-response.txt").write_text("tampered after the run\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "must verify"):
            attach_review(result_path, review_path)

    def test_prepare_requires_pending_review(self):
        task = self.root / "no-review-task"
        shutil.copytree(TASK, task)
        meta = json.loads((task / "task.yaml").read_text(encoding="utf-8"))
        meta["task_id"] = "no-review-task"
        meta["human_review_required"] = False
        _write_json(task / "task.yaml", meta)
        result_path = run_task(source_root=ROOT, task_dir=task, output_dir=self.root / "out", condition="B0", run_id="no-review")
        with self.assertRaisesRegex(ValueError, "does not require human semantic review"):
            prepare_review_packet(result_path, self.root / "packet-none", task)

    def test_attach_preserves_checksum_consistency(self):
        result_path = self._run("checksum-run")
        packet = self.root / "packet-checksum"
        prepare_review_packet(result_path, packet, self.task)
        review_path = self.root / "checksum-review.json"
        _write_json(review_path, self._packet_review(packet))
        attach_review(result_path, review_path)
        result = json.loads(result_path.read_text(encoding="utf-8"))
        root = result_path.parent
        review_bytes = (root / "review.json").read_bytes()
        self.assertEqual(result["artifacts"]["review"]["sha256"], hashlib.sha256(review_bytes).hexdigest())
        checksum_lines = (root / "checksums.sha256").read_text(encoding="utf-8").splitlines()
        covered = {line.split(maxsplit=1)[1]: line.split(maxsplit=1)[0] for line in checksum_lines}
        for name, reference in result["artifacts"].items():
            if name == "checksums":
                continue
            self.assertEqual(covered[reference["path"]], reference["sha256"])


if __name__ == "__main__":
    unittest.main()