---
title: "Phase 5: Live walk of /connect and PR 1"
status: pending
version: "1.0"
phase: 5
---

# Phase 5: Live walk of /connect and PR 1

## Phase Context

**GATE**: Read all referenced files before starting this phase.

**Specification References**:
- `[ref: SDD/Implementation Gotchas; to confirm live]`
- `[ref: PRD/Success Metrics]`
- `[ref: SDD/Constraints; CON-8]`

**Key Decisions**:
- The owner starts every live run, on `tomo-instance` only.
- Manual Hashi rows use `walk.mjs run --hold`.

**Dependencies**:
- Phase 4 complete; the owner's go.

---

## Tasks

This phase proves the command with a real model, Kado and Hashi, and merges it.

- [ ] **T5.1 Walks** `[activity: testing]`

  1. **Prime:** `scripts/live-walk/walks/amend-*.json`, `tests/test_051_amend_walks.py`. `[ref: PRD/Success Metrics]`
  2. **Test:** Walk definitions are checked offline: graders turn red on a wrong transcript.
  3. **Implement:** Walks for: no parent, better parent (add and replace), one parent allowed, change round, no MOC fits, everything connected, waiting set, refusals, a German request on an English note and the reverse; `live-walk.md` with the rows Hashi needs by hand.
  4. **Validate:** Offline checks green.
  5. **Success:** Every model-owned criterion has a walk `[ref: PRD/F1-AC1, F1-AC2, F2-AC8, F7-AC2, F7-AC6, F8-AC6]`.

- [ ] **T5.2 Live run** `[activity: testing]`

  1. **Prime:** T5.1; `scripts/update-tomo.sh --instance tomo-instance`. `[ref: SDD/Risks and Technical Debt]`
  2. **Test:** On the test vault:
     - Okonomiyaki through `/connect`, applied in Hashi, listed in `Cooking (MOC)`.
     - Kado's frontmatter value equals what Hashi compares; text and property change to one note in one set.
     - A conflict by hand on `up::`: refused alone. A MOC section removed: the note's changes are applied.
  3. **Implement:** Fix what the walk finds, each with a test that was red.
  4. **Validate:** Transcripts, run log and cost recorded in `live-walk.md`.
  5. **Success:** 0 links, tags or texts lost; 0 refusals at unchanged places; at least half of the items approved unchanged `[ref: PRD/Success Metrics]`.

- [ ] **T5.3 PR 1** `[activity: validate]`

  Full suite and ruff green; criteria of Features 1–9 and 11 traced to tests in one run; push, open the pull request, arm auto-merge after the checks. The owner approves. `[ref: SDD/Deployment View]`
