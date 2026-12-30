# WHY: lib/tag_handler_doc.py

> Rationale for decisions in `tomo/scripts/lib/tag_handler_doc.py`.
> The module reads the Tag-Handler Updates section of an approved suggestions
> document: which groups the owner approved and which sources they kept.

## Split Out of `suggestion-parser.py` (D-08, epic #25)

WHY: part of reducing the 3280-line parser to its own concern (Constitution L2).
The walker depends only on the checkbox primitives (`lib/suggestion_md.py`).
`suggestion-parser.py` re-exports every name.

The rationale for the keep-source label stays in `docs/tomo/scripts/suggestion-parser.md`:
"Tag-handler Keep-source extraction".

## WHY It Also Reads What a Block Says About Its Group (v0.2.0, spec 052 T5.5)

When the text of an approved group cannot be found, the user has to be told which note stays unchanged and which sources
stay. `shown_groups` gives handler, note, heading and sources in the form of the wire's `tag_handler_groups`, so that a
document and an edited wire lead to the same lines (`lib/approved_groups.md`).

WHY the first line of each field counts: the renderer writes the fields above the text of the group. That text comes from
a model and can hold such a line too.

WHY the walk became `_blocks` and `_decision`: decisions and fields come from the same blocks, and a second walk of the
section would be a copy. 200,000 random and damaged sections gave the same decisions before and after.

## WHY a Heading Does Not Always End the Section (v0.2.1)

The model writes the text of a group freely, and the document shows it as it is. A text with a `## ` heading ended the
section for the parser: the decision of this group and every group below it were not read. Approved texts were left out
without a word, the coverage check said OK because nothing was approved, and the JSON file, which is built with the same
reader, had only one of the groups, not ticked. So a heading ends the section only when no decision line of a group
follows. The names of the next sections would not do: a text can hold `## Suggestions` too.

A document without that line, for example one written by hand, is read as before.
