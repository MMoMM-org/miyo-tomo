---
title: "Kado conflicts recognised by their reason, and /review says what to do"
status: approved
version: "1.0"
---

# Implementation Plan

## Validation Checklist

### CRITICAL GATES (Must Pass)

- [x] All `[NEEDS CLARIFICATION: ...]` markers have been addressed
- [x] All specification file paths are correct and exist
- [x] Each phase follows TDD: Prime → Test → Implement → Validate
- [x] Every task has verifiable success criteria
- [x] A developer could follow this plan independently

### QUALITY CHECKS (Should Pass)

- [x] Context priming section is complete
- [x] All implementation phases are defined with linked phase files
- [x] Dependencies between phases are clear (no circular dependencies)
- [x] Parallel work is properly tagged with `[parallel: true]`
- [x] Activity hints provided for specialist selection `[activity: type]`
- [x] Every phase references relevant SDD sections
- [x] Every test references PRD acceptance criteria
- [x] Integration & E2E tests defined in final phase
- [x] Project commands match actual project setup

---

## Output Schema

### PLAN Status Report

| Field | Value |
|-------|-------|
| specId | 050-kado-conflict-reason |
| title | Kado conflicts recognised by their reason, and /review says what to do |
| status | COMPLETE |
| phases | 4 (see below) |
| totalTasks | 14 (10 deliverables + 4 phase validations) |
| parallelTasks | 4 (T2.1, T2.2, T2.3, T2.4) |
| specReferences | see phase files |
| clarificationsRemaining | 0 |

### PhaseStatus

| Phase | Name | Status | Tasks | File |
|-------|------|--------|-------|------|
| 1 | Client and shared cause reader | IN_PROGRESS | 3 | phase-1.md |
| 2 | Retry callers and the write script | IN_PROGRESS | 5 | phase-2.md |
| 3 | /review names the cause | IN_PROGRESS | 4 | phase-3.md |
| 4 | Docs and final validation | IN_PROGRESS | 2 | phase-4.md |

---

## Specification Compliance Guidelines

### How to Ensure Specification Adherence

1. **Before Each Phase**: Complete the Pre-Implementation Specification Gate
2. **During Implementation**: Reference specific SDD sections in each task
3. **After Each Task**: Run Specification Compliance checks
4. **Phase Completion**: Verify all specification requirements are met

### Deviation Protocol

When implementation requires changes from the specification:
1. Document the deviation with clear rationale
2. Obtain approval before proceeding
3. Update SDD when the deviation improves the design
4. Record all deviations in this plan for traceability

## Metadata Reference

- `[parallel: true]` - Tasks that can run concurrently
- `[component: component-name]` - For multi-component features
- `[ref: document/section; lines: 1, 2-3]` - Links to specifications, patterns, or interfaces and (if applicable) line(s)
- `[activity: type]` - Activity hint for specialist agent selection
- `[model: routine|hard|frontier]` - Overrides the spec's model tier for this task

### Success Criteria

**Validate** = Process verification ("did we follow TDD?")
**Success** = Outcome verification ("does it work correctly?")

---

## Context Priming

*GATE: Read all files in this section before starting any implementation.*

**Specification**:

- `docs/XDD/specs/050-kado-conflict-reason/requirements.md`: Product Requirements (v1.1, 22 criteria)
- `docs/XDD/specs/050-kado-conflict-reason/solution.md`: Solution Design (ADR-1 to ADR-5)
- `_inbox/from-kado/2026-12-10_kado-to-tomo_conflict-reason-shipped.md`: Kado's announcement

**Key Design Decisions**:

- **ADR-1:** `KadoConflictError(KadoToolError)` with `.code` / `.reason` is raised by `_parse_rpc_response` on a parsed `code == "CONFLICT"`, before the "not found" heuristic. `KadoConcurrencyError` is removed.
- **ADR-2:** `tomo/scripts/lib/kado_conflict.py` owns the closed set, `cause_of` and `retries`.
- **ADR-3:** `/review` stopped outputs carry `conflict`, one of `open-unsaved | changed-since-read | name-taken | guard-missing`. Deliver's `reason` becomes `conflict`.
- **ADR-5:** every test conflict comes from `tests/kado_conflict_payloads.py`, built through the real parser.

**Implementation Context**:

```bash
# Tests (host)
./venv/bin/python -m pytest tests -q --ignore=tests/ide_bridge
# Lint
./venv/bin/ruff check tomo/scripts scripts tests
# Node tests of the live-walk harness (run by pytest as test_live_walk_node_tests)
./venv/bin/python -m pytest tests -q -k live_walk
```

Rules that apply to every task:
- Write the WHY into `docs/tomo/<mirrored-path>.md` before changing the runtime file.
- Bump `# version:` on every changed file under `tomo/`.
- Edit skill files only via `tcs-helper:skill-author`.
- Prove each new behaviour test RED by reverting the fix.

---

## Implementation Phases

Each phase is defined in a separate file. Tasks follow red-green-refactor: **Prime** (understand context), **Test** (red), **Implement** (green), **Validate** (refactor + verify).

> **Tracking Principle**: Track logical units that produce verifiable outcomes. The TDD cycle is the method, not separate tracked items.

- [x] [Phase 1: Client and shared cause reader](phase-1.md)
- [x] [Phase 2: Retry callers and the write script](phase-2.md)
- [x] [Phase 3: /review names the cause](phase-3.md)
- [x] [Phase 4: Docs and final validation](phase-4.md)

---

## Plan Verification

| Criterion | Status |
|-----------|--------|
| A developer can follow this plan without additional clarification | ✅ |
| Every task produces a verifiable deliverable | ✅ |
| All PRD acceptance criteria map to specific tasks | ✅ (see trace below) |
| All SDD components have implementation tasks | ✅ |
| Dependencies are explicit with no circular references | ✅ |
| Parallel opportunities are marked with `[parallel: true]` | ✅ |
| Each task has specification references `[ref: ...]` | ✅ |
| Project commands in Context Priming are accurate | ✅ |
| All phase files exist and are linked from this manifest as `[Phase N: Title](phase-N.md)` | ✅ |

### PRD criterion → task

| Criterion | Task |
|---|---|
| F1-AC1 | T1.2 (reader), T4.2 (repo-wide check) |
| F1-AC2 | T1.2 |
| F1-AC3, F1-AC4 | T1.1 |
| F1-AC5 | T3.1 (`/review` outputs), T2.1 to T2.3 (stderr and walk errors) |
| F2-AC1, F2-AC2 | T2.1 |
| F2-AC3, F2-AC4 | T2.3 |
| F3-AC1, F3-AC2, F3-AC3 | T2.2 |
| F4-AC1, F4-AC6, F4-AC7 | T3.1 |
| F4-AC2 to F4-AC5 | T3.2 |
| F5-AC1, F5-AC2 | T4.1 |
| F5-AC3 | T2.2 |
