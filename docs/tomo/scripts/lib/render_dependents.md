# WHY: lib/render_dependents.py

> Rationale for decisions in `tomo/scripts/lib/render_dependents.py` (spec 052 T2.4, ADR-4; spec 036).
> The last withdrawal of a Pass 2 run: everything that needs an action that is not in the set.

## WHY One Pass for All Kinds

Until spec 052 only `delete_source` named what it depends on. Since ADR-4 a MOC entry, a relationship line, an
insert and a property change can name a move or a new MOC. When that is left out, Hashi would link to a note
that was never filed or write into the one that occupies its place. So every kind goes by the same rule,
through `action_dependencies.withdraw`.

`withdraw_unjustified_deletes` moved here from `render_withhold.py`, which was at the size limit; that module
now holds the destination guard only and re-exports the name. It still runs over the deletions, because it
also finds one that declares nothing, and names per deletion which ids are missing. It repeats until nothing
changes: the deletion of a recording names the deletion of its transcript.

## WHY Once and Last

`depends_on` is complete when the builders are done, and the guards take actions out one after the other. A
pass between them would miss what a later guard drops. Spec 036 names that ordering fault.

## WHY Only Reported Ids Count as Dropped

The pass follows the ids that the guards reported and the producers recorded. An id that nobody reported is a
fault. On a deletion it leads to a withdrawal with an unknown reason, as before; on any other kind the action
stays and `assert_no_dangling_dependencies` ends the run before anything is written. Withdrawing it quietly
would hide the fault.

## WHY No New Guard Name

`WITHDRAWAL_GUARDS` lists the passes that drop an action for their own reason, and the gated evals list the
names. This pass has no reason of its own. A withdrawn change gets the cause `dependency-left-out` in its
`left_out` record. A deletion gets `content-left-out`, or `transcript-kept` when only another deletion is
missing.

## The MOC Entry of a Withdrawn Move, Until T3.5

`action_dependencies.annotate` does not run in the renderer yet, because `_merge_new_section_links` keeps only
the first `depends_on` of the entries it joins. Until then a MOC entry goes with its move by title, in
`render_withhold._drop_moves_with_paired_deletes`, as before. An entry that does declare `depends_on` goes
here as well, so the two rules can stand side by side while T3.5 changes over. `instructions-diff` accepts
the record of an entry whose move it has already subtracted.
