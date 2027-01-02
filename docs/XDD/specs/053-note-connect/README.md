# Specification: 053-note-connect

## Status

| Field | Value |
|-------|-------|
| **Created** | 2027-01-01 |
| **Current Phase** | Ready |
| **Decomposition tier** | Incremental |
| **Model tier** | hard |
| **Last Updated** | 2027-01-02 |

## Documents

| Document | Status | Notes |
|----------|--------|-------|
| requirements.md | completed | v1.0, approved by the owner 2027-01-01: F1–F10 Must, F11 Should; 68 criteria |
| solution.md | completed | v1.2, 11 decisions confirmed by the owner 2027-01-01; 19 findings of an independent check against Tomo, Hashi and Kado code worked in |
| plan/ | completed | 7 phases, 31 tasks; PR 1 after phase 5, PR 2 after phase 7 |

**Status values**: `pending` | `in_progress` | `completed` | `skipped`

**Decomposition tier**: `Direct` (no plan) | `Incremental` (phase plan). Set by the classifier at the decomposition step and confirmed by the user; leave the placeholder until then. Read back by `spec.py --read`, which treats anything it does not recognise as absent.

**Model tier**: `routine` | `hard` | `frontier`. The classifier recommends it at the decomposition step and the user confirms it; leave the placeholder until then. `spec.py --read` treats anything it does not recognise as absent.

## Decisions Log

| Date | Decision | Rationale |
|------|----------|-----------|
| 2027-01-01 | Spec created from the idea document `docs/XDD/ideas/2026-12-27-note-connect.md` | Solves #300 and part of #301. Its prerequisite, spec 052, is merged (#353, #355). |
| 2027-01-01 | Owner decisions of the brainstorm are taken over: filed notes and `/note` in one spec; one approval in the chat; new command `/connect`; a filled `up::` still gets proposals (add is the default, replace on choice); one note per run; conflicts are handled per item | Recorded in the idea document, section Decisions and Rules. |
| 2027-01-01 | Start with the PRD; research mode Standard | Workflow defaults, as in spec 052. Not asked again. |
| 2027-01-01 | A set for the same note waits in the inbox: Tomo warns and asks | Owner decision, as recommended. |
| 2027-01-01 | The note may be a MOC; Tomo never proposes the note itself or a MOC below it | Owner decision, as recommended. |
| 2027-01-01 | A tag the user types is taken over, also with a prefix Tomo may not propose; an unknown value of a fixed list is asked about once | Owner decision, as recommended. `proposable` limits Tomo's own proposals. |
| 2027-01-01 | `MiYo/Tomo/exclude/note` does not block `/connect`; Tomo says so in one line | Owner decision, as recommended. The user named the note. |
| 2027-01-01 | No Hashi change is needed | Research: Hashi 0.37.1 carries out every planned change (code read, not run). |
| 2027-01-01 | Requirements approved as v1.0; phase SDD starts | Owner: "Ja" to the draft, including the five points Tomo had set itself. |
| 2027-01-01 | The model writes picks, the script builds list, presets and set (ADR-2) | Owner decision, as recommended. |
| 2027-01-01 | Related notes come from the MOC section, then from shared tags (ADR-3) | Owner decision, as recommended. Linked notes are not a source. |
| 2027-01-01 | A missing line goes directly below a heading the user names (ADR-4) | Owner decision, as recommended. |
| 2027-01-01 | ADR-1 and ADR-5 to ADR-11 confirmed; design approved as v1.0 | Owner, all as recommended: the filled place wins, `/note` writes into the draft, any link in the MOC counts as listed, and the five technical decisions as one package. |
| 2027-01-01 | Decomposition tier: Incremental | Classifier recommended Incremental (10 Must features, 68 criteria, 12 new components). Accepted. |
| 2027-01-01 | Model tier: hard (override) | Classifier gives frontier (novel_pattern=true, high_risks=2). Tomo advised hard, because the new pattern combines checked parts of spec 052, which was built with hard. User chose hard. |
| 2027-01-01 | Plan written; spec ready | Every criterion has a task (checked by script). No separate plan validation by agents: the design had been checked against the code of Tomo, Hashi and Kado the same day. |
| 2027-01-02 | Design v1.1: with a frontmatter configuration a line `up::` in the text is looked for too; a marker in other upper and lower case blocks the relationship | Found while building T1.3. The pseudocode contradicted F6-AC1 and the table below it; the requirement holds. |
| 2027-01-02 | A note with the old property `tag` gets no tag proposals, with the reason; tags in the text are read from the note text | Found while building T1.4. Obsidian 1.16.2 reads `tags` only, and Kado's tags read knows ASCII only. The requirement already allows leaving tags out when the result is not certain. |
| 2027-01-02 | Model escalation: T2.3 opus → opus@max | Trigger: second review FAIL |
| 2027-01-02 | Model escalation: T2.4 opus → opus@max | Trigger: second review FAIL |
| 2027-01-02 | Design v1.2 after phase 2: `connect_items` split into picks, build and items; more fields in the stage; budget of 40 Kado calls named for one parent; F5-AC7 gets its place in the view (T3.1) | Drift check at the end of phase 2. No behaviour the owner decided changes. |
| 2027-01-02 | Model escalation: T3.2 opus → opus@max | Trigger: second review FAIL |
| 2027-01-02 | `up_parse.py` may be changed after all: two reading faults that lose a parent are fixed there | Found in phase 1. Without the fix a MOC below the note is not recognised. `/moc-propose`, the MOC tree and the garden audit then read such parents correctly too. |
| 2027-01-02 | Drift check at the end of phase 3: a choice no longer moves to a MOC it was not given for; `failed` says `frozen` and `set-invalid` | The first contradicted F2-AC9 after a refused `choose`. The second keeps the skill from telling the user to drop a run that is still usable. |
| 2027-01-02 | Model escalation: T4.3 opus → opus@max | Trigger: second review FAIL |
| 2027-01-02 | Model escalation: T4.2 opus → opus@max | Trigger: second review FAIL |
| 2027-01-02 | Fable declined: T4.3 | Asked at escalation after the second review FAIL at opus@max; the owner chose opus once more, since three exact lines of one test were left |
| 2027-01-02 | Fable declined: T4.2 | Asked at escalation after the second review FAIL at opus@max; the owner chose opus once more, since one known clause was left |
| 2027-01-02 | Reply language of a request without a language of its own: that of the session, else English; `/connect` and `/amend` | Owner's decision after the walks with a model. |
| 2027-01-02 | Phase 5 gets T5.0: the walk runner has no kind `connect` and refuses a MOC list for `amend` | Drift check at the end of phase 4. Without it no live walk of `/connect` can start. |
| 2027-01-02 | F11-AC3 reworded: it names exactly what is sent to the model | Owner's decision. Less is sent than the first wording said; the privacy page and the code are unchanged. |

## Context

Issues: #300, part of #301. Builds on spec 044 (`/note`), 051 (`/amend`) and 052 (stale-write guards, needs Hashi 0.36.0 or later).

---
*This file is managed by the xdd-meta skill.*
