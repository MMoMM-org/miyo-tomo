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

## A Member Is One Suggestion (spec 052 T5.5, v0.2.0)

WHY `bind_members` looks for the suggestion itself first: the MOC was proposed for it, and the document names its title.
Another note of the same source is no replacement, also when the user did not take the member.

WHY it looks into the other document at all: a note taken from the Force Atomic document is the same proposal made anew,
with a number of its own. Both documents begin at S01, so each member says which one it is from, and a promoted note
keeps its number there in `resolve_id` until the members are bound.

WHY only when one note fits: the other document can have several notes of the source, or a namesake. The path tells
namesakes apart and the title the notes of one source, counted over all that document offers, not only those the user
took: the one left may be the one meant. When none can be told, none is bound, and `unclear_members` gives the user a
line beside the other changes that were left out.
