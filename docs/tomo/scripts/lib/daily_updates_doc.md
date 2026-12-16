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
