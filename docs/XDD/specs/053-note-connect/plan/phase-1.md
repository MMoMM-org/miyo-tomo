---
title: "Phase 1: The note: places, properties, tags"
status: in_progress
version: "1.0"
phase: 1
---

# Phase 1: The note: places, properties, tags

## Phase Context

**GATE**: Read all referenced files before starting this phase.

**Specification References**:
- `[ref: SDD/Implementation Examples; which place, action per place, property values]`
- `[ref: SDD/Architecture Decisions; ADR-4, ADR-5, ADR-7, ADR-10]`
- `[ref: SDD/Internal API Changes; Application Data Models]`

**Key Decisions**:
- An existing property is built by `property_edit`, never by `relationship_lines.build`.
- A marker without a colon is looked for in the text with `::`. (Corrected 2027-01-02: looking for no line at all contradicted F6-AC1 and the design's own table.)
- A filled place wins over an empty one; two filled ones are blocked (ADR-5).
- `relationship_lines.build` keeps its contract.

**Dependencies**:
- None.

---

## Tasks

This phase delivers what can be decided on one note alone. Everything is pure: no Kado, no clock, no files.

- [ ] **T1.1 MOC list and tag prefixes in the library** `[activity: refactoring]`

  1. **Prime:** `tomo/scripts/shared-ctx-builder.py` (`build_mocs`, `assign_names`, `build_tag_prefixes`), `tomo/scripts/read-shared-ctx.py`, `lib/moc_tags.py`. `[ref: SDD/ADR-10]`
  2. **Test:** `tests/test_ctx_inventory.py`:
     - The output of `shared-ctx-builder.py` is byte-identical before and after the move, on the existing fixtures; the same error text and exit 1 without `tags.prefixes`.
     - The library function raises a typed error instead of ending the process; `/connect` gets an empty list and `tags_left_out`.
     - The inventory holds `up_target` per MOC path, excluded MOCs with a flag, and every configured prefix with `proposable`, `wildcard` and known values.
  3. **Implement:** Create `lib/ctx_inventory.py`; `shared-ctx-builder.py` imports from it. WHY page first.
  4. **Validate:** New tests pass; RED proven by reverting the rule each test names; ruff clean.
  5. **Success:** Excluded MOCs are not proposed `[ref: PRD/F2-AC7]`; no prefixes, no tags, the rest goes on `[ref: PRD/F5-AC5]`.

- [x] **T1.2 Property changes** `[activity: domain-modeling]` `[parallel: true]`

  1. **Prime:** Hashi `src/actions/editFrontmatter.ts`; `lib/hashi_anchor.frontmatter_close`; `lib/set_check.py`. `[ref: SDD/Property values; ADR-7]`
  2. **Test:** `tests/test_property_edit.py`:
     - List, single value, empty (`expected: null`) and absent (`expected_absent`) property; upper and lower case of the key; `multi: false` keeps a single value.
     - Broken YAML in the text although Kado answers `{}`: blocked. Property in only one of text and Kado answer: blocked "not saved or not indexed yet".
     - A comment in the frontmatter is found, a `#` inside quotes or a tag is not.
     - Every action passes `set_check` and Hashi's schema.
  3. **Implement:** Create `lib/property_edit.py`. WHY page first.
  4. **Validate:** New tests pass; RED proven by reverting the rule each test names; ruff clean.
  5. **Success:** Unreadable frontmatter blocks only what needs it `[ref: PRD/F6-AC5]`; comments are announced `[ref: PRD/F5-AC7]`; the expectation is on every action `[ref: PRD/F8-AC4]`.

- [ ] **T1.3 The place of a relationship and its action** `[activity: domain-modeling]`

  1. **Prime:** `lib/relationship_lines.py`, `lib/relationship_producers.py`, `lib/basename_census.py`, `lib/source_link.py`; Hashi `insertUnderMarker.ts`, `addRelationship.ts`. Needs T1.2. `[ref: SDD/Which place a relationship uses; The action per place]`
  2. **Test:** `tests/test_connect_place.py`:
     - Every row of the place table, for parent and peer; the bare-key configuration of `relationship-config.md` §5; "update the list" is no `up` line.
     - Add, replace one of several parents, fill an empty line; other links and text stay; `multi: false`; a parent of the same name in another folder is blocked for add and works for replace.
     - No callout: `needs-place` with headings that occur once; no heading or "none": `no-place`; both lines under one heading end as `up` above `related`, also when one of them is refused.
     - A line with text only is blocked; a link in other upper and lower case counts as the same note.
     - Namesakes, or an unknown count: `[[path|name]]`.
     - Each action is run through `tests/hashi_stand_in.py` and the resulting note compared.
  3. **Implement:** Create `lib/connect_place.py`. WHY page first.
  4. **Validate:** New tests pass; RED proven by reverting the rule each test names; ruff clean.
  5. **Success:** Place rules `[ref: PRD/F6-AC1, F6-AC2, F6-AC3, F6-AC4]`; replace takes only the named link `[ref: PRD/F2-AC5]`; the line is kept `[ref: PRD/F4-AC3]`; links are unambiguous `[ref: PRD/F3-AC6]`.

- [ ] **T1.4 Tags** `[activity: domain-modeling]` `[parallel: true]`

  1. **Prime:** `lib/ctx_inventory.py` (T1.1), `lib/property_edit.py` (T1.2), Kado `readTags`. Needs both; parallel to T1.3 only. `[ref: SDD/Property values]`
  2. **Test:** `tests/test_connect_tags.py`:
     - Tomo's tag with a prefix that is not proposable, or an unknown value of a fixed list: refused. The user's tag: any prefix; unknown value asked once, then accepted, also for a prefix that is not proposable.
     - A tag in frontmatter or text, in any case, with or without `#`: left out.
     - Order and spelling stay; a property `tag`, alone or beside `tags`, or a single value with comma or space: left out with a reason. Tags in the text are read from the note text, beyond ASCII too. (Changed 2027-01-02: Obsidian no longer reads `tag`; Kado's tags read is ASCII only.)
  3. **Implement:** Create `lib/connect_tags.py`. WHY page first.
  4. **Validate:** New tests pass; RED proven by reverting the rule each test names; ruff clean.
  5. **Success:** `[ref: PRD/F5-AC1, F5-AC2, F5-AC3, F5-AC4, F5-AC6]`

- [ ] **T1.5 Phase Validation** `[activity: validate]`

  Run the phase tests and the full suite; ruff clean. Check every criterion of this phase against its test. Drift check against the design.
