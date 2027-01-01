# WHY: lib/tracker_expectations.py

> Rationale for decisions in `tomo/scripts/lib/tracker_expectations.py` (spec 052 T3.3, ADR-1 and ADR-5,
> PRD F2-AC5 to F2-AC8). The module puts `expected_value` on every tracker change of a Pass 2 run, or leaves the
> change out.

## WHY the Shown Value and Never a Fresh One

The user ticked "7 → 6". If they enter 8 before Pass 2 runs, a fresh read would make 8 the expected value, and
Hashi would replace it with 6. So a value in the document counts, `""` included, whatever the note holds now.
Hashi compares and refuses.

## WHY Pass 2 Reads at All

A document from before the update has no `current_value`, and null means that Pass 1 could not tell. Pass 2 then
reads the note where Hashi will write, each note once:

| Daily note | Result |
|---|---|
| blank, or the field is not there | goes on with `""` |
| there is no note | goes on with `""`; `filter_missing_daily_notes` takes it out and tells why |
| a value | left out, `tracker-has-value`: the user never saw what would be replaced |
| not readable, or no Kado | left out, `note-unreadable`: unknown is not blank |

A value equal to the proposed one is left out as well. The rule stays one sentence that way, and the only cost is
that the source stays in the inbox.

A document without confirmed items gets a Kado client as soon as it changes a daily note
(`render_inbox_actions.has_accepted_change`). Kado being down does not stop it.

## WHY Two Values Leave Both Out

Tomo cannot know which one the user meant, and the later one would win by accident (F2-AC8). Equal values become
one action; the others are recorded as `merged`, and `render_dependents` moves the deletions of their sources to
it. Values are compared as the text Hashi writes: `0` equals `"0"`, `true` equals `"true"`.

The records name the source, because note and field are the same for both. The user reads one line per proposal.

## WHY an Unusable Configuration Leaves It Out

A syntax the wire does not know makes Hashi refuse the whole set. A callout tracker whose section is no text would
be looked for in the callout named like the field, which is another place. An inline field is found without its
section, so there an unusable one is only dropped. A number is no problem: `load_tracker_fields` turns it into
text.

## WHY a Checkbox Has No Expectation

A box has two states: it shows the proposed one already, or it is unchanged. The schema asks for none.

## WHY an Unusable Value Costs Only Its Own Change (v0.2.0, T3.6)

The document and Hashi's editor give text. A wire file edited by hand can hold null, a list or a NaN, and Hashi would
refuse the whole set for it. Such a proposal is taken out before the proposals are grouped, so that it does not make
"two values" out of one good approval beside it.
