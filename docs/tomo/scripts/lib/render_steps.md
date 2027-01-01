# WHY: lib/render_steps.py

> Rationale for decisions in `tomo/scripts/lib/render_steps.py` (spec 052 T4.5, PRD F2-AC1, F5-AC2, F5-AC3).
> The order, the conditions and the general rules of `instructions.md` for a user who works by hand.

## WHY the Steps of a File Need More Than Their Own Words

Every entry was right on its own, and a user who followed the whole file still got another vault. The steps change each
other's notes. Hashi deals with that while it runs a set: it runs the actions by kind, takes over what the set itself
changed at a guarded place (its `expectationLedger.ts`), counts what is there already as done, and withholds what
depends on an action that failed. By hand there is only the file. It has to say these things, or be written so that they
do not come up.

## WHY the Links Stand in Another Order Than Their Ids

`/garden-audit` can unlink `[[Lost]]` in a note (I01) and give the same note a parent (I03). In the order of the ids the
user unlinks first, and I03 then says: "If it does not read `up:: [[Gone]], [[Lost]]`, change nothing". The user stops,
although they changed nothing.

Two other answers were tried and left:

- "… and no step above has changed it": then a user who did edit the line, and also took the step above, goes on and
  loses the edit. Hashi refuses there. It is the loss spec 052 is about.
- The text the line has after the steps above: right only for a user who took all of them.

With the relationship line first, the file names the line as Tomo read it, and that is how it reads. The new line holds
the result of the later fix already (`garden_relationship_lines` builds it so), and the later fix finds nothing left to
do there.

Everything else in "MOC Links" stands in Hashi's order (`kindOrder.ts`), for the same reason. An entry in a MOC can name
the last line of that MOC as its place. When that line is a dead link or the parent line, a fix taken first makes it
unfindable. A broken parent that is a dead link too leaves the line with its comma; unlinked first, its name stays there
as text.

A relationship line that is missing is an `insert_under_marker`. It stands among the links since then, because the
change of the other line can depend on it: the old parent has to be on `related::` before `up::` loses it.

WHY not the whole file in Hashi's order: within "Daily Updates" the entries of one day belong together, and within
"Tag-Handler Updates" the sections of a review stand as the user mapped them. No step there changes the place of
another.

## WHY "Only if step I01 is done"

An action that depends on others names them in `depends_on`, and Hashi withholds it when one of them was not carried out.
The file did not say so. A daily note without the tracker, a value entered since, or a place that is taken: the entry
said "change nothing", and further down the file told the user to delete the source all the same. What the entry was
to carry over was then nowhere.

WHY "is done" and not "if you did": Hashi can have applied a part of the set. It ticks the boxes of what it did, and a
user who goes on by hand has not done those steps, but they are done.

WHY right below the box: a condition behind the change is read when the change is made.

WHY the ids in order: `depends_on` lists them as they were found, and `I10, I09` reads like a mistake.

## WHY the File Begins With a Rule

It says once what holds for every entry:

- **From the top to the bottom.** The order carries meaning now.
- **What is there already is done.** Hashi skips such an action and counts it as carried out. Without the rule a MOC that
  names a planned note gets its line twice, and the source of a tracker the user has set in the meantime is kept.
- **What cannot or must not be done leaves its box empty.** The conditions refer to the boxes. A place that is missing or
  taken is what Hashi reports as failed.

WHY not in each entry: it would be the same three sentences again and again. A set without actions has no rule, for
example the file of a review that was withdrawn.

## Known Limits

- A link in a note can be rewritten by Obsidian when a file is moved, and then the line no longer reads as the file says.
  The user stops, which loses nothing. Hashi takes over a change of link targets alone.
- An entry that stands in the MOC while the line it was to go after is gone: Hashi looks for the line first and reports a
  failure, the user ticks the box. Nothing depends on it.
- A dead link that stands in the properties only: neither changes anything, but Hashi reports a failure.
- `edit_note_text` is no longer sent by any command. Its words are the old ones.
- A note that is moved by hand keeps the property `tomo`. It has no effect outside the inbox, because Tomo looks for it
  there only, and `docs/release-notes.md` and `docs/instructions-json.md` say that it can go.

`tests/test_052_sets_by_hand.py` takes whole sets from the real producers, follows their files by the words
(`tests/by_hand_kit.py`) and compares notes and ticked boxes with what Hashi made of the same set.
