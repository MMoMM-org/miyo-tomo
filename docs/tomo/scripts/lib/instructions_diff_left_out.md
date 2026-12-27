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

The check has no vault configuration. The set names its profile, and the renderer takes its markers from the
same place. If T3.2 takes them from the vault configuration, the set must tell the check.

## WHY a Dropped Source Is Taken out Before Deriving

The renderer removes an item whose source it cannot confirm before it builds anything. Subtracting its move
afterwards would miss the consequences: a daily entry of the same source then owes a deletion of its own. So
the expectation is derived from the same shorter list.
