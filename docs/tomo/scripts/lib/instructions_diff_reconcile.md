# WHY: lib/instructions_diff_reconcile.py

> Rationale for decisions in `tomo/scripts/lib/instructions_diff_reconcile.py`.
> Subtracts the renderer's deliberate withholdings from the expected tallies.
> Split out of `instructions-diff.py` (#216). See
> `docs/tomo/scripts/instructions-diff.md` for the module map.

## Why the Subtractions Are One Module

WHY: each `_subtract_*` removes one kind of deliberate withholding that the
renderer records in `instructions.tomo`: a skipped daily note, a guard-withheld
move, a withdrawn delete, an unfiled asset or an unconfirmed MOC link. They
share one contract: mutate `expected` in place, never go below zero, and return
the count removed. They also depend on each other. For example,
`_subtract_withheld_moves` passes over the deletions that have a record of their
own, because `_subtract_withdrawn_deletes` counts those. Keeping them together keeps that ordering contract in one place.

WHY the entries of a withheld move or MOC are kept in `expected["withheld_links"]`
(spec 052 T2.4): once every MOC entry names its move, an entry can be withdrawn
with a record of its own although the move's entries were subtracted already.
Without the list that record would use up the entry of a namesake that is filed.

WHY a withheld move is looked up by source and title (`_withheld_note`, spec 052 T5.5): one source can yield several
notes. By the source alone the check took the first of them. When the place of the second was taken, it still expected
that one and no longer the first, so it stopped a correct set. The renderer copies the title from the approved item, so
an exact comparison is enough. A record without a fitting title takes the first note, as before; the per-item lines then
show whether that was the right one.

`_unresolvable_link_notes` lives here, next to `_subtract_unresolvable_links`,
because the garden mode and the suggestions report both use it.

The rationale for each subtraction is in
`docs/tomo/scripts/instructions-diff.md`.
