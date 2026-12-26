# Specification: 051-note-amend

## Status

| Field | Value |
|-------|-------|
| **Created** | 2026-12-21 |
| **Current Phase** | PLAN |
| **Decomposition tier** | Incremental |
| **Model tier** | hard |
| **Last Updated** | 2026-12-26 |

## Documents

| Document | Status | Notes |
|----------|--------|-------|
| requirements.md | completed | v1.3: F1–F6 Must, F7 Should; 40 criteria (F5-AC4 split into AC4/AC5 on 2026-12-22; F3-AC9 amended 2026-12-26: draft in the note's language, ask and reply in the user's) |
| solution.md | completed | v1.11 (T4.6 delivery hardening; Phase 4 sync; exclusive approval views, mod test command; 1.10 language sync; 1.11 view-mod gotcha): ADR-1 to ADR-9 confirmed; 4 new lib modules + 1 new script; all 40 criteria owned |
| plan/ | completed | Incremental tier; 5 phases, 22 tasks (17 deliverables + 5 phase validations); Hashi gate met (0.35.0); merge waits for Kokoro's record |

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
| 2026-12-21 | replace_section gets a required hash of the old section body, checked by Hashi inside vault.process (schema_version 5, Hashi handoff, Kokoro ADR); insert_under_marker gets no guard | Owner decision. Closes the stale-read window replace_section would otherwise overwrite (ADR-029 §4). Hash, not text, so no copy of vault text rests in the inbox. Insert ships independently of Hashi; replace ships once Hashi supports the field (superseded by ADR-3, 2026-12-21). |
| 2026-12-21 | Tomo emits an amend only for a note it read successfully through Kado in the same run | Owner decision. Hashi writes without a Kado check; Constitution L2 forbids widening access beyond the gateway. |
| 2026-12-21 | Hashi handoff now: replace_section hash guard + four defence-in-depth gaps (md_peer schema text, cleanup limited to inbox, duplicate check scoped to the section, error on ambiguous headings) | Owner decision. Contract details (hash input and normalisation) are fixed in the SDD and confirmed in a follow-up handoff. |
| 2026-12-21 | #300 own spec later; #301 stays the umbrella issue | Research consensus: #300 is creation-time classification (spec 044 Won't Have), #301 the general wish served by later actions on the same pipeline. |
| 2026-12-21 | PRD approved (v1.0: F1–F6 Must, F7 Should, 39 criteria) | Owner approval; continue to SDD. Open for the SDD: fingerprint computation, how Tomo detects a Hashi that checks it. |
| 2026-12-21 | ADR-1: new `amend-instructions.py`, stage `tomo-tmp/amend/`, pure `lib/hashi_anchor.py` + `amend_meta` + `amend_set`; model writes only the draft; no full note copy at rest | Owner confirmed. `/note` untouched; hand-built sets were #300's failure. |
| 2026-12-21 | ADR-2: fingerprint = SHA-256 hex of the section lines (split on `\n`, one trailing `\r` dropped per line, no other normalisation), no salt; Hashi checks it before the identical-body skip | Owner decision (recommended). Three shared vectors recomputed with Tomo's real mirror, byte-equal to Hashi's node values. PRD wording "contains no copy of the old text". |
| 2026-12-21 | ADR-3: global `schema_version` "5", one step, no phases; `/amend` ships after Hashi's release | Owner decision ("no phases, directly v5"; non-default vs. the phased recommendation). PRD v1.1 drops "adding ships independently". |
| 2026-12-21 | ADR-4: fingerprint required on every `replace_section`; `/review` computes it too | Owner decision (recommended). Hand-written sets stay guarded. |
| 2026-12-21 | ADR-5: replace availability static via Tomo's schema copy; no Hashi capability file | Owner decision (recommended over Hashi's capability stamp and a vault-config key). PRD F5-AC4 reworded. |
| 2026-12-21 | ADR-6: `<%` refused (new text and target heading), never escaped | Owner confirmed. Readable file is a new inbox `.md` Templater runs on creation. |
| 2026-12-21 | ADR-7: sections holding a `/review` marker refused for insert and replace | Owner confirmed. |
| 2026-12-21 | ADR-8: no `kado-write` hook; docs recommend an inbox-only write key; residual risk in `docs/XDD/backlog.md` | Owner confirmed. `settings.json` is eval-gated. |
| 2026-12-21 | SDD approved; PRD v1.1 | Kado read path checked in Kado's source (`note-adapter.ts:158-176`: full read = raw `vault.read`); live Tomo-vs-Hashi hash cross-check goes into the plan. |
| 2026-12-21 | Decomposition tier: Incremental | Classifier recommended Incremental (6 new components: amend-instructions.py, hashi_anchor, amend_meta, amend_set, note-amend skill, /amend shim; 6 Must features; 39 criteria; no parallel markers). Accepted. |
| 2026-12-21 | Model tier: hard | Classifier recommended hard (high_risks=4, adr_count=8, novel_pattern=false). Accepted. |
| 2026-12-21 | Handoffs written: Hashi v5 fingerprint contract (follow-up), Kokoro channels + ADR request (ADR-029 §2) | Owner approved both. Merge of spec 051 waits for Hashi's v5 release. |
| 2026-12-21 | Hashi accepted the v5 fingerprint contract; takes cleanup-to-inbox, section-scoped duplicate check, frontmatter skip, ambiguous-heading fail for insert/replace, no callout fallback | Reply `_inbox/from-hashi/2026-12-21_hashi-to-tomo_amend-replace-section-guard-reply.md`. SDD: `hashi_anchor` follows the patched heading rules; CON-6 reworded (Tomo proposes the v5 schema text, Hashi vendors and releases). |
| 2026-12-21 | `md_peer` kept, description corrected in v5 (Hashi derives the readable file by stem) | Owner decision (recommended over dropping the field from every producer). |
| 2026-12-21 | Plan written (5 phases, 21 tasks) | Phase 3 (wire v5, /review fingerprint) and the merge wait for Hashi's v5 release; `/review` mirror's frontmatter divergence logged in the backlog. |
| 2026-12-22 | Hashi PR #222: gaps 2.1/2.3/2.4 implemented; callout-fallback claim withdrawn; CRLF headings now resolve | `_inbox/from-hashi/2026-12-21_hashi-to-tomo_amend-gaps-fixed-and-correction.md`. SDD and plan drop the `crlf-note` refusal; `hashi_anchor` reads CRLF heading lines as patched Hashi does. ADR-2's `\r` rule matches Hashi's proposal. |
| 2026-12-22 | Hashi 0.35.0 released wire v5 (PR #223); heading-rule patch in 0.34.4 | `_inbox/from-hashi/2026-12-22_hashi-to-tomo_wire-v5-released-0.35.0.md`. Contract unchanged, vectors pass; schema text written by Hashi, Tomo copies the released file. Phase 3 gate met. |
| 2026-12-22 | Spec validation (Agent Team: val-complete, val-trace, val-align, val-const): 4 FAIL, ~30 WARN, all fixed in-document | FAILs: 0.35.0 not recorded; producer v5 shape broke schema parity (now Hashi's top-level if/then); ~25 v4-pinned tests unplanned (T3.2 list + rules); Kokoro record not a merge gate (now T5.3). |
| 2026-12-22 | ADR-9: Kado read = visibility gate; approval + Hashi apply = write gate | Owner: "where is the difference to what we do now?" — every Tomo set (moves, MOC links, /review) is already applied by Hashi outside Kado; /amend is stricter (requires a Kado read). Kokoro records it in the v5 ADR. |
| 2026-12-22 | PRD v1.2 (40 criteria), SDD v1.2, plan 22 tasks | F5-AC4 split (AC5 consumer-owned); line endings not a change; default placement end of section; frozen name clash only drops; engagement KPI ≥ 50 % round 1; new T3.5 producer sweep (Hashi 0.34.4 fails ambiguous headings for every producer); `lib/amend_target.py`, CLI ≤ ~400 LOC; ADR-7 also `%% /tomo:`; conservative `bare()` and whole-note presence check kept deliberately. T3.1 dry-run also registers the four /review and garden kinds (deliberate scope addition). |
| 2026-12-23 | SDD v1.4: Phase 2 contract sync | `deliver` re-checks the draft against the full re-read note and answers `refused` with `check` (stage reads no Kado, so the 6-call budget holds); `failed`/`exists` carry `stem` (after `--restem` the skill must know the new one); `--restem` moves the stage only after the re-read and checks; section.md wording for small notes. |
| 2026-12-23 | Phase 2 drift check: 0 FAIL, 9 WARN; owner: fix impl + update spec (SDD v1.5) | `changed`/`refused` carry `frozen`, `stem` (a frozen + changed draft can only be dropped); `delivered` even when stage removal fails; stage helpers moved to `amend_meta` (script 396 → 376 LOC); SDD records `kado_config`, conflict exit 1, frozen `stage`/`--restem` exit 2, non-.md target exit 2 (usage; the skill checks the path), full `amend_meta`/`amend_target` API. |
| 2026-12-23 | T3.3 deliberate behaviour fix: `/review` refuses `place-missing` when the heading above the marker exists only in the frontmatter (a YAML `# …` line) | Before, `/review` emitted a `replace_section` Hashi 0.34.4+ cannot resolve (it skips frontmatter); the fingerprint (ADR-4) cannot be computed over a span Hashi never finds. A re-run in that state is refused as a whole, like a note with no heading above the marker. |
| 2026-12-23 | Model ladder: T3.5 escalated opus → opus@max after two consecutive spec-review FAILs | Round 1: CRLF replace bypassed the /review off-limits gate. Round 2: the directly-above agreement check missed CRLF ancestors (with_subsections) and refused LF notes with a frontmatter `#` comment. Fix specified as one whole-note heading agreement check whenever off-limits rows exist. |
| 2026-12-24 | Phase 3 drift check: 1 FAIL, 10 WARN; owner: "Docs + Spec nachziehen" (no code change); SDD v1.6 "Phase 3 sync" | FAIL: `tomo/CHANGELOG.md` had no v5 row (added, and its "currently `"4"`" note corrected). WARNs: the SDD did not show T3.5 (producer refusals in Error Handling, `hashi_anchor.occurrences`/`body_headings`/`mirrors_agree`, the T3.5 component and directory rows, boundaries, stale `_resolved` and line refs, the guarded `review_hashi_text` divergence) and three Decisions Log rows were missing (below). |
| 2026-12-24 | Accepted deviation (T3.5): `user-heading-collision` fires on any heading with the exact text of the heading above the marker, not only an earlier one | Hashi 0.34.4+ fails an anchor whose text more than one heading carries, wherever the twin stands; `review_actions` counts through `hashi_anchor.occurrences`. `pass2.md` says "another heading in the note has the same name". |
| 2026-12-24 | Accepted deviation (T3.5): the tag-handler guard sits in the Pass 1 reducer (`suggestions-reducer.annotate_tag_handler_group_guards`), not in `render_actions` / `tag-handler-resolve`; a configured marker that is no heading Hashi sees is now `marker_missing` (no Approve box; was `ok`), one that occurs twice `marker_ambiguous` | The guard already gates Pass 2 by the missing Approve box. Residual: the note can change between Pass 1 and Pass 2, and with `--no-kado` there is no check (guard stays `ok`). |
| 2026-12-24 | Accepted deviation (T3.5): CRLF over-refusals | With off-limits rows any CRLF body heading fails `hashi_anchor.mirrors_agree` and refuses every landing (`landing-off-limits`; the "Tomo Review" replace `place-missing`); an insert into an all-CRLF note, an all-CRLF re-run and a replace under a CRLF heading are `place-missing` though Hashi would resolve them. Safe direction (no wrong landing); tracked in `docs/XDD/backlog.md` (T3.5 update of the `review_hashi_text` frontmatter entry). |
| 2026-12-24 | T4.3 review: the /note and /amend approval views made exclusive (owner choice "Views exklusiv") | An `/amend` interrupted at the approval question (PRD Secondary User Journey 4, Interrupted delivery) left `tomo-tmp/amend/view.md`, which won over the next `/note` view (no pane on a non-English approval, the old diff on a "Deliver" one). `lib/amend_meta.remove_view` now removes both views and both scripts call it; each workflow re-renders its own view on resume (37e6648e). SDD 1.7. |
| 2026-12-24 | Model ladder (T4.1): opus → opus@max after two consecutive spec-review FAILs | Round 1: CLI answers without a WHY (draft findings, exit 1/2, unreadable at deliver, stale, Abort) and four unpinned bullets; round 2: six SKILL.md decisions (from T4.2, 7139ad60) with no WHY on the skill page. Fix round 3 dispatched as impl-t41b at effort max. |
| 2026-12-24 | Deviation (T4.2 review): `note-amend` gets `Write` in `allowed-tools` (Read, Write, Bash, AskUserQuestion) | The skill writes `tomo-tmp/amend/<stem>/draft.md`, the only file it writes; `/note`'s skill lists `Write` for the same job and settings.json pre-approves `Edit(tomo-tmp/*)`. CON-3's intent holds: no `kado-write`, no settings change. |
| 2026-12-24 | Model ladder (T4.2): opus → opus@max after two consecutive spec-review FAILs | Round 1: print-before-ask half applied, resume without level/section_file, placement on Add instead and on a replace, 32 unpinned sentences; round 2: frozen `changed`/`exists` dropped unasked against PRD F4-AC6, one unpinned bullet. Lead's call: keep F4-AC6, a one-option plain-text ask `1 Drop`. Fix round 3 dispatched as impl-t42b at effort max. |
| 2026-12-24 | Phase 4 drift (0 FAIL, 12 WARN): owner chose "Alles nachziehen" and "Beide jetzt beheben" | New task T4.6: `deliver` refuses a `draft.md` changed after the `ok` `stage` (hash check); a `kado_config` failure no longer unfreezes a draft whose upload may have landed (`/note` and `/amend`); a test binds the mod's header regex to `amend_set.render_view`; guide and skill hedges. SDD 1.8 and plan synced. |
| 2026-12-25 | T5.2 runs hybrid (owner): the Tomo-side live rows become automated `walk.mjs` walks (new task T5.2a, walk files + graders under `scripts/live-walk/walks/`); the Hashi-apply rows (insert applied, replace refused after an edit, fingerprint at apply) are walked once by hand in a `--keep` world. T5.3 part A (trace + mutation sweep) runs before the walk | Spec 049's throw-away world keeps the owner's vault untouched and makes the Tomo rows repeatable; `walk.mjs` has no Hashi-apply or note-edit step (Hashi's bridge is off in the golden copy), so those rows stay manual. Needs Hashi 0.35.0 in Privat-Test and a fresh golden snapshot (the 2026-12-16 copy carries 0.33.3). |
| 2026-12-25 | Model ladder (T5.2a): opus → opus@max after two consecutive code-quality FAILs | Round 1: the amend set check ran on every amend walk, so the five non-delivering walks could never PASS; files over size. Round 2: an `if-delivered` walk with a delivered but invalid set passed silently (mutation in `gradeRun` left all 483 Node tests GREEN). |
| 2026-12-26 | Language (owner, after the T5.2 live walks): the drafted text uses the note's language, questions and replies use the user's language; F3-AC9 and SKILL rule 20 amended | Live, every English request about a German seed note got a German draft and German replies (rule "ask and draft in the language the user writes in" not followed); the owner chose text = note (the text lives in the note), talk = user. Same walk round: `full-view-again` and `no-templater-offered` matched `"type":"result"` before the text, but live traces put that key after it (the second grader was hollow); the model refuses `<%` before drafting, so stage's templater check is an offline-proven backstop only. |
| 2026-12-26 | STRICT reply-language rule in `note-amend` (`SKILL.md` 0.1.10): the reply language is fixed once from the request text and kept for every question, reply and option label; answers without a language and the note never change it | The second live run kept the two-rule form and replied in English to only 3 of 9 English requests (the replies followed the German note); an observed runtime deviation, so STRICT. The final run: 9 of 9 (17 of 17 turns). |
| 2026-12-26 | Live walks get `--hold` (owner): after the turns and the grading the run's own Obsidian (own profile, vault copy, its Kado, Hashi) stays open until Enter or Ctrl-C, then the normal teardown runs; `--keep` stays as it is and combines with it | The Hashi-apply rows need a running Obsidian on the run's vault; `--keep` only leaves files, and opening temp vaults in the owner's own Obsidian is not acceptable. After the language fix all ten walks PASS (run 20261226T14*, every turn of the nine English requests in English). |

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
