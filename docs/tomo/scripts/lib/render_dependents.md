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

## WHY a Merge Is Followed Here (v0.2.0)

When two approved changes end in one action, whatever waited for the merged one must wait for the other. A producer
that forgot this would have its deletion withdrawn with a false reason. So it names the surviving action in the
record (`merged_into`, required), and this pass moves the dependency. If the surviving action is not in the set in
the end, the merged change is left out too: its record gets the same cause, or the coverage check would look for an
action that is rightly missing.

## WHY Inserts Are Checked by Their Text Only

`insert_links` asks `annotate` which moves and new MOCs the text of a tag-handler insert links to, without writing
`depends_on` on the action: that field comes with phase 3. The place does not count here. The handler's note was
there before the run, also when a move wants the same place. MOC entries go by title (above), the lines of members
by `render_member_lines`. The lines of an extension link to a MOC that was found in the vault. An insert that stands for a missing relationship line is not checked either: `MemberLines` builds
it again without the MOC, under an id that may be the same. When T3.5 runs
`annotate` in the renderer, `insert_links` and `withdraw_linking_inserts` can go; decide then about the place.

An entry in the daily log (`update_log_link`) is not covered. It is written even when the note it names is not filed
(solution.md, Implementation Gotchas; backlog entry in phase 4).
