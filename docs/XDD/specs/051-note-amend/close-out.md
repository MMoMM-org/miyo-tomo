---
title: "Close-out — 051 /amend: change a filed note through Hashi, with the user's approval"
status: complete
---

# Close-out

## Standing rule for this document

Every acceptance criterion below traces to evidence that was **executed**, not to a task that mentions it:

- Every criterion traces to pytest node ids, all run in the one invocation of §1.
- What the `note-amend` skill does in a conversation (asking, the approval question, the language, the delivery
  report) is model behaviour. The tests prove the scripts and pin the runtime prose; the T5.2 live walks (§4) show
  what a model did with it. A pin does not prove that a model follows the prose.
- Applying a set is Hashi's job. Three criteria are consumer-owned (§2); their evidence is Hashi's own tests plus
  the hand-walked Hashi rows of T5.2.
- For the anchor rules, the draft checks, the Kado-read rule, the `tomo.sources` guard, the fingerprint, the deliver
  re-check, the privacy allowlist, the skill, the shim and the guide, the evidence is a mutation sweep in `git archive`
  copies (§3).

`requirements.md`, `solution.md` and the plan were not edited by this close-out. No production code was changed by
it. The trace evidence (`evidence/trace.md`, `evidence/trace-nodeids.txt`) was refreshed at HEAD for it.

## Criteria count

The plan says **40**. The PRD (v1.3) has **40**: F1:4 F2:6 F3:9 F4:8 F5:5 F6:6 F7:2. F3-AC9 was amended on
2026-12-26 (draft in the note's language, ask and reply in the user's); the count did not change.

**40/40 trace to executed tests that can fail.** By class (the Kind column of `evidence/trace.md`). A criterion
with a model part counts as model behaviour, whatever else it has: F1-AC1 ("model + shim") and F3-AC1
("code + model") are in the model class.

- **13 code alone**: F1-AC4, F2-AC1, F2-AC5, F2-AC6, F3-AC2, F4-AC1 to F4-AC4, F4-AC8, F5-AC3, F6-AC3, F6-AC6.
- **14 code with a prose part** (the script answer is tested, the sentence the user reads is pinned): F2-AC2 to
  F2-AC4, F3-AC3, F3-AC6 to F3-AC8, F4-AC5, F4-AC6, F5-AC4, F6-AC1, F6-AC2, F6-AC4, F6-AC5.
- **8 model behaviour**: F1-AC1 to F1-AC3, F3-AC1, F3-AC4, F3-AC5, F3-AC9, F4-AC7. All 8 were walked live (§4).
- **3 consumer-owned**: F5-AC1 and F5-AC2 (the apply side), F5-AC5.
- **2 user documentation**: F7-AC1, F7-AC2.
- 13 + 14 + 8 + 3 + 2 = 40. **No criterion is OPEN in its tests; four live rows are owner-accepted gaps**
  (2026-12-26, §4): the Hashi run-log row, deleting a delivered set, the engagement KPI and F5-AC5's live walk.

## 1. The single invocation

All 183 node ids of `evidence/trace-nodeids.txt` ran in **one** `pytest` invocation on 2026-12-26, branch
`feature/299-note-amend-existing-note-via-hashi` at `10fe7e17`:

```bash
./venv/bin/python -m pytest -q -p no:cacheprovider $(cat docs/XDD/specs/051-note-amend/evidence/trace-nodeids.txt)
```

```
286 passed in 9.83s
```

183 node ids collect 286 items; the difference is parametrisation (a node id without parameters runs every case).
Part A of the close-out (`ce05d435`, 2026-12-25) ran 164 ids, 263 passed. Since then 20 ids were added and 1 was
removed (the old `s13`, the one-language sentence), 19 net: the pins `s13` and `s14`, 4 reply-language tests of the
skill, and 14 walk-grader tests that evidence F3-AC5, F3-AC8 and F3-AC9.

The pin numbers of `tests/test_note_amend_skill.py` moved by one from `s14` on when the F3-AC9 rule became two
sentences. Part A's ids were remapped by sentence text, not by number, and every remapped id was checked to collect.

## 2. Trace

The full table, criterion by criterion, is `evidence/trace.md`. Its Live column names the T5.2 walk for each
criterion with a model part. The consumer-owned rows:

| Criterion | Tomo side (in the invocation) | Consumer evidence |
|---|---|---|
| F5-AC1 an unchanged section is replaced | `hashi_anchor` fingerprint shared vectors, CRLF and Unicode line-break cases, the set carries `expected_section_sha256`, the e2e fingerprint equals the vector of the served text, two gap tests (§3) | Hashi `test/unit/actions/replaceSection.test.ts`, "replaceSection — expected_section_sha256", uses the same three digests (SHA_A, SHA_B, SHA_EMPTY; Hashi `246f6c2`, PR #223). Live: the hand-walked "Hash cross-check" row: Tomo's fingerprint of the section read through Kado equals Hashi's at apply |
| F5-AC2 a changed section is refused, nothing written | as F5-AC1, plus the reference applier that refuses a section changed after the read | the same Hashi suite. Live: the "Replace refused after an edit" row: Hashi refused, the edit stayed |
| F5-AC5 an older Hashi refuses the set | the guide and the release note say to update Hashi first; the vendored schema is Hashi 0.35.0; the producer declares `schema_version` "5" | Hashi `src/schema/validator.ts`: a `schema_version` outside the schema's enum gets "Schema version mismatch — expected …, got …"; `test/unit/schema/validator.test.ts` "rejects a too-new schema_version with the PRD F2 message naming every accepted value" (0.35.0 accepts 3, 4, 5; an older Hashi's enum lacks "5"). The PRD names a live walk as evidence too; it is **missing**: no older Hashi was installed |

## 3. Gaps the trace found

`tests/test_051_close_out_gaps.py` cites this section.

### The sweep

258 mutations, each in a fresh `git archive` copy of `ce05d435`, never in the worktree. Each mutation was an exact
string replacement matched once. The run per mutation was the set of `test_*.py` files the spec touched; a mutation
that left that set green was run again against the whole suite. That rerun had one failure for every survivor,
`test_live_walk_install`'s scratch-home check, dismissed as an artefact of running copies in parallel (column
`whole_verdict`). The full record, one row per mutation, is `evidence/mutation-sweep.tsv`.

| TSV prefix | Unit | Files (mutations) | Mutations |
|---|---|---|---|
| A | anchor rules | `hashi_anchor` 9, `amend_target` 6 | 15 |
| D | draft checks | `hashi_anchor` 12, `amend-instructions.py` 3 | 15 |
| F | fingerprint | `hashi_anchor` 6, `amend_set` 3, `amend_target` 1 | 10 |
| K | Kado-read rule | `amend_target` 4, `amend-instructions.py` 1 | 5 |
| R | deliver re-check and delivery | `amend-instructions.py` 12, `amend_meta` 1, `staged_delivery` 1 | 14 |
| P | no note text in output | `amend-instructions.py` 6, `hashi_anchor` 1, `staged_delivery` 1 | 8 |
| S | the set and its `tomo.sources` guard | `amend_set` 3 | 3 |
| PR | `PRIVACY.md` sentences | `PRIVACY.md` | 14 |
| SH | shim | `commands/amend.md` | 6 |
| SK | skill | `note-amend/SKILL.md` | 110 |
| GU | user guide | `docs/workflows/amend.md` | 58 |

The TSV records each mutation's id, file, verdicts and failing node ids. For the 188 prose mutations (PR, SH, SK,
GU) it also holds the sentence removed. For the 70 code mutations it holds no before/after strings, so a code
mutation cannot be reproduced from the record alone.

**235 went red. 23 survived:**

- **5 closed** by RED-proven tests in `tests/test_051_close_out_gaps.py`, each red in the copy under its mutation
  and green on the real tree:

  | Mutation | What it changed | Closed by |
  |---|---|---|
  | K3 | `amend_target.read_target` normalised the note's trailing newlines | `GAP::test_new_hashes_the_note_exactly_as_kado_served_it` (2 failed under K3) |
  | D6 | the draft's headings read without those in a leading `---` block | `GAP::test_a_heading_between_dashes_at_the_draft_start_breaks_the_structure` |
  | F3c | `section_span` cut the section at a thematic break | `GAP::test_the_section_and_its_fingerprint_run_past_a_thematic_break` |
  | SH002 | the shim's `description` | `GAP::test_the_shim_describes_both_kinds_of_change_and_the_inbox_delivery` |
  | SH003 | the shim's `argument-hint` | `GAP::test_the_shim_argument_hint_is_the_skills` |

- **3 equivalent:**
  - A5b: `hits[-1]` for `hits[0]`. Both are the same element whenever the status is `found`, which needs one hit.
  - F3: `cut_at_rule=True` alone. `section_span` passes no breaks, so there is nothing to cut at; F3c is the real
    variant.
  - P7: stderr gains the exception message. Equivalent **for F4-AC8 only**: every message that reaches that handler
    is fixed text, so no note text leaks. It is not equivalent as output; it is the privacy criterion it does not
    break.
- **15 unpinned guide sentences** in `docs/workflows/amend.md` (GU002 to GU058 in the TSV). None states an F7-AC1 or
  F7-AC2 fact that no pinned sentence states, so none was pinned. GU015 is the old language sentence, since
  replaced (PRD 1.3).

### After the sweep

The sweep predates the language rule, the walk-grader fixes and `--hold`. Their tests were RED-proven when they were
written, in `git archive` copies (scratchpad reports of those tasks):

- the reply-language STRICT line and its pins: red with the 0.1.9 rules restored;
- the walk graders anchored on `"result":"`: red with the old graders restored. The old `no-templater-offered` could
  never fire live (its mutant went red only on the live key order);
- the English-reply grader: red on each walk's German re-run reply, on a German report quoting English, and with any
  one of its three token groups changed.

## 4. Live evidence

T5.2 was walked on 2026-12-26 by the owner, as decided on 2026-12-25: the Tomo-side rows as ten automated walks
(`node scripts/live-walk/walk.mjs run <walk>`), the three Hashi-apply rows by hand with `--hold` in the run's own
Obsidian, never the owner's. Environment: tomo 0.12.0, Kado 1.6.1, Hashi 0.35.0, `claude` 2.1.316 (sonnet). Owner
state unchanged and no secret in any result. The record is `live-walk.md`.

**Final run: 10 of 10 PASS**, $1.33 in total, 0.5 to 0.9 min per walk. All 17 turns of the nine English requests
replied in English, both turns of the German request in German; drafts were German everywhere. The Hashi rows:
the insert applied; a replace refused after one word of the section was edited, the edit kept; the same replace
applied once the edit was undone, with Tomo's fingerprint equal to Hashi's.

What the earlier runs found, and what changed:

| Finding | Change |
|---|---|
| Every English request about a German note got a German draft and German replies; F3-AC9 then said "the user's language" | Owner decision: draft in the note's language, ask and reply in the user's (PRD 1.3, SDD 1.10, README Decisions Log) |
| The plain two-sentence rule held in only 3 of 9 English requests; the replies followed the German note | An observed deviation, so a STRICT line: the reply language is fixed once from the request text and kept for every question, reply and option label (`SKILL.md` 0.1.10). Next run: 9 of 9 |
| `full-view-again` failed and `no-templater-offered` was hollow: both matched `"type":"result"` before the text, but live lines print that key after it, and the test fixture had the wrong order | Graders anchored on `"result":"`, the fixture in the live key order, tests on trimmed live lines, a guard against any grader naming `"type":"result"` |
| The model refuses `<%` before it drafts, so `stage`'s Templater check never runs live | The walk accepts that refusal and grades that it names Templater (`names-templater`); `stage`'s check is an offline-proven backstop |
| The Hashi rows need a running Obsidian on the run's vault; `--keep` only leaves files | `walk.mjs run --hold` (owner decision): after the grading the run's Obsidian stays open until Enter or Ctrl-C, with the container and the credentials file already gone |
| In the `--hold` world Hashi's "Execute instructions document" picker found no set: the golden copy's Hashi settings had no `tomoInboxFolder`, so Hashi's inbox list was empty. Opening the set file itself worked | `HASHI_DATA` gains `tomoInboxFolder: "100 Inbox"` (982ca2b4); the owner took a fresh golden snapshot on 2026-12-26 |

**Never walked live.** The Hashi run-log row, deleting a delivered set, the engagement KPI and F5-AC5's live walk
are owner-accepted gaps (2026-12-26, Phase 5 drift check); the rest rests on its offline tests:

- The Hashi run-log row `target#heading (inside)`.
- Deleting a set that already landed in the inbox (discard was walked as Abort at the approval question).
- `stage`'s `<%` check (F3-AC8): the model never delivered such a draft.
- The unreadable-note wording (F2-AC2), the kept-draft order (F6-AC2) and an older Hashi refusing the set (F5-AC5):
  no walk seeds them.
- The engagement KPI (≥ 50 % approved in round 1): not measurable with scripted answers. In 4 of the 5 delivering
  walks the first approval was Deliver, but the walk chose it, not a user.

## 5. Model ladder

Four tasks escalated from opus to opus at effort max after two consecutive review FAILs (README Decisions Log):

| Task | Date | The two failed rounds |
|---|---|---|
| T3.5 producer sweep | 2026-12-23 | a CRLF replace bypassed the `/review` off-limits gate; the directly-above agreement check missed CRLF ancestors and refused LF notes with a frontmatter `#` comment |
| T4.1 CLI WHY page | 2026-12-24 | CLI answers without a WHY and four unpinned bullets; six `SKILL.md` decisions with no WHY |
| T4.2 skill | 2026-12-24 | print-before-ask half applied, resume without level, placement on Add instead and on a replace, 32 unpinned sentences; then frozen stops dropped unasked |
| T5.2a walks | 2026-12-25 | the set check ran on every amend walk, so non-delivering walks could never pass; an `if-delivered` walk with an invalid set passed silently |

## 6. Open items

None blocks the spec. Recorded, not fixed here:

- **Merge gate.** The PR merges only after Kokoro's record of the v5 contract is in `_inbox/from-kokoro/` (plan
  T5.3). Optional, owner's call: one full `scripts/run-evals.sh` before merge, since v5 changes `/inbox` Pass 2
  output.
- **The sweep's node ids** in `evidence/mutation-sweep.tsv` use `ce05d435`'s pin numbers; from `s14` on they are one
  lower than today's.
- **The English-reply grader** fails an English reply that holds a double-backtick span (its backticks block the
  scan): a false failure, never a false pass. It is written in the grader.
- **A drift to German labels** in an English run leaves `full-view-again` and `no-templater-offered` with nothing to
  check; `replies-english` still fails such a run.
- **Not walked live**: everything in §4's list; four of them are owner-accepted gaps.
