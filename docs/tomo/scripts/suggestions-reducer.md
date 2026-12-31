# WHY: suggestions-reducer.py

> Rationale for decisions in `tomo/scripts/suggestions-reducer.py`.
> The script reduces per-item result JSONs into a suggestions-doc, and (in
> `--moc-proposal-mode`) renders a DiscoveryReport into a MOC proposal-doc.

## Orphan Overflow Footer + MOC-Uplink Heading (ADR-12, T6.4)

WHY: A whole-vault scan can legitimately surface hundreds of note orphans
(verified real on the live vault — empty `up::` placeholders + notes with no
`up`). moc-discovery caps the rendered set at `orphan_display_cap` and reports
`orphan_overflow`. `_render_orphan_section` renders a footer when `overflow > 0`
so the doc is honest about truncation and points the user at a scoped re-run —
silent truncation would read as "these are all the orphans" when they are not.

`check_mode` (report `mode == "check-moc-uplinks"`) relabels the H1 and the
orphan section as a "MOC Uplink Check" — the same renderer serves both the
notes-discovery proposal and the on-demand MOC-parentage audit, because a
check-mode report is just a DiscoveryReport with no clusters and MOC-kind orphan
suggestions. The cap/overflow live in moc-discovery (config-driven); the reducer
only renders what the report carries (`orphan_overflow`), staying a pure
`(report, config) -> (filename, body)` function with no Kado access (CON-3).

## Orphan Section is Check-Mode-Only (ADR-13 D1, T7.5)

WHY: After ADR-13 D1 the cluster path in moc-discovery no longer populates
`orphan_suggestions` — it always emits `[]`. The reducer gate
`if orphan_suggestions:` (at ~line 707) therefore never fires for cluster-mode
reports, so `## Orphan Notes & MOCs` and its `### Oxx` sub-sections never appear
in a cluster proposal-doc. No change was needed in the reducer itself — the
existing gate is the correct mechanism.

`_render_orphan_section` is check-mode-only as of T7.5. It is NOT removed because
`check-moc-uplinks` reports still carry MOC-orphan suggestions and rely on this
renderer. Any future use case that needs to surface note orphans in a proposal-doc
must explicitly populate `orphan_suggestions` in the DiscoveryReport — the renderer
will pick it up automatically. The renderer stays; only the cluster producer changed.

## N atomic notes per source — C1/C2 (F-41, XDD 016)

WHY: F-41 lets one inbox item emit N `create_atomic_note` actions (one per
conceptual thread — see `docs/tomo/dot_claude/agents/inbox-analyst.md` Step 7.5
and the wire-format ADR-2). The reducer is the first consumer that renders those
atomics for the user, and it had two N=1 traps that silently dropped threads
2..N.

WHY iterate ALL atomics in coexistence enforcement (C1): `_enforce_coexistence`
fetched the atomic action with `next(a for a in actions if kind ==
create_atomic_note)` — only the FIRST. The atomic-vs-`log_entry` coexistence
rules must be evaluated per atomic, so the single-fetch is replaced by iteration
over every `create_atomic_note`. With one atomic this is identical to before
(CON-2); with N it stops discarding the rest.

WHY key section titles per-atomic (C2): the title bookkeeping used
`section_titles[section_id] = title`, a scalar keyed by section. N atomics share
one source section, so the last title overwrote the earlier ones before
`_enrich_proposed_mocs` could use them — the per-atomic MOC enrichment then
operated on the wrong (or a single) title. Keying per-atomic (by index, or a
list) lets all N titles survive into enrichment.

WHY N independent Accept blocks under one source heading, not nested checkboxes
(OQ5): the reducer renders each atomic as its own per-item Accept block with its
own `**Source:** [[stem]]` line and its own `[ ] Approved` toggle, so the user
reviews and approves each thread independently. The per-source `### SNN — title`
heading is emitted by the orchestrator (not the reducer); the per-block
`source_stem` makes a single shared heading acceptable — the user can mentally
group the blocks without visual nesting. Renders stay scannable at the typical
N=2-3 and are designed for N=5 as the realistic upper bound.

## Pass-1 missing-daily-note surfacing — I38 (#58 sibling)

WHY the reducer reaches Kado at all: the reducer was a pure offline reduce over
local `result.json` files. I38 surfaced that an `update_log_entry` /
`update_tracker` / `update_log_link` dated to a daily note the user never
created is unappliable — Hashi MODIFIES daily notes, it does not create them
(see `domain_hashi_modifies_never_creates`; contrast `create_moc` / `move_note`,
which create their targets). PR #58 added the Pass-2 backstop
(`instruction-render.filter_missing_daily_notes`), but that only surfaces the
skip in `instructions.md` — *after* the user already accepted the entry. The
daily-log decision is made in the Pass-1 SUGGESTIONS doc (the
`### [[<date>]]` Daily-Notes-Updates block), so the existence warning belongs
there too. `annotate_daily_notes` (`lib/tracker_proposals.py`) does one deduplicated Kado read per
unique daily-note path and flags `exists=False`; the heading then renders the
`⚠️ daily note doesn't exist` warning. Symmetric with #58, not a replacement —
#58 stays as the Pass-2 drop.

WHY it is a full read since spec 052: the same call gives each tracker's current
value, which the proposal shows. The reading, the comparison and the suffix live
in `lib/tracker_proposals.py`; see `docs/tomo/scripts/lib/tracker_proposals.md`.

WHY fail-open: a None client (offline / `--no-kado` / no Kado config) or any
error other than a definitive `KadoNotFoundError` keeps `exists=True`. A false
"missing" warning on a note that actually exists is worse than silence — it
would push the user to recreate a note they already have. A transient Kado
hiccup must never produce that, so only a definitive not-found flags the note.

WHY `daily_note_path` is held in a side map, not on the entry: the output
suggestions-doc schema is `additionalProperties: false` on daily-notes-updates
entries, so the path used for the Kado read cannot live on the entry dict. It is
collected into `daily_path_by_stem` for the duration of the existence check and
discarded — only the already-schema'd `exists` boolean reaches the output.

WHY skip the check in `--fan-resolve`: the Force-Atomic resolve doc wipes
`daily_notes_updates` immediately after, so checking existence there would spend
Kado reads on a block that is discarded. The check is gated off for that variant.

WHY on by default with `--no-kado` escape (not opt-in): an opt-in flag would
have to be threaded through the `suggest-handling` SKILL.md invocation — a
second touch point that drifts. On-by-default keeps the surfacing automatic in
real Pass-1 runs; `--no-kado` keeps tests and offline runs deterministic.

## Persist Pass-1 placement anchor into suggestions-doc (spec 022/023)

WHY `persist_candidate_anchors` writes `candidate_mocs: [{path, anchor}]` onto
each create_atomic_note action: the rendered `**Placement:**` line is for the
human, but Pass-2 (suggestion-parser) needs the STRUCTURED anchor as the
apply-time default — the line cannot always round-trip (last-resort tier carries
no anchor; `alt_headings` and exact `new_section` spacing are line-lossy). The
schema field was added FIRST (`additionalProperties:false` would otherwise strip
it silently — the exact spec-schema-consumer drift class that caused the original
bug). The persisted shape is slim (`path` + the item-result `anchor` object only)
— score/pre_check stay out; the checkbox state is re-read from the markdown at
Pass-2 because the user may tick/untick.

WHY persistence is check-state-agnostic: every candidate with a structured
anchor is written, not just pre-checked ones. The reducer cannot know the final
checkbox state (the user edits the markdown between Pass-1 and Pass-2); the
parser is the authority that binds anchors only to MOCs that are still `[x]` at
apply time. Persisting all anchors keeps the default available if the user ticks
a previously-unchecked MOC.

## Version 1.11.0

WHY: Bumped for the spec 022/023 anchor persistence
(`persist_candidate_anchors`, `candidate_mocs` on rendered create_atomic_note
actions). `update-tomo.sh` skips unchanged versions silently.

## Structure-Aware Preview + Fallback Warning (spec 025 T6.1/T6.2)

### Mode descriptor (ADR-11 / FR-20)

WHY `_OUTPUT_FORMAT_*_LABELS` maps and the `**Format:**` field line: when a
group-result carries `output_format`, the user sees a one-line human-readable
summary (e.g. "table row · newest first · per item") next to the verbatim
preview rows. The labels are the only surface — no executor-internal names
(no "Hashi", no action-type, no script name) may appear in the rendered text.
This is the no-executor-internals rule (Marcus 2026-06-13, "das mit hashi
rausnehmen") applied to the new structure-aware path. The descriptor sits in
the field-lines block (before the blank line + composed_block), consistent with
the existing `**Handler:**` / `**Marker:**` field style. When `output_format`
is absent the function renders byte-identically to before (backward compat).

### Fallback ⚠️ + Approve-box gating (ADR-8 / FR-19)

WHY the Approve box is retained on fallback: a fallback means the structure
helper could not match the target section and composed a plain prose block
instead. That prose block is still a valid, safe update — the user approves
it knowingly (proposal-first model). Dropping the Approve box would silently
discard the composed content, forcing the user to re-trigger the whole flow.
The ⚠️ line names the handler, target, and a plain-language reason so the user
understands why the preview is prose, not a table row.

WHY hard guards take priority over fallback: `target_missing` and
`marker_missing` represent structural problems in the vault — the target does
not exist or the target heading is absent. Even a prose fallback cannot be
applied without a target. Hard guards always drop the Approve box; the presence
of a `fallback` key does not change that.

WHY `_FALLBACK_REASON_LABELS` maps reason codes to plain English: reason codes
like `cell_count_mismatch` are internal; the user sees "the section's columns
don't match the configured cells — falling back to a text note". All three
schema enum values (incl. `marker_missing`) are mapped; any unmapped/future
reason falls through to `_FALLBACK_REASON_DEFAULT`, a neutral phrase — never the
raw snake_case key (a raw key in user-facing text is itself an internals leak).

### target_missing guard rewording (T6.1 no-executor-internals cleanup)

WHY reworded from "Hashi modifies notes, it does not create them" to "The
target note must exist before this update can be applied": the old phrasing
named Hashi (an executor internal). The new phrasing is executor-neutral and
states the constraint directly without naming the mechanism.

## target_unresolved guard: a third value, and why it runs unconditionally (spec 036 T3.2)

WHY a third guard value instead of reusing `target_missing`: `annotate_tag_handler_group_guards`
had an early return — `if client is None: return tally` — that ran BEFORE the
loop that would set a guard, so a group whose `target_path` was already null
(the handler config never resolved a target) fell through with no `guard` key
at all. `render_tag_handler_group`'s default is `group.get("guard") or "ok"`,
so an unset guard renders as `"ok"` — full Approve box, pre-checked — on a
block whose own `**Target:**` line already reads "*(unresolved — check handler
config)*". One insert covers a whole group; one delete is emitted per source,
so approving that pre-checked box deleted every source note in the group and
inserted nothing (PRD F4 problem statement; severity ceiling: `vault.trash`,
unrecoverable under permanent deletion). Reusing `target_missing` was
considered and rejected: its message interpolates `link`, which is `""` when
`target_path` is null, producing "Target note doesn't exist — [[]] is not in
the vault" — a literal empty wikilink leaking into user-facing text. A new
value was needed, so `target_unresolved` was added as a third branch in the
render suppression path (`render_tag_handler_group` branches on the guard
string; an unregistered third value falls through to the Approve line, so the
new value could not be introduced without also adding its branch) and
registered in the `tally` dict literal-initialised in
`annotate_tag_handler_group_guards` (an unregistered key survives `tally.get`
silently but never appears in the three-key stderr summary line — it would
tally correctly but never print).

WHY the null-target annotation runs BEFORE the `client is None` early return,
unconditionally of whether a client exists — this is the part a future editor
is most likely to "simplify" back into the Kado-dependent loop, so the
reasoning is spelled out here: a null `target_path` is data already present on
the group (it came from the tag-handler-interpreter skill's group-result JSON,
not from a vault read) — there is nothing indeterminate about it, so it is NOT
a fail-open case. The existing fail-open philosophy in this function ("never
block when marker presence cannot be determined") exists because marker
presence genuinely requires a Kado read that might not be possible (offline,
`--no-kado`, transient error). A null target needs no such read. Setting the
guard only inside the Kado-dependent loop would make F4-AC1 hold only when
Kado happens to be reachable — every offline / `--no-kado` run (the common
case for `/inbox` when running the reducer standalone or in tests) would still
render the unresolvable group pre-approved, reproducing the exact defect this
fix closes. So the null-target pass is a small loop that runs first,
independent of `client`, and the existing Kado-dependent loop `continue`s past
groups it already annotated.

No schema types the `guard` field (it is reducer-internal, read only by
`render_tag_handler_group`), and Hashi has no reference to it — so this value
needed no registration anywhere outside this file and its test.

## Tag-handler "Keep source files" checkbox (v1.19.0 → renamed v1.21.0)

WHY the tag-handler decision block carries a Keep-source option: approving a
group now deletes its consolidated inbox captures by default (instruction-render
branch 4). The `- [ ] Keep source files` box lets the user retain the source
notes when they want them to stay in the inbox. It sits under Approve and
defaults unchecked (delete is the default).

WHY the redundant `- [ ] Skip` line was dropped from every decision block
(v1.28.0 reducer / v0.13.0 render): the spec-027/ADR-4 "Skip is redundant —
un-approving IS skipping" ruling (see the two-box atomic section below) was only
applied to the atomic block at the time. The tag-handler, per-source
link_to_moc / create_moc / modify_note / update_daily blocks, and the aggregated
`## Proposed MOCs` section still rendered a decorative Skip box. Every parser
site reads ONLY the Approve/Accept checkbox — `_walk_tag_handler_decisions`,
`parse_section` ("Skip is the implicit inverse of Accept"), and
`parse_proposed_mocs` ("only the checked one matters") never inspect a Skip box —
so removing it changes no behaviour on either the markdown-parse or JSON-only
(wire) path. The change makes the whole document consistent with the atomic
model: Approve is the sole decision control.

WHY the wording avoids executor internals: the line reads "leave the captured
inbox notes in place after consolidating" — a user-visible effect — not
"suppress the delete_source action". Naming the action type or the executor
would leak internals into user-facing text. The parser keys the opt-out on the
block's `group_id`.

WHY renamed from "Keep origin" to "Keep source files" (spec 027 / ADR-4,
v1.21.0): "origin" was internal pipeline vocabulary; "source files" matches the
user-facing language used in the per-atomic block, making the vault consistent.

## Two-box atomic decision block (spec 027 / ADR-4, v1.21.0)

WHY the per-atomic block was reduced from four controls (Approve, Keep origin,
Skip, Delete source) to two (Approve + Keep source files): "Skip" is redundant
— un-approving IS skipping, and having both confused users into thinking they
served different purposes. "Delete source" as a per-atomic option was equally
redundant — the source is deleted by default on approval; the only meaningful
extra intent is KEEPING it. The new two-box layout makes that intent explicit
without offering choices that don't add information.

WHY "Keep source files" not "Keep origin": aligns with the terminology the user
already sees in the section heading and tag-handler block; avoids leaking the
internal "source_inbox_item" wire-field name into user-facing text.

## Voice source rendered as a file set (spec 027 / ADR-1, v1.21.0)

WHY render_create_atomic_note checks action.get("audio_peer"): voice notes
produce two artefacts — the transcript (.md) and the recording (.m4a). Showing
only [[transcript-stem]] would hide the audio file the user may want to keep or
link. The set form [[stem]] + [[peer.m4a]] makes both visible in the review UI.

WHY peer_name uses rsplit("/", 1)[-1] (basename only): the audio file lives in
the same vault-relative directory; a wikilink needs only the filename, not the
full path. The extension (.m4a) is intentionally preserved — coercing it to .md
would generate a broken wikilink to a non-existent note.

WHY the audio_peer field is additive and optional: non-voice items have no peer;
the renderer defaults to the existing `[[stem]]` line. Phase 3 plumbs the
audio_peer value from the analyst; Phase 2 only renders the shape, tolerant of
None.


## Sub-0.5 atomic suppression — kept in inbox (#88, v1.20.0)

WHY render lives here, not in the analyst: the analyst keeps EMITTING the sub-0.5
`create_atomic_note` (with its worthiness + source_stem) so the reducer has the
data; the reducer is the single deterministic gate that decides what the user
sees. Relying on the LLM analyst to "emit as an alternative vs a full action"
produced a self-contradicting spec that the LLM resolved by emitting a full
proposal (the #88 bug — a 0.4-worthiness run-log got a full atomic proposal).

WHY the `has_log_entry` early-return was the bug: `_enforce_coexistence`
previously dropped sub-worthy atomics ONLY when a daily `log_entry` coexisted
(`if not has_log_entry: return actions`). With a `log_link` or no daily, the
sub-worthy atomic survived and was rendered as a FULL proposal. The early-return
is removed; sub-worthy atomics are now resolved regardless of daily coexistence.

WHY flag `suppressed` instead of dropping: a section only renders when its action
list is non-empty. Dropping a daily-less sub-worthy atomic would make the item
VANISH from the doc — the user could neither see the worthiness nor Force-Atomic
it. So the sub-worthy atomic is KEPT and flagged `suppressed`; the main loop
renders a LIGHT "kept in inbox" block (`render_suppressed_atomic`) — worthiness +
a Force Atomic Note checkbox, no template/location/MOC/Approve framing — and skips
both `persist_candidate_anchors` and the Proposed-MOC cluster seed (a sub-worthy
note must not seed a MOC). The never-lose invariant is now "surfaced as
low-worthiness, kept in inbox," not "always emit a full atomic note."

WHY item-level force_atomic is propagated onto the action before
`_enforce_coexistence`: `_atomic_survives` reads `force_atomic`/worthiness off the
ACTION, but the FAN / fan-resolve flow sets `force_atomic` on the ITEM (the action
may carry neither). Without propagation, removing the early-return suppressed
force-resolved atomics and dropped their proposed MOCs. The reducer now copies the
item's `force_atomic` onto each create_atomic_note action first.

## Content preview — `**Summary:**` line (b, content-preview gap)

WHY atomic suggestion sections gained a `**Summary:**` line (reducer v1.29.0):
sub-worthy / kept-in-inbox items rendered only Source + Suggested name + worthiness,
so the user could not tell what a note was *about* without opening it — a real gap
once the inbox held concept notes that are neither daily-log entries nor promoted
atomics. `render_create_atomic_note` and `render_suppressed_atomic` now render an
optional `**Summary:**` (a one-sentence gist) directly under Suggested name. The
gist is authored by the analyst (`inbox-analyst`), not the reducer — the reducer is
deterministic and never had the note content. Threaded through the structured `item`
so `suggestions-render._wire_note` mirrors it into the wire (`summary`), giving the
Hashi editor the same preview. Optional field — legacy items without it render and
validate unchanged (schema_version stays "1").

## The group files of this run (spec 052 T5.5, v1.74.0)

`collect_tag_handler_groups` gets the routing plan and leaves out what an earlier run left in the folder. The filter
below asks only whether all notes of a group are gone; notes the user keeps are still there, and an applied text was
offered a second time. The rule and its reasons are in `docs/tomo/scripts/lib/approved_groups.md`. A line on stderr has the
number of files, no path.

## Stale tag-handler group drop — `filter_stale_tag_handler_groups` (B)

WHY the reducer drops tag-handler groups whose `source_paths` are ALL missing
(v1.30.0): `tomo-tmp/tag-handler-groups/` is per-run staging, but — unlike `items/`,
which the reducer filters by `run_id` (#116) — a group-result JSON carries NO run_id.
The LLM interpreter step (suggest-handling SKILL 3b) is gated on `handled[]` being
non-empty, so a run with no tag-handler-tagged inbox notes never overwrites the dir,
and `tag-handler-writer` never clears it. Result: a group whose sources were consumed
by an earlier run leaked into the next suggestions doc and rendered a live Approve box
(the existing `annotate_tag_handler_group_guards` only checks the TARGET note, not the
sources — so a stale group with a still-present target passed the guard). A group with
no live sources has nothing to consolidate, so it is unappliable — dropped before the
guard pass. Fail-open mirrors the daily-existence check: None client (`--no-kado`/test)
keeps everything; a source counts as missing ONLY on a definitive `path_exists → False`
(NOT_FOUND); any propagated error counts it present, so a Kado hiccup never drops a live
group. Drops are logged (`tag_handler_stale_dropped=N` + per-group stderr line) — no
silent truncation. Paired with the primary fix: `reset-tomo-tmp --pass1` now also clears
the staging dir + `tag-handler-group-stubs.json` (v0.3.0), so the leak is closed at both
the reset path and defensively at render time.

## WHY the `--fan-resolve` branch clears `tag_handler_updates` (v1.31.0)

WHY: the fan-resolve doc is **force-atomic-only** — it resolves the atomics the
user ticked *Force Atomic Note* on, and nothing else. The `if args.fan_resolve:`
branch already blanks `daily_notes_updates`, `rendered_daily_updates_md`, and
`needs_attention` for exactly this reason, but originally forgot
`tag_handler_updates`. Those are collected from the persistent
`tomo-tmp/tag-handler-groups/` staging dir (`collect_tag_handler_groups`), which
survives from the primary Pass-1 run into the fan-resolve run — so the fan
reducer re-read the *same* groups and wrote them into the fan doc too. Result:
a tag-handler-consolidated source (e.g. a Tsukai capture routed to a Dev Log via
its tag handler) appeared in **both** the suggestions doc and the fan doc, and
would be applied twice. The fix blanks `tag_handler_updates` +
`rendered_tag_handler_updates_md` in the fan-resolve branch, mirroring the
sibling clears. Tag-handler groups are owned by the primary doc; the companion
merge at Pass 2 pulls the primary's groups, never the fan's.

## Structural-heading gate backstop — `demote_structural_anchors` (#71, spec 023 ADR-6, v1.32.0)

WHY: Spec 023's confidence gate keeps content notes off structural/template
headings (`## Content`, `## Structure`, …) by routing low-confidence heading fits
to a new section. But the gate is a *pure LLM instruction* in `inbox-analyst.md` —
no code enforces the `fit_confidence >= 0.6` comparison. A live run (2026-06-17,
"Asakusa Senso-ji") let the LLM score "Content" ≥0.6 and slip the gate, landing the
note under `## Content` — the exact anti-pattern 023 targets. An LLM compliance slip
has no floor without a deterministic net.

`demote_structural_anchors(action, stem)` is that net. Called once per
`create_atomic_note` action, it walks `candidate_mocs[].anchor` and rewrites any
tier-1 heading anchor whose heading is in `lib/structural_headings.py` to a tier-2
anchor: `{type: callout, value: null, placement: before, new_section: <note topic>,
alt_headings: [<rejected heading>, …]}`. `new_section` is the note's own topic
(`suggested_title`, else `stem`); the rejected structural heading is prepended to
`alt_headings` so the user keeps a one-click override (ADR-3).

WHY it runs in the reducer (Pass-1), not at Pass-2 apply: the suggestions doc is the
review surface. If the gate slips, the user must SEE "new section `## <topic>`" at
review time — not approve "under `## Content`" and have it silently land elsewhere.
Demoting at apply would violate the review contract.

WHY no Pass-2 change is needed: the demoted anchor is shape-identical to a genuine
analyst tier-2. It is mutated in place on `action["candidate_mocs"]` BEFORE both
consumers read it — `render_create_atomic_note` (the `**Placement:**` markdown) and
`persist_candidate_anchors` (the wire) — so both surfaces agree. Downstream, the
Pass-2 markdown reverse-parser (`suggestion-parser.parse_placement_line`) and the
JSON-only wire path both recover the same tier-2 anchor a real tier-2 would produce;
`render_resolve` then resolves the actual insert spot from the live MOC. The
round-trip is pinned by `test_demoted_anchor_roundtrips_as_tier2`.

The structural list is the SSoT in `lib/structural_headings.py`, shared with the
offline tuning aid `scripts/analyze-placement-confidence.py` (which still reads the
RAW analyst `fit_confidence`, so a persistent flag there stays the #64 tuning signal
for the 0.6 threshold). A metadata-only stderr line reports the demotion count per
run — never note content or heading text.

## Attachment filing — review surface + the resolved-attachments merge (spec 031)

### `**Attachments:**` / `**Unresolved embeds:**` lines are source-only (Phase 3, T3.2)

WHY the per-item `**Attachments:**` line renders ONLY the resolved source path(s),
never a destination: AC-F3.1 reads as if the destination belonged next to each
attachment, but the destination (`concepts.asset`) is a single value for the WHOLE
RUN, not a per-attachment fact — and at the point this line renders, the reducer has
no config access at all in inbox and fan-resolve modes (no
`--config`/`--vault-config` flag there, unlike `instruction-render.py`; only
`--moc-proposal-mode` takes `--config`, see the `--moc-proposal-mode` section below). Repeating one folder on every item's line would also be
noise the user has to read past N times. The destination half of AC-F3.1 is a
separate, RUN-LEVEL preamble (below); the per-item line's job is narrower: let the
user sanity-check WHICH file resolution picked, via the full vault-relative path in
backticks — not a wikilink, because the existing `**Source:**` line already encodes
up to two wikilinks POSITIONALLY (`suggestion-parser.py:712` reads `wikilinks[1]` for
`audio_peer`), so a 0..N attachment list cannot share that slot without colliding
with the audio-peer encoding.

WHY this per-item format was frozen BEFORE the run-level preamble existed, not
designed together with it: the destination gap (AC-F3.1) was discovered mid-Phase-3,
after `attachments` was already threading through all four `suggestion-parser.py`
sites (T3.4) matching the `audio_peer` precedent exactly. A per-item destination
element — even one left blank as a placeholder — would have forced every one of
those four sites to be re-touched when the destination was later added, because the
line's SHAPE would have changed. Freezing the per-item line to "backticked source
paths, nothing else" meant the eventual preamble (Phase 5) could be added as a
document-level addition that touches zero parser sites — it is not itself part of
any per-item field the parser round-trips.

WHY `**Unresolved embeds:**` (Should-have) is rendered but never parsed back: it is
diagnostic, one-way, display-only — there is no user decision attached to an
unresolved/ambiguous embed (no checkbox, nothing to edit), so it does not belong to
the CON-5 both-channels-in-lockstep guarantee that `attachments` does. Accordingly
it was never added to the structured `item` mirror or to `suggestions-wire.schema.json`
— an undeclared-but-unprojected field is fine; a declared-but-never-populated one is
noise the next reader has to disprove. It IS declared on `item-result.schema.json`
(`unresolved_embeds: [{embed_target, status, candidate_count?}]`) because the
analyst-facing contract needs `additionalProperties:false` to accept it once
inbox-triage's resolver populates it — declaring the analyst-side contract and
projecting a field into the review UI are different questions with different
answers here.

### The resolved-attachments map is a FILE, not in-memory state (Phase 6 gap fix)

WHY `attachments`/`unresolved_embeds` were declared, rendered, and round-tripped for
two full phases before anything ever produced them: the original SDD's ADR-2
assumed extraction could run "on bodies the pipeline already has" — but
`inbox-triage.py` (the process that resolves embeds against the inbox index) never
reads note bodies; only the analyst SUBAGENT does, per-item, and ADR-2 explicitly
keeps embed detection OUT of the analyst (deterministic extraction, testable
without an LLM in the loop). So there was no code that had both a note body and a
place to put a resolved list.

WHY the fix is a sibling JSON file (`tomo-tmp/resolved-attachments.json`, keyed by
vault-relative source path) rather than an in-memory data structure passed to the
reducer: `inbox-triage.py` and `suggestions-reducer.py` are SEPARATE PROCESSES,
invoked by the orchestrator as two independent script runs — there is no shared
Python heap between them. `inbox-triage.py` already writes `routing-plan.json` and
was, at one point mid-spec, attaching `attachments`/`unresolved_embeds` directly onto
its own `new_sources` entries in memory — but `suggestions-reducer.py` never reads
`routing-plan.json` at all (verified: zero references), and `routing-plan.json`'s
`fresh_sources` is scoped by NEWNESS, not by "has attachments" — the reducer
processes every DONE stem from `state.jsonl`, which on a Pass-2 or re-run is a
different set entirely. Keying the merge to `fresh_sources` would silently drop
items that were new on a PRIOR run. A dedicated, path-keyed file that both processes
independently open is the only channel that actually crosses the process boundary
correctly. This is exactly the kind of thing a future "simplification" back to
in-memory passing would silently break — there is no shared process to pass it in.

WHY merge by source PATH, not by stem: every `{stem}.result.json` already carries a
`path` field (required by `item-result.schema.json`), so the reducer looks it up
directly at the point it loads the result — no derivation needed. `inbox-triage.py`
already has full vault-relative paths from Kado's `listDir`; deriving a stem
(stripping folder + extension) would be a lossy transform BOTH sides would have to
agree on exactly, and paths are unique across the vault where stems are not
guaranteed to be.

WHY `merge_resolved_attachments` applies the resolved map to EVERY
`create_atomic_note` action on one result, not just the first: F-41 lets one inbox
item emit N atomic notes (one per conceptual thread). The embeds live in the ONE
shared source note body — an attachment embedded in that note belongs to every
thread derived from it, not to whichever thread happens to be first in the list.

WHY the resolved map OVERRIDES an analyst-supplied value instead of merging with it
(union) or preferring the analyst's: ADR-2 keeps the analyst from ever producing
`attachments`/`unresolved_embeds` — so a value already present on an action when the
merge runs is not a legitimate alternate source, it is unexpected. Treating the
deterministic map as authoritative and logging a stderr WARNING (naming the stem)
when an analyst value is overridden makes the disagreement visible without crashing
the run — the map is deterministic and testable; an LLM producing this field would
not be.

### The destination is a run-level preamble line, not a per-item fact (Phase 5)

WHY `render_attachments_preamble` renders one line ONCE for the whole document
("Attachments will be filed to `<folder>`.") instead of decorating each item's
`**Attachments:**` line with a destination: `concepts.asset` is a single flat
folder for the ENTIRE run — every attachment in every item goes to the same place.
Rendering it per item would repeat the identical string N times for no added
information; a single preamble line satisfies AC-F3.1's actual intent ("see the
full consequence before you approve") more directly than N repetitions would.

WHY the line appears ONLY when at least one item in the document carries
attachments: a run with none must look byte-identical to a pre-attachments run
(the standing near-MVP additive-only constraint). `render_attachments_preamble`
scans every `create_atomic_note` action's `item.attachments` before deciding to
render anything — the scan, not a config flag, is the gate.

WHY the folder value is threaded through `shared-ctx.json` (a channel the reducer
already opened for the field→section map, since removed with #162) rather than the
reducer reading `vault-config.yaml` directly: in inbox and fan-resolve modes the reducer has no
`--config`/`--vault-config` CLI argument — only `instruction-render.py` does
(`--moc-proposal-mode` has `--config`, see the `--moc-proposal-mode` Reads
`max_results` From Config section). Adding
a second, independent config reader to the reducer would duplicate
`instruction-render.py`'s `load_config`/`CONFIG_DEFAULTS` machinery for one string.
`shared-ctx-builder.py` already reads `vault-config.yaml` once per run and already
writes an envelope the reducer already loads; adding `asset_folder` to that
envelope (`shared-ctx-builder.md`'s `build_asset_folder`) reuses the existing
channel instead of building a parallel one.

WHY `load_asset_folder` fails open to `DEFAULT_ASSET_FOLDER` (imported from
`lib.render_actions`, never restated as a literal) on a missing/unreadable/malformed
`shared-ctx.json` or an absent/blank key: this mirrored the fail-open shape of
`load_field_sections` (removed with #162; the same shape now lives in
`lib/tracker_proposals.load_tracker_fields`), and a missing default here would mean the
preamble either crashes the run or renders an empty backtick pair — both worse than
falling back to the same default `_asset_dest_join` (`render_actions.py`) uses when
it actually resolves the destination at instruction-render time. The two functions
sharing one canonical constant is what keeps the preamble text and the real move
target from silently disagreeing.

WHY `load_resolved_attachments` distinguishes a MISSING file (silent) from an
EXISTING-but-broken one (a loud stderr `WARNING` naming the path): both failure
modes fall back to `{}`, and every item then gets `attachments: []` — but they mean
opposite things. A missing file is the normal state before inbox-triage's producer
has run, or on a run with genuinely no attachment-bearing embeds; treated the same
way as a malformed/unreadable file, the two become indistinguishable from stderr
alone, and "the feature silently does nothing" would read identically to "this
inbox had no attachments" — exactly the class of failure this whole spec exists to
close (a note files, its attachment doesn't, and nothing looks wrong). The non-dict
JSON case (a syntactically valid file that parses to e.g. a list) is checked
separately from the JSON-decode/OSError case, because a `json.loads` success with
the wrong top-level shape needs its own WARNING naming the actual type found — it is
not caught by the `except` clause at all.

## Suppressed items carry the embed warning but not the attachment list (spec 031 T6.5, v1.36.0)

WHY `render_suppressed_atomic` emits `**Unresolved embeds:**` but deliberately
omits `**Attachments:**`, when the full renderer (`render_create_atomic_note`)
emits both: the two lines answer different questions, and only one of them is
still true for an item that stays in the inbox.

A suppressed item is not promoted. `suggestion-parser` never puts it in
`confirmed_items`, so it never reaches the manifest, so
`_build_move_asset_actions` never sees its attachments and Pass 2 emits no
`move_asset`. Rendering `**Attachments:** \`100 Inbox/Images/x.jpg\`` there
would name a file and imply a filing action that the pipeline has already
decided not to take — the user would look for the image in the asset folder
after applying and find it still in the inbox. That is a promise the render
layer is not entitled to make.

An unresolved or ambiguous embed is not a statement about what Tomo will do.
It is a statement about the vault: two files share a basename, or an embed
points at nothing. The user has to fix that by hand, and it is equally true
whether or not the note is ever promoted. Dropping it costs the user a real
signal.

This gap was found by spec 031's T6.5 live validation, not by the offline
suite: three of the four test fixtures scored below the 0.5 worthiness
threshold and took this renderer, so `Dresden.md`'s
`ambiguous — 2 candidates` was resolved correctly, written to
`tomo-tmp/resolved-attachments.json`, and then silently dropped at render.
Spec 031 never mentions suppressed items anywhere — the feature was designed
against the promoted path, and `render_suppressed_atomic` (#88) predates it.
The interaction was unspecified rather than mis-implemented, which is why no
offline test caught it: nothing had ever asserted what the second renderer
should do with these fields.

Note that the merge itself needed no change. `merge_resolved_attachments`
already applies to *every* `create_atomic_note` action regardless of
suppression, so the data was present on the action all along — the fix is
purely in the render layer.

## The ADR-2 analyst override is load-bearing, not defensive theatre (spec 031 T6.5)

WHY `merge_resolved_attachments` overrides rather than merges when an action
already carries `attachments` or `unresolved_embeds`, and warns to stderr:
ADR-2 says the analyst never produces these fields, so the branch reads like
a paranoid guard against something that cannot happen. It happened on the
first live run.

`Bautzen.result.json` from spec 031's live run 2 came back from the analyst
carrying `unresolved_embeds: [{"embed_target": "bautzen-turm.jpg", "status":
"unresolved"}]` — a field it was never asked for, with a verdict that was
wrong (the file resolves cleanly to `100 Inbox/Images/bautzen-turm.jpg`). The
override replaced it with the deterministic map's answer and the run produced
the correct single attachment. Had this branch merged instead of overridden,
or trusted the action's existing value, the user would have seen a spurious
"unresolved" warning for a file that was sitting right there.

Keep the override, and keep the stderr warning: it is the only signal that
the analyst is emitting fields ADR-2 says it must not.

## render_update_daily, its RENDERERS entry, and load_field_sections were dead (#162, v1.37.0)

WHY three things were removed rather than repaired: none of them could run.

`2db4a0f` ("drop duplicate daily blocks per-item") acted on the 2026-04-22 UX
decision that the per-item `**Daily update:**` block should not repeat what the
aggregated `## Daily Notes Updates` block already shows. From then on
`update_daily` was handled by its own branch in the dispatch loop, which sets
`rendered = None` and collects into `daily_groups`. `RENDERERS` is consulted in
exactly one place — the `else` arm of that same chain — so the
`"update_daily": render_update_daily` entry became unreachable and the function
with it. `load_field_sections` existed only to feed that function's
`field_sections` parameter, and its return value was discarded at the call site,
which is how #162 was noticed.

The removal was not taken on a reading of the control flow alone. The function
body was replaced with a bare `raise` and the full suite run: 3232 tests passed,
including the fixtures carrying `update_daily` actions and the tests covering
the aggregated block. Nothing reached it. That check is worth repeating for any
future "this looks dead" removal — a static argument about an `elif` chain is
easy to get wrong, and this codebase cannot be exercised end to end in the test
vault on demand.

What replaces it: nothing here. The field→section map was never the reducer's
to apply — the values are consumed at Pass 2, so the lookup now lives in
`lib/tracker_proposals.load_tracker_fields`, reading the same `shared-ctx.json`
key. See `docs/tomo/scripts/instruction-render.md`.

`--shared-ctx` stays on this script: `load_asset_folder` still uses it.

A permanent structural guard asserts `"update_daily"` is absent from
`RENDERERS` and that neither removed function has come back. It is structural
rather than behavioural because code that never executes cannot fail a
behavioural test — the same reasoning as spec 033's `ast.parse` guard.

## The Result Lookup Joins on `item_key`, Every Render Site Still Uses `stem` (spec 034 T2.3)

WHY the per-item result file is addressed as `lib/item_key.to_filename(item_key)`
and no longer as `<stem>.result.json`: with a recursive inbox, two notes in
different subfolders share a filename, and a stem-named result file lets the
second analyst overwrite the first. `to_filename` pairs a readable stem with a
digest of the exact vault-relative path, so the name stays distinct even on a
case-insensitive filesystem. The analyst names its output with the same
function (via `scripts/item-result-filename.py`) — one derivation, so the write
and the read side cannot drift.

WHY `stem` was left on all 16 render sites — the `or stem` title fallback
(`render_create_atomic_note`, `render_suppressed_atomic`, `demote_structural_anchors`,
the `item` mirror, the `section_titles` map and the suggestion-id pre-pass) and
the `[[{stem}]]` source links and headings: those strings are written into the
user's vault as note titles and wikilinks. `item_key` is a path; putting it in
any of them would title a note `100 Inbox/Places/Dresden` or emit a broken
`[[100 Inbox/Places/Dresden]]`, and nothing would error. ADR-2 is the rule —
`item_key` joins, `stem` displays — and the regression guard for it is a
property of the whole document (no rendered title and no wikilink may carry a
path-derived value), not a per-site check, so a leak at a site nobody
enumerated is caught just the same.

Two wikilink emitters legitimately contain `/` and are not item links:
`_location_link` (`[[Atlas/202 Notes/]]`, a folder) and the tag-handler group's
source-path links.

## A Missing Result File Is Reported, Not Skipped (spec 034 T2.3)

WHY the loop no longer does a bare `continue` when a `done` item's result file
is absent or unparseable: an item simply disappeared from the run — no stderr
line, no entry in the document, no way for the user to know Tomo had dropped a
note. That is the failure mode the identity change itself could have caused
during the interim window when the analyst wrote one filename and the reducer
read another. The item is now named on stderr and appears in the document's
`needs_attention` block with an `unreadable_result:` prefix, so a vanished item
is audible in both the log and the review surface.

The unparseable-JSON branch is treated identically to the missing-file branch:
it is the same silent-vanish defect, and reporting only one of the two would
leave half the window open.

## One Shared State Replay, Keyed on `item_key` (spec 034 T2.3)

WHY the local `last_state_per_stem` was removed in favour of
`lib/inbox_state.last_state_per_item_key`: an identical copy lived in
`mark-captured.py`, and both replayed `inbox-state.jsonl` into `out[stem]` —
last-wins per bare filename, so one item's `done`/`failed` status masked its
namesake's and that namesake dropped out of the work list. Two divergent copies
of one identity computation is how #165 happened, so the fix is one function in
`lib/`, not two patched copies. `mark-captured.py` consumes the same helper.

The `#116` `run_id` filter that scopes the work list to the current run is
applied on top of the replay exactly as before — it is what stops an
append-only state file from re-emitting proposals for prior runs.

## Source Links Are Path-Qualified Only on a Filename Collision (spec 034 T5.1)

WHY the source link is no longer always `[[<stem>]]`: recursive discovery
(Phase 3) lets two inbox notes in different subfolders share a filename, and
both then rendered `[[Dresden]]`. Under CON-2 the suggestions document is what
the user approves, and there they could not tell the two suggestions apart. The
vault compounds it: a bare wikilink resolves by name, so clicking either link
opens whichever note Obsidian picks.

WHY `[[<path>|<stem>]]` and not some other disambiguator: it is what the vault
itself writes when two files share a basename (`[[100 Inbox/Images/Test|Test]]`,
recorded in the spec README). Anything Tomo invented would have to be explained
to the user; this form already reads as "that Dresden" to anyone who has renamed
a duplicate in Obsidian. The alias is load-bearing, not decoration — it keeps
the DISPLAY text a bare filename, which is what ADR-2 actually asserts.

WHY collision-only: qualifying every link would change every document, and a
flat inbox — still the common case — has nothing to disambiguate. The
regression guard is the pre-Phase-1 golden
(`tests/fixtures/034-t3-4-flat-golden/suggestions.md`, asserted whole-string by
`tests/test_034_t3_4_phase3_gate.py`): a run with no collision must render
byte-identically to the pipeline at `ee44cb3`. A leak fails it on the whole
document string, not on selected fields.

WHY the collision set is computed from `done_items` AFTER the `--fan-resolve`
filter: it is exactly the set of items this document renders. Deciding on the
unfiltered list would qualify a link whose namesake never appears, which the
reader cannot make sense of. Vault-wide ambiguity — a namesake outside the
inbox — is out of reach here and deliberately not attempted: the reducer sees
the run, not the vault.

WHY `source_link` is a separate value threaded into the renderers, rather than
`stem` being rewritten before dispatch: `stem` is also the fallback for
`suggested_title`, the key of `section_titles` / `title_to_suggestion_id`, and
the `stem` field of every emitted section. Rewriting it would name a subfolder
note `100 Inbox/Reise/Dresden|Dresden` and put a path into fields ADR-2
reserves for identity and display respectively. The renderers therefore take
both: `stem` for names, `source_link` for the one wikilink.

Every source-link site takes it. They were enumerated by reading the file, not
from a count — this spec was bitten four times by a code shape existing in
several copies while a plan named one:

| site | link |
|---|---|
| `render_create_atomic_note` | `**Source:** [[…]]` (and the ` + [[peer]]` voice form) |
| `render_suppressed_atomic` | `**Source:** [[…]]` |
| `render_link_to_moc` | `**Source:** [[…]]` |
| `render_create_moc` | `**Source:** [[…]]` |
| `render_modify_note` | `**Source:** [[…]]` |
| `render_daily_notes_updates_block` | `- Source: [[…]]` on a tracker |
| `render_daily_notes_updates_block` | `- Source: [[…]]` on a log entry |
| `render_daily_notes_updates_block` | `- [ ] Delete [[…]]` |

Deliberately NOT qualified, and why each is a different concern:

- `### [[<daily stem>]]`, `**Material für [[…]]**` — daily notes, not inbox
  items. A daily note's name is a date; it does not collide.
- `- [[<target_stem>]]` under Possible Log Links — the target is a note that
  does not exist yet (a proposed atomic's title). A path would be fiction.
- the audio peer in `**Source:** [[stem]] + [[peer.m4a]]` — the peer is a
  sibling file, not an item in the run, so the run's collision set says nothing
  about it. Two audio peers sharing a basename would still render alike; that
  needs its own index and is not this task's claim.
- `_location_link`, `_template_link`, MOC and tag-handler links — not source
  links.

## The Daily Delete Offer Keys on `item_key` (spec 034 T5.1)

WHY `daily_only_stems` became `daily_only_keys`, and `deletable_sources` holds
keys: two namesakes both fully captured in a daily note are two deletions, and
a stem-keyed set holds one. Worse than the missing offer is the mixed case —
one namesake daily-only, the other not — where the membership test matched on
the shared filename and offered the wrong note for deletion. Renaming the set
was also the precondition for qualifying the link: a bare stem cannot be turned
back into the path it came from, so without the key there is nothing to qualify
with.

This is display bookkeeping local to the renderer; it never leaves the function.
The emitted `delete_source` actions are a separate mechanism, re-keyed by T5.0b
in `lib/render_actions.py`.

WHY the heading above the boxes speaks of an outdated note (v1.75.1, spec 052 T5.6): "content fully captured above" read as if the tick was
needed to delete an accepted note. That happens without it. The box is for a note whose entries are not accepted
(`lib/delete_box.md`).

`_entry_key` falls back to `source_stem` when an entry carries no
`source_item_key`. Entries built by this run always carry one; the fallback is
for hand-built and pre-spec-034 entries, which keep rendering the way they
always did rather than silently losing their delete offer.

## The Destination-Clash Proposal Runs at Render Time, in Two Halves (spec 034 T5.2)

WHY Pass 1 renames a proposal at all, when T5.3 is the binding guard: the
destination folder is flat, so two notes named `Dresden` cannot both live in
it. `_dest_join` composes the destination from the title with no collision
check, and `_disambiguate_filename` guards only the intermediate rendered file
within one render run — never the vault destination. Under CON-2 the
suggestions document is what the user approves, so without this the clash is
invisible until Pass 2 refuses both moves, *after* the approval. PRD Feature 7's
Pass-1 criteria exist so the common case never reaches that refusal.

A clash is both halves, and they carry different reasons:

- **run-internal** — two items in this run compose the same destination.
- **vault** — a note already lives at the destination. Read through the
  reducer's existing `kado_client` (opened for the I38 daily-note check), one
  cached `list_dir(location, depth=1)` per distinct destination folder.

`resolve_destination_clashes` composes destinations with `_dest_join` itself —
the same helper Pass 2 uses — so the proposal and the guard cannot disagree
about what "the same place" means. Deriving the path a second way inside the
reducer would put the two passes one refactor apart from silently diverging.

WHY the first claimant keeps its name: renaming both, or picking by some
quality signal, makes the document unstable across re-runs of one Pass 1. The
claim order is render order, which is `done_items` order.

WHY ` (2)` and not `_01`: `_disambiguate_filename`'s `_NN` suffix names a
machine artifact — an intermediate rendered file the user never sees. This name
is read, and edited, by a person; a parenthesised qualifier is what the profile
itself already uses (` (MOC)`). The counter runs to 99 and then gives up
silently, leaving the proposal untouched for T5.3 to refuse — 99 taken names is
not a situation a rename rescues.

## Why the Vault Half Fails Open, Twice (spec 034 T5.2)

WHY a missing Kado degrades the check instead of the run: ADR-4 makes Pass 1
advisory. The user edits the document afterwards, so no Pass-1 finding can be
binding — T5.3 is. A check that cannot run therefore costs a convenience, not a
safety property, and failing the run over it would trade a real capability for
an imaginary one.

Two independent fail-open points, because there are two failure shapes:

1. `kado_client is None` — no Kado config, or `--no-kado` / `--fan-resolve`.
   The vault half is not passed a probe at all; the run-internal half still
   works.
2. The listing raises — Kado reachable at construction, failing at call time.
   Caught per destination and read as "not taken". **An error is not a
   collision**: fabricating one would rename a note for no reason, and the user
   has no way to tell that apart from a real clash.

Both points disable the **vault** half only. The run-internal comparison needs
nothing but the run itself, so it stays active under `--fan-resolve` and
`--no-kado` — a resolve doc that proposed two notes into one file would be the
same defect this task exists to close.

An empty `location` is not listed either. Its destination folder is not decided
yet, so `_dest_join("", title)` is a path that means nothing to the vault; the
run-internal comparison still catches two such claims against each other.

## Destinations Compare Case-Folded, and the Reason Says When That Mattered (spec 034 T5.2)

WHY fold at all: CON-6 records this filesystem as case-insensitive, verified on
this host. Compared as exact strings, `Dresden` and `dresden` are two
destinations; on the filesystem they are one file, so the guard built to
prevent a silent overwrite would wave the overwrite through.

WHY fold anyway, when Tomo is not only run here: on a case-sensitive filesystem
those really are two files, and folding invents a clash. The decision is not a
guess about which filesystem is underneath — it is the asymmetry between the
two ways of being wrong.

| | case-insensitive FS | case-sensitive FS |
|---|---|---|
| fold | correct — the overwrite is prevented | false clash → renamed, reported, user edits — **recoverable** |
| do not fold | **silent overwrite — unrecoverable** | correct |

It also cannot be settled by measurement: CON-7 forbids any task in this spec
from a live vault run, so nothing here may probe Kado's own case semantics.
That is the second reason the vault half reads a folder listing rather than
issuing `note_exists` per destination — an existence probe would answer only
the question Kado's case handling decides, and that answer is exactly the one
this spec is not allowed to obtain. A listing returns the folder's real
filenames, so the fold happens in Tomo where it can be reasoned about, and it
costs one call per folder instead of one per destination.

The listing cache keys on the folder `_dest_join` derives, not on the raw
`location` string. `Atlas/202 Notes` and `Atlas/202 Notes/` name one folder; a
raw key lists it twice, and the only cost is a doubled Kado call — so it fails
silently rather than erroring, and F9 (spec 034 T6.1) makes that call count a
reported figure.

Only the comparison folds. `_clash_reason` shows both destinations spelled the
way their authors wrote them — the run's earlier claim, or the vault's own
filename — and on a case-only clash it says *"which differs from … only in
case"*. Without that sentence a user on a case-sensitive filesystem reads a
collision notice against two visibly different names and concludes Tomo is
broken.

WHY `casefold()` and not `.lower()`: `.lower()` is a locale-naive subset.
`casefold()` is the operation defined for caseless matching, and the vault
holds German notes where it is the difference that matters (`ß` folds to `ss`).

## The Loop Was Split So the Clash Pass Could See Every Item (spec 034 T5.2)

WHY `prepared` exists: the clash check must compare every item's destination
before any of them renders, and the surviving actions are only known after
`_enforce_coexistence`. Re-reading the result files in a second pre-pass would
have meant re-deriving that filter, which is exactly the drift the split avoids.
Loading is now its own pass; the render loop iterates what it produced. The
section index still counts over `done_items`, so an unreadable item leaves the
same gap in the SNN sequence it always did.

A suppressed atomic claims no destination: it stays in the inbox and Pass 2
emits no move for it, so counting it would invent a clash against a note that
is never filed.

`clash_reason` rides on the analyst's action dict, not on a wire action. The
wire's `item` projection is built field by field, so the reason never reaches
Pass 2 — deliberately. It is a sentence for the reader; the adjusted name is
the whole of the machine-readable outcome, which is what makes the user's own
edit indistinguishable from an untouched proposal (T5.3 depends on this).

## Known Gap: Cross-Kind Destination Clashes Are Not Checked (spec 034 T5.2)

WHY the check is atomic-note-only: an approved atomic and an approved MOC
proposal can compose the same destination — an atomic named `Travel (MOC)`
filed into the MOC folder — and neither pass sees it. Pass 2's
`_build_create_moc_actions` dedups create_moc against create_moc (first-wins,
merging supporting items), `_build_move_note_actions` has no guard at all, and
this Pass-1 check compares atomics against atomics. Out of scope for T5.2 and
not covered by T5.3's brief either.

## `source_link_targets` Moved to `lib/source_link.py` (spec 034 T5.5)

T5.1 put the collision rule and the `[[path|stem]]` form here, where the
suggestions document is rendered. T5.5 found the same defect at three sites in
the **instruction** document and one in the action list, so both helpers moved
to `lib/source_link.py` and this file imports them.

Behaviour here is unchanged except in one case the reducer could not reach
before: `colliding_names` now counts distinct **paths** rather than
occurrences, because the instruction document names one note at several display
sites. An `item_key` appearing twice in one run used to be treated as a
collision and over-qualified; it no longer is. See
`docs/tomo/scripts/lib/source_link.md`.

## The Destination-Folder Listings Report What They Cost (spec 034 T6.1)

T5.2's `_vault_folder_notes` issues one cached `list_dir(location, depth=1)` per
distinct **destination** folder. It is a real per-run cost that scales with
content, and it was entirely unmeasured — `_folder_cache` was purely local and
emitted no metric at all, while T5.2's own comment already said "F9 measures
exactly this number".

`folder_listing_calls` and `distinct_destination_folders` now ride out in the
output document. WHY the document and not stderr: the step that appends the
run's cost-history entry runs in a **later process**, and a number produced in
one process and never wired to where it is read raises no error and fails no
unit test. The point of a history is comparability across runs, and a number
that is not in it cannot be compared.

WHY two fields and not one: folding the listings into the base cost would mix a
fixed pipeline cost with a content-scaling one and tell a later reader nothing
about either. The folder count is what distinguishes a pipeline regression from
a busy run.

WHY the calls are read from the client's counter, and why a failed listing is
still charged: see `docs/tomo/scripts/lib/vault_folder_lookup.md`, where the
counter now lives.

WHY both fields are always present here, even at zero: this file only writes
them when it ran. A `--fan-resolve` run opens no Kado client and truthfully
reports zero listings; the paths where the reducer never runs at all omit the
fields entirely, in `lib/cost_history.py`.

## The Reducer Writes the Run's Cost-History Entry (spec 034 T6.1)

This process is the terminal deterministic step of the two actions that reach
it — `suggest` and `fan-resolve` — so it appends the run's cost-history entry
before returning. `inbox-triage.py` deliberately writes none for those two: the
folder counts above do not exist when it finishes.

WHY here and not in a step in each skill's markdown, which is where it started:
a SKILL.md step is executed by an LLM and **no test can see whether it ran**.
The task's criterion is "a history accumulates *without anyone remembering* to
record it", and that cannot live in a step someone has to remember. This file
already runs on both paths, already holds the folder counts, and
`routing-plan.json` — carrying triage's own metrics — already sits in the
`tomo-tmp/` it writes into. The wrapper script the skills called was retired.

## The Folder Cache Caches the Raw Listing, Not the Derived Map (spec 037 T1.1)

The folder lookup this section described moved to `lib/vault_folder_lookup.py`
in spec 039 T1.4 (now `VaultFolderLookup`; the reducer keeps
`_VaultFolderLookup` as an alias, for the spec 037 tests only — since T4.5,
v1.60.2, `main()` and the docstrings use the public name, so the alias can be
retired with those tests without touching the reducer's behaviour). Its rationale — raw listing cached, each
view derived per call, how the counter charges pages — lives in
`docs/tomo/scripts/lib/vault_folder_lookup.md`. `main()` still instantiates
one lookup (or `None` when Kado is absent/unreachable/`--fan-resolve`) and
reads `folder_listing_calls` / `distinct_destination_folders` off it.

WHY `--routing-plan` defaults to a sibling of `--output` rather than a literal
`tomo-tmp/routing-plan.json`: both are artefacts of one run in one directory,
and both skills put them there. A cwd-relative literal would silently pick up a
*different* run's plan whenever the process is driven from elsewhere — which is
exactly what host tests do, and what made three of them append into the repo's
own working tree before the flag existed.

WHY a missing routing plan warns instead of failing: measurement must never
fail a run `[ref: SDD/Error Handling]`. The document is already written by then;
losing the cost line is the cheaper failure.

## `attachment_conflicts[]` — An Occupied Destination Becomes a Pass-1 Decision (spec 037 T1.2)

T1.1 built `_VaultFolderLookup.assets()` and shipped it with no production
caller. T1.2 is that caller: for every distinct attachment on the run's
surviving `create_atomic_note` actions, compute the destination through
`_asset_dest_join` — the SAME helper Pass 2's `_build_move_asset_actions` uses
— and ask the same per-folder cache T5.2 built for notes whether that name is
already occupied. A taken name becomes one `attachment_conflicts[]` entry;
Phase 2 (F2) turns it into a rendered decision. T1.2 stops at detection —
`same_file` is T1.3's, `remedy`/rendering is Phase 2's.

WHY a pure function, not inline in `main()`: `resolve_destination_clashes`
already set the precedent (module-level, testable without running the whole
reducer) for the sibling note-clash pass, and the two checks are close enough
in shape that a second closure buried in `main()` would read as a
justification-free divergence.

WHY the dedup key was ORIGINALLY the case-folded destination, and why that
was wrong: T1.2 keyed on destination because PRD/F1-AC2 is stated in
destination terms — "one attachment embedded by three notes yields one
conflict carrying three owners" — and destination is the thing a second
occurrence of the SAME attachment always agrees on. What T1.2 missed, and
how it was fixed, is told in full under "Grouping Is By Exact Source Path"
(spec 037 T1.5), below — this paragraph is kept only as the record of why
the original choice looked right at the time it was made, not as a second
telling of the story. The in-run collision (two incoming files fighting
over one name before either reaches the vault) is a separate question,
stays Pass 2's `claimed` dict in `_build_move_asset_actions`, and remains
out of scope here regardless of which key `detect_attachment_conflicts`
groups by.

WHY `owner_source_items` holds `item_key` directly, not
`resolve_source_path(item_key, source_path, inbox_path)` the way
`_build_move_asset_actions` computes it: `resolve_source_path` returns
`item_key` verbatim whenever `item_key` is present (spec 034 ADR-1 — the key
IS the path), and the reducer's `prepared` loop always has `item_key` in
hand. Calling the three-argument helper here would be the same value
reached through an unnecessary indirection.

WHY suppressed atomics contribute no attachments: a sub-worthy atomic stays
in the inbox with everything it owns (#88) — Pass 2 never files it and
therefore never moves what it embeds. The clash-claims loop just above
already filters `action.get("kind") != "create_atomic_note" or
action.get("suppressed")` for exactly this reason; the attachment pass reuses
the same filter rather than inventing a second opinion about which actions
are live.

WHY the vault listing is fetched lazily, only when there is at least one
attachment path to check: `_VaultFolderLookup.assets()` is not free — a cache
miss costs a real `list_dir` round trip, counted in `folder_listing_calls`.
Calling it unconditionally on a run with zero attachments would charge every
run in the fleet (most runs carry none) for a lookup nothing will ever
consult, which is exactly the "per-attachment probe creeping in" the SDD's
Cost section says the design must not produce.

WHY `attachment_conflicts` is OMITTED, not an empty list, when there are no
conflicts: `tag_handler_updates` already set this precedent (T3.3, above) —
an unconditional `attachment_conflicts: []` would itself be a diff on every
document a run with zero collisions produces, and "a run with no conflicts
behaves identically" `[ref: SDD/Constraints, additive only]` would be false
by construction if the key always appeared. The schema
(`suggestions-doc.schema.json`) lists it as optional, not required, for the
same reason.

Two regressions are pinned rather than re-derived, because both properties
already exist and predate this task: no Kado client means
`_vault_folder_lookup` is `None` (unchanged since `main()` built it, spec 034
T5.2 era), and `_VaultFolderLookup._entries` already fails open to `[]` on a
raised listing (T1.1). T1.2's tests exercise both failure shapes THROUGH the
new attachment path specifically — the assertion is not "T1.1 behaves" (that
is `test_037_t1_1_folder_cache_serves_attachments.py`'s job) but "wiring
`.assets()` into the attachment pass did not reintroduce a crash T1.1 already
closed off." See
`tests/test_037_t1_2_attachment_vault_collision.py` for the named mutation
each pin catches.

## `same_file` — The Conflict Knows Whether It Is the Same File (spec 037 T1.3)

T1.2 flags an occupied destination but never says whether the occupant IS
the incoming file or a different one. T1.3 adds `content_reader` — a second
injected callable, normally `KadoClient.read_file_bytes` — and a private
`_same_file(source, destination, content_reader)` helper that reads both
sides and compares bytes, only for a destination `detect_attachment_conflicts`
has just determined is taken.

WHY content, never size: the spec exists because of a live failure — two
69-byte PNGs, same size, different pictures. A size check would have called
them identical and steered the owner toward the one remedy (rename) that
actually gives them two copies of one image `[ref: SDD/Complex Logic]`.
`tests/test_037_t1_3_same_file.py::test_equal_size_different_content_sets_same_file_false`
pins this with a same-size, different-content pair and is the one test that
a size-based comparator gets wrong rather than merely under-tests.

WHY `content_reader` is a second parameter alongside `asset_listing`, not a
field threaded through it: the two questions are independent — "is the name
taken" (asset_listing) and "if so, is it the same bytes" (content_reader) —
and the function already has a precedent for "a capability the caller may
not have" being `None` rather than a sentinel object (`asset_listing` itself
works the same way). `None` — no Kado client, or a caller/test double that
does not implement `read_file_bytes` — sets `same_file: null` for every
conflict without an attempted read: a missing CAPABILITY is not evidence
either way, the same posture the SDD gives a read that raises.

WHY a raising read is caught PER ENTRY, not around the whole function: the
alternative (letting the exception propagate out of
`detect_attachment_conflicts`) would lose every conflict in the run, not
just the one whose comparison failed — exactly the trap
`test_raising_read_sets_null_for_its_conflict_and_leaves_the_other_intact`
exists to catch. A single-conflict version of that test cannot tell "caught
the exception" from "the run aborted and every conflict vanished"; it needs
a second, unrelated conflict in the same call to prove the difference.

WHY the source is read before the destination, and a source-side failure is
not distinguished from a destination-side one: the SDD's Error Handling row
says only "`read_file_bytes` raises → `same_file: null`" — it does not
split by which side failed, and there is no requirement to. Reading source
first means a raising source read never even attempts the destination read
(one fewer round trip on the failure path); either failure means the same
thing downstream: this particular comparison did not happen.

WHY `same_file` is computed once, at entry-creation time, not per owner: the
Cost section requires a destination shared by several owning notes to still
cost one comparison. Placing the `_same_file` call inside the
`if item_key not in entry["owner_source_items"]` branch (or anywhere
re-entered per owner) would multiply reads with the owner count instead;
`test_shared_destination_across_owners_is_one_comparison` pins the call
count directly rather than trusting the placement by inspection.

WHY reads are bounded by COLLISIONS, not by attachments: `_same_file` is
only ever called from inside the `entry is None` branch, which is only
reached once `dest_key not in vault_assets` has already been checked false
— an attachment whose destination is free never reaches a content read at
all. `test_reads_bounded_by_collisions_not_attachments` mixes colliding and
non-colliding attachments in one call and asserts the free one's path never
appears in the reader's call log, not just that the total count is small.

See `tests/test_037_t1_3_same_file.py` for the named mutation each test
catches, including the size-comparison kill test.
`test_folder_occupied_destination_never_becomes_a_conflict` in that same
file still pins the narrower claim its name makes: given ONLY
`_VaultFolderLookup.assets` (no `folder_listing`), a folder-occupied
destination stays invisible to `detect_attachment_conflicts` — accurate
before and after T1.4, because that narrower call shape is exactly what a
caller opts OUT of the folder check by using. It is not evidence that the
gap below was left open; T1.4 closes it through a path that test never
exercises.

## A Folder Holding the Name Is a Conflict Too (spec 037 T1.4)

T1.3's spec-compliance review reopened `requirements.md` Edge Case
Scenario 7 — "the destination is occupied by a folder → conflict, rename
stays the sensible default" — as unmet, not merely undocumented. T1.3's own
deviation block (above) had traced the cause to `_VaultFolderLookup._map`'s
`entry.get("type") != "file"` filter, which discards a folder entry before
either `notes()` or `assets()` ever sees it: the destination read as free,
and `detect_attachment_conflicts` was never even told the name was taken.
The owner decided the code gives way, not the PRD. T1.4 closes it.

WHY a new method (`occupied_by_folder`), not a widened `_map`: `_map` is the
SHARED body behind both `notes()` and `assets()` — widening its filter to
admit non-file entries would leak folder-admission into the note path too,
turning an unrelated subfolder into a phantom note clash and breaking spec
034 T5.2 (`test_notes_is_unaffected_by_folder_occupied_detection` pins
exactly this). `occupied_by_folder` reads the same cached raw listing
`_entries` fills — a folder already primed by `notes()` or `assets()` for
the same location costs no second `list_dir` round trip — but keys its
result with `_asset_dest_join`, the attachment join, because a
folder-occupied name only ever matters on the attachment side. `notes()`
and `assets()` keep their exact pre-T1.4 filter, join, and return shape:
this is an addition beside them, not a change inside them.

WHY `detect_attachment_conflicts` gets a fifth parameter (`folder_listing`)
rather than folding folder-occupancy into `asset_listing`'s existing dict:
the two questions the function already keeps separate — "is the name taken"
vs. "if so, is it the same bytes" (T1.3's `content_reader`) — gain a third,
"taken by what kind of thing", and the same pattern applies: a capability
the caller may not have is `None`, not a sentinel folded into an existing
shape. `main()` wires `_vault_folder_lookup.occupied_by_folder` alongside
`.assets`, so both are `None` together exactly when there is no Kado client
— the existing `asset_listing is None` short-circuit needed no change.

WHY the folder verdict is decided from `entry.get("type")`, never a read: a
folder cannot be byte-identical to a file, so the comparison `_same_file`
exists to make has nothing to compare — calling it anyway (or approximating
it by reading the destination and treating any resulting exception as
`false`) would spend a real `read_file_bytes` round trip for an answer
already implied by the entry's kind. `content_reader` is consulted only
when `occupied_by_file` is true; the folder branch sets `same_file: false`
directly. `tests/test_037_t1_4_folder_occupied_destination.py`'s case
1+2 test asserts this on ONE fixture and ONE entry — the value (`false`)
and the read count (`0`) together — specifically because a mutation that
decides `false` via a caught read exception produces the identical value
and is invisible to any test that checks the value alone; only the read
count exposes it. That mutation was applied and run by hand during
implementation: it turned the read-count assertions in three of this file's
tests red while every value assertion (`same_file is False`) stayed green,
confirming the claim rather than merely asserting it.

WHY a destination present in both the file map and the folder set is
decided as a file, never downgraded: `vault_assets` membership is checked
first, and when true, drives the verdict through `_same_file` regardless of
whether `occupied_by_folder` also names the same casefolded key. This
matters only for a case-sensitive vault filesystem holding both, e.g.,
`Photo.PNG/` (a folder) and `photo.png` (a file) — a shape one `list_dir`
listing is vanishingly unlikely to produce and this function has no way to
confirm from the entries it receives, since `_map` already collapses same
name to a single last-writer-wins path. Documented as an assumption, not
inferred silently: file-occupied still wins if it ever happens.

Cost accounting is untouched: `folder_listing_calls` increments inside
`_entries`, which `occupied_by_folder` reuses rather than reimplements —
this task added no new counter and no new `list_dir` call shape.

## Grouping Is By Exact Source Path, Not Destination (spec 037 T1.5)

T1.2's compliance review (carried into `plan/phase-2.md`, "Named risk carried
in from Phase 1") found that `detect_attachment_conflicts` grouped conflict
entries by case-folded DESTINATION, not by source path. Harmless for
detection, which only claims a destination is occupied. Not harmless
downstream: `_asset_dest_join` builds the destination from the asset folder
plus the source's basename, and spec 034 shipped recursive inbox discovery,
so two DIFFERENT inbox attachments sharing a filename —
`100 Inbox/A/karte.png` and `100 Inbox/B/karte.png` — compute the identical
destination without being the same file. Destination-keyed dedup folded them
into one entry: `source` kept whichever path was seen first, and
`owner_source_items` accumulated the owners of both. Phase 3 applies a
rename with an embed rewrite, so the second file's owning note would be told
its embed was retargeted to a file it never owned — a note the owner never
approved gets modified. The owner chose to fix this in the data (T1.5),
rather than teach Phase 2's renderer a per-source special case.

WHY the key moved to the exact source path rather than a case-folded one:
occupancy is a question about the VAULT, which is case-insensitive on the
platforms Tomo targets, so `dest_key` stays case-folded for the `vault_assets`
/ `occupied_folders` membership tests. Grouping is a question about how many
DISTINCT incoming files there are, and two inbox paths differing only in
case are still two different files on a case-sensitive inbox filesystem — so
the source key is exact, never folded. Folding it would re-merge exactly the
pair this task exists to split, in a narrower, case-only form.
`test_occupancy_stays_case_folded_while_grouping_is_exact_on_source` pins
both halves in one fixture: two sources whose basenames differ only in case
both collide with the one vault file and still yield two entries.

WHY one attachment embedded by three notes still yields one entry — and why
that is NOT new evidence the fix works: when the source path is literally
the same string, the old (destination) key and the new (source) key agree,
so this case was already passing before T1.5 touched anything. It is kept as
a regression pin against a plausible wrong redesign — grouping by
`(source, item_key)` instead of `source` alone — which would pass every
other T1.5 bullet while silently reintroducing three one-owner entries for a
single shared attachment, breaking PRD F2-AC3.
`test_one_attachment_three_owners_still_one_entry`'s docstring says so
explicitly, because T1.2 and T1.3 both established the convention of
disclosing an "already true" case rather than presenting it as coverage of
the current task.

WHY the cost bound changed, and why that is accepted rather than patched
around: `same_file` is computed once per entry, at entry-creation time
(unchanged since T1.2/T1.3) — but an entry is now keyed by source, so N
distinct source paths colliding on the same destination are N entries, each
running its own `_same_file(path, destination, content_reader)` call, which
reads BOTH sides. The group therefore costs 2N reads — N source reads plus N
destination reads — against 2 total for the pre-T1.5 destination-keyed code,
which read one source and the destination once, regardless of N. N is
bounded only by the run's attachment count, and N > 2 is a realistic shape,
not a hypothetical one: spec 034 shipped recursive inbox discovery, and
camera/scanner default filenames repeat across folders. `SDD/Cost` is
amended alongside the code (`solution.md`, "Content reads are bounded by the
number of distinct colliding SOURCE paths") rather than left describing a
bound the code no longer produces. A shared destination-side read cache was
considered and rejected — not because N is usually small, but because it
would be WRONG at any N: `same_file` answers a question about the (SOURCE,
destination) PAIR, not about the destination alone, so caching one verdict
per destination would hand every source after the first another source's
answer.
`test_two_sources_colliding_on_one_destination_read_it_twice` asserts the
exact call count at N=2; `test_three_sources_colliding_on_one_destination_read_it_three_times`
does the same at N=3, which is what pins the bound as scaling with N rather
than merely holding at N=2.

WHY entries are still built by appending at first occurrence in the owners
list: Phase 2's T2.2 renders `attachment_conflicts[]` straight into document
order. Splitting one destination-keyed entry into several source-keyed ones
moves entries relative to OTHER destinations' entries if the ordering
mechanism ever changes — an unstated contract in the reducer becomes an
unstated one in the renderer. The mutation that actually falsifies this is
sorting the returned list by case-folded destination before returning it —
verified by hand in a disposable copy, it turns
`test_entry_order_follows_first_occurrence` red (1 failed, 7 passed) and
nothing else. Building the entries by iterating the grouping dict at the end
instead of appending at first occurrence does NOT falsify it: Python dict
insertion order already equals first-occurrence order here (the grouping
dict is only ever appended to, never reordered), so that swap is
observationally identical to the shipped code — measured, by the same
hand-applied check, to leave the test GREEN (8 passed). A future reader
should not mistake that silence for permission to make the swap.
`test_entry_order_follows_first_occurrence` fixes the order with a fixture
that interleaves two independent destination collisions with a two-source
split, so the ordering claim is pinned against a concrete multi-collision
shape, not inferred from a single-collision test.

WHY the entry's field set is asserted exactly, not just its content: the
loop this task rewrites is the one place a grouping key could leak onto the
entry dict for developer convenience (`dest_key`, or a new source key) and
every other T1.5 assertion would still pass — only `additionalProperties:
false` in the schema would catch it, and only at validation, later than this
test suite runs. `test_entry_field_set_is_exactly_the_schema_four` asserts
`set(entry.keys()) == {"source", "destination", "same_file",
"owner_source_items"}` directly (T2.1 below added a fifth field,
`proposed_name`, and updated this assertion's expected set accordingly —
the test's name and its own reasoning above are otherwise unchanged).

See `tests/test_037_t1_5_one_entry_one_file.py` for the named mutation each
test catches, and the module docstring for the full list plus which of
T1.2/T1.3/T1.4's existing tests were checked for an entry-count change and
found unaffected (none needed editing: every existing fixture's colliding
sources share either the SAME source path or already-distinct basenames, so
none crosses the destination-vs-source grouping boundary this task moved).

## `proposed_name` — The Rename Candidate Is Computed Where the Data Lives (spec 037 T2.1)

`attachment_conflicts[]` said a destination was occupied but never said what
a rename remedy would actually be called. `SDD/Interface Specifications`
listed `proposed_name` as a field and left its scheme an open question that
"does not block implementation" — until Phase 2's T2.2 was asked to render
it. Owner decision 2026-09-23: mirror the scheme `resolve_destination_clashes`
already ships for note-title clashes — `{stem} ({n})`, n from 2, first free
wins, give up after 99 — computed in the reducer (`_propose_asset_name`,
called from `detect_attachment_conflicts` at entry-creation time, the same
point `same_file` is computed) rather than recovered by the parser from
rendered prose, per `SDD/Runtime View, Pass 2`.

WHY the counter goes BEFORE the extension, the one deliberate difference
from the note scheme: `resolve_destination_clashes` appends `(n)` to the
title and lets `_dest_join` append `.md` afterward, so the counter always
lands before the extension by construction. `_asset_dest_join` has no such
step — it preserves an attachment's basename VERBATIM, extension included,
because Obsidian resolves an embed by exact filename. Appending after the
whole basename (`karte.png (2)`) would produce a file no longer recognised
as a PNG and an embed that stops resolving. `_propose_asset_name` therefore
splits the basename itself with `str.rpartition(".")` — the LAST dot, so
`karte.tar.gz` proposes `karte.tar (2).gz` and keeps its real type as the
final suffix — and reassembles `{stem} ({n}).{ext}`, falling back to
`{stem} ({n})` when there is no dot at all (`README` → `README (2)`).

WHY a basename whose only dot is the LEADING one falls back the same way
(code-quality review advisory, owner decision 2026-09-23, fixed alongside
T2.1's original ship): `rpartition(".")` on `.hidden` returns `("", ".",
"hidden")` — a non-empty separator but an EMPTY stem. Treating that as an
ordinary split (as first shipped) reassembles `f"{stem} ({n}).{ext}"` with
an empty `stem`, producing `" (2).hidden"` — a leading space, and a name
that is no longer a dotfile, because the leading dot is not an extension
separator at all, it is part of the name. `_propose_asset_name` now checks
`not sep or not stem` before falling back, so an empty stem is treated
exactly like "no dot at all": `.hidden` proposes `.hidden (2)`, keeping the
leading dot in the name and the counter at the very end. `karte.` (a
trailing, not leading, dot) is unaffected — its stem is `karte`, non-empty,
so it still proposes `karte (2).` as before.

WHY a candidate is checked against THREE sets, not the one
`detect_attachment_conflicts` already had at hand: `vault_assets` (the file
listing) is necessary but not sufficient — T1.4 exists precisely because a
destination can be held by a FOLDER, invisible to the file listing alone. A
candidate-generation loop that checked only `vault_assets` would re-create
T1.4's fixed defect one level down, in the rename candidate instead of the
initial destination — silently, because every fixture that does not put a
folder at a candidate position would still pass. The third set, `proposed`,
is new at this task: it is not vault state at all, but the case-folded
destinations THIS RUN has already handed out to earlier conflicts. Without
it, two different attachments colliding on the same vault name would both
walk the vault listing independently, both find `(2)` first-free, and both
propose it — the rename would collide with itself, reintroducing in naming
the exact defect T1.5 removed from ownership.

WHY `_propose_asset_name` only READS `proposed` and never writes to it
(code-quality review advisory, owner decision 2026-09-23, fixed alongside
T2.1's original ship): the helper originally called `proposed.add(key)` on
the caller-owned set itself before returning, making the recording side
effect invisible at the call site — a reader of `detect_attachment_conflicts`
would not see, from that call alone, that its own `proposed_names` set had
just grown. The sibling function `resolve_destination_clashes`, right above
in this file, does not have this problem: it claims a destination with
`claimed[dest_key] = dest` inline in ITS OWN caller loop, not inside a
callee. `_propose_asset_name` now matches that split: it computes and
returns the candidate only, and `detect_attachment_conflicts` records the
accepted name into `proposed_names` itself, right after the call, mirroring
`resolve_destination_clashes`'s own claiming line. The caller has only a
basename (`proposed_name`), not the case-folded destination KEY the set
actually stores — rather than re-deriving that join by hand a second time
(which would put the join expression in two places), the caller calls the
same `_asset_dest_join(asset_folder, proposed_name).casefold()` the helper
already calls internally on every candidate it tries. `_asset_dest_join`
is the one place the join logic lives; both sites merely call it, the same
way every other occupancy check in this module does. This is a pure
refactor — `_propose_asset_name`'s return value and every observable
outcome of `detect_attachment_conflicts` are unchanged, and no existing
test needed editing.

WHY the occupancy comparison folds case at the CANDIDATE level, not only at
the entry level: `detect_attachment_conflicts`'s own `dest_key =
destination.casefold()` check (T1.1/T1.2, unchanged by this task) already
proves the INITIAL destination is matched case-insensitively. That is a
different comparison from the one `_propose_asset_name` performs on each
generated candidate, and a fixture built only around the initial
destination (vault holds `Karte.png`, incoming is `karte.png`) cannot
exercise the candidate-level fold at all: `karte.png` and `karte (2).png`
are different strings under ANY comparison, so occupying only the former
proves nothing about how the latter is checked. `_propose_asset_name` folds
by calling `_asset_dest_join(asset_folder, candidate).casefold()` before
every membership test — the same join every other occupancy test in this
module uses, so the fold behaviour cannot silently diverge between the
initial check and the candidate check.
Verified live, in a disposable copy of the module, both readings this
task's own tests support:
- Dropping `.casefold()` from ONLY the folder-check line (leaving the
  candidate-level fold intact) is Bullet 6's mutation, not this one, and is
  isolated by exactly `test_candidate_checked_against_folder_set_too` — 1
  failed, 8 passed.
- Dropping `.casefold()` from the candidate join ENTIRELY does NOT isolate
  to one test: because `ASSET_FOLDER` itself carries uppercase
  (`"Atlas/290 Assets/295 Attachments/"`), an unfolded candidate join never
  matches ANY folded listing entry, occupied or not — it fails
  `test_an_occupied_proposal_advances`, `test_occupancy_check_folds_case`,
  `test_candidate_checked_against_folder_set_too`, and
  `test_99_taken_variants_gives_up_but_still_emits_the_conflict` together (4
  failed, 5 passed), not just the one test named for case-folding. The
  case-folding test (`test_occupancy_check_folds_case`) therefore does not
  claim exclusive isolation of a wholesale "no casefold at all" mutation —
  only that folding the join is necessary, alongside the other three tests
  that would also catch its removal. Its fixture (`Karte.png` AND
  `Karte (2).png` occupied, `karte.png` incoming, expects `karte (3).png`)
  was strengthened past the task list's own illustrative fixture — occupying
  a case-different spelling of the CANDIDATE, not just the original name —
  specifically because the weaker fixture cannot distinguish folded from
  literal comparison at all, for the reason given above.

WHY the give-up threshold mirrors `resolve_destination_clashes` exactly
(`range(2, 101)`, `None` after 99 taken variants): the note scheme already
made this call — 99 taken names is not a situation a rename can rescue — and
the owner's decision was to have one rename convention in the repo, not two.
`proposed_name: null` does not remove the conflict entry; the occupancy is
real regardless of whether a rename can name it, and Phase 2 still renders
the other two remedies (keep in inbox, ignore).

Out of scope, by owner decision, not oversight: a source whose OWN basename
already matches `{stem} ({n}){ext}` — `karte (2).png` colliding — proposes
`karte (2) (2).png`. `resolve_destination_clashes` does the same to a note
titled `Something (2)` today; mirroring shipped behaviour was the decision,
changing it would be a new one and belongs to a future task if it ever
matters.

See `tests/test_037_t2_1_proposed_name.py` for the named mutation each test
catches — each was verified live in a disposable copy of the module, not
merely asserted in the docstring, after two earlier reviews on this spec
reported a mutation result for a mutation other than the one named. Every
T1.2-T1.5 exact-dict assertion that now includes `proposed_name` was a pure
field addition; nothing else about those tests changed.

`test_leading_dot_with_no_other_dot_stays_a_dotfile` (bullet 3b) covers the
code-quality-review fix above: removing the `stem == ""` guard was verified
live, in a disposable copy of the module, to turn it red with
`proposed_name == " (2).hidden"` — the exact leading-space, no-longer-a-
dotfile candidate the guard exists to prevent.

## `render_attachment_conflicts_block` — The Conflict Becomes a Decision the Owner Reads (spec 037 T2.2)

Phase 1 (T1.2-T1.5) detects an occupied destination and, as of T2.1, proposes
a free name for it — all data, none of it visible to the owner until this
task. `render_attachment_conflicts_block(conflicts, asset_folder) -> str`
renders `attachment_conflicts[]` into the `## Attachment Conflicts` markdown
section, following the exact split `render_tag_handler_updates_block` and
`render_daily_notes_updates_block` already established: the reducer renders
markdown into a `rendered_*_md` doc field (`rendered_attachment_conflicts_md`
here), gated inside the same `if attachment_conflicts:` block that already
gates `doc["attachment_conflicts"]` itself — so a conflict-free run adds
neither key, and stays byte-identical to a pre-spec-037 document. That
byte-identity is pinned by a committed golden file,
`tests/fixtures/037-t2-2/pre-change-no-conflicts-doc.json`, captured by
running the reducer at the commit before this task
(`04829d2`) — same anchoring approach as T1.2's own fixture, and for the same
reason: "byte-compare against the pre-change render" without a committed
fixture is unanchored and was rejected twice already in this spec's Phase 1.

**One block per CONFLICT, not per owner.** Phase 1 already dedups by exact
source path (T1.5), so an entry whose `owner_source_items` names several
notes is still one occupancy — the render loop iterates `conflicts`, once
each, and lists every owner inside that one block. The plan's own guardian
review flagged that a renderer iterating `owner_source_items` and emitting a
block per owner would pass every OTHER test in the file, because the default
test fixture carries only one owner — verified live: with that exact
mutation applied, 8 of the 9 tests in
`tests/test_037_t2_2_render_conflicts.py` still pass, and only
`test_one_block_per_conflict_not_per_owner` (built on a three-owner fixture)
catches it. That is why the test suite deliberately carries a three-owner
case rather than relying on the single-owner default everywhere.

**The rename target is composed, not the bare basename.** `proposed_name`
(T2.1) is a basename only; the folder lives in the entry's `destination`.
This function is handed `asset_folder` directly (its own parameter, not
re-derived per entry) and composes the two with `_asset_dest_join` — the
same helper Pass 2's `_build_move_asset_actions` and T1.2's detector both use
to build every other attachment destination in this module. Rendering
`proposed_name` alone would pass a substring check while showing the owner a
name with no folder — the exact regression the task text calls out by name.

**`proposed_name: null` pre-ticks *keep in inbox*, not rename — the ADR-4
exception, not the ADR-4 rule.** ADR-4's general rule (a cleared box resolves
to *ignore*) governs the parser (T2.4), not this renderer. This renderer's
own job under the exception is narrower: when no free name was found, tick
*keep in inbox* instead of rename, and still render the rename line —
unticked, stating plainly that no free name is available — so the owner can
see WHY the usual default is missing rather than being shown two
ordinary-looking remedies with no explanation for the gap. T2.4 must read
this exact tick pattern; the two tasks were required not to disagree about
what it means.

**Correction (fix/037, `# version: 1.55.1`): the T2.2 commit (`092e420`)
shipped two lines that broke the no-executor-internals rule this same file
states at lines 141-143 and 174-177 — the rename line read "no free name
found within 99 attempts", naming the reducer's internal retry budget
(`range(2, 101)` in the destination-name search), and the ignore line read
"the move goes out unchanged; Hashi refuses it and reports it", naming the
executor by name. Both are now mechanism-free: the rename line reads "no
free name available" (the owner cannot act on the number 99, and does not
need it); the ignore line reads "the move is sent as-is and will fail — the
attachment stays in the inbox" (per the SDD Runtime View, Pass 2: *ignore*
emits the move normally, and it is the resulting failure — not who performs
it — that matters to the owner; *keep in inbox* is the remedy that emits
nothing). This paragraph previously narrated the "99 attempts" wording as
deliberate ("so the owner can see WHY"); it was not a deliberate choice, it
was the leak, and this file documented the rule that forbids it roughly
1,400 lines above the section that violated it — worth recording as a gap in
review, not smoothing over.

**Deliberately out of scope here, owned by a sibling:** the S2 "here is what
happens if you leave this unresolved" statement (T2.4, tied to the parsed
`remedy`) is not rendered by this function. Adding it here would have this
task guess at wording T2.4 is specifically chartered to decide. (`same_file`
wording shipped in T2.3, below.)

**Second correction (fix/037, `# version: 1.56.0`): the owner wikilinks
bypassed `lib/source_link.py` and disagreed with the rest of the document.**
The `owners` loop built each link with an inline
`owner[:-3] if owner.endswith(".md") else owner` — `owner` is a raw
`item_key`, the note's full vault-relative path — never routed through
`source_link_targets`/`resolve_source_link`. A note that is BOTH a conflict
owner and the source of its own per-item section rendered two different link
texts for the same note in the same document: the owner list showed the full
path (`[[100 Inbox/Scans/karte]]`), the per-item section showed whatever
`resolve_source_link` produces (`[[karte]]`, or `[[<path>|karte]]` once a
stem collides — spec 034). `source_link.py`'s own module docstring says its
two prior consumers "have been bitten twice by parallel copies of a shared
shape"; this inline slice was the third. Fixed by threading
`source_links: dict[str, str] | None = None` through the function signature
(mirroring `render_daily_notes_updates_block`) and adding a local
`_owner_link` helper that mirrors the in-file `_key_link` precedent — falls
back to a clean basename, never the full path, when the key is absent — via
`resolve_source_link`. The call site passes the same
`source_links = source_link_targets(done_items)` already computed for the
per-item sections, so the two renderings are now one computation instead of
two copies of it. The shared helper is used here, rather than a local strip
fixed in place, precisely because a local strip is what caused the drift in
the first place — patching this copy without routing through the shared
module would have made a fourth parallel copy, not closed the pattern.

This changes rendered output for the single-owner test fixtures that
hard-coded the old full-path form: `render_attachment_conflicts_block`'s new
default (`source_links=None`) exercises the same `_key_link`-style basename
fallback, a clean basename rather than the raw `item_key` path the old inline
slice produced. `tests/test_037_t2_2_render_conflicts.py`'s three affected
assertions were updated to match (`[[100 Inbox/Scans/karte]]` → `[[karte]]`,
and the three-owner test's three full paths → three bare basenames). A new
test, `test_owner_link_matches_same_notes_own_section_link`, pins the
consistency the fix exists to guarantee: two items sharing one stem force the
qualified `<path>|stem` form, and the test asserts the owner-list link and
the per-item `**Source:**` link resolve to the identical string.

**Third correction (fix/037, same version): the no-executor-internals guard
test had an uncovered reintroduction path.** `test_no_executor_internals_in_
rendered_block` scanned digits only across checkbox lines, because the
`**Destination:**` line legitimately carries Johnny-Decimal folder numbers
(e.g. `290 Assets`) and a whole-block scan against the module's own
`ASSET_SOURCE`/`ITEM_KEY` fixtures (which carry a `100` inbox-tier number in
the path itself) would flag that real path content too. A code-quality
reviewer showed live that this scoping left a hole: a leaked mechanism detail
planted as PROSE under the `### <source>` heading — not a checkbox — passed
both of the test's assertions undetected. Widened the scan to every line
except `**Destination:**`, and gave this one test its own digit-free
source/owner (`Inbox/Scans/karte.png` / `.md`, no leading Johnny-Decimal
number) so the widened scan has no other legitimate digit to special-case —
the fix stays "exclude the one line that legitimately carries digits," not
"exclude every non-checkbox line" (the same narrowing mistake, just moved).

**Fourth correction (fix/037, `# version: 1.57.1`): the guard was still
parametrized over only one of the three `same_file` branches.** The fixture
this test builds never set `same_file`, so it always fell through to the
`null` sentence — the `true` and `false` sentences added by T2.3 were never
scanned. Parametrized the test over `same_file in (True, False, None)`
(`pytest.mark.parametrize`, the established pattern in this test suite) so
all three branches pass through the same whole-block digit/executor-name
scan.

**Fifth correction (fix/037, `# version: 1.57.2`): the "no free name
available" wording was a bare literal duplicated in this file and in
`suggestion-parser.py`'s `rename_impossible = "no free name available" in
label` check — no shared constant tied the two together.** The wording had
already been reworded twice in this phase for unrelated reasons (the two
corrections above); a third reword would have passed every test in this
file — none of which exercise the parser — while silently breaking the
parser's detection of the state, letting a ticked-but-impossible rename
resolve to `remedy: rename` with `proposed_name: null` (the Rule 6
violation the owner decision of 2026-09-23 exists to prevent). Extracted
the marker to `lib/attachment_conflict_states.RENAME_IMPOSSIBLE_MARKER`;
this renderer built the line as `f"- [ ] Rename — {
RENAME_IMPOSSIBLE_MARKER}"` instead of the bare string. Rendered output is
unchanged — this is a refactor of where the string lives, not of what the
owner reads, pinned by the unchanged golden file and the unchanged
`test_null_proposed_name_pre_ticks_keep_in_inbox_not_rename` assertion.
`tests/test_037_fix_render_parse_round_trip.py` adds the coverage the
constant does not provide: it runs this renderer's real output through the
real parser and pins the SEMANTIC mapping (rename-impossible-and-ticked →
`ignore`), which a wording constant cannot protect since it lives in the
parser's `_resolve_attachment_remedy`, not in the marker text.

The same "renderer builds English text, parser matches a substring of it"
shape also exists, unconsolidated, for the "Rename"/"Keep in inbox"/
"Ignore" remedy-label prefixes and for the `## Attachment Conflicts`
heading itself — noted during this fix, left alone as out of scope.

## `same_file` wording in `render_attachment_conflicts_block` (spec 037 T2.3)

T1.3 computes `same_file` (`True` / `False` / `None`) once per conflict entry
at detection time; this task adds the one sentence in the rendered block that
tells the owner which it is. A `- **File comparison:**` bullet, placed right
after the `**Embedded by:**` owner list and before `**Remedy — choose
one:**`, so the owner reads it immediately before deciding.

**Why the default does not change when the files are identical.** It is
tempting to read "this is the same picture" as a reason to steer the owner
away from rename — untick it, or pre-tick *keep in inbox* instead, the way
`proposed_name: null` does. The SDD is explicit that this is wrong:
`same_file` "changes no remedy and no default. It changes one sentence in the
document." Two reasons this holds even though it reads as under-reactive:

1. **Rename is still the safe, correct action for a duplicate.** An
   identical file at the destination is exactly the case rename resolves
   cleanly — the owner ends up with one canonical copy under a
   disambiguated name, not a broken embed. Suppressing the default here
   would make the one case where `same_file: true` is *most* actionable the
   one case the pipeline second-guesses the owner on.
2. **The sentence is the intervention.** ADR-4's whole model is: ship the
   obvious default, but make the document loud enough that an owner who
   should deviate, does. A sentence the owner reads before ticking anything
   already does that job; a silently-changed default would remove the
   owner's chance to *decide* differently, replacing it with the pipeline
   deciding for them — the opposite of what a Pass-1 decision means in this
   spec.

The wording is intentionally digit-free and names no executor
(`tests/test_037_t2_2_render_conflicts.py::test_no_executor_internals_in_
rendered_block` scans the whole block, this bullet included) and introduces
no content-derived value — `_same_file` (T1.3) already returns only
`True`/`False`/`None`, so there is no digest to leak in the first place
(SDD/Security and privacy).

**Implemented as a conditional fully separate from the `proposed_name` tick
logic**, not folded into it, specifically so the two fields stay independent
in the rendered output the way they already are in the data (T1.3 sets
`same_file`, T2.1 sets `proposed_name`; nothing ties their values together).
An entry can be `same_file: true` AND `proposed_name: null` at once — an
attachment identical to an occupant that also happens to be the 100th
colliding name — and both statements must render: the duplicate-file
sentence, and the "no free name available" rename line with *keep in inbox*
pre-ticked. Verified live: merging the two into one `if/elif` keyed on
"what's special about this entry" (null proposal takes priority, `same_file`
checked only when a name was found) drops the duplicate-file sentence
whenever both conditions hold, and among the full T2.3 test file only
`test_same_file_true_and_no_proposed_name_render_both` catches it — the
other five tests in the file, and the entire rest of the suite, stayed
green under that exact mutation.

See `tests/test_037_t2_3_same_file_wording.py` for the named mutation each
test kills, each verified red by applying that exact mutation before this
task closed.

**Position, not just presence (fix/037, `# version: 1.57.1`).** Every
assertion above this correction checked substring presence or absence —
none pinned WHERE the `- **File comparison:**` bullet lands relative to the
rest of the block. `test_file_comparison_bullet_precedes_remedy_block` now
asserts its line index falls strictly between `**Embedded by:**` and
`**Remedy — choose one:**`, for all three `same_file` values. This matters
because the block is a document a person reads top to bottom to decide: the
sentence that tells them a rename would create a duplicate has to land
before the checkboxes it informs, not after — the code already placed it
there, but nothing proved it stayed there.

**The `null` sentence now carries guidance, not just a fact (fix/037,
`# version: 1.57.1`).** The `true` and `false` branches told the owner what
the comparison meant for their choice; `null` stated only that the
comparison could not be made, with no next step. Changed to "The files could
not be compared — check manually before accepting the rename." `PRD/S1-AC3`
requires only that the document say the files could not be compared, which
this still says — the addition is guidance appended after the required
statement, not a changed meaning, so no acceptance criterion moved. It stays
subject to the same no-executor-internals, digit-free guard as the other two
sentences, and changes no remedy or default — `same_file` still governs one
sentence only (SDD/Complex Logic), unchanged by this wording edit.

## The Rename-Impossible Line Offers a Place to Type (spec 038 T4.1)

`# version: 1.59.0`. The `proposed_name is null` branch of
`render_attachment_conflicts_block` previously rendered
`f"- [ ] Rename — {RENAME_IMPOSSIBLE_MARKER}"` — a statement with nowhere to
answer it. The owner was told no free name was available and given no field in
which to supply one, so the only reachable outcomes were *keep in inbox* or the
Rule-6-forbidden rename-without-a-name. The line is now:

```python
lines.append(f"- [ ] Rename to `` — {RENAME_IMPOSSIBLE_MARKER}")
```

An empty backtick pair between "Rename to" and the marker, matching the shape
the `rename` branch one line above already renders, so the owner types into the
same place on both branches.

The empty pair is load-bearing on the parser side and not merely cosmetic.
`_walk_attachment_conflicts` extracts the backtick text as `rename_target`, and
T4.2 then decides the name from it; without a pair there is nothing to extract
and the typed name has no route into Pass 2 at all. The two halves had to ship
in this order, and T4.2 narrowed the `rename_impossible` override so that it
turns on the absence of a NAME rather than the presence of the marker — without
that narrowing, a name typed into the new backticks would still have been
discarded, which is why T4.1 ahead of T4.2 was an interval with a box that did
not work rather than a half-feature.

**Supersedes the "Fifth correction" paragraph under
`render_attachment_conflicts_block` above**, which quoted the pre-T4.1 literal
in the present tense ("this renderer now builds the line as …"). That paragraph
is a fix/037 history entry and still describes correctly where the marker
constant lives and why it was extracted; only its tense was wrong, and it has
been moved to the past. The claim was plainly false rather than narrower than it
looked — the literal it quoted no longer exists in the file — so it was
corrected rather than split. Found by T4.1's review sweep (2026-10-02),
corrected in T4.4 (2026-10-03). It is worth knowing *how* it survived the sweep
that found it: the literal is **wrapped across a line break** mid-string, so a
grep for the one-line form returns nothing and a reader sweeping that way
concludes it is already fixed. Grep the constant name, or `now builds`.

## The Folder Line Under the Rename Line (spec 039 T3.2)

`render_attachment_conflicts_block` writes a
non-checkbox sub-line `  - Folder: \`<dirname(destination)>\`` directly under
the Rename line, in both variants (ordinary and "no free name available"), and
`detect_attachment_conflicts` emits `proposed_dir: None` on every record (SDD
ADR-4, PRD F1-AC2). The folder is a separate line from the rename line so the
owner can redirect the attachment without touching the name.

**Why a sub-line and not a checkbox.** The remedy choice is the three
checkboxes; the folder is a value, not a choice. A checkbox would join the
tick-resolution in `_walk_attachment_conflicts` and could change which remedy
wins. As plain text it is skipped by that walk (only `[x]`/`[ ]` lines are read),
which `tests/test_039_t3_2_folder_line.py` pins as "same remedies with or
without the line" so the parser change in T3.3 cannot regress it silently.

**Folder text is `destination.rpartition("/")[0]`**, verbatim as stored
(vault-relative, no trailing slash). A destination with no folder component
renders empty backticks, mirroring the no-free-name rename line; in practice
the destination is always the asset folder joined to a basename, so this is a
degenerate input.

**`proposed_dir` is required in the schema**, typed `["string", "null"]`, like
`proposed_name`: the reducer always emits it, so a missing key is a producer bug
the schema should catch. Unlike `remedy`, which the parser adds later, nothing
downstream has to add this key. Pass 1 always writes `null`; nothing consumes
it yet (Phase 4).

## Pass-1 Destination Keys Are `path_key` (spec 039 W7)

`resolve_destination_clashes`, `_propose_asset_name` and
`detect_attachment_conflicts` compare destinations under
`lib.vault_paths.path_key` (NFC, then casefold) — the key `VaultFolderLookup`
builds its `notes`, `assets` and `occupied_by_folder` maps with. A
`casefold()`-only key on this side would miss every NFC-stored occupier of an
NFD-spelled destination, however the lookup keyed its maps. `_clash_reason`
says "differs … only in case" only when the spellings differ after NFC
(`same_spelling`).

## Duplicate proposals become candidates (spec 040 ADR-6, v1.61.0)

The action loop calls `lib.duplicate_proposals.convert_duplicate_proposal` on
every non-suppressed atomic, next to `demote_structural_anchors` and for the
same reason: one mutation before render, persist and cluster collection keeps
all three consistent. A `needs_new_moc` proposal whose cluster key matches an
eligible thematic MOC is cleared, and the existing MOC(s) are appended as
unticked candidates. The count is `duplicate_proposals_converted=` in the
summary line, which both skills relay. Rationale and edge cases:
[`lib/duplicate_proposals.md`](lib/duplicate_proposals.md).

The `--threshold` line in the module docstring said "default 3"; the argument
has defaulted to 1 since every `needs_new_moc` began surfacing. Corrected in
the same version.

## Classification candidates dropped — `lib/classification_candidates.py` (#200, v1.62.0)

WHY: a Dewey-layer MOC is a MOC-only container; it never links a note
(`lyt-patterns`, "MOC-Only Layers"). The analyst is told not to nominate one,
but it is an LLM, and it can tell a classification MOC only by the name's
Dewey pattern. The context marks each MOC with `is_classification`, so the
reducer can enforce the rule exactly: every `create_atomic_note` candidate
whose path the context marks as classification is removed before the duplicate
mutator, the structural-anchor demotion, render and persist. All of these
then see the same candidate list.

Fail-open, like the duplicate mutator: without a readable context nothing is
dropped. The summary line reports `classification_candidates_dropped=` ahead of
`duplicate_proposals_converted=`, so a run shows how often the analyst slipped.

Not dropped: the item's `classification` field (Step 5) and a proposed MOC's
parent category. Both still name the Dewey bucket, which is where a classification
MOC belongs: as the parent of a thematic MOC, not as the home of a note.

## Link members render after topic members, unticked, marker first-class (spec 042 T2.2, ADR-7)

WHY: a link member is a note the link graph proposed, not one the topic
overlap found, so the reviewer needs the reason on the line and a default of
"not included". The line is `- [ ] [[stem]] (<up annotation>) — linked with [[A]], [[B]]`:

- The member wikilink stays FIRST. `suggestion-parser` and `moc-proposal-parser`
  read a member as the first wikilink on the line, so everything after it is
  free text to them and a ticked link line yields the same stem as before the
  suffix existed.
- Link members are ALWAYS unticked. Ticking is the user's act of accepting a
  note nobody has judged by topic.
- The marker text is a parse contract: the parsers use it to keep link lines
  out of the squelch signature (a rejected proposal must not resurface because
  link members changed the top-5 stems). The reducer imports
  `LINK_MEMBER_MARKER` from `lib/link_members.py` and never spells it, and it
  is never localised.
- The up annotation comes from the same `_child_annotation` as for topic
  members, fed with the link member's `up_state` / `up_target` /
  `up_broken_reason`. A broken `up::` therefore reads exactly as it does for a
  topic member.

Counts: the Children heading and the Override line ("applies to all N
children") count topic plus link members, because the Override applies to
every ticked child. The `**Cluster:**` header keeps the topic count: it states
the topic overlap that justifies the cluster. "Why this proposal" appends
"N more members came through links." only when N > 0 (singular for 1). The
classification sentence still counts topic members only.

A report without `link_members` (older reports, or none found) renders
byte-identically to the pre-042 renderer; a missing key means no link members.

## An `around:` proposal states the seed in "Why", not a topic overlap (spec 042 T3.2, F2-AC1)

WHY: `moc-discovery --around <note>` builds one cluster whose only topic
member is the seed; every other member is a link member. The topic sentence
would read "1 notes with topic overlap <seed's topics> have no dedicated MOC",
which is false (the seed's topics did not select the cluster). The renderer
keys on `report["mode"] == "around"` and writes "N notes link with [[seed]] and
have no dedicated MOC." (singular: "1 note links with ... has no ...") instead.
The "N more members came through links." sentence is dropped for the same
report: all members came through links, so it would repeat the first.
The classification sentence ("K of them have up:: ...") is dropped too: it
counts topic members only, which is the seed alone, so "them" would be wrong.

Unchanged on purpose: `**Trigger:**` and the frontmatter carry
`around:<argument as typed>` (the existing `mode:trigger_arg` rule needs no
code); `**Cluster:**` keeps its shape because `suggestion-parser` reads it
(see "No Confidence line" below for the other field). Cluster therefore shows the topic count (1, the
seed) with the seed's topics, and Children counts seed plus neighbours. The
seed is `- [x]`, neighbours `- [ ] ... — linked with [[seed]]`, by the T2.2 rules.

[ref: PRD/F2-AC1]

## `--moc-proposal-mode` Reads `max_results` From Config (spec 042, owner decision O3)

WHY: The proposal-doc renders `clusters[:max_results]` and moc-discovery looks
up link members for exactly that same slice (spec 042 ADR-2). Both therefore
have to read the same `tomo.moc_proposal.max_results` (default 5), otherwise a
configured value of 3 would render 3 sections' worth of link lookups under 5
sections (or the reverse) and the unrendered ones would carry
`link_lookup_status: not_rendered`. The reducer used to hardcode 5 (F-43), which
only held while nobody configured the key. `--config` (default
`config/vault-config.yaml`, cwd-relative like moc-discovery's) points at the
vault-config, and the value comes from the same loader moc-discovery and
shared-ctx-builder use (`load_moc_proposal_config`), so a missing file, a
missing block or a missing key all fall back to the same default.

## An `around:` Proposal Has No `**Confidence:**` Line (spec 042, owner decision B)

WHY: the confidence of a topic cluster is a signal strength of the overlap
analysis. An `around:` section is not produced by that analysis: its seed is
named by the user and its members come from the link graph, so the report has
no confidence to state, and printing the number (100% in the captured
fixture) would present a user choice as a measured score. The reducer therefore
omits the line when `mode == "around"`; every other mode renders it as before
(the byte-identity baseline fixture guards that).

Omitting is safe because nothing reads the line from a rendered doc:
`suggestion-parser` (`parse_moc_proposal_doc`, `enumerate_*`),
`moc-proposal-parser.py` and the state promoter parse Cluster, Title, Location,
Template, Parent and Children, never Confidence. The `(confidence N%)` text
that the parser does match belongs to parent options and inbox Type fields.

## An `around:` Cluster Line Counts All Members and Names the Seed (spec 042, owner decision W2)

WHY: the topic Cluster line reads `N Notes — kw1, kw2`, where N counts topic
candidates. For an `around:` proposal that count is 1 (the seed) while
`#### Children` lists 3, which misled the reader. The reducer therefore renders
`**Cluster:** <N> Notes — linked around [[<seed stem>]]` with N = total members
(seed + link members, equal to the Children count), and no keyword list, since
the seed is not a topic. Topic mode is unchanged (byte-identity baseline).

`suggestion-parser` never reads this line for around sections in
`enumerate_all_moc_sections` (skipped by `_is_around_block`). `enumerate_moc_sections_split`
still parses it for a ticked around section, yielding `topic_keywords` of
`["linked around [[seed]]"]`; no squelch registry entry can match that signature.

## An `around:<MOC>` Report Renders an Extension Section (spec 042 T4.2, ADR-5, F3-AC5)

WHY: when `--around` names an existing MOC, discovery does not propose a new
MOC; it lists the MOC's linked neighbours that have no `up::` to it
(`report["extension"]`, `topic_clusters == []`). The reducer renders that as
one section of the same proposal doc, so the lifecycle (state promoter,
`/inbox` pickup, `doc_type: moc-proposal`) needs no new doc type:

```
### MOC01 — Extend [[X]]
- [ ] Accept
**Extends:** [[X]]
**Trigger:** around:<argument as typed>
#### Missing members (n)
- [ ] [[stem]] (<up annotation>) — linked with [[X]]
#### up::-Handling Override
- [ ] **Keep existing up::, add [[X]] as `related::`** (applies to all ticked members)
#### Why this proposal
n notes link with [[X]] but have no up:: to it.
```

- The heading keeps `### MOCxx`: `moc-proposal-parser` swallows any other
  heading into the previous section. `**Extends:**` is what the parser branches
  on to emit `extend_moc` instead of a create.
- No Title, Location, Template or `#### Parent`: the MOC exists, so there is
  nothing to create or place (F3-AC5).
- `**Trigger:**` stays on its own line: `suggestion-parser`'s
  `RE_AROUND_TRIGGER` is anchored at line start, and the squelch skip for
  around sections relies on it (ADR-5).
- `- [ ] Accept` is the same line as for a create section, so the state
  promoter's existing Accept regex promotes an accepted extension unchanged.
- Member lines are built by the same link-member line helper as a cluster's
  link members (`_child_annotation` + `LINK_MEMBER_MARKER`), so a broken or
  existing `up::` reads exactly as it does elsewhere and the parsers see one
  line format. Members are unticked: the link graph proposed them, the user
  decides.
- The Override names the MOC and says "all ticked members", because there is
  no "new MOC" and only ticked members are written.
- "Why" states the gap the extension closes (singular for one member: "1 note
  links with [[X]] but has no up:: to it."); there is no confidence to report.

Frontmatter carries `proposal_kind: moc-extension` (create docs keep
`proposal_kind: moc`; the byte-identity baseline guards that) so a reader of
the file can tell the two apart without opening the body; `tomo.doc_type`
stays `moc-proposal`. The filename keeps `_moc-proposal-` and takes the slug of
`extend <MOC stem>` (e.g. `..._moc-proposal-extend-gardening-moc.md`), because
there is no cluster to take the slug from and the owner reads filenames as the
signal of what a doc is.

[ref: PRD/F3-AC5]

## The proposal-doc header carries a how-to block (spec 042 T5.3c)

WHY: a `/moc-propose` doc is the only surface the owner sees; nothing says what
to do with it. Pass-1 docs carry a `>` guidance block for the same reason, and
the MOC proposal now does too, between `# MOC Proposal` and the first `###`.
The text is owner-approved and rendered verbatim (`_MOC_PROPOSAL_HOWTO`).

- It is rendered for create, around and extension docs and NOT for the
  `check-moc-uplinks` audit doc, which is read, not accepted section by section.
- It parses to nothing in every reader, by construction and by test: every
  line starts with `>`, so no checkbox regex (`_RE_ACCEPT`, `RE_CHECKED`)
  matches, `**Accept**` sits mid-line, and the section splitter only collects
  lines from the first `### MOCxx` on, so the header is never inside a block.
  The text contains the link-line marker ("— linked with") as prose; the
  readers apply `LINK_MEMBER_MARKER` only to lines inside a `#### Children`
  section, so the header never reaches that check.
- The doc is written fresh by `render_moc_proposal_doc` on every run (it
  returns filename and body; nothing appends to an existing doc), so the block
  cannot appear twice.
- The wording is prose for the owner, not a parse contract. Changing it needs
  no reader change, but the surrounding `# MOC Proposal` + blank line + block
  + blank line layout is pinned by `tests/test_moc_proposal_howto_block.py`.
- The block names the link-line marker through `LINK_MEMBER_MARKER.strip()`,
  not as literal text: `test_link_members.py` forbids a second copy of the
  marker in the reducer source (ADR-7), and the rendered text is identical.

## The `up::` Annotation Says What Render Will Do (spec 042 T5.3d)

WHY: the annotation used to read `(existing up:: broken — ignored)` for every
broken `up::`, while render kept each target `kado-graph` could resolve as
`related::` — 41 notes in one live run promised a drop that did not happen.
The owner decided that no user-written `up::` is dropped (Rule 4.3 retired,
`docs/tomo/scripts/lib/render_actions.md`), so the label now states the
outcome, which is the same for every kind of existing target:

| row | annotation |
| --- | --- |
| `absent` | `(no up:: yet)` |
| `valid` | `(existing up:: [[X]] → becomes `related::`)` |
| `broken`, reason `not-a-moc` | `(existing up:: [[X]] → becomes `related::`)` |
| `broken`, reason `unresolved` | `(existing up:: [[X]] — note not found → becomes `related::`)` |
| `broken`, no reason | as `not-a-moc` |

- `not-a-moc` reads as `valid`: the target is a real note the user chose as
  parent, and render treats it exactly like a MOC parent. Calling it out would
  add words without changing a decision.
- `unresolved` says "note not found": the user may have meant to create that
  MOC, and the doc is the only place they see that the link points nowhere.
- **No reason** (a report from before T5.3d, or a link member from a cache
  that predates spec 033) falls back to the `not-a-moc` wording. It is true
  in every case — render keeps the target as `related::` whatever the reason —
  while "note not found" would be a claim the data cannot back.
- `becomes `related::`` describes the default (Override unticked). With the
  Override ticked the old `up::` stays and the new MOC becomes `related::`;
  the Override line states that, as it did before.
- The parsers read the stem from `[[stem]]` at the start of a child line and
  ignore the annotation, so the new wording needs no reader change.

Topic rows carry the reason as `reason`, link and extension members as
`up_broken_reason` (the cache's own key); `_link_member_lines` maps the
latter onto the row shape `_child_annotation` reads.

## The Tag-Handler Marker Guard Counts as Hashi Does: `marker_ambiguous` (spec 051 T3.5)

`annotate_tag_handler_group_guards` is the only place a tag-handler insert's anchor is checked against the
target note before Pass 2 emits it: `render_source_actions` builds the anchor from the configured marker
and never reads the note. Hashi 0.34.4+ fails a heading anchor whose exact text more than one heading
carries, so the guard also asks `hashi_anchor.occurrences` of the anchor value render will emit
(`_marker_to_anchor_value(marker)`):

- more than 1 → `marker_ambiguous`: rendered like `marker_missing`, without an Approve box, so the parser
  extracts no group id and Pass 2 emits neither the insert nor the source delete. It applies to every
  group, block anchors included, because the section the interpreter skill read through Kado is then not
  known to be the one meant.
- 0 → `marker_missing`, in addition to the old `_marker_present` check (kept: it is level-specific, and
  dropping it would unblock groups it blocks today). This catches a marker Hashi does not see: inside a code
  fence or only in the frontmatter. It also turns a marker that is no heading at all (a plain line, which
  `_marker_present` matched verbatim and left `ok`) into `marker_missing`: render always emits a `heading`
  anchor, so Hashi could never have resolved it.

The warning names the anchor text, not the configured marker: `## Captures` beside `### Captures` is
ambiguous to Hashi (it matches any level), so "the heading `## Captures` occurs more than once" would be
wrong; "a heading with the text `Captures`" is what is true.

The guard stays fail-open on a read it cannot interpret, as before.

`marker_ambiguous` is registered in the `tally` dict and printed in the stderr summary line, after
`marker_missing`. Until the T3.5 code review it was counted but not printed, which is the trap the spec 036
note on `target_unresolved` describes: a key that tallies correctly but never prints, because the summary
names each key in its own f-string segment. `test_marker_ambiguous_tallied_and_logged` pins the printed
segment.

## `source_section` Names a Heading or Nothing (spec 052 T5.5, v1.72.1)

WHY it is the first suggestion's number: the hint behind a tracker, `(S02)`, sends the user to a heading. It held the
source's count, which stood for another note once the two had run apart. A source without a suggestion has no heading,
so the field is null and the hint is left out.

## The Groups of a Document Are Kept Under Its Run (spec 052 T5.5, v1.73.0)

WHY the reducer writes them: it is the one that decides which groups the document shows, after the filter for stale ones
and with their guard, and it has the run id. A `--fan-resolve` document shows none, so nothing is written for it. See
`docs/tomo/scripts/lib/approved_groups.md`.

## Each Text of the Analysis on One Line (spec 052 T5.5, v1.75.0)

WHY right after a result is read, and for the error of a failed item: see `docs/tomo/scripts/lib/one_line.md`. The paths of
attachments are merged in after that and stay as they are.

## A Weak Suggestion With Entries for the Day (spec 052 T5.6, v1.76.0)

WHY "kept in inbox" is not always said: an accepted entry for the day deletes the note, by the owner's decision. For a note with such an
entry the block says that, and has a `Keep source files` box. The words and their reasons are in `lib/day_entries.md`. The entry
table above calls the block "kept in inbox" for the case without entries.
