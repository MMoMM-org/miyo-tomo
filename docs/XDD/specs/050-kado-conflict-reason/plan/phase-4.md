---
title: "Phase 4: Docs and final validation"
status: completed
version: "1.0"
phase: 4
---

# Phase 4: Docs and final validation

## Phase Context

**GATE**: Read all referenced files before starting this phase.

**Specification References**:
- `[ref: PRD/Feature 5]`
- `[ref: PRD/Won't Have]`
- `[ref: SDD/Quality Requirements]`
- `[ref: SDD/Acceptance Criteria]`

**Key Decisions**:
- ADR-4: no version warning. The docs state Kado ≥ 1.5.0.
- The Won't Have items become backlog entries, not silent gaps.

**Dependencies**:
- Phase 3.

---

## Tasks

This phase tells users what Tomo needs and what each conflict means, and proves the whole spec end to end.

- [x] **T4.1 User docs and backlog** `[activity: docs-prose]`

  1. **Prime:** `README.md` (requirements and platform), `docs/troubleshooting.md` (banner, line 3), `docs/vault-compatibility.md` (55-64), `docs/workflows/review.md` (125), `docs/XDD/backlog.md`. `[ref: PRD/F5-AC1, F5-AC2]`
  2. **Test:** a reader test against the PRD:
     - the minimum Kado 1.5.0 with its reason is findable from README;
     - each of the five causes has a user action, including the two-second wait;
     - no page quotes Kado's message text.
  3. **Implement:**
     - Add the requirement line and a "Blocked writes (Kado conflicts)" section in troubleshooting, linked from vault-compatibility and `workflows/review.md`.
     - Add backlog entries:
       - cause-specific messages for `/note`, `/inbox`, garden-auditor and moc-architect (eval gate);
       - the client's "not found" and `review_previous.py`'s FORBIDDEN text matching;
       - the Kado version warning (ADR-4).
  4. **Validate:** links resolve (`rg` the anchors). The pages match the prose sentences of T3.2.
  5. **Success:**
     - Minimum version stated `[ref: PRD/F5-AC1]`.
     - Causes and actions documented `[ref: PRD/F5-AC2]`.

- [x] **T4.2 Final validation and close-out** `[activity: validate]`

  - **Quality gate, run in full and read whole:** `rg -n "unsaved changes|updated in the background|mismatch|already exists|expectedModified" tomo/scripts scripts/lib`. No hit may be used to classify a conflict `[ref: PRD/F1-AC1]`.
  - **One pytest invocation:** `pytest tests -q --ignore=tests/ide_bridge` green, with ruff clean.
  - **Trace:** list every PRD criterion (22) with the node ids that prove it, all run in that one invocation.
  - **Mutation sweep:** in a `git archive` copy, over the 5 behaviours:
    - parse order;
    - `retries`;
    - the state-promoter retry;
    - exit 4;
    - the `/review` `conflict` field.

    Each must turn a test RED.
  - **Live check (owner-started, optional):** after `update-tomo.sh --instance tomo-instance`, run `/review` Pass 2 against a review document held open with unsaved edits, and confirm the `open-unsaved` sentence.
  - **Close-out:**
    - write `docs/XDD/specs/050-kado-conflict-reason/close-out.md` and add it to the memory index Critical Documentation;
    - set the Kado handoff `2026-12-10_kado-to-tomo_conflict-reason-shipped.md` to done;
    - close #304 through the PR.
