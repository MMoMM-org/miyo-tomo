# Release notes

What changed in Tomo for you, newest first. How to run an update: [Setup → Updating an Instance](setup.md#updating-an-instance).

## January 2027: connect a note you already filed

`/connect` needs Tomo Hashi 0.36.0 or later. Update Hashi first, then Tomo.

- **`/connect` gives a filed note its place in your vault**: a parent MOC, an entry in that MOC, related notes and tags. Name the note, for example `/connect Okonomiyaki`.
- **You approve one list.** Each proposal comes with its reason and its exact place, and you can change or drop each one. A parent goes only when you choose to replace it. Related notes and tags are only added.
- **One conflict costs one change.** If you edit the note before you apply the set, Hashi refuses only the change that no longer fits.

See [Connect a note you already filed](workflows/connect.md).

## January 2027: no guessed inbox folder

- **`/inbox` stops when it cannot read your inbox folder from `vault-config.yaml`**, and says what to do. Before, it could take the whole vault as your inbox. See [/inbox Does Not Know Your Inbox Folder](troubleshooting.md#inbox-does-not-know-your-inbox-folder).

## January 2027: runs saved in Hashi

Update Tomo Hashi to 0.37.1 for the first and the last point. An older Hashi from 0.36.0 on keeps working as before.

- **A run you save in Hashi's Suggestions Editor without changing anything now counts.** Before, Tomo built an instruction set without your decisions.
- **Tomo skips a run saved in Hashi whose `.json` file is missing or damaged**, and says so. Before, it built a set without your decisions.
- **A link for a new section of a MOC no longer joins a heading you cannot see**, for example one inside a `%%` comment. Hashi writes a visible heading instead.

## January 2027: links go to the MOC you named

- **A link no longer lands in a MOC whose name only contains the one you chose**, for example in `Mental Health (MOC)` instead of `Health (MOC)`. If there is no MOC of that name, Tomo leaves the link out and names it in the instruction set. Upper and lower case do not matter.
- The same holds for the members of a new MOC and for a template you name without its folder.

## December 2026: your edits survive an instruction set

This version needs Tomo Hashi 0.36.0 or later. Read [How to update](#how-to-update) first: the order matters.

### What is new

- **Your edits stay.** You can edit a note after Tomo read it and before you apply the instruction set. When a change replaces text or deletes a note, Hashi compares first. If the text differs, it keeps yours and refuses that one change. The others are applied, except those that need the refused one.
- **You decide a refused change in Hashi**, with **Apply anyway** or **Drop**. See [Hashi Refused a Change Because the Note Changed](troubleshooting.md#hashi-refused-a-change-because-the-note-changed).
- **Suggestions show the current value of a tracker**, for example `6` (currently `7`), so you see what a tick replaces.
- **An inbox note is deleted only when Tomo is certain about its text.** Otherwise it stays, and the instruction set names it under "Not deleted".
- **`Keep source files` also counts at a suggestion you do not approve.** Before, an accepted line for the daily note or another suggestion you approved still had the inbox note deleted.
- **A note that cannot be filed gets no link in a MOC**, so no MOC links to the wrong note.
- **The merged text of [tagged notes](workflows/inbox.md#tagged-notes-from-miyo-tools) goes in as you approved it, and once.** Text of an earlier or a later run could take its place.
- **You can write your own lines into a suggestions document.** A heading such as `## Notes` or a task such as `- [x] Approved the budget` no longer takes a tick away, approves the document or stops `/inbox`.
- **The suggestions document says what an accepted entry for the daily note does:** it deletes the inbox note, also when you decline the suggestion made from it. `Keep source files` keeps the note.
- **`Delete [[…]]` below the daily entries now works.** Tick it to delete an outdated inbox note without accepting any of its entries. The box exists only in the suggestions document: once you have saved the run in Hashi's Suggestions Editor, a tick there has no effect.
- **`/inbox` no longer stops without an instruction set** when Tomo made two notes from one inbox note and you tick `Keep source files` at only one of them, or when the place of the second one is taken. It also stopped when two tagged notes in two folders of the inbox had the same name.
- **`/review` asks before it replaces a block you edited.**
- **`/review` offers a review again** when its instruction set was refused or applied only in part. The new set holds what is missing, and `Discard` ends the review.
- **The port for the sign-in inside the container** (`--auth-port`) can be reached from your own machine only.

Audio files and attachments are not compared. What is protected and what is not: [Process inbox items → If you edit a note before you apply](workflows/inbox.md#if-you-edit-a-note-before-you-apply).

### How to update

1. Apply the instruction sets that wait in your inbox, with the Hashi you have now.
2. Update Tomo Hashi to 0.36.0.
3. Update Tomo.

Build no new instruction set between steps 2 and 3. If you update Tomo first, your older Hashi applies nothing of a set that carries the new checks.

### Instruction sets from before the update

Hashi 0.36.0 refuses a set from before the update as a whole when it deletes an inbox note, replaces an `up::` or `related::` line or an earlier block of a `/review`, or sets a tracker value. A tracker that is a checkbox does not count: it has no value to compare. It says `This set predates the guard update — have Tomo rebuild it`. Nothing in your vault was changed.

- A set without such a change is applied as usual.
- A set that is older still, from a Tomo without `/amend`, is applied as before, without the new checks.
- A suggestions document from before the update stays valid. If the daily note holds a tracker value that the document does not show, Tomo leaves that tracker out and names it under "Not changed". The merged text for its [tagged notes](workflows/inbox.md#tagged-notes-from-miyo-tools) is inserted only until Tomo has written a newer suggestions document. After that Tomo names it there too, and `/inbox` suggests it again.

### Rebuild a set that was refused

Update Tomo first, then follow the steps for the command that built the set. If a part of the set was applied before the update, do not rebuild it, unless it is from `/review`: carry out the rest by hand with the readable instructions.

**A set from an inbox suggestions document**

1. Note the date and time at the start of the set's names, for example `2026-12-20_0900`: you need them in step 4. Then delete both files of the set, the `_instructions.md` and the `_instructions.json`. Keep the suggestions document and the inbox notes.
2. Delete the other suggestions documents you are done with. `/inbox --pass2` builds a set for every approved suggestions document that has none.
3. Run `/inbox --pass2`. A plain `/inbox` does not build a second set from the same document.
4. Delete the note copies of the old set. They are still in your inbox, and their names start with the date and time you noted.

**A set from a `/garden-audit` report or a `/moc-propose` proposal**

Tomo builds a set from such a document only once.

1. Note the date and time at the start of the set's names: you need them in step 2. For a proposal, note its **Trigger** line as well. Then delete both files of the set, and the report or proposal with its `.json` file if it has one.
2. Delete the new MOC of the old set, if there is one. It still waits in your inbox, and its name starts with the date and time you noted.
3. Run `/garden-audit audit` again, or `/moc-propose` with the same words as before, for example `/moc-propose around:Health MOC`. The **Trigger** line shows them: `scan` means that there were none, and `free-text:` is not one of them.
4. Tick what you want in the new document, `Approved` in a report or `Accept` in a proposal included, and run `/inbox`.

**A set from `/note`**

The new note is finished and waits in your inbox. Move it by hand to the place the readable instructions name, then delete the source note yourself. Its property `tomo` stays when you move it yourself; you can remove it. Delete both files of the set afterwards.

**A delivered `/review`**

Keep the review document: Tomo builds the new set from it, with your edits. What your note already holds unchanged is not sent again.

1. Delete both files of the set. Their names start with the period, for example `2026-W13_review_instructions.json`.
2. Run `/review`. Tomo offers this review again: choose `Continue`.
3. Tomo asks for each of its earlier blocks whether to keep or replace it, because it has no record of them yet. Choose replace, unless you edited the block and want to keep it.
4. Choose `Deliver` and apply the new set in Hashi.

A set from `/amend` is not refused for its age.

### Inbox notes Tomo read before the update

Tomo has no record of the text it read in them. It deletes such a note only when a filed note holds the whole text. It keeps the others and names them under "Not deleted". Check them, then delete them yourself.
