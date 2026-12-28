# WHY: lib/tracker_proposals.py

> Rationale for decisions in `tomo/scripts/lib/tracker_proposals.py` (spec 052 T4.1, ADR-5).
> The module reads each daily note once for Pass 1, puts the current value on every tracker
> proposal, and owns the suffix that carries the value in the suggestions document.

## WHY the Reducer Shows It

An accepted tracker proposal replaces what the daily note holds. Without the old value beside the new
one, the user cannot see that there is something to lose. The reducer is the last script before the
document is written, so its value is the freshest one the user can decide on.

## WHY One Full Read

The reducer already probed every daily note for existence (I38). A full read answers that and gives the
content, so the number of Kado calls stays the same. The fail-open rule stays too: only a definitive
not-found means missing. A denied or failed read means "exists, value unknown". Reading it as blank would
tell the user that nothing is lost.

## WHY Three States

| `current_value` | Line | Means |
|---|---|---|
| `"7"` | ``(currently `7`)`` | the note holds 7 |
| `""` | `(no value yet)` | blank, an unticked box, no such field or section, or no daily note |
| null | `(current value unknown)` | Tomo could not tell |
| key absent | no suffix | a document from before this change |

- A missing field counts as no value, not as unknown: PRD F2-AC7 puts it with the blank ones, and Tomo did
  read the note.
- A field that is not in the tracker configuration, or has a syntax the wire does not know, is unknown:
  Tomo does not know where Hashi would look. A configured field without a syntax gets `inline_field`, as in
  Pass 2.
- A configuration value the lookup needs but cannot use, such as the number YAML makes of an unquoted
  `section: 2026` for a callout field, is unknown too, because one bad entry must not stop Pass 1.
- A value with a character that ends a line for the document's parser (`\r`, U+2028 and the like) is
  unknown. It would cut the proposal in two.

## WHY an Equal Proposal Is Taken Out, and Told

Setting a tracker to the value it has changes nothing (PRD F2-AC3). The comparison uses the text Pass 2
writes, so `6` and `"6"` are equal; for a checkbox, false equals an unticked box. A proposal counts as
fulfilled only if the field stands in the note: "false" for a box that is not there stays a proposal.

The proposal leaves the reducer's list before the Markdown is rendered from it.
`suggestions-render.py` pairs both by position, so taking it out on one side only would give the next
entry the wrong source.

A source with no other proposal has no section and no entry. It is not offered for deletion, because the
user approved nothing that captures it. The block "Already in the daily note" names it, so that it does
not vanish. The block stands above the first `### [[day]]`, where the parser reads no entries. It has no
box, and it does not reach the suggestions wire: Hashi's editor does not show it.

## WHY a Suffix, and a Longer Fence

The line keeps its form, so a document from before still parses. The suffix is cut off before the
proposed value is read, so that value parses as it did, also when the user removed its backticks.
A value with backticks gets a fence longer than any run inside it, as Markdown does it. The parser can
then tell where the value begins, whatever text it holds.

## WHY the Wire Does Not Have It Yet

Hashi's schema refuses unknown fields. `without_current_values` takes the field out of the parsed days
until a Hashi release that knows it is out (owner decision 2026-12-28). The parser's own output, which only
Pass 2 reads, keeps it.

## WHY a Checkbox Goes Out as a Boolean

The suggestions document and its wire carry every value as text. Hashi ticks a box for every truthy value, so
an accepted `"false"` ticked the box it should have cleared. `wire_value` turns `true` and `false` into JSON
booleans for a checkbox, with the same words the comparison above uses. The other syntaxes write the value into
the note, so `false` stays text there. Tomo does not guess at another text (`no`, `0`): it goes out unchanged,
and Hashi ticks the box for it.

## WHY `load_tracker_fields` Lives Here

Pass 1 must look for the value where Pass 2 will write it, so both read the same configuration through
the same function. It moved from `instruction-render.py`; why it reads `shared-ctx.json` is told in
`docs/tomo/scripts/instruction-render.md` (#162).
