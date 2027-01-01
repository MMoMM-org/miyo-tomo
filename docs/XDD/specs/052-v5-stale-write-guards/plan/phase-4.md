---
title: "Phase 4: What the user sees: current values and documentation"
status: completed
version: "1.0"
phase: 4
---

# Phase 4: What the user sees: current values and documentation

## Phase Context

**GATE**: Read all referenced files before starting this phase.

**Specification References**:
- `[ref: SDD/User Interface & UX]`
- `[ref: SDD/Architecture Decisions; ADR-5]`
- `[ref: SDD/Deployment View]`

**Key Decisions**:
- ADR-5: the reducer reads the daily note once and fully, where it only probed before.
- The tracker line keeps its form; only a suffix is added.

**Dependencies**:
- Phase 1 for T4.1. Phase 3 for the wire field and the documentation.

**Findings from phase 1**:
- T4.1: `tracker_values.current_value` returns None for "field or section absent". On the wire `null` means "unknown". Do not pass None through; a missing daily note is "no value yet" (`""`).
- T4.1: a checkbox reads as `"true"` or `""`. The comparison "equal to the proposal" must treat a proposed boolean false as `""` and true as `"true"`.
- T4.1: resolve the alias `task_checkbox` before the call; an unknown syntax raises.

**State of T4.1 (2026-12-28)**: built and reviewed (cd9577ca, b16ddd8c), except the wire field, the wire field came with T3.3.
- **Done in T3.3 (829776c1):** the wire field. What follows is the state before it.
- Open: `current_value` on the suggestions wire, once Hashi has released it. Remove `without_current_values` in `suggestions-render.py`, extend the wire schema, turn round `test_the_wire_has_no_current_value`. Until then Hashi's editor shows neither the current value nor the block "Already in the daily note (nothing to do)".
- The docs picture fixture holds no tracker line, so nothing was regenerated.
- T4.2/T4.3 (from phase 3): `docs/instructions-json.md` still describes `link_to_moc` without `new_section` and `depends_on` (about lines 865, 878 to 883, 896 to 901), `add_relationship` and `update_tracker` without their expectations, "Tomo's intent wins" for trackers (about 480), and that Hashi ignores unknown fields. `README.md` and that file name Hashi 0.35.0. `PRIVACY.md`: `/garden-audit` reads notes in Pass 2.
- Sentences in the readable file, all older (from the drift check of phase 3): a tracker that replaces 7 with 6 reads "Add to tracker section"; it can name the value it replaces. `render_md.py:207` prints a Python list of supporting items and promises actions that do not follow. An ordinary entry into a new MOC whose template ends in `{{body}}` gets that line as anchor, which rendering replaces.
- Readable file, small, from the last review of T3.5: a line with a backtick is garbled in the Anchor line of an ordinary entry (`render_new_sections.py:47`, use `code_span`) and in "Add this line"; a case with a backtick belongs into `tests/test_052_moc_entries_by_hand.py`. "Before this set" / "this set has already added" could read "the steps above". For an existing heading, "after the last list item" can split an item from its indented continuation.
- Before the merge, with one full eval run: the "Not deleted" line for a place taken in the vault ("claimed by another approved item"), see phase 3.
- T4.2: `PRIVACY.md` needs the full read of daily notes and the values shown in the document.

---

## Tasks

This phase shows the current value where the user decides, and documents what is protected.

- [x] **T4.1 Current tracker values in the suggestions** `[activity: backend-api]`

  1. **Prime:** `suggestions-reducer.py` (1067-1080, 2000-2030, 2655), `suggestions-render.py`, `lib/daily_updates_doc.py` (`RE_DAILY_TRACKER_LINE`), `suggestions-doc.schema.json`, the decision inventory. `[ref: SDD/User Interface & UX]`
  2. **Test:** filled, blank, unknown, missing daily note, equal to the proposal (not proposed, and the source is not counted as captured by it); suffix in the Markdown, `current_value` in the wire; both survive the round trip; a value with a backtick or parenthesis; an older document parses as before; one read per daily note; the accept box stays unticked.
  3. **Implement:** the read through `tracker_values`, suffix, field, parser.
  4. **Validate:** RED by leaving out "no value yet"; no value on stderr; the docs picture fixture is regenerated.
  5. **Success:** the user sees 7 → 6 before ticking `[ref: PRD/F2-AC1 to F2-AC4]`

- [x] **T4.2 User documentation and privacy** `[activity: documentation]` `[parallel: true]`

  1. **Prime:** `docs/workflows/inbox.md`, `review.md` (line 104), `garden-audit.md`, `note.md`, `docs/troubleshooting.md`, `PRIVACY.md`. `[ref: PRD/F8]`
  2. **Test:** pins: what is protected; what a refusal means and where to decide it; the `/review` question; audio and attachments are not covered; old values in a set, fingerprints, `state/` files, the new read of daily notes; no inner names of Hashi or Tomo in user pages.
  3. **Implement:** the pages; the sentence that edits inside a review block are replaced goes.
  4. **Validate:** each pin matches exactly once; links resolve.
  5. **Success:** the user can rely on what is written `[ref: PRD/F8-AC1 to F8-AC3]`

- [x] **T4.3 Wire reference, WHY pages and release notes** `[activity: documentation]` `[parallel: true]`

  1. **Prime:** `docs/instructions-json.md` (479-481, 1072, 1625-1630), `tomo/CHANGELOG.md`, `docs/tomo/scripts/`, `docs/XDD/backlog.md`. `[ref: SDD/Deployment View]`
  2. **Test:** pins: every new field is described; "Tomo's intent wins" and "ignores unknown fields" are gone; the exception for v5 with its date; the order of the update and how to rebuild a refused set, a delivered review included; one WHY page per new library.
  3. **Implement:** the pages; a backlog entry for daily log entries of a note that was not moved.
  4. **Validate:** the rebuild path in the release notes is tried on a fake vault before it is written down.
  5. **Success:** a safe change-over `[ref: PRD/F7-AC5]`

- [x] **T4.5 Small faults in the readable file** `[activity: backend-api]` `[parallel: true]`

  1. **Prime:** the readable-file findings listed under "State of T4.1" above; `lib/render_md.py`, `lib/render_new_sections.py`, `lib/moc_entry_place.py`. `[ref: SDD/User Interface & UX]`
  2. **Test:** a tracker that replaces a value says so and names the old value; the supporting items of a new MOC read as a list of links and promise no action that does not follow; an ordinary entry into a new MOC whose template ends in a placeholder gets no anchor that rendering replaces; a line with a backtick shows whole in the Anchor line and in "Add this line"; an entry under an existing heading does not split a list item from its indented continuation.
  3. **Implement:** the sentences, and the anchor for the placeholder case.
  4. **Validate:** RED for each on the old text; the by-hand test follows the new sentences to Hashi's result.
  5. **Success:** a user who applies by hand gets what Hashi writes `[ref: PRD/F2-AC1]`

- [x] **T4.4 Phase Validation** `[activity: validate]`

  - Run the full suite in parallel parts and ruff. Read every changed page once from the user's side.
  - Result (2026-12-30, f21cc2db): 19,929 tests, 0 failing on Python 3.14 and 3.11; integration 26 passed, 13 skipped; ruff clean. No eval-gated file changed. The pages were compared with Tomo's code and Hashi bd029b2 statement by statement. Open for phase 5: two docs pictures show the old readable file (`inbox-instructions.png`, `inbox-hashi-preview.png`).
