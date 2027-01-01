# Review a week, month or quarter

`/review` looks back on a finished week, month or quarter from your daily notes. It reads the sections, trackers and tasks of every day in the period, however long the period is (a quarter also reads its monthly notes). It also follows up what your previous review left open. Then it writes a review document to your inbox where you keep, edit or drop each item. Like the rest of Tomo it only proposes: the approved items reach your weekly, monthly or quarterly note when you apply the instruction set in [Tomo Hashi](https://github.com/MMoMM-org/miyo-tomo-hashi), or by hand.

A review runs in two passes, like `/inbox`:

1. **Pass 1:** `/review` reads the period and writes the review document.
2. **You edit and approve:** keep, change, untick or add items in Obsidian, then tick `Approved`.
3. **Pass 2:** run `/review` again. Tomo shows what lands where, and on Deliver writes the instruction set.

## Start a review

| You type | Tomo reviews |
|---|---|
| `/review` | The last finished week |
| `/review week`, `/review month`, `/review quarter` | The last finished week, month or quarter |
| `/review 2026-W13` or `/review W13` | That week |
| `/review 2026-03` or `/review M03` | That month |
| `/review 2026-Q1` or `/review Q1` | That quarter |
| `/review @<periodic note>` | The period of a weekly, monthly or quarterly note you pick with `@` |
| `/review setup` | No period: walks through the setup for week, month and quarter in turn |

Only finished periods can be reviewed; for a period still running, Tomo names the last finished one. When you leave out the year, Tomo says which year it chose.

Tomo reads your daily notes from the daily notes folder of your concept mapping ([Setup → Concept Mapping](../setup.md#3-concept-mapping)). Without one, `/review` stops before reading.

## The setup

The first review of a kind (week, month or quarter) starts with its setup. `/review setup` runs it again for all three. Tomo proposes, from what it finds in your vault:

- the folder and the name format of your weekly, monthly or quarterly notes
- the template a new periodic note is built from. Pick one of the listed notes, type a name, or choose `0` for none, which gives a plain note with a title and the review section
- on which day your week starts and which week counts as week 1, asked only when your notes do not show it
- the heading the review section goes under, its own section called "Tomo Review"
- the review language

Answer `Confirm`, `Correct` or `Abort`. Nothing is saved before you confirm. A kind you confirmed stays saved even when you abort a later one.

If your template does not start with a frontmatter block, Tomo asks whether to use it as it is or whether you create a Tomo variant next to it. See [Vault Compatibility](../vault-compatibility.md#templates-without-a-complete-frontmatter-block).

### Map your template's sections

When your template has headings of its own, such as "What went well" or "Goals for next week", the setup shows a table with one row per heading Tomo can fill. Each row has:

- a **description**: what to look for in the period's notes for this section. Tomo writes a first one, and you change it in your own words. A heading that looks ahead (goals, wishes, what to start or stop) gets a description asking for suggestions drawn from the period.
- **keywords**, at most 12, and **groups** (done, open, themes, growth; a month also "only in the weekly reviews" and "in no weekly review", a quarter the same for its monthly reviews)
- the **placement**: before the heading's text, right under the heading, or at the end of its text
- a **cap**: at most this many items, from 1 to 30

To change a row, name it (`s2`, or its heading) and say what to change. You can also remove a row, add one of the listed headings, or mark a heading **off-limits**, alone or with its sub-sections. Tomo never writes into an off-limits section.

Some headings cannot be mapped, and the table says why: the heading holds Templater code or a link, it repeats under headings that change every period, it is off-limits, or it holds only automatic content. A heading with only automatic content can still get an analysis row whose items go into the "Tomo Review" section.

Without a mapping the review goes into the "Tomo Review" section only.

## Pass 1: the review document

Tomo first shows what it read: one line per day, and the notes it could not read. When no daily note of the period holds content, it stops and writes nothing. If Kado answers with nothing for a folder, Tomo says that the Kado key may not reach it, not that the folder is empty.

The review document lands in your inbox. At the top, a callout names the previous reviews that were followed up and any week that could not be read, then the `- [ ] Approved` box. Below it the items, grouped:

- **Done**, **Open**, **Recurring themes**
- **Vault growth**: the notes created in the period, by folder
- **Habits**: your trackers as counts and averages, when they hold values for the period
- for a month, **Only in the weekly reviews** and **Not in the weekly reviews**; for a quarter, the same against its monthly reviews
- with a mapping, one group per mapped section

![A weekly review document in Obsidian: a callout naming the target note and the previous review, the Approved box, then ticked items with links to their days under Done, Open, Recurring themes, Vault growth and Habits.](../images/review-document.png)

Every item links to the days it comes from. A recurring theme needs at least two different days. Every item starts ticked:

- untick or delete an item to leave it out
- edit its text
- add your own items
- tick `Approved` at the top when you are done

Then run `/review` again.

## What the marks of a review mean

A `/review` also reads your previous review notes — the previous week and the month before for a weekly review, the previous month and quarter for a monthly one, the previous quarter for a quarterly one — and follows up what they left open, intended or kept returning to. Each such item shows up in the review document with a mark after its text:

- `done (previous review)` — `erledigt (letzter Rückblick)` in a German review: a day of this period shows it done.
- `still open (previous review)` — `noch offen (letzter Rückblick)`: a day of this period shows it still open or only partly done; for a recurring theme, it came up again.
- `not mentioned again (previous review)` — `nicht mehr erwähnt (letzter Rückblick)`: no day of this period mentions it.

Other review languages use the English marks. A carried item links to the previous note it came from and to the days that show it. Treat it like every other item: keep it, edit it, untick or delete it. Only what the previous note holds now is followed up, so an item you dropped from that note is not carried again.

## Pass 2: preview and deliver

The second `/review` reads your edited document and counts what you kept, unticked, deleted and added. It then shows the plan before anything is written:

- the target note, and whether Tomo inserts the review section, replaces an earlier one, or creates the note
- the review section as it will read
- for each mapped section, where its items go and the lines that land there

Answer `Deliver` or `Abort`. To change something, edit the document and run `/review` again.

`Deliver` writes the instruction set and its readable instructions to your inbox. If the periodic note does not exist yet, the new note goes to the inbox too, and Hashi moves it into place. Apply the instruction set in Tomo Hashi, or by hand with the readable instructions.

How the result lands in your note:

- Items for a mapped section go between Tomo's own invisible markers. Your text around them stays untouched.
- A later delivery replaces Tomo's earlier block in that section. If you edited the block, or Tomo cannot tell whether you did, `/review` asks first whether to keep or replace it. Text outside the block is kept.
- When the note already holds Tomo's review section, a later delivery replaces it; it is not added to. If you edited the section, or Tomo cannot tell whether you did, `/review` asks first whether to keep or replace it. If you keep it, the new items meant for it do not land.
- Tomo cannot tell for a block it delivered before this check existed, or from another instance. It then asks once, and knows the block it delivers next.

When the preview cannot place a mapped section, it names it and asks what to do with that section. That happens when the heading is missing from the note, appears twice, or Tomo's earlier block in it is broken or was moved. You can leave the section out, put its items into the "Tomo Review" section, or, for a moved block, replace the block where it sits now.

## If you edit a note before you apply

You can go on editing your weekly, monthly or quarterly note while the instruction set waits. If you edited a block or the "Tomo Review" section since `/review` read the note, Hashi keeps it as it is, refuses that one change and applies the others. Your text outside Tomo's blocks is never compared and never changed.

You decide in Hashi's Instruction Fixer with **Apply anyway** or **Drop**; see [Troubleshooting → Hashi Refused a Change](../troubleshooting.md#hashi-refused-a-change-because-the-note-changed). **Apply anyway** replaces the whole block, your edits in it included.

If you apply by hand, nothing compares for you: look at the block before you replace it. What else is protected and what is not: [Process inbox items](inbox.md#if-you-edit-a-note-before-you-apply).

## Open reviews

A review stays open until every change in its instruction set is applied or dropped in Hashi. The next `/review` lists every open review first, before your new request:

| State | What you can do |
|---|---|
| Not delivered yet | `Continue` where you left off, `Start over` with a new read, `Discard`, or `Abort` |
| Delivered before, but its instruction set is partly applied or gone | The same choices. `Continue` builds a new set from your edited document with only what is missing in the note |
| Delivery failed part-way | `Resume` the delivery, or `Drop` it |
| Delivered | Nothing to do: the instruction set waits for Hashi, or for you to apply it by hand |
| Target note gone, or the move was refused because the note already existed | You decide in Obsidian |
| Finished | Tomo says every change was applied or dropped in Hashi |

`Discard` marks the document `discarded` and leaves the file in the inbox for you to delete. Tomo no longer offers it.

If Hashi refuses the whole instruction set, delete its two files, keep the review document and run `/review` again: nothing you approved or edited is lost. When an instruction set is gone, Tomo looks in your note to see whether it was applied. If it finds every block there unchanged, the review is finished and is not offered again. If you applied the set, changed a block and deleted the set before the next `/review`, Tomo cannot tell and offers the review once more: choose `Discard` when you are done with it.

A bare `/review` starts no new period while a review is listed. Name a period, such as `/review 2026-W13`, to start one anyway.

If a document is open in Obsidian with unsaved changes, Tomo stops and asks you to save it (Cmd+S) or close it, or to wait about two seconds for Obsidian's auto-save. A plugin that stamps notes on edit can cause this; see [Vault Compatibility](../vault-compatibility.md#plugins-that-stamp-open-notes). When this happens while you drop a review, run `/review` again afterwards and choose Drop. Every reason a write can be refused, and what you do for each: [Troubleshooting → Blocked Writes (Kado Conflicts)](../troubleshooting.md#blocked-writes-kado-conflicts).

## Where your journal content rests

A review reads your daily notes and journal entries in full. Copies of what the model read stay in the instance: the session transcripts and Tomo's working files. Treat the instance like your vault; see [Setup → Protect the instance like your vault](../setup.md#protect-the-instance-like-your-vault) and [PRIVACY.md → Where read content rests](../../PRIVACY.md#where-read-content-rests). To keep a folder out of every review, deny it in Kado.
