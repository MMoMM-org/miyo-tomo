# WHY: lib/left_out.py

> Rationale for decisions in `tomo/scripts/lib/left_out.py` (spec 052 T1.4).
> The module gives every action that Tomo left out of a set, or replaced by another kind, one
> record. No Kado, no clock, no file I/O.

## WHY a Record at All

`instructions-diff` stops a run when an approved item has no action. Spec 052 leaves changes out on
purpose, for example when Tomo cannot read the line it would replace. Without a record such a gap
looks like a lost action. With one, the check can pass the deliberate gap and still stop at the
accidental one, and the user is told about the change (PRD F1-AC4).

## WHY One Shape

Several producers leave actions out for different reasons. One shape (`id`, `kind`, `note`,
`field`, `cause`) lets the check reconcile them in one place. `id` and `field` are always present
and may be null: a change can be left out before it got an id, and a deletion has no field.
`replaced_by` appears only when another action took the place (ADR-7), so its presence is the
answer to "was it replaced?".

## WHY the Cause Must Be a Token

The record is written into the instruction set and its cause can reach stderr, which carries no
note text (CON-3). A fixed token such as `child-missing` cannot carry any; a sentence built at the
call site could. The error for a bad cause does not repeat it, for the same reason. The words the
user reads belong to the report, not to the record.
