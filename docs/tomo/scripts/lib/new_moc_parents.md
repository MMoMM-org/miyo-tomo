# WHY: lib/new_moc_parents.py

> Rationale for decisions in `tomo/scripts/lib/new_moc_parents.py` (spec 052 T2.4, ADR-4, PRD F5-AC3).

## WHY Before Rendering

A note that supports a new MOC is rendered with `up:: [[<MOC>]]` in its text. The destination guard runs on the
finished action list. When it leaves the MOC out, that text is already written, and its link leads to the unrelated
note that holds the name. Rendering again would need the template and the tokens a second time.

## WHY the Guard Itself Is Asked

`validate_destinations` gets the same claims it sees later: every approved note and MOC that is rendered, with the
place it is to have. A rule of its own could disagree with it. The folder listing is cached for the run, so this
costs no further Kado call. If an item then fails to render, the run ends with a coverage mismatch anyway.

## WHY the Next Parent Moves Up

`{{up}}` takes the first parent. If the user chose a second one, it is still approved. Without another parent the
line stays empty, as for a note without a parent. The user reads in the line about the MOC that the links to it are
left out.
