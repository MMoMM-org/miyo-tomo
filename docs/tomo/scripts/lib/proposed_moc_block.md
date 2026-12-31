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

## WHY a New MOC Gets a Name Without a Slash (spec 052 T5.5)

A topic can be `Health/Fitness`. The file is called `Health-Fitness (MOC).md`, because a slash is not allowed in a file name.
But every later step reads the target of a link like a path and takes what stands behind the last slash. The note was led
into `Fitness (MOC)`, which can be another MOC of the user, and it had no entry in the new one that the coverage check
could match. The check stopped the set, in every later run too. `moc_title` is called where the name comes in, on the page
and in the JSON file, so everything after it has one name.

Only the slash is replaced. With other characters a file name cannot hold, for example a colon, the entries still find the
new MOC by its path. The `up::` line of the note has the name as it was written then and leads to no file. That is open.

WHY the proposals end at the next part only, and what `Approve` with more words says: see `suggestion_md.md`.

WHY `_load_json_doc` catches `ValueError` (v0.3.3): a file whose writer was stopped can end inside a letter. That is no UTF-8 any more, and the
error for it is no `JSONDecodeError`. Pass 2 ended with it in every later run, although the page holds all it needs. The readers of
the JSON file beside the document, in `suggestion-parser.py` and `inbox-triage.py`, had the same gap.
