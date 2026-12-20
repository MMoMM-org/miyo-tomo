# Specification: 050-kado-conflict-reason

## Status

| Field | Value |
|-------|-------|
| **Created** | 2026-12-20 |
| **Current Phase** | Implemented |
| **Decomposition tier** | Incremental |
| **Model tier** | hard |
| **Last Updated** | 2026-12-20 |

## Documents

| Document | Status | Notes |
|----------|--------|-------|
| requirements.md | completed | F1–F4 Must, F5 Should; 22 criteria (v1.1, F6 moved to Won't Have by ADR-4) |
| solution.md | completed | ADR-1 to ADR-5 confirmed; 1 new module; all 22 criteria owned |
| plan/ | completed | Incremental tier; 4 phases, 14 tasks (10 deliverables + 4 phase validations) |

**Status values**: `pending` | `in_progress` | `completed` | `skipped`

**Decomposition tier**: `Direct` (no plan) | `Incremental` (phase plan). Set by the classifier at the decomposition step and confirmed by the user; leave the placeholder until then. Read back by `spec.py --read`, which treats anything it does not recognise as absent.

**Model tier**: `routine` | `hard` | `frontier`. The classifier recommends it at the decomposition step and the user confirms it; leave the placeholder until then. `spec.py --read` treats anything it does not recognise as absent.

## Decisions Log

| Date | Decision | Rationale |
|------|----------|-----------|
| 2026-12-20 | Spec created for #304 | Kado 1.5.0 (PR #159) sends a closed `reason` on every CONFLICT; Tomo still detects conflicts by message text at four sites. Kado handoff `2026-12-10_kado-to-tomo_conflict-reason-shipped.md` stays pending until this ships. |
| 2026-12-20 | Mode Standard, start with PRD | Three parallel research agents (Technical, Integration, UX); Security/Performance not applicable. |
| 2026-12-20 | Scope: core + /review | Core = structured `code`/`reason` on client errors, one shared reader, `KadoConcurrencyError` working against real Kado, kado-write-file exit 4 reachable + documented, no live-walk retry on `editor-unsaved`, fakes on real payloads. /review names each cause with an action. /note, /inbox, garden-auditor, moc-architect stay undifferentiated → backlog (eval-gated files avoided). |
| 2026-12-20 | No message-text fallback | Kado ≥ 1.5 always sends `reason` (fail-closed: CONFLICT without a valid reason becomes INTERNAL_ERROR). A missing or unknown `reason` is handled like `modified-mismatch`, as the Kado handoff says. Tomo documents Kado ≥ 1.5.0 as its minimum. Research: today's "expectedModified … mismatch" text never matched any Kado message, so `KadoConcurrencyError` is dead against real Kado. |
| 2026-12-20 | PRD approved | 24 criteria. /review: name taken and guard missing offer no Retry; guard missing is reported as a Tomo problem. F6 (Kado version warning) kept as Could. |
| 2026-12-20 | ADR-1 to ADR-4 confirmed | ADR-1 KadoConflictError replaces KadoConcurrencyError; ADR-2 own module kado_conflict.py; ADR-3 /review: four Tomo names in one `conflict` field; ADR-4 Kado version warning (PRD F6) to Won't Have, PRD amended to v1.1 (22 criteria). |
| 2026-12-20 | SDD approved, ADR-5 confirmed | Test conflicts are built through the real `_parse_rpc_response` from Kado's real payload. |
| 2026-12-20 | Decomposition tier: Incremental | Classifier recommended Incremental (feature_count=4 Must; 22 criteria; 1 new component kado_conflict.py). Accepted. |
| 2026-12-20 | Model tier: hard | Classifier recommended hard (adr_count=5; high_risks=1; novel_pattern=false). Accepted. |
| 2026-12-20 | Plan approved, spec Ready | 4 phases: client + reader, callers (4 parallel), /review, docs + close-out. All 22 criteria traced to tasks. |
| 2026-12-20 | /review drop on `open-unsaved`: say the sentence and stop, no immediate rerun (owner, during T3.2) | An immediate rerun gives the user no time to save, so it fails again almost always. The next /review offers Drop again. `changed-since-read` keeps its one rerun. Deviates from the plan's T3.2 drop bullet. |
| 2026-12-20 | Implementation complete | Branch feat/304-kado-conflict-reason, close-out 5971a277: 22/22 criteria traced (13605 passed), 40-mutation sweep, 11 gap tests. Versions: kado_client 0.18.0, kado_conflict 0.1.0 (new), state-promoter 0.3.0, kado-write-file 0.5.0, review-instructions 0.7.1, review-doc 0.12.1, periodic-review SKILL 0.5.1 / pass2 0.2.2, kado-write-patterns 0.2.1. Live check not run (owner-optional). PR closes #304. |

## Context

Issue: MMoMM-org/miyo-tomo#304. Source: `_inbox/from-kado/2026-12-10_kado-to-tomo_conflict-reason-shipped.md`.

Sites that read Kado's CONFLICT message text today:
- `tomo/scripts/lib/kado_client.py` `write_frontmatter` → `KadoConcurrencyError`
- `tomo/scripts/kado-write-file.py` `_is_concurrency_conflict` (exit 4)
- `tomo/scripts/lib/review_kado_conflict.py` `conflict_reason` (output names `open-unsaved` / `changed-since-read` / `unknown`, read by `review-doc.py`, `review_discard.py`, `review_instructions_deliver.py`)
- `scripts/lib/live_walk_kado.py` (retries every CONFLICT, including `editor-unsaved`)

Open question: keep a message-text fallback for Kado ≤ 1.4 (no `reason`)? The owner noted that 1.5.0 is released.

---
*This file is managed by the xdd-meta skill.*
