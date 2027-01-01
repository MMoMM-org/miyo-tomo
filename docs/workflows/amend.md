# Change a note you already filed

`/amend` changes one section of a note that is already filed in your vault: it adds text under a heading or replaces the text under it. You can type `/amend` with your request, or just ask in plain words, for example "add a section on the origin of the diagram under 'Background' in my ikigai note". Like the rest of Tomo it only proposes: an instruction set and its readable instructions file land in your inbox, and the note itself changes only when you apply the set in Tomo Hashi.

## Before you start

Update Tomo Hashi to 0.36.0 first: when your section changed in the meantime, that version lets you decide in Hashi, while an older one can only refuse the change.

Tomo can only change a note its Kado key can read. Tomo itself writes only to your inbox, so the key needs no write access anywhere else; see [Setup → Kado Connection](../setup.md#4-kado-connection) for the recommended write scope.

## Ask for a change

Tomo needs three things: the note, the heading, and whether to add or replace. It asks in plain text for exactly what your request leaves out, and writes nothing until it has them. If you name a note without its vault path, Tomo asks you for the path. Notes in your inbox are not changed this way; use `/inbox` or `/note` for them.

If an earlier `/amend` was interrupted, Tomo first shows that draft by note, heading and time, and offers to resume or drop it.

Tomo drafts the new text in the language of the note, asks and replies in the language you write in, and keeps the note's headings exactly as they are.

## Two kinds of change

- **Add.** An addition goes at the end of the heading's section, or directly above the heading; the end of the section is the default. Say "above the heading" when you want it there.
- **Replace.** A replacement replaces the heading's whole section, its subsections included. Tomo records a fingerprint of the section as it read it, and Tomo Hashi applies the replacement only if the section is still exactly the same; your own later edits are never overwritten.

## The draft and your approval

Tomo shows the change as it will read in the note: the target note, the heading, where the text goes, the two inbox files it will write, and the section with the new lines marked `+` and, for a replacement, the removed lines marked `-`. You answer Deliver, Change something or Abort.

- **Change something** shows the whole revised section again before asking again.
- **Abort** discards the draft; nothing reaches the inbox or the vault.
- The draft also opens in a side pane beside the conversation, titled "Amend draft", on a wide enough terminal; `/note-draft` opens it at any time (see [the draft side pane](note.md#the-draft-side-pane)). If you cannot see the draft, say "show me the draft" and Tomo prints it as text.

After delivery Tomo names both inbox files, the note and the heading. The next step is yours: review and apply the set in Tomo Hashi.

## What Tomo refuses

For each of these Tomo says why and delivers nothing; where a different note, heading or text cures it, it asks for one:

- The note lies in your inbox: inbox notes are changed through `/inbox` or `/note`.
- Tomo could not read the note: it may not exist, or your Kado key may lack read access.
- The heading is not in the note: Tomo lists the note's headings to choose from.
- The heading appears more than once: Tomo lists each one with its level and uses none of them.
- The heading contains Templater syntax.
- The section holds the markers of a `/review` section: change it through `/review`.
- Replacing is not available with an older instruction format: Tomo offers to add instead.
- The new text is blank, or already in the note word for word.
- The new text holds a heading at the level of the target heading or above, or a code block that is not closed.
- The new text contains Templater syntax. Templater syntax cannot be amended into a note, the same limit as `/note`.

At delivery Tomo reads the note again, so a few refusals come only then:

- The note changed after Tomo drafted the change: nothing is delivered, and Tomo offers to draft again from the current note.
- The new text already appears elsewhere in the note: nothing is delivered.
- The note changed after part of the set already reached your inbox: Tomo offers only to drop the draft and names the files that landed, or asks you to check the inbox for files starting with the draft's name.
- Tomo could not read the note again at delivery: nothing is written, and Tomo offers to retry later or to drop the draft; if part of the set reached your inbox in an earlier attempt, Tomo says so.
- The draft changed after you approved it: nothing is delivered, and Tomo shows the new draft for approval again.
- A file of that name is already in your inbox: Tomo overwrites nothing and offers to rename or abort; once part of the set has landed, it offers only to drop the draft and names the file that landed, or asks you to check the inbox for files starting with the draft's name.
- A delivery step fails: Tomo keeps the draft and says which step failed, and the next `/amend` offers to resume it.
- Kado cannot be reached or refuses Tomo's key: Tomo says so, writes nothing and keeps the draft.

And when you apply the set:

- Tomo Hashi refuses a replacement whose section changed after Tomo read it: it writes nothing to the note and names the note and the heading. You decide in Hashi's Instruction Fixer: **Apply anyway** replaces the section with Tomo's text, **Drop** keeps yours. See [Troubleshooting → Hashi Refused a Change](../troubleshooting.md#hashi-refused-a-change-because-the-note-changed).

## Discard a delivered set

Before you apply it, delete the instruction set and its readable instructions file from the inbox; the note has not changed.

After you applied it, the change is in the note: take the added text out by hand, and for a replacement restore the old text from Obsidian's File recovery or your backup, because the set holds no copy of it.

## Where the note's text rests

What `/amend` sends to the model and where that text rests until the run ends is in [PRIVACY.md](../../PRIVACY.md#where-read-content-rests).
