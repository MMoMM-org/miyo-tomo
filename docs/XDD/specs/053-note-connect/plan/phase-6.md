---
title: "Phase 6: The same proposals in /note"
status: pending
version: "1.0"
phase: 6
---

# Phase 6: The same proposals in /note

## Phase Context

**GATE**: Read all referenced files before starting this phase.

**Specification References**:
- `[ref: SDD/Acceptance Criteria; Step 2, /note]`
- `[ref: SDD/Architecture Decisions; ADR-8]`
- `[ref: PRD/Feature 10]`

**Key Decisions**:
- Without taken items `/note` delivers the same bytes as before.
- `stage` and `deliver` build the note text with one function from `draft.md`; `propose` never reads `note.md`.
- Only the MOC entry is an action, and it waits for the move.

**Dependencies**:
- PR 1 merged.

---

## Tasks

This phase connects new notes under the approval `/note` already asks for.

- [ ] **T6.1 Items into the draft text** `[activity: domain-modeling]`

  1. **Prime:** `lib/property_edit.py`, `lib/connect_place.py`, `lib/doc_frontmatter.py`. `[ref: SDD/ADR-8]`
  2. **Test:** `tests/test_connect_note.py`:
     - Line, callout, heading, and property as list, flow list, single value, empty and absent; no frontmatter at all.
     - Comments, order, quotes and every other value stay byte for byte; the text parsed again differs in this property alone, otherwise the item is blocked.
     - Same result as Hashi would make of the same item, compared through the stand-in.
  3. **Implement:** Create `lib/connect_apply.py`. WHY page first.
  4. **Validate:** New tests pass; RED proven by reverting the rule each test names; ruff clean.
  5. **Success:** `[ref: PRD/F10-AC2]`

- [ ] **T6.2 Proposals in the draft's stage** `[activity: backend-api]`

  1. **Prime:** `note-instructions.py` (`_resolved_draft`, `_checked_note`, `cmd_stage`), `lib/note_meta.py`. `[ref: SDD/Acceptance Criteria; Step 2]`
  2. **Test:** same file:
     - `--draft` in `new`, `look`, `candidates`, `propose`, `choose`; `deliver` and `drop` refuse it.
     - What `stage` shows is what `deliver` writes; items changed since are refused; dropping an item removes it again.
     - New title or destination: the entry names it; one note of that name in the vault is enough for `[[path|name]]`.
     - A kept draft keeps items and choices; an old draft without items works.
  3. **Implement:** Extend the scripts; one function builds the note text. WHY pages first.
  4. **Validate:** New tests pass; RED proven by reverting the rule each test names; ruff clean.
  5. **Success:** `[ref: PRD/F10-AC1, F10-AC4, F10-AC6]`

- [ ] **T6.3 The entry in the set** `[activity: backend-api]`

  1. **Prime:** `lib/note_actions.py`, `lib/note_resume.py`, `lib/landed_set.py`. `[ref: SDD/Acceptance Criteria; Step 2]`
  2. **Test:** same file and `tests/test_note_instructions.py`:
     - `link_to_moc` depends on the move; a refused move leaves the MOC alone (stand-in).
     - A changed MOC answers `changed` and writes nothing.
     - Resume in every state of `note_resume` with an entry in the set.
     - No items, or no MOC list: note and set are byte-identical to today; the existing tests of `/note` stay unedited.
  3. **Implement:** Extend `build_note_actions` and delivery. WHY pages first.
  4. **Validate:** New tests pass; RED proven by reverting the rule each test names; ruff clean.
  5. **Success:** `[ref: PRD/F10-AC3, F10-AC5]`

- [ ] **T6.4 Skill and documentation** `[activity: prompt-authoring]`

  1. **Prime:** `note-from-template/SKILL.md` steps 5–7 and 10. `[ref: PRD/F10-AC1]`
  2. **Test:** Pins, each matching once: the proposals come after the draft is complete, one approval for both, the list with the note in every option, no MOC list means today's flow.
  3. **Implement:** Change the skill through `tcs-helper:skill-author`; update `docs/workflows/note.md`, `PRIVACY.md`, release notes. WHY page first.
  4. **Validate:** Pins pass; sentence deletion turns them red.
  5. **Success:** `[ref: PRD/F10-AC1, F10-AC5]`; privacy page `[ref: PRD/F11-AC3]`

- [ ] **T6.5 Phase Validation** `[activity: validate]`

  Run the phase tests and the full suite; ruff clean. Check every criterion of this phase against its test. Drift check against the design. Extend the privacy walk of `/note` by the new fields.

## Findings from earlier phases

- **T6.1 (from the drift check of phase 3):** `connect_build.py` has about 480 lines. Split off related notes and tags before anything is added to it.
- **T6.x (from T4.2):** `note-from-template/SKILL.md:26` and `periodic-review/SKILL.md:27` say only "Ask in the language the user writes in". The owner's rule for a request without a language of its own (that of the session, else English) stands in `note-connect` and `note-amend`; take it over when the `/note` skill is edited.
- **T6.x (from T4.2):** the body of `note-connect/SKILL.md` is close to its limit of 17,000 bytes: new text goes into `reference/answers.md`.
