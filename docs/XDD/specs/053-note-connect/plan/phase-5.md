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

- [ ] **T5.0 The walk runner knows `/connect`** `[activity: testing]` `[ref: SDD/Project Commands]`

  1. **Prime:** `scripts/live-walk/lib/definition.mjs` (kinds, seeds, set check), its Node tests, the `amend` kind, the golden copy's fixtures.
  2. **Test:** Node tests, run through `test_live_walk_node_tests`:
     - Kind `connect` takes a `setup`, has no subagent canary, and checks the delivered set as `amend` does.
     - Inbox seeds are allowed for this kind, `.json` too, and are left out of the set check.
     - A definition the other kinds accept or refuse today gives the same result as before.
  3. **Implement:** The kind; setups for a configuration with several parents and with one; seeds for Okonomiyaki, `Cooking (MOC)`, `Food (MOC)` and their neighbours, and a MOC list in the setup that names them. Without that list every run ends in `no-moc-list`.
  4. **Validate:** Node tests pass; RED proven by reverting each rule; ruff clean.
  5. **Success:** A `connect` walk can be written for every row of T5.1 `[ref: PRD/Success Metrics]`.

- [ ] **T5.1 Walks** `[activity: testing]`

  1. **Prime:** `scripts/live-walk/walks/amend-*.json`, `tests/test_051_amend_walks.py`. `[ref: PRD/Success Metrics]`
  2. **Test:** Walk definitions are checked offline: graders turn red on a wrong transcript.
  3. **Implement:** Walks for: no parent, better parent (add and replace), one parent allowed, change round, no MOC fits, everything connected, waiting set, refusals, a German request on an English note and the reverse, a request that is only a name; several or partial names, another MOC by the user, a heading asked for, an unknown tag value, resume and drop, Abort. A branch without a walk is named in `live-walk.md` as resting on a pin; `live-walk.md` with the rows Hashi needs by hand.
  4. **Validate:** Offline checks green.
  5. **Success:** Every model-owned criterion has a walk `[ref: PRD/F1-AC1, F1-AC2, F2-AC8, F7-AC2, F7-AC6, F8-AC6]`.

- [ ] **T5.2 Live run** `[activity: testing]`

  1. **Prime:** T5.1; `scripts/update-tomo.sh --instance tomo-instance`. `[ref: SDD/Risks and Technical Debt]`
  2. **Test:** Walks and `--hold` build their own instance and vault copy; rows by hand run there, never in the owner's vault. `tomo-instance` is updated first. Each row records the versions of Hashi and Kado (golden copy: 0.36.3 and 1.6.1; the design was checked against Hashi 0.37.1):
     - Okonomiyaki through `/connect`, applied in Hashi, listed in `Cooking (MOC)`.
     - Kado's frontmatter value equals what Hashi compares; text and property change to one note in one set.
     - By hand, since walks forbid AskUserQuestion: the approval dialog has three options with the whole list in each, the pane "Connect list" opens beside it, a German request is answered in German `[ref: PRD/F7-AC2, F7-AC6]`.
     - `/amend` changed too (reply language, rename after a taken name): `amend-german` and one English amend walk run again.
     - Kado answers the link graph for the key of the walk.
     - A conflict by hand on `up::`: refused alone. A MOC section removed: the note's changes are applied.
  3. **Implement:** Fix what the walk finds, each with a test that was red.
  4. **Validate:** Transcripts, run log and cost recorded in `live-walk.md`.
  5. **Success:** 0 links, tags or texts lost; 0 refusals at unchanged places; at least half of the items approved unchanged `[ref: PRD/Success Metrics]`.

- [ ] **T5.3 PR 1** `[activity: validate]`

  Full suite and ruff green; criteria of Features 1–9 and 11 traced to tests in one run, the table in `close-out.md` of this spec (part 1); push, open the pull request, arm auto-merge after the checks. The owner approves. The pull request says "Part of #300" without a closing keyword: `/note` comes with PR 2. `[ref: SDD/Deployment View]`
