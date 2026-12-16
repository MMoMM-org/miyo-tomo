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
