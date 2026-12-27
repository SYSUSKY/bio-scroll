# Bench prompts

Prompt assets that belong to evaluation conditions. They are part of the source/bench artifact and
are never included in the BioScroll Agent payload.

| File | Used by | Status |
| --- | --- | --- |
| `generic-reliability.md` | Condition **B3** (BioScroll CLI + generic reliability guidance) | Draft v0.1 — token calibration pending |

## B3 guidance notes

- B3 receives the same CLI-only payload as B2 (no `SKILL.md`, references, docs, or resource files)
  plus the English generic guidance. The B3 injected guidance material is the B2 tool prompt plus this
  file (9,036 characters total; SHA-256 recorded in `condition_specs.B3.guidance_sha256`).
- Measured draft sizes (recounted from source):
  - `generic-reliability.md`: 8,807 characters (ASCII, so also 8,807 UTF-8 bytes), 1,403 words.
  - `SKILL.md`: 14,475 characters, 27,381 UTF-8 bytes, 1,095 words (mostly Chinese).
  - Character and word counts are not comparable across languages or tokenizers. `guidance_tokens`
    and `tokenizer_id` stay `null` until measured with the actual model tokenizer.
- `F−B3` is a comparison of two complete configurations, not an isolated estimate of structured
  guidance content. B3 and F currently differ in four ways:
  1. **Content** — generic record-keeping guidance vs the structured BioScroll skill.
  2. **Language** — English vs Chinese.
  3. **Materials** — CLI help only vs `SKILL.md`, references, docs, resource files, and prompt text.
  4. **Injection mode** — instruction prefix vs a `skill_file` the Agent must read (`skill_loaded`
     records availability, not proof of reading).
- Before freezing a study plan, measure guidance and references with the actual model tokenizer,
  record `tokenizer_id` and `guidance_tokens`, and decide whether to add a matched-delivery mechanism
  control (same language, same accessible materials, same read path) if the paper needs to isolate
  structured guidance from language/materials/read-path effects. A separate matched mechanism
  experiment is planned in the research repository.
- The guidance must stay free of BioScroll-specific commands, file layout, or reference vocabulary;
  it is a control for generic record-keeping guidance, not a shortened copy of `SKILL.md`.