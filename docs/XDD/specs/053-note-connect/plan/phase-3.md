---
title: "Phase 3: The command on a fake vault"
status: in_progress
version: "1.0"
phase: 3
---

# Phase 3: The command on a fake vault

## Phase Context

**GATE**: Read all referenced files before starting this phase.

**Specification References**:
- `[ref: SDD/Internal API Changes; CLI connect-instructions.py]`
- `[ref: SDD/Runtime View; Primary Flow, Error Handling, deliver]`
- `[ref: SDD/Architecture Decisions; ADR-1, ADR-11]`
- `[ref: SDD/Constraints; CON-4, CON-5, CON-7]`

**Key Decisions**:
- Exit codes as in `/amend`: 0 answered, 1 Kado, 2 invocation or local files, 3 name taken.
- No Kado write before `set_check` passed.
- A set that may have landed is finished as built (ADR-11).

**Dependencies**:
- Phase 2 complete.

---

## Tasks

This phase delivers the whole lifecycle as a script, proven on `tests/note_fake_vault.py` and applied by `tests/hashi_stand_in.py`.

- [x] **T3.1 Set, readable file and view** `[activity: backend-api]`

  1. **Prime:** `lib/amend_set.py`, `lib/render_md.render_instructions_md`, `instructions-dryrun.py`. `[ref: SDD/User Interface & UX]`
  2. **Test:** `tests/test_connect_set.py`:
     - Exactly the taken items become actions: one per marker, property and MOC; the related line has the smaller id when both go under one heading.
     - Passes `set_check`, Hashi's schema and the dry run; `sources` is empty.
     - The view shows number, old, new, reason, choice, other choices and dropped items; backticks in values do not break it. It also shows runners-up, section and neighbours of an entry, and marks a new section. A user's own pick says so in place of a reason.
     - With a taken frontmatter item and a comment in the frontmatter the view says that Obsidian drops comments; without either it does not (`property_edit.has_comment`).
  3. **Implement:** Create `lib/connect_set.py`. WHY page first.
  4. **Validate:** New tests pass; RED proven by reverting the rule each test names; ruff clean.
  5. **Success:** `[ref: PRD/F7-AC1, F8-AC1, F8-AC8]`; comments are announced `[ref: PRD/F5-AC7]`

- [x] **T3.2 drafts, find, new, look, candidates** `[activity: backend-api]`

  1. **Prime:** `amend-instructions.py`; T2.1, T2.2, T2.3, T2.5. `[ref: SDD/Internal API Changes]`
  2. **Test:** `tests/test_connect_instructions.py`:
     - Each answer and each refusal of the table; a refusal leaves no stage and no inbox file.
     - `waiting`, then `--despite-waiting`; `--moc-path`; `candidates` without a section.
     - `shared-ctx.json` works with `read-shared-ctx.py --moc-names` and `--mocs-from`.
     - At most 40 Kado calls until the list, plus one per waiting set.
  3. **Implement:** Create `connect-instructions.py` with these commands. WHY page first.
  4. **Validate:** New tests pass; RED proven by reverting the rule each test names; ruff clean.
  5. **Success:** The checks of Feature 1 hold through the command `[ref: PRD/F1-AC3 to F1-AC9]`.

- [x] **T3.3 propose and choose** `[activity: backend-api]`

  1. **Prime:** T2.4, T3.1. `[ref: SDD/Complex Logic; propose]`
  2. **Test:** same file:
     - `needs-place`, answered and declined; every finding; `tag-unknown`, then confirmed.
     - `choose` with several numbers; an unknown number or choice changes nothing.
     - A second `propose` keeps the choices of items that are the same.
  3. **Implement:** Add both commands.
  4. **Validate:** New tests pass; RED proven by reverting the rule each test names; ruff clean.
  5. **Success:** Revising works through the command `[ref: PRD/F7-AC3, F7-AC4]`.

- [x] **T3.4 deliver and drop** `[activity: backend-api]`

  1. **Prime:** `lib/staged_delivery.py`, `lib/landed_set.py`. `[ref: SDD/Complex Logic; deliver]`
  2. **Test:** same file:
     - Changed item: nothing written, only its number is named, other choices stay; text elsewhere: delivered without asking; nothing left: `nothing`.
     - Failure at each step, then resume: no file twice; set gone: `set-gone`; first write failed and no file there: checked again.
     - Name taken: exit 3, `--restem` only while nothing landed; `picks-changed`.
     - Delivery names an old MOC that still lists the note. Stage gone after success and drop.
     - A resumed run that was not delivered keeps choices and compares again.
  3. **Implement:** Add both commands.
  4. **Validate:** New tests pass; RED proven by reverting the rule each test names; ruff clean.
  5. **Success:** `[ref: PRD/F8-AC7, F9-AC2, F9-AC4]`; delivery and clean-up hold through the command `[ref: PRD/F8-AC2, F8-AC3, F9-AC3, F9-AC5]`.

- [ ] **T3.5 Applied end to end, and privacy** `[activity: testing]`

  1. **Prime:** `tests/hashi_stand_in.py`, `tests/test_amend_privacy.py`. `[ref: SDD/Quality Requirements]`
  2. **Test:** `tests/test_connect_end_to_end.py` and `tests/test_connect_privacy.py`:
     - Over the combinations of place, `multi` and item: nothing that was there is lost except a replaced parent; applied twice, nothing is there twice.
     - A conflict at each place refuses only its action; a place gone in the MOC leaves the note's actions applied.
     - Both profiles, MiYo and LYT.
     - The privacy walk reaches every answer; markers only in named fields and files, none on stderr.
  3. **Implement:** Tests only; faults found are fixed where they belong.
  4. **Validate:** New tests pass; RED proven by reverting the rule each test names; ruff clean.
  5. **Success:** `[ref: PRD/F8-AC4, F8-AC5, F8-AC9]`

- [ ] **T3.6 Phase Validation** `[activity: validate]`

  Run the phase tests and the full suite; ruff clean. Check every criterion of this phase against its test. Drift check against the design.

---

## Findings from earlier phases

- **T3.2 (from T1.1):** `ctx_inventory.connect_context` raises `TagPrefixesMalformed` when `tags.prefixes` is there but unusable. The command answers with exit 2 and the exception text, which already says what to do. When prefixes exist but none may be proposed, `tags_left_out` is `None` and the list is empty; say that no prefix may be proposed.
- **T3.2 (from T1.1):** the inventory holds no titles. `look --moc` finds an excluded MOC by its file name only. MOCs the user names by path are added to `inventory.json` by the command.
- **T3.1 (from T1.3):** when both places have the same `place.heading`, build the peer first, so it gets the smaller id. In a callout Hashi appends, so build the parent first there.
- **T3.5 (from phase 1):** `tests/test_052_producer_sweep.py` lists the places in `connect_place` and `property_edit` that no script runs yet. Once `connect-instructions.py` exists, that list must be empty: add the cases to `producer_sweep_kit.CASES`. `test_a_set_is_built_in_four_places_only` gets `lib/connect_set.py` as the fifth place, with its gate in `test_052_set_gate.py`.
- **T3.2 to T3.4 (from T2.5):** every subcommand calls `amend_meta.remove_view` first; add them to `CALLS` in `tests/test_connect_meta.py`. `new` normalises target and inbox (`vault_note`, `vault_folder`) before `fill_stage`, or the run is listed as stale at once.
- **T3.4 (from T2.5):** `drop` asks Kado about `connect_meta.unsure(meta)`, or a file that landed may go unnamed (F9-AC3). After `reopen` the command calls `write_meta`.
- **T3.2 (from T2.3):** note text could imitate an entry of `candidates.md`. Fence each excerpt with `render_helpers.fence_for`, store the candidate paths as data, and check the picks against those, not against the parsed file. Set `min_interval` on the Kado client; its default is 0.
- **T3.2 (from T2.3):** pass `connect_related.Section.outgoing` as `()` when the graph gave no answer.
- **T3.2 (from T2.1):** the command checks `--target` with `note_paths.vault_note` before `connect_check.check_new`; `./100 Inbox/x.md` would otherwise not be seen as an inbox note. `contains` is empty when something is exact. `check_new` already returns the note and its frontmatter, so `new` needs no second read. Every set in the inbox costs one Kado call per `new`.
- **T3.2 (from T2.2):** pass `editable` with the same default as `instruction-render.py` and `parent_marker` from `relationships_of`. MOCs the user names by path go into `connect_moc.Known.named`, so a later `look` by name finds them. Append new ones at the end and keep the order, or a name stored in `picks.json` could lead to another MOC with the same file name.
- **T3.2, T3.3 (from T2.4):** run `look` for the MOC in the picks and for every current parent that is a MOC; refusals go into `Offer.problems`. Look up `connect_picks.user_paths(raw)` and pass the paths Kado knows as `Offer.notes`. Keep the candidates and the MOC they came from as data in the stage (`inventory.json`). Pass `doc.get("from_moc", {})` as `Offer.from_moc`. `Note.resolve` and `Note.count` are lookups: cache them.
- **T3.3, T3.4 (from T2.4):** when `choose` answers `needs-place`, store the document it returns; it holds the choices of that request, and `propose` goes on with them once `place_heading` is written. Store `Proposal.doc` whenever it is not None, whatever the status. Look up `connect_picks.tomo_paths(raw)` at `deliver` and pass the paths Kado no longer shows as `Offer.gone`; `propose` and `choose` skip that, to save calls. `changed` can come with empty `numbers`: choices were waiting that no list had shown yet; show the list again. On `ready`, write `Proposal.actions` in the given order; `connect_set` only adds the ids.
- **T3.5 (from T2.4):** notes and `reasons` of an answer can carry `links`, which is text of the note. Name that field in the list of allowed output and in the privacy test.
- **T3.2 (budget, from the drift check):** a trace of the walkthrough needed 44 calls until the list. `new` therefore stores the name count of the note, the links of its parents and related notes and its tags in `inventory.json`, so that `look` and `candidates` do not read the note or search names again. That gives about 37.
- **T3.2 (from the drift check):** `resolve(target)` has no library yet. `KadoClient.resolve_stem_to_path` does not fit: it gives None for `Maps/Food (MOC)`, the first of two namesakes, and can give a PDF. With None a real parent MOC counts as no MOC. Take the paths from `graph("outgoing", note)`, narrow them with `narrow_candidates`, accept one hit or the whole path, else None.
- **T3.2 (from the drift check):** `BasenameCensus.count` turns every Kado failure into None, also a rate limit; None at delivery rewrites the link and reopens the item. Raise transport errors. It takes the file name with `.md`.
- **T3.2 (from the drift check):** the numbered parents of `new` must come from the same function as those of the list, or `replaces` names another parent. Make it public in `connect_build`. Look up the paths of `user_paths` and `tomo_paths` with `amend_target.visible`; `path_exists` raises on FORBIDDEN. `candidates` turns the ValueError of an unknown heading into `heading-unknown`. Remove `Check.modified`, or use it.
- **T3.3 (from the drift check):** `choose` refuses with `picks-changed` when `picks.json` was edited since; call `mark_proposed` only when `propose` answers `ok`.
- **T3.4 (from the drift check):** also test that a list in which everything is done at `propose` leaves no inbox file (F7-AC5).
- **T3.4 (from T3.1):** the connect cases in `tests/test_052_set_gate.py` use `StagedDelivery` directly; switch them to the real script. Call `check_set` before `payloads.json` is stored.
- **T3.3 (from T3.2):** read `lib/connect_read.py`. `propose` uses its own `Lookups(client, target).links_unknown` after the links are resolved; while it is true, a parent is "unknown", not "no MOC" or "no note", and the list must not say so. `Offer.problems` is `{row.get("name") or row["path"]: row["problem"]}` over `Looked.left_out`. The budget has no reserve: `propose` may use 12 calls; use the stored name count of the note, and measure the whole run.
- **T3.4 (from T3.2):** `NO_SCRIPT_YET` keeps three entries until `deliver` writes a set; empty it then and add the cases.
- **T3.3 (from T3.1):** `choose` on an item that is blocked and has no choices answers "this item is done"; say "not possible" there, as the list does (`connect_items._chosen`).
- **T3.4 (from T3.3):** build on `lib/connect_now.read_now`, so that what was shown is what is delivered. It leaves `Offer.gone` empty and takes the stored name count of the note; `deliver` fills `gone` and counts the name again, because a new namesake changes the links. `_show` and `_listed` of the script serve `changed` too. `connect_build.py` has 467 lines: split off related notes and tags before adding to it.
- **T3.5 (from T3.4):** `changes[].replaces` of `delivered` holds the text inside the old link, with heading and alias. Links may stand on stdout (CON-5); name the field in the privacy test.
