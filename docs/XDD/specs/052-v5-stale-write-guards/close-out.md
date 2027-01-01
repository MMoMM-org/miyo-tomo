---
title: "Close-out — 052 stale-write guards: applying a set never overwrites what the user changed"
status: complete
---

# Close-out

## Standing rule for this document

Every criterion traces to evidence that was **executed**: Tomo tests that ran in the one invocation of section 1, Hashi tests
that ran in a copy of Hashi 0.36.3, or a row of the live walk. A task that mentions a criterion is no evidence.

## Criteria count

The PRD (v1.1) has **45** criteria: F1:5 F2:8 F3:4 F4:7 F5:6 F6:7 F7:5 F8:3. Hashi carries out 28 of them ([H]), Tomo 17.

**45 of 45 have executed evidence; F7-AC5 has a named gap on Hashi's side (section 5).**

- 39 have at least one Tomo test. The other six (F6-AC1 to AC4, F6-AC7, F7-AC3) are Hashi's alone.
- 22 also have a live row.
- F3-AC3 and F3-AC4 have a model part, the question `/review` asks. F3-AC3 was walked (row 14); F3-AC4 rests on the script's
  stop and the pinned sentence of the skill.

## 1. The two runs

Tomo, all 72 node ids of `evidence/trace-nodeids.txt` in **one** invocation on 2026-12-31 at `2d7600f9`:

```bash
./venv/bin/python -m pytest -q -p no:cacheprovider $(cat docs/XDD/specs/052-v5-stale-write-guards/evidence/trace-nodeids.txt)
```

```
819 passed in 36.31s
```

Hashi, the 18 test files named in the trace, in a `git archive` copy of tag 0.36.3 on the same day:

```
Test Files  18 passed (18)
     Tests  507 passed (507)
```

The full Tomo suite at the same commit: 21,750 tests, 0 failing, on Python 3.14 and on 3.11 (the version of the CI).

## 2. Trace

The table is `evidence/trace.md`. A script checked that every named test exists on both sides. Hashi's spec 009 numbers its
criteria itself, so the trace goes by content, not by number.

No separate mutation sweep was made at the close-out. Each task proved its tests red on the code before it, and its two
reviews tried mutations; what they found stands in the README's Decisions Log.

## 3. Live walk (T5.2)

Walked by the owner on 2026-12-31 with Tomo 0.12.0, Kado 1.6.1, Hashi 0.36.3 and `claude` 2.1.316; the record is
`live-walk.md`. **15 of 15 rows passed**, the optional one included. Five runs, $2.66. No secret in any result, the owner's
own files unchanged in every run.

| KPI | Result |
|---|---|
| 0 user edits overwritten or deleted | met: the tracker, the source, the `up::` line, the block and the note at a taken place kept their text |
| 0 needless refusals without an edit | met: 10 changes applied, 0 refused, with the link setting on "ask" and on "always" |
| Every refusal decided in Hashi without a new Tomo run | met for the three refusals of runs 1 and 3 (one "Apply anyway", two "Drop"). The refusal of run 4 was looked at, not decided |
| 0 values or note text in logs | met: Hashi's privacy tests, and the run logs of the walk name note, kind and field only |
| Every set carries the checks | met by `test_052_producer_sweep.py` and the gate before every delivery |

One run aborted: `/review` did not find its own document 5 s after writing it, because Obsidian was still indexing the fresh
vault copy. The walk now waits for the listing; the weakness in Tomo is #352. Nothing was lost by it.

## 4. Eval gate

None of the five gated runtime files changed. The "Not deleted" line for a taken place got new words, which the eval stubs and
graders carry, so the full suite was run once by the owner:

```
GREEN 7/7 cases · runs 21 · $3.14 · 241 s · claude 2.1.358 · tree clean · tomo-tmp/evals/2026-12-31T16-58-11Z
```

## 5. Named gaps

- **F7-AC5, Hashi's half.** Tomo's release notes say the order (waiting sets, Hashi, Tomo) and how to rebuild a set. Hashi wrote
  the same text (its `docs/XDD/specs/009-v5-stale-write-guards/release-notes.md`), but the notes of its GitHub release 0.36.0
  hold only the commit line, so a user of Hashi does not see it there.
- **Text typed between the first two `---` lines of a source after the set was built** can be lost: Hashi takes it for
  properties. Two tests named `known_gap` hold the present state. Hashi builds the check in a later release.
- **The log can link to a note that was not filed** (`test_known_gap_the_log_links_to_a_note_that_was_not_filed`).
- **An edit within the milliseconds of Hashi's own write** counts as the set's change (owner, 2026-12-27).
- **Never walked live:** the list in `live-walk.md`, section 6. The larger ones are an older Hashi with a new set, a set from
  before the update, two values for one tracker, and "keep" at an edited block. All have tests.
- **Two integration tests of spec 036** need `100 Inbox/Dresden.md` in the test vault, which is not there. They pass against a
  copy that has it. The CI does not run them.

## 6. After the merge

- Hashi's next release: Tomo follows with the mirror of `link_to_moc` (`hashi_link.py`: hidden headings, HTML blocks) and reads
  the JSON when a page carries `tomo-hashi-rendered: true`. Hashi 0.36.2 and 0.36.3 already fixed four faults the
  user pages may still describe as present.
- Issues found on the way and left out: #322, #326 to #347, #350, #352. #324 and #325 are fixed by this branch; both were
  reproduced on `main` and are gone here. #336 stays open.
- `/connect` (#300, part of #301) builds on this and gets its own spec.
