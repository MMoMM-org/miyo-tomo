# WHY: lib/daily_updates_doc.py

> Rationale for decisions in `tomo/scripts/lib/daily_updates_doc.py`.
> The module reads the Daily Notes Updates section of an approved suggestions
> document and restores each entry's `source_item_key` from the structured doc.

## Split Out of `suggestion-parser.py` (D-08, epic #25)

WHY: part of reducing the 3280-line parser to its own concern (Constitution L2).
The daily walker depends only on the shared line primitives (`lib/suggestion_md.py`).
`suggestion-parser.py` re-exports every name.

`item_keys_by_section_id` and `bind_section_item_key` stayed in the parser: they
bind keys to the per-item sections, not to daily entries.

The rationale for the identity recovery stays in `docs/tomo/scripts/suggestion-parser.md`:
"Daily-Entry Identity, Part 1" and "Part 2".

## The Current Value Is Cut Off First (spec 052)

WHY: a tracker line may end in what the daily note held, such as ``(currently `7`)``.
`tracker_proposals.split_current` takes that suffix off before `RE_DAILY_TRACKER_LINE` reads the
proposed value, so the value parses as it did before. An entry without a suffix gets no
`current_value` key.

## An Entry Belongs to the Note Its Source Line Names (spec 052 T5.5, v0.4.0)

WHY not by its text: the text is the user's to edit, and an edited entry lost its identity. Pass 2 then made up
`<inbox>/<name>.md`, which can be a namesake that nobody had approved, and deleted that one.

WHY the path first, then the name: the link holds the path as soon as two notes of a run share a name. A bare name counts
when one source of that day has it. Between namesakes the unchanged text decides, and nothing does when it was changed.

WHY not by position: the user may take rows out. A log link has no Source line, so its target decides, unless more rows
have it than were rendered: then the user made one of them. `keep_links` is asked for by the parser only, because the
renderer puts the parsed entries into the wire as they are, and its schema allows no further field.

## WHY a Log Link Is Compared With What Was Offered (spec 052 T5.5, v0.5.0)

The line is `- [[title]]`, and a title can hold characters that end a link. `- [[Plan [draft] two]]` was no link line at all:
the tick was lost without a word. `suggestions-render.py` joins the entries it reads to those it wrote by position, so in the
JSON file the next link of that day then had the source of the missing one. `[[C# and F#]]` was read as `C`.

So the caller hands over the notes the document offered (`linked_notes`), and such a line counts as it stands there. Any
other link line comes from the user or from a document whose structured file is gone. `#` and `|` end the name then, and
single brackets belong to it.

Not solved here: Obsidian itself cannot follow a link to a note with `#`, `|`, `^` or brackets in its name.

WHY the day ends at the next part only (v0.6.0), and what `Accept` with more words says: see `suggestion_md.md`. One limit
is left: a line of the user's in the form of an entry (`- 10:00 — …`, `- [[…]]`) between an entry and its own box is an
entry too, because the user can add entries, and takes that box.

WHY a line with a box is never an entry (v0.6.1): `- [x] Delete [[Walk — evening]]` has the dash of a log entry. Moved between an
entry and its `Accept`, it became an entry of its own and took that tick. Behind the last log entry it stopped Pass 1: the
renderer found an entry without a source (`source_item_key`) and wrote no document.

WHY the boxes of an entry are read together when it ends (v0.6.2): `Accept but shorter` is its box only when no plain `Accept` follows. It was
read as a task before. When another entry of the note was accepted, the note was deleted, and the text of this one was nowhere.
