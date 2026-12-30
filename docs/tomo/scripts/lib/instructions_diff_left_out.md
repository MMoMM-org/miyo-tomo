# WHY: lib/instructions_diff_left_out.py

> Rationale for decisions in `tomo/scripts/lib/instructions_diff_left_out.py` (spec 052 T2.4, SDD "Coverage
> check").

## WHY One Record Settles One Change

A count would let a record for one tracker hide the loss of another. So a record is used up by the one
expected change with its kind, note and field. What is left over on either side is a mismatch: a gap without
a record, a record of something nobody approved, and a record of an action that is in the set.

For the same reason a tracker is now compared by day and field and not only counted, a garden fix needs an
action of its own, and an approved tag-handler group needs its insert.

## WHAT a Record Can Say

| Record | Meaning | What the check asks for |
|---|---|---|
| a cause | the change is not made | no action |
| `replaced_by` | another kind makes it (ADR-7) | that action on the same note, or a record that it was left out too |
| `merged` | another action of the set makes it too (F1-AC5) | that action on the same note |
| `no-change` | the note already is as approved | no action |

## WHY the Lines of a New MOC's Members Are Only Bounded

How many relationship lines a member owes depends on its text, which the check does not read. It allows at
most one record per MOC and marker, and none for another note or marker. A line missing there without a record
is not found, as before. When T3.2 records `no-change`, every member owes a line or a record and the check can
be made exact.

## WHY the Markers Come from the Profile

The check has no vault configuration. The set names its profile, which has the markers. When the vault configuration
has others, the renderer writes them into the set as `tomo.relationship_markers`, and those count (v0.3.0).

## WHY a Dropped Source Is Taken out Before Deriving

The renderer removes an item whose source it cannot confirm before it builds anything. Subtracting its move
afterwards would miss the consequences: a daily entry of the same source then owes a deletion of its own. So
the expectation is derived from the same shorter list.

## WHY an Insert Must Name the Marker (v0.2.0)

A tag handler can write into the same note as a line that was to be inserted. Matched by the note alone, its insert
hid the loss of that line. The insert of ADR-7 checks for the marker of the line it replaces
(`expected_absent_marker`), so that is compared with the record. An action that answers for an approved change of its
own is claimed and never counts again.

## WHY a Merged Record Is Matched by Id

It names the action that makes the change. Any other action on the same note is another change.

## WHY Parent Lines Into a Withheld MOC Are Refused

The set could give a note a parent that is not created, and the check passed. It now refuses such a line, except
when a MOC of that name is created or extended in the same set. `related::` lines are not checked: the note can have
had that link before.

Both comparisons are by link target (v0.3.2). A line keeps the user's spelling, so the search for `[[Rest]]` missed
`[[Rest|r]]`. The exception compares the same way, or a name in another Unicode form would stop a correct run.

## WHY an Approved Text Without Its Group Is Missing

The groups were read from files of the analysis. When one was gone, renderer and check both saw nothing, and the approved
text was lost behind "RESULT: OK". The parser now hands on every approved group (`approved_groups.md`). One without its
text needs its record, `text-not-found`, and an insert does not make up for it.

## WHY the Text of an Insert Is Compared (v0.4.0)

An older document got the text of a newer run for the same note and heading, and the check, which looked at these two
only, passed. For the same reason an insert that belongs to no approved group and replaces no line is a mismatch: until
then nothing counted it.

## WHY a New MOC's Line Can Be Missed Now (v0.3.0)

How many lines a member owes depends on its text. Since a line that is already right is recorded as `no-change`, one
thing is certain: every new MOC in the set stands in a line of each member, or a record says why not. A gap stops the
run. A record of a change merged into a line explains nothing, because that line names the MOC itself. Neither does
`part-left-out` (v0.3.4): it is about a MOC that is not created, and the rest of the line is in the set. The check of
extended MOCs uses the same rule (`explains_gap`, v0.3.3).

The MOCs of a member are counted per note, not per spelling (v0.3.5). Records are taken per note, so when one MOC
listed `Walk` and another `walk`, only one of their two records was expected and a correct run stopped.

Links are compared as `relationship_lines.build` compares them (v0.3.1). `build` keeps a link that is there in the
user's spelling (`[[Rest|r]]`, `[[Maps/Rest]]`), and a search for `[[Rest]]` stopped correct runs. The MOC must also
stand in the line it was approved for: a new parent that is only on the `related::` line is missing.
