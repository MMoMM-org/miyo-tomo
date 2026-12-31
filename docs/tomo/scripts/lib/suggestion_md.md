# WHY: lib/suggestion_md.py

> Rationale for decisions in `tomo/scripts/lib/suggestion_md.py`.
> The module holds the line primitives every suggestions-document walker shares:
> the checkbox, bold-field and wikilink patterns, the helpers that read them, and
> `_parse_tags`.

## One Set of Primitives for Every Walker (D-08, epic #25)

WHY its own module: the walkers that moved out of `suggestion-parser.py`
(`moc_proposal_doc`, `daily_updates_doc`, `tag_handler_doc`,
`attachment_conflicts_doc`) and the parser itself must agree on what a ticked box,
a field line and a link are. A module under `lib/` cannot import from the
hyphenated `suggestion-parser.py`, so the primitives had to move below all of them.
Copying them into each walker would have created five definitions of "ticked".

The rationale for individual helpers stays where it was written:
`_wikilink_or_text` in "An Empty Wikilink Is Absence, Not a Value" and
`_wikilink_display` in "A Source Link's DISPLAY Text Is Parsed, Not Its Target",
both in `docs/tomo/scripts/suggestion-parser.md`.

## WHY the First Box Approves a Document (v0.2.0)

Triage and the state promoter each looked for `- [x] Approved` anywhere in the document. The text of a tag handler can hold
a done task like `- [x] Approved the budget`, and the user can write one. The next `/inbox` then built the instruction
set, with everything Tomo had ticked itself, before the user had decided anything. The box of the document stands at the
top, above every text, so the first one decides, in whatever state it is.

WHY one function: both scripts had the same pattern, each its own copy. A garden audit has the same box in the same place.
