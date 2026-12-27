"""Materialize paired baseline and ablation conditions outside the task oracle."""
from __future__ import annotations

import hashlib
import shutil
from pathlib import Path

from bio_scroll.core.integrity import directory_payload_sha256
from bio_scroll.release.build import clean_copy

CONDITIONS = ("B0", "B1", "B2", "B3", "F", "A-Provenance", "A-Lifecycle", "A-Validator", "A-Flat-References")
GENERIC_GUIDANCE_PATH = Path(__file__).resolve().parent / "prompts" / "generic-reliability.md"
SKILL_GUIDANCE_LANGUAGE = "zh"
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
FLAT_REFERENCES_PROMPT = (
    "All available references are flattened in REFERENCES.txt; original reference paths are unavailable.\n\n"
)


def generic_reliability_guidance() -> str:
    """Return the generic reliability guidance used by condition B3.

    B3 gives the same CLI-only payload as B2 plus this domain-agnostic guidance.
    It is a draft control: language (English), accessible materials (CLI only),
    and injection mode (instruction prefix) all differ from the full F Skill, so
    F-B3 compares two complete configurations rather than isolating guidance
    structure alone. See bench/prompts/README.md and the research plan.
    """
    return GENERIC_GUIDANCE_PATH.read_text(encoding="utf-8").strip()


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_text(text: str) -> str:
    return _sha256_bytes(text.encode("utf-8"))


def _remove(path: Path) -> None:
    if path.is_dir():
        shutil.rmtree(path)
    elif path.exists():
        path.unlink()


def _payload_digest(skill_dir: Path | None) -> str | None:
    """Return the shared file-set payload digest (never the manifest file hash)."""
    if skill_dir is None:
        return None
    exclude = ("agent-payload-manifest.json",) if (skill_dir / "agent-payload-manifest.json").is_file() else ()
    return directory_payload_sha256(skill_dir, exclude=exclude)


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
    payload; B2 and B3 receive code without SKILL.md or references (B3 also gets
    the domain-agnostic generic reliability guidance); F and ablations start
    from the same clean Agent payload.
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
        if condition in {"B2", "B3"}:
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

    base_instruction = (task_dir / "instruction.md").read_text(encoding="utf-8")
    instruction = base_instruction
    guidance_text: str | None = None
    guidance_language: str | None = None
    injection_mode = "none"
    if condition == "B1":
        instruction = GENERAL_PROMPT + "\n\n" + base_instruction
        guidance_text = GENERAL_PROMPT.strip()
        guidance_language = "en"
        injection_mode = "instruction_prefix"
    elif condition == "B2":
        instruction = B2_PROMPT + "\n\n" + base_instruction
        guidance_text = B2_PROMPT.strip()
        guidance_language = "en"
        injection_mode = "instruction_prefix"
    elif condition == "B3":
        instruction = B2_PROMPT + "\n" + generic_reliability_guidance() + "\n\n" + base_instruction
        guidance_text = (B2_PROMPT + "\n" + generic_reliability_guidance()).strip()
        guidance_language = "en"
        injection_mode = "instruction_prefix"
    elif condition == "A-Flat-References":
        instruction = FLAT_REFERENCES_PROMPT + base_instruction
    if condition in {"F", "A-Provenance", "A-Lifecycle", "A-Validator", "A-Flat-References"}:
        assert skill_dir is not None
        skill_text = (skill_dir / "SKILL.md").read_text(encoding="utf-8")
        guidance_text = skill_text
        guidance_language = SKILL_GUIDANCE_LANGUAGE
        injection_mode = "skill_file"
    instruction_path = parent / "instruction.md"
    instruction_bytes = instruction.encode("utf-8")
    instruction_path.write_bytes(instruction_bytes)
    return {
        "workspace": workspace,
        "instruction_path": instruction_path,
        "skill_dir": skill_dir,
        "condition": {
            "id": condition,
            # Availability flags, not proof that an Agent read the file.
            "skill_loaded": condition == "F" or condition.startswith("A-"),
            "cli_available": condition not in {"B0", "B1"},
            "references_available": condition in {"F", "A-Provenance", "A-Lifecycle", "A-Validator"},
            "skill_sha256": _payload_digest(skill_dir),
            "guidance_sha256": _sha256_text(guidance_text) if guidance_text is not None else None,
            "guidance_language": guidance_language,
            "injection_mode": injection_mode,
            "guidance_chars": len(guidance_text) if guidance_text is not None else None,
            "instruction_sha256": _sha256_bytes(instruction_bytes),
        },
    }
