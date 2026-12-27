# Bench prompts

Prompt assets that belong to evaluation conditions. They are part of the source/bench artifact and
are never included in the BioScroll Agent payload.

| File | Used by | Status |
| --- | --- | --- |
| `generic-reliability.md` | Condition **B3** (BioScroll CLI + generic reliability guidance) | Draft v0.1 — length calibration pending |

## B3 guidance notes

- B3 receives the same CLI-only payload as B2 (no `SKILL.md`, references, docs, or resource files)
  plus this domain-agnostic guidance. `F−B3` therefore estimates the value of the structured
  BioScroll skill relative to generic record-keeping guidance of comparable prompt budget.
- Draft v0.1 size: ~8.8k characters / ~1.4k words (English). Current `SKILL.md` is ~27.4k characters
  (Chinese) — character counts are not comparable across languages. Before freezing a study plan,
  measure both with the same tokenizer used to set the experiment's context budget and extend or
  trim this file so B3 and F receive a comparable guidance budget (target agreed in the study plan).
- The guidance must stay free of BioScroll-specific commands, file layout, or reference vocabulary;
  it is a control for generic record-keeping guidance, not a shortened copy of `SKILL.md`.