---
title: "Applying a set never overwrites what the user changed since"
status: pending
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
| specId | 052-v5-stale-write-guards |
| title | Applying a set never overwrites what the user changed since |
| status | COMPLETE |
| phases | 5 (see below) |
| totalTasks | 26 |
| parallelTasks | 14 |
| clarificationsRemaining | 0 |

| Phase | Name | Tasks | File |
|-------|------|-------|------|
| 1 | Pure core: canonical texts, locators, dependencies, state | 6 | phase-1.md |
| 2 | Reading, withdrawal and the /review question | 6 | phase-2.md |
| 3 | The extended wire (needs the Hashi release) | 7 | phase-3.md |
| 4 | What the user sees: current values and documentation | 4 | phase-4.md |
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

- `docs/XDD/specs/052-v5-stale-write-guards/requirements.md` - Product Requirements (v1.1, 45 criteria)
- `docs/XDD/specs/052-v5-stale-write-guards/solution.md` - Solution Design (v1.1, ADR-1 to ADR-9)
- `docs/XDD/specs/052-v5-stale-write-guards/README.md` - Decisions Log
- `_outbox/for-hashi/2026-12-27_tomo-to-hashi_spec-052-v5-stale-write-guards.md` - the contract, and Hashi's reply in `_inbox/from-hashi/`

**Key Design Decisions**:

- **ADR-1**: each guarded action states what Tomo read; Hashi compares while writing.
- **ADR-2/8**: the state of an inbox source is what the analysis read, or what a filed note carries verbatim. Not sure means no deletion.
- **ADR-4**: one MOC entry action per note; actions depend on the move they need.
- **ADR-7**: a missing relationship line is written only where the place is certain.
- **ADR-9**: `/review` asks before it replaces a block the user edited.
- No eval-gated file changes (CON-2).

**Implementation Context**:

```bash
# Testing (host, repo venv); split long runs by file groups and run the parts at the same time
./venv/bin/python -m pytest -q -p no:cacheprovider -m "not perf and not integration and not voice_model"
./venv/bin/python -m pytest -q tests/<file>.py

# Quality
./venv/bin/ruff check .

# Wire check of a set
./venv/bin/python tomo/scripts/instructions-dryrun.py <set.json>

# Live walk, only after the owner's go
node scripts/live-walk/walk.mjs run <walk> --hold
```

---

## Implementation Phases

Each phase is defined in a separate file. Tasks follow red-green-refactor: **Prime** (understand context), **Test** (red), **Implement** (green), **Validate** (refactor + verify).

> **Tracking Principle**: Track logical units that produce verifiable outcomes. The TDD cycle is the method, not separate tracked items.

- [x] [Phase 1: Pure core: canonical texts, locators, dependencies, state](phase-1.md)
- [x] [Phase 2: Reading, withdrawal and the /review question](phase-2.md)
- [ ] [Phase 3: The extended wire (needs the Hashi release)](phase-3.md)
- [ ] [Phase 4: What the user sees: current values and documentation](phase-4.md)
- [ ] [Phase 5: Integration, live walk and close-out](phase-5.md)

**Dependency order:** Phase 1 → Phase 2 → Phase 3 → Phase 5. T4.1 needs only phase 1 until its wire field, the rest of phase 4 needs phase 3. **Phases 1 and 2 do not wait for Hashi. Phase 3 does.** **Merge condition:** Hashi's release and Kokoro's record.

**Same files:** T2.3 and T3.4 both change `render_source_actions.py`; T2.5 and T3.4 both change `review_section_plan.py`. They are in different phases on purpose. In phase 3, only T3.2 and T3.5 share a file (`render_moc_actions.py`): commit T3.2 first there.

### PRD criteria → tasks

| PRD criteria | Tasks |
|--------------|-------|
| F1-AC1, F1-AC2, F1-AC3 | T1.3, T3.2; Hashi; T5.2 |
| F1-AC4 | T1.3, T2.4, T3.2 |
| F1-AC5 | T1.3, T3.2 |
| F2-AC1, F2-AC3, F2-AC4 | T1.2, T4.1; Hashi's editor for AC1 |
| F2-AC2 | T3.3, T4.1 |
| F2-AC5, F2-AC6, F2-AC7 | T1.2, T3.3; Hashi; T5.2 |
| F2-AC8 | T2.4, T3.3 |
| F3-AC1, F3-AC2 | T1.1, T3.4; Hashi |
| F3-AC3, F3-AC4 | T1.5, T2.5; T5.2 |
| F4-AC1 – F4-AC4 | T1.1, T3.4; Hashi; T5.2 |
| F4-AC5 | T2.1, T2.2, T2.3 |
| F4-AC6 | T2.3 |
| F4-AC7 | T1.5, T2.3 |
| F5-AC1 | T5.1; Hashi; T5.2 |
| F5-AC2 | T1.4, T2.3; Hashi |
| F5-AC3 | T1.4, T3.5; Hashi |
| F5-AC4, F5-AC5 | T3.5; Hashi; T5.2 |
| F5-AC6 | Hashi; T5.2 |
| F6-AC1 – F6-AC6 | Hashi; T5.2 |
| F6-AC7 | T5.1; Hashi |
| F7-AC1 | T3.1, T3.6 |
| F7-AC2, F7-AC3, F7-AC4 | T3.1; Hashi |
| F7-AC5 | T4.3 |
| F8-AC1, F8-AC2, F8-AC3 | T4.2 |

"Hashi" means its own tests prove the criterion; T5.3 names them.

### SDD components → tasks

| Component | Tasks |
|-----------|-------|
| `guard_text` | T1.1 |
| `tracker_values` | T1.2 |
| `relationship_lines` | T1.3 |
| `action_dependencies`, `left_out` | T1.4 |
| `source_baselines`, `review_block_log` | T1.5 |
| `shared-ctx-builder` | T2.1 |
| `suggestion-parser` | T2.2 |
| `render_source_actions`, `render_io` | T2.3 |
| `render_withhold`, `instructions_diff_*` | T2.4 |
| `review_section_plan`, `review_actions`, periodic-review skill | T2.5, T3.4 |
| schemas, `instructions-dryrun` | T3.1 |
| `render_up_preservation`, `render_garden_actions` | T3.2 |
| `render_inbox_actions` | T3.3 |
| `note-instructions`, `note_actions`, `note_meta` | T3.4 |
| `render_resolve`, `render_moc_actions`, `render_md` | T3.5 |
| `suggestions-reducer`, `daily_updates_doc` | T4.1 |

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
