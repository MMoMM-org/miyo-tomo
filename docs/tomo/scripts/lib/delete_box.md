# WHY: lib/delete_box.py

> Rationale for decisions in `tomo/scripts/lib/delete_box.py` (spec 052 T5.6).
> The module reads the "Delete [[…]]" boxes below the daily entries of a suggestions document.

## WHY the Box Exists

A note that only feeds the daily note gets no section in the document, so there is no "Delete source" for it. An accepted
entry deletes the note, with or without the tick. The box is for the other case (owner, 2026-12-31): the note is outdated,
none of its entries is wanted, and it should go. Before spec 052 no script read it, and a tick did nothing.

## WHY a Record in `skipped`

The wish is the same as "Delete source" on a declined section. As the same record it gets the same `delete_source`, with
the same reason, and passes `certain_deletions` and the coverage check. A second way would need every check again.

The causes such a record can carry stand here together. `keep-ticked` (v0.2.1) is the parser's, for a declined suggestion with `Keep source files`.

## WHY Nothing When an Entry Is Accepted or a Note Is Made

The deletion is planned already and waits for what is taken from the note. A second one with an empty `depends_on` would not wait.

## WHY the Path Comes From the Structured Document

The link in the box is the user's to edit, and Obsidian rewrites it when a note is renamed. It says which note is meant, but a path is
only certain when the run recorded it. Without one the record has no `item_key`, nothing is deleted, and "Not deleted" says so.
The same holds when an accepted entry cannot be told apart from this note: the deletion would not wait for that entry.

## WHY the Box Counts Anywhere in the Document

The user can move it, for example to the entry it is about. Only a link to a note that was offered counts, so a task of the
user's about another note is none. The texts of tag handlers are taken out before, because they can hold any line.

With a word or a link behind it the line can be a task of the user's (`Delete [[Day]]'s pictures`) or the box with a remark (`Delete [[Day]]
outdated`). Tomo cannot tell which, so the note stays, and "Not deleted" says why (`text-behind`, v0.2.0). Before, a remark made the tick
vanish without a word. A second box without words decides first.

Any word or link counts, wherever it stands behind the link and also in brackets (v0.3.0): `Delete [[Day]], but not yet` and
`(after the talk)` deleted the note. It is the rule `Delete source` has (`suggestion_md.RE_WORD_OR_LINK`). A date of the Tasks plugin
has no word and changes nothing.

## WHY a Name Is Tried in Several Readings

A file name can hold `]`, `|` and `#`, which also end a link. Each reading is looked up among the offered notes.
With a second link on the line the text up to its end is only tried as a whole: cut at a `|` or `#` of the first link it
hid the words between the two (`Delete [[a/Day|Day]] once I finished [[Trip]]`).

## WHY "Force Atomic Note" Holds the Deletion Back

The user wants a note made from the source. Once it is made, its own deletion takes the source. If its proposal is not approved,
deleting the source would lose what the user asked for, so it stays with the cause `note-asked`.

An entry whose note is not known holds back every ticked box (v0.3.0). Its link ends at a `#`, `|` or `]` in the name, so for `C# and F#` the
box deleted the note although the user had asked for one of it.

## Limit: Hashi's Editor

The JSON file beside the document has no field for the box. A document saved in Hashi's editor is read from that file
alone, so a tick on the page then has no effect. A field needs a change of the shared schema.
