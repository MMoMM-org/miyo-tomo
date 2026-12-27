---
title: "Phase 5: Integration, live walk and close-out"
status: pending
version: "1.0"
phase: 5
---

# Phase 5: Integration, live walk and close-out

## Phase Context

**GATE**: Read all referenced files before starting this phase.

**Specification References**:
- `[ref: SDD/Quality Requirements]`
- `[ref: SDD/Acceptance Criteria]`
- `[ref: SDD/Runtime View]`

**Key Decisions**:
- Live runs start only after the owner's go and only in throw-away vaults (CON-8).
- Merge condition: Hashi's release and Kokoro's record.

**Dependencies**:
- Phases 1 to 4. Hashi's release in the walk's vault.

---

## Tasks

This phase proves the behaviour from reading to applying, and closes the spec.

- [ ] **T5.1 End to end on a fake vault** `[activity: testing]`

  1. **Prime:** `tests/integration/test_036_delete_justification_e2e.py`, `tests/test_amend_e2e.py`, `tests/test_note_privacy.py`. `[ref: SDD/Quality Requirements]`
  2. **Test:** one `/inbox` run with three notes for a new MOC section, trackers, a tag handler and an attachment; an edit at each moment (while the analysis runs, between the passes, after the set) for each kind of change; the set and its report are as in the SDD's tables; no value and no text in stderr, relay files' causes or `state/`.
  3. **Implement:** the test and its fixture; Hashi's apply is played by a small stand-in that follows the consumer contract and runs the shared vectors.
  4. **Validate:** mutation sweep in a copy of the repo: remove each expectation, each dependency and each record once; every survivor gets a test or a reason.
  5. **Success:** nothing the user wrote is lost on Tomo's side `[ref: PRD/F5-AC1; F6-AC7]`

- [ ] **T5.2 Live walk with the owner** `[activity: testing]`

  1. **Prime:** `scripts/live-walk/README.md`, spec 051's `live-walk.md`. `[ref: SDD/Quality Requirements]`
  2. **Test:** rows, applied by the owner in the walk's own Obsidian (`--hold`): `up::` changed after delivery → stays, the rest applied; tracker 7 → 6 unticked, ticked, and changed afterwards; source extended → kept; a taken destination among three notes; an edited review block → question; "Apply anyway" and "Drop"; the set applied twice; one run without any edit → no refusal, with the link setting on "ask" and on "always".
  3. **Implement:** the walk files and graders for the Tomo side; a table for the rows applied by hand.
  4. **Validate:** every row has a result, evidence and the Hashi version; a failed row becomes a fix with a test, not a note.
  5. **Success:** 0 edits lost, 0 needless refusals `[ref: PRD/Success Metrics]`

- [ ] **T5.3 Close-out and merge** `[activity: validate]`

  1. **Prime:** spec 051's `close-out.md`. `[ref: SDD/Acceptance Criteria]`
  2. **Test:** every criterion traced to a test that ran in one pytest invocation, to a live row, or to Hashi's test by name.
  3. **Implement:** `close-out.md`; spec README to Implemented; memory index entry; FYI handoffs; issues #300 and #301 get the state in one comment each, after the owner's go.
  4. **Validate:** Kokoro's record is in the inbox; the eval gate is not touched, or a full green run is in the pull request.
  5. **Success:** 45 of 45 criteria have evidence or a named gap `[ref: PRD]`
