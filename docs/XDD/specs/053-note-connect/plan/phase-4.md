---
title: "Phase 4: Skill, command, side pane, documentation"
status: pending
version: "1.0"
phase: 4
---

# Phase 4: Skill, command, side pane, documentation

## Phase Context

**GATE**: Read all referenced files before starting this phase.

**Specification References**:
- `[ref: SDD/User Interface & UX]`
- `[ref: SDD/Acceptance Criteria; rows owned by the skill]`
- `[ref: SDD/Constraints; CON-2, CON-3]`

**Key Decisions**:
- Runtime files hold imperatives only; the WHY page is written first.
- Skill files go through `tcs-helper:skill-author`.
- No eval-gated file changes.

**Dependencies**:
- Phase 3 complete.

---

## Tasks

This phase makes the command usable in a session.

- [ ] **T4.1 Side pane** `[activity: frontend-ui]` `[parallel: true]`

  1. **Prime:** `tomo-note-view/hooks/register.tsx` and its test; `tests/test_tomo_note_view_mod.py`. `[ref: SDD/Directory Map]`
  2. **Test:** The connect view opens at the approval question, by label and by the note's path; the pane changes between the three views and closes without one.
  3. **Implement:** Third entry in `VIEW_PATHS`; replies name `/connect`.
  4. **Validate:** Mod tests through `test_tomo_note_view_mod.py`; ruff clean.
  5. **Success:** The list is visible beside the question `[ref: PRD/F7-AC2]`.

- [ ] **T4.2 Skill and command** `[activity: prompt-authoring]`

  1. **Prime:** `note-amend/SKILL.md`, `commands/amend.md`, `inbox-analyst.md` Step 4 (choice by meaning), `obsidian-fields/SKILL.md:74`. `[ref: SDD/Primary Flow]`
  2. **Test:** `tests/test_note_connect_skill.py`, each pin matching exactly once:
     - Plain requests and `/connect`; no note named; the order of the script calls; every answer and refusal has a sentence.
     - The full view in every option; the strict reply-language line; the section name in the MOC's language.
     - Names first, at most six MOCs; no fitting MOC points to `/moc-propose`; the final report.
     - Every script call in the skill parses with the real argument parser.
  3. **Implement:** Write `skills/note-connect/SKILL.md`, `commands/connect.md`; entry in `/tomo-help`; limit the callout line in `obsidian-fields` to rendering a new note (ADR-4). WHY pages first.
  4. **Validate:** Pins pass; each pinned sentence deleted once turns its test red; ruff clean.
  5. **Success:** `[ref: PRD/F1-AC1, F1-AC2, F2-AC8, F7-AC2, F7-AC6, F8-AC6]`

- [ ] **T4.3 User documentation** `[activity: documentation]` `[parallel: true]`

  1. **Prime:** `docs/workflows/amend.md`, `PRIVACY.md`, `docs/release-notes.md`. `[ref: PRD/Feature 11]`
  2. **Test:** `tests/test_connect_docs.py`: the pages name each choice, each refusal, partly applied sets, the old MOC, the possible second entry after a change by hand, unsaved text, and the texts sent to the model; links resolve.
  3. **Implement:** Write `docs/workflows/connect.md`; update `PRIVACY.md`, `README.md`, `docs/README.md`, `docs/usage.md`, release notes.
  4. **Validate:** New tests pass; RED proven by reverting the rule each test names; ruff clean.
  5. **Success:** `[ref: PRD/F11-AC1, F11-AC2, F11-AC3]`

- [ ] **T4.4 Phase Validation** `[activity: validate]`

  Run the phase tests and the full suite; ruff clean. Check every criterion of this phase against its test. Drift check against the design.

## Findings from earlier phases

- **T4.2 (from T2.5):** `drafts` can answer `items: null`: the list of that run is damaged. Without a landed file only `drop` works; with one, `deliver` finishes it.
- **T4.1 (from T2.5):** docstrings and WHY pages of `amend-instructions.py`, `note-instructions.py`, `note_meta` and `tomo-note-view` still speak of two views; there are three.
- **T4.2 (from T2.4):** when Tomo's own MOC is in the list with `keep` and the user then asks for that MOC, run `choose` for the parent; `moc_by: user` alone changes nothing, because the choice belongs to the MOC. The list itself names a parent that is no MOC or does not exist (`connect_set`).
- **T4.2 (from T2.4):** the skill has a sentence for every cause and note in the docstring of `connect_build`, also for `related-is-chosen-moc` and `related-is-parent`.
- **T4.2 (from T3.3):** after a wrong number or choice the list is still there; say what was wrong and ask again. After any other refusal of `choose`, run `propose` before asking.
- **T4.2 (from T3.4):** after `failed` at the first file the run is frozen: only `deliver` or `drop` work. `deliver` asks Kado; when the file is not there, it opens the run again and delivers the approved list at once if nothing else changed. Say so before calling it; who wants to change something first has to drop the run. `--restem` cut off in the middle can leave two runs of one note in `drafts`.
