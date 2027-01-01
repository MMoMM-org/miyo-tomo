# WHY: instruction-render.py

> Rationale for decisions in `tomo/scripts/instruction-render.py`.
> The script is deterministic Pass-2 rendering: it reads `parsed-suggestions.json`
> (from `suggestion-parser.py`), templates each approved note, and emits the
> canonical `instructions.json` (consumed by Tomo Hashi) plus a human-readable
> `instructions.md` — both rendered without any LLM assembly.

## Filename collision guard — C5 (F-41, XDD 016, ADR-7)

WHY this exists: F-41 lets one inbox item produce N atomic notes. The filename
for each note is derived deterministically as `date_prefix + slugify(title)`.
With N atomics from a single source, two threads can slugify to the same
filename (identical or near-identical titles, or two notes on the same date with
titles that collapse to the same slug). The pre-F-41 code wrote each rendered
note to its derived path unconditionally — a second note with the same filename
would silently overwrite the first. That is a data-loss class: a thread the user
approved would vanish before it ever reached the vault.

WHY a stable `_NN` suffix rather than a hash or timestamp (`_disambiguate_filename`):
the disambiguator must be deterministic and reviewable. A user scanning
`instructions.md` should see `…my-topic.md` and `…my-topic_01.md` and understand
the relationship at a glance; a hash suffix would be opaque and a timestamp would
make the same input render to a different filename on every run (defeating any
diff-based review). The guard appends `_01`, `_02`, … in the order callers
present collisions, within a per-run `used_filenames` set.

WHY it errors instead of silently overwriting when exhausted: the guard caps at
99 attempts and raises rather than wrapping or overwriting. Silent overwrite is
the exact bug C5 fixes — degrading back to silent overwrite on an edge case would
re-introduce it. A loud failure surfaces the (pathological) collision to the
maintainer instead of losing a note. The common case — distinct titles already
producing distinct filenames — returns the base filename unchanged, byte-
identical to pre-F-41 output (CON-2).

## Source-deletion completion gate — C6 (F-41, ADR-6, OQ6)

WHY this replaced paired-delete-after-first: the pre-F-41 code emitted a
`delete_source` for an origin as soon as it saw the FIRST `move_note` derived
from that origin (a `paired_seen`-after-first dedup). Under F-41, one origin
produces N move_notes (one per atomic). Deleting after the first move_note would
remove the source inbox item before atomics 2..N were captured in the vault —
losing every thread but the first. This is precisely the data-loss scenario
PRD C4 / OQ6 guards against, and the triggering incident behind the whole
feature (a multi-thread voice memo whose second thread was dropped).

WHY a per-origin completion gate keyed on an expected count: the fix groups
move_notes by origin stem and emits the single `delete_source` only when the
number of rendered move_notes for that origin equals the number of approved
atomics expected for it (`expected_by_stem`, counted from `confirmed_items`), AND
any accepted `update_daily` for that stem has been handled. Until then it defers
— the source is preserved until every derived thread it produced is captured
(OQ6). `source_stem` (ADR-4) is what makes the grouping reliable: it gives a
single explicit key to count expected atomics against, rather than inferring
origin membership from note paths.

WHY a `keep_source` opt-out short-circuits the gate: if ANY confirmed atomic from
an origin carries the user's "Keep origin" decision, the origin is never deleted
regardless of the count. The user's explicit intent to retain the source
overrides the automatic completion gate — the gate's job is to PREVENT premature
deletion, not to FORCE deletion the user declined.

WHY a rejected thread does not block deletion but an un-actioned one does: the
gate counts approved atomics. A thread the user rejected was never going to
become a note, so it is not part of the "expected" denominator and must not
deadlock the gate forever. An approved-but-not-yet-rendered thread legitimately
defers the delete. This keeps the source alive until exactly the set of threads
the user chose to keep have landed.

## Branch 4 — tag-handler group source deletion (delete_source v0.35.0)

WHY tag-handler captures need an explicit delete at all: a tag-handler group is
consolidated into its target note via `insert_under_marker`, which *copies* the
captured content as a status block. Unlike `move_note` — which physically
relocates the inbox file, so the source vanishes for free — the copy leaves the
inbox capture behind. Without branch 4 the captures pile up in the inbox after
every run (the reported defect). Branch 4 restores parity with the move_note
origin gate: an APPROVED group's `source_paths` are deleted by default once the
content has been consolidated.

WHY keyed by `group_id`, not origin stem: tag-handler captures are not move_note
origins (no `confirmed_items` / `expected_by_stem` entries), so the completion
gate in branch 3 never sees them. Branch 4 keys deletion on the group's
`group_id` — the same id the suggestion-parser uses for the approval and
keep-origin decisions — so a group's sources are deleted iff the group was
approved and not kept. No per-thread count gate is needed: a group has exactly
one insert, so "consolidated" is a single boolean, not an N-of-M completion.

WHY Keep-origin is per-group here (vs per-stem for atomics): the suggestions doc
renders one Approve/Keep-origin/Skip decision *per group*, so the opt-out is
naturally group-scoped. A checked "Keep origin" box adds the group_id to
`tag_handler_keep_source_group_ids` (parser → `build_actions` →
`_build_delete_source_actions`), which short-circuits the per-source emit.

WHY ordering is safe without a depends_on field: Hashi applies actions in
positional array order. `build_actions` emits the group's `insert_under_marker`
(step 6) before any `delete_source` (step 7), so the captures are always copied
into the target before their sources are trashed. The `emitted` set in branch 4
also dedups against branches 1–3 so a source is never deleted twice.

## Version 0.21.0

WHY: Bumped across the F-41 work for the C5 filename collision guard
(`_disambiguate_filename`) and the C6 source-deletion completion gate
(per-origin expected-count gate replacing paired-delete-after-first).
`update-tomo.sh` skips unchanged versions silently — the bump is required for the
edit to ship to the Docker instance.

## link_to_moc internal-field lifetime

WHY `fit_confidence` (and the defensive `alt_headings` guard) lives on the
action object only between two well-defined points:

- They are LIFTED onto the action in `_build_link_to_moc_actions._emit` from the
  Pass-1 anchor. They are deliberately TOP-LEVEL action fields, not nested in
  `anchor` — the `instructions.schema.json` `anchor` object is
  `additionalProperties:false {type,value}`, so anything extra inside it would
  be rejected (anchor no-leak contract).
- They are CONSUMED in-place by the pipeline: `_emit_resolution_telemetry`
  reads `fit_confidence` for per-placement scoring.
- They are REMOVED by `_strip_internal_link_fields`, which MUST run after
  the telemetry. They never reach Hashi — the link_to_moc wire schema
  is also `additionalProperties:false`, and leaving them on makes Hashi's
  un-discriminated `oneOf` fall through to `move_note` with a misleading
  "must have required property source" error.

`new_section` was internal too until spec 052. It is a wire field now and stays
on the action; see `docs/tomo/scripts/lib/render_moc_actions.md`.

The one-line comment at `_emit` records this lifetime at the lift site; this
section is the full rationale. Parity-locked with the wire-hygiene contract
(see `reference_link_to_moc_wire_hygiene`).

## Block-anchor emission branch — spec 025 T5.1 / FR-16 / ADR-6

WHY resolved_anchor is passed through verbatim (SDD Boundary 1): the Phase 4
interpreter already resolved the exact multi-line anchor value by reading the
live vault note (Kado `kado-read`). Re-deriving it in instruction-render would
require a second vault read at render time, introducing a race condition (the
note could change between Phase 4 and Phase 5) and would de-duplicate the
anchor detection logic. The byte-exact `resolved_anchor.value` is the Phase
4→5 contract; instruction-render must not re-pretty-print it.

WHY block-anchor content MUST NOT receive the blank-line prepend (the critical
`no-leading-\\n` rule): the legacy heading-anchor path prepends `\\n` to
`placement="after"` content so there is a visual blank line between the heading
text and the first block line. For a table insertion this is catastrophic: the
blank line lands between the separator row (`| --- | --- |`) and the first data
row, which breaks the Markdown table — parsers and Obsidian both require the
data rows to immediately follow the separator with no intervening blank line.
The block-anchor branch therefore skips the `\\n` prepend entirely. Heading
anchors with `placement="after"` retain the legacy prepend unchanged.

WHY the routing condition is `resolved_anchor["type"] != "block"` rather than
inspecting `output_format.structure` or `order`: the `resolved_anchor` block is
the Phase 4 interpreter's authoritative decision about what kind of anchor was
found. Routing on its `type` field is the single source of truth — the same
condition that triggered block-anchor resolution in Phase 4 is what selects
the no-prepend path here, making the two phases symmetric and easy to trace.

## audio_peer: manifest threading + paired source-set deletion (spec 027, v0.35.5)

WHY `audio_peer` flows from confirmed item → manifest entry → move_note action
(not derived at render time): the analyst emits the full vault-relative path
(`"100 Inbox/recording.m4a"`) which the reducer uses ONLY for display
(rsplit to basename → `[[recording.m4a]]` in the Source set line). The parser
then extracts the second wikilink from that rendered line — a basename — and
attaches it to the confirmed item. From there it is carried verbatim into the
manifest entry and into the move_note action, where `_build_move_note_actions`
inbox-joins a bare basename to a full path (same pattern as `source_inbox_item`)
but WITHOUT `_ensure_md_extension` — the `.m4a` extension must be preserved
because it refers to an audio file, not a note.

WHY `_build_delete_source_actions` uses a set for audio peers rather than
taking `moves[0].get("audio_peer")`: the set-based dedup
(`{mn.get("audio_peer") for mn in moves if mn.get("audio_peer")}`) handles the
multi-atomic case (two atomics from one transcript both carry the same peer path
— the set collapses them to one) while also cleanly expressing the empty-set
fail-safe (no peer present → empty set → no audio delete emitted). The
`next(..., None)` alternative would be equivalent for 0/1 peers but silently
takes an arbitrary peer when two move_notes disagree — not the desired semantics.

WHY the audio peer delete is placed INSIDE the `for origin_stem, moves in
moves_by_origin.items():` loop, AFTER the existing transcript delete, and does
NOT have its own keep/gate guards: the `continue` at the top of the loop for
`keep_source_stems` and the gate `len(moves) < expected` ALREADY protect the
entire block. Placing the audio delete inside that block means keep_source=True
suppresses both, gate-not-satisfied defers both, and no-peer produces one delete
— all without duplicating the guard logic.

WHY the reason string is "Audio peer of consumed origin." (not "Voice recording"
or similar): the word "peer" captures the relationship precisely (the audio file
is a companion artifact of the same origin, not itself a source note), and
"consumed origin" aligns with the existing transcript reason string ("Origin
consumed by N atomic(s)"), making the two deletes read as a matched pair in the
instruction set.

## WHY resolve `Conventions` from `--config` and thread markers into `build_actions` (spec 028 T4.1)

WHY: the relationship markers `up::` / `related::` were hardcoded inside
`render_actions`. instruction-render is the render-time entry point that owns
`--config`, so it resolves the active profile's `Conventions` once
(`resolve_conventions(config_path=Path(args.config), profiles_dir=DEFAULT_PROFILES_DIR)`)
and threads `parent_marker` / `peer_marker` into the `build_actions(...)` call.
The library keeps `up::` / `related::` only as backward-compat default parameter
values, so a profile that omits the keys still renders today's output; `miyo`
resolves to exactly those defaults, keeping its rendered actions byte-identical
(CON-2). Per-script resolution (not shared-ctx) is ADR-1; `DEFAULT_PROFILES_DIR`
is caller-supplied from this script's own `SCRIPT_DIR` because the flattened
instance layout breaks deep default path resolution (ADR-2 / CON-4). See
`docs/tomo/scripts/lib/profile_conventions.md` for the resolver rationale.

## WHY emit `tomo.skipped_daily` into instructions.json (coverage-audit reconciliation)

WHY: `filter_missing_daily_notes` legitimately drops `update_tracker` /
`update_log_entry` / `update_log_link` actions whose target daily note does not
exist — Hashi *modifies* daily notes, it never *creates* them (#37/I38). Those
drops were surfaced only in `instructions.md` (human "Skipped" section) and on
stderr, never in the machine `instructions.json`. `instructions-diff` (the Pass-2
coverage audit, invoked as the conductor's coverage audit step) derives `expected` from the parsed suggestions
— which still count every accepted daily entry — so it saw `expected=N` vs
`actual=N-dropped` and failed with a **false** coverage mismatch. Per the
synthesis-conductor contract a mismatch = STOP, so any run with a missing daily
note stalled the whole Pass 2.

Fix: instruction-render now records the dropped actions under the permissive,
Tomo-owned `instructions.tomo.skipped_daily` block (metadata only —
`action`/`date`/`daily_note_path`, never note content, Constitution L2). Nesting
under `tomo` needs no schema round-trip and Hashi ignores it (its schema leaves
`tomo` open — `additionalProperties` unset). `instructions-diff` reads the block
and subtracts each recorded drop from both `expected["counts"]` and
`expected["expected_daily"]`, then surfaces a non-blocking observation. An
UNrecorded missing daily action still fails — the audit stays honest. This makes
instructions-diff a paired consumer of instruction-render for daily-note skips,
mirroring the delete_source paired-source contract.

## Manifest Entry Carries `attachments[]` (spec 031 T3.5)

WHY the per-item render loop reads `item.get("attachments", [])` and adds it
to the manifest entry dict, rather than deriving it later: the manifest entry
IS the only record `_build_move_asset_actions` (`lib/render_actions.py`) ever
sees per confirmed item — `build_actions()` never re-consults `confirmed`
for attachment data. Until this task, nothing populated `attachments` on a
manifest entry at all, which is why every one of T2.2's fixtures had to be
synthetic; this closes that gap for the first time, end to end.

WHY an instruction-only confirmed item (no `template`) loses its
`attachments` entirely: the per-item loop `continue`s at `:314` — before the
manifest entry is ever built — for any item with no template, since such an
item needs no rendered file. This is a DELIBERATE, PRD-documented limitation
(an item with no note move has nothing for an attachment to travel with,
matching the PRD's own out-of-scope note), pinned by
`test_instruction_only_item_produces_no_manifest_entry_attachments_dropped`
in `tests/test_031_t3_5_manifest_entry_attachments.py` rather than "fixed" —
there is no note move for the attachment to accompany in that case.

## `kind` Is Projected Into `instructions.json`'s `tomo.skipped_assets` (spec 038 T3.2, v0.62.1)

WHY `tomo_block["skipped_assets"]`'s per-entry projection carries
`source`/`destination`/`reason`/`kind`. **This reverses the original decision,
and the reversal is the point of this entry — read it before changing the field
again in either direction.**

The original decision omitted `kind` and rested on two legs. The first was the
Constitution's L2 Performance rule ("trim unused fields aggressively, especially
in JSON payloads"): a field with no reader is pure liability, and nothing read
`kind` from this JSON — no Hashi consumer, no Tomo consumer, no test outside the
markdown-rendering path. The second was that `kind` was **derivable** here: a
`no_basename` skip never has a `destination`, a `collision` skip always does, so
a consumer needing the distinction could get it from `destination` alone.

Spec 038's T3.2 broke the second leg. `typed_name_refused` also carries
`destination: None` — deliberately, because the only destination in scope at the
point of refusal belongs to the *occupied* name, not to the name the owner typed,
and reporting it would misattribute it. So `destination` no longer separates the
no-destination kinds: `no_basename` and `typed_name_refused` are identical under
the old derivation rule.

That left two options and the owner chose this one (2026-10-01). Without `kind`,
the only remaining way to tell those two apart in this JSON is to parse the prose
`reason` — which is precisely what spec 038 exists to stop anyone having to do,
and what its own `refusal_reason` field was introduced to avoid one layer up. A
machine-readable discriminator beats a prose heuristic even when nothing reads it
yet. The L2 tension is real and is accepted, not dissolved: this is still a field
with no reader today, kept because the cheap alternative became unsound rather
than because a consumer asked for it. If a future audit trims it, the derivation
rule must not be restored with it — it is wrong now, permanently.

**On the guard that was supposed to prevent this.** The omission was pinned by a
test asserting `kind` absent from every JSON entry, written "specifically so a
later 'just add it back' change is a decision made against a red test, not a
change nobody notices". That mechanism worked exactly as designed: the test went
red when T3.2 added the field. It was then updated to assert the field present —
which, without this entry, would have been the "change nobody notices" arriving
by the back door, the guard disarmed rather than heeded. The red test did its job;
what nearly failed was the step after it. The updated test
(`tests/test_031_t2_skipped_assets_report_wiring.py`) now pins the field's
presence, so the guard still fires in both directions — but a future reader who
finds a green test and this entry should understand the reversal was deliberate
and argued, not incidental.


## Tracker syntax and section are read from config here, not round-tripped (#162, v0.45.0)

(`load_tracker_fields` lives in `lib/tracker_proposals.py` since spec 052: Pass 1 reads the
current value where Pass 2 will write.)

WHY `load_tracker_fields` reads `shared-ctx.json` at Pass 2 instead of the
values travelling with each tracker from Pass 1: they cannot travel. The
suggestions-reducer collects a tracker as
`{field, value, reason, source_stem, source_section}` and the aggregated
`## Daily Notes Updates` block renders neither `syntax` nor `section` — they
are not user decisions, so the review document has no reason to show them.
`suggestion-parser` reads that block back and can only reconstruct what was
printed. Both values were therefore absent by the time
`_build_daily_update_actions` ran, and every tracker action was emitted with
`syntax="inline_field"` and `section=None`.

That is invisible for a field whose configured syntax *is* `inline_field` —
12 of 15 in the reference vault. It is not invisible for a `callout_body`
field. Hashi reads `section` only in that branch
(`Hashi/src/actions/updateTracker.ts`), and its `inline_field` handler returns
`failed: Tracker field not found` when the field is not already present in the
daily note rather than inserting it under the configured heading. The three
`callout_body` fields in the reference vault survived only because the daily
template already contains them and the inline matcher's optional `(?:>\s+)?`
group happens to match a line inside a callout.

Note that fixing `section` alone would have changed nothing: `syntax` would
still default to `inline_field`, and that branch never reads `section`. The
two had to be recovered together or neither mattered.

Two alternatives were considered and rejected:

- **Carry both through the wire**, as spec 031 did for attachments. Rejected
  because the markdown path — the one taken when the user only ticks
  checkboxes, which is the normal case — stays lossy, so the fix would apply
  only when the JSON sibling had been edited.
- **Re-derive from `vault-config.yaml`**, which this script already loads.
  Rejected because the flattening lives in `shared-ctx-builder.build_tracker_fields`
  and pulls in four helpers plus keyword and description synthesis that Pass 2
  has no use for. `shared-ctx.json` already holds the flattened result, so
  reading the derived artifact avoids duplicating that logic.

`--shared-ctx` defaults to `tomo-tmp/shared-ctx.json`, matching the reducer's
own default and the cwd the synthesis-conductor invokes both scripts from, so
no caller needed changing. The loader fails open to `{}` on a missing,
unreadable, or shapeless file, and every per-field lookup falls back to the
action's own value and then to the previous default — so an absent config
yields actions byte-identical to those emitted before this existed. That
property is asserted directly rather than left implicit, by comparing whole
action dicts rather than selected fields.

## The #116 Guard Now Has Three Outcomes, Not Two (spec 034 T5.0)

WHY `filter_missing_source_notes` no longer keeps an item when Kado errors:
the old fail-open treated "could not check" as "exists", which KEPT the item.
It then reached the body read, got an empty string, and fabricated exactly the
empty stub #116 exists to prevent. The guard failed in both directions at once
— it dropped items whose notes existed (because it probed the wrong path) and
admitted items whose notes it could not check.

Not rendering an unverifiable item is recoverable: the source note is untouched
in the inbox and the next run proposes it again. A fabricated stub is not — it
lands in the vault as a real note with no content and a `link_to_moc` pointing
at it. So the unverifiable case fails CLOSED, and is reported as unverifiable
rather than as a deleted note, because "the note is gone" and "Kado did not
answer" call for different actions from the user.

`client is None` remains a fourth case and still keeps everything: that means no
check was requested at all (offline/test mode), not that a check failed. The
client's answer is coerced with `bool()` rather than compared to `True` by
identity — a duck-typed client returning a truthy non-`bool` has answered, and
reading that as a non-answer would drop every item under a test double.

## A Dropped Item Has to Reach an Artefact

WHY `dropped_missing_source` now flows into `tomo.dropped_sources` in
`instructions.json` and a section in `instructions.md`: it previously reached
`stderr` and nothing else, with the exit code staying `0` and no trace in the
instruction set, `needs_attention`, or the rendered document. A user reading
`/inbox` output saw nothing at all; a user reading the scrollback saw "source
note missing", which misdiagnosed the common case — the note was not missing,
it was one folder down and addressed at the root.

The report is metadata only (Constitution L2): id, display name, `item_key`,
the path actually probed, a stable `kind`, and prose `reason` — never note
content. `kind` (`not-found` / `unverifiable`) is what renderers branch on; the
`reason` is for a human and must never be parsed. An unrecognised `kind` gets no
remedy at all rather than inheriting another one's — misdiagnosing the cause is
the exact failure this section was rewritten to stop, so a third drop kind added
later fails loudly instead of quietly reading as one of these two. It is nested
under the permissive `tomo` block, which is documented as evolvable without a
coordinated round-trip, so Hashi ignores it and the wire schema is untouched
(CON-4). The rendered wording distinguishes the two causes, because a drop with
a key means the note moved or was deleted, while a drop without one means only
the inbox root was tried.

## `item_key` on the Manifest Entry Is Tomo-Internal

WHY the manifest entry carries `item_key` even though `manifest.json` is a
backwards-compat artefact: `_build_move_note_actions` walks the manifest, not
`confirmed`, so without it the move origin and the audio peer have nothing but
a display stem to work from. It never reaches Hashi — the action builders copy
named fields and never spread the manifest entry — which the shape comparison
against the pre-change builder confirms.

## The Destination Guard Runs Between Building and Resolving (spec 034 T5.3)

`validate_destinations` is called immediately after the action list is built and
**before** `resolve_target_moc_paths` / `resolve_section_names`, so a withheld
move costs no Kado lookups.

It runs for the garden-audit branch too. That branch emits no `move_note`, so
the pass is a proven no-op there — which is a better guarantee than an untested
exemption that would silently stop covering the branch if it ever emitted one.

The report reaches two artefacts: `instructions.json` under the permissive
`tomo` block (so Hashi ignores it and the wire schema is untouched, CON-4) and
`instructions.md` as its leading section. The whole entry is passed through
verbatim rather than projected field-by-field, because unlike `skipped_assets`
every field on it has a consumer — `instructions-diff` joins on
`dropped[].source_inbox_item` and `withdrawn_deletes` to reconcile the
withholding, and the renderer uses the rest.

Exit code is unchanged: a clash is a report, not an error, matching how the
`#116` source drop is handled. The audit downstream is where a run stops.

## Where the MOC-Bullet Qualification Sits in the Pipeline (spec 034 T5.5)

Two calls, deliberately far apart, because they need opposite timings:

- `contested_note_names(actions)` immediately after `build_actions` — the claim
  set must include the moves the guards are about to withhold, since a withheld
  claimant is exactly the note that returns after a rename.
- `qualify_contested_moc_links(actions, contested_names)` after **both**
  guards — the path written into the MOC must belong to a move that survived.

It reads one bare bullet, which `line_to_add` always is since spec 052. See
`docs/tomo/scripts/lib/render_actions.md`, "A
MOC Bullet Outlives the Run That Wrote It", for why the split exists at all.

## `merged_moc_proposals` Is Read AND Passed — Both, or It Is a No-Op (spec 034 T6.0c)

WHY this one metadata field gets a note of its own: unlike `destination_clashes`
and `attachment_suppressions`, which are computed inside this module, the merge
record is born in `suggestion-parser.py` and survives a JSON round trip. That
makes it the only entry in the metadata dict with **two** sites here rather than
one:

1. the read-back beside `confirmed_items` — which is **only a local variable**;
2. the literal dict passed as `render_instructions_md`'s second argument.

**(1) without (2) is a silent no-op.** `render_md.py` calls `metadata.get(...)`
on that literal dict and never sees anything bound at the read-back site. An
implementer who reads the record into a local and forgets the dict gets no
exception, no failing renderer unit test, and no rendered section — the run
simply goes on not telling the user what it merged, which is the exact defect
the record exists to fix.

This is why the T6.0c test drives `main()` over a real `suggestions.json` rather
than calling `render_instructions_md()` with a hand-built metadata dict: a test
that builds the dict itself proves the renderer and nothing about this wiring.
A paired-consumer count in the same test file pins that both sites exist.

### The Record Is Twin-Written, Like Every Sibling Withholding-Record

WHY `merged_moc_proposals` lands in **both** artefacts: `destination_clashes`
and `attachment_suppressions` are each written twice — into the `tomo` block of
`instructions.json` and into the render metadata — because the markdown is not
the only surface a reader works from. A workflow driven from the JSON would
otherwise never learn that one MOC was created where two proposals were
approved, which is precisely the CON-2 gap the record exists to close.

The first cut of T6.0c took only the metadata path and shipped the record to one
surface. The pattern it should have followed sat two lines from the edit.
Guarded `if merged_moc_proposals:` like its siblings, so a run with no merges
adds no key and a clean run's `instructions.json` is byte-unchanged.

WHY it is **not** an audit input: `instructions-diff` already reconciles
correctly after the merge — one proposal was approved as one Name, one
`create_moc` was emitted, `expected=1 actual=1 [OK]`. The record is provenance
for a reader. Feeding it into the audit's reconciliation is a different change
with its own blast radius.

## The Unresolvable-MOC-Link Withholding Crosses Three Sites Here (spec 034 T6.0d)

`filter_unresolvable_moc_links` withholds a `link_to_moc` whose target MOC the
run could not confirm. Three of the change's sites live in this file, and they
are not interchangeable:

1. **The call**, immediately after `resolve_target_moc_paths` — plus the stderr
   report, per link, with its cause.
2. **The `instructions.json` `tomo` block** (`unresolvable_moc_links`).
3. **The `render_instructions_md` metadata dict**.

WHY (2) is the one that is easy to skip and fatal to skip: `instructions-diff`
reads `instructions.json`, **not** the dict handed to the renderer. A fix that
does (1) and (3) produces a correct document and a wrong audit — the audit keeps
counting a link the renderer deliberately did not emit, reports
`RESULT: FAIL — count or coverage mismatch`, and `synthesis-conductor.md` halts
the run blaming Tomo for its own guard. This is T6.0c's "(3) without (4)" no-op
one level down, and it is why the T6.0d test drives `main()` and then feeds the
**written** `instructions.json` to `run_diff` rather than asserting on the
metadata dict.

WHY the record is metadata only (Constitution L2): id, MOC stem, source note
title, cause discriminator. Never the bullet text, never note content.

WHY it is guarded `if unresolvable_links:` like every sibling record — a run
that withholds nothing adds no key, so a clean run's `instructions.json` is
byte-unchanged.

## T6.4c — The Manifest Is Rewritten After the Guards

`manifest.json` is written once inside the render loop and rewritten after
`validate_destinations` and `suppress_moves_for_unfiled_attachments` if either
withheld a move. A run that withheld nothing does not rewrite it, so the common
path is byte-identical.

**WHY here and not earlier or later**: these two guards are the last passes that
can drop a `move_note` or `create_moc`. Everything after them drops only
`link_to_moc`, daily-note and `add_relationship` actions, none of which claim a
staging note. `filter_unappliable_relationships` is the last filter in the chain
and touches `add_relationship` only.

**WHY the manifest list itself is not mutated**: the run's closing log line
reports `rendered=len(manifest)`, which is how many notes were rendered — the
filtered file answers a different question, namely which of them `upload-rendered.py`
should write. Keeping the two apart preserves both.

Full rationale in `docs/tomo/scripts/lib/render_actions.md` (T6.4c).

## T4.3 — `tomo.delete_withdrawals`, a Top-Level Key Distinct From the Existing Nested `withdrawn_deletes`

**WHY the top-level key is `delete_withdrawals`, not `withdrawn_deletes`**:
`withdrawn_deletes` already exists — nested inside a `destination_clashes` or
`attachment_suppressions` entry, holding a **list of paths**
(`lib/render_actions.py`'s `_drop_moves_with_paired_deletes`), read by
`instructions-diff.py`'s `_subtract_withheld_moves` (`for path in
clash.get("withdrawn_deletes")`). Spec 036 T2.2's own deviation record
already rejected exactly this shape of collision once, for a different key
(`source_inbox_item`): "one key with two meanings is how the site-2 and
site-4 divergences this spec is fixing began." A new top-level
`tomo.withdrawn_deletes` holding full **records** (id, source_path, reason,
attributed cause) would repeat that mistake one key over — same name, two
levels, two shapes, in the SAME `tomo` block. `delete_withdrawals` names the
same fact (a delete was withdrawn) with no lexical overlap.

**WHY the record covers all five drop-causing guards, not just the two
`withdrawn_deletes` already covers**: `withdrawn_deletes` (nested) only ever
reports a delete orphaned by `validate_destinations` or
`suppress_moves_for_unfiled_attachments` — the two guards that report in the
`{clash/suppression: {dropped: [...], withdrawn_deletes: [...]}}` shape.
`withdraw_unjustified_deletes` (T2.1) withdraws on **any** guard's drop,
including `filter_missing_daily_notes` (Bug A, the headline case this spec
exists to close) and `filter_unappliable_relationships` /
`filter_unresolvable_moc_links`, none of which populate the old nested key at
all. A reader relying only on the nested key would never learn a Bug-A-shaped
withdrawal happened.

**WHY the join (`attribute_withdrawal_causes`, `describe_withdrawal_cause`,
`build_delete_withdrawal_reports`) lives in `lib/render_helpers.py`, not
`lib/render_actions.py` or `lib/render_md.py`**: `render_actions.py` already
does `from lib.render_md import bare_stem`, so a helper needed by BOTH this
file's stderr block and `render_md.py`'s markdown section cannot live in
either of those two without completing a cycle. `render_helpers.py` is the
one module in the render_* graph documented as a DAG leaf, importable by all
three siblings — see `docs/tomo/scripts/lib/render_helpers.md`.

**WHY the caller (here, not the join) normalises the five guards' three
report shapes into `drop_sources: dict[str, list[str]]`**: `destination_clashes`
and `attachment_suppressions` nest a `dropped` list of dicts inside each
clash/suppression record; `filter_unresolvable_moc_links` and
`filter_missing_daily_notes` and `filter_unappliable_relationships` each
return a flat list of skipped action dicts. Normalising at the call site
(where all five reports already exist as local variables, right before the
withdrawal pass) keeps the join itself a pure `dict[str, list[str]] ->
list[dict]` function that never needs to know these three shapes, or that
there are three of them.

**instructions-diff.py finding (checked, not wired)**: `delete_withdrawals`
is NOT read by `instructions-diff.py`. `derive_expected`'s daily-only and
tag-handler `expected_deletions` are built from the suggestions document
alone (Pass 1), before the renderer ever runs a guard — so a daily-note-
missing or unresolvable-tag-handler-group run can, independent of this task,
still show a coverage mismatch in `instructions-diff.py`'s audit, the same
class of gap `_subtract_withheld_moves` closed for `destination_clashes`/
`attachment_suppressions` (nested `withdrawn_deletes`) but that no
`_subtract_*` closes for `skipped_daily` / `unresolvable_moc_links` /
`skipped_rel`. This is a pre-existing gap T4.3 did not create — T4.3's own
success criteria are the three report surfaces, not the coverage audit — and
is logged in `docs/XDD/backlog.md` rather than left to be rediscovered.

## `sync_withheld_deletes_file` — a Run-Level Relay That Survives Being Called N Times (v0.18.0, 2026-09-18; superseded v0.19.0, 2026-09-18)

Superseded in part: the "header inside the file" mechanism this section
describes below shipped a Critical (relayed `<!-- run_id: ... -->` into the
user-facing chat report). v0.19.0 moves the run marker out of the file
entirely — see "Run Marker Moved to a Sidecar" below for what changed and
why. Everything else in this section (why the relay is a file, why it lives
one level above `--output-dir`, why append-across-entries) is unchanged.

WHY this exists: `3c8170c` (spec 036/035, "withheld delete no longer fails
coverage or stays silent to the user") taught `synthesis-conductor.md` to
`grep 'was **not** deleted'` out of `tomo-tmp/rendered/instructions.md` after
each entry's 3b, on the premise that Step 4's report needed those lines. That
premise had a hole its own author named: `instruction-render.py` is always
invoked with the fixed `--output-dir tomo-tmp/rendered`, so a Pass 2 run
processing N approved docs overwrites that file N times. The grep captured
entry K's notice into the conductor's own conversational memory before entry
K+1's 3b erased it — meaning the ONLY copy of entry K's notice, from entry
K+1 onward, was a haiku-tier agent's recollection of its own prior tool
output. Fragile in exactly the way this repo has already learned about
twice: "prefer deterministic rendering over LLM assembly" and "an agent
definition's rules are not what the LLM actually does." The user's original
requirement was "otherwise it might get lost" — a memory-dependent relay
across iterations is the very thing that gets lost.

WHY the fix is a file, not a bigger prompt: `instruction-render.py` already
owns every other Pass-2 artifact (`manifest.json`, `instructions.json`,
`instructions.md`) — it is the deterministic producer, the conductor is a
script-runner (STRICT block, top of `synthesis-conductor.md`). Moving the
relay into the producer means the conductor needs no cross-iteration memory
at all: Step 4 reads one file once, after every entry has rendered.

WHY the sentence is `_render_withdrawn_delete_notice(w)` called again, not
re-derived: that private helper (`lib/render_md.py`) is already the sole
place the "`⚠️ **Not deleted:** [[Note]] — <reason>`" bullet is composed for
`instructions.md`'s "## Source Deletions" section. Calling the same pure
function a second time, over the same `delete_withdrawals` list already
computed in `main()`, yields a byte-identical string by construction — there
is no second wording to drift out of sync with the first, the way there
would be if this new call site had its own template. `instruction-render.py`
already imports several of `render_md.py`'s underscore-prefixed helpers this
way (`_render_action_md`, `_compute_sha256`, …); this is one more.

WHY the file lives one level above `--output-dir`
(`tomo-tmp/withheld-deletes.md`, i.e. `out_dir.parent`, not inside
`tomo-tmp/rendered/`): the whole problem being fixed is that `--output-dir`
is overwritten per entry. A run-level artifact that must survive every
entry's 3b cannot sit inside the directory that IS overwritten each time.
`out_dir.parent` needs no new CLI flag — the sole caller always passes
`--output-dir tomo-tmp/rendered`, so `out_dir.parent` is always `tomo-tmp/`,
matching the path the requirement named directly. Tests that pass an
arbitrary `--output-dir` still get a well-defined sibling path; nothing about
the convention depends on the literal string `"rendered"`.

WHY the staleness rule is a header inside the file, not an external "has this
run started" flag the conductor manages: the requirement was explicit that a
notice from a PREVIOUS `/inbox` run must never appear in a LATER run's file
— worse than emitting nothing, per the brief ("a stale notice from a
previous run reported as current would be worse than none"). `--run-id` is
already threaded into every 3b call for exactly this kind of run-scoping
(F-47 T2.3's `tomo:` block uses it the same way). The chosen mechanism: the
file's first line is an HTML comment, `<!-- run_id: <RUN_ID> -->` — invisible
if the file is ever rendered as markdown, but a plain, cheap string compare
for the next call to check. A call whose `run_id` matches that header is
entry 2..N of the SAME run and appends (never truncates — entry 1's notice
must survive entry 2's call, the defect `3c8170c` shipped). A call whose
`run_id` does NOT match (file absent, or the header names an older run) is
the FIRST call of a NEW run: if this entry has notices, the file is
rewritten from scratch (new header, new content, old content gone); if it
has none, the stale file is deleted outright rather than left behind for a
later entry in this same new run to find and misattribute. `run_id is None`
(no run-id available — a caller that never threads one) makes the whole
function a no-op: without a run identity there is nothing to compare against
`same_run`, so the only two honest choices are "never write" or "always
truncate", and truncating the FIRST call of every invocation would silently
break the append behavior that makes this fix work at all. The one caller
that matters (`synthesis-conductor.md`, Step 2) always generates and threads
a `run_id`, so this path exists only for callers this module has no control
over (tests, or a future direct invocation), and staying silent is strictly
safer than guessing.

WHY "no file when nothing was withheld" is not merely "don't create one":
Step 4 was rewritten to read the file unconditionally after the work list is
processed. If a stale run's file were left behind — even correctly
attributed to an OLDER `run_id` the current run's header check would reject
— nothing downstream re-checks that header; the file's mere existence is
what Step 4 acts on. So a run with nothing to report must leave NO file, not
an empty one and not someone else's: `sync_withheld_deletes_file` deletes on
sight the moment it detects the file is not this run's (see above), even on
a call that itself has zero notices to add.

## Run Marker Moved to a Sidecar — the In-File Header Leaked Into Chat (v0.19.0, 2026-09-18)

WHY this exists: code-quality review of v0.18.0 found a Critical. The
run-level relay file's first line was `<!-- run_id: <RUN_ID> -->` — an
implementation detail, deliberately placed there so the next call could tell
"same run" from "new run" with a cheap string compare. But
`synthesis-conductor.md` Step 4 does `cat tomo-tmp/withheld-deletes.md` and
was told (in that same commit) that "its lines are already-sanitized
user-facing notices" and to "append the file's lines verbatim … one per
line." Both claims are false for line 1. Every run with a withheld delete
therefore relayed `<!-- run_id: 2026-09-18T10-00-00Z-aaaaaa -->` into the
user's chat report — exactly the internal-implementation leak (ADR-11) the
v0.17.0 → v0.18.0 change existed to prevent, reintroduced by the fix itself.

WHY the fix moves the marker out rather than telling Step 4 to skip line 1:
the review offered both. Telling Step 4 to `tail -n +2` (or the conductor to
remember "skip the first line") leaves a file whose correctness depends on
an LLM reading it with the right offset — the same class of fragility this
whole relay was built to eliminate ("prefer deterministic rendering over LLM
assembly," "an agent definition's rules are not what the LLM actually
does"). An agent that reaches for a plain `cat` out of habit — which is
exactly what the leak already proved happens — reintroduces the leak
silently, with no test able to catch it short of grepping the conductor's
own chat output. Moving the marker to a sidecar file makes the failure
structurally impossible: `tomo-tmp/withheld-deletes.md` contains nothing but
notice lines, so `cat`-and-relay is correct BY CONSTRUCTION, and the doc's
claim that "its lines are already-sanitized user-facing notices" is now
literally true rather than true-except-line-1.

WHAT changed: the run identity moves to `path.with_suffix(".run_id")` —
`tomo-tmp/withheld-deletes.run_id` — a plain-text file holding only the run
id, read and written alongside `tomo-tmp/withheld-deletes.md` but never
itself relayed anywhere. "Same run" now means BOTH files exist AND the
sidecar's content equals the incoming `--run-id`; anything else (either
file missing, both missing, or the sidecar naming a different run) is
staleness, exactly as before. The two files are always created, appended
to, and removed together — never independently — so a half-present state
(sidecar without `.md`, or `.md` without sidecar, e.g. from a prior version
of this script, a partial write, or manual tampering) can never be
misattributed to "same run, safe to append." It is treated as stale like
every other non-match: rewritten together (if this entry has notices) or
deleted together (if it does not).

WHY half-present is stale, not an error: `sync_withheld_deletes_file` has no
way to know WHY only one file exists — a crash mid-write, an old run's
leftover, or a hand-edited directory all look identical from here. Treating
it as stale is the same conservative choice `run_id is None` already makes
elsewhere in this function: when same-run cannot be positively established,
the safe default is "this is not my run," never "assume it's mine."

NOT addressed: atomic writes (temp file + rename) so a crash between writing
the sidecar and writing `.md` can't itself produce a half-present state.
Declined as out of scope for this fix — low probability, no vault write
involved, and the half-present state that would result is already handled
correctly (as stale) by the logic above, so the failure mode is "one entry's
notice is treated as a new run" rather than data corruption or a leak.

## The Remedy Is Read AND Forwarded — Both, or It Is a No-Op (spec 037 T3.0, v0.60.1)

`instruction-render.py` pulls `attachment_conflict_remedies` off the parsed
suggestions JSON and passes it to `build_actions`, which forwards it to
`_build_move_asset_actions`.

This is the same shape as `merged_moc_proposals` (spec 034 T6.0c) and fails the
same way: a read without a forward compiles, runs, passes every test that
inspects the parser's output, and does nothing. The whole point of the field is
what happens at the far end of the chain, so both halves are asserted — one test
checks what `build_actions` was actually called with, and one runs a real parser
`main()` into a real `instruction-render` `main()` end to end. A parser-side
assertion alone cannot see a missing forward.

**Why `.get(key, [])` rather than a required key.** It matches how every other
field is pulled from `suggestions` in this file, and both producers — the
markdown `main()` and `build_from_wire` — always emit the key explicitly. The
default is reached only by a `suggestions.json` cached before spec 037 existed.

That default is worth naming precisely, because its failure mode is quiet: a
missing key yields `[]`, which means no remedy is found for any conflict, which
means every conflict falls through to the behaviour of `ignore` — the move is
emitted against the occupied destination and refused downstream. The owner's
choice is discarded without a word. That is an acceptable posture for a
stale-cache edge case and an unacceptable one for a typo in a key name, which is
why the name is now fixed in the SDD's Interface Specifications rather than
living only in three files that happen to agree.

## The Embed Rewrite Lives Between the Render and the Write, Not in `render_actions.py` (spec 037 T3.3)

*Superseded by spec 039 T4.4 — the rewrite reads the attachment plan built before the loop; see the T4.4 section.*

The 2026-09-15 failure this spec exists to close (README.md Context) left an
Atlas note filed correctly while its body still embedded
`![[Scans/karte.png]]` — an inbox path the attachment had never actually left,
because nothing renamed that attachment in that run. T3.1 taught
`_build_move_asset_actions` to recompute a renamed attachment's destination.
This task is the other half of a rename: the file moves under a new name and
the note that embeds it has to say so.

**Why here, and why this window.** `_build_move_asset_actions` runs from
`build_actions`, which is called (instruction-render.py:~614) only after every
item in the per-item loop has already rendered its body and written it to
disk. By the time a move action exists, the body it would need to correct is
already on disk under the old embed. The rewrite therefore cannot consult the
move action — it has to recompute the new basename itself, straight from
`attachment_conflict_remedies[source].proposed_name`, the same source data
`_build_move_asset_actions` reads. The call sits between the render
(`rendered = render_via_script(...)`) and the write
(`rendered_path.write_text(rendered, ...)`) for the same reason C5's filename
disambiguation and the tomo: block stamp do — it is the last point in the loop
the body can still change before it becomes a fact on disk.

**Why a separate module (`lib/embed_rewrite.py`) instead of inlining the regex
here.** The rewrite reuses `attachment_index._EMBED_RE` — the one place this
repo already parses `![[...]]` vs `[[...]]` — but needs to WRITE, not just
read: preserve an alias/anchor tail, skip fenced code blocks, and rebuild the
bare new basename. None of that belongs mixed into the per-item render loop's
control flow, and attachment_index.py is a reader with no fence-handling of
its own to extend.

**Why basename matching, accepted rather than engineered around.** A
confirmed item's `attachments[]` holds resolved, inbox-relative paths;
`inbox-triage.py` only keeps the owner's as-typed `embed_target` for
UNRESOLVED references (`:325,340`) — a resolved one is only ever a path. But
the note body holds whatever the owner actually typed: bare, path-qualified,
aliased, anchored, or none of those if the attachment isn't embedded at all.
Basename is the only handle common to both sides. This breaks, in principle,
when one note embeds two different attachments from different inbox folders
that happen to share a basename and only one of them is renamed — the rewrite
cannot tell which literal embed text (if both are bare, e.g. two
`![[karte.png]]`) belongs to which source path, and could rewrite the wrong
one or both. This case is accepted, not handled: it requires the SAME basename
to collide twice in one run from two different folders, which the destination
`claimed` check in `_build_move_asset_actions` already treats as a naming
conflict on the FILING side, so it is already a rare, reported situation
before the embed rewrite ever runs.

**Why the render-time rewrite may outrun the move (owner ruling
2026-09-27).** A renamed destination still passes through the in-run
`claimed` check in `_build_move_asset_actions`, which runs after every body in
this loop is already written. A second attachment in the same run can claim
that exact renamed destination first, dropping the first as `kind: collision`
— after its owning note's embed has already been rewritten to the name that
lost the race. Two fixes were considered and rejected: moving the write-to-
disk after `build_actions` (correct, but restructures a loop every Pass 2 run
goes through, for a corner case that loses nothing), and pre-checking proposed
names against each other before rendering (duplicates the `claimed` rule in a
second place). The accepted outcome is a held note, not a mis-filed one:
`kind: collision` (unlike `vault_collision_held`) still suppresses the owning
note's move via `suppress_moves_for_unfiled_attachments`, so the note stays in
the inbox with its attachment, and the run reports the collision. Re-running
Pass 2 after the reported collision is resolved files everything correctly —
this pass holds no memo of the earlier clash. See SDD/Runtime View, "A renamed
embed is written before the move is known to survive."

## `attachment_conflict_remedies` Reaches The Renderer's Metadata Dict Too (spec 037 T4.2)

`main()` has read `attachment_conflict_remedies` since T3.0 and forwarded it
to `build_actions` (see "The Remedy Is Read AND Forwarded" above), but the
`render_instructions_md` metadata dict never got a copy — the SAME shape as
that section describes, one level further down the chain: a transport with
one leg missing compiles, runs, and quietly does nothing at the end that
needed it. Nothing needed it there until T4.2's `## Skipped` addition
(`## Skipped` Gains a Second, Independent Report, `docs/tomo/scripts/lib/
render_md.md`) needed to see which sources were `ignore`d — `skipped_assets`
alone cannot say that; `ignore` never produces an entry there.

Deliberately NOT projected into `instructions.json`'s `tomo` block, unlike
`skipped_assets`, `destination_clashes`, and friends: `instructions-diff`
does not need it (an `ignore`d move is still a normal, counted `move_asset`
action — the audit already reconciles it correctly, same as `merged_moc_
proposals`'s "not an audit input" reasoning above), and nothing else reads
`instructions.json` for this. The renderer's dict is the only consumer this
task has.

## A Withheld Attachment Reaches the Shell (spec 038 T4.5, v0.63.0)

WHY a second relay file, and why the first step of building it was an
**extraction** rather than a write.

A withheld attachment was reported in three places and none of them was the
shell: the wire, the instruction document's "**Attachments still in the inbox**"
block, and a `[warn]` line on stderr. A skip is not an error, so this script
exits 0, `synthesis-conductor.md`'s Step 3b treats exit 0 as plain success, and
its Step 4 report lists the document count, the coverage audit, drift warnings
and withheld *deletes* — never skipped assets. Measured 2026-10-03. The owner's
loop depends on the missing step: see it in the shell, go back to the
instructions document, change the decision, re-run `/inbox --pass2 --force`.

Nothing was invented. T4.5 re-applies spec 036's withheld-delete relay, and
`sync_withheld_deletes_file` was generalised to `sync_notice_relay_file` rather
than cloned — one mechanism with one set of staleness semantics, each caller
owning a distinct path whose sidecar derives from it, so two relays never
contend. 036's call site and
`tests/test_instruction_render_withheld_deletes_relay.py` moved with it and
stayed green. The relay filenames became the module constants
`WITHHELD_DELETES_RELAY` / `WITHHELD_ATTACHMENTS_RELAY` because the agent's
runtime prompt must name the same files, and a drift on either side is silent in
a live run — a missing `cat` simply reports nothing withheld.

### One Source, Two Surfaces — Why the Extraction Was a Precondition, Not a Tidy-Up

The delete relay's whole trick is that its sentence is already a function:
`_render_withdrawn_delete_notice` lives in `render_md.py` and this script calls
it a **second** time to build the relay, so the two surfaces cannot drift apart.

The asset bullet was not a function. It was built inline inside
`render_instructions_md`'s loop — a per-`kind` `if`/`elif` chain assigning
`remedy`, then one `body_parts.append(f"- ⚠️ **Attachment not filed:** …")`. So
the extraction of `_render_skipped_asset_notice` had to come first. Skip it and
"one source, two surfaces" is unachievable by construction: the relay would be
re-deriving the sentence, which is the drift this spec had already spent four
tasks paying for.

The extraction's own risk — that it changes the document while claiming not to —
is closed by `test_extraction_preserves_rendered_document_byte_identical`, whose
four kinds' notice strings are whole-string literals captured at `HEAD` *before*
the extraction. That order is what makes it a pin: the gate's first proposal was
to compare against "the document generated by the old inline code", which is not
achievable, because after the extraction that code no longer exists to compare
with.

### Why the Mutation Test Must Not Be Deleted as Redundant

`test_mutating_the_notice_function_moves_both_surfaces` patches
`_render_skipped_asset_notice` to emit a fixed broken line and asserts BOTH
surfaces become it. It looks redundant beside the two comparison tests, and it
is not — established by running the mutation that matters rather than the one
that was easy.

A relay that re-derives its line by **copy-pasting** the notice function's body,
so both surfaces emit byte-identical strings today, kills **only** the mutation
test: `1 failed, 7 passed`. The two comparison tests pass, the byte-identity pin
passes, the whole-line relay test passes. A duplicate differing by one character
*is* caught by the comparison tests — that is the divergent case, and it is why
the mutation test briefly looked redundant. The realistic regression is a
duplicate that agrees today and drifts when one copy is edited, and every test
that compares the two surfaces is blind to it precisely because they genuinely
agree.

In one line: **comparing two surfaces proves they agree; only mutating their
shared source proves they cannot disagree.** That is the property T4.5 was asked
to establish.

| test | divergent duplicate | identical duplicate | the sentence regressing |
|---|---|---|---|
| `…relay_lines_are_the_documents_own_bullets` | catches | **blind** | blind |
| `…a_new_run_replaces_a_previous_runs_notices` | catches | **blind** | blind |
| `…mutating_the_notice_function_moves_both_surfaces` | catches | **catches** | blind by design |
| `…extraction_preserves_rendered_document_byte_identical` | blind | blind | catches |

Four tests, four distinct columns, no two fully overlapping, and the mutation
test owns a column alone. That table is the standing reason it stays.

### Why the Mutation Patches `__globals__`

The full rationale for the mutation's mechanics, moved here from the test's own
docstring (T4.4, 2026-10-03) because it is **generalisable Python semantics, not
a fact about this test** — the test keeps what is patched, why there are two
patches, and the one-line reason the globals form cannot miss.

`from X import Y` binds the function **object** into the importing module's own
namespace at import time, while `import X` resolves through `sys.modules` at the
moment of the lookup. The two can diverge. A name lookup at call time resolves
through the **calling function's** globals, so the dict that decides which
function a call site reaches is the call site's own `__globals__` — not any
module object a test can reach by importing.

That is why `monkeypatch.setattr(lib.render_md, "_render_skipped_asset_notice",
…)` can miss a surface silently. Measured 2026-10-03 in isolation: with a second
live copy of `lib/render_md.py` under the same `sys.modules` key, the
module-attribute patch left the **document** surface rendering real sentences
while the test still passed its other assertions. A guard against a silent code
path that was itself able to pass silently — this spec's own defect class
appearing inside the guard against it.

The rule to carry away, which is why this belongs in the WHY layer rather than
in one test: **when you mutate a function to prove two call sites share it,
patch the globals of each containing function, never a module reached by
`import`.**

### An Unattributed Intermittent Failure, Recorded Rather Than Closed

`test_mutating_the_notice_function_moves_both_surfaces` failed **once** in a
full-suite run (`1 failed, 4512 passed, 4 skipped`), before the `__globals__`
hardening in `786d746`. It passes alone and in its own file. Not reproduced in
17+ subsequent clean full-suite runs (total 4517 every time), and the assertion
text was never captured.

Ruled out, so the next person starts here rather than re-deriving it:

- **not an ordering dependency** — no `pytest-randomly`, no `pytest-xdist`,
  nothing in `pyproject.toml` affecting order, so collection order is
  deterministic;
- **not stray relay artifacts** — the relay path is per-test under `tmp_path`;
- **not a second `render_md.py`** — only one exists on disk, and no test evicts,
  reloads or reassigns `sys.modules["lib.render_md"]`;
- **not upstream pollution** — both T4.5 test files sort adjacently and share one
  fixture, so anything polluting both would have taken the byte-identity pin down
  too. One failure, one test body.

**The `__globals__` fragility is NOT offered as the explanation.** It is a real
defect, proven in isolation and removed on its own merits. Nine of the clean runs
were made against the **un-hardened** form at `b8dbe35` with a diagnostic probe
armed — the only configuration that could still exhibit a patch-miss — and the
probe never printed. Nine clean runs at the observed one-in-three would be a 2.6%
outcome, which says the rate is lower than observed or the trigger is
environmental. Neither is "fixed". One detail argues against the last surviving
hypothesis rather than for it: the worktree runs varied **more** in which tests
executed (4–7 skips against 4–5 in the main tree, the network-dependent
wire-parity tests being less reliable there) and still produced no reproduction,
so "which tests ran differed between runs" is weaker as an explanation after the
hunt than before it.

If it returns: make it deterministic, or quarantine it **loudly**. Do not delete
it on the theory that the other tests cover it — per the table above, they do
not.

### Two Facts the Docstrings Do Not Carry, Both Measured

*The first fact is superseded by spec 039 T4.4 — the plan is built once before
the render loop and `rewrite_attachment_embeds` writes only the plan's decided
`embed`, so a withheld source (embed None) never has its body rewritten and the
note and the document no longer disagree (F4-AC8). The second fact still holds:
the rewrite is reached only inside the per-item render loop, for items that have
a template. What follows is the pre-T4.4 measurement, kept as history.*

**The owner is told about a withheld move in a document whose staged note body
has already been rewritten.** `rewrite_renamed_embeds` runs per entry, between
the body being produced and written, while `build_actions` — and therefore the
decision to withhold — does not run until every entry has rendered. So a note
staged for creation can carry `![[karte (2).png]]` in its body while the same
run's document says the attachment is still in the inbox. This is an
**inconsistency, not data loss**: the original file stays where it is, nothing is
overwritten, and the owner has both statements in front of them. The distinction
is recorded deliberately, because an earlier draft of this entry overstated it as
a loss.

**Only notes Pass 2 CREATES are affected.** The rewrite is reached solely for
items that have a template, so an existing vault note that embeds a withheld
attachment is never touched by it.

### One Inherited Wart, Named So Nobody Silently Softens It

The per-`kind` remedy chain ends in a loud fallback — `(No remedy defined for
skip kind '…' — check render_md.py)` — and the relay now puts that sentence in
the shell, filename included. It is deliberate: an unrecognised kind must not
inherit another kind's instruction, and a silent default is how a wrong remedy
reaches an owner. Leave it loud. A filename in a user-facing line is a fair thing
to object to; raise it rather than softening it in place.

### Why Step 4 Gets a Wiring Guard and Not an Output Test

The TDD gate asked for a test capturing Step 4's synthesised report and asserting
the relay lines appear in it. Declined, and the reason is structural:
`tomo/dot_claude/agents/synthesis-conductor.md` is an LLM-loaded runtime prompt,
not code. There is no Step 4 output for pytest to capture, because the report is
produced by a model following a prompt at runtime, and this repo has already
recorded that an agent definition's rules are not what the LLM does. Asserting
the instruction text exists in the file asserts only that a string is in the file
someone just wrote it into.

What was built instead is `TestAgentWiringGuard`: the runtime file must reference
the same relay path the writer writes. One assertion, one direction — the path,
not the prose. It catches the two failure modes that are otherwise silent in a
live run: the instruction deleted while the writer stays, and either side
drifting to a different filename. The executable check on the report itself is
Phase 5's live run.

## The Attachment Plan Is Built at the `build_actions` Call (spec 039 T4.3, v0.64.0)

`attachment_conflict_remedies` no longer reaches `build_actions` as an
argument: it reaches it inside the attachment plan (`attachment_plan=`), built
here from the remedies, a `VaultFolderLookup` and a basename census over the
run's Kado client. The 037 T3.0 transport tests now spy on
`build_attachment_plan` for the "read AND forwarded" guarantee above; the
mutation they exist for — read the key, never forward it — is caught the same
way.

**Only items with a template are planned.** The render loop skips an item
without a template, so it never reaches the manifest and its attachments were
never filed. Planning them anyway would let such an item's attachment claim a
target first and turn a rendered item's move into a `collision` — a change no
owner asked for. An item that has a template but fails to render *is* planned
(SDD ADR-1 accepts this); the move builder still emits nothing for it, because
it projects only attachments named in the manifest.

**No client, no plan.** A client is created whenever there are confirmed
items; with none (a daily-only run) the manifest is empty and there is nothing
to file, so no lookup and no census are constructed and `build_actions` gets
`attachment_plan=None`. A garden-audit run never reaches `build_actions`.

*Superseded by spec 039 T4.4 (next section) for where the plan is built.*

**Built at the call, not before the loop — for now.** T4.5 moves the build
before the render loop so the embed rewrite (T4.4) can read the same plan; it
sits here in T4.3 so the move builder could become a projection without
reordering the run in the same change. Until T4.5 the folder lookup is a
second instance beside `make_folder_listing(client)`'s, so a folder that is
both an asset target and a note destination may be listed twice.

## The Render Loop Writes the Plan's Embeds (spec 039 T4.4, v0.65.0)

The embed rewrite now reads the attachment plan, so the plan has to exist
before the first note is rendered: it is built after the confirmed list is
final (`filter_missing_source_notes`, `backfill_supporting_items_parents`) and
before the loop, with the same template-bearing filter and the same lookup and
census construction T4.3 used, and the **same object** is passed to
`build_actions`. One plan per run means the moves and the embeds cannot
disagree, and a move withheld for a run-level reason (`collision`,
`no_basename`) no longer leaves a staged note rewritten to a name that was never
filed — the inconsistency recorded under "Two Facts the Docstrings Do Not
Carry" is closed.

This is the part of T4.5's relocation the rewrite cannot work without, and only
that part. Still T4.5's: the counters (`folder_listing_calls`,
`basename_searches`, `basename_pages`) into `cost_history`, and handing
`validate_destinations` a view of the same `VaultFolderLookup` instead of a
second listing through `make_folder_listing(client)`.

**Garden-audit runs build no plan** and so rewrite no embed, exactly as T4.3
built none for them. Nothing changes in practice: `garden-audit-parser.py`
emits neither a `template` (so the loop renders none of its items) nor
`attachment_conflict_remedies`.

**A harness with a bare `MagicMock` Kado now sees qualified embeds.** The
census cannot count through it, an unanswered count qualifies the embed
(F4-AC6), so a test that pins the bare name gives the run a `FakeVault`
(`tests/attachment_plan_fakes.py`) through `VaultFolderLookup` and
`make_basename_census`.

## One Lookup, One Census, One Cost Entry (spec 039 T4.5, v0.66.0)

`main()` builds one `VaultFolderLookup` (K2) and one basename census (K3)
whenever it has a Kado client, before the render loop, and every reader in the
run asks those two objects: the attachment plan, and `validate_destinations`,
which now receives the lookup's `notes` view instead of
`make_folder_listing(client)`. WHY: `make_folder_listing(client)` built a
second, private lookup, so a folder holding both an attachment target and a
note destination (an owner typing the note's own folder for an attachment) was
listed twice — once per guard. ADR-2 and F3-AC7 ask for one raw listing per
folder shared by every reader; the lookup caches the raw listing precisely so
the second reader can derive its own view from it.

The lookup and census are built whenever a client exists, including on a
garden-audit run that builds no plan. Construction costs no Kado call; a
garden-audit run emits no `move_note`, so the note guard lists nothing, and
its output is byte-identical to before (pinned by
`tests/fixtures/039-t4-5-unaffected-runs/expected.json`, recorded at 0e8835a6).

**The cost-history entry (C1-AC1).** With `--cost-history <path>`, the render
appends one entry through `lib/cost_history.build_entry` — the same helper the
reducer and triage use, so the shape cannot drift — after `instructions.md` is
written (the same placement as the reducer's: after the last artefact, so an
aborted run records nothing). It carries the reducer's keys plus
`basename_searches` and `basename_pages`, read off the run's census, and
`folder_listing_calls` / `distinct_destination_folders` read off the run's
lookup — so they count the attachment guard and the note guard together.

- `action` is `render`: triage already appends its own `synthesize` entry for
  a Pass 2 run (`synthesize` is not in `DOWNSTREAM_COST_ENTRY_ACTIONS`), so
  reusing that action would make one run look like two triage runs.
- `base_kado_calls` is `0`: the base is defined as triage's fixed pipeline
  cost (the recursive listing and the embed extraction), which the render
  process never spends. This is a measured zero for this process, not an
  untaken measurement.
- A run with no Kado client (daily-only) writes measured zeros for
  `folder_listing_calls`, `distinct_destination_folders`, `basename_searches`,
  `basename_pages` and `total_kado_calls`. With no client no lookup could have
  run, so the zero is a measurement — unlike `cost_history.md`'s "omit when not
  measured" rule, which covers counters the process could have taken.
- `total_kado_calls` is the client's own round-trip counter
  (`observed_call_count`), never declared.
- `item_count` is the confirmed items left after the missing-source filter.

WHY the flag defaults to absent, unlike the reducer's cwd-relative default:
dozens of host tests drive `main()` from the repo root, and a default path
would append into the repo's `state/`. The conductor does not pass the flag
yet; wiring it into `synthesis-conductor.md` step 3b is a separate change to a
runtime file the LLM reads.

A run with no attachment pays no census and no asset-folder listing: the plan
asks the lookup and the census only per attachment source, so their counters
stay at zero and the only listing is the note guard's (F3-AC7).

## The Attachment Relay Also Carries Unchecked Targets (spec 039 T5.1, v0.67.0)

WHY `withheld-attachments.md` holds a second kind of line rather than a third
relay file: ADR-8 emits a move whose target the vault did not answer for and
reports it as not checked, in the instruction document and in the shell (SDD
Error Handling). A third file would be a third `cat` in the conductor and a
third staleness pair for no gain — the lines are already-sanitised notices like
the others, and `sync_notice_relay_file` does not care what they say. The
lines come from `unchecked_target_notices(actions, reports)` over the final
`actions`, so a move a guard withdrew is never relayed, and each is the line the
move's block in `instructions.md` carries. One line per target, never a count
(038 C1). The filename stays: renaming it would move the wiring guard and the
conductor together for a cosmetic gain.

`attachment_reports` (`AttachmentPlan.reports_by_source()`) is computed once
there and handed to `render_instructions_md` in the metadata, so both surfaces
read the same object.

## An Extension Whose MOC Is Gone Is Withheld Before the Build (spec 042 T4.4)

`filter_missing_extension_targets` runs right after
`filter_missing_source_notes`, for the same reason: it takes an item out of
`confirmed` before anything uses it, so no `up::` and no MOC line is emitted
for a MOC that was renamed or deleted after the proposal was written (PRD edge
case "MOC renamed or deleted"). If the item were kept, every member would get
`up:: [[X]]`, a link that leads nowhere.

WHY exact-stem hits only: Kado's `byName` matches substrings, so "Health MOC"
also finds "Health MOC Archive". Only a hit whose file stem equals the name is
that MOC.

WHY three withheld kinds (`absent`, `unverifiable`, `ambiguous`), and none of
them kept: `absent` means Kado answered and no note has that name.
`unverifiable` means the lookup failed. As with an unreadable source note,
nothing is written for a MOC the run could not confirm. `ambiguous` means two
notes have that exact stem in different folders. Every member would get
`up:: [[X]]`, and Obsidian picks one of the two notes. The run cannot know
which one the user meant, so it asks for a path rather than guessing. The
existing `link_to_moc` resolver takes the first hit in that case; an extension
withholds instead, because it writes N links, not one.

WHY no Kado client means keep: `client is None` happens only when nothing is
confirmed (main builds a client whenever `confirmed` is non-empty), and
`filter_missing_source_notes` keeps everything in that case too.

The kept item carries `target_moc_path`, so `_build_moc_extension_actions`
asks `outgoing` about the same MOC that was checked here. Withheld items are
reported in `tomo.withheld_extensions` (for `instructions-diff`) and under
"## Skipped" in `instructions.md`. Each builder record is reported in
`tomo.extensions`, and a failed already-linked check gets its own note in
`instructions.md`.

WHY the render loop names an extension instead of printing
`SKIP: no template`: the extension is not skipped. Its actions come from
`confirmed` in `build_actions`, and a "SKIP" line made a working extension look
dropped.

The filter drops a confirmed item, not an action, so it is not a withdrawal
guard. `drop_sources` and `WITHDRAWAL_GUARDS` stay at five.

## Filenames Use Local Time, `generated` Stays UTC (#202)

WHY: the prefix of a rendered note and of `md_peer` is what the owner reads in the
vault, and in UTC it sat two hours off and could carry the wrong date near midnight.
`generated` is a machine timestamp and stays UTC. `upload-rendered.py` derives the
instruction filenames from `generated`, so it converts to local time as well; if it
did not, `md_peer` would name a file that was never written.

## Section Actions Render Copy-Ready (spec 045 T1.5, render_md v0.37.0)

PRD F5-AC9: a user without Hashi applies the review by hand from
`instructions.md` — "the section text ready to copy, the target note and the
exact place". Two things in `lib/render_md.py` stood in the way (SDD "Known
Technical Issues"):

- `insert_under_marker` rendered its content as a nested blockquote (`  > line`),
  so copying it gave the user `> ` prefixes and a two-space indent to strip from
  every line, and a line that was itself a quote or a heading became ambiguous.
  Its heading said "Insert under" for every placement, which is wrong for
  `before` (the block goes *above* the anchor) and silent about `inside`.
- `replace_section` had no branch at all: it fell to the
  "(unknown action: replace_section)" placeholder and, through
  `_md_section_for`'s trailing default, into "## New Files" — a rerun's
  replace would have been listed as a new file with no content.

WHY a fence and not a blockquote: a fenced code block is the one Markdown
construct Obsidian shows verbatim and copies verbatim — no prefix, no indent,
no re-interpretation of the lines inside it. The fence is one backtick longer
than the longest backtick run in the content (at least four), the same rule
`note-instructions.py` already used for `view.md`, so a code block inside the
review section cannot close the fence early. The rule now lives once, as
`lib/render_helpers.fence_for`; `note-instructions.py` imports it rather than
keeping its own copy (see `docs/tomo/scripts/lib/render_helpers.md`).

WHY the placement wording names the anchor heading and only that: the user
has to find *one* line in the target note and know which side of it the block
goes. The three placements the schema allows are worded as Hashi applies them
in `Hashi/src/actions/insertUnderMarker.ts` (`insertUnderMarker`): `before` =
immediately above the anchor heading line and `after` = immediately below the
heading line, above the section's own body — both from `anchorLine` /
`insertAfter` of `resolveAnchor` in `anchorResolver.ts`; `inside` on a heading
= as the last lines of that heading's section, above the next heading of the
same or higher level — from `locateSection` in `sectionLocator.ts`, the one
placement `insertUnderMarker` resolves without `resolveAnchor`. `/review`
emits only `before` and `inside` (SDD ADR-3 — `after` would put the review
above the user's own text), but the renderer words whatever placement an
action carries rather than refusing one, because the tag-handler consolidation
already emits `insert_under_marker` with its own placements and this renderer
serves both.

WHY `replace_section` has its own heading, "Replace the body of `…`": the
reader must not mistake a replace for an insert. An insert adds; a replace
discards everything between the heading line and the next heading of the same
or higher level and keeps the heading line. The block says so in one line and
then gives the new body in the same fence, so applying by hand is select-
and-paste rather than merge. It is grouped with `insert_under_marker` in
`_md_section_for` (the "Tag-Handler Updates" bucket) because the two are
siblings — same anchor, same target, same fence — and the bucket is the one
the section-action family already lives in; a bucket of its own would split
siblings and widen the renderer beyond the two branches this task adds.

render_md 0.37.1 (Phase 1 review) made the fence body split on `"\n"` only, so
the copied text comes back byte for byte; the reason is in
`docs/tomo/scripts/lib/render_md.md` ("WHY `_fenced_lines` splits on `"\n"` only").

The anchor of an insert can also be a callout or the rows of a table since then.
What each is called: `docs/tomo/scripts/lib/render_insert_place.md`.

WHY a backtick in the anchor needs `code_span`: the anchor value is the
heading text the user searches for, shown in inline code. A heading such as
``Notes on `git` `` holds a backtick, and a single-backtick span would end at
it and leave the rest of the heading as prose. `lib/render_helpers.code_span`
uses a delimiter one backtick longer than the longest run inside the value
and pads with a space when the value itself starts or ends with a backtick
(CommonMark strips exactly one such space on each side), so the line stays one
code span whatever the heading holds.

What is unchanged, deliberately: every action block still opens with
`### Inn — …` and `- [ ] Applied` — Hashi's peer-checkbox format, which its
instruction-set listing and the `applied` reader depend on — and the
`- **Target:**` / `- **Anchor:**` lines keep their shape, so nothing that
parses the readable document for those lines moves.

## The Pass 1 Run Ids Travel in `cfg` (spec 052 T2.2, v0.70.0)

WHY: the builders of `delete_source` need `source_run_ids` from the parsed file to look up what
Pass 1 read. `cfg` already reaches every action builder and already carries one value of the run,
`daily_notes.tracker_fields`, so the ids go the same way and no signature changes.

WHY an absent field is an empty list: a parsed file from before v0.46.0 of the parser has none. No
run id means no baseline, so its sources are kept, not deleted on a guess.

`--run-id` is the id of the Pass 2 run and never belongs in this list.

## Sources Whose Text Is Not Certain Stay (spec 052 T2.3, v0.71.0)

The render loop tells `SourceStates` for each new note which source text it was made from, and
`withhold_uncertain_deletes` runs on the finished action list. The rules are in
`lib/certain_deletions.md`.

WHY it runs before `validate_destinations`: that guard reports the deletions a withheld move takes with it,
and a deletion must appear in one report only, or the coverage audit subtracts it twice.

WHY `add_not_filed` gets the approved items as parsed: the filter for missing sources has already shortened
`confirmed`, and those items are the ones whose content is not filed.

## Changes Left Out on Purpose (spec 052 T2.4, v0.72.0)

`main` owns one list, `left_out_changes`. The builders get it, `filter_unappliable_relationships`' drops are
added to it, and `withdraw_dependents` adds what goes with them. It becomes `tomo.left_out`, a block in
`instructions.md` and lines in the run-level relay file. WHY one list: the coverage check, the document and the
shell must agree on what is missing, and a producer must not have to know about any of them.

WHY in `withheld-deletes.md`, although it is no deletion: `synthesis-conductor.md` copies every line of that file
and is eval-gated. A third file would need a change there.

## Nothing Leads to a Note That Is Not Made (spec 052 T2.4, v0.73.0)

WHY several calls instead of one: `made_parents` runs before the notes are rendered, because their text cannot be
changed later. `declare_dependencies` runs before the first guard, while every move is still there to be named.
`MemberLines.withdraw` runs after the last guard and before `withdraw_dependents`, which then follows its records. The reasons are in `lib/new_moc_parents.md`,
`lib/render_member_lines.md` and `lib/render_dependents.md`.

WHY the guards' reports go into `withheld-deletes.md` as well: see `lib/left_out_notices.md`.

## A Kado Client for Trackers Alone (spec 052 T3.3, v0.74.0)

WHY a document without confirmed items can get a client: a tracker value the document does not know has to be read
from the daily note, and a day without a daily note has to be found. The client is made when a change of a daily note
is approved. WHY a failed connection is a warning
there and fatal with confirmed items: the daily updates can still be written, and only the trackers of unknown
value are left out. With the client, days without a daily note are skipped and told as in every other run.

## Relationship Lines Follow the Vault Configuration (spec 052 T3.2, v0.74.0)

WHY `load_config` reads the whole `relationships` block: a line needs its marker, separator, place and the number of
links. The profile's markers stand in for a missing block (`lib/relationship_producers.md`). `build_actions` still gets
the profile's markers for callers without a `MemberLines`. The set names the markers only when they differ from the
profile's, because the coverage check reads the profile.

## A Set Hashi Would Refuse Is Not Written (spec 052 T3.6, v0.76.0)

WHY exit 2: the conductor calls it fatal, stops there and uploads nothing. WHY both relay files are written after the
check: the shell report shows them, and a run that delivers nothing must not report what it left out.

Neither set nor readable file of an earlier document stays beside this run's notes, see "The Folder Starts Without a Set"
below. The rest is in `lib/set_check.md`.

## The Look Before a Deletion Has Its Own Client (spec 052 T5.5)

WHY `look_at_unread` gets a function: a document whose only decision is a ticked deletion, or an approved tag-handler
group, made no Kado client before. Now it needs one, but only when a deletion is left to look at.

## The Groups Come From the Parsed File (spec 052 T5.5, v0.78.0)

WHY `--tag-handler-groups-dir` is no longer read in a run: its files belong to the last Pass 1, not to the document. The
option stays for a caller whose parsed file does not name the approved groups. See
`docs/tomo/scripts/lib/approved_groups.md`.

## The Folder Starts Without a Set (spec 052 T5.5, v0.79.0)

WHY the last set goes before anything is read: the output folder is used for every document, and this script can end
without writing a set in several ways. Most of them are fatal and the conductor stops. But a document in which the user
declined everything ends with exit 0 ("nothing to do"), and the conductor goes on with what lies there. A set that only
inserted a tag-handler text passed the coverage check, because that expected nothing, and was delivered a second time.
Until v0.79.0 only a refused set was cleared away.

WHY `manifest.json` too: `upload-rendered.py` takes the notes from it.

WHY the relay files of another run go here as well: the conductor passes on every line it finds in them, also after a run
that ended early. Those of this run stay, because they tell about documents that were delivered.

WHY a document whose tag-handler groups are all declined gets an empty set: it has nothing else, so it counted as "nothing
to do". Without a set it would stay open for good, and `/inbox` takes an open document before new notes. The parser names
the groups of a document as an empty list then. Hashi counts a set without actions as finished. When the parser read
nothing at all, there is still no set, and coverage check and upload end with exit 2: that must not pass for a decision.

## WHY `concepts.inbox` Has No Default (#340)

The other config fields fall back to `CONFIG_DEFAULTS`. The inbox does not: the
set moves and deletes notes there, so a guessed folder gives wrong actions.
Exit 2 and no set. See [lib/inbox_setting.md](lib/inbox_setting.md).
