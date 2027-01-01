# WHY: lib/attachment_conflicts_doc.py

> Rationale for decisions in `tomo/scripts/lib/attachment_conflicts_doc.py`.
> The module reads the Attachment Conflicts section of an approved suggestions
> document and joins the owner's remedy onto the conflicts the structured doc recorded.

## Split Out of `suggestion-parser.py` (D-08, epic #25)

WHY: part of reducing the 3280-line parser to its own concern (Constitution L2);
the spec 039 backlog note named these walkers as the natural seam. The walker
depends only on the checkbox primitives (`lib/suggestion_md.py`).
`suggestion-parser.py` re-exports every name.

The rationale for the remedies stays in `docs/tomo/scripts/suggestion-parser.md`:
"An Impossible Rename Resolves to `ignore`", "`_walk_attachment_conflicts` Reads
Only the First Section", "The Remedy Reaches Pass 2 by Joining Two Sources",
"The Folder Line Is Read, Recorded Verbatim, and Never Decided Here".

WHY the conflicts end at the next part only (v0.1.1): see `suggestion_md.md`. A second `## Attachment Conflicts` still ends the first.
