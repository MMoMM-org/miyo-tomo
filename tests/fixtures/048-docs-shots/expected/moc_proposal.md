---
type: tomo-proposal
cssclasses: [miyo-tomo-doc]
proposal_kind: moc
created: 2026-03-09 09:30
trigger: tag:topic/bookbinding
status: pending
tomo_skip_inbox_analysis: true
tomo:
  doc_type: moc-proposal
  state: pending-accept
  run_id: docs-demo-moc_proposal
  updated_at: '2026-03-09T09:30:00Z'
---

# MOC Proposal

> **How to use this proposal**
> 1. Review each section below. Untick members that do not
>    belong; tick link members (`— linked with …`) that do.
> 2. Check the parent, and tick the up::-Handling Override if
>    existing `up::` links should stay.
> 3. Tick **Accept** on every section you want. Sections
>    without Accept are ignored.
> 4. Run `/inbox`. Tomo turns the accepted sections into an
>    instruction set; apply it with Hashi to create or extend
>    the MOC, add the `up::` links and list the members.

### MOC01 — Bookbinding (MOC)

- [ ] Accept

**Title:** `Bookbinding (MOC)`
**Location:** `Maps/`
**Template:** [[MOC Note]]

**Trigger:** tag:topic/bookbinding
**Confidence:** 86%
**Cluster:** 3 Notes — bookbinding, paper

#### Parent

- [x] up:: [[Home (MOC)]] (confidence 0.72)
- [ ] no parent (top-level MOC)

#### Children (3)

- [x] [[Coptic stitch]] (existing up:: [[Home (MOC)]] → becomes `related::`)
- [x] [[Grain direction]] (existing up:: [[Home (MOC)]] → becomes `related::`)
- [x] [[Wheat paste]] (no up:: yet)

#### up::-Handling Override

- [ ] **Keep existing up::, add new MOC as `related::`** (applies to all 3 children)

#### Why this proposal

3 notes with topic overlap bookbinding, paper have no dedicated MOC.
This MOC would fill the gap.
