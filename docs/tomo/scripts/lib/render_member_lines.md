# WHY: lib/render_member_lines.py

> Rationale for decisions in `tomo/scripts/lib/render_member_lines.py` (spec 052 T2.4 and T3.2, ADR-4, ADR-7,
> PRD F1-AC5, F5-AC3).

## WHY Collected First, Built Later (v0.2.0)

Several new and extended MOCs can list one note. Two `up::` actions for one line overwrite each other. So each MOC
only asks, and `settle` builds one action per note and marker when all have asked. Until then a stand-in keeps the
place and the id in the list. Ids are not given anew, so a merged line leaves gaps, as before.

## WHY Every Old Parent Moves

The new line replaces all links. Moving only the first to `related::` lost the others without a word.

## WHY the Parent Line Waits for the Peer Line

No parent the user wrote is dropped (owner decision, spec 042 T5.3d). When an old parent finds no place on the peer
line, because the line is missing or takes only one link, writing the parent line would lose it. Then neither is
written, and the user is told both reasons. Other MOCs that go beside the parent are still written.

## WHY the Parent Line Depends on the Peer Line (v0.3.0)

The two actions are applied one by one. If the user edits the `related::` line in between, Hashi refuses that action,
and the replaced `up::` line would lose the old parent. So the `up::` action names the other one in `depends_on`. If
the user drops the `related::` change, the parent stays too.

Hashi refuses a set in which a dependency runs later. It runs by kind, then by id. An old parent is only displaced
from a line that is there, so the `up::` action is always an `add_relationship`. The other one is an
`add_relationship` too, for which the peer line gets the smaller id, or an insert or a property, which run earlier.
The reverse, `related::` as `add_relationship` and `up::` as an earlier kind, cannot occur with a displaced parent.

There is no dependency when the peer line names every old parent already: then its action adds only other links.
`withdraw` decides it anew, because the line built again can have another id or be gone.

## WHY a MOC That Is the First Parent Already Asks for Nothing

That is today's guard against a note that links to its own parent twice. If another MOC replaces the parents of the
same note, the first one is approved as well and stays on the line. Where only one parent is allowed, the one that is
there stays, and the other MOC is reported.

## WHY These Lines Have to Go With Their MOC

When the MOC's place is taken, the MOC is not created, but the link still leads somewhere: to the note that is
already there under that name. The member would lose its real parent to an unrelated note.

`depends_on` finds the `up::` line, because it names the MOC. It does not find the `related::` line of rule 4.2,
which names the old parent. A field on the action would have to be stripped before the wire. So `MemberLines`
remembers who asked for what.

## WHY by the Place of the MOC

Two proposals for one place become one `create_moc` with the first title. The place is what they share. The pass
looks at what is in the finished set, not at the report of one guard, so a new guard needs no change here.

## WHY the Line Is Built Again

Leaving a shared line out as a whole would lose the approved change for a MOC that is created. Cutting text was
possible while the line was a plain list; now it can hold comments, aliases and moved parents. Building again from the
same text with the remaining MOCs gives exactly the line a run without the missing MOC would have given. If the action
in the set is not the one that was built, a later step changed it. Nothing certain can be said about it, so the lines
of this note go as a whole and the user is told.

A new line keeps the `depends_on` of the old one, without the MOC that is gone and the note's other old line. A line can
also appear only now (v0.4.0): with two MOCs a peer line for one link had no room for the old parent, so the parent
line was not written; without one of them it is. It was not there when the dependencies were declared, so they are
declared for the new lines again.

## WHY the Record of a Part Has No Id

The action that has the id can still be in the set, and the coverage check refuses a record of an action that is there.
