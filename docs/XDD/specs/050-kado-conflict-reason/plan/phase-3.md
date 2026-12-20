---
title: "Phase 3: /review names the cause"
status: completed
version: "1.0"
phase: 3
---

# Phase 3: /review names the cause

## Phase Context

**GATE**: Read all referenced files before starting this phase.

**Specification References**:
- `[ref: SDD/ADR-3]`
- `[ref: SDD/Internal API Changes; review_kado_conflict, script output contracts]`
- `[ref: SDD/Runtime View/Primary Flow]`
- `[ref: SDD/User Interface & UX]`
- `[ref: PRD/Detailed Feature Specifications; table and rules]`

**Key Decisions**:
- ADR-3: four Tomo names in one `conflict` field on every stopped `/review` output caused by a conflict.
- The conflict is never stored in `meta.json`, so the rename of deliver's `reason` cannot break a stage.
- No eval-gated file is touched.

**Dependencies**:
- Phases 1 and 2. T3.1, then T3.2 (the prose reads T3.1's outputs), then T3.3.

---

## Tasks

This phase gives the reviewer a sentence and choices that fit the cause, at every `/review` step that writes.

- [x] **T3.1 /review scripts report `conflict`** `[activity: backend-api]`

  1. **Prime:**
     - `tomo/scripts/lib/review_kado_conflict.py`, `review_instructions_deliver.py` (39-77), `review-instructions.py` (docstring 25-60; drop 150-180), `review-doc.py` (docstring 45-70; 255-259; 465-490), `review_discard.py` (40-70), `staged_delivery.py` (DeliveryStop).
     - Tests: `test_review_deliver_report.py` (48-120), `test_review_deliver.py` (442, 478, 625, 786, 868), `test_review_doc_discard.py` (44, 146-190), `test_046_t6_3_resume_stored_payloads.py` (57-120), `test_review_deliver_rerun.py` (96, 143, 168).
     - Fakes: `review_deliver_helpers.py:57`, `note_fake_vault.py:46-49, 214`.

     `[ref: SDD/Internal API Changes]`
  2. **Test:**
     - `conflict_name` maps all five causes and unknown per the SDD table.
     - deliver doc_mark: `problems [doc-changed]`, `conflict <name>` for each cause.
     - deliver set_json and set_md conflict: `problems [kado-write-failed]` with `conflict`.
     - drop on the set JSON: `set-changed` + `conflict`. drop on the set MD: `kado-write-failed` + `conflict`.
     - discard: `doc-changed` + `conflict`.
     - write / replace --confirm: `kado-write-failed`, `error {kind, code}` + `conflict`.
     - A non-conflict failure gives no `conflict` key.
     - No output contains Kado's message text.
     - A stage stopped before this spec (stored fixture) resumes and completes.
     - Outputs of non-refused steps are unchanged.
     - All fakes raise via `conflict_error`.
  3. **Implement:**
     - `review_kado_conflict.py`: `is_conflict` as an isinstance check, `conflict_name`, and `error_of` from `exc.code`. Remove `conflict_reason`, `tool_error_payload`, `tool_error_code` and the phrases.
     - Set the stop's name in `_mark_document` and `_overwrite_step`. `_stop_output` emits `conflict`.
     - drop, discard and write/replace emit `conflict`.
     - Update both docstring contracts.
     - Update `docs/tomo` mirrors first (`review_kado_conflict.md`, `review-instructions.md`, `review-doc.md`, `review_discard.md`), and bump versions.
  4. **Validate:**
     - RED proof per step by reverting its `conflict` line.
     - Full `/review` test files green. ruff clean.
  5. **Success:**
     - A cause at every step `[ref: PRD/F4-AC1]`.
     - Names only `[ref: PRD/F1-AC5]`.
     - Old stages resume `[ref: PRD/F4-AC6]`.
     - Non-refused output unchanged `[ref: PRD/F4-AC7]`.

- [x] **T3.2 /review prose: sentence and choices per conflict** `[activity: docs-prose]`

  1. **Prime:**
     - `tomo/dot_claude/skills/periodic-review/reference/pass2.md` (75-105) and `periodic-review/SKILL.md` (44-56, 155-166).
     - Pins: `tests/test_review_skill_pass2.py` (297-330), `tests/test_review_skill_contract.py` (81).
     - Memory: prose pins match exactly once.

     `[ref: PRD/Detailed Feature Specifications]` `[ref: SDD/User Interface & UX]`
  2. **Test:** update the pins first, so that they fail:
     - One pinned sentence per conflict name in deliver (pass2 step 8).
     - drop (step 9): `open-unsaved` and `changed-since-read` → "run drop once more"; `name-taken` and `guard-missing` → their sentence, no rerun.
     - discard (SKILL.md Discard line).
     - write/replace stopped (SKILL.md step 5).
     - Choices: Retry absent for `name-taken` and `guard-missing`.
     - Each pin matches exactly once. Do the delete-sentence sweep.
  3. **Implement:**
     - Via `tcs-helper:skill-author`, write the branches by `conflict` in `pass2.md` and `SKILL.md`. These are imperatives only, with the WHY in `docs/tomo/dot_claude/skills/periodic-review.md` first.
     - The wording follows the PRD table: unsaved → save (Cmd+S) or close, or wait about two seconds, then Retry; name taken → retry fails again; guard missing → Tomo problem, nothing overwritten, report it.
     - Bump both versions.
  4. **Validate:** pins green. The delete-sentence sweep turns each pin RED. ruff clean.
  5. **Success:**
     - Unsaved changes `[ref: PRD/F4-AC2]`.
     - Name taken `[ref: PRD/F4-AC3]`.
     - Changed since read `[ref: PRD/F4-AC4]`.
     - Guard missing `[ref: PRD/F4-AC5]`.

- [x] **T3.3 Remove `KadoConcurrencyError` and the text promotion** `[activity: backend-api]`

  1. **Prime:** `rg -n "KadoConcurrencyError" tomo scripts tests`. `[ref: SDD/ADR-1]`
  2. **Test:**
     - Delete the tests that only assert the old class or its invented text (`test_kado_client_frontmatter.py:144, 166, 182, 379`). The T1.1 tests cover the new behaviour.
     - Add a test that `write_frontmatter` lets a `KadoConflictError` through untouched.
  3. **Implement:**
     - Remove the class and the promotion in `write_frontmatter`.
     - Fix `note_fake_vault.py:214` to raise via the helper.
     - Update `docs/ai/memory/tools.md` where it names the old class.
  4. **Validate:** `rg -n "KadoConcurrencyError" tomo scripts tests` is empty (spec docs aside). Full suite green. ruff clean.
  5. **Success:** one conflict class `[ref: SDD/ADR-1]`.

- [x] **T3.4 Phase Validation** `[activity: validate]`

  Full suite and ruff. Compare the `review-instructions.py` and `review-doc.py` docstring contracts with the actual outputs. Commit.
