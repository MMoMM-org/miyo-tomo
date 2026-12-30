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
