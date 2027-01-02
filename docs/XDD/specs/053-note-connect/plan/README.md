---
title: "/connect: give a note its parent, related notes, tags and a place in a MOC"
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
| specId | 053-note-connect |
| status | COMPLETE |
| totalTasks | 31 |
| parallelTasks | 7 |
| clarificationsRemaining | 0 |

### PhaseStatus

| Phase | Name | Tasks |
|-------|------|-------|
| 1 | The note: places, properties, tags | 5 |
| 2 | MOC, related notes and items | 6 |
| 3 | The command on a fake vault | 6 |
| 4 | Skill, command, side pane, documentation | 4 |
| 5 | Live walk of /connect and PR 1 | 3 |
| 6 | The same proposals in /note | 5 |
| 7 | Live walk of /note, PR 2 and close-out | 2 |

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
- `[ref: document/section]` - Links to specifications
- `[activity: type]` - Activity hint for specialist agent selection
- `[model: routine|hard|frontier]` - Overrides the spec's model tier (hard) for this task

---

## Context Priming

*GATE: Read all files in this section before starting any implementation.*

**Specification**:

- `docs/XDD/specs/053-note-connect/requirements.md` - Product Requirements (v1.0, 68 criteria)
- `docs/XDD/specs/053-note-connect/solution.md` - Solution Design (ADR-1 to ADR-11)
- `docs/XDD/specs/053-note-connect/README.md` - Decisions Log
- `docs/XDD/specs/051-note-amend/solution.md` - the lifecycle this design mirrors
- `docs/XDD/specs/052-v5-stale-write-guards/solution.md` - the expectations on the wire

**Key Design Decisions**:

- **ADR-2**: the model writes `picks.json` only; the script builds list, presets, old and new values and the set.
- **ADR-5**: the filled place wins; two filled places are reported, not changed.
- **ADR-6**: every item has its own basis and is checked alone.
- **ADR-8**: `/note` writes into the draft; only the MOC entry is an action.
- **ADR-11**: a set that may have landed is finished as built.

**Implementation Context**:

```bash
./venv/bin/python -m pytest -q -p no:cacheprovider tests/test_connect_items.py   # one file
./venv/bin/python -m pytest -q -p no:cacheprovider                               # full suite
./venv/bin/ruff check tomo/scripts tests
python3 tomo/scripts/instructions-dryrun.py <set.json>
scripts/update-tomo.sh --instance tomo-instance                                  # owner starts live work
```

---

## Implementation Phases

Each phase is defined in a separate file. Tasks follow red-green-refactor: **Prime** (understand context), **Test** (red), **Implement** (green), **Validate** (refactor + verify).

> **Tracking Principle**: Track logical units that produce verifiable outcomes. The TDD cycle is the method, not separate tracked items.

- [x] [Phase 1: The note: places, properties, tags](phase-1.md)
- [x] [Phase 2: MOC, related notes and items](phase-2.md)
- [x] [Phase 3: The command on a fake vault](phase-3.md)
- [ ] [Phase 4: Skill, command, side pane, documentation](phase-4.md)
- [ ] [Phase 5: Live walk of /connect and PR 1](phase-5.md)
- [ ] [Phase 6: The same proposals in /note](phase-6.md)
- [ ] [Phase 7: Live walk of /note, PR 2 and close-out](phase-7.md)

**Order:** the phases run one after the other. Within a phase, `[parallel: true]` tasks touch different files. PR 1 after Phase 5 holds `/connect`, PR 2 after Phase 7 holds `/note`.

### PRD criteria → tasks

| Criterion | Tasks |
|-----------|-------|
| F1-AC1 | T4.2, T5.1 |
| F1-AC2 | T4.2, T5.1 |
| F1-AC3 | T2.1, T3.2 |
| F1-AC4 | T2.1, T3.2 |
| F1-AC5 | T2.1, T3.2 |
| F1-AC6 | T2.1, T3.2 |
| F1-AC7 | T2.1, T3.2 |
| F1-AC8 | T2.1, T3.2 |
| F1-AC9 | T2.1, T3.2 |
| F2-AC1 | T2.4 |
| F2-AC2 | T2.4 |
| F2-AC3 | T2.4 |
| F2-AC4 | T2.4 |
| F2-AC5 | T1.3 |
| F2-AC6 | T2.2 |
| F2-AC7 | T1.1 |
| F2-AC8 | T4.2, T5.1 |
| F2-AC9 | T2.4 |
| F3-AC1 | T2.2 |
| F3-AC2 | T2.2 |
| F3-AC3 | T2.4 |
| F3-AC4 | T2.2 |
| F3-AC5 | T2.4 |
| F3-AC6 | T1.3 |
| F4-AC1 | T2.4 |
| F4-AC2 | T2.3 |
| F4-AC3 | T1.3 |
| F5-AC1 | T1.4 |
| F5-AC2 | T1.4 |
| F5-AC3 | T1.4 |
| F5-AC4 | T1.4 |
| F5-AC5 | T1.1 |
| F5-AC6 | T1.4 |
| F5-AC7 | T1.2, T3.1 |
| F6-AC1 | T1.3 |
| F6-AC2 | T1.3 |
| F6-AC3 | T1.3 |
| F6-AC4 | T1.3 |
| F6-AC5 | T1.2 |
| F7-AC1 | T3.1 |
| F7-AC2 | T4.1, T4.2, T5.1 |
| F7-AC3 | T2.4, T3.3 |
| F7-AC4 | T2.4, T3.3 |
| F7-AC5 | T2.4 |
| F7-AC6 | T4.2, T5.1 |
| F8-AC1 | T3.1 |
| F8-AC2 | T2.4, T3.4 |
| F8-AC3 | T2.4, T3.4 |
| F8-AC4 | T1.2, T3.5 |
| F8-AC5 | T2.2, T3.5 |
| F8-AC6 | T4.2, T5.1 |
| F8-AC7 | T3.4 |
| F8-AC8 | T3.1 |
| F8-AC9 | T3.5 |
| F9-AC1 | T2.5 |
| F9-AC2 | T3.4 |
| F9-AC3 | T2.5, T3.4 |
| F9-AC4 | T3.4 |
| F9-AC5 | T2.5, T3.4 |
| F10-AC1 | T6.2, T6.4, T7.1 |
| F10-AC2 | T6.1, T7.1 |
| F10-AC3 | T6.3, T7.1 |
| F10-AC4 | T6.2, T7.1 |
| F10-AC5 | T6.3, T6.4, T7.1 |
| F10-AC6 | T6.2, T7.1 |
| F11-AC1 | T4.3 |
| F11-AC2 | T4.3 |
| F11-AC3 | T4.3, T6.4 |

---

## Plan Verification

| Criterion | Status |
|-----------|--------|
| A developer can follow this plan without additional clarification | ✅ |
| Every task produces a verifiable deliverable | ✅ |
| All PRD acceptance criteria map to specific tasks | ✅ |
| All SDD components have implementation tasks | ✅ |
| Dependencies are explicit with no circular references | ✅ |
| Parallel opportunities are marked with `[parallel: true]` | ✅ |
| Each task has specification references `[ref: ...]` | ✅ |
| Project commands in Context Priming are accurate | ✅ |
| All phase files exist and are linked from this manifest as `[Phase N: Title](phase-N.md)` | ✅ |
