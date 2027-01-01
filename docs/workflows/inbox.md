# Process inbox items

This is the day-to-day loop. When new items have landed in your inbox folder (voice memos, web clips, quick captures, anything ready for triage), run:

```
/inbox
```

`/inbox` runs the **2-pass workflow**:

1. **Pass 1 — Suggestions.** Analysts read each captured item and propose what should happen to it: classification, tags, MOC links, target folder. The result is a markdown suggestions document at `<inbox>/<YYYY-MM-DD_HHMM>_suggestions.md`. Nothing is moved or rewritten in the vault yet.
2. **You review and approve.** Open the suggestions doc. Each suggestion has an `Approve` checkbox and a `Keep source files` checkbox (tick it to leave the original notes in place); flip the boxes you want, then check the top-level `[x] Approved` header when ready.

    ![The suggestions document in Obsidian: the Approved box at the top, a summary of three items, then suggestions S01 and S02, each with its source, proposed name, template, location, MOC link, new tags, an Approve checkbox and a Keep source files checkbox.](../images/inbox-suggestions.png)

    Entries for your daily notes stand at the top, each with its own `Accept` checkbox. Once you accept an entry, the inbox note it came from is deleted when you apply, also when you decline the suggestion made from that note. To keep the note, tick `Keep source files` at its suggestion. If you decline a suggestion but accept the link to it for the daily note, the link leads nowhere. If a note is outdated and you want none of its entries, tick `Delete [[…]]` below them instead: the note is deleted and nothing is written into the daily note. The note stays in your inbox when you accept none of its entries, do not tick `Delete` and approve no suggestion made from it. The `Delete` box exists only in the suggestions document: once you have saved the run in Tomo Hashi's Suggestions Editor, a tick there has no effect.

3. **Pass 2 — Instructions.** Tomo expands the approved suggestions into a concrete instruction set, one action per change, such as moving a new note into its folder or adding a link to a MOC. It runs automatically when `/inbox` next sees an approved suggestions doc — or force it with `/inbox --pass2`.

    ![The instruction set in Obsidian: under New Files, MOC Links and Source Deletions, numbered actions I01 to I06, each with an Applied checkbox and the paths, link target or line it needs.](../images/inbox-instructions.png)

4. **Apply the actions.** Tomo doesn't write outside the inbox; this step is yours. Two paths:
    - **Manually**: open the instruction set in Obsidian, perform each action yourself (move the note, add the link, set the tracker), tick `[x] Applied` per action.
    - **Via Tomo Hashi**: run the instruction-set executor in [Tomo Hashi](https://github.com/MMoMM-org/miyo-tomo-hashi) on the file. One run carries out all actions: you approved them in step 2, so Hashi does not ask for each one. Its setting **Execution mode** decides what you see. **Confirm before run**, the default, lists the actions and waits for **Execute**. **Auto-run with preview** starts at once and shows the progress. **Silent** only shows a notice at the end.

    ![Tomo Hashi's preview of the same instruction set: one file with seven actions, each row a status symbol, the action number, its kind (move_note, link_to_moc, delete_source, skip) and its target, above the line that the preview is informational and the Execute and Cancel buttons.](../images/inbox-hashi-preview.png)

5. **Clean up when you're ready.** An applied instruction set and the suggestions doc it came from **stay in your inbox**, and so do abandoned ones you never approved. Tomo never removes them. Hashi removes them only if you turn on its setting **Clean up after full apply**, which is off by default. Nothing re-processes them in the meantime: re-running `/inbox` reports `idle` with the reason *"All approved items already covered by existing instructions"*.

    **One thing to know if you do delete them: delete the pair, not just one half.** The leftover instruction set is what records that the work is done. If you remove it and leave its approved suggestions doc behind, a plain `/inbox` stays idle, but the next `/inbox --pass2` builds the instruction set again. Deleting both, or neither, is always safe.

> **Two surfaces, one rule.** You can review and edit a run two ways: directly
> in the suggestions document, or in [Tomo Hashi](https://github.com/MMoMM-org/miyo-tomo-hashi)'s
> structured Suggestions Editor. Both work on the same run. Once you've saved
> that run in the editor, the editor's values are what Pass 2 uses for the
> whole run — not the markdown, even for fields you left untouched in the
> editor. Saving without a change counts too, from Tomo Hashi 0.37.0 on. Keep the
> `.json` file beside the document: without it Tomo skips the run and says so.
> Don't go back and edit the markdown for that run afterwards; the
> edit is dropped, not merged in. If a run produced a second suggestions
> document, Tomo needs both saved in the editor — otherwise it uses the
> markdown for the whole run instead, and Pass 2 says so when that happens.
> If you haven't opened the editor for a run at all, the suggestions document
> is what counts, which is why editing it directly and running `/inbox
> --pass2 --force` works the way the rest of this page describes.

`/inbox` is auto-resumable: there is no state you have to track. Each run it re-reads the inbox from the vault, works out what changed, and does the next step — run Pass 1, run Pass 2, transcribe audio, or report idle. You just keep running `/inbox`.

## If you edit a note before you apply

You can go on working in your notes while an instruction set waits. For a change that replaces text or deletes a note, Tomo writes into the set what it read, and Tomo Hashi compares that with the note right before it writes. Where the two differ, Hashi keeps your text, refuses that one change and applies the rest. Changes that only add an entry, such as a MOC link or a log line, or that take out or redirect one link, are not compared: they work on the note as it stands then and leave the rest of it alone. A new `up::` or `related::` line is checked: Hashi refuses it when the note has one by now.

| What you changed | What happens when you apply |
|---|---|
| The `up::` or `related::` line of a note | The line stays as you left it. If you added such a line where there was none, no second one is written. |
| A tracker value in a daily note | Your value stays. |
| The text of an inbox note that is to be deleted | The note is kept. |

For the inbox note, only its text counts. Changes to the frontmatter alone, or to spaces and blank lines at the end, do not keep it. If you edited it before Tomo built the set and the new note holds the edited text in full, it is deleted, because nothing gets lost.

A refusal also protects what builds on it. A note that cannot be moved, for example because its place was taken meanwhile, gets no link in any MOC, and its inbox note is kept.

The same check covers [review sections](review.md#if-you-edit-a-note-before-you-apply), [garden-audit fixes](garden-audit.md#if-you-edit-a-note-before-you-apply), the source of a [`/note`](note.md#if-you-edit-a-note-before-you-apply) and the section an [`/amend`](amend.md#what-tomo-refuses) replaces.

**How to decide a refusal.** You decide in Tomo Hashi's Instruction Fixer; a new `/inbox` run is not needed. It shows your current text beside Tomo's proposal:

- **Apply anyway** makes this one change after all. For an inbox note that means: the note is deleted, with the text you added.
- **Drop** keeps your text. The change is not tried again, and changes that need it are skipped too.

Step by step: [Troubleshooting → Hashi Refused a Change](../troubleshooting.md#hashi-refused-a-change-because-the-note-changed).

**Tracker values you already have.** When the daily note already holds another value, the suggestion shows both, for example `6` (currently `7`), and is not ticked. Tick **Accept** only if you want to replace your value. `(no value yet)` means that nothing gets replaced. `(current value unknown)` means that Tomo could not tell. A value that is already right is not proposed again.

**What is not covered:**

- **Audio files and attachments.** Hashi has no text to compare there and deletes such a file without a check.
- **Trackers that are a checkbox.** A box is ticked or not, so no value can get lost.
- **An edit in the same moment.** A change that reaches the note within the milliseconds in which Hashi itself writes or deletes can be missed.
- **Text that is not saved yet.** Hashi can compare only what Obsidian has saved. After you typed in an open note, wait about two seconds before you apply.
- **Tomo's own documents.** With **Clean up after full apply** turned on, Hashi removes the suggestions document and the instruction set after the last change, without checking whether you edited them. They go where Obsidian's **Deleted files** setting sends them; that can be for good.
- **Changes you make by hand.** If you follow the readable instructions yourself, nothing compares for you: look at the note before you replace or delete something.

## When an attachment's name is already taken

If an inbox note embeds a file — a scan, a photo, a PDF — Tomo files that file
into your attachments folder alongside the note. When a file of that name is
**already there**, Tomo does not guess. Pass 1 adds an **Attachment Conflicts**
section to the suggestions document, above the suggestions, and you decide.

Each entry names the file, the destination that is occupied, and which of your
notes embeds it. It also tells you whether the two files are actually the same:

| What it says | What it means |
|---|---|
| A different file already holds this name | Two unrelated files, one name. Renaming keeps both. |
| This is the same file already in the vault | You already have it. Renaming would leave you with two copies. |
| The files could not be compared | Tomo could not read one of them — look before you accept the rename. |

Three remedies, one per entry. **Rename is pre-ticked** — it is the only one
that files the attachment successfully in every case:

- **Rename** — files it under a computed free name (`karte (2).png`), and
  rewrites the embed in your note to match, so the note keeps working. Under
  the Rename line sits a **Folder** line, pre-filled with the folder the
  occupied name lives in. You can change either one before you apply:
    - **The name is yours to change**: type over the text between the
      backticks on the Rename line. Tomo files it under what you typed instead
      of the computed one. If Pass 1 couldn't find a free name at all, the
      backticks start out **empty** — type a name there yourself.
    - **The folder is yours to change**: type over the text between the
      backticks on the Folder line, for example to file the map into your maps
      folder where nothing is called `karte.png`. A folder that doesn't exist
      yet is fine; Pass 2 says it "will be created on apply". Leave the line
      alone and the folder stays as it is. The Folder line only counts while
      Rename is ticked.
    - A folder never goes into the Rename line. Typing `maps/karte.png` there
      is refused as a path — use the Folder line.
  (You can set the name and folder in Tomo Hashi's Suggestions Editor instead
  of the markdown, too — see "Two surfaces, one rule" above: if this run
  produced a second suggestions document, save that one in the editor too, or
  your typed values are dropped in favour of the markdown. In the editor you
  pick the folder from your existing folders — the inbox is not offered — so a
  folder that does not exist yet, or one Pass 2 refuses, can only come from
  the Folder line in the markdown.) [#185](https://github.com/MMoMM-org/miyo-tomo/issues/185)
- **Keep in inbox** — leaves the file where it is. The note is still filed; only
  the file stays behind.
- **Ignore** — sends the move anyway. It will be refused unless you free the
  name yourself before applying.

> **When the comparison says it is the same file**, the pre-ticked Rename gives
> you a second copy of something you already have. Tick **Keep in inbox**
> instead if you would rather not file it at all.

**Keep in inbox or Ignore still file the note.** They hold back the *file*,
not the note — so the filed note will point at a file that is still sitting in
your inbox. That reference still works; it just reaches backwards. Tomo says
so in the instruction set, both on the action and in its summary. **A typed
name that Pass 2 refuses is the one exception** — it holds back the note as
well; see below.

**A typed name or folder is checked, never corrected.** Tomo doesn't guess at
what you meant by swapping out a character — it either files exactly what you
typed, or refuses it outright. (Tomo Hashi's editor is different: when you
type something there that the markdown would refuse, the editor cleans the
name up for you, visibly, before it saves. Tomo itself never does.)

A typed **name** is refused when it is:

- **blank** — empty, or nothing but whitespace,
- **a path, not a plain filename** — it contains `/`,
- **padded** — it starts or ends with a space or other whitespace such as a tab,
- **unsafe** — it contains a control character, `{{` or `<%`,
- **carrying a character your vault forbids** — any of `\` `:` `*` `?` `"` `<` `>` `|`,
- **carrying a character that breaks links** — any of `#` `^` `[` `]`.

A typed **folder** is refused when it is:

- **blank**, or the line is damaged so it no longer holds exactly one folder in
  backticks,
- **leaving the vault** — it starts with `/`, `~` or `./`, uses `\`, starts
  with a drive letter such as `C:`, or contains a `.` or `..` segment,
- **holding an empty part** — it contains `//`,
- **padded** — a part of the path starts or ends with a space or other
  whitespace such as a tab,
- **ending in `/`**,
- **unsafe** — a control character, `{{` or `<%`,
- **carrying a forbidden character** — any of `:` `*` `?` `"` `<` `>` `|`,
- **carrying a link-breaking character** — any of `#` `^` `[` `]`,
- **the inbox itself, or inside it** — the next run would read the file as
  inbox material again. Upper/lower case and Unicode form are ignored in this
  check, so `100 inbox/x` is refused too when your inbox is `100 Inbox`.

"That name is already taken" is deliberately not one of these reasons — Tomo
checks that separately, against the vault, and reports it as described next.

**When a typed name or folder is refused, the attachment isn't filed — and
neither is any note in this run that embeds it.** Both stay behind in your
inbox: the instruction set lists them under "Attachments still in the inbox",
and Pass 2 reports them in your terminal too. To fix it, correct the name or
folder in the suggestions document, then:

- **before you apply:** run `/inbox --pass2 --force`;
- **after you applied:** run `/inbox --recover`. The attachment and its notes
  are still in the inbox, and the re-run proposes the default name or folder
  again. It offers your choice again only if the target is still taken; if the
  target is free, the attachment is simply filed there.

**What Pass 2 tells you about the target.** Pass 2 looks at the vault for the
final path before it writes the move. An occupied target is reported under
"Attachments still in the inbox", because no move is written for it; the other
findings sit in the block of the move that is written:

- **occupied** — something is already at that path (a file, a folder, or a
  file that differs only in upper/lower case). The attachment is not filed over
  it and stays in the inbox together with the note. Free the target in the
  vault, or pick another name or folder, and run `/inbox --pass2 --force`
  before you apply (`/inbox --recover` after).
- **not checked** — the vault did not answer for that path, so Tomo cannot say
  whether it is free. The move is still written, and you can apply it as it is;
  if it fails, the attachment and its note stay in the inbox. To be sure
  first, look in the vault for the path named in the message.
- **will be created on apply** — the folder you typed on the Folder line
  doesn't exist yet. Nothing to do.
- **Embed written with path** — another file in your vault has the same name,
  so the note links to the file by its full path instead of the bare name. The
  link works the same; the longer form is what keeps it pointing at the right
  file. [#185](https://github.com/MMoMM-org/miyo-tomo/issues/185)

To change your mind after Pass 2 has run but before you apply: tick a different
remedy in the suggestions document, then run `/inbox --pass2 --force`.

## Tagged notes from MiYo tools

If you use [Tomo Tsukai](https://github.com/MMoMM-org/miyo-tomo-tsukai) or another MiYo tool that tags inbox notes with `MiYo/<Feature>/…`, and you have a matching handler registered, `/inbox` groups all such captures for the same target into **one** merged suggestion rather than surfacing them individually. You review and approve it the same way you would any other suggestion. No special command is needed — the grouping happens automatically during Pass 1.

To register or edit a handler, use **`/tomo-tag-handler-wizard`**. See [Configuration → Tag-handler framework](../configuration.md#configtag-handlers--tag-handler-framework) for the full reference.

## Force Atomic Note

Tomo doesn't turn every item into a note. Small items often become a daily-log entry or a suggestion with no note attached. If you want a standalone note anyway, tick **Force Atomic Note** on that item. The box appears on items Tomo chose not to promote and under each log entry.

1. Tick **Force Atomic Note** and `Approved` in the suggestions document, then run `/inbox`.
2. Tomo analyses those items in full and writes a second document, `<inbox>/<YYYY-MM-DD_HHMM>_suggestions-fan.md`.
3. Review that document, tick its `Approved` box, and run `/inbox` again.

Pass 2 then builds one instruction set from both documents.

## What a re-run redoes (and what it leaves alone)

Each `/inbox` does **one step**, and prefers finishing in-flight work over new intake. The common situations:

- **New note dropped** → Pass 1 suggests it.
- **You approved a suggestions doc** → Pass 2 synthesises its instructions.
- **You re-run after applying** → Tomo sees the work is already done (an instruction set covers it, unchanged) and stays **idle** — it will *not* re-render a duplicate.
- **You edited an approved suggestions doc** after its instructions were generated → a plain `/inbox` stays idle; `/inbox --pass2` detects the change and re-synthesises just that one.
- **Approved work pending *and* a new note** → Pass 2 runs first (finish the batch); the new note is suggested on your next run. Want to intake the new note now instead? `/inbox --pass1`.

Tomo only treats a doc as "changed" when its **body** changes (your edits) — its own bookkeeping (marking a doc approved) never counts as a change.

## Forcing a phase

| Command | Does |
|---------|------|
| `/inbox --pass1` | Suggest new sources now (even if Pass 2 work is pending) |
| `/inbox --pass2` | Synthesise only what's changed or not yet done |
| `/inbox --pass2 --force` | Re-synthesise **all** approved docs, ignoring "already done" |
| `/inbox --pass1 --force` | Re-suggest **everything**, including already-captured items |
| `/inbox --force` | Full rebuild — re-suggest, then re-synthesise everything |

`--force` is a modifier you add to a phase (or use alone for a full rebuild). For the decision logic in detail, see [Inbox Change Detection & Pass Routing](../XDD/reference/tier-2/workflows/inbox-change-detection.md) (with flowchart).
