# WHY: lib/proposed_moc_block.py

> Rationale for decisions in `tomo/scripts/lib/proposed_moc_block.py`.
> The module reads the `### Proposed MOC:` blocks of an approved suggestions
> document into create_moc records, merges same-name proposals, and loads the
> structured suggestions-doc JSON that supplies their members and the parent marker.

## Split Out of `lib/moc_proposal_doc.py` (#298, epic #25)

WHY: D-08 moved both MOC walkers out of `suggestion-parser.py` into one module of
773 lines, above the Constitution's L2 guidance (~300–500 LOC). The two walkers
read different documents and never call each other, so the file split along that
seam. `suggestion-parser.py` re-exports every name, so `main()`,
`lib/squelch_persist.py` and the tests keep reaching them as parser attributes.

WHY the JSON-doc helpers (`_load_json_doc`, `_parent_marker_from_doc`,
`_topic_member_stems`) live here: they sat in this block of the old module, and
`_topic_member_stems` exists only to restore Proposed-MOC members. The parser's
`main()` also calls `_load_json_doc` for other sections through the re-export.

The rationale for the behaviour itself stays in `docs/tomo/scripts/suggestion-parser.md`:
"`_merge_proposed_mocs_by_name` Folds Its Key", "The Merge Says What It Did".
