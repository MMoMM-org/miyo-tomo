---
title: "Phase 1: Pure core: canonical texts, locators, dependencies, state"
status: in_progress
version: "1.0"
phase: 1
---

# Phase 1: Pure core: canonical texts, locators, dependencies, state

## Phase Context

**GATE**: Read all referenced files before starting this phase.

**Specification References**:
- `[ref: SDD/Building Block View]`
- `[ref: SDD/Application Data Models; Canonical texts]`
- `[ref: SDD/Data Storage Changes]`
- `[ref: SDD/Complex Logic]`

**Key Decisions**:
- ADR-1: the texts and values compared are defined once, in the libraries, and pinned by vectors both repos run.
- ADR-2 and ADR-9: two small stores under `state/` hold hashes only.
- No new field reaches the wire in this phase, so it does not wait for Hashi.

**Dependencies**:
- None. A changed field name in Hashi's reply touches phase 3, not this phase.

---

## Tasks

This phase delivers the libraries every producer uses, tested without a vault.

- [x] **T1.1 Canonical texts and shared vectors** `[activity: backend-api]` `[parallel: true]`

  1. **Prime:** `lib/hashi_anchor.py` (`section_fingerprint`), Hashi `src/actions/replaceSection.ts` (`sectionSha256`). `[ref: SDD/Application Data Models]`
  2. **Test:** block hash equals `expected_section_sha256` for the three spec 051 vectors; body hash: CRLF and LF agree; frontmatter added, changed or removed changes nothing; an unclosed fence is body; a line `--- ` is no fence; trailing spaces, tabs and blank lines at both ends do not count; an added word does; U+2028, form feed, NBSP, U+0085 and an inner U+FEFF count as text; one leading U+FEFF does not; an empty body has a hash.
  3. **Implement:** `lib/guard_text.py`; `tests/fixtures/052-guard-vectors/texts.json` (blocks and bodies), each case with input and expected result.
  4. **Validate:** RED by using `str.strip` and `splitlines`; the vectors also run in Node with the rule from the SDD, so that both languages are proven here; ruff clean.
  5. **Success:** one definition of "unchanged" for blocks and sources `[ref: PRD/F3-AC1, F4-AC3, F4-AC4]`

- [x] **T1.2 Tracker values as Hashi finds them** `[activity: backend-api]` `[parallel: true]`

  1. **Prime:** Hashi `src/actions/updateTracker.ts`, `sectionLocator.ts`; Tomo `lib/hashi_anchor.py`. `[ref: SDD/Implementation Gotchas]`
  2. **Test:** per syntax: value, blank value, field absent; priority line, then `[f:: x]`, then `(f:: x)`, first match only; a callout field outside its section is absent; checkbox ticked and unticked; field names with regex characters and spaces; `Sport` never matches `Sport extra`; CRLF; `0` and `false` are values.
  3. **Implement:** `lib/tracker_values.py`; `tests/fixtures/052-guard-vectors/trackers.json`.
  4. **Validate:** RED by swapping the priority and by dropping the section; compare against Hashi's function by running it on the vectors in Node.
  5. **Success:** Tomo reads the value Hashi will compare `[ref: PRD/F2-AC1, F2-AC4, F2-AC7]`

- [ ] **T1.3 One action per note and marker** `[activity: backend-api]` `[parallel: true]`

  1. **Prime:** Hashi `src/actions/addRelationship.ts`; `lib/render_up_preservation.py`, `lib/up_parse.py`, `vault-config-relationships.schema.json`. `[ref: SDD/Complex Logic]`
  2. **Test:** `find_line`: callout prefix, bullet, both, first match, none. `build`: every row of the operation table in the SDD; plain text and untouched links stay byte for byte; duplicates drop; two new parents with several allowed and with one allowed; aliased links are recognised by target. Missing line: connect callout → insert with `expected_absent_marker`, frontmatter position → `edit_frontmatter`, anything else → left out with cause. Unreadable line (text without a link) → left out.
  3. **Implement:** `lib/relationship_lines.py`, pure; `tests/fixtures/052-guard-vectors/lines.json`; markers and separator come from the configuration, never from literals.
  4. **Validate:** RED per table row by turning `replace_all` into `add`; ruff clean.
  5. **Success:** one change per line, or a named reason for none `[ref: PRD/F1-AC4, F1-AC5; SDD/ADR-7]`

- [x] **T1.4 Dependencies and the record of left-out actions** `[activity: backend-api]` `[parallel: true]`

  1. **Prime:** `lib/render_withhold.py` (`withdraw_unjustified_deletes`), `lib/render_helpers.py` (`WITHDRAWAL_GUARDS`), Hashi `planner.ts` (`KIND_ORDER`). `[ref: SDD/Error Handling]`
  2. **Test:** `annotate`: a MOC entry, relationship, insert or frontmatter edit on a note moved or created in the same set names that action; a note already filed gets none; a new MOC entered in its parent names `create_moc`. `withdraw`: a chain of three goes completely; an unrelated action stays; an empty `depends_on` stays. Every named id runs earlier in Hashi's order. `left_out.record` has id, kind, note, field, cause and no text.
  3. **Implement:** `lib/action_dependencies.py`, `lib/left_out.py`.
  4. **Validate:** RED by stopping `withdraw` after one round.
  5. **Success:** no action outlives what it needs `[ref: PRD/F5-AC2, F5-AC3]`

- [x] **T1.5 The two state stores** `[activity: backend-api]` `[parallel: true]`

  1. **Prime:** `lib/squelch.py` (atomic write), its tests; `tests/conftest.py`. `[ref: SDD/Data Storage Changes]`
  2. **Test:** `source_baselines`: record, unreadable source stored as null, lookup with one run, two equal, two different, a run without an entry, a null entry, no file, a damaged file; runs older than 180 days go. `review_block_log`: remember, edited, unedited, matches an older delivery, unknown; at most five hashes. Neither file ever holds note text.
  3. **Implement:** `lib/source_baselines.py`, `lib/review_block_log.py`, both on `guard_text`.
  4. **Validate:** RED by letting a damaged file raise; tests write to a temporary folder only.
  5. **Success:** without a certain baseline there is no deletion `[ref: PRD/F4-AC7, F3-AC4; SDD/ADR-2, ADR-9]`

- [ ] **T1.6 Phase Validation** `[activity: validate]`

  - Run the phase 1 tests and the full suite in parallel parts, ruff, and the vectors in Python and Node. Check each library against the SDD's signatures. Send the vectors folder to Hashi with the reply to its answer.
