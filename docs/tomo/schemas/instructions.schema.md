# WHY: schemas/instructions.schema.json

> Rationale for decisions in `tomo/schemas/instructions.schema.json` — Tomo's
> PRODUCER copy of the instruction-set wire schema. Its sibling
> `hashi-instructions.schema.json` is the CONTRACT: a verbatim mirror of
> Hashi's live wire schema, re-vendored from Hashi and never edited here.

## WHY Two Documents, and Which One Is Edited

The producer copy is what Tomo validates its own output against before it
reaches the wire; the contract is what the consumer validates with. They
agree on the action contract (`tests/test_tomo_schema_parity.py`, both
directions) and differ by design in two places: the Tomo-owned
`properties.tomo` block (agreed permissive, miyo-tomo#74) and any action
Hashi ships that Tomo has no emitter for (`MIRROR_ONLY_ACTIONS`). Since
spec 035 ADR-6 they carry distinct `$id`s so a consumer cannot diff the
wrong file.

Only this file changes when Tomo starts emitting something. An action
Hashi already executes is **copied from the contract** into the `$defs`
and the `actions.items.oneOf` list here, text for text; the contract
stays byte-identical until Hashi's own next release is re-vendored.

## WHY `replace_section` Entered the Producer Copy (spec 045, ADR-3)

Until spec 045 the contract carried a `replace_section` definition the
producer copy lacked — Hashi executes it, nothing in Tomo emitted it, so
it sat in `MIRROR_ONLY_ACTIONS` and the wire-snapshot report sanctioned
the `/$defs/replace_section` delta. `/review` changed that: a first
delivery lands the review section with `insert_under_marker`, and a rerun
over the same period overwrites it with `replace_section` on the heading
above the `%% tomo-review <period> %%` marker (SDD ADR-3). That is the
first Tomo emitter, so the definition moved in verbatim from
`hashi-instructions.schema.json`, the mirror-only exemption and the
sanctioned-asymmetry prefix went out in the same commit, and
`test_hashi_instructions_schema.py` now asserts the action is present
here. The definition is placed directly after `insert_under_marker` in
the `oneOf` (the overall order differs from the contract's); the
schema-parity test compares the ref sets, not their order.

### Why the shape manifest was regenerated at `schema_version` 3, without a version move

The wire gate (`lib/wire_gate.py`, spec 035 ADR-3) reads the added
`/$defs/replace_section` as a consumer-affecting change and, while the
manifest `tomo/schemas/shapes/instructions.shape.json` is stale, demands
`move_version` + `handover`. Both demands were weighed and the version
move was declined on purpose: the contract pins `schema_version` to
`const "3"` and Hashi's live schema at that version **already contains**
`replace_section`. This change narrows the producer towards the contract
instead of widening the wire — a bump to "4" would be the only thing that
breaks the consumer, because every set Tomo then emits fails Hashi's
`schema_version` const. The manifest was regenerated with
`scripts/wire-shape.py --regenerate` (the explicit, printed act ADR-3
requires), the obligation row recorded as `version '3' -> '3'`, and the
"handover" half is the Kokoro FYI handoff of spec 045 T1.7, which states
that no Hashi change is asked. The gate's demand list is a reading of the
stale manifest, not a rule that an affecting delta must always move the
version; the case the demand exists for is a shape the consumer does not
yet accept, and this is its mirror image.

The definition is copied, not rewritten, because it is the consumer's
behaviour the description documents — heading-scoped anchor, body replaced
with the heading line preserved, graceful no-op on a missing anchor or
target. Rendering of the action for a user without Hashi lives in
`lib/render_md.py` (spec 045 T1.5), not in this schema.

## WHY `replace_between_markers` Moved the Wire to `schema_version` 4 (spec 046, ADR-5)

`/review` fills sections of the user's own weekly, monthly and quarterly
notes. A re-run must refresh only Tomo's block between two opaque marker
lines inside a section the user also writes in; `replace_section` would
discard the user's text. Hashi built `replace_between_markers` from the
handoff of 2026-11-14 (Hashi #179, commit abd92d6), and the definition was
copied here from the contract text for text, placed directly after
`replace_section` in the `oneOf`.

Unlike `replace_section` at version 3, this is a kind the consumer did not
yet accept, so the version moves: the producer declares `const "4"` and
every producer (`/inbox`, `/note`, `/review`) follows through
`wire_schema_version`. The producer keeps a `const`, not Hashi's
`{"enum": ["3", "4"]}`: the contract's enum states what the consumer
accepts (a v3 set is a valid v4 set, so waiting v3 sets still apply and
Tomo builds no converter); the producer states the one version Tomo
writes, and `wire_schema_version` reads exactly that `const`.

The vendored copy was taken from Hashi's branch commit abd92d6 before
Hashi's release, by owner decision (2026-11-17): Hashi releases only after
the joint test-vault run, and that run needs v4 sets from Tomo. Its
byte-identity is re-checked against the released tag before the Tomo PR
merges (`tests/test_046_t6_1_wire_v4.py` pins the sha256). The T5.3
test-only candidate schema, which carried the action in tests until then,
was removed in the same change, so every test validates against the
committed schemas.

## WHY v5 Requires the Section Fingerprint on `replace_section` (spec 051, ADR-3, ADR-4, CON-6)

`/amend` and `/review` replace a whole heading section. If the user edits
that section after Tomo read it, a blind replace would silently discard
their text. `expected_section_sha256` is the SHA-256 of the section body
Tomo read. Hashi checks it inside `vault.process` before writing and fails
the action on a mismatch. It is the same expected-value guard
`edit_frontmatter` has (ADR-028 §3).

The field is required, not optional (ADR-4). An optional fingerprint
would leave hand-written sets unguarded. Since v3 and v4 sets carry no
fingerprint and must keep applying, the requirement is conditional on
the version: a top-level `if`/`then` makes the field required on every
`replace_section` when `schema_version` is "5". It is **not** an entry
in `$defs/replace_section.required`, for two reasons:

- that entry would make every waiting v3/v4 set invalid on the contract;
- parity rule 2 (`tests/test_tomo_schema_parity.py`) compares the
  `required` lists of the two documents.

The producer carries the same conditional, text for text, and the same
field definition. As in v4, the producer declares `const "5"`, the one
version Tomo writes, while the contract's enum `["3", "4", "5"]` states
what Hashi accepts. With a const, the producer's `if` always holds; it
is kept so the two documents state the rule in one shape.

ADR-3: one global step. Every producer (`/inbox`, `/note`, `/review`,
`/amend`, garden audit) reads the version through `wire_schema_version`.
The move therefore needs no per-set version, and an older Hashi refuses
every v5 set as a whole ("Schema version mismatch"): nothing is applied,
nothing is lost.

CON-6: Hashi wrote the v5 schema text from Tomo's handoff and released it
in 0.35.0 (handoff 2026-12-22). `hashi-instructions.schema.json` is the
released file copied byte for byte from the tag
(`git -C ../Hashi show 0.35.0:src/schema/instructions.schema.json`),
never from a working tree. `tests/test_051_t3_2_wire_v5.py` pins its
SHA-256 and compares it with the tag when a Hashi checkout is present.
Hashi's `md_peer` description (Tomo's wording) replaced the older
producer text, so the two documents describe the field identically. The
shape manifest was regenerated with `scripts/wire-shape.py --regenerate`
(version '4' -> '5').

## WHY the Expectations of Spec 052 Joined v5 Without a New Version (CON-4, CON-5)

`expected_line`, `expected_value`, `expected_block_sha256` and `expected_body_sha256` follow the pattern of the section
fingerprint: required in v5 through the top-level `if`/`then`, never in an action's `required` list, so v3 and v4
sets stay valid. The version stays `"5"` by owner decision (2026-12-27); Kokoro records the exception. A v5 set
from before the update is therefore refused, and Hashi says to have Tomo build it again.

The wire gate reads the added fields as consumer-affecting and asks for a version move and a handover. The
handover came first: Hashi 0.36.0 has the fields. The version move is declined by the decision above, so the
manifests were regenerated at `"5"` and, for `current_value` on the suggestions wire, at `"4"`.

The producer copy takes the conditions, the new fields and the rule against `dropped` with `applied` text for text
from the contract. It accepts `dropped`, which Tomo never writes, for two reasons: parity rule 3
(`tests/test_tomo_schema_parity.py`) asks for every field of the contract, and Tomo reads sets again that Hashi has
worked on, where `dropped` is as normal as `applied: true`.

`new_section` was an internal field that never reached the wire (#68). It is now optional on `link_to_moc` (ADR-4).

Both vendored copies are the files of Hashi's tag 0.36.0. Their SHA-256 is pinned in
`tests/test_051_t3_2_wire_v5.py` (instructions) and `tests/test_052_schemas_and_set_check.py` (suggestions).
