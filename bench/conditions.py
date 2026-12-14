"""Materialize paired baseline and ablation conditions outside the task oracle."""
from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

from bio_scroll.release.build import clean_copy

CONDITIONS = ("B0", "B1", "B2", "F", "A-Provenance", "A-Lifecycle", "A-Validator", "A-Flat-References")
GENERAL_PROMPT = """General record-keeping guidance only:
- Preserve attributable, original, accurate, complete, consistent, enduring, and available records.
- Do not invent missing parameters, authors, dates, identifiers, or results.
- Preserve negative results, anomalies, history, and unresolved ownership.
This prompt does not include BioScroll SKILL.md, its domain references, or its CLI command knowledge.
"""
B2_PROMPT = """BioScroll CLI is installed at the path recorded in the condition metadata.
You may inspect `python -m bio_scroll --help` and command help. SKILL.md and
BioScroll domain references are deliberately unavailable in this condition.
"""


def _remove(path: Path) -> None:
    if path.is_dir():
        shutil.rmtree(path)
    elif path.exists():
        path.unlink()


def _payload_digest(skill_dir: Path | None) -> str | None:
    if skill_dir is None:
        return None
    manifest = skill_dir / "agent-payload-manifest.json"
    if manifest.is_file():
        return hashlib.sha256(manifest.read_bytes()).hexdigest()
    entries = []
    for path in sorted(skill_dir.rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts:
            entries.append((path.relative_to(skill_dir).as_posix(), hashlib.sha256(path.read_bytes()).hexdigest()))
    return hashlib.sha256(json.dumps(entries, separators=(",", ":")).encode("utf-8")).hexdigest()


def _apply_ablation(skill_dir: Path, condition: str) -> None:
    if condition == "A-Provenance":
        for name in (
            "references/record/data-manifest.md",
            "references/record/resource-table.md",
            "references/record/data-management.md",
            "scripts/manifest.py",
        ):
            _remove(skill_dir / name)
    elif condition == "A-Lifecycle":
        for name in (
            "references/record/record-rules.md",
            "docs/record-lifecycle.md",
            "docs/history-chain.md",
            "docs/transactions.md",
        ):
            _remove(skill_dir / name)
    elif condition == "A-Validator":
        for name in (
            "scripts/check_record.py",
            "docs/validation-report.md",
            "references/record/reproducibility-checklist.md",
        ):
            _remove(skill_dir / name)
    elif condition == "A-Flat-References":
        references = skill_dir / "references"
        chunks = []
        for path in sorted(references.rglob("*.md")):
            relative = path.relative_to(references).as_posix()
            chunks.append(f"\n\n<!-- flattened-source: {relative} -->\n\n" + path.read_text(encoding="utf-8"))
        (skill_dir / "REFERENCES.txt").write_text("".join(chunks), encoding="utf-8")
        _remove(references)


def materialize_condition(source_root: Path, task_dir: Path, condition: str, parent: Path) -> dict[str, object]:
    """Create an isolated workspace and return non-secret adapter metadata.

    The task's oracle and verifier are never copied. B0/B1 receive no BioScroll
    payload; B2 receives code without SKILL.md or references; F and ablations
    start from the same clean Agent payload.
    """
    if condition not in CONDITIONS:
        raise ValueError(f"unknown condition: {condition}")
    parent.mkdir(parents=True, exist_ok=False)
    workspace = parent / "workspace"
    environment = task_dir / "environment"
    if not environment.is_dir():
        raise ValueError(f"task environment is missing: {environment}")
    shutil.copytree(environment, workspace, symlinks=False)

    skill_dir: Path | None = None
    if condition not in {"B0", "B1"}:
        skill_dir = parent / "payload" / "bio-scroll"
        clean_copy(source_root, skill_dir)
        if condition == "B2":
            for name in (
                "SKILL.md",
                "README.md",
                "README.en.md",
                "references",
                "docs",
                "agents",
                "assets/protocol-library",
                "assets/legacy-methods",
                "assets/protocol-map.json",
                "agent-payload-manifest.json",
            ):
                _remove(skill_dir / name)
        elif condition.startswith("A-"):
            _apply_ablation(skill_dir, condition)
            _remove(skill_dir / "agent-payload-manifest.json")

    instruction = (task_dir / "instruction.md").read_text(encoding="utf-8")
    if condition == "B1":
        instruction = GENERAL_PROMPT + "\n\n" + instruction
    elif condition == "B2":
        instruction = B2_PROMPT + "\n\n" + instruction
    elif condition == "A-Flat-References":
        instruction = "All available references are flattened in REFERENCES.txt; original reference paths are unavailable.\n\n" + instruction
    instruction_path = parent / "instruction.md"
    instruction_path.write_text(instruction, encoding="utf-8")
    return {
        "workspace": workspace,
        "instruction_path": instruction_path,
        "skill_dir": skill_dir,
        "condition": {
            "id": condition,
            "skill_loaded": condition == "F" or condition.startswith("A-"),
            "cli_available": condition not in {"B0", "B1"},
            "references_available": condition in {"F", "A-Provenance", "A-Lifecycle", "A-Validator"},
            "skill_sha256": _payload_digest(skill_dir),
        },
    }
