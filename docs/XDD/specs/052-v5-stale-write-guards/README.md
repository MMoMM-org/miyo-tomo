# Specification: 052-v5-stale-write-guards

## Status

| Field | Value |
|-------|-------|
| **Created** | 2026-12-27 |
| **Current Phase** | Implemented |
| **Decomposition tier** | Incremental |
| **Model tier** | hard |
| **Last Updated** | 2026-12-31 |

## Documents

| Document | Status | Notes |
|----------|--------|-------|
| requirements.md | completed | v1.1: F1–F7 Must, F8 Should; 45 criteria, 28 carried out by Hashi |
| solution.md | completed | v1.2 (Hashi's contract review worked in): ADR-1 to ADR-9 confirmed, all 45 criteria owned; findings of the independent review worked in |
| plan/ | completed | Incremental tier; 5 phases, 26 tasks (21 deliverables + 4 phase validations + close-out); phases 1 and 2 do not wait for Hashi |

**Status values**: `pending` | `in_progress` | `completed` | `skipped`

**Decomposition tier**: `Direct` (no plan) | `Incremental` (phase plan). Set by the classifier at the decomposition step and confirmed by the user; leave the placeholder until then. Read back by `spec.py --read`, which treats anything it does not recognise as absent.

**Model tier**: `routine` | `hard` | `frontier`. The classifier recommends it at the decomposition step and the user confirms it; leave the placeholder until then. `spec.py --read` treats anything it does not recognise as absent.

## Decisions Log

| Date | Decision | Rationale |
|------|----------|-----------|
| 2026-12-27 | Spec created from the idea document `docs/XDD/ideas/2026-12-27-v5-stale-write-guards.md` | Prerequisite for `/connect` (#300, part of #301), which gets its own spec. |
| 2026-12-27 | All four unguarded actions get a guard: `add_relationship`, `update_tracker`, `replace_between_markers`, `delete_source` | Owner decision. Trackers included, which replaces Hashi's rule of 2026-04-29 that Tomo's value wins. |
| 2026-12-27 | v5 is extended in place, no v6; Hashi releases first | Owner decision (non-default; v6 was recommended). v5 is days old and the owner knows of no other user. |
| 2026-12-27 | A conflict refuses only the one affected action; all others on the same note are applied | Owner decision. Real dependencies stay withheld: a source delete, and the MOC link of a note that was not moved. |
| 2026-12-27 | Start with the PRD; research mode Standard (three parallel agents) | Owner choice, both as recommended. |
| 2026-12-27 | Trackers: the proposal shows current → new and is not ticked by default | Owner decision. Tomo knows no current value today, and the user's entry would otherwise count as the expected one. |
| 2026-12-27 | A refused change is decided in Hashi (current text beside the proposal, apply anyway or drop) | Owner decision. `/inbox` and `/review` cannot re-propose a single change today. |
| 2026-12-27 | Three existing Hashi faults leave this spec | Owner decision. Handoff `_outbox/for-hashi/2026-12-27_tomo-to-hashi_three-handler-bugs-tracker-crlf-up-link.md`. |
| 2026-12-27 | No check on checkbox trackers; every `.md` deletion protected, audio and attachments not | Research: a box not at its target is necessarily at the other state. Shown to the owner before the PRD, no objection. |
| 2026-12-27 | PRD approved (v1.0, 43 criteria); continue to the SDD | Owner approval. Two unverified assumptions are checked first: Kado returns the body unchanged after a frontmatter write; Obsidian's link adjustment after a rename happens at a moment Hashi can wait for. |
| 2026-12-27 | Source baselines in the Tomo instance (`state/`), not in the note's frontmatter | Owner decision. Covers tag-handler sources, no vault change; without a baseline Tomo deletes nothing. |
| 2026-12-27 | The suggestions wire gets the current tracker value without a new version | Owner decision, same exception as v5. The field is optional, open documents stay valid. |
| 2026-12-27 | Live test of Obsidian 1.15.0 in a throw-away vault (owner's go) | Links are rewritten when `renameFile` resolves, for every answer in the "Update links" dialog; the body stays byte-identical after a frontmatter write. Both open assumptions of the PRD hold. The link setting is checked by Kado, not by Hashi. |
| 2026-12-27 | ADR-1 to ADR-8 confirmed | Owner chose every recommendation: one MOC entry action per note, a missing `up::` line only at a certain place, refusals decided in the Instruction Fixer. |
| 2026-12-27 | `/review` asks before it replaces a block the user edited (ADR-9, F3-AC3, F3-AC4) | Owner decision after the review: the check in the set would only have covered edits made after the new run. |
| 2026-12-27 | Independent design review: 4 blockers, 9 should fix, 3 minor; all worked into v1.1 | Among them: a left-out tracker would have deleted its source; "drop" had no field; the shared relationship builder could not replace; the coverage check would have stopped correct runs. |
| 2026-12-27 | SDD v1.1 approved; handoffs sent to Hashi (contract) and Kokoro (exception, ADR-038/ADR-029) | Owner approval. Hashi's reply on the contract gates every field that goes on the wire; Kokoro's record is a merge condition. |
| 2026-12-27 | Decomposition tier: Incremental | Classifier recommended Incremental (7 Must features, 45 criteria, 7 new components; no parallel markers). Accepted. |
| 2026-12-27 | Model tier: hard | Classifier recommended hard (high_risks=4, adr_count=9, novel_pattern=false). Accepted. |
| 2026-12-27 | Plan written (5 phases, 26 tasks) | Phase 3 (wire) waits for Hashi's release, the merge also for Kokoro's record. All 45 criteria and all components mapped. |
| 2026-12-27 | Hashi accepts the contract; field names unchanged | Reply `_inbox/from-hashi/2026-12-27_hashi-to-tomo_spec-052-contract-review.md`. Details of points 2 to 8 are in the consumer contract of solution.md. Hashi writes the schema text next. |
| 2026-12-27 | Residual accepted: an edit within the milliseconds of a handler's own write counts as the set's change | Owner decision. Hashi cannot tell the two apart; to be named in the ADR-038 amendment. |
| 2026-12-27 | `dropped` is allowed on every action kind, not only on refusals | Owner decision on Hashi's proposal. A set can always be finished; a source whose deletion waited on a dropped action stays. |
| 2026-12-27 | Model escalation: T1.3 opus → opus@max | Trigger: second review FAIL |
| 2026-12-27 | Phase 1 complete: seven pure libraries plus `guard_state`, shared vectors | Full suite 16,068 tests, 0 failing (baseline 14,507, 0 failing). Reviews found and closed text loss on a relationship line (embeds, links in comments) and an unreadable state file being overwritten. |
| 2026-12-27 | A source filed whole is deleted even without a Pass 1 record | Clarifies ADR-8 against stricter sentences in the design's tables and F4-AC7: the filed note holds exactly that text, so keeping the source protects nothing. A failed read in Pass 2 still keeps it. |
| 2026-12-27 | Model escalation: T2.5 opus → opus@max | Trigger: second review FAIL |
| 2026-12-27 | Phase 2 complete | Full suite 16,617 tests, 0 failing on Python 3.14 and 3.11 (the CI's version). Reviews also closed: a new MOC that is not created left its members with a link to another note; approved review items lost beside a kept 'Tomo Review'; text above a dash line cut from a filed note. Found and left out: a source's own properties are not filed (#322). |
| 2026-12-27 | `/review` offers `confirm-moved` only where the block can be replaced (8b418f3d) | Exception to spec 046's decision of 2026-11-16, approved by the owner at the end of phase 2; recorded in the spec 046 SDD |
| 2026-12-28 | T4.1 is built before phase 3, without the wire field `current_value` | Owner's choice while phase 3 waits for Hashi's release; the field follows with that release |
| 2026-12-28 | Hashi's schema text answered: `.md` ignores case, `create_moc` falls under the link-target rule, the other three points confirmed | A refused `insert_under_marker` with `expected_absent_marker` offers only "Drop", not "Apply anyway" (owner): a second marker line is what F1-AC3 prevents. Hashi's confirmation is outstanding. |
| 2026-12-28 | Hashi accepts all three answers, "only Drop" included | Reply `_inbox/from-hashi/2026-12-28_hashi-to-tomo_spec-052-schema-answers-accepted.md`; schema at Hashi commit 8762d4c. |
| 2026-12-29 | Two more rules from Hashi's handler work: no empty markers, no `inside` with `new_section` | Contract points 5 and 9 in solution.md; Tomo's side goes into T3.2 and T3.5. The schema does not forbid the second pair: that would refuse the whole set for one entry, and the pair is harmless when the heading exists. |
| 2026-12-29 | Hashi 0.36.0 released; phase 3 starts | Handoff `_inbox/from-hashi/2026-12-29_hashi-to-tomo_spec-052-released-0-36-0.md`. Both schema files equal the text Tomo confirmed (c1eca6a). |
| 2026-12-29 | Model escalation: T3.1 opus → opus@max | Trigger: second review FAIL (two guards of the set check without a test that can fail) |
| 2026-12-29 | Model escalation: T3.4 opus → opus@max | Trigger: second review FAIL (`/note` asked to apply a set that was already applied) |
| 2026-12-29 | Model escalation: T3.2 opus → opus@max | Trigger: second review FAIL (the coverage check of an extended MOC stopped a correct run) |
| 2026-12-30 | A new section never takes over existing entries | Found in the review of T3.5, an older fault: without an editable callout the section was written right under the first heading. It now goes before the footer, else to the end of the MOC, else before a heading. |
| 2026-12-30 | Every delivery path checks its set before writing it (`lib/set_check.py`) | F7-AC1: nothing in the runtime called the dry-run. The gate uses Hashi's vendored schema and the dry-run's rules. |
| 2026-12-30 | Model escalation: T3.5 opus → opus@max | Trigger: second quality review FAIL in a row (place of a new section) |
| 2026-12-29 | The new parent is written only after the old one stands in `related::` | Added to T3.2: `up::` depends on the `related::` action. Otherwise an edit of `related::` before applying would lose the old parent. Without a certain place for `related::`, the parent change is left out and named. |
| 2026-12-30 | Fable consent: T3.5 | Asked at escalation; user agreed |
| 2026-12-30 | Model escalation: T3.5 opus@max → fable | Trigger: second review FAIL (a new section took over ordinary entries of its own set) |
| 2026-12-30 | Ordinary MOC entries get a safe place too, on this branch | Owner's choice. An older fault (spec 023, also on main): without callout, heading and footer the entry went after the last line whatever it was, so it could land inside the properties, a query or a comment. |
| 2026-12-30 | In MOCs from the shipped template a new section goes before `[!video] Action Items` | Owner's choice. Until now it went below `## Related`, before `[!puzzle]`. A heading without text below it may follow the footer. |
| 2026-12-30 | Phase 3 closed; Kokoro's record arrived (ADR-038 §Amendment 2026-12-30, ADR-029, ADR-014, ADR-018 §4) | Both merge conditions outside this repo are met. The clean-up sentence in the consumer contract now says what Hashi 0.36.0 does. |
| 2026-12-30 | T4.5 added to phase 4: small faults in the readable file | Found in the reviews of phase 3; one of them (anchor on a template placeholder) also reaches the wire. |
| 2026-12-30 | Model ladder: T4.2 and T4.3 escalated opus → opus@max after two consecutive review FAILs each | Each round found further untrue statements in older parts of the pages (`PRIVACY.md`, `docs/instructions-json.md`). The last round compares the whole page with the code instead of single places. |
| 2026-12-30 | Model escalation: T4.5 opus → opus@max | Trigger: second quality review FAIL in a row (a hand user was told to stop because an earlier step of the same file had changed the line) |
| 2026-12-30 | Phase 4 closed; T5.0 and T5.4 added to phase 5 | Owner: the two `/review` weaknesses (edits lost when a refused set is rebuilt, a dead end after a partly applied set) are fixed on this branch, and port 10000 is bound to this machine. Telemetry (#338), the backup advice (#339) and the smaller findings (#332 to #337) are issues. |
| 2026-12-30 | A deleted, never applied `/review` set no longer counts as an abort; `Discard` ends the review | Owner, replacing the choice of 2026-11-12: a refused set and one deleted on purpose cannot be told apart, and no approval may be lost. |
| 2026-12-30 | T5.5 added: faults found by the end-to-end run are fixed on this branch | Owner. A note without a Placement line behind a daily-only note got its neighbour's MOC section (specs 016 and 022). The wording "claimed by another approved item" stays for the eval run before the merge. |
| 2026-12-30 | Model escalation: T5.1 opus → opus@max | Trigger: second review FAIL in a row (one mark covered both a fixed fault and an accepted gap; the test on Kado's error text missed three places) |
| 2026-12-30 | T5.5 widened: no deletion without a look at the top of the note; two more wrong bindings fixed | The SDD's source-state table demands the first. The others came up while tracing the numbering: a source could be guessed by name and another note of that name deleted, and a new MOC could get the wrong note of a source (#324). |
| 2026-12-30 | Model escalation: T5.5 opus → opus@max | Trigger: second review FAIL in a row (an older document approved after a newer Pass 1 inserted the newer run's tag-handler text) |
| 2026-12-31 | T5.6 added: the "Delete [[…]]" box under the daily entries gets its meaning | Owner: it is there to delete a note that is outdated when its entries are not accepted. Until now no script read it. Accepted entries delete the note as before. |
| 2026-12-31 | Model ladder: T5.5 stays on opus@max after two consecutive FAILs there | Owner's exception: two places left, each named and about one line. A further FAIL is asked again. |
| 2026-12-31 | An accepted entry for the day keeps deleting its inbox note, also when the note's own suggestion was declined or left open | Owner, asked with the loss of the remaining text named. `Keep source files` keeps the note. The sentences that promised otherwise are corrected. |
| 2026-12-31 | Live walk with Hashi 0.36.0; its next release (path check, five fixes, three rules agreed with Tomo) is not waited for | Owner. The guards are in 0.36.0. Tomo follows with the `link_to_moc` mirror and the marker `tomo-hashi-rendered` after that release. |
| 2026-12-31 | Walked with Hashi 0.36.3 instead, which the test vault had by then | The path check and four fixes since 0.36.0 change no step of the checklist. 15 of 15 rows passed. |
| 2026-12-31 | "Not deleted" for a taken place says "the place of the new note is taken or claimed twice" | Owner; full eval run GREEN 7/7 ($3.14). |
| 2026-12-31 | `/review` missing its document while Obsidian indexes the vault becomes an issue (#352) | Owner. Nothing is lost, Tomo asks before it replaces the document. |
| 2026-12-31 | Implementation complete | `close-out.md`: 45 of 45 criteria with executed evidence, one named gap on Hashi's side (F7-AC5). |

## Context

Hashi applies instruction sets possibly days after Tomo read the notes. Four actions overwrite or
delete without checking whether the user edited the note since. A failed `move_note` also leaves
its `link_to_moc` in place, which then points to another note of the same name.

Builds on spec 051 (wire v5, `expected_section_sha256`, Kokoro ADR-038).

---
*This file is managed by the xdd-meta skill.*
