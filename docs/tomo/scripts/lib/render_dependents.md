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

## WHY a Merge Is Followed Here (v0.2.0)

When two approved changes end in one action, whatever waited for the merged one must wait for the other. A producer
that forgot this would have its deletion withdrawn with a false reason. So it names the surviving action in the
record (`merged_into`, required), and this pass moves the dependency. If the surviving action is not in the set in
the end, the merged change is left out too: its record gets the same cause, or the coverage check would look for an
action that is rightly missing.

## WHY the Dependencies Are Declared First (v0.3.0, T3.5)

`declare_dependencies` runs on the complete list, before the first guard. Afterwards a withheld move is no longer in
the list, and nothing could name it. It replaced `insert_links` and `withdraw_linking_inserts`, which asked the same
question for tag-handler inserts only, while a merge of MOC entries still kept just the first `depends_on`.

## WHY an Occupied Place Is No Dependency

A move whose place is taken is withheld. A handler that writes into the note at that place needs nothing from the
move: the note was there before. So such a place counts only for links to the new note. The run's folder listing says
which places are taken; it is the cached one the destination guard asks next, so no extra call is made. Without Kado
there is no listing, and the guard withholds nothing for this reason either.

A new MOC at a taken place still loses its entries: `render_withhold` takes them out by the MOC's title.

## WHY a Parent Line Has a Cause of Its Own

The `up::` line waits for the `related::` line that takes the old parent. When that one is taken out, "it needs a note
that these instructions do not file or create" would be false for the `up::` line. The cause `parent-cannot-move`
already says what happened. The two are told apart by what is missing: a move or a new MOC never has a `left_out`
record, a change of a line does. With today's producers it needs two new MOCs of one name in two folders, of which
one is withheld.

An entry in the daily log (`update_log_link`) is not covered. It is written even when the note it names is not filed
(solution.md, Implementation Gotchas; backlog entry in phase 4).

## WHY the Guards' Causes Are Handed In (v0.4.0)

A merged change takes the cause of the one it was merged into. When a guard took that one out, there is no record to
take it from. `guard_causes` says it. The record is not rewritten earlier in `instruction-render.py`: it still has to
say `merged`, or the deletion of the second source could not be moved to the surviving change and would lose its
reason.
