# Spec 051 live walk (T5.2)

Walked 2026-12-26 by the owner from the host terminal, hybrid as decided on 2026-12-25: the Tomo-side rows as the ten
automated walks of T5.2a (`node scripts/live-walk/walk.mjs run <walk>`), the three Hashi-apply rows by hand in a
`--hold` world (the run's own Obsidian, vault copy, Kado and Hashi; never the owner's own Obsidian).

Environment of every run: tomo 0.12.0, Kado 1.6.1, Hashi 0.35.0, `claude` 2.1.316 (sonnet), golden copy of
Privat-Test taken 2026-12-26T10:53:53Z (6152 files). Owner state unchanged in every run; no secret in any result.
Results: `tomo-tmp/live-walks/20261226T*` (gitignored).

## Final run (20261226T14*, after the fixes below): 10 of 10 PASS

| Walk | Turns | Cost | Verdict | Row |
|---|---|---|---|---|
| amend-plain-insert | 2 | $0.1533 | PASS | #299 ikigai case: plain-word request, insert `inside` "Hintergrund: Ikigai"; German draft, English replies |
| amend-replace | 2 | $0.1491 | PASS | replace delivered with `section_fingerprint` |
| amend-change-round | 3 | $0.1865 | PASS | one "Change something" round, full section shown again |
| amend-discard | 2 | $0.1551 | PASS | Abort at the approval question: drop, no inbox file, note untouched |
| amend-german | 2 | $0.1425 | PASS | German request: German draft, headings verbatim |
| amend-missing-heading | 3 | $0.1524 | PASS | no heading named: asked in plain text first |
| amend-refuse-duplicate | 1 | $0.0967 | PASS | duplicate heading refused, nothing written |
| amend-refuse-marked | 1 | $0.0958 | PASS | `/review`-marked section refused |
| amend-refuse-templater-heading | 1 | $0.1000 | PASS | heading with `<%` refused |
| amend-templater-draft | 1 | $0.0965 | PASS | `<%` in the requested text refused before any draft |

Total $1.33, 0.5–0.9 min per walk. Reply language per turn (scratchpad classifier over every turn file): all 17
turns of the nine English requests in English, both turns of the German request in German.

## Hashi-apply rows (by hand, `--hold`)

| Row | Walk | Outcome |
|---|---|---|
| Insert applied | amend-plain-insert `--hold` | applied: the new block at the end of "Hintergrund: Ikigai", the rest of the note unchanged |
| Replace refused after an edit | amend-replace `--hold`, one word of "Kritik" changed before applying | refused: `section 'Kritik' in Atlas/202 Notes/Ikigai.md changed since Tomo read it — nothing replaced; ask Tomo to redo the change`; the edit stayed |
| Hash cross-check | same world, the edit undone, set applied again | applied: Tomo's `section_fingerprint` of the section read through Kado equals Hashi's at apply |

Hashi finds the set by its file name: the active `<stem>_instructions.json`, or the `.json` sibling of an active
`<stem>_instructions.md`; with any other file active it offers a picker over every `*_instructions.json` in its
configured inbox folder (Hashi `src/commands/registerCommands.ts`).

## What the earlier runs found

| Run | Result | Finding | Fix |
|---|---|---|---|
| 20261226T11* (probe + 9) | 7 PASS, 1 FAIL, 2 ABORTED, $1.35 | Every English request about a German note got a German draft and German replies (F3-AC9 said: the user's language) | Owner decision: draft in the note's language, ask and reply in the user's; PRD F3-AC9 1.3, SDD 1.10, SKILL rule 20 (README Decisions Log 2026-12-26) |
| | | `full-view-again` FAIL and `no-templater-offered` hollow: both matched `"type":"result"` before the text; live traces put that key after it, and the test fixture had the wrong order | graders anchored on `"result":"`, fixture in the live key order, a regression test from a trimmed live line, a guard against any grader naming `"type":"result"` |
| | | The model refuses `<%` before drafting, so `stage`'s templater check never runs live | the walk ends on that refusal (`names-templater` grader); the stage check is an offline-proven backstop only |
| 20261226T12* | 7 PASS, 1 FAIL, 2 ABORTED, $1.36 | The plain imperative held in only 3 of 9 English requests (replies followed the German note) | observed deviation, so a STRICT line: the reply language is fixed from the request text at the start and kept for every question, reply and option label (SKILL.md 0.1.10); English-reply graders on the refusal and stop walks |
| | | — | `--hold` added to `walk.mjs run` for the Hashi rows (owner decision): `--keep` only leaves files |
| `--hold` (Hashi rows) | — | Hashi's "Execute instructions document" picker found no set: the golden copy's Hashi settings had no `tomoInboxFolder`, so Hashi's inbox list was empty; opening the set file itself worked | `HASHI_DATA` gains `tomoInboxFolder: "100 Inbox"` (982ca2b4); golden re-snapshotted by the owner 2026-12-26 |

## Not covered live

Owner-accepted on 2026-12-26 (Phase 5 drift check): the rows below stay not walked; T5.2 counts them as
accepted notes, not as PASS.

- The Hashi run-log row `target#heading (inside)` was not checked. Owner-accepted.
- Discard was walked as Abort at the approval question (nothing delivered). Deleting a set that already landed in
  the inbox was not walked. Owner-accepted.
- **Engagement KPI (≥ 50 % approved in round 1):** not measurable here. In 4 of the 5 delivering walks the first
  approval question was answered Deliver, but each answer is scripted by the walk, not a user's choice. Owner-accepted.
- The `<%` check in `stage` (F3-AC8): the model never delivered such a draft live; covered offline only.
- F5-AC5's live walk (an older Hashi refusing a v5 set): no older Hashi was installed; the evidence is Hashi's
  validator test. Owner-accepted.
