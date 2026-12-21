# Specification: 051-note-amend

## Status

| Field | Value |
|-------|-------|
| **Created** | 2026-12-21 |
| **Current Phase** | SDD |
| **Decomposition tier** | {{DECOMPOSITION_TIER}} |
| **Model tier** | {{MODEL_TIER}} |
| **Last Updated** | 2026-12-21 |

## Documents

| Document | Status | Notes |
|----------|--------|-------|
| requirements.md | completed | F1–F6 Must, F7 Should; 39 criteria |
| solution.md | pending | |
| plan/ | pending | |

**Status values**: `pending` | `in_progress` | `completed` | `skipped`

**Decomposition tier**: `Direct` (no plan) | `Incremental` (phase plan). Set by the classifier at the decomposition step and confirmed by the user; leave the placeholder until then. Read back by `spec.py --read`, which treats anything it does not recognise as absent.

**Model tier**: `routine` | `hard` | `frontier`. The classifier recommends it at the decomposition step and the user confirms it; leave the placeholder until then. `spec.py --read` treats anything it does not recognise as absent.

## Decisions Log

| Date | Decision | Rationale |
|------|----------|-----------|
| 2026-12-21 | Spec created for #299 | Owner picked #299 (amend a filed note via Hashi) as the next item; #300 and #301 are scope candidates to settle in the PRD. |
| 2026-12-21 | Start with PRD; research mode Agent Team (non-default) | Owner choice. Agent Team over Standard: researchers share findings across the Tomo flow, the Hashi executor contract and the schema. |
| 2026-12-21 | Research synthesis (4 researchers: req-ux, tech, hashi, guard) | Hashi applies insert_under_marker on any existing note, no Hashi change needed for #299; /review's delivery into existing notes is the closest Tomo pattern; dry-run rejects modify actions today; target must never appear in tomo.sources (Hashi cleanup trashes those paths). |
| 2026-12-21 | Entry point: own `/amend` command AND a skill that triggers on natural-language requests ("I want to make this change in note X") | Owner decision. Overrides tech's `/note --amend` recommendation; matches req-ux. note-from-template stays untouched. |
| 2026-12-21 | v1 actions: insert_under_marker (placement inside/before) + replace_section | Owner decision (non-default; recommendation was insert only). `after` dropped (inserts above the section body). edit_frontmatter deferred. |
| 2026-12-21 | replace_section gets a required hash of the old section body, checked by Hashi inside vault.process (schema_version 5, Hashi handoff, Kokoro ADR); insert_under_marker gets no guard | Owner decision. Closes the stale-read window replace_section would otherwise overwrite (ADR-029 §4). Hash, not text, so no copy of vault text rests in the inbox. Insert ships independently of Hashi; replace ships once Hashi supports the field. |
| 2026-12-21 | Tomo emits an amend only for a note it read successfully through Kado in the same run | Owner decision. Hashi writes without a Kado check; Constitution L2 forbids widening access beyond the gateway. |
| 2026-12-21 | Hashi handoff now: replace_section hash guard + four defence-in-depth gaps (md_peer schema text, cleanup limited to inbox, duplicate check scoped to the section, error on ambiguous headings) | Owner decision. Contract details (hash input and normalisation) are fixed in the SDD and confirmed in a follow-up handoff. |
| 2026-12-21 | #300 own spec later; #301 stays the umbrella issue | Research consensus: #300 is creation-time classification (spec 044 Won't Have), #301 the general wish served by later actions on the same pipeline. |
| 2026-12-21 | PRD approved (v1.0: F1–F6 Must, F7 Should, 39 criteria) | Owner approval; continue to SDD. Open for the SDD: fingerprint computation, how Tomo detects a Hashi that checks it. |

## Context

Issue MMoMM-org/miyo-tomo#299: after `/note` delivers a note and Hashi files it, there is no
supported way to add or change content in that note through an instruction set. The schema
already defines modify actions (`insert_under_marker`, `replace_section`,
`replace_between_markers`, `edit_note_text`, `edit_frontmatter`), but only tag-handler groups
emit `insert_under_marker`, `/note` builds only `move_note` + `delete_source`, and no script
renders the MD peer for an arbitrary action list.

Related: #300 (`/note` adds no `up::`, MOC link or tags), #301 (general note-handling
instructions for Hashi). Branch: `feature/299-note-amend-existing-note-via-hashi`.

---
*This file is managed by the xdd-meta skill.*
