---
title: "/amend: change a filed note through Hashi, with the user's approval"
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
| specId | 051-note-amend |
| title | /amend: change a filed note through Hashi, with the user's approval |
| status | COMPLETE |
| phases | 5 (see below) |
| totalTasks | 22 (17 deliverables + 5 phase validations) |
| parallelTasks | 5 |
| clarificationsRemaining | 0 |

| Phase | Name | Tasks | File |
|-------|------|-------|------|
| 1 | Pure core: Hashi mirror, stage state, set builder | 4 | phase-1.md |
| 2 | The amend CLI on a fake vault | 4 | phase-2.md |
| 3 | Wire v5, dry-run, /review fingerprint, producer sweep (Hashi 0.35.0 released) | 6 | phase-3.md |
| 4 | Runtime: skill, command, view mod, docs | 5 | phase-4.md |
| 5 | Integration, live walk and close-out | 3 | phase-5.md |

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

- `docs/XDD/specs/051-note-amend/requirements.md` - Product Requirements (v1.2, 40 criteria)
- `docs/XDD/specs/051-note-amend/solution.md` - Solution Design (ADR-1 to ADR-8)
- `docs/XDD/specs/051-note-amend/README.md` - Decisions Log (owner decisions, research synthesis)
- `docs/XDD/specs/044-note-from-template/solution.md` - the /note lifecycle this design mirrors
- `_outbox/for-hashi/2026-12-21_tomo-to-hashi_amend-v5-section-fingerprint-contract.md` - the v5 contract Phase 3 implements

**Key Design Decisions**:

- **ADR-1**: script-owned lifecycle (`amend-instructions.py`, stage `tomo-tmp/amend/<stem>/`) with a pure Hashi-mirror module; the model writes only `draft.md`; no full note copy at rest.
- **ADR-2**: `expected_section_sha256` = SHA-256 hex of the section lines split on `"\n"` (never `splitlines()`), one trailing `"\r"` dropped per line, exact bytes; three shared vectors.
- **ADR-3**: every Tomo set moves to `schema_version` "5" in one step, after Hashi releases a version that accepts "5". Spec 051 merges only then.
- **ADR-4/5**: the fingerprint is required on every `replace_section` (also `/review`); replace availability is read from Tomo's own schema.
- **ADR-6/7**: `<%` refused; sections holding a `/review` marker refused.

**Implementation Context**:

```bash
# Testing (host, repo venv)
./venv/bin/python -m pytest -q -p no:cacheprovider                 # full suite
./venv/bin/python -m pytest -q tests/test_hashi_anchor.py          # one file

# Quality
./venv/bin/ruff check tomo/scripts tests

# Mod (tomo-note-view)
./venv/bin/python -m pytest -q -p no:cacheprovider tests/test_tomo_note_view_mod.py  # wraps claude plugin test

# Wire check of a set
python3 tomo/scripts/instructions-dryrun.py <set.json>

# Test instance sync (owner starts live work)
scripts/update-tomo.sh --instance tomo-instance
```

---

## Implementation Phases

Each phase is defined in a separate file. Tasks follow red-green-refactor: **Prime** (understand context), **Test** (red), **Implement** (green), **Validate** (refactor + verify).

> **Tracking Principle**: Track logical units that produce verifiable outcomes. The TDD cycle is the method, not separate tracked items.

- [x] [Phase 1: Pure core: Hashi mirror, stage state, set builder](phase-1.md)
- [x] [Phase 2: The amend CLI on a fake vault](phase-2.md)
- [x] [Phase 3: Wire v5, dry-run and review fingerprint](phase-3.md)
- [ ] [Phase 4: Runtime: skill, command, view mod, docs](phase-4.md)
- [ ] [Phase 5: Integration, live walk and close-out](phase-5.md)

**Dependency order:** Phase 1 → Phase 2 → Phase 4. Phase 3 needs Phase 1; its Hashi gate is met (0.35.0, 2026-12-22). Phase 5 needs Phases 2–4 and Hashi ≥ 0.35.0 in the test vault. **Merge condition:** Kokoro's record of the v5 contract (ADR number in `_inbox/from-kokoro/`).

### PRD criteria → tasks

| PRD criteria | Tasks |
|--------------|-------|
| F1-AC1, F1-AC2, F1-AC3 | T4.2 (prose pins), T5.2 (live, AC2) |
| F1-AC4 | T2.1 |
| F2-AC1, F2-AC2, F2-AC6 | T2.1 |
| F2-AC3, F2-AC4, F2-AC5 | T1.1, T2.1 |
| F3-AC1, F3-AC4, F3-AC5, F3-AC9 | T4.2 (prose pins), T4.3 (AC4), T5.2 (live rows) |
| F3-AC2, F3-AC3 | T1.3 (view), T4.3 |
| F3-AC6, F3-AC7, F3-AC8 | T1.1 (findings), T2.2 (stage) |
| F4-AC1, F4-AC3 | T1.3, T5.1 |
| F4-AC2 | T3.1, T3.4, T5.1 |
| F4-AC4, F4-AC5, F4-AC6 | T2.2 |
| F4-AC7 | T4.2 |
| F4-AC8 | T2.3 |
| F5-AC1, F5-AC2 | T1.1 (fingerprint), T3.2, T5.2 (live); consumer-owned apply (Hashi 0.35.0 tests) |
| F5-AC3 | T1.3 |
| F5-AC4 | T2.1, T3.4 |
| F5-AC5 | T4.4 (docs pin), Hashi's version check (consumer-owned) |
| F6-AC1 – F6-AC6 | T2.2 (T1.2 for AC2) |
| F7-AC1, F7-AC2 | T4.4 |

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
