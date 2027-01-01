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

## HOW a Producer Reports a Change (v0.2.0)

`build_actions` and `build_garden_audit_actions` receive the list `left_out_changes`. A builder appends
`left_out.record(...)`, or `left_out.from_action(action, cause)` when the action is already built. Nothing else
is needed: the renderer withdraws what depends on it, writes `tomo.left_out` and tells the user.
A deletion that needs the change keeps its id in `depends_on`.

`change_of` is the one place that says which fields name the note and the change of a kind; the check compares
by it. `update_log_entry` and `update_log_link` are not in it: nothing tells two entries of one day apart.

## WHY `merged` and `no-change`

Several approved changes can end in one action, or in none because the note already is that way. Both leave an
approved item without an action of its own, which is no gap. They are recorded but not reported.

A `merged` record must name the surviving action in `merged_into`; `record` refuses it otherwise. The renderer moves
every `depends_on` to that action (`render_dependents`), so a producer never does (v0.3.0).

## WHY `part-left-out`

Of a merged `related::` line only the links of a MOC that is not created are cut (`render_member_lines`). The line is
still changed, so "not changed" alone would be wrong.

## WHY `source` (v0.4.0)

Two proposals for one tracker and day have the same note and field. PRD F2-AC8 wants both named, so their records
carry the name of the inbox note each came from. The key is absent for every other change.

## WHY `daily-note-missing` Is Not Told Again (v0.5.0)

`filter_missing_daily_notes` takes the change out and its report has a line for the user. A second proposal that was
merged into that change is left out for the same reason, on the same note and field. Its record keeps the coverage
check right; a second line would tell the user nothing new. Before, it said that the change "needs a note that these
instructions do not file or create", which is not what happened. Both sources keep their "Not deleted" line.

## `force_atomic_note` Is a Kind Without an Action (spec 052 T5.5)

The user ticked a box and gets nothing for it, so it is told and checked like a change that was left out. No action of
that name exists; the record has no id, and nothing can depend on it.
