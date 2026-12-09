---
cssclasses:
- miyo-tomo-doc
generated: '2026-03-09T09:30:00Z'
profile: miyo
run_id: docs-demo-garden_audit
tomo_skip_inbox_analysis: true
tomo:
  doc_type: garden-audit
  state: pending-accept
  run_id: docs-demo-garden_audit
  updated_at: '2026-03-09T09:30:00Z'
---

# Knowledge-Garden Audit — 2026-03-09

Review the findings below. Tick **Apply** on the fixes you want; fill in **Replace with:** / **Repoint to:** where offered. Then run `/inbox` to apply via Hashi. Advisory findings are read-only — approving this report pauses them for 30 days (they reappear if still unresolved).

- [ ] Approved — check this box when you've finished reviewing, then run `/inbox` to apply the ticked fixes.

> **Index lag:** This report is a snapshot. The discovery cache may lag behind very recent vault edits — a note can appear as orphaned after a bulk operation.
> **ACL scope:** Findings reflect only the notes accessible via Kado's current permission config. ACL-gated notes are invisible; absent findings do not mean the vault is clean beyond the ACL boundary.

## Summary

Total findings: 3

- Structure: 2
- Advisory: 1

## Structure

### F01 — Unparented note: [[Window herbs]]

Candidate MOC: [[Balcony Garden (MOC)]] (score: 0.78)

**Fix:** Add `up:: [[Balcony Garden (MOC)]]` — files this note under [[Balcony Garden (MOC)]].
- [ ] Apply — tick to apply this fix
- **File under:** [[]]    ← enter a MOC to file this note under, or pick a suggestion below
- [ ] Suggest targets — tick, then run `/garden-audit --suggest` to get candidate picks here

### F02 — Orphan note: [[Wheat paste]]


**Fix:** No candidate MOC found — tick **Suggest targets** and run `/garden-audit suggest`, or set one in **File under:** below.
- [ ] Apply — tick to apply this fix
- **File under:** [[]]    ← enter a MOC to file this note under, or pick a suggestion below
- [ ] Suggest targets — tick, then run `/garden-audit --suggest` to get candidate picks here

## Advisory

_Approving this report pauses the advisories below for 30 days — they reappear afterwards if still unresolved._

### F03 — Stale MOC: [[Reading List (MOC)]]

Last modified: 2025-08-17

_Advisory — no automated fix. Review and handle manually._
