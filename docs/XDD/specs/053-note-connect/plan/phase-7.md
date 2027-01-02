---
title: "Phase 7: Live walk of /note, PR 2 and close-out"
status: pending
version: "1.0"
phase: 7
---

# Phase 7: Live walk of /note, PR 2 and close-out

## Phase Context

**GATE**: Read all referenced files before starting this phase.

**Specification References**:
- `[ref: PRD/Success Metrics]`
- `[ref: SDD/Quality Requirements]`

**Key Decisions**:
- The owner starts every live run, on `tomo-instance` only.

**Dependencies**:
- Phase 6 complete; the owner's go.

---

## Tasks

This phase proves Feature 10 live and closes the spec.

- [ ] **T7.1 Live run of /note** `[activity: testing]`

  1. **Prime:** The walks of Phase 5. `[ref: PRD/Success Metrics; Business Impact]`
  2. **Test:** On the test vault:
     - Okonomiyaki created with `/note`, applied, listed in `Cooking (MOC)`.
     - Title changed after the proposals; draft kept and resumed; all proposals dropped; destination taken, so the move fails.
  3. **Implement:** Fix what the walk finds, each with a test that was red.
  4. **Validate:** Evidence in `live-walk.md`.
  5. **Success:** Both entry points end with the recipe in the MOC `[ref: PRD/F10-AC1 to F10-AC6]`.

- [ ] **T7.2 Close-out and PR 2** `[activity: validate]`

  Trace all 68 criteria to tests run in one pytest invocation; mutation sweep over the new modules in a `git archive` copy; write `close-out.md` with named gaps and the line in `docs/ai/memory/memory.md`; full suite and ruff green; open the pull request; close #300, comment on #301 after the owner's go. `[ref: SDD/Quality Requirements]`
