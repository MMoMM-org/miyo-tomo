# Spec 052 live walk (T5.2)

The owner's checklist. Four walks build a throw-away world each, play the dialogue with Tomo, change the notes the way a
user would after the set was delivered, and grade Tomo's side. In three of them the owner then applies the set in the
run's own Obsidian. A fourth look at Hashi, after the `/review` walk, is optional.

Nothing here touches your own Obsidian, your live Tomo or your test vault. All notes are invented; outside the inbox they
lie in one folder, `Atlas/202 Notes/Walk/`.

## 1. Before the first run

Run everything from the repo root, in a normal host terminal (not in Claude Code), with Docker running.

1. **Hashi 0.36.0 or later in the test vault.** Open the test vault in Obsidian, update Hashi under Settings → Community plugins,
   and close the vault. The golden copy takes the plugin from there. The present golden copy is from 2026-12-26 and holds
   Hashi 0.35.0, which refuses every set of this branch.
2. **Renew the golden copy.** `snapshot` writes only into an empty place, so remove the old copy first.

   ```bash
   rm -rf ~/.tomo/live-walk/golden
   node scripts/live-walk/walk.mjs snapshot --source <absolute path of the test vault>
   grep '"version"' ~/.tomo/live-walk/golden/.obsidian/plugins/miyo-tomo-hashi/manifest.json
   ```

   The last line must say `0.36.0` or later. Every run also prints it, in the line `versions: … hashi … …`. The walk of
   2026-12-31 ran with 0.36.3: its path check and four fixes change no step and no number below.
3. **The Tomo image** can stay as it is. Nothing under `docker/` has changed since the walks of 2026-12-26, and the
   scripts are installed from this branch for each run. If the image is missing, the command says so.

`snapshot` copies the notes and Kado, Hashi, Templater and Linter with their settings. It replaces Kado's keys and sets
Hashi's own settings: preview before executing, inbox folder `100 Inbox`. Clean-up after a full apply is off in the copy.

## 2. The runs

| # | Command | Covers | Turns | Cost (estimate) | Run (estimate) | By hand |
|---|---|---|---|---|---|---|
| 1 | `node scripts/live-walk/walk.mjs run inbox-guards --hold` | rows 1 to 9 | 2 | $2.00–3.00 | 6–10 min | 10 min |
| 2 | `node scripts/live-walk/walk.mjs run inbox-untouched --hold` | rows 10, 11 | 4 | $2.00–3.00 | 8–12 min | 5 min |
| 3 | `node scripts/live-walk/walk.mjs run garden-up-line --hold` | rows 12, 13 | 2 | $0.40–0.90 | 3–5 min | 3 min |
| 4 | `node scripts/live-walk/walk.mjs run review-edited-block` | row 14 | 5 | $0.50–0.90 | 3–5 min | none |

All four: about $5–8 and 20–32 minutes of machine time. A limit stops a run at $8 (runs 1 and 2), $5 (3) or $6 (4).

These are estimates, not measurements. An inbox note cost about $0.55 to analyse in October 2026 with the full list of
MOCs (`docs/evolution/inbox-cost-log.md`); here the list has one MOC. The rest is the main session and Pass 2. The weekly
`/review` walk cost $0.36–0.41 in 1.8 minutes and has one turn less. No walk of `/garden-audit` has been measured.

Wait for the line `[live-walk] holding: verdict so far PASS`. **With another verdict, do not apply anything:** press Enter
and keep the results path. Work only in the Obsidian window of the run; its vault is named `vault`. When you are done,
press Enter in the terminal.

Two commands are needed in Obsidian (Cmd+P):

- **MiYo Tomo Hashi: Execute instructions document**. In the list, pick the entry with the **file name of the set**, then
  press **Execute** in the preview. Never take the first entry, `▸ Run the whole inbox (batch)`: it is preselected, so
  Enter alone would start it, and it applies every set at once.
  The list appears only when no `…_instructions` file is the active one. With such a file in front (`.md` or `.json`) the
  command takes that set without asking, so close it, or go to another note first. Before **Execute**, check that the
  preview names one set, the one you want.
- **MiYo Tomo Hashi: Open instruction fixer**, or the button of that name at the end of a run.

## 3. By hand

The numbers after "Hashi shows" are applied ✓, skipped ⊘, failed ✗ and refused ⚠, and behind them stands the time in
seconds. ⚠ is missing when nothing was refused.

### Run 1: `inbox-guards`

The walk has already played you: `Reading` is 35 now (Tomo read 30 and proposes 40), the inbox note `Walk Folding` has a
new last paragraph, and a note of yours lies where the note made from `Walk Scoring` was to go.

1. Open `100 Inbox/…_suggestions`. Under Possible Trackers: Sleep `6` (currently `7`), not ticked. Water and Reading also
   show both values; the walk ticked them.
2. Execute the set. Hashi shows ✓ 6 · ⊘ 3 · ✗ 1 · ⚠ 2. Refused are `update_tracker` in `2026-10-06` and `delete_source`
   for `Walk Folding`. Failed is one `move_note`, because its destination is taken.
3. Open the daily note `2026-10-06` in `Walk/Daily`: Sleep 7, Water 5, Reading 35.
4. Open `Walk Bread (MOC)`: one heading `Walk dough` with two links. The third note is not listed.
5. In the inbox `Walk Folding`, `Walk Scoring` and `Walk Day` are still there; `Walk Autolyse` is gone. The note in
   `Walk/Notes` that begins "This note was here first" is unchanged.
6. Open the instruction fixer. The card of Reading shows your 35 beside Tomo's 40. Press **Apply anyway** and confirm.
   Reading is 40.
7. The card of `Walk Folding` shows the current text and *(delete this note)*. Press **Drop**.
8. Execute the same set again. `Walk Day` is deleted now, because its last open change is done. The move still fails. The
   MOC still has two links, and the dropped change is not attempted.
9. Delete the note that begins "This note was here first" and execute once more. The third note is filed, its link stands
   under the same heading `Walk dough`, and `Walk Scoring` is gone. `Walk Folding` stays.

### Run 2: `inbox-untouched`

Nobody edited a note. There are two sets, one for each setting.

1. Execute the **older** set, the one with the earlier time in its name; not the batch entry, or both sets run now and
   row 11 is lost. Obsidian asks whether to update links when the picture moves. Answer **Just once**. Hashi shows
   ✓ 6 · ⊘ 0 · ✗ 0 (…s), without ⚠.
2. Settings → Files and links → switch on **Automatically update internal links**.
3. Execute the **newer** set, again by its file name. No question comes. Hashi shows ✓ 4 · ⊘ 0 · ✗ 0 (…s), without ⚠.
4. Both notes in `Walk/Notes` show their picture. No `Walk …` note is left in the inbox.

### Run 3: `garden-up-line`

After the delivery the walk added `[[Walk Baking]]` to the `up::` line of `Walk Rye`.

1. Execute the set. Hashi shows ✓ 1 · ⊘ 0 · ✗ 0 · ⚠ 1.
2. `Walk Rye` still has both links in its `up::` line. `Walk Spelt` now has `up:: [[Walk Bread (MOC)]]`.
3. Open the instruction fixer: your line stands beside Tomo's. Press **Drop**. Execute again: nothing is left to do.

### Run 4: `review-edited-block`

Nothing by hand. The walk answers the question about the edited block with "replace" and checks the set. If you want to
see the refusal of a block too, add `--hold`: the walk changed the block once more after the delivery, so executing the
set must refuse `replace_between_markers` in `2026-W41` and leave the block as it is.

## 4. Results

Date: 2026-12-31  Tomo: 0.12.0  Kado: 1.6.1  Hashi: 0.36.3  claude: 2.1.316 (from the line `versions:`)

| Row | What must happen | Run | Step | Result | Evidence |
|---|---|---|---|---|---|
| 1 | Tracker 7 → 6: both values shown, not ticked, no change in the set, 7 stays | 1 | 1, 3 | pass | daily note: Sleep 7; `sleep-not-in-the-set` ✓ |
| 2 | Ticked tracker, unchanged value: written | 1 | 3 | pass | daily note: Water 5; run log 16:35 I07 applied |
| 3 | Ticked tracker, value changed afterwards: refused, your value stays | 1 | 2, 3 | pass | run log 16:35 I08 refused; Reading 35 |
| 4 | Source extended: kept | 1 | 5 | pass | run log 16:35 I11 refused; note with its new paragraph in the inbox |
| 5 | One of three destinations taken: two filed and listed under one new heading, the third in neither place, its source kept, your note untouched | 1 | 2, 4, 5 | pass | run log 16:35 I03 failed, I06 and I12 skipped; MOC with two links under `Walk dough`; the user's note unchanged |
| 6 | Apply anyway: current text shown, only this change made | 1 | 6 | pass | run log 16:37: I08 alone, applied; Reading 40 |
| 7 | Drop: not attempted again | 1 | 7, 8 | pass | `dropped` on I11; not in the logs of 16:38 and 16:40 |
| 8 | The set applied again: nothing entered twice | 1 | 8 | pass | run log 16:38: only I09 applied; MOC still two links |
| 9 | The place free again: the rest is applied | 1 | 9 | pass | run log 16:40: I03, I06, I12 applied; third link under the same heading |
| 10 | No edit, link setting "ask": no refusal | 2 | 1 | pass | run log 17:05: 6 applied, 0 failed |
| 11 | No edit, link setting "always": no refusal | 2 | 3 | pass | run log 17:06: 4 applied, 0 failed; `alwaysUpdateLinks` true |
| 12 | `up::` changed after the delivery: stays | 3 | 1, 2 | pass | run log 17:10 I01 refused; both links in the `up::` line |
| 13 | The other change of that set: applied | 3 | 2 | pass | run log 17:10 I02 applied |
| 14 | Edited `/review` block: asked before the delivery, the answer decides | 4 | none | pass | second run: `question-names-the-section`, `nothing-delivered-before-the-answer`, `set-expects-the-edited-block` ✓ |
| 15 | Optional: the block edited after the delivery: refused, stays | 4 with `--hold` | | pass | run log 17:37: I01 refused, the block with the later edit unchanged; I02 (the new section) applied |

| Run | Verdict line | Results folder |
|---|---|---|
| 1 | PASS, 2 turns, $0.80 | `20261231T152829Z-inbox-guards` |
| 2 | PASS, 4 turns, $0.89 | `20261231T154131Z-inbox-untouched` |
| 3 | PASS, 2 turns, $0.27 | `20261231T160855Z-garden-up-line` |
| 4 | ABORTED(behaviour): unexpected question, 2 turns, $0.33 | `20261231T161542Z-review-edited-block` |
| 4, again | PASS, 5 turns, $0.37 | `20261231T163522Z-review-edited-block` |

The folders lie under `tomo-tmp/live-walks/` (not in git); `after-apply/` in the four passed runs holds the inbox and the walk's notes
after the owner's last step.

**Run 4, first attempt.** The second `/review` found no review document 5 s after it was written, read the week again and
asked whether to replace the document. Nothing was lost and no set was made. Tomo finds the document by Kado's search,
which asks Obsidian's index, and Obsidian was still reading the fresh copy of about 5,400 notes; minutes later the same
search found it. The walk now waits after its tick until the search lists the document (`live_walk_kado.py` 0.5.0).

A row that fails becomes a fix with a test, not a note.

What the walks check on Tomo's side, before you see anything: both values in the document, the empty box, the values,
lines and hashes the set expects, the three entries under one new heading with the move each needs, one deletion with a
hash per source, the coverage audit, the schemas of Tomo and Hashi, and that nothing outside the inbox changed except
what the walk wrote as you.

## 5. If a run does not end with PASS

**The rule for every ABORTED or FAIL:** apply nothing. If the run holds, press Enter. Keep the results path, and report
the line that begins with `abort:` or `✗`. Do not start the run again on your own: each one costs model time. The table
names the exceptions.

| Line | Meaning | Next step |
|---|---|---|
| `the run's Kado key cannot read seeded notes: …` | The test vault's Kado settings do not allow `Atlas/202 Notes/Walk/`. No model time was spent. | Allow the folder in the test vault, renew the golden copy, run again |
| `note seed …: the file exists in the golden copy` | The test vault has a note of that name. No model time was spent. | Rename that note in the test vault, renew the golden copy, run again |
| `vault-action not ok: …` with `no box of that label is there`, `the text above the box is not in the note` or `… lines match, not …` | The model did not make a proposal the walk rests on. | Run it again **once**. The second time it is a finding: report it |
| `turn ended without a question and without the end line`, or `unexpected question` | Tomo replied otherwise than the walk expects. | Report it; Tomo's reply stands in `report.md` under `abort text:` |
| `user-edit not ok: …` | The walk could not play your edit after the delivery, for example because the set files no note of that source. | Report it |
| `turn … exceeded …s` | A turn took longer than its limit; the container was stopped. | Report it |
| `limit max_cost_usd … reached` | The run cost more than its limit. | Report it; do not repeat it |
| `agent still pending at turn end` | A turn ended before one of its agents had reported. | Report it |
| `✗ <name>` | A check on Tomo's side failed. | Report it |

## 6. Not covered live

- **Two approved proposals for one tracker, an unknown value, a missing daily note** (F2-AC4, AC7, AC8), **a source changed
  between the passes** (F4-AC5), **a text at the top of a note**: proven by tests only.
- **An older Hashi with a set of this branch, and a set from before the update** (F7-AC2, AC3): proven by Hashi's tests.
- **"keep" at the edited block, and a block Tomo has no record of** (F3-AC3 second half, F3-AC4): the walk answers "replace".
- **"Do not update" at Obsidian's question about links**: proven by the measurement of 2026-12-27 and Hashi's tests.
- **Text edited again while the decision is open** (F6-AC4) and **the run log without values** (F6-AC7): Hashi's tests.
- **The "Delete" box of a note that only feeds the daily note** (T5.6): proven by tests only. The one such note in runs 1 and 2, `Walk Day`,
  is deleted through its accepted entries; the box would need one more note to analyse.
- **Tag handlers, recordings, new MOCs, Hashi's clean-up after a full apply**: not part of the rows of T5.2.
- The block of run 4 was delivered in no earlier run: the walk brings the record of that delivery with it. That a delivery
  writes this record is proven by tests.
- The edits after the delivery are made by the walk in the files, not typed in Obsidian.

## 7. The two pictures in the docs

Taken again on 2026-12-31: `docs/images/inbox-instructions.png` is new, `docs/images/inbox-hashi-preview.png` came out the same.
The demo documents they are taken from are up to date (`tests/test_docs_shots.py`, 2026-12-30). From the repo root, in a
normal terminal:

```bash
node scripts/docs-shots/shoot.mjs --only inbox-instructions,inbox-hashi-preview
git status --short docs/images
```

It takes under a minute, costs no model time and downloads Hashi's latest release from GitHub. It must print two lines
with ✓, `vault unchanged`, the Hashi version and `2 written, 0 failed`. Look at both pictures before they are committed.
