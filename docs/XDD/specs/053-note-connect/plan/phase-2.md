---
title: "Phase 2: MOC, related notes and items"
status: in_progress
version: "1.0"
phase: 2
---

# Phase 2: MOC, related notes and items

## Phase Context

**GATE**: Read all referenced files before starting this phase.

**Specification References**:
- `[ref: SDD/Runtime View; Complex Logic]`
- `[ref: SDD/Architecture Decisions; ADR-3, ADR-6, ADR-9]`
- `[ref: SDD/Internal API Changes; Application Data Models]`

**Key Decisions**:
- An item depends only on its own place. The fallback anchor of an existing section is not part of its basis.
- Numbers are given once per run. Choices of parent and entry belong to the MOC they were made for.
- The graph decides who a MOC lists; the text only adds links the graph does not know.

**Dependencies**:
- Phase 1 complete.

---

## Tasks

This phase delivers all decisions of a run, still without a command.

- [x] **T2.1 May this note be connected** `[activity: backend-api]` `[parallel: true]`

  1. **Prime:** `lib/amend_target.py`, `lib/vault_paths.py`, `lib/render_helpers.exact_stem_paths`, `lib/landed_set.py`, `lib/hashi_anchor.py` (marker prefixes). `[ref: SDD/Error Handling]`
  2. **Test:** `tests/test_connect_check.py` on `NoteFakeVault`:
     - One exact name, several, only partial matches; names that differ in case or Unicode form.
     - Inbox, `/review` marker, unreadable, no MOC list: refused; transport errors are raised.
     - Waiting sets: an unfinished action on the same path in each path field of the wire; applied, dropped and foreign ones do not count; an unreadable set is skipped with a notice.
     - `exclude/note` gives a notice only.
  3. **Implement:** Create `lib/connect_check.py`. WHY page first.
  4. **Validate:** New tests pass; RED proven by reverting the rule each test names; ruff clean.
  5. **Success:** `[ref: PRD/F1-AC3, F1-AC4, F1-AC5, F1-AC6, F1-AC7, F1-AC8, F1-AC9]`

- [x] **T2.2 One MOC for one note** `[activity: domain-modeling]`

  1. **Prime:** `lib/moc_entry_place.py`, `lib/new_section_place.py`, `lib/hashi_link.py`, Kado `graph-adapter.ts`. `[ref: SDD/Complex Logic; ADR-9]`
  2. **Test:** `tests/test_connect_moc.py`:
     - The note itself, a MOC below it over several steps, a circle, an ambiguous parent name.
     - Listed by alias, path, other case; a namesake is not this note; a link the graph does not know yet; no answer from the graph blocks the entry.
     - Existing section, repeated heading, new section, `auto` with a callout list; section and neighbours shown equal what `hashi_link.apply` makes.
     - A line added at the end of another section leaves the basis equal; a renamed section changes it.
     - A MOC the user names by path.
  3. **Implement:** Create `lib/connect_moc.py`. WHY page first.
  4. **Validate:** New tests pass; RED proven by reverting the rule each test names; ruff clean.
  5. **Success:** `[ref: PRD/F2-AC6, F3-AC1, F3-AC2, F3-AC4, F8-AC5]`

- [ ] **T2.3 Candidates for related notes** `[activity: backend-api]` `[parallel: true]`

  1. **Prime:** `lib/kado_client.py` (`search_by_tag`, `graph`, pacing), `lib/link_members.py` (daily and calendar paths). `[ref: SDD/Complex Logic; related candidates]`
  2. **Test:** `tests/test_connect_related.py`:
     - Section first, then tags by rarity; a tag with more than 50 notes is skipped; without a MOC only tags.
     - Left out: the note, MOCs, parents, related ones, inbox and daily notes, notes that cannot be read.
     - At most 12; counted Kado calls.
  3. **Implement:** Create `lib/connect_related.py`. WHY page first.
  4. **Validate:** New tests pass; RED proven by reverting the rule each test names; ruff clean.
  5. **Success:** `[ref: PRD/F4-AC2]`

- [ ] **T2.4 Items** `[activity: domain-modeling]`

  1. **Prime:** T1.3, T1.4, T2.2. `[ref: SDD/Complex Logic; propose, deliver]` `[ref: SDD/Traced walkthrough]`
  2. **Test:** `tests/test_connect_items.py`:
     - The Okonomiyaki walkthrough, step by step.
     - Presets and choices for no parent, several allowed, one allowed, current parent fits.
     - Target of the entry: chosen MOC; current parent after keep or "fits"; a missing section for it is a finding.
     - Change of MOC: numbers stay, choices start again, a MOC the user asked for is preset to add or replace, old section picks are gone.
     - Related: at most three by Tomo, each with a reason and from the candidates; `multi: false` allows one, none on a filled place.
     - Basis: for each pair of items, a change at one place reopens that item alone; all related share one basis, all tags too.
     - A builder without an action, or with a cause, blocks the item.
     - Dropping everything is not deliverable; everything done gives `nothing`.
  3. **Implement:** Create `lib/connect_items.py`. WHY page first.
  4. **Validate:** New tests pass; RED proven by reverting the rule each test names; ruff clean.
  5. **Success:** `[ref: PRD/F2-AC1, F2-AC2, F2-AC3, F2-AC4, F2-AC9]` `[ref: PRD/F3-AC3, F3-AC5, F4-AC1]` `[ref: PRD/F7-AC3, F7-AC4, F7-AC5]` `[ref: PRD/F8-AC2, F8-AC3]`

- [x] **T2.5 Stage** `[activity: backend-api]` `[parallel: true]`

  1. **Prime:** `lib/amend_meta.py`, `lib/note_meta.py`. `[ref: SDD/Data Storage Changes]`
  2. **Test:** `tests/test_connect_meta.py`:
     - Create, read, list with number of items, stale, remove; a damaged file names its class, never its content.
     - `remove_view` removes all three views, called from each of the three scripts.
  3. **Implement:** Create `lib/connect_meta.py`; extend `amend_meta.remove_view`. WHY pages first.
  4. **Validate:** New tests pass; RED proven by reverting the rule each test names; ruff clean.
  5. **Success:** `[ref: PRD/F9-AC1, F9-AC3, F9-AC5]`

- [ ] **T2.6 Phase Validation** `[activity: validate]`

  Run the phase tests and the full suite; ruff clean. Check every criterion of this phase against its test. Drift check against the design.

---

## Findings from earlier phases

- **T2.4 (from T1.4):** look at the cause of the tag property before asking what is missing, because its texts may be empty then. Filter with the tags of the text before building, and again at delivery; `new_value` and `build` know only the property.
- **T2.4 (from T1.3):** an item whose place reads as blocked shows the cause and, where there are any, the links that stand there.
- **T2.2 (from T1.1):** the parent name per MOC comes from `up_parse._first_wikilink`. It loses the parent of a block list with an unquoted link (`up:` and `  - [[X]]`, gives `'X'` with quotes) and of two links in one text (`"[[A]], [[B]]"`). Then a MOC below the note is not recognised as such. Fix both there, with a test each, and run the tests of every caller.
- **T2.4 (from T2.2):** `connect_moc.entry` answers with a cause. `heading-unknown` is a finding at `propose`; at `deliver` the heading was renamed or removed, so the basis differs and the item is asked again. `already-listed` gives the state `done`; every other cause blocks the item. Hash `Entry.basis` before storing it, because it can hold a heading.
