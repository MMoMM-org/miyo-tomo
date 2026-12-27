---
title: "Phase 2: Reading, withdrawal and the /review question"
status: in_progress
version: "1.0"
phase: 2
---

# Phase 2: Reading, withdrawal and the /review question

## Phase Context

**GATE**: Read all referenced files before starting this phase.

**Specification References**:
- `[ref: SDD/Runtime View; Primary Flow]`
- `[ref: SDD/Error Handling]`
- `[ref: SDD/Architecture Decisions; ADR-2, ADR-8, ADR-9]`

**Key Decisions**:
- ADR-2: baselines are recorded by `shared-ctx-builder.py`; no skill call changes (CON-2).
- ADR-9: `block-edited` is one more stop of the section plan.
- Everything here works with the wire as it is today.

**Dependencies**:
- Phase 1.

**Findings from phase 1**:
- T2.1: a second `record()` with the same run id can only lose certainty (null stays null). Pass 1 always takes a fresh id, so this costs nothing in normal use. `record` returns what it could not read, not what lost its baseline. It has no early stop when Kado is down.
- T2.3: "carried verbatim" needs the canonical body **lines**. `guard_text` has them only in the private `_body_lines`; make that public there, do not write it again.
- T2.4: `withdraw` follows the dropped ids only. Ids missing from the set and deletions without `depends_on` stay with `withdraw_unjustified_deletes`. The caller removes the dropped actions and turns what `withdraw` returns into report records.
- T2.4: `left_out.record` accepts only a token as cause. `note` and `field` are not checked: pass the path and the marker name, never the line.

---

## Tasks

This phase makes Tomo know what it read, keep sources it is unsure about, and ask before it replaces an edited review block.

- [ ] **T2.1 Baselines recorded in Pass 1** `[activity: backend-api]` `[parallel: true]`

  1. **Prime:** `shared-ctx-builder.py` (`--run-id`, Kado client at 180-190), `routing-plan.schema.json`, both Pass 1 skills for the call and its order. `[ref: SDD/Primary Flow]`
  2. **Test:** suggest flow: every path of `fresh_sources` and `handled`; fan flow: every `item_key` of `force_atomic_items`; the read happens before the script returns; an unreadable source is stored as null and the run goes on; audio files are not read; no plan file → nothing recorded, a line on stderr; the shared context itself is byte-identical to before.
  3. **Implement:** one call to `source_baselines.record`.
  4. **Validate:** existing shared-context tests unchanged; Kado call count is one per source; no text on stderr.
  5. **Success:** Tomo knows what the analysis was based on `[ref: PRD/F4-AC5]`

- [x] **T2.2 Run ids reach Pass 2** `[activity: backend-api]` `[parallel: true]`

  1. **Prime:** `suggestion-parser.py` (wire and Markdown path, fan merge), `synthesis-conductor.md` for the calls (read only). `[ref: SDD/Primary Flow]`
  2. **Test:** `source_run_ids` from the wire, from the frontmatter, with a merged fan, and from a document without one (empty list).
  3. **Implement:** emit the field; `instruction-render.py` passes it on.
  4. **Validate:** parser snapshot tests change by this field only.
  5. **Success:** the right baseline is found for every source `[ref: PRD/F4-AC5]`

- [ ] **T2.3 Deletions that are certain** `[activity: backend-api]`

  1. **Prime:** `lib/render_source_actions.py` (four sites and the audio file), `lib/render_io.py` (`read_note_body`), `instruction-render.py` (render loop), spec 036 tests. `[ref: SDD/Implementation Examples; which state counts]`
  2. **Test:** every row of the source table in the SDD; carried verbatim: whole lines in one piece, not for `Milch` in `Milchkaffee`, never for an empty body, not when an embed was rewritten; a failed read in Pass 2 → no deletion; a source with a note and a daily entry depends on both; an audio file depends on its transcript's deletion; the checkbox "Delete source" is treated the same.
  3. **Implement:** compute the expected body hash and carry it as an internal field until phase 3 puts it on the wire; withhold and report otherwise.
  4. **Validate:** RED by returning an empty body on a Kado error; the "Not deleted" relay names each cause in words the user knows.
  5. **Success:** no source goes when Tomo is not sure `[ref: PRD/F4-AC5, F4-AC6, F4-AC7, F5-AC2]`

- [ ] **T2.4 Withdrawal and coverage across all kinds** `[activity: backend-api]`

  1. **Prime:** `lib/render_withhold.py`, `instructions-diff.py`, `lib/instructions_diff_expected.py`, `_extensions.py`, `_garden.py`, `_reconcile.py`, `instruction-render.py` (guard assertion near 935). `[ref: SDD/Error Handling; Coverage check]`
  2. **Test:** each cause of a left-out or replaced action: the set's `tomo` block records it and `instructions-diff` exits 0; the same action missing **without** a record still exits 1; a withdrawn move withdraws the MOC entry and the deletion.
  3. **Implement:** route all withdrawals through `action_dependencies.withdraw`; reconcile `left_out` records; extend `WITHDRAWAL_GUARDS`.
  4. **Validate:** RED by dropping one record; the evals' stub contract tests stay green.
  5. **Success:** a deliberate gap never stops a correct run, an accidental one still does `[ref: PRD/F1-AC4, F2-AC8]`

- [ ] **T2.5 `/review` asks about edited blocks** `[activity: backend-api]` `[parallel: true]`

  1. **Prime:** `lib/review_section_plan.py` (`_rerun`, `_stop`), `lib/review_actions.py` ("Tomo Review"), `review-instructions.py`, the periodic-review skill and its `pass2.md`, `docs/tomo` pages. `[ref: SDD/ADR-9]`
  2. **Test:** unedited → replaced as today; edited → stop `block-edited` with keep and replace; unknown → the same stop, marked as unknown; keep → no action for this section, others go on; replace → replaced; the "Tomo Review" section likewise; delivery remembers the hashes, a refused or stopped one does not; a resumed delivery keeps the answer.
  3. **Implement:** the stop, the two choices, the log call after the set has landed; WHY page first, then the imperative line in the skill; versions.
  4. **Validate:** RED by treating unknown as unedited; prose pins match exactly once; `SKILL.md` of periodic-review is not eval-gated (check CLAUDE.md again).
  5. **Success:** the user's edits survive a new run unless they say otherwise `[ref: PRD/F3-AC3, F3-AC4]`

- [ ] **T2.6 Phase Validation** `[activity: validate]`

  - Run the full suite in parallel parts and ruff. Run a set with every left-out cause through render, diff and dry-run. Confirm with `git diff --stat main` that no eval-gated file changed.
