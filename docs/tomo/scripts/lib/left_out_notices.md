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
help much, so a test asks for words for every cause of `relationship_lines`. Those of the trackers are pinned in
`tests/test_052_tracker_expectations.py`.

`relationship-not-configured` also covers two entries with one marker (v0.3.2). There the configuration does say how the
line is written, but not which of the two it is. Hence "does not say clearly".

## WHY a Line for a Source That Was Not Confirmed

Until spec 052 such a source stopped the run with the output of the coverage check. That was the only sign in
the shell. The run now goes on, so the shell report names the note.

## WHY the Guards Have Lines Too (v0.2.0)

The coverage check accepts what a guard took out. The run then ends with "RESULT: OK", and the shell shows nothing of
the document. A new MOC whose place was taken, or a note with "Keep source files", was missing without a word: only a
withheld deletion had a line. So `guard_notices` writes one line per approved change for all five reports. An
attachment that stays has its own file, `withheld-attachments.md`. The document already has a section for each guard,
so these lines are in the shell report only. `tests/test_052_told_drops.py` checks every kind against every reason.

A withheld note can have two lines, one for the note and one for its source: they have different names, and both are
approved changes.

## WHY an Older Document Gets Other Words

It names the source without its folder, so Tomo looked at the top of the inbox only. "There is no note at its place"
would be wrong for a note in a subfolder.

## A Text That Cannot Be Found (spec 052 T5.5, v0.5.0)

WHY the line names `/inbox`: the captures carry no mark, so the next Pass 1 offers them again, as long as they are in the
inbox. WHY not "older document": the text can also be missing because the run id in the document was changed.
