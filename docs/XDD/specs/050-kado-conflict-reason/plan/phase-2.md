---
title: "Phase 2: Retry callers and the write script"
status: completed
version: "1.0"
phase: 2
---

# Phase 2: Retry callers and the write script

## Phase Context

**GATE**: Read all referenced files before starting this phase.

**Specification References**:
- `[ref: SDD/Implementation Examples; traced table]`
- `[ref: SDD/Internal API Changes; state-promoter, kado-write-file, live_walk_kado exit codes and outputs]`
- `[ref: SDD/Implementation Boundaries; Must Preserve]`
- `[ref: SDD/Constraints; CON-2, CON-3]`

**Key Decisions**:
- The state-promoter exit codes 0/1/2 keep their meaning for the eval-gated `synthesis-conductor.md`, which is not touched.
- Retry only where `kado_conflict.retries(cause)` is true.

**Dependencies**:
- Phase 1. The four tasks touch disjoint files and can run in parallel. Parallel agents stage only their own files (explicit `git add`).

---

## Tasks

This phase makes every non-/review conflict site act on the cause, and fixes the state-flip crash.

- [x] **T2.1 state-promoter recovers by cause** `[activity: backend-api]` `[parallel: true]`

  1. **Prime:** `tomo/scripts/state-promoter.py` (95-211), `tests/test_state_promoter.py` (307, 337), `tomo/dot_claude/agents/synthesis-conductor.md:195-200` (read only), `tomo/dot_claude/skills/tomo-lifecycle-states/SKILL.md:40-50`. `[ref: SDD/traced table]`
  2. **Test:** with `conflict_error(...)` from the helper:
     - modified-mismatch or unknown, where the re-read shows the target state → no second write, exit 0.
     - modified-mismatch, then a second conflict → exit 2, stderr "persistent".
     - editor-unsaved, already-exists or modified-required → exactly one write, exit 1, stderr names the cause and no message text.
     - CLI-level tests through `_cli_flip` (none exist today).
  3. **Implement:**
     - Catch `KadoConflictError`, and retry only when `retries(cause_of(exc))`.
     - In `_cli_flip`, a conflict refused again gives exit 2, and a non-retried conflict gives exit 1 with `state-promoter: conflict (<cause>) on <path>`.
     - Create `docs/tomo/scripts/state-promoter.md` with the WHY (the old exception never fired), bump the version, and update the `tomo-lifecycle-states` SKILL.md retry sentence via skill-author if its wording changes.
  4. **Validate:** RED proof by reverting the catch. ruff clean.
  5. **Success:**
     - The state flip recovers from a stale read `[ref: PRD/F2-AC1]`.
     - No retry for the other causes `[ref: PRD/F2-AC2]`.
     - Output names only `[ref: PRD/F1-AC5]`.

- [x] **T2.2 kado-write-file conflict exit, and the agent guidance** `[activity: backend-api]` `[parallel: true]`

  1. **Prime:** `tomo/scripts/kado-write-file.py` (39-79, 185-205), `tests/test_kado_write_file.py` (216-270), `tomo/dot_claude/skills/kado-write-patterns/SKILL.md` (60-67, 77, 103, 178-200). `[ref: SDD/Internal API Changes; kado-write-file]`
  2. **Test:**
     - Each of the five causes, and a missing reason → exit 4. stderr contains `conflict (<cause>)` and no Kado message text.
     - A VALIDATION_ERROR "… mismatch …" → exit 1.
     - Replace the two invented-text tests with helper-built errors.
     - Exit 3 tests unchanged.
  3. **Implement:**
     - Replace `_is_concurrency_conflict` with `isinstance(exc, KadoConflictError)` and print the cause.
     - Update the docstring exit-code list.
     - Via `tcs-helper:skill-author`, update `kado-write-patterns/SKILL.md`: exits 0-4 with the action for 4 (re-read, then retry once only for a retried cause; otherwise report), and a frontmatter example catching `KadoConflictError` and branching on `cause_of`. Bump its version.
     - Write the WHY first: create `docs/tomo/scripts/kado-write-file.md`, and update `docs/tomo/dot_claude/skills/kado-write-patterns.md`.
  4. **Validate:** RED proof by reverting the isinstance check. ruff clean.
  5. **Success:**
     - Conflict exit 4 with the cause `[ref: PRD/F3-AC1]`.
     - Other failures exit 1, and 3 unchanged `[ref: PRD/F3-AC2]`.
     - Guidance lists every exit `[ref: PRD/F3-AC3]`.
     - The example uses the cause `[ref: PRD/F5-AC3]`.

- [x] **T2.3 Live-walk harness stops on causes a retry cannot fix** `[activity: backend-api]` `[parallel: true]`

  1. **Prime:** `scripts/lib/live_walk_kado.py` (89-171 FakeKado, 246-257 `_delete_note`, 342-366 `_update`), and `tests/test_live_walk_kado.py` (291-560). `[ref: SDD/traced table]`
  2. **Test:**
     - The FakeKado emits Kado's real body (shared with `tests/kado_conflict_payloads.py`; no second copy of the messages).
     - `_update` and `_delete_note` retry on modified-mismatch, heading-moved and unknown, with at most 3 attempts.
     - On editor-unsaved, already-exists and modified-required they stop after the first refusal, with 0 further reads and `conflict_retries == 0`.
     - `error` carries `cause`, never the message.
     - Existing tests adapted, not deleted.
  3. **Implement:**
     - Retry only when `retries(cause_of(exc))`.
     - Add `cause` to the conflict error dict.
     - Update `scripts/live-walk/README.md` if it describes the retry.
  4. **Validate:**
     - RED proof by reverting the `retries` check.
     - `test_live_walk_node_tests` still green.
     - ruff clean.
  5. **Success:**
     - Retried causes keep the retry `[ref: PRD/F2-AC3]`.
     - The other causes stop at once `[ref: PRD/F2-AC4]`.

- [x] **T2.4 strip-tomo-frontmatter moves to the typed conflict** `[activity: backend-api]` `[parallel: true]`

  1. **Prime:** `scripts/strip-tomo-frontmatter.py` (40-60, 155-190) and its tests, if any (`rg -l strip-tomo-frontmatter tests`). `[ref: SDD/Components; responsibility matrix, last row]`
  2. **Test:**
     - modified-mismatch → re-read and one retry, as today's intent.
     - editor-unsaved / already-exists / modified-required → no retry, reported as an error naming the cause.
     - Uses the helper.
  3. **Implement:** catch `KadoConflictError` and retry only when `retries(cause_of(exc))`.
  4. **Validate:** RED proof. ruff clean.
  5. **Success:** no `KadoConcurrencyError` use left in `scripts/` `[ref: SDD/ADR-1]`.

- [x] **T2.5 Phase Validation** `[activity: validate]`

  Full suite and ruff. `rg -n "KadoConcurrencyError" tomo/scripts scripts` lists only `kado_client.py` and `review_kado_conflict.py`, which go in T3.3. Commit.
