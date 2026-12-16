---
title: "Automated live walks"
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

## Specification Compliance Guidelines

### How to Ensure Specification Adherence

1. **Before each phase:** read the phase's Specification References.
2. **During implementation:** every task cites the SDD section it builds.
3. **After each task:** its Success lines are checked against the cited PRD criteria.
4. **Phase completion:** the phase validation task runs the phase's tests and the full suite.

### Deviation Protocol

When implementation requires changes from the specification:

1. Document the deviation with clear rationale.
2. Obtain the owner's approval before proceeding.
3. Update the SDD when the deviation improves the design.
4. Record all deviations in this plan for traceability.

## Metadata Reference

- `[parallel: true]`: tasks that can run concurrently.
- `[component: component-name]`: for multi-component features.
- `[ref: document/section]`: a link to the specification.
- `[activity: type]`: an activity hint for selecting a specialist agent.
- `[model: routine|hard|frontier]`: overrides the spec's model tier (`hard`) for this task.

---

## Context Priming

*GATE: Read all files in this section before starting any implementation.*

**Specification**:

- `docs/XDD/specs/049-automated-live-walks/requirements.md`: Product Requirements (55 criteria, F1 to F12)
- `docs/XDD/specs/049-automated-live-walks/solution.md`: Solution Design (9 components, ADR-1 to ADR-4)
- `docs/XDD/ideas/2026-12-15-automated-live-walks.md`: the approved design and the Phase 0 spike results
- `scripts/docs-shots/README.md` and `scripts/docs-shots/lib/*.mjs`: the harness pattern being reused
- `scripts/CLAUDE.md`: the blast-radius rules for `scripts/`
- `evals/README.md` and `tests/grader_patterns.py`: grader format and semantics

**Key Design Decisions**:

- **ADR-1:** Node orchestrator (`scripts/live-walk/`) and one Python helper (`scripts/lib/live_walk.py`). The docs-shots `session.mjs` gains a prefix parameter rather than being copied.
- **ADR-2:** The driver builds its own `docker run` arguments, and a parity test pins them to `begin-tomo.sh.template`. The launcher is never changed or called.
- **ADR-3:** `tests/grader_patterns.py` moves to `scripts/lib/grader_eval.py`, which evals and walks both use. The old module becomes a re-export.
- **ADR-4:** The golden copy and the token reference live under `~/.tomo/live-walk/` (0700). Per-run temp roots go under `realpath($TMPDIR)/tomo-live-walk-<runid>`, and results under `tomo-tmp/live-walks/`.
- **Login:** a `claude setup-token` token is read with `op read` and passed as `CLAUDE_CODE_OAUTH_TOKEN` by name only. The throwaway home holds no `.credentials.json`.

**Implementation Context**:

```bash
# Testing
./venv/bin/python -m pytest tests/                       # full suite (includes the node harness tests via pytest)
./venv/bin/python -m pytest tests/test_live_walk.py      # live-walk Python helper + node tests
node --test tests/live_walk/*.test.mjs                              # live-walk node tests directly
node --test tests/docs_shots/*.test.mjs                             # docs-shots harness tests (must stay green)

# Quality
./venv/bin/ruff check scripts/lib/live_walk.py scripts/lib/grader_eval.py tests/

# Real runs (owner only, host terminal, unsandboxed)
node scripts/live-walk/walk.mjs snapshot
node scripts/live-walk/walk.mjs run review-weekly-cold
```

---

## Implementation Phases

Each phase is defined in a separate file. Tasks follow red-green-refactor: **Prime** (understand context), **Test** (red), **Implement** (green), **Validate** (refactor + verify).

> **Tracking Principle**: Track logical units that produce verifiable outcomes. The TDD cycle is the method, not separate tracked items.

- [x] [Phase 1: Shared foundations](phase-1.md)
- [x] [Phase 2: Python helper](phase-2.md)
- [x] [Phase 3: Node orchestrator](phase-3.md)
- [x] [Phase 4: First walk, docs and live validation](phase-4.md)

Dependencies:

- Phase 1 has no prerequisites, and its three deliverables are independent of each other.
- Phase 2 needs T1.1 (the grader evaluator) for `grade`.
- Phase 3 needs Phase 1 (guard, definition) and Phase 2 (the helper's subcommands).
- Phase 4 needs all of them.

---

## Plan Verification

| Criterion | Status |
|-----------|--------|
| A developer can follow this plan without additional clarification | ✅ |
| Every task produces a verifiable deliverable | ✅ |
| All PRD acceptance criteria map to specific tasks | ✅ (see the traceability table in phase-4.md) |
| All SDD components have implementation tasks | ✅ |
| Dependencies are explicit with no circular references | ✅ |
| Parallel opportunities are marked with `[parallel: true]` | ✅ |
| Each task has specification references `[ref: ...]` | ✅ |
| Project commands in Context Priming are accurate | ✅ |
| All phase files exist and are linked from this manifest as `[Phase N: Title](phase-N.md)` | ✅ |
