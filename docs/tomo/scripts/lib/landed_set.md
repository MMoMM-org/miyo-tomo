# WHY: lib/landed_set.py

> Rationale for decisions in `tomo/scripts/lib/landed_set.py` (spec 052 T3.4).
> The module says whether a set in the inbox is the one a delivery wrote, whatever Hashi wrote into it since.

## WHY a Module of Its Own

`/review` compared this way first, inside `review_state`. `/note` and `/amend` need the same answer in
`staged_delivery`, which `review_state` already depends on through `review_delivery`, so an import the other way
would be a cycle. A copy would have to follow every field Hashi learns to replace.

## WHY Seven Keys and No Other

Hashi writes `applied` and `dropped`, and a new value into one of the five compared fields, after the set's own change
or on "Apply anyway" (spec 052, "Consumer contract (Hashi)", §3 and §6). `expected`, `expected_absent` and
`expected_absent_marker` are never replaced, so a difference there means another set; ignoring every `expected*` key
would hide it.

Two runs with the same actions and other hashes compare equal in their actions. The envelope tells them apart:
`generated` is the time of the run's Pass 1, or of the draft, and stays in the comparison
(`test_an_earlier_runs_equal_set_is_still_written_over`).

## WHY `worked_on` and `worked_through`

One finished action proves that the user has started on the set, so a delivery may skip the check that would trip over
its own change (`worked_on`). Only a set whose every action is finished leaves nothing to apply (`worked_through`).

Hashi withholds an action for good when the one it depends on was dropped, and writes no mark into it. Such a set counts
as open here. `/note` and `/amend` cannot get there: Hashi offers Drop only for a change it refused, `/note`'s move has no
expectation it could be refused for, and an amend set has one action.

## WHY a Missing Expectation Is a Difference

Hashi replaces values, it never adds or removes the field. A set from before the update lacks the fields v5 now
requires, and Hashi refuses it as a whole. Recording it as delivered would report success for a set nobody can apply.
So only the value is ignored, not whether the field is there. `/review` then stops with `name-taken`; `/note` tells its
own older set apart and stops with `set-outdated` (`note_resume.md`).
