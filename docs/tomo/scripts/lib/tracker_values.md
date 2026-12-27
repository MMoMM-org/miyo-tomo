# WHY: lib/tracker_values.py

> Rationale for decisions in `tomo/scripts/lib/tracker_values.py` (spec 052 T1.2, ADR-1 and ADR-5).
> The module reads a tracker's current value from a daily note at the place Hashi 0.35.0's
> `update_tracker` finds it. No Kado, no clock, no file I/O.

## WHY a Mirror of Hashi

The proposal shows the value it would replace, and the instruction set carries it as `expected_value`.
Hashi compares that with the value it finds while writing. A daily note can hold the same field more
than once. If Tomo read one occurrence and Hashi another, the user would approve replacing one value
and the comparison would run on the other. So the module follows Hashi also where a stricter reading
would look better:

- `inline_field` searches frontmatter and fenced code too, and ignores `section`.
- The class decides before the position: a field on its own line wins over an earlier `[field:: x]`,
  and that over an earlier `(field:: x)`. A blank match still wins; the search does not go on to a
  filled one.
- A section is a heading of exactly that text, then a callout of that title. `[!type] Title` means a
  callout only. A callout runs through the `>` lines below its opener, a heading to the next heading of
  its level or higher.

`tests/fixtures/052-guard-vectors/trackers.json` pins these rules; both repos run it. When Hashi's
lookup changes, the vectors and this module change with it.

## WHY a Trailing `\r` Is Ignored Everywhere

Hashi 0.35.0 does not find an own-line field with a value, a checkbox, or a callout with a title in a
CRLF note. That is a reported bug, not a rule: CRLF and LF notes are meant to behave the same.
Following it would tell the user "no value" about a tracker that has one. Until Hashi is fixed, it
reports such a tracker or section as not found and writes nothing, or it compares a later bracketed
field. The affected vectors carry a `note`.

## WHY an Unticked Checkbox Is `""` and a Ticked One `"true"`

An unticked box counts as no value (PRD F2-AC7), a ticked one is a value. `"true"` is how Hashi writes
the boolean as text. No `expected_value` goes on the wire for a checkbox: a box has two states, so it
either shows the proposed one already or is unchanged. The value only serves the proposal.
`0` and `false` as field text are values and come back unchanged.

## WHY the Character Classes Are Spelled Out

JavaScript's `\s`, `.`, `\w` and `trim()` cover other characters than Python's: U+FEFF is whitespace
only there, U+0085 and U+001C to U+001F only here, and `.` stops at U+2028. The patterns use
`review_hashi_text.JS_WS` and explicit sets, so that both sides trim to the same text.

## WHY It Builds on `hashi_anchor`

Headings, line splitting and the rule for lines that are no body (`non_body_mask`: frontmatter and fenced
code) already have a Hashi mirror there. Only the callout lookup is new: `moc_structure` and `review_md`
read callouts by other rules (fold signs, hyphenated types, nesting) and would find sections Hashi does
not.

## WHY an Unknown Syntax Raises

The wire knows three values. `task_checkbox` is a configuration alias that `shared-ctx-builder`
resolves earlier. Returning None would show "field absent" for what is a programming error. The
message names the syntax only, never note text.
