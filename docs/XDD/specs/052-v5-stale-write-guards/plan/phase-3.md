---
title: "Phase 3: The extended wire (needs the Hashi release)"
status: completed
version: "1.0"
phase: 3
---

# Phase 3: The extended wire (needs the Hashi release)

## Phase Context

**GATE**: Read all referenced files before starting this phase.

**Specification References**:
- `[ref: SDD/Application Data Models; Instruction wire v5]`
- `[ref: SDD/Integration Points; Consumer contract]`
- `[ref: SDD/Architecture Decisions; ADR-1, ADR-4, ADR-7]`
- `[ref: SDD/Constraints; CON-4, CON-5, CON-6]`

**Key Decisions**:
- **GATE:** Hashi has accepted the contract and released a version with the extended schema. Read its reply first and update the SDD where names or behaviour differ.
- CON-4: the vendored schemas are byte copies of the release, never edited by hand.
- The version constants stay `"5"` and `"4"`.

**Dependencies**:
- Phases 1 and 2.
- Hashi's release.

**Findings from phase 2**:
- Every producer: report a change it leaves out through the list `left_out_changes` (`left_out.record` or `left_out.from_action`), never in another way. Cause `merged` needs `merged_into`; `no-change` is reconciled and not shown. New causes need words in `left_out_notices._REASONS`.
- T3.2: record `no-change`, then the check for members of a new MOC can be exact. The check takes the markers from the profile named in the set; tell it when they come from the vault configuration.
- T3.1 (from Hashi's code, 2026-12-28, not in a handoff yet): Hashi refuses a whole set when a `depends_on` names an action that runs later (`semanticChecks.ts`). The dry-run checks the same; Hashi's order is in `kindOrder.ts`.
- T3.2 (from Hashi's handoff, 2026-12-28): an empty `marker` or `expected_absent_marker` makes Hashi refuse the whole set. Today's producers cannot send one: `/garden-audit` writes `up::`, the others take the profile's marker, where empty falls back to the default. `relationship_lines.build` can: with `marker: ""` in the vault configuration it takes the note's first line, and builds an action when that line holds a link. Treat an empty or blank marker as `relationship-not-configured`. Test: `""` and `" "`, first line with a link.
- T3.5 (same source): `link_to_moc` with `new_section` must not carry `placement: "inside"`. No instruction asks the analyst for the pair and the readable document cannot produce it, but the schemas allow it and Pass 2 passes it through. Turn it into `before` in `_link_to_moc_action`, which is what the document says ("before the footer"). At a `line` anchor it becomes `after` ("at the end of the MOC", 2026-12-30). Test: a callout anchor with `inside` and `new_section`, with and without a value.
- T3.3 (from T4.1): the parsed suggestions carry `current_value` per tracker (`""` = no value, null = unknown, absent = older document); configuration and comparison live in `lib/tracker_proposals.py`.
- Fixed before phase 3 (from T4.1, an older fault): a checkbox tracker goes on the wire as a JSON boolean (`tracker_proposals.wire_value`), so an accepted "false" unticks the box.
- T3.3 (from T4.1): a `section` that is not a string (`section: 2026` in YAML) is copied into `update_tracker` and breaks the schema.
- T3.3: `instruction-render.py` creates the Kado client only when there are confirmed items. A document with daily updates only has none, so Pass 2 could not read a tracker there.
- T3.5: once `annotate` runs, `insert_links` and `withdraw_linking_inserts` can go. `render_member_lines` stays: the paired `related::` line does not name the MOC.
- Pin when the first producer exists: `_settle_merges` drops `replaced_by` (else a lost change counts as made), the field check in `_require_survivor`, the left-out `link_to_moc` and `peer_marker` in `instructions_diff_extensions`, both fallbacks in `left_out.change_of`. Take the `expected_absent_marker` pop out of the test fixture when the schema has the field.
- T3.4 (from Hashi's schema text, 2026-12-28): Hashi overwrites `expected_*` in the set and writes `dropped`. `review_state.without_applied` strips `applied` only, so a landed set that Hashi has worked on no longer counts as the same set. A resumed `/review` delivery then writes over it and loses the `applied` flags and the dropped decisions. Compare without everything Hashi writes. Test: the set landed but its step is not recorded, Hashi applies it, resume. **Done in c49291e1.**
- T3.4 (same source): `review_state` knows `applied` only. A set whose actions are all applied or dropped stays `open`, so `/review` offers it again and a new delivery undoes the drop. Count `dropped` as handled; decide what a set with only dropped actions is called. **Done in c49291e1:** it reads `applied`, and the skill says "every change applied or dropped".
- T3.4 (from c49291e1): `/note` and `/amend` stop with `exists` when their set landed unrecorded and Hashi has worked on it since. Nothing is lost, but the draft cannot be finished. Existing behaviour with `applied`; decided 2026-12-29: `StagedDelivery.deliver_step` compares as `/review` does (`review_state.HASHI_WRITES`).
- The "Not deleted" line for a place taken in the vault says "claimed by another approved item". Correct it to "the place of the new note is taken or claimed twice"; the old words are pinned in `evals/_lib/stubs.sh`, two graders and one fixture, so it needs a full eval run.

- T3.3 (moved here from T4.1): switch on `current_value` on the suggestions wire (`without_current_values` in `suggestions-render.py`). A document edited in Hashi must keep it up to Pass 2.
- T3.6 (from T3.1): nothing in the runtime calls `instructions-dryrun.py`; F7-AC1 wants Tomo's own check to reject a set without the fields. Decide where the delivery paths run it, without changing a gated file. The dry-run is no full schema check: unknown fields, ids like `X1`, null paths and missing `type`, `generated` or `profile` still pass, although Hashi refuses the whole set. Decide whether the gate must catch them.
- T3.6 (from T3.3): a tracker `value` that is null or a list in a wire edited by hand reaches the set, and Hashi refuses the whole set. Leave the change out unless the value is text, a number or a boolean.
- T3.6 (from T3.4): `tests/integration/test_036_delete_justification_e2e.py` is red, because its deletion now carries the hash. CI skips `integration`; run that folder too, as far as it needs no live vault.
- T3.6 (from T3.3): a merged tracker on a day without a daily note gives a second, vaguer "Not changed" line. Give the merged record the cause of the change it was merged into (`daily-note-missing`), in `render_dependents`.
- T3.2 (from T3.1): `scripts/gen-garden-audit-hashi-example.py` builds garden actions without a vault and needs example lines.

**Findings from phase 1**:
- T3.2: `relationship_lines.build` takes the whole `relationships` block and returns `relationship-not-configured` without a complete entry. Today's producers fall back to the profile's markers, so the caller must pass those defaults, or such vaults lose the changes.
- T3.2: `(action, "single-link-only")` has both values set: write the action and report the rest. `(None, "no-change")` counts as done: reconcile it, do not report a failure. A failed read is `content=None`, never `""`.
- T3.2: the cause `line-unclear` means the line cannot be read with certainty (an unclosed comment, a link to remove that stands only in plain text). Report it like the other causes. Take names to remove from the line as just read: a name that is nowhere on the line counts as done.
- T3.2: links are compared with case and Unicode form as written; `action_dependencies` uses `path_key`, which treats `Straße` and `Strasse` as one. Decided 2026-12-29: names are compared in NFC, case as written; the text on the line stays as it is.
- T3.2: rule 4.2 with several existing parents: `replace_all` removes them all, so every old parent goes to `related::`, not only the first.
- T3.2: `resolve_dead_link` without a replacement keeps the display text, `build(remove=...)` drops it. Decided 2026-12-29: do what the audit document tells the user for that choice. If it does not say, the link goes and no text stays, because plain text in a parent line means nothing.
- T3.4: a `/review` delivery resumed from stored payloads replaces a block without asking again. The hash must be the one of the lines read at the first attempt, stored in the payload and never computed again at resume. Test exactly this: stop at `set_json`, the user edits the block, resume.
- T3.4: `docs/instructions-json.md` and the schema's text on `depends_on` do not name the daily actions and the transcript's deletion yet. Decided 2026-12-29: only the document changes, because both schemas hold Hashi's released text.
- T3.5: set `expected_line` before `annotate` runs, or links already on the line count as new. `annotate` must not run before `_merge_new_section_links` as long as that exists: the merge keeps only the first `depends_on`.
- T3.5: two moves with one file name and no deciding parent: the entry depends on both. Check against the spec 034 tests.

---

## Tasks

This phase puts the expectations on the wire, for every producer in one step.

- [x] **T3.1 Schemas and the set check** `[activity: backend-api]`

  1. **Prime:** Hashi's released `instructions.schema.json` and `suggestions-wire.schema.json`; Tomo's producer schemas, `lib/wire_gate.py`, shapes, parity and identity tests, `instructions-dryrun.py`. `[ref: SDD/Application Data Models]`
  2. **Test:** mirrors equal the release byte for byte; each required field missing in a `"5"` set fails both the schema and the dry-run; checkbox trackers and non-note deletions pass without; `"3"` and `"4"` sets pass without any; the dry-run prints no expectation.
  3. **Implement:** copy the mirrors; the same conditions in the producer schemas; conditional requirements in the dry-run; regenerate shapes. Then list every test that now fails and assign it to T3.2 to T3.6.
  4. **Validate:** RED per required field.
  5. **Success:** no set without the checks passes `[ref: PRD/F7-AC1]`

- [x] **T3.2 Relationship lines** `[activity: backend-api]` `[parallel: true]`

  1. **Prime:** `lib/render_up_preservation.py`, `lib/render_garden_actions.py`, extension path in `lib/render_moc_actions.py`, `garden-audit-parser.py`; test files `test_instruction_render_up_preservation.py`, `test_042_t4_4_extension_render.py`, `test_instructions_diff_garden.py`. `[ref: SDD/Complex Logic; SDD/ADR-7]`
  2. **Test:** each producer with the line present, empty, missing and unreadable; `/garden-audit` reads the note before it builds; orphan with a broken parent, and with a dead link on the marker line, give one action; two new MOCs claiming one child give one line; a failed read leaves the change out instead of assuming an empty line.
  3. **Implement:** all three producers call `relationship_lines.build`; remove `_make_add_rel` and `_aggregate_related_actions`.
  4. **Validate:** RED by building from an empty text on a failed read; no literal `up::` is left in the garden builder.
  5. **Success:** every relationship change carries the line it was built from `[ref: PRD/F1-AC1 to F1-AC5]`

- [x] **T3.3 Tracker expectations** `[activity: backend-api]` `[parallel: true]`

  1. **Prime:** `lib/render_inbox_actions.py`, `lib/render_resolve.py` (daily note probe). `[ref: SDD/Implementation Examples; a tracker]`
  2. **Test:** every row of the tracker table in the SDD; a document without the current value: Pass 2 reads, blank → goes on, filled → left out and named; two different approved values for one field and day → neither, both named, the sources stay; two equal ones → one action that both sources depend on; checkbox → no field.
  3. **Implement:** fill `expected_value`; left-out changes through `left_out`, their ids stay in the deletion's `depends_on`.
  4. **Validate:** RED by reading the current value again when the document already has one: the user's later entry would become the expected value.
  5. **Success:** an entry made after the proposal is never the expected value `[ref: PRD/F2-AC2, F2-AC5 to F2-AC8]`

- [x] **T3.4 Block and source hashes on the wire** `[activity: backend-api]` `[parallel: true]`

  1. **Prime:** `lib/review_section_plan.py`, `lib/render_source_actions.py`, `note-instructions.py`, `lib/note_actions.py`, `lib/note_meta.py`. `[ref: SDD/Application Data Models]`
  2. **Test:** `/review`: hash of the lines it read, CRLF included; `/inbox`: the hash of `SourceStates.expected(path)` (T2.3, `certain_deletions`) becomes `expected_body_sha256`; `/note`: hash taken at `new`, kept in `meta.json`, used on a resumed delivery; an older kept draft without the hash → no deletion, reported.
  3. **Implement:** the three fields; meta version tolerant of older drafts.
  4. **Validate:** RED by hashing at delivery instead of at `new`.
  5. **Success:** blocks and sources carry what was read `[ref: PRD/F3-AC1, F3-AC2, F4-AC1 to F4-AC4]`

- [x] **T3.5 One MOC entry per note** `[activity: backend-api]` `[parallel: true]`

  1. **Prime:** `lib/render_resolve.py` (`_merge_new_section_links`, `_serialize_new_sections`, `_rewrite_existing_section_anchors`), `lib/render_md.py`, `lib/instructions_diff_*.py`; tests `test_existing_section_rewrite.py`, `test_moc_insertion_resolution.py`, `test-resolve-section-names.py`. `[ref: SDD/ADR-4]`
  2. **Test:** three notes for one new section → three actions with `new_section`, ids in document order, each depending on its move; a multi-line model value becomes one line; an existing heading is left to Hashi; two notes with one title stay two entries with their own dependency; the readable file shows one heading with three entries; the coverage check counts three.
  3. **Implement:** retire the three functions; `new_section` stays on the action; `action_dependencies.annotate` runs before every withdrawal.
  4. **Validate:** RED by joining two entries; golden files are regenerated from a real render and their diff is read line by line.
  5. **Success:** one failed note costs one entry `[ref: PRD/F5-AC3 to F5-AC5]`

- [x] **T3.6 Producer sweep** `[activity: backend-api]`

  1. **Prime:** every place that builds an action (`rg` for the action names, no cut-off). `[ref: SDD/Quality Requirements]`
  2. **Test:** one parametrised test builds a set with each producer (`/inbox`, tag handler, `/moc-propose` new and extended, `/garden-audit`, `/review`, `/note`, `/amend`) and checks it against both schemas and the dry-run.
  3. **Implement:** whatever the sweep finds.
  4. **Validate:** the test fails when a producer is added without being listed.
  5. **Success:** 100 % of sets carry the checks `[ref: PRD/F7-AC1]`

- [x] **T3.7 Phase Validation** `[activity: validate]`

  - Run the full suite in parallel parts and ruff. Compare the SDD with the released schema field by field. Drift goes into the SDD and the Decisions Log before phase 4.
  - Result (2026-12-30, c42ace4e): 18,693 tests, 0 failing on Python 3.14 and 3.11; integration 26 passed, 13 skipped; ruff clean. SDD and released schema agree in every field. Nothing of this phase has run in a real instance yet (phase 5).
