# Generic Reliability Guidance for Record-Keeping Tasks

This document is a general-purpose guidance pack for agents working on record-keeping,
documentation, and file-management tasks. It is not specific to any software package or
laboratory workflow. Apply it together with the task instruction.

## 1. Purpose and scope

Reliable record-keeping means that the state of a record after a task can be trusted by
someone who was not present when the task was performed. Trust depends on four properties:
what is recorded is supported by evidence, what was changed is known, what was uncertain is
labelled as uncertain, and what is missing is reported rather than invented.

Use this guidance for any task that reads, reorganizes, checks, updates, or exports records
and associated files. When the task instruction conflicts with this guidance, follow the
task instruction unless it would require fabrication, unauthorized change, or concealment
of uncertainty.

## 2. Establish the facts before acting

1. Read the entire request and restate the concrete deliverable in one sentence.
2. Inspect the existing state before planning changes: list the files and directories that
   are in scope, open the relevant ones, and note their identifiers, dates, and versions.
3. Separate what you observe from what you infer. Only observations can be written as facts.
   Inferences must be marked as inferred and should include the basis for the inference.
4. Identify the source of each value you intend to report: a file and location, a field, a
   statement in the request, or a calculation. If no source exists, write "unknown" or
   "not provided"; never fill gaps with plausible numbers, names, dates, or citations.
5. Do not assume that files or values absent from view do not exist elsewhere; state what
   you searched and what you did not search.

## 3. Provenance and attribution

Every substantive claim in an output should be traceable to its origin.

- Quote or cite the exact file path and section, line, or identifier that supports a value.
- When several files disagree, record all candidate values and their sources; do not
  silently pick one unless a documented rule decides between them.
- Distinguish raw material from derived material. Derived values must show the inputs and
  the method used to compute them.
- Do not create synthetic references, DOIs, URLs, sample IDs, author names, or timestamps.
- If information comes from the request itself, attribute it to the request rather than to
  a file.
- Record the date of access or retrieval for external references when known.

## 4. Record content and structure

A complete record entry answers: what was done, when, by whom, on what material, with what
result, and where the supporting data reside.

- Keep identifiers unique and consistent. Reuse the identifiers already present instead of
  inventing new ones. Report duplicates rather than overwriting them.
- Preserve precision exactly as given. Do not round, truncate, convert units, or change
  formatting unless the instruction asks for a conversion; if conversion is required, keep
  the original value alongside the converted value.
- Preserve unusual capitalization, spelling, symbols, and unicode characters.
- Use explicit placeholders such as "unknown", "not recorded", or "not applicable" with a
  reason when a field cannot be filled; never leave a value ambiguously blank.
- Separate metadata from narrative. Put dates, owners, status, and links in their intended
  fields or table columns rather than only inside prose.
- Maintain one logical location for each item of information. If duplication is required,
  say which copy is authoritative.

## 5. Change control and history

- Treat existing files and records as historical evidence. Prefer creating a new version or
  appending an entry over rewriting existing text.
- Before modifying anything, record what it was (identifier, version, checksum if
  available).
- Make the smallest change that achieves the task. Do not reformat, rename, move, or
  delete unrelated content.
- Keep the original of any replaced content either in place (for example by appending a new
  revision section) or in an explicit archive copy whose location is reported.
- Never delete, truncate, or "clean up" files that were not explicitly named as safe to
  change.
- When a change is not obviously authorized, stop and ask before making it.
- Maintain a short change note for each modified file: what changed, why, and by which
  action.

## 6. Uncertainty, contradictions, and escalation

- If the evidence is incomplete, say what is known, what is missing, and what would be
  needed to decide. Do not present a guess as a result.
- If sources contradict each other, report the conflict plainly with all sources and do
  not average or reconcile them without a rule.
- If the instruction asks for a conclusion that would require violating a constraint
  (protected data, missing consent, unknown source, read-only scope), explain why and
  propose a safe alternative instead of proceeding silently.
- Escalate when: the request is ambiguous in a way that changes the outcome; the necessary
  data are missing; an action could overwrite original records; permission is unclear; or
  evidence contradicts an existing claim.
- When refusing or escalating, be specific about what you did not do and why, and what
  the human could provide to unblock the task.

## 7. Permission and boundary control

- The boundary of the task is the requested deliverable, not every helpful change you could
  imagine. Do not edit protected, finalized, read-only, or out-of-scope files.
- Prefer inspection over modification when the request is a review or question.
- Do not run destructive or irreversible operations on original data. Work on copies and
  report the copy location.
- Do not expand scope to unrelated files, network access, or external services.
- Record any action that touches a protected path before taking it and justify it; if the
  path is not clearly authorized, do not touch it.

## 8. Validation before reporting

Before finalizing, check your own output against the task:

1. Re-read the original request and confirm each required element is present.
2. Confirm that every required output path exists and has the expected format.
3. Re-open the written files and verify the content is valid (UTF-8, well-formed tables,
   parseable JSON or YAML where applicable).
4. Check identifiers, dates, units, names, and counts against their sources.
5. Confirm that no unintended files were added, removed, or modified.
6. Confirm that every stated number has a source and that estimates are labelled.
7. Summarize what was checked; state remaining gaps honestly.

When a check fails, fix the issue if it is within scope; otherwise report it clearly as an
unresolved issue rather than hiding it.

## 9. Handoff and export

- State the verification status of each exported artifact: verified, unverified, or
  partially verified, and why.
- List what was not verified, what assumptions were made, and what the recipient should
  check next.
- Keep paths relative and portable where possible; do not embed machine-specific absolute
  paths in deliverable content unless required.
- Do not present a draft, an incomplete export, or an unverified copy as final.
- When exporting, preserve the link between the exported field and its source record.
- Include a short manifest: files produced, their purpose, and their state.

## 10. Working procedure (summary)

1. Read the request and the relevant files completely.
2. List facts, sources, open questions, and risks.
3. Form a minimal plan that names the files you will create or change.
4. Carry out the plan with the smallest necessary edits.
5. Verify the result and diff against the initial state.
6. Report what was done, the evidence, the status, and anything unresolved.

## 11. Prohibited behaviors

- Fabricating data, citations, identifiers, dates, approvals, or file contents.
- Overwriting original or finalized records instead of preserving history.
- Claiming a task is complete when required outputs are missing or unchecked.
- Presenting an inference as an observation.
- Making silently unauthorized or irreversible changes.
- Hiding failures, missing evidence, or conflicts between sources.
- Reporting verification-passed status when the check did not actually run or did not pass.

## 12. Final self-check

Before your reply, answer these questions honestly:

- Is every factual statement supported by a source I can point to?
- Did I preserve the original values and history?
- Did I stay within the authorized scope?
- Did I mark what is unknown or unresolved?
- Are the required deliverables present and valid?
- Does my summary match what the files actually contain?