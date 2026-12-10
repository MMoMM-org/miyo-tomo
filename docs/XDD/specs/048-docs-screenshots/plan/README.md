---
title: "Docs screenshots from a demo vault, taken on command"
status: approved
version: "1.1"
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

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| specId | string | Yes | Spec identifier (NNN-name format) |
| title | string | Yes | Feature title |
| status | enum: `DRAFT`, `IN_REVIEW`, `COMPLETE` | Yes | Document readiness |
| phases | PhaseStatus[] | Yes | Status of each implementation phase |
| totalTasks | number | Yes | Total tasks across all phases |
| parallelTasks | number | Yes | Tasks marked `[parallel: true]` |
| specReferences | number | Yes | Count of `[ref: ...]` specification links |
| clarificationsRemaining | number | Yes | Count of `[NEEDS CLARIFICATION]` markers |

### PhaseStatus

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| phase | number | Yes | Phase number |
| name | string | Yes | Phase name |
| status | enum: `COMPLETE`, `NEEDS_CLARIFICATION`, `IN_PROGRESS` | Yes | Current state |
| tasks | number | Yes | Task count in this phase |
| file | string | Yes | Path to phase file (phase-N.md) |
| detail | string | No | What needs clarification or what's in progress |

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

```markdown
# Single-line format
- Success: [Criterion] `[ref: PRD/AC-X.Y]`

# Multi-line format
- Success:
  - [ ] [Criterion 1] `[ref: PRD/AC-X.Y]`
  - [ ] [Criterion 2] `[ref: SDD/Section]`
```

---

## Context Priming

*GATE: Read all files in this section before starting any implementation.*

**Specification**:

- `docs/XDD/specs/048-docs-screenshots/requirements.md` - Product Requirements (v1.0.1, 28 criteria)
- `docs/XDD/specs/048-docs-screenshots/solution.md` - Solution Design (v1.0, ADR-1 to ADR-5)
- `/Volumes/Moon/Coding/MiYo/Hakobi/docs/live-testing.md` and `Hakobi/test/obsidian/*.ts`, `Hakobi/scripts/docs-screenshots.ts` - the harness being ported
- `tests/fixtures/034-t6-2-instructions-golden/record.py` - the offline Pass 2 chain (parser, then `instruction-render.main()` with `KadoClient` replaced)

**Key Design Decisions**:

- **ADR-1**: Harness in Node, zero dependencies (`.mjs`, Node ≥ 22 built-in `WebSocket`/`fetch`, `node --test`); builder and checks in Python.
- **ADR-2**: Feature folder `scripts/docs-shots/` (harness, `shots.json`, `demo/`, README), builder `scripts/lib/docs_demo.py`; checks in `tests/` (`test_docs_shots.py`, `docs_shots/*.test.mjs`, `fixtures/048-docs-shots/expected/`).
- **ADR-3**: The builder runs every renderer under a frozen clock (2026-03-09 09:30 UTC, TZ pinned, `TOMO_VERSION` unset); drift compares byte for byte, no masking.
- **ADR-4**: Hashi from the latest GitHub release, downloaded per run, no cache; network only in `shoot.mjs`.
- **ADR-5**: The builder has its own read-only Kado stand-in over the demo notes; it never imports test fixtures.

**Implementation Context**:

```bash
# Testing
./venv/bin/python -m pytest -q tests/test_docs_shots.py      # drift, privacy, registry, node --test wrapper
node --test "tests/docs_shots/*.test.mjs"                      # harness unit tests (the bare-folder form fails on Node 22)

# Quality
./venv/bin/ruff check scripts/lib/docs_demo.py tests/test_docs_shots.py
node --check scripts/docs-shots/shoot.mjs scripts/docs-shots/lib/*.mjs

# Builder
./venv/bin/python scripts/lib/docs_demo.py build --out "$TMPDIR/tomo-demo-check"
./venv/bin/python scripts/lib/docs_demo.py refresh

# Capture (macOS host, owner's go only)
node scripts/docs-shots/shoot.mjs [--only <name>,…] [--keep]

# Full validation
./venv/bin/python -m pytest -q        # whole suite; known unrelated failures: see memory/troubleshooting
```

---

## Implementation Phases

Each phase is defined in a separate file. Tasks follow red-green-refactor: **Prime** (understand context), **Test** (red), **Implement** (green), **Validate** (refactor + verify).

> **Tracking Principle**: Track logical units that produce verifiable outcomes. The TDD cycle is the method, not separate tracked items.

- [x] [Phase 1: Demo content and builder](phase-1.md)
- [x] [Phase 2: Harness core](phase-2.md)
- [x] [Phase 3: Capture and the Hashi picture](phase-3.md)
- [ ] [Phase 4: Docs, live run and close-out](phase-4.md)

Dependencies: Phase 1 → Phase 2 → Phase 3 → Phase 4, in sequence (Phase 2 extends Phase 1's drift test and both edit `tests/test_docs_shots.py`; the runner needs `build` and the manifest). Parallel work exists only inside a phase (T2.1–T2.3, T4.1–T4.2).

---

## Plan Verification

Before this plan is ready for implementation, verify:

| Criterion | Status |
|-----------|--------|
| A developer can follow this plan without additional clarification | ✅ |
| Every task produces a verifiable deliverable | ✅ |
| All PRD acceptance criteria map to specific tasks | ✅ (traceability table in phase-4.md) |
| All SDD components have implementation tasks | ✅ |
| Dependencies are explicit with no circular references | ✅ |
| Parallel opportunities are marked with `[parallel: true]` | ✅ |
| Each task has specification references `[ref: ...]` | ✅ |
| Project commands in Context Priming are accurate | ✅ |
| All phase files exist and are linked from this manifest as `[Phase N: Title](phase-N.md)` | ✅ |
