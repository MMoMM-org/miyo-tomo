---
title: "Phase 5: Integration, live walk and close-out"
status: in_progress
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

- [x] **T5.0 `/review` keeps the approval when a set is refused or partly applied** `[activity: backend-api]`

  1. **Prime:** `lib/review_state.py`, `lib/review_delivery.py`, `lib/review_instructions_deliver.py`, `review-session.py`, `review-instructions.py`, the `/review` skill, their WHY pages, `docs/release-notes.md` ("A delivered `/review`"), `tests/test_052_rebuild_review.py`. `[ref: PRD/F7-AC5]` `[ref: SDD/Deployment View]`
  2. **Test:** (a) a delivered review whose set was deleted while no action of it was applied is offered again under the period and with a bare `/review`, and a new set is built from the document as the user edited it, without a new Pass 1; a set the user deleted after it was applied stays finished and is not offered. (b) A review whose own set is partly applied can be continued to a new delivery that holds only what is not done; what was applied is neither written a second time nor lost; the second run asks about edited blocks as before.
  3. **Implement:** the states and the delivery check; the skill's offers only where a state needs other words; the steps in the release notes and in troubleshooting get shorter.
  4. **Validate:** RED for each on the present code; mutation of each new condition; the states table in the WHY page matches the code.
  5. **Success:** no approval is lost when a set has to be rebuilt `[ref: PRD/F7-AC5]`

- [x] **T5.4 The sign-in port listens on this machine only** `[activity: build-platform]` `[parallel: true]`

  1. **Prime:** `scripts/lib/begin-tomo.sh.template` (auth port), its tests, `PRIVACY.md` (network surfaces), `docs/setup.md`, `README.md`. `[ref: SDD/Cross-Cutting Concepts]`
  2. **Test:** with `--auth-port` and with `exposeAuthPort` the port is published on `127.0.0.1` only; without them it is not published; `PRIVACY.md` no longer says that other devices can reach it.
  3. **Implement:** the publish flag, the help text, the page.
  4. **Validate:** RED on the present template; the launcher renders and passes its syntax check under bash 3.2.
  5. **Success:** no open port in the user's network (owner's decision, 2026-12-30)

- [x] **T5.5 Faults the end-to-end run found** `[activity: backend-api]`

  1. **Prime:** `suggestions-reducer.py` (section ids, about 2534 and 2681), `suggestion-parser.py` (`load_doc_anchor_map`, `item_keys_by_section_id`, about 1290-1325), `lib/pass1_baselines.py` (41, 84), `lib/render_io.py` (25), `lib/kado_client.py` (969), specs 016, 022 and 034 on section ids. `[ref: SDD/Error Handling]`
  2. **Test:** a note without a Placement line behind a daily-only note keeps its own place, on the Markdown path and on the wire path; every other join over section ids binds the right note with one and several daily-only notes first, in the middle and last; a source unreadable in Pass 1 is announced without an untrue promise; no script prints Kado's error text.
  3. **Implement:** one numbering for both sides of the join; the warning's wording; a neutral error line (path and cause code).
  4. **Validate:** RED on the present code; the documents and sets of runs without a daily-only note stay byte-identical; an older suggestions document still parses as before.
  5. **Success:** what the user saw in the suggestions document is what the set does `[ref: PRD/F6-AC7]`

- [x] **T5.1 End to end on a fake vault** `[activity: testing]`

  1. **Prime:** `tests/integration/test_036_delete_justification_e2e.py`, `tests/test_amend_e2e.py`, `tests/test_note_privacy.py`. `[ref: SDD/Quality Requirements]`
  2. **Test:** one `/inbox` run with three notes for a new MOC section, trackers, a tag handler and an attachment; an edit at each moment (while the analysis runs, between the passes, after the set) for each kind of change; the set and its report are as in the SDD's tables; no value and no text in stderr, relay files' causes or `state/`.
  3. **Implement:** the test and its fixture; Hashi's apply is played by a small stand-in that follows the consumer contract and runs the shared vectors.
  4. **Validate:** mutation sweep in a copy of the repo: remove each expectation, each dependency and each record once; every survivor gets a test or a reason.
  5. **Success:** nothing the user wrote is lost on Tomo's side `[ref: PRD/F5-AC1; F6-AC7]`

- [x] **T5.2a The walks for `/inbox`, `/garden-audit` and an edited `/review`** `[activity: testing]`

  1. **Prime:** `scripts/live-walk/README.md`, `walk.mjs`, `lib/`, the walks and graders of spec 051, `tests/live_walk/`, the rows of T5.2. `[ref: SDD/Quality Requirements]`
  2. **Test:** Node tests for each new walk kind (what it seeds, what it checks, what it refuses); a walk file that could only fail is refused before anything is built; graders proven RED on a changed trace; the existing walks unchanged.
  3. **Implement:** the kinds `inbox` and `garden-audit`; as few walks as cover the rows of T5.2, with invented notes only; graders for the Tomo side; a checklist for the rows the owner applies by hand in the `--hold` world, in the order that needs the fewest runs.
  4. **Validate:** dry run of every walk against fakes; expected cost and time per walk named; nothing is started live.
  5. **Success:** the owner can run T5.2 with a handful of commands `[ref: PRD/Success Metrics]`

- [x] **T5.6 The "Delete" box of a note that only feeds the daily note works** `[activity: backend-api]`

  1. **Prime:** `suggestions-reducer.py` (about 1129-1136, "Delete source notes"), `suggestion-parser.py`, `lib/daily_updates_doc.py`, `lib/render_source_actions.py`, `lib/certain_deletions.py`, `lib/instructions_diff_expected.py`, the decision inventory, `docs/workflows/inbox.md`, the skills `suggestions-doc-format` and `suggestions-doc-assist`. `[ref: SDD/User Interface & UX]`
  2. **Test:** box ticked and no entry of the note accepted → the note is deleted, under the same checks as every deletion (unchanged since Pass 1, nothing typed at the top, path certain), else "Not deleted" with the reason; box ticked and entries accepted → one deletion, as today; box not ticked and no entry accepted → the note stays; box not ticked and entries accepted → as today; two notes of one name; box and "Force Atomic Note" on one note; an older document parses as before.
  3. **Implement:** the parser reads the box; the heading above it says what it is for; the coverage check expects the deletion.
  4. **Validate:** RED on the present code; documents without a tick give the same set as before; the wire Hashi reads stays valid.
  5. **Success:** the user can get rid of an outdated note without accepting its entries (owner, 2026-12-31)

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
