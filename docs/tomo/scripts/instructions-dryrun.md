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
`"4"`, missing, an integer) takes the "not 5" branch. The dry-run never validated
the version itself and still does not: that is the schemas' job.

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
