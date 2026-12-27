# WHY: lib/render_member_lines.py

> Rationale for decisions in `tomo/scripts/lib/render_member_lines.py` (spec 052 T2.4, ADR-4, PRD F5-AC3).

## WHY These Lines Have to Go

`/moc-propose` gives each member of a new MOC `up:: [[<MOC>]]` and moves the old parent to `related::` (rule 4.2).
When the MOC's place is taken, the MOC is not created, but the link still leads somewhere: to the note that is
already there under that name. The member would lose its real parent to an unrelated note.

## WHY Notes Beside the Actions

`depends_on` finds the `up::` line, because it names the MOC. It does not find the `related::` line of rule 4.2,
which names the old parent. A field on the action would have to be stripped before the wire. So the builders note
in `MemberLines` which action belongs to which new MOC. This stays needed after T3.5 runs `annotate`.

## WHY by the Place of the MOC

Two proposals for one place become one `create_moc` with the first title. The place is what they share. The pass
looks at what is in the finished set, not at the report of one guard, so a new guard needs no change here.

## WHY a Merged Line Is Cut

The `related::` lines of one note are merged into one, also across MOCs. Leaving it out as a whole would lose the
approved change for a MOC that is created. The merge notes which part came from where; only the parts of the
missing MOC go. A link that another MOC asks for as well stays. If the line is not the text that was merged, a
later step changed it: nothing certain can be cut, so it goes as a whole and the user is told.

## WHY the Record of a Cut Has No Id

The action that had the id is still in the set, and the coverage check refuses a record of an action that is there.
