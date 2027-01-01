# Tomo Schema Changelog

> Tracks every change to `tomo/schemas/instructions.schema.json` — the
> authoritative producer/consumer contract between Tomo's Pass-2 renderer
> and Tomo Hashi's instruction executor. Companion prose contract:
> [`docs/instructions-json.md`](../docs/instructions-json.md).

This file is the drift signal between Tomo (producer) and Hashi
(vendored consumer copy at `src/schema/instructions.schema.json`). Hashi
cannot detect schema drift on its own; this changelog is the explicit
upstream signal that lets Hashi vendor with confidence.

## When to update this file

**Required**: any commit that modifies `tomo/schemas/instructions.schema.json`
MUST add a row to the table below in the same commit. Skipping the entry
breaks the drift signal Hashi relies on.

## Classification rules

Classify the change before bumping anything:

| Change                                                  | Classification | `schema_version` |
|---------------------------------------------------------|----------------|------------------|
| Add an optional field (not in `required[]`)             | Additive       | unchanged        |
| Add a new action `kind`                                 | Additive       | unchanged        |
| Add a value to an existing enum                         | Additive       | unchanged        |
| Add a new required field                                | **Breaking**   | bump             |
| Remove a field                                          | **Breaking**   | bump             |
| Rename a field                                          | **Breaking**   | bump             |
| Change a field's type or shape                          | **Breaking**   | bump             |
| Change the canonical execution order of action kinds    | **Breaking**   | bump             |

`schema_version` is a string `const` in the producer schema (currently `"5"`; Hashi's vendored copy declares the versions it accepts as an `enum`).
Bumping = update the `const` value and ship a coordinated Hashi release.

## Coordination rule for breaking changes

**Before** merging any breaking change to Tomo `main`:

1. Open an outbound handoff in `_outbox/for-hashi/` flagging the bump and
   target Tomo version. Use the same handoff lane as
   `2026-04-25_hashi-to-tomo_applied-field.md` (additive precedent).
2. Wait for Hashi to confirm vendored-schema upgrade. Hashi's vendored copy
   at `src/schema/instructions.schema.json` plus the regression test
   `test/unit/schema/vendored-schema.test.ts` (asserts `schema_version`
   pin) are the consumer-side gate.
3. Merge the Tomo schema change only after the Hashi side has cut a
   release that vendors the new shape.

An additive change keeps the version, but it needs the same order: Hashi
refuses a whole set over a field or an action kind it does not know. So Hashi
releases the new schema first, and only then does Tomo send the field or the
kind.

## History

Most-recent first. Format:
`Date | Tomo commit / version | Classification | Schema version | Summary | Notes`.

| Date       | Tomo commit / version       | Classification | Schema version  | Summary | Notes |
|------------|-----------------------------|----------------|-----------------|---------|-------|
| 2026-12-29 | spec 052 T3.1 | **Breaking** (new required fields for v5 sets), version kept by owner decision | `"5"` (unchanged) | Required when `schema_version` is `"5"`, through the top-level `if`/`then`: `add_relationship.expected_line`, `update_tracker.expected_value` (every `syntax` but `checkbox`), `replace_between_markers.expected_block_sha256`, `delete_source.expected_body_sha256` (`source_path` ending in `.md`, in any case). Optional: `depends_on` on `link_to_moc`, `add_relationship`, `insert_under_marker` and `edit_frontmatter`; `link_to_moc.new_section`; `insert_under_marker.expected_absent_marker`; `dropped: true` on every kind, written by Hashi only and never together with `applied: true`. `add_relationship.marker` must not be empty. The vendored `hashi-instructions.schema.json` and `hashi-suggestions-wire.schema.json` are Hashi 0.36.0's released files, byte for byte. | Hashi 0.36.0 refuses a v5 set without these fields and says to have Tomo build it again; v3 and v4 sets apply as before. Apply waiting sets, update Tomo Hashi to 0.36.0, then Tomo. The suggestions wire stays at `"4"` with the optional, read-only `current_value` per tracker. The exception to the classification rules is recorded in Kokoro ADR-038 §Amendment 2026-12-30 as a one-off: the next required field raises the version. User steps: [`docs/release-notes.md`](../docs/release-notes.md). |
| 2026-12-23 | spec 051 T3.2 (#299), `e396eeda` | **Breaking** (new required field on `replace_section` for v5 sets) | `"4"` → `"5"`  | The producer `const` moves to `"5"`. `replace_section.expected_section_sha256` (the fingerprint of the section body Tomo read: the lines from the one after the heading to the one before the next heading of the same or higher level, one trailing `\r` removed per line, joined with `\n`, UTF-8, SHA-256, lowercase hex; an empty section hashes `""`) is required when `schema_version` is `"5"` through a top-level `if`/`then`, not in the action's `required` list. `/inbox`, `/note`, `/review` and `/amend` emit `"5"` through `wire_schema_version`. The vendored `hashi-instructions.schema.json` is Hashi 0.35.0's released `src/schema/instructions.schema.json`, byte for byte, whose `schema_version` is `{"enum": ["3", "4", "5"]}`. | Release notes: Hashi 0.35.0 and later execute v3, v4 and v5 sets; older Hashi releases refuse v5 sets with a version message, so update Tomo Hashi first, then Tomo. v3 and v4 sets carry no fingerprint and apply as before. Handoffs: `_outbox/for-hashi/2026-12-21_tomo-to-hashi_amend-v5-section-fingerprint-contract.md`, `_outbox/for-hashi/2026-12-21_tomo-to-hashi_amend-replace-section-guard-and-gaps.md`, Hashi `_archive/outbox/2026-12/2026-12-22_hashi-to-tomo_wire-v5-released-0.35.0.md`. |
| 2026-11-17 | spec 046 T6.1 (#263)        | **Breaking** (new action kind the consumer did not accept) | `"3"` → `"4"`  | Added `replace_between_markers` (replace only the lines strictly between two opaque marker lines; optional level-aware `scope`) to both schemas; the producer `const` moves to `"4"`, so `/inbox`, `/note` and `/review` emit `"4"` through `wire_schema_version`. The vendored copy is Hashi `feat/179-replace-between-markers` commit `abd92d6`, byte for byte (pre-release), whose `schema_version` is `{"enum": ["3", "4"]}`. | Release notes: Hashi from release X onward executes both v3 and v4 instruction sets; older Hashi releases refuse v4 sets with a version message. Waiting v3 sets apply unchanged; Tomo builds no converter. Re-check the vendored copy against Hashi's released tag before merge. Handoffs: `_outbox/for-hashi/2026-11-14_tomo-to-hashi_replace-between-markers.md`, `_inbox/from-hashi/2026-11-17_hashi-to-tomo_replace-between-markers-built-v3-stays-valid.md`. |
| 2026-09-17 | spec 036 T4.1, `e1fd0e31`   | **Breaking** (new required field) | `"2"` → `"3"`  | `delete_source.depends_on` is required: the ids of the actions this delete must not outlive, `[]` when it waits for none. The producer `const` moves to `"3"`. | Hashi accepts `"3"` from 0.26.0 on, and refuses `"2"` since then. Spec: `docs/XDD/specs/036-delete-outlives-its-justification/`. Row added 2026-12-30; it was missing. |
| 2026-06-30 | 618c881 / render 0.36.0     | **Breaking**   | `"1"` → `"2"`  | Renamed `move_note.origin_inbox_item` → `source_inbox_item` in both schemas (instructions + hashi-instructions). `additionalProperties: false` actively rejects the old key. `schema_version` const bumped from `"1"` to `"2"`. `instructions-diff.py` indexing key updated to match. | Tomo+Hashi lockstep deploy required — apply all pending instruction sets before upgrading. Hashi handoff: `_outbox/for-hashi/2026-06-30_tomo-to-hashi_source-inbox-item-schema-v2.md` (T4.5). |
| 2026-04-26 | `feat/hashi-path-contract-and-changelog` | Process | v1 (unchanged) | Documented Path Shape Contract in `docs/instructions-json.md`; added renderer-side `_validate_action_paths` guard in `instruction-render.py` v0.7.1 (aborts Pass-2 with exit 2 on non-conforming path emission). Codified the schema-change discipline this file embodies. | No schema field change; defensive guard only. Hashi handoffs `path-emission-contract` + `schema-changelog-discipline`. |
| 2026-04-25 | `f3ad49d` / v0.7.0          | Additive       | v1 (unchanged) | Added optional `applied: boolean` (default `false`) to every action kind via `$defs/applied_field`. Hashi flips `false → true` after a successful apply; monotonic. | Consumers can ignore until they want partial-resume. Missing field tolerated as `false` for v0.5.x backwards-compat. Handoff: `_outbox/for-tomo/2026-04-25_hashi-to-tomo_applied-field.md`. |
| 2026-04-23 | `bb99b36` / v0.6.0+         | Additive       | v1 (unchanged) | Added optional top-level `md_peer` field — explicit stem of the companion human-readable markdown sibling. Replaces convention-based discovery. | Always populated by `instruction-render.py` v0.6.0+; older v0.5.x artefacts may lack it. Per Kokoro 2026-04-23 review. |
| 2026-04-15 | `4f74e35` / xdd-008 phase 1 | Additive       | v1 (unchanged) | Added `supporting_items` to `create_moc`; clarified action ordering; tightened path semantics in field descriptions. | Pre-MVP iteration; no consumer impact. |
| 2026-04-15 | `8c61983` / xdd-008 phase 1 | Initial        | v1              | First published shape — 8 action kinds (`create_moc`, `move_note`, `link_to_moc`, `update_tracker`, `update_log_entry`, `update_log_link`, `delete_source`, `skip`), envelope with `schema_version`, `type`, `generated`, `profile`, `actions[]`. | The v1 baseline against which all later rows compare. |

## See also

- [`docs/instructions-json.md`](../docs/instructions-json.md) — prose contract,
  per-action field reference, execution semantics, idempotency rules.
- [`docs/XDD/specs/`](../docs/XDD/specs/) — Tomo-side specs that touched the
  schema (xdd-008 phase 1 + applied-field handoff response).
- Hashi spec 002 SDD ADR-1 / ADR-2 — vendored-schema decision and the
  drift-detection assumption that this file enables.
