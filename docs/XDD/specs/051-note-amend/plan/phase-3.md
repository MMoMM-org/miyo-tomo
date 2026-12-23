---
title: "Phase 3: Wire v5, dry-run and review fingerprint"
status: in_progress
version: "1.0"
phase: 3
---

# Phase 3: Wire v5, dry-run and review fingerprint

## Phase Context

**GATE**: Read all referenced files before starting this phase. **Gate met: Hashi 0.35.0 (2026-12-22) accepts `"5"` with the fingerprint check; the heading-rule patch is in 0.34.4.** Hashi accepted the contract on 2026-12-21. T3.1 may start earlier.

**Specification References**:
- `[ref: SDD/Architecture Decisions; ADR-2, ADR-3, ADR-4, ADR-5]`
- `[ref: SDD/Constraints; CON-6]`
- `[ref: SDD/Internal API Changes; wire v5]`
- `[ref: SDD/Deployment View/Multi-Component Coordination]`

**Key Decisions**:
- ADR-3: one global step. Every producer emits `"5"` after this phase (`/inbox`, `/note`, `/review`, garden audit).
- CON-6: `hashi-instructions.schema.json` is replaced by a byte copy of Hashi's released schema, never hand-edited.
- ADR-4: `/review`'s `replace_section` gains the fingerprint; nothing else in `/review` changes.

**Dependencies**:
- Phase 1 (fingerprint). Hashi's v5 release (T3.2 – T3.4).

---

## Tasks

This phase moves the shared wire to version 5 and makes every check that reads the wire accept it.

- [x] **T3.1 Dry-run accepts modify actions** `[activity: backend-api]` `[parallel: true]`

  1. **Prime:** `tomo/scripts/instructions-dryrun.py` (`REQUIRED_FIELDS_BY_KIND` 24-36, `_edit_frontmatter_missing` 39-51, `describe` 54-99), `tests/test-instructions-dryrun.py` (94-192). `[ref: SDD/Directory Map; instructions-dryrun.py]`
  2. **Test:** per kind: `insert_under_marker` and `replace_section` exit 0 with a description `I01 <kind>: <target>#<anchor> (<placement|guard sha256:<12>>)`; a missing field is invalid; an anchor without `type`/`value` or a placement outside `inside|before|after` is invalid; with `schema_version` "5" a `replace_section` without `expected_section_sha256` is invalid, with "4" it is valid; no content is ever printed. Also register `replace_between_markers`, `edit_note_text`, `remove_up_link`, `resolve_dead_link` (sets `/review` and garden audit emit today).
  3. **Implement:** extend the table, add `_anchor_missing`, pass the doc version into the check, add `describe` branches; bump the version; update the script's WHY page. The four non-amend kinds are a deliberate scope addition (the dry-run is the wire check for every producer), logged in the spec README.
  4. **Validate:** RED by removing each table entry; ruff clean.
  5. **Success:** Tomo's own instruction-set check accepts amend sets `[ref: PRD/F4-AC2]`.

- [x] **T3.2 Schemas to v5** `[activity: backend-api]`

  1. **Prime:** Hashi's released `src/schema/instructions.schema.json`, `tomo/schemas/instructions.schema.json`, `tomo/schemas/hashi-instructions.schema.json`, `lib/wire_version.py`, `tests/test_tomo_schema_parity.py`, `tests/test_035_schema_identity.py`, `lib/wire_gate.py` / manifest rules. `[ref: SDD/ADR-3; CON-6]`
  2. **Test:** the mirror equals Hashi's released file byte for byte; producer `schema_version` const is `"5"`; `replace_section` without `expected_section_sha256` fails the producer schema; the parity and identity tests pass; every producer's emitted set validates (a sweep over the existing producer tests).
  3. **Implement:** copy `hashi-instructions.schema.json` byte for byte from Hashi's **0.35.0 release** (not from a working tree; Hashi wrote the text, `md_peer` description verbatim from Tomo). Give the producer schema the same top-level `if/then` (field on the `replace_section` `$def`, requirement conditional on `"5"`), not an entry in `replace_section.required`, so parity rule 2 holds; edit the producer schema (const, required field with pattern, same `md_peer` text); regenerate any wire manifest the gate requires; record the change in the schema WHY docs.
  4. **Validate:** full suite; RED by leaving the producer at `"4"`. Update the tests the bump breaks, by rule: version-pinned asserts move to `"5"`; v5 `replace_section` fixtures get a fingerprint; v3/v4 refusal tests stay meaningful (assert against the mirror's enum). Known candidates (enumerate by running the suite against the v5 schema first): `tests/test_review_instructions.py:725`, `test_note_actions.py:95`, `test_046_t6_1_wire_v4.py` (147-200), `test_031_t2_6_phase2_validation.py:109`, `test_edit_frontmatter_schema.py:189-190`, `test_027_t4_2_3_renderer_diff_rename.py:155`, `test_hashi_instructions_schema.py` (24 `replace_section` fixtures), `test_instruction_render_section_actions.py` (10), `tomo/schemas/shapes/instructions.shape.json:653`, `tests/fixtures/048-docs-shots/expected/instructions_json.json`.
  5. **Success:** the wire carries the fingerprint as a contract `[ref: PRD/F5-AC1, F5-AC2; SDD/ADR-3]`.

- [x] **T3.3 `/review` computes the fingerprint** `[activity: backend-api]`

  1. **Prime:** `lib/review_actions.py` (322-331), the `/review` tests that assert action dicts (`tests/test_review_instructions.py`, `tests/test_046_t6_4_unscoped_replace.py`). `[ref: SDD/ADR-4]`
  2. **Test:** every `/review` `replace_section` carries `expected_section_sha256` equal to `hashi_anchor.section_fingerprint` of the target text it read; a fingerprint of the wrong section is caught; no earlier action in a `/review` set lands inside the replaced span (or, if one can, the fingerprint is computed on the text after those actions); all other `/review` outputs are unchanged.
  3. **Implement:** add the field in `review_actions`; bump its version; note it in its WHY page.
  4. **Validate:** the two `/review` suites pass with only the new-field assertions added; RED by computing over the whole note.
  5. **Success:** every `replace_section` Tomo emits is guarded `[ref: SDD/ADR-4; PRD/F5-AC1, F5-AC2]`.

- [ ] **T3.4 Replace enabled in `/amend`** `[activity: backend-api]`

  1. **Prime:** `amend-instructions.py new` (availability read), `lib/amend_set.py`. `[ref: SDD/ADR-5]`
  2. **Test:** with the real v5 schema `new --kind replace` succeeds; the delivered replace set validates against both schemas and passes the dry-run; with a v4 schema fixture it still answers `replace-unavailable`.
  3. **Implement:** remove the Phase 2 test fixture dependency; no code path change if ADR-5 was implemented as written.
  4. **Validate:** full suite.
  5. **Success:** replacing is offered exactly when the shipped wire carries the fingerprint `[ref: PRD/F5-AC4, F4-AC2]`.

- [ ] **T3.5 Producer sweep for ambiguous heading anchors** `[activity: backend-api]`

  1. **Prime:** every Tomo producer of a heading-anchored `insert_under_marker` or `replace_section`: `lib/render_actions.py`, `tag-handler-resolve.py`, `lib/review_section_plan.py`, `lib/review_actions.py`. Hashi 0.34.4 fails these on duplicate heading text (`ambiguous anchor: heading '<text>' occurs N times`). `[ref: SDD/Known Technical Issues]`
  2. **Test:** per producer, a target note with the anchor heading twice: the producer refuses or reports it before emitting, instead of emitting a set Hashi now fails.
  3. **Implement:** route each producer's anchor through `hashi_anchor.locate` (or its existing mirror) and surface `duplicate` the way that producer reports a missing anchor; bump versions; WHY pages.
  4. **Validate:** RED by removing each check; full suite.
  5. **Success:** no Tomo producer emits an anchor Hashi resolves as ambiguous `[ref: SDD/Known Technical Issues]`.

- [ ] **T3.6 Phase Validation** `[activity: validate]`

  - Full suite in one invocation; ruff clean. `git grep '"schema_version": "4"'` in `tomo/scripts` finds no hard-coded producer version. The release note names Hashi 0.35.0 as the version users need first.
