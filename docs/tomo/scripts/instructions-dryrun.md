# WHY: instructions-dryrun.py

> Rationale for decisions in `tomo/scripts/instructions-dryrun.py`.
> The wire check every producer's instruction set passes before delivery:
> each action has a known kind and the fields Hashi needs to run it.

## Version 0.4.0 — modify actions and the v5 fingerprint (spec 051, #299)

WHY the dry-run learns `insert_under_marker` and `replace_section`: `/amend`
delivers exactly one of them per set, and the SDD's quality bar is that every
delivered set passes the dry-run (spec 051 F4-AC2). Without a table entry a
well-formed set fails with "unknown kind".

WHY it also learns `replace_between_markers`, `edit_note_text`,
`remove_up_link` and `resolve_dead_link`: `/review` and the garden audit emit
these today. The dry-run is the wire check for every producer, not only for
`/amend`, so a kind that a producer emits and the dry-run rejects is a false
failure. A deliberate scope addition in T3.1, logged in the spec README.

WHY the required sets are copied from Hashi 0.35.0's schema `$defs.<kind>.required`:
Hashi is the consumer and its schema decides what it runs (CON-6). The dry-run
mirrors presence only. Formats (the fingerprint's 64-hex pattern, the anchor
type enum, `start_marker` patterns) stay with the two schemas, so there is one
place that owns them.

WHY `_anchor_missing` checks `anchor.type` and `anchor.value` as keys: the flat
table can only name `anchor`, while Hashi needs both inner keys to resolve the
insertion point. A null `value` passes, because the schema permits it.

WHY the two enum fields the dry-run prints are checked against their enums:
`insert_under_marker.placement` against `inside|before|after` and
`edit_note_text.occurrence` against `first|all` (an absent occurrence means
`first`). Both are Hashi schema enums, and any other word is a set Hashi rejects
as a whole. An off-enum value is reported as `invalid`, not `missing`, and is
never echoed: neither the FAIL line nor `describe()` prints it (`describe()`
shows `?`), because an unknown word there is free text of unknown origin.

WHY the document's `schema_version` is passed into `problems()`: in v5
`expected_section_sha256` is required on `replace_section` (ADR-2, ADR-4), and in
v3 and v4 it does not exist. The rule is an exact compare with the string `"5"`,
the same as the schema's `if schema_version const "5"`. Any other value (`"3"`,
`"4"`, missing, an integer) takes the "not 5" branch. Since 0.6.0 the dry-run also
refuses a version other than `"3"`, `"4"` and `"5"`.

WHY the description shows `guard sha256:<12>` and not the whole hash: 12 hex
characters are enough to tell two fingerprints apart by eye in a one-line
summary. A v3/v4 `replace_section` without one shows `(no guard)`.

WHY the dry-run never prints `content`, nor `match`/`replace` of
`edit_note_text`: those are note text. The dry-run's output lands in a session
transcript, and the readable instructions file already shows the change to the
user. Paths, heading text, marker lines and link stems are structure and are
printed. A non-heading anchor prints as `#<type>:<value>` so it is never passed
off as a heading.

WHY a tracker value is printed through `proposal_text`: a checkbox tracker carries a JSON boolean, and the
summary shows `true` or `false` as the set does, not Python's `True`.

## Version 0.5.0: what Tomo read, and what Hashi would refuse (spec 052 T3.1)

WHY `V5_REQUIRED_FIELDS` repeats the schema's `if`/`then`: the dry-run runs without `jsonschema` and names the
missing field in one line, where a schema error quotes the action with the note's text. Hashi keeps the same table
beside its schema for the same reason. The table and the schema can drift, so
`tests/test_052_schemas_and_set_check.py` turns each `if`/`then` into a table row and compares the two, for the
producer schema and the vendored copy. That test fails on a form of condition it does not know.

WHY the conditions follow JSON Schema to the letter: `unless` does not excuse an action whose property is absent, and
`only_when` does not catch one. A checkbox tracker has no value to compare. A source that is not a note has no body
to hash; `.MD` counts as a note, as in Hashi.

WHY `depends_on` is checked in every schema version: Hashi refuses the whole set when an action depends on one that
runs later, because that dependency can never be met in time. `KIND_ORDER` is Hashi's `src/schema/kindOrder.ts`;
inside one kind the number in the id decides (I99 before I100). An id that names no action of the set is no
error, as in Hashi: it withholds that one action and runs the rest.

WHY `placement: "inside"` with `new_section` fails although both schemas allow it: when the heading is missing, Hashi
reports the entry as failed, because a heading cannot be written into a callout. Tomo must send `before`.

WHY `dropped` is allowed: only Hashi writes it, and a set Hashi has worked on is still a valid set. Together with
`applied` it states two opposite outcomes, and Hashi refuses that.

WHY a failure starts with `/actions/<n>`: Hashi names the same position, and an id can be missing or stand twice.

WHY the new expectations are never printed: `expected_line` and `expected_value` are the user's text and values. Two
older outputs stay as they were: `edit_frontmatter` shows its `expected` value, `replace_section` the first
characters of its hash.

## Version 0.6.0: a broken set is a finding, never a traceback (spec 052 T3.1)

WHY every wrong shape gets a `[FAIL]` line and exit 1: the dry-run will stand before delivery. A traceback names no
cause, and its last line can quote the set. So a document that is not an object, `actions` that is not a list, an
entry that is not an object and a kind that is not a string are findings like a missing field. After a wrong version
or a broken entry the other actions are still checked, so one run shows everything.

WHY `actions` may not be missing or null: the schema requires a list. Before, both counted as an empty set and passed.

WHY some values are checked now, against the rule of 0.4.0 that formats stay with the schemas: a guard field that is
present but null, cut off or in capitals protects nothing, and Hashi refuses the whole set for it. This covers the
expectations of `V5_REQUIRED_FIELDS`, `id`, `depends_on` and `schema_version`. Paths, dates and the other fields stay
with the schemas. The value is checked wherever the field stands, also in a v3 or v4 set and on a checkbox tracker,
because the schemas define it there too.

WHY an empty `expected_line` or `expected_value` passes: it says that the place was empty when Tomo read it.

WHY the hash is compared with `fullmatch`: Python's `$` also matches before a final newline, JavaScript's does not, so
the `jsonschema` check in the tests accepts a hash with a newline that Hashi refuses.

WHY `link_to_moc` counts as an anchored kind: its schema requires the same two inner keys, and an anchor that is a
string crashed the summary.

WHY a non-text id shows as `?`, a non-text kind as "not a string", an unknown version as `?`: they can hold anything,
the note's text included.

WHY ids are compared as digits and not through `int()`: `int()` raises on a number of several thousand digits. For the
same reason the parser's plain `ValueError` and its `RecursionError` end in exit 2. Output escapes a lone surrogate,
which is valid JSON but cannot be printed.

## Version 0.7.0: the rules moved to a library (spec 052 T3.6)

WHY: every script that delivers a set asks the same question first (`lib/set_check.md`). The dry-run is now the view on
it: it reads a file, describes each action and prints the findings. The sections above explain the rules, which stand
in `lib/set_check.py`. It also checks Hashi's schema when `jsonschema` is installed, so the statements above that
paths, dates and other formats are left to the schemas no longer mean that a broken one passes. Without the schema the last line says that only Tomo's rules were asked
(v0.8.0).
