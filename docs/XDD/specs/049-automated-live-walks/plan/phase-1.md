---
title: "Phase 1: Shared foundations"
status: completed
version: "1.0"
phase: 1
---

# Phase 1: Shared foundations

## Phase Context

**GATE**: Read all referenced files before starting this phase.

**Specification References**:
- `[ref: SDD/Architecture Decisions; ADR-1, ADR-3]`
- `[ref: SDD/Building Block View/Components]`
- `[ref: SDD/Runtime View/Complex Logic]`: the removal guard
- `[ref: SDD/Interface Specifications/Application Data Models]`: walk definition, grader file

**Key Decisions**:
- ADR-3: one grader evaluator for evals and walks. The move must not change any eval test's result.
- ADR-1: docs-shots' guard is parametrised, not copied. Its defaults keep docs-shots byte-for-byte in behaviour.

**Dependencies**:
- None. T1.1, T1.2 and T1.3 touch disjoint files and can run in parallel.

---

## Tasks

This phase builds the three pieces both sides of the harness rest on: the shared grader evaluator, the generalised deletion guard and the walk-definition validator.

- [x] **T1.1 Shared grader evaluator** `[activity: backend-api]` `[parallel: true]`

  1. **Prime:** read `tests/grader_patterns.py` and its four importers (`test_043_grader_patterns.py`, `test_note_eval_case.py`, `test_eval_review_no_stage_read.py`, `test_eval_conductor_cases.py`). Read `tests/eval_kit.py` for `EVALS` and `REPO`. `[ref: SDD/ADR-3]` `[ref: SDD/Interface Specifications/Application Data Models; Grader file]`
  2. **Test:** write these tests first:
     - The existing grader tests pass unchanged through the re-export.
     - `turn: <n>` scopes a grader to `turns/turn-<n>.jsonl`.
     - Without `turn:`, `not_contains` passes only if every turn passes, and `contains` passes if any turn matches.
     - The canary fails on a trace with no event that has `parent_tool_use_id` set, and passes on the spike's turn-2 trace.
     - `last_message` is the last assistant text event, not the `result` text.

     Copy the spike traces (turn-1, turn-2) into `tests/fixtures/049-live-walks/` as fixtures.
  3. **Implement:**
     - Move the module to `scripts/lib/grader_eval.py`, replacing its `eval_kit` import with a repo-root lookup.
     - Leave `tests/grader_patterns.py` as a re-export shim.
     - Add `grade_walk(turn_files, grader_dir)` with turn scoping and the canary.
  4. **Validate:**
     - The full suite is green. In particular, the result counts of the four importing files are identical before and after the move.
     - ruff is clean.
  5. **Success:**
     - Walk graders give the same result as the offline grader `[ref: PRD/F6-AC1]`.
     - Turn scoping works `[ref: PRD/F6-AC2]`.
     - The canary works `[ref: PRD/F6-AC3]`.

- [x] **T1.2 Parametrised deletion guard** `[activity: backend-api]` `[parallel: true]`

  1. **Prime:** read `scripts/docs-shots/lib/session.mjs` (`ROOT_PREFIX`, `VAULT`, `assertRemovable`, `removableDirs`, `realTmpBase`), `launch.mjs:58-140` and `emergency.mjs`. Read the docs-shots tests in `tests/docs_shots/session.test.mjs`. `[ref: SDD/Runtime View/Complex Logic]` `[ref: SDD/Implementation Boundaries; Can Modify]`
  2. **Test:**
     - The docs-shots defaults behave exactly as today: the existing `tests/docs_shots/*.test.mjs` stay green with no change.
     - With prefix `tomo-live-walk-<runid>` and children `{vault, profile, instance-root, home}`, removal of these is refused: `$HOME`, the repo root, the golden folder, a path that walks out with `..`, and a symlinked child that points outside the root.
     - Removal of the root and of each listed child is allowed.
     - The check happens at registration with the emergency cleanup.
  3. **Implement:**
     - Turn the root prefix, vault name and removable-children list into options with the docs-shots defaults.
     - Export `realTmpBase`.
     - `withObsidian` takes the session options through.
  4. **Validate:**
     - `node --test tests/docs_shots/*.test.mjs` and the new guard tests are green.
     - `tests/test_docs_shots.py::test_harness_unit_tests` is green.
  5. **Success:**
     - Every RED proof of the removal guard fails when the guard is removed `[ref: PRD/F8-AC1]` `[ref: PRD/F10-AC2]`.
     - docs-shots is unchanged `[ref: SDD/Implementation Boundaries; Must Preserve]`.

- [x] **T1.3 Walk definition loader** `[activity: domain-modeling]` `[parallel: true]`

  1. **Prime:** `[ref: SDD/Interface Specifications/Application Data Models; Walk definition]` `[ref: PRD/Feature 4; Detailed Feature Specifications]`
  2. **Test:** `tests/live_walk/definition.test.mjs`:
     - A valid walk loads with its period, seeds, steps, end and limits.
     - These are refused, each with a named reason:
       - an unknown step kind;
       - `answer` without `expect`;
       - `answer` with both `option` and `free`;
       - a vault action path outside `100 Inbox`;
       - `tick.items < 1`;
       - a seed date outside `period`;
       - a missing `end`;
       - missing or non-positive limits;
       - a regex that does not compile.
  3. **Implement:** `scripts/live-walk/lib/definition.mjs`, exporting `loadWalk(path) → Walk | throws WalkError`.
  4. **Validate:** the node tests are green, and the file carries a version header.
  5. **Success:**
     - Definitions state period, seeds, steps, end and limits `[ref: PRD/F4-AC1]`.
     - Invalid definitions are refused before anything starts `[ref: PRD/F4-AC8]`.

- [x] **T1.4 Phase validation** `[activity: validate]`

  - Run `node --test tests/docs_shots/*.test.mjs tests/live_walk/*.test.mjs` and `./venv/bin/python -m pytest tests/`, and confirm that ruff is clean.
  - Confirm that no file under `tomo/` changed and that `begin-tomo.sh.template` is unchanged.
