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

The MOC is looked for as a new one is, by link target and only in the line it was approved for (v0.3.1): `up::` when it
becomes the parent, `related::` when the parent stays. `relationship_lines.build` keeps a link that is there in the
user's spelling, so the search for `[[Nights]]` did not find `[[Nights|n]]` or `[[Maps/Nights]]` and stopped a correct
run. Beside other MOCs it then used up the record that explained the gap of one of them. The other line does not
answer: the note can have had the MOC there before, and the loss of its parent line would pass.

The member's note is found by `same_name`, as its records are (v0.3.3). Kado finds `Walk.md` for a member `walk`, so an
exact comparison missed its line and stopped a correct run. The entries in the MOC (`link=`) are compared exactly: the
renderer writes them with the member's name as listed.

## WHICH Record Excuses a Missing MOC (v0.3.2)

A record names the note and the line, not the MOC. Any record of the note used to excuse a MOC that was lost from its
line, as soon as another MOC changed the same note. Now it must be about the line the MOC was approved for, and the
change must not be merged into that line, because then the MOC stands in it. `explains_gap` in
`lib/instructions_diff_left_out.py` holds this rule for new and extended MOCs. A change merged into an insert
(`replaced_by`) still counts: the insert is no relationship line, so only the record says where the MOC went.

A member in `no_relationship` owes no line but has a record too, always about the parent line. It is used up with the
member, or it would excuse a new MOC that was lost.

Known limit: because a record does not name its MOC, another one's `single-link-only` or `no-change` on the same line
still excuses this one, and a new MOC is also excused by a record of the other line.

The member's entry is found by `source_note_title` alone (v0.4.0, spec 052 T3.5): one action holds one entry.
