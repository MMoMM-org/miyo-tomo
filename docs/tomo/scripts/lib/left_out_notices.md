# WHY: lib/left_out_notices.py

> Rationale for decisions in `tomo/scripts/lib/left_out_notices.py` (spec 052 T2.4, PRD F1-AC4, F2-AC8).

## WHY Its Own Module

The record carries a token, because the coverage check and stderr read it too (CON-3). The words for the user
stand here once. The instruction document and the shell report print the same line, so they cannot differ.

## WHY These Two Places

The document has a section for what is not applied. The shell report is the first thing the user sees after
`/inbox`. `synthesis-conductor.md` copies every line of `withheld-deletes.md` into it, whatever the line is
about, and is eval-gated. So the lines go into that file and the prose stays as it is.

The line of a missing up-link child is in the shell report only: the document has had its own block for it
since spec 042, and a change is reported once per place.

## WHY Some Records Give No Line

A change that was merged into another one, was already as approved, or was made by another kind of action is in
the note as the user approved it. The record exists for the coverage check.

## WHY a Fallback

A new cause without words would otherwise fail the run or print a token. The fallback is true but does not
help much, so a test asks for words for every cause of `relationship_lines`. T3.3 adds those of the trackers.

## WHY a Line for a Source That Was Not Confirmed

Until spec 052 such a source stopped the run with the output of the coverage check. That was the only sign in
the shell. The run now goes on, so the shell report names the note.
