# WHY: lib/instructions_diff_extensions.py

> Rationale for decisions in `tomo/scripts/lib/instructions_diff_extensions.py`.
> The per-member check of `extend_moc` items. Split out of
> `instructions-diff.py` (#216). See `docs/tomo/scripts/instructions-diff.md`
> for the module map.

## Why a Separate Module

WHY: an `extend_moc` item has no file action. The per-item move/create check in
`run_diff` does not apply to it. Instead, each member is checked against the
renderer's `tomo.extensions` record. That is a different join and a different
report section, so it gets its own module. `_reconcile_extensions` returns
`(lines, notes, hard_fail)`, and `run_diff` splices those into its report.

The rationale for the per-member rules (deduplicated members, case-insensitive
`already_linked` and `no_relationship`, `add_relationship` kept out of the count
table) is in `docs/tomo/scripts/instructions-diff.md` under "An Extension Is
Checked Per Member, Not as a Move".

A record in `tomo.left_out` settles a member's line or entry like the older `no_relationship` list does (v0.2.0,
spec 052 T2.4). A member that is not there is in both: the list says why the extension owes no line, the record
is what the user reads.

A member that has the MOC as parent already owes no line, but it can stand in one: another MOC of the run can change the
same line, which keeps the first (v0.3.0, spec 052 T3.2). So a line for such a member is no longer a fault.
