# WHY: scripts/inbox-triage.py

> Rationale for decisions in `tomo/scripts/inbox-triage.py`.
> Deterministic inbox triage: partitions inbox files into frontmatter-state
> buckets, computes the routing action, and writes `routing-plan.json` for the
> conductors. Only non-obvious decisions are recorded here.

## `--recover` Folds `captured_hits` Into `fresh_sources` (not just the action)

WHY: `--recover` means "treat captured items as fresh — re-process them". Two
places must honour that, and originally only one did:

1. `determine_action` returns `"suggest"` on `recover and captured_hits`.
2. `build_routing_plan` builds the `fresh_sources[]` dispatch list.

The conductor (`suggest-handling` skill) dispatches **`fresh_sources[]` only**.
Before the fix, `build_routing_plan` populated `fresh_sources` from
`new_sources` exclusively — so `--recover` flipped the action to `"suggest"`
but handed the conductor an **empty** list: the run reported "suggest" and
dispatched nothing. The flag silently did nothing, and the only test
(`test_recover` in `test_inbox_triage.py`) checked the action decision, not the
dispatch list, so it passed while the feature was broken. Surfaced during spec
021 T4.3 live validation (2026-06-09): `/inbox --recover` produced
`fresh_sources: 0` and no new dispatch.

Fix: `build_routing_plan` now appends `captured_hits` to the dispatch sources
when `state.recover` is set. `new_sources` and `captured_hits` are disjoint by
construction (`compute_new_sources` excludes every frontmatter bucket, captured
included), but the fold dedupes by path so a future overlap can't
double-dispatch. Regression coverage:
`test_recover_folds_captured_into_fresh_sources` (must appear) +
`test_no_recover_excludes_captured_from_fresh_sources` (must not leak without
the flag).

Note: this is a pre-021 latent bug, fixed during 021 validation because that is
when a clean-vault re-process surfaced it.

## Discovery-Cache Staleness Warning (#36 / F-21)

WHY: The discovery cache (`config/discovery-cache.yaml`) is rebuilt by
`/explore-vault`, never by `/inbox`. So an `/inbox` run can silently rely on a
months-old vault map (MOC list, tag prefixes, structure) without the user
knowing. Step 8c reads the cache's `last_scan` and, when it is older than
`--stale-cache-days` (default 7), appends a `stale_cache` drift_indicator — the
same user-facing, non-blocking channel the conductors already surface ("surface
each warning but continue"). The message points the user at `/explore-vault`.

WHY a drift_indicator (not the statusline): the drift channel fires at the exact
moment the user is about to act on the cached map, is already surfaced by every
conductor, and is deterministically testable. It required one additive enum
value (`stale_cache`) in `routing-plan.schema.json` — backward-compatible, so
existing plans still validate.

WHY fail-open (missing / malformed / timestamp-less / future-dated → no
warning): a fresh install mid-setup has no cache yet and must not be nagged, and
a corrupt cache must never crash triage. Only a genuinely old, parseable
`last_scan` surfaces a warning. A `last_scan` in the future (clock skew) is
treated as fresh. The staleness check is `discovery_cache_staleness_drift`;
coverage in `tests/test_triage_cache_staleness.py`.

## Fan-resolve trigger reads the edited wire (ADR-026 JSON-only)

WHY triage extracts force-atomic items from the wire, not just the markdown
(v0.21.0): the fan-resolve routing (determine_action branch 5) fires on
`force_atomic_items`, which `_extract_fan_items` scraped from `- [x] Force Atomic
Note` checkboxes in the markdown body. Under ADR-026 JSON-only, Hashi edits the
`_suggestions.json` and writes a MINIMAL markdown envelope (frontmatter + `- [x]
Approved` only) — the force-atomic decisions live solely in the JSON. So the
markdown scrape found nothing, `force_atomic_items` was empty, and an approved doc
with force-atomic'd items routed to `synthesize` instead of `fan-resolve` — the
items surfaced in `build_from_wire`'s `pending_fan_resolutions` but nothing
consumed them, so they were silently dropped (neither created nor resolved).

`_load_edited_wire` mirrors `suggestion-parser.load_changed_wire` (present +
current schema_version + digest mismatch) so triage and Pass-2 agree on
whether the JSON is authoritative. "Current" is read from the schema itself
via `wire_schema_version("suggestions-wire.schema.json")` (ADR-5), not a
literal — both acceptors hardcoded `!= "1"` until spec 035 F9 moved the
version to "2" and found it: T3.1 had moved every EMITTER off a
schema_version literal but missed these two ACCEPTORS, which would have
silently rejected every real edited wire as "unknown version" and fallen
back to markdown the moment the version bump landed. When edited,
`_extract_fan_items_from_wire` reads the
force-atomic set from the JSON (suppressed `force_atomic` suggestions + daily
`force_atomic_note` log entries, deduped by stem) and the markdown body is ignored
entirely — the JSON flow behaves exactly like the markdown flow. Unedited/absent
wire → the markdown scrape stays authoritative (byte-identical to prior behaviour).

NOTE (downstream, not yet done): the fan-resolve render
(`force-atomic-handling/SKILL.md`) emits the suggestions-fan doc WITHOUT a
`--json-output` wire, so the 2nd (fan) round is markdown-only — Hashi cannot yet
resolve it in JSON. Full Hashi parity needs the fan doc to emit + publish its own
wire, mirroring suggest-handling.

## Fan-doc wire caching (ADR-026 Piece 2)

WHY triage also caches the `_suggestions-fan.json` wire sibling and sets
`wire_cache_path` on the `approved_fan` entry (v0.22.0): for the JSON flow to work
exactly like the markdown flow, the SECOND (fan) round must be Hashi-editable too.
The fan-resolve render now emits + publishes a fan wire (force-atomic-handling
SKILL); triage caches it like the primary, and the synthesis-conductor threads
`--suggestions-json` for the standalone-fan path so a Hashi-edited fan resolves
JSON-only (build_from_wire). Fan docs carry no force-atomic re-opt-in, so the fan's
own force-atomic extraction stays markdown. LIMITATION: the fan-COMPANION merge
(primary + fan in one run) still parses the fan markdown — it is not the Hashi
standalone-fan path (primary already applied → fan approved in a later run).

## A page Hashi saved is read from its wire (v0.43.0)

`_load_edited_wire` also returns an unedited wire when the page carries `tomo-hashi-rendered: true`; the reasons are in
`lib/hashi_page.md`. `_cache_page_wire` refuses such a page when its wire is missing, unparseable or of another version,
through the same warning and drift type as the next section. NOT_FOUND is silent only for a page without the mark.

WHY the `--force-pass2` branch now caches the wire of a fan document too: it did so for the primary only, so a forced
run read the summary of a fan document that was saved in Hashi.

## Wire sibling errors are NOT_FOUND-only silent (defect found 2026-10-10)

WHY `_cache_wire_sibling` now catches only `KadoNotFoundError`, not the base `KadoError`:
the original `except KadoError: return None` collapsed five distinct outcomes — a
genuinely absent sibling, a permission refusal, a path-validation error, a connection
failure, a server 5xx — into the same `None`, which the docstring (and every caller) read
as "there is no sibling, fall back to markdown." For a Hashi user the markdown is stale BY
CONSTRUCTION — their editor's save is what carries their decisions — so falling back to it
on, say, a transient Kado connection error silently applies decisions the user never made.
This was found as a standalone defect while running spec 038's T5.3 live validation on
2026-10-10, unrelated to that run's own failure (an unticked `- [x] Approved` box, which
never reaches this code at all — `_cache_wire_sibling` only runs inside the approved
branch). The owner ruled it must be fixed on its own merits: a warn-and-continue would
still let the stale markdown win, which is exactly the failure shape this removes.

WHY `KadoNotFoundError` alone is the safe case: it is the only exception that actually
means "no wire exists here" (an older doc, or a non-Hashi user). Every other `KadoError`
subclass means the sibling's existence is UNKNOWN, not negative — treating unknown as
negative is the bug.

WHY `path_exists` (`lib/kado_client.py`) is the precedent rather than a new scheme: it
already makes exactly this split, and states the rule in its own docstring — "Returns
`False` only on a genuine NOT_FOUND; any other Kado error propagates to the caller." This
fix follows that existing convention instead of inventing a second one.

WHY all FOUR `_cache_wire_sibling` call sites inside `read_approval_state` now warn +
record a drift indicator + stop the doc from reaching Pass 2, rather than three of them:
`_cache_wire_sibling`'s narrowing is a change to a SHARED helper, and a shared helper's
narrowing changes behaviour for every caller, not just the ones a first pass happens to
touch. The three `suggestions`/`suggestions-fan` call sites were guarded when the catch
was narrowed; the fourth — the `garden-audit` wire pre-check, which caches the sibling to
read its `approved:true` flag and runs unconditionally for every pending garden-audit doc,
independent of whether that owner uses Hashi at all — was missed. Before this fix, a
non-NOT_FOUND `KadoError` there (a transient `KadoConnectionError`, a `KadoToolError`) had
no catch anywhere above it: it propagated out of `read_approval_state`, out of the
unguarded `discover()` call, into `main()`'s `except KadoError` handler —
`ERROR: Triage of '<inbox>' failed: ...` + `SystemExit(1)`, aborting the run for every pending document
in the inbox, not just the one garden-audit doc that hit the error. That is reachable by a
plain markdown-only user with no Hashi editor, and it contradicts the owner's 2026-10-10
ruling above — per document: warn, record a drift indicator, skip that one doc — rather
than per run.

The new drift type is `wire_sibling_unreadable`, deliberately distinct from
`missing_source` (the `read_note` failure handler a few lines above): that type means the
doc itself vanished; this one means the doc's wire companion is unreachable while the doc
is still there. Conflating them would hide which failure mode fired from a later reader of
`drift_indicators`, or from `instructions-diff`. `routing-plan.schema.json`'s
`drift_indicators[].type` enum gained this value alongside the existing four.

WHY skip (exclude from `approved_suggestions`/`approved_fan`/`approved_garden_audits`, no
Pass-2 synthesis) rather than warn-and-continue-with-the-markdown: continuing with the
markdown is precisely the silent-degrade this defect removes. Skipping means the doc stays
out of this run and is retried on the next `/inbox`, once Kado answers again — correct
behaviour rather than a wrong one applied confidently. For `garden-audit` specifically this
means treating the doc as NOT approved for this run — the same `approved = False` /
pending-approval outcome the branch already produces for its suggest-before-approve gate —
rather than falling through with `garden_wire_cache = None`: that would be exactly the
silent-degrade this whole change removes, and for garden-audit it would additionally make
`_wire_approved` return `False` while looking like a legitimate "no flag set" rather than
"could not check." The wire-read call is wrapped in `try`/`except KadoError` scoped to just
that call (not the whole `elif doc_type == "garden-audit":` arm), so the genuinely-absent
case (`KadoNotFoundError`, caught inside `_cache_wire_sibling` itself) still reaches the
`else:` clause unharmed and `approved` is still computed from the markdown box / wire
`approved:true` as before — see "wire_cache_path is set unconditionally" below for why that
case must keep working exactly as it did.

WHY the warn + drift-indicator logic at all three non-garden-audit sites (and the
garden-audit site's own `approved = False` variant) is now one shared `_warn_and_drift`
helper, closed over `drift_indicators`, rather than four copy-pasted blocks: the four
blocks were byte-identical except for their trailing statement (`continue` ×3,
`approved = False` ×1), so testing one site proved nothing about whether a sibling site
had been kept in sync — a later edit to the warning text or the drift-indicator shape
could diverge silently at three of the four call sites with every existing test still
green. Routing all four through one helper means a single test per call site now proves
that call site is WIRED TO the shared behaviour, which is the only thing that can still
differ between them.

Pinned by `tests/test_inbox_triage_wire_cache.py::test_wire_sibling_kado_tool_error_warns_and_excludes`
and its `KadoConnectionError` sibling test, for the `suggestions` call site — one of the
three non-garden-audit sites, not all three. The other two of those three are pinned in
`tests/test_inbox_triage.py`: `TestWireSiblingErrorExcludesSuggestionsFan` (the
`suggestions-fan` branch) and `TestWireSiblingErrorExcludesForcePass2TerminalRecache` (the
`--force-pass2` terminal-approved `suggestions` re-cache). The no-regression case (genuine
NOT_FOUND stays silent) is pinned by `test_wire_sibling_kado_not_found_no_warning`.
The garden-audit call site has its own three: `test_garden_audit_wire_sibling_kado_tool_error_warns_and_pends`,
`test_garden_audit_wire_sibling_kado_connection_error_warns_and_pends`, and the no-regression
`test_garden_audit_wire_sibling_not_found_still_approved`.

## `.base`/`.canvas` inbox files are deliberately NOT triaged (#93, won't-do-yet 2026-07-18)

WHY `discover_files` partitions only `.md` + audio and drops everything else,
including `.base` / `.canvas`: these are **terminal artifacts**, not raw material
for the 2-pass pipeline. The companion authoring path (`inbox-author` skill,
spec 026, shipped) can compose `.base`/`.canvas` and write them into the inbox for
the user's direct use — dashboards, canvases — finished products, not notes to be
triaged, linked, or moved.

The lifecycle is 100% frontmatter-driven: every managed doc carries a `tomo:` block
(`lib/doc_frontmatter.py`) whose `state` field drives the state machine
(`captured` → `pending-approval` → `approved` → …). `.base` is YAML and `.canvas`
is JSON — neither carries (nor should carry) a `tomo.state`. So they structurally
cannot enter the state machine without a sidecar-metadata scheme, which would be a
large change contradicting the "terminal artifact" stance.

**Decision (2026-07-18, issue #93):** keep them parked. The producer is shipped but
opt-in and not yet writing artifacts at scale, so no documented trigger has fired.
Rather than surface them, the deliberate skip is now DOCUMENTED at the code site and
PINNED by a test (`test_inbox_triage.py::test_mixed_file_types_partitioned_correctly`
asserts `.base`/`.canvas` are excluded) so a future reader never mistakes it for a
silent bug. **Revive** (surface them informationally, or design a metadata scheme)
only when `.base`/`.canvas` genuinely land in inboxes at scale and users need `/inbox`
to acknowledge them.

## garden-audit gates on markdown Approved OR wire approved:true (Tomo-Editor Q1, 2026-07-22)

WHY the garden-audit branch now caches the wire sibling FIRST (into `garden_wire_cache`), then gates
`approved = bool(_RE_APPROVED.search(body)) or _wire_approved(garden_wire_cache)`: the Tomo-Editor
works from the JSON (Hashi's channel), so it flips a top-level `approved: true` in the wire instead
of ticking the markdown box. Reading only the markdown would leave an editor-approved doc stuck in
`pending`. `_wire_approved` reads the cached wire's top-level flag; absent/unreadable → False, so
`.md`-only users are unaffected (back-compat). The sibling is cached once and REUSED in the approved
branch (no double fetch). Pinned by `test_inbox_triage.py::TestGardenAuditApprovalGate` (markdown-only,
wire-only, neither). NOTE: this supersedes the markdown-only gate below for the WHETHER-picked-up
decision — the `approved:true`-forces-JSON-path routing itself lives in `garden-audit-parser`.

## garden-audit gates on a top-level Approved box (ADR-1 revised, 2026-07-21)

WHY the garden-audit approval branch is `approved = bool(_RE_APPROVED.search(body))`
rather than an unconditional `True`: ADR-1 originally accepted every pending-accept
garden-audit doc unconditionally (the wire digest was the only edit signal). The live
retest reversed that — the user wanted a document-level review gate, like suggestions.
garden-audit now reuses the exact same `_RE_APPROVED` top-level `- [x] Approved` pattern
as suggestions/suggestions-fan; an unticked doc stays `pending-accept` and is never routed
to `approved_garden_audits[]`. Per-finding Apply ticks + the wire still choose WHICH fixes
apply (garden-audit-parser, Pass-2); this branch only decides WHETHER the doc is picked up.
Pinned by `test_inbox_triage.py::TestGardenAuditAsUpstreamType::test_unticked_garden_audit_stays_pending`.

## wire_cache_path is set unconditionally (spec 030 two-artifact split, 2026-07-21)

WHY the garden-audit branch sets `entry["wire_cache_path"]` UNCONDITIONALLY (to the cached
path, or `null` when the sibling is genuinely absent) rather than only when the sibling
exists: the wire is now the STRUCTURE source, always read by `garden-audit-parser` and joined
to the markdown decisions by F-id — so the synthesis-conductor must ALWAYS pass `--wire`. The
render always writes the wire sibling, so this resolves to a real path in normal operation; a
`null` only occurs for a malformed doc with no sibling, and the parser then degrades to empty
`confirmed_items` (warn, no crash). The routing-plan schema types `wire_cache_path` as
`["string", "null"]` for garden-audit to allow the rare null. Pinned by
`test_entry_carries_real_wire_cache_path_when_sibling_present`.

WHY this depends on the vault FILENAME convention (2026-07-21 fix): `_cache_wire_sibling`
derives the wire as `report_vault_path[:-3] + ".json"` — the report's `.json` sibling. The
agent must therefore write the wire as `<ts>_garden-audit.json` (the `.json` sibling of
`<ts>_garden-audit.md`), NOT a `garden-audit-wire-<epoch>.json` name. Before the dated-filename
rename the agent wrote `-wire-<epoch>.json`, which was never the sibling → the wire was never
found → the "resolves in normal operation" claim above was FALSE and the whole apply path
silently no-op'd. The rename to the dated inbox convention makes it true; `_cache_wire_sibling`
itself was NOT changed (the rename aligns to what it already expects). Pinned by
`test_wire_is_report_json_sibling_by_convention`.

## Attachment detection/resolution, and why the resolved map is a FILE (spec 031)

WHY `build_attachment_index` (Step 2b) was ORIGINALLY a second, independent `listDir`
call (spec 031): the partition listing (Step 1) was shallow — direct children only —
and existed to bucket inbox files by type, while resolving an embed correctly requires a
RECURSIVE view of the whole inbox subtree, since the observed real-world case is a note in
one subfolder embedding an attachment in another (`100 Inbox/Places/note.md` →
`100 Inbox/Images/karte.jpg`). Widening the partition call would have changed its depth
semantics for every existing caller, so a separate call kept both contracts unchanged at a
cost of exactly one extra call per run, independent of note or embed count.

WHY it is now ONE shared listing (spec 034, ADR-3, 2026-09-06): that "changed depth
semantics for every existing caller" objection was the whole POINT of spec 034 — making
discovery recursive is the feature, not a side effect. Once the partition recurses too,
the two calls fetch byte-identical data, and the second one is pure waste.
`discover_files` makes the single call and returns the raw listing (folders and every
suffix included, deliberately — `build_inbox_index` does its own filtering);
`build_attachment_index` takes that listing instead of a client. Base Kado calls fall
3 → 2. The precondition was spec 034 T3.1: the two consumers used to disagree about what
a `listDir` entry naming a file is, and had to be unified on `is_file_entry` before they
could safely read the same input.

WHY the attachment index no longer fails open on a `KadoError` (also spec 034 ADR-3):
while the index had a listing of its own, losing it cost only attachment resolution — the
partition had its own call and the run carried on degraded. That call is now the run's
ONLY inbox listing, so losing it leaves no partition either. Degrading to an empty listing
would report an EMPTY INBOX rather than an outage — strictly worse than failing, and
invisible to the user. So the error propagates and `main()` exits 1, exactly as the
partition's own listing failure always did. Pinned by
`test_kado_error_on_the_listing_aborts_the_run` and
`test_kado_error_on_the_listing_exits_1_rather_than_reporting_an_empty_inbox`.

WHY recursion does NOT change the `#93` partition: that decision is by SUFFIX — a `.png`
is a terminal artifact outside the frontmatter-driven lifecycle wherever it sits. Recursion
changes WHERE files are found, never WHAT counts as an item, so a subfolder `.png` is
classified exactly as a root-level one. Pinned by
`test_subfolder_png_is_classified_exactly_as_a_root_png`, which asserts both in the same
run so the test states the invariant rather than two separate facts.

WHY embed extraction (Step 2c, `resolve_inbox_attachments`) calls
`client.list_notes(inbox_path, fields=["links"])` rather than
`lib.attachment_index.extract_attachment_embeds`'s regex, reversing the
original SDD's ADR-2: ADR-2 assumed the regex could run "on bodies the
pipeline already has" — but `inbox-triage.py` never reads a note's fresh body
for any of the notes it triages; only the per-item analyst SUBAGENT does, and
ADR-2 deliberately keeps embed detection out of the analyst (deterministic,
testable without an LLM in the loop). So the regex had a correct
implementation with nowhere in this process to run it against real data.
`list_notes(fields=["links"])` needs no body at all — Kado's own
metadataCache already discriminates `kind == "embed"` from a plain link
(including cases a regex cannot see, like a fenced code block containing
`![[x.jpg]]`) — so it became the actual extraction path once that gap
surfaced. `attachment_index._is_attachment_target` and
`_strip_alias_and_anchor` are reused as-is to classify and clean each
`list_notes` target; `extract_attachment_embeds` itself keeps zero callers in
the pipeline but remains a correct, tested library function (see
`docs/tomo/scripts/lib/attachment_index.md`).

WHY the resolved map (`attachments[]` + `unresolved_embeds[]` per source path)
is written to a sibling file, `<output_dir>/resolved-attachments.json`, rather
than attached in-memory to a `routing-plan.json` entry:
`inbox-triage.py` and `suggestions-reducer.py` are SEPARATE PROCESSES,
invoked as two independent script runs by the orchestrator — there is no
shared Python heap to pass a data structure through. The reducer never reads
`routing-plan.json` at all (zero references, verified), and even if it did,
`routing-plan.json`'s `fresh_sources[]` is scoped by NEWNESS, not by "has
attachments" — the reducer processes every DONE stem from `state.jsonl`,
which on a Pass-2 or later re-run is a different stem set than whatever was
"fresh" on the run that first resolved the embeds. Keying the hand-off to
`fresh_sources` would silently drop attachments for items that were new on a
PRIOR run. A dedicated, path-keyed file that both processes independently
open and close is the only channel that actually crosses the process
boundary correctly. **Two agents independently reached for
`routing-plan.json` as the join point before this was pinned down** — if a
future refactor considers passing this in-memory again, there is no shared
process on the other end to receive it. The reducer-side half of this
contract (how `merge_resolved_attachments` consumes the file, and why by
path rather than by stem) is documented in
`docs/tomo/scripts/suggestions-reducer.md`.

## Suggest-before-approve gate (garden-audit, 2026-07-24)

WHY the garden-audit branch now clears `approved` when `_garden_suggest_pending(body, wire)` is true:
a user can tick "Suggest targets" AND approve in the same pass, but applying then silently skips the
candidates they explicitly asked for. The gate is MAINLY for the .md-only path — a Hashi editor
blocks approve itself using the top-level wire `suggest_pending`, but a markdown-only user has no
such block. Two detection channels (either → pending): the wire's top-level `suggest_pending: true`
(editor), and a markdown `- [x] Suggest targets` block carrying no `Pick one` pick list / no
`No suggestions found` note (--suggest hasn't enriched it). When pending, triage logs a clear reason
and leaves the doc in pending-approval; once `--suggest` runs, the signal clears and it applies on the
next /inbox.

## Audio pairing keys on folder + stem, not stem alone (spec 034, T3.3)

WHY `check_audio` compares `(containing folder, stem)` pairs instead of bare stems
(v0.34.1): spec 034 / T3.2 made inbox discovery recursive, so a note like
`100 Inbox/Archive/memo.md` is discovered for the first time. Before this fix,
`md_stems` was built by dropping the folder entirely, so that unrelated Archive
note satisfied a root-level (or any other folder's) `memo.m4a`, `check_audio`
returned `False`, and `has_audio` (which gates the `transcribe` routing decision
directly) silently skipped transcription. The user drops a voice memo, a namesake
note exists anywhere else in the tree, and the transcript never appears — no
error, no explanation. Before T3.2 this was unreachable; after it, reachable on
any inbox with subfolders.

Only the audio-side stem is run through `sanitize_stem` before comparison; the
markdown side stays raw. This asymmetry is deliberate, not an oversight — Obsidian
already forbids the offending filename characters (`:` etc.) in note filenames,
while a recorder happily produces them (e.g. `Rec 2026-01-02 14:30.m4a` pairs with
`Rec 2026-01-02 14-30.md`). **Do not symmetrise or drop this sanitisation** — audio
to transcript sibling matching has already broken here once on exactly a raw `:`
vs `-` mismatch, and the consequence was an infinite transcribe loop.

## Force-Atomic items are resolved to their own note (spec 034, T4.1)

WHY `_extract_fan_items` / `_extract_fan_items_from_wire` resolve a path at all
(v0.35.0): `force_atomic_items[*]` is consumed by
`force-atomic-handling/SKILL.md`, which dispatches `inbox-analyst` against the
note the checkbox names. It used to rebuild that path as `<inbox_path>/<stem>.md`
— correct only while the inbox was flat, and a file that does not exist for every
subfolder note once discovery went recursive. The path now comes from here, where
the run's inbox listing is in scope, instead of being guessed at the far end of
the pipeline.

WHY `_resolve_fan_note` calls `attachment_index.narrow_candidates` instead of
narrowing for itself: these are the same problem (a wikilink that may or may not
be path-qualified, resolved against one listing), and a second derivation of one
rule is how PRD Business Rule 9 gets violated. The first version of this fix DID
hand-copy the rule, and it drifted inside the same commit — the copy stripped the
alias and the heading anchor but not the block anchor, so `[[Dresden^abc123]]`
failed against an index that plainly contained `Dresden.md`. Three copies existed
at that point (`resolve_attachments`, `_candidate_count`, `_resolve_fan_note`);
all three now route through the one helper. Sharing it also means the resolver
accepts the path-qualified `[[100 Inbox/Places/Dresden|Dresden]]` form T5.1 will
start emitting, for free.

WHY the `.md` suffix is a parameter of the shared helper rather than something
this site appends first: a note wikilink omits the extension, a file embed
carries it, so the two callers genuinely differ — but only in that one input.
The ORDER (strip the alias and anchors, THEN append) is part of the rule, not
part of the caller: appending first would search the index for
`Dresden|Alias.md`. Putting `default_extension` inside `narrow_candidates` keeps
that ordering in the one place that owns it.

WHY zero matches and two matches both decline rather than pick: with two
same-named inbox notes, `Source: [[Dresden]]` genuinely does not say which one is
meant, and first-match-wins would silently rebuild the collision this spec exists
to remove — writing a proposal from the wrong note's content. PRD Business Rule 7
governs: decline rather than choose. Zero matches means the note is gone (moved,
renamed, consumed), and inventing a path for it is where this defect started.

WHY the decline is printed to stderr with the `[triage]` prefix rather than
dropped: an approved item that is never built, with nobody told, is the same
class of defect as building the wrong one. The line names the review document,
the reference and the candidate count, so the user can rename a note or
path-qualify the link. Same channel, same prefix as the unresolved/ambiguous
attachment-embed reports above.

WHY the wire path prefers a suggestion's own `item_key` over resolution:
`suggestions-wire.schema.json` already requires it, and it is exact — two
suppressed suggestions sharing a stem stay two items, where any stem-keyed join
would collapse them. Only a daily `log_entries[]` entry, which carries just
`source_stem`, needs resolving; it joins to a suggestion of that stem when
exactly one exists (keeping #165's invariant that the daily-log path and the
suggestion path yield one identity) and falls back to the listing otherwise.
Deduplication moved from the stem to the resolved path for the same reason.

## The Run's Kado Cost Is Observed, Never Declared (spec 034 T6.1)

`_count_kado_calls` used to open with the literals `2 + 7`: two base calls (the
one recursive listDir plus the `listNotes(fields=["links"])` embed extraction)
and seven `search_by_frontmatter` queries. Both now come from the client's own
round-trip counter (`kado_client.observed_call_count`).

WHY the literals had to go: T6.1 writes the base figure into a permanent cost
history, and a history whose source is a constant records the intent, not the
behaviour. The Phase-3 gate proved it — with a second base listing reintroduced
by hand, the fake client recorded 3 base calls while the estimator still
printed `kado_calls=9`. The `7` is exactly as exposed: `query_frontmatter`
makes seven unconditional calls, and nothing tied the formula to that number.

WHY a dedicated counter on `KadoClient` and not `_req_id`: `_req_id` is a
JSON-RPC request identifier whose meaning the client does not own, so keying a
permanent record to it breaks silently the moment anything else increments or
resets it. `_call_tool` is the sole choke point every read, write, search and
graph-audit passes through, so nothing can escape the count.

WHY three snapshots rather than one read at the end: the counter is one
lifetime total across `discover_files` → `resolve_inbox_attachments` →
`query_frontmatter` → per-item reads, and a running total cannot be decomposed
after the fact. Reading it once yields one number where the history's schema
needs two. `_calls_between` closes out the base after
`resolve_inbox_attachments` and byFrontmatter after `query_frontmatter`, and
both ride out on `TriageState` — the same shape, for the same reason, as
`tag_handler_reads` and `wire_sibling_reads`.

WHY a client that keeps no count leaves both at 0 rather than raising: an old
fake, or any compatible client, must produce an unmeasured run, never a failed
one.

## `DOWNSTREAM_COST_ENTRY_ACTIONS` — the Guard That Fails Loudly

Every triage run appends exactly one cost-history entry. `suggest` and
`fan-resolve` defer theirs to `suggestions-reducer.py`, which runs *after*
triage has written `routing-plan.json` — the destination-folder counts do not
exist yet when triage finishes, and the reducer is the process that measures
them.

WHY the guard is named and asserted rather than implied: every other plumbing
gap in this task no-ops silently. This one **double-appends** — an incomplete
entry from triage, then the real one from the reducer — so the test asserts a
`suggest` run produces exactly one entry, not two.

WHY `idle` records at all: an idle run still spends its base and byFrontmatter
calls, and a history that omits them cannot show what idling costs.

WHY `metrics` gained `item_count` and `base_kado_calls`: the reducer reads both
back out of `routing-plan.json` rather than re-deriving its own, so `suggest`
and `idle` cannot end up counting different things.

## `check_audio` Pairs by `nfc_lower`, Not `path_key` (spec 039 W7)

WHY folder and stem compare under `lib.vault_paths.nfc_lower` (NFC, then
`.lower()`): a macOS recorder may name the audio file in NFD while the
transcript note is stored NFC. Compared raw, the pair never matches and the
audio is re-transcribed on every run, so normalisation is needed.

WHY `.lower()` and not the `path_key` casefold used for target comparison
elsewhere: transcript pairing must match the voice tools' exact-path view up to
normalisation and case. `voice-transcribe` and `voice-precheck` compare exact
sanitized paths, so `casefold()` would pair `Straße.m4a` with `Strasse.md`,
skip the transcription, and leave the audio with no transcript the voice tools
recognise. The asymmetry that only the audio stem is passed through
`sanitize_stem` is unchanged.

## `--pass1`/`--pass2` Are Aliases of `--force-pass1`/`--force-pass2` (spec 039 T6.3, v0.40.0)

WHY: `/inbox` forwards the owner's flags to this script unchanged
(`inbox-triage.py $ARGUMENTS`), so the script must accept the words the owner
types. `--pass1`/`--pass2` are second option strings on the existing arguments
(same `dest`), and the legacy `--force-pass1`/`--force-pass2` spellings keep
working for tests and any caller that already uses them.

Live run 2026-10-13: the command used to make the model translate
`--pass2` into `--force-pass2`. The model dropped `--force` from
`/inbox --pass2 --force`, because the name `--force-pass2` reads as "pass 2
plus force". Without `force_all`, `determine_action` respects coverage and an
already-rendered doc routes to `idle`, so the before-apply remedy that spec 039
prints in every withheld-attachment line did nothing. Removing the
translation removes the step where a model can err; this is chosen over a
STRICT block because it is deterministic.

The option name `--force-pass2` is a misnomer kept only for compatibility: it
is NOT "pass 2 with force" -- it is coverage/drift-respecting. Only `--force`
ignores coverage. An unknown flag is rejected by argparse (exit 2, usage on
stderr, no `routing-plan.json`).

The `--pass1` help text was "Force suggest action" until v0.40.1, which promised
a force the flag never gave since the alias change; it now reads "Run Pass 1
(suggest), coverage/drift-respecting", matching `--pass2`. Pinned by
`test_pass1_help_does_not_promise_a_force`.

## Review documents are skipped before any read (spec 045 ADR-10, v0.41.0)

`/review` (spec 045) keeps its open state in the vault as an inbox document
with `tomo.doc_type: review` and the states `pending-approval` → `approved` —
the same states the suggestions and moc-proposal documents use. `/inbox` must
neither classify nor apply it (PRD F4-AC6), and the periodic note `/review`
writes while its instruction set waits (`rendered-note`/`pending-move`) must
not surface as a new source (PRD F5-AC4).

WHY the existing states and not a new one: `pending-accept` falls back to
`moc-proposal` in the pending loop (`_get_doc_type(doc) or "moc-proposal"`),
so a review document stamped that way would be read and matched for an Accept
box; a brand-new state is in no `query_frontmatter` bucket, so the document
would land in `compute_new_sources` as a fresh item. Reusing
`pending-approval`/`approved` puts the document into buckets triage already
excludes from discovery, for free.

WHY a filename rule and not a frontmatter read: Kado's byFrontmatter returns
`frontmatter: {}`, so inside the buckets every doc_type comes from
`_get_doc_type`'s filename fallback. The review document's stem ends with
` Review` (`2026-W13 Review`, `2026-03 Review`), so `_get_doc_type` maps that
suffix to `review`. The rule is a space-suffix, unlike the `_suggestions`-style
underscore suffixes, because the review document's name is the period label
the user reads in Obsidian. It costs no Kado call (ADR-10: no extra query in
triage). The rule only ever sees hits from the Tomo-stamped buckets — a user's
own `Book Review.md` with no `tomo` block is in no bucket, never reaches
`_get_doc_type`, and stays a new item.

WHY the skip sits before `read_note`: the pending loop reads every tagged
document's body to scan its approval box and caches it. A review document has
no box triage understands, its body is the user's editing surface, and caching
it would add a manifest entry nothing consumes. `_get_doc_type` tags it
`review` and the pending-approval loop `continue`s silently — no read, no
cache, no `pending_approval` entry, no warning, and the run's call counters are
the same as without the document. The `approved` bucket already reads only
`suggestions`/`suggestions-fan` under `--pass2`, so an approved review document
is skipped there without a new branch.

Trade-off (ADR-10): a review document the user renamed away from the ` Review`
suffix gets the existing "unknown doc_type" warning and is skipped — harmless,
and `/review` still finds it by frontmatter. `pending-accept` is left alone:
Tomo never stamps a review document with that state.

Pinned by `tests/test_inbox_triage_review_skip.py`.

## Force Atomic Note Is Not Looked for in the Text of a Tag Handler (spec 052 T5.5, v0.41.3)

WHY: such a text can hold a line like `- [x] Force Atomic Note works again`. It counted as the tick of the last entry
above it, and Pass 1 made a second document. The section is left out by the function the parser uses, see
`docs/tomo/scripts/lib/tag_handler_doc.md`.

WHY only the first `Approved` box counts (v0.42.0): see `docs/tomo/scripts/lib/suggestion_md.md`.

WHY the box `Force Atomic Note` is read by the rule of the parser (v0.42.1, since v0.42.2 `decided`): triage had a pattern of its own. It
took `Force Atomic Note works again` for the box, and the parser did not. Pass 1 then made a second document, and Pass 2 dropped its
note. `Force Atomic` alone was the other way round. Which of the two is right with more words matters less than that both say the
same. See `docs/tomo/scripts/lib/suggestion_md.md`.

## The Inbox Folder Is Checked Before Kado Is Contacted (#340)

WHY: without a usable `concepts.inbox` there is nothing to triage, and the
earlier code went on with `/`, the whole vault. `resolve_inbox_path` now raises
and `main` exits 1 before it creates a Kado client, so no listing can start and
no `routing-plan.json` is written. `/inbox` already shows stderr and stops on a
non-zero exit. Rule and wording: [lib/inbox_setting.md](lib/inbox_setting.md).
