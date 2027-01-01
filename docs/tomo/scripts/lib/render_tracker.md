# WHY: lib/render_tracker.py

> Rationale for decisions in `tomo/scripts/lib/render_tracker.py` (spec 052 T4.5, PRD F2-AC1).
> The sentences of `instructions.md` for one tracker of a daily note.

## WHY One Sentence per Syntax

Until `render_md.py` v0.42.0 every tracker read "Add to tracker section: `Sleep:: 6`". That is the form of an inline
field only:

- A checkbox is a line `- [ ] Sleep`. Hashi ticks it; `Sleep:: true` is a line it never writes.
- The callout form is `> Sleep:: 6`. Without the `> ` the line falls out of its callout, and Hashi does not find it again.

## WHY the Place Is Spelled Out

Only the callout form is looked for in its section. An inline field and a checkbox can stand anywhere in the note, and
the configured section does not count for them, so "tracker section" sent the user to the wrong place. The order for an
inline field (own line, then `[…]`, then `(…)`) is Hashi's; a note can hold more than one.

The words are exact where a near miss would differ: Hashi wants a space behind a list mark and behind the `>`, and in a
foldable callout (`> [!habits]- Habits`) it reads `- Habits` as the title. A user who changed such a line would change
what Hashi leaves alone.

WHY "every line" for unticking and "the first line" for ticking: Hashi clears all ticked doubles, because one ticked
line makes the tracker count as ticked. For the same reason nothing is to do when one is ticked already.

WHY "nothing is left to do" and not "change nothing" when a box is ticked already (v0.2.1): what is there already counts as
done, and the user ticks the step. "Change nothing" leaves the step undone, and the source of the tracker stays
(`render_steps.md`).

WHY "change nothing" without such a line: Hashi reports the action as failed and adds no line. A daily note without the
tracker is a matter of its template.

## WHY Another Value Stops the User (v0.2.0)

The named value is what Tomo read, and "there is none" was true then. If the user entered something since, Hashi refuses
(PRD F2-AC6), and a user who follows the file must stop too. Only spaces count as no value (`tracker_values`); `0` is one.
The sentence stands before the change. A checkbox needs none: it carries no expectation.

## WHY the Value Decides by Python's Truth

A checkbox action holds a boolean (`tracker_proposals.wire_value`). Another text stays as it is, and Hashi ticks for every
value JavaScript takes for true. For texts, numbers and booleans both languages agree: only `""`, `0` and `false` untick.

## WHY `task_checkbox` Is Known Here

It is an alias of the configuration, and the actions already carry `checkbox`. An action from elsewhere must not fall
back to the sentence for an inline field.

`tests/test_052_tracker_by_hand.py` follows the sentences by their words and compares with what Hashi writes.
