# WHY: suggestion-parser.py

> Rationale for decisions in `tomo/scripts/suggestion-parser.py`.
> The script parses an approved Tomo suggestions document (the markdown the user
> ticked `[x] Approved` on) and emits `parsed-suggestions.json` — the list of
> confirmed items + per-action decisions that `instruction-render.py` consumes.
> It also reconciles the Force-Atomic-Note (FAN) resolve doc back into the same
> confirmed-items stream.

## N atomic blocks per source — C3 (F-41, XDD 016, ADR-8)

WHY this matters: F-41 makes one inbox item able to produce N atomic notes (one
per conceptual thread). The reducer renders those N atomics as N independent
Accept blocks under a SINGLE `### SNN` source heading (OQ5 → per-item blocks,
source visible in each). The parser is the first downstream consumer that has to
honour that cardinality, and it had two distinct N=1 traps.

WHY an intra-section split, not just a dict→list change: `split_into_sections`
splits the document only on `### SNN` headings. Because the renderer keeps all N
atomic blocks under ONE heading, a naive `parse_section` would walk every line of
that section and let the LAST `**Suggested name:**` / `**Source:**` pair win —
silently dropping atomics 1..N-1. So the fix is two-layered: the parser must
first split a single section's lines into N per-block items (detected by the
repeated `**Source:**` / `**Suggested name:**` boundary markers the renderer
emits), each carrying the shared `source_path`. A single-block section (the
overwhelming common case) yields exactly one item, byte-identical to pre-F-41
output (CON-2 regression gate).

WHY `sections_by_stem` became `dict[str, list[dict]]`: even after the intra-
section split produces N items, the old `sections_by_stem[stem] = item`
assignment overwrote on the second item sharing a stem — the same silent N-1
loss one level up. Keying the map to a LIST and appending (`setdefault(stem,
[]).append(item)`) is the minimal change that preserves all N. `source_stem`
(ADR-4) is the grouping key: every atomic now carries its origin item's stem
explicitly, so the parser can group N atomics back to one source without
inferring it from the note path (which is ambiguous once N>1).

WHY a stem is lowercased before matching (`_stem_of`): `source_path` and
`source_stem` arrive from different producers (renderer-emitted markdown vs
analyst JSON) with inconsistent casing. Normalising to lowercase before using the
stem as a dict key prevents the same origin splitting into two buckets — which
would re-introduce a partial collapse by the back door.

## FAN resolve doc — N entries per source — C4 (F-41, ADR-8, T4.2)

WHY the same dict→list fix applies to the resolve doc: the Force-Atomic-Note
subflow (XDD 012 / F-33) lets the user tick "Force Atomic Note" on a log_entry
the analyst judged sub-worthy. When that source is multi-thread, the resolve doc
now carries N atomic proposals under one heading — exactly the same layout as the
primary suggestions doc. `resolve_sections_by_stem` had the identical scalar-
overwrite trap (`resolve_sections_by_stem[stem] = item`) and gets the identical
fix: `dict[str, list[dict]]`, append, and the Force-Atomic reconciliation loop
iterates the list rather than reading a single `.get(stem)` scalar.

WHY this is a separate collapse point from C3 (not "fixed for free"): the primary
doc and the resolve doc are parsed by two different code paths over two different
input files. Fixing the primary path leaves the FAN path silently dropping
threads 2..N — exactly the bug the C3/C4 split in the survey caught. Both paths
must promote every not-already-confirmed block per stem, so the
confirmed-items stream can contain multiple entries sharing one `source_path`;
downstream (render) keys per-entry, never per-stem.

## Version 0.10.0

WHY: Bumped for the F-41 C3/C4 cardinality changes (intra-section split,
`sections_by_stem` / `resolve_sections_by_stem` → `dict[str, list[dict]]`, FAN
resolve N-entry parsing). `update-tomo.sh` skips unchanged versions silently —
the bump is required for the edit to ship to the Docker instance.

## Pass-1 placement anchor → Pass-2 apply (spec 022/023)

WHY `candidate_mocs: [{path, anchor}]` is emitted per checked MOC: the Pass-1
LLM resolves an insertion anchor for each pre-checked thematic MOC
(`candidate_mocs[].anchor` in the item-result — heading/callout/line + placement
+ new_section). That decision was dropped between Pass-1 and Pass-2, so applied
links silently fell back to instruction-render's `_pick_anchor` heuristic
(FPT → "Core Concepts" instead of "Thinking Frameworks"; Beppu collapsed to a
`[\!blocks]` callout instead of a new `## Japanische Geographie` section). The
parser now re-attaches the anchor so `instruction-render._build_link_to_moc_actions`
→ `_find_candidate(item, parent_stem).get("anchor")` stamps the real decision.

WHY "BOTH" (doc-JSON default + Placement-line override): the rendered
`**Placement:**` line IS the anchor by default, so reverse-parsing it
(`parse_placement_line`) round-trips to the same anchor when unedited and yields
the user's edit when changed. The structured doc-JSON anchor
(`load_doc_anchor_map` over the reducer's `suggestions-doc.json`) is the fallback
when the line is the last-resort "under the note title" form or otherwise
unparseable — it also carries `new_section`/`alt_headings` the line can't fully
express. Override wins; default fills the gap. `_bind_candidate_anchor` is the
single precedence point.

WHY each checked MOC binds to the FOLLOWING Placement line (not a single
per-item line): `moc_link_line` renders checkbox + its own Placement (+ Other
sections) per candidate, so a multi-MOC item has N interleaved blocks. The
parser tracks `pending_moc` and binds the next `**Placement:**` to it; the
`placement` / `other sections in this moc` field keys are skipped so they do not
close the MOC checkbox region (which would misread the next `- [x] [[MOC]]` as a
Decision box).

WHY `--suggestions-doc` defaults to the sibling / `tomo-tmp/suggestions-doc.json`
and fails open: the conductor invokes the parser with only `--file <cache>`; the
structured doc always lives at `tomo-tmp/suggestions-doc.json` relative to the
instance cwd. An absent/unreadable doc → empty map → Placement-line parsing
alone (back-compat), never a crash.

## Version 0.11.0

WHY: Bumped for the spec 022/023 placement-anchor threading (`candidate_mocs`
on confirmed items, `parse_placement_line`, `load_doc_anchor_map`,
`--suggestions-doc`). `update-tomo.sh` skips unchanged versions silently.

## Tag-handler Keep-source extraction (v0.17.0 → label updated v0.19.0)

WHY a second extractor instead of a tuple return: `parse_tag_handler_groups`
already has many callers (production + tests) that depend on its `list[str]`
contract. Rather than churn them all, the section is walked once by a shared
private `_walk_tag_handler_decisions` that yields `(group_id, approved,
keep_source)` per block; the existing `parse_tag_handler_groups` and the new
`parse_tag_handler_keep_source` are thin filters over it. Additive, no contract
break (the project is near-MVP — additive-only on hot paths).

WHY keep_source is reported independent of approval: only an approved group has a
paired `delete_source` to suppress, so a stray keep-source tick on a skipped
group is harmless downstream. The output key `tag_handler_keep_source_group_ids`
feeds instruction-render's delete branch 4.

WHY the label match changed from `"keep origin"` to `"keep source"` (v0.19.0,
spec 027 / ADR-4): the rendered checkbox label was renamed from "Keep origin" to
"Keep source files" for vocabulary consistency. The matcher uses substring match
(`"keep source" in label.lower()`) so "Keep source files" resolves correctly.
Both the atomic and tag-handler parsers now use the same substring.

## Atomic keep_source label update (spec 027 / ADR-4, v0.19.0)

WHY the atomic checkbox matcher (parse_section line ~410) was updated from
`"keep origin" in text_lower` to `"keep source" in text_lower`: the rendered
per-atomic decision block now emits "- [ ] Keep source files" instead of
"- [ ] Keep origin". The old match silently produced keep_source=False for any
checked "Keep source files" box, which would have deleted sources the user
explicitly asked to keep — a silent data-loss bug. The "Delete source" branch
(line ~412) is intentionally unchanged; the skipped-items delete_source flow is
separate and still round-trips.

## Per-item Force Atomic on suppressed light blocks (#88, v0.18.0)

WHY a per-item `force_atomic` parse path: pre-#88 the only Force-Atomic checkbox
was rendered under a daily `log_entry`, and the reconcile gathered force-atomic
stems exclusively from `daily_updates[].log_entries[].force_atomic_note`. A
suppressed low-worthiness item has a `log_link` or no daily at all, so its escape
hatch was unreachable. `parse_section` now reads a section-level "Force Atomic
Note" checkbox into `result["force_atomic"]`.

WHY route section-level force-atomic to `pending_fan_resolutions` (branch c), not
direct promotion (branch a): the light block carries no template / location / MOC
— promoting the parsed section would create an incomplete atomic. Routing to the
resolve subflow rebuilds the full atomic from source, identical to the
daily-log_entry path. The section pass runs AFTER the daily loop so `already_in` /
`seen_pending` de-dup, and the stem is dropped from `skipped_items` (it is being
force-atomic'd, not skipped).

## audio_peer: second-wikilink extraction from the Source set line (spec 027, v0.20.0)

WHY `audio_peer` is extracted by finding the SECOND wikilink in the `**Source:**`
value via `RE_WIKILINK.findall(val)` rather than a dedicated regex or a separate
field: the reducer renders the voice source set as `[[transcript-stem]] + [[audio.m4a]]`
— two wikilinks in one `**Source:** ` line. `RE_WIKILINK` (already defined) is the
canonical wikilink extractor used throughout the parser. `findall` gives all
matches; index 0 is the transcript stem (existing `source_path` behaviour,
unchanged), index 1 is the audio peer basename. A dedicated regex would duplicate
`RE_WIKILINK`'s semantics for no gain.

WHY the audio peer is stored as the BASENAME (e.g. `"recording.m4a"`) and not the
full vault-relative path: the rendered wikilink contains only the basename — the
reducer intentionally strips the directory when building the `[[wikilink]]` (rsplit
path). The parser cannot reconstruct the directory from the suggestions doc alone
(the inbox path is known only at render time, not parse time). The basename is
sufficient because `_build_move_note_actions` inbox-joins it to a full path before
the action is emitted — the same join logic used for `source_inbox_item`.

WHY `audio_peer` must be included in the explicit `confirmed_items` projection dict
(the `{...}` literal at the `confirmed_items.append(...)` call): the parser's
`result` dict is NOT passed through directly — the projection dict enumerates every
field that reaches the output JSON. Any new field on `result` that is omitted from
the projection is silently dropped. `audio_peer` was added to both `result` defaults
and the projection to ensure it survives to `instruction-render.py` as intended.

## Wire precedence is whole-document, never per-field (ADR-026)

WHY this section exists at all: until 2026-10-03 the runtime file carried a section
comment above `load_changed_wire` saying the opposite — that the JSON is "authoritative
for the fields it carries … and is applied as an override on top of the markdown parse."
That describes a pre-ADR-026 override model which the code does not implement, and it sat
roughly 2400 lines above the branch that does. It was not harmless: while writing spec
038's user documentation (T5.1) the implementer produced the sentence *"the editor's
values are what Pass 2 uses for anything you changed there — not the markdown"*, which
reads as a paraphrase of that stale comment, and spec compliance caught it as a FAIL.
A wrong comment in a runtime file propagated into shipped owner-facing prose in one step.
The comment was corrected rather than deleted, and the model it got wrong is recorded
here so the next reader has somewhere authoritative to check.

WHY whole-document rather than per-field: the gate is a digest, not a field diff.
(Since v0.55.0 there is a second reason to take the wire: the page carries Hashi's mark, see `lib/hashi_page.md`.)
`load_changed_wire` compares a recomputation over the editable payload against the
embedded `emit_digest` and can therefore answer exactly one question — *was this edited
at all* — never *which fields were edited*. There is no per-field provenance on the wire
to merge against, so "override the touched fields" is not a thing the data supports.
Given that, the design takes the only other coherent option: the edited wire becomes the
sole source and `build_from_wire` rebuilds everything. The call site says it outright —
"the SOLE authoritative source … No mixing" — and the control flow enforces it, because
the branch `return`s before the split-and-parse block that reads the markdown ever runs.

WHY the owner-visible consequence is worth stating plainly: save a run in the editor, then
edit that same run's markdown, and the markdown edits are discarded in full — including
decisions never touched in the editor. That is not a defect of this design, it is its
cost, and it is the reason `docs/workflows/inbox.md` carries a "Two surfaces, one rule" callout
rather than leaving the rule to be inferred. PRD/S1 of spec 038 exists for this.

WHY the companion flow's both-or-neither rule is this same ruling one level up: the
mechanism is in "Companion merge from two wires" below — do not restate it here. What that
section does not say is why the fallback is right and what it costs. Merging one edited
wire against a stale sibling would apply the sibling's old values as if current, which is
worse than ignoring the edit outright, so the fallback is the no-mixing rule holding at
document scope rather than field scope. Its cost lands on the owner: a run they saved in
the editor is overridden by the markdown, and that is reachable through ordinary use, since
the fan document is one the owner approves like any other. Recorded in
`docs/XDD/backlog.md` under "A saved editor run is discarded when its sibling fan document
was not also saved", with the three candidate fixes, why each costs something, and the
measured fact that the branch has no test anywhere in the suite.

WHY the fallback cases are deliberately indistinguishable to the caller: `load_changed_wire`
returns `None` for four different situations — no path given, unparseable JSON, a
`schema_version` that is not the current schema's, and a digest that still matches on a page
without Hashi's mark. All
four mean the same thing operationally ("use the markdown"), and collapsing them into one
return value is what lets the caller stay a single `if`. Three of the four are reported on
stderr, each with its own line, so the distinctions are not lost. This matters for tests: a
hand-built fixture that hardcodes a version drifts the moment the schema moves and silently
takes the markdown path, which is why convergence tests build wires through
`build_wire_payload` and assert the positive stderr line rather than trusting the absence
of a failure.

WHY "no path given" is the one case left silent: the parser cannot know a wire sibling
ever existed at that vault path — only that `--suggestions-json`/`--fan-resolve-json` was
never passed — so there is nothing true to say about it here. (The sibling half of this
same concern — a wire that WAS passed but came back unreadable for a reason other than
"it doesn't exist" — is not this function's problem: that is the caller's read, upstream in
`inbox-triage.py`'s `_cache_wire_sibling`, and is handled there; see
`docs/tomo/scripts/inbox-triage.md`'s "Wire sibling errors are NOT_FOUND-only silent"
section.)

WHY the digest-match ("unchanged") case gained its stderr line (2026-10-10, found standalone
while running spec 038's T5.3 live validation — not the cause of that run's own failure):
until then it was the fourth silent route, and an owner who changed nothing in Hashi looked
identical on stderr to an owner whose edit never reached the parser at all (wrong
`--suggestions-json` path, wrong run pairing, a sync that never happened). The new line is
deliberately symmetric with the positive "edited wire is authoritative (JSON-only path)"
line emitted at the call site — same prefix, opposite outcome — so grepping one family of
line tells the full story. Purely additive: `load_changed_wire` still returns `None` and the
caller's markdown path is unchanged. Pinned by
`tests/test_inbox_triage_wire_cache.py::test_load_changed_wire_unchanged_logs_markdown_fallback`,
which builds the wire through `build_wire_payload` rather than a hand-rolled dict for the
same hardcoded-version-drift reason as the convergence tests above.

## Companion merge from two wires — build_from_wire_companion (ADR-026)

WHY the companion merge got a JSON-only path (parser v0.24.0): the markdown companion
defers the primary's force-atomic'd items to a fan doc and merges both by parsing the
fan MARKDOWN (`--fan-resolve-file`). Under Hashi the fan is resolved in the WIRE and the
fan markdown is a minimal envelope, so the markdown merge read nothing and silently
dropped every fan resolution — the primary synthesized alone while its force-atomic'd
items stayed stranded as `pending_fan_resolutions`. `build_from_wire_companion` closes
this by COMBINING the two edited wires and running `build_from_wire` once: the fan's ids
are re-namespaced (`F-` prefix, member_ids fixed) so they never collide with the
primary's; the primary's deferred (suppressed+force_atomic) suggestions are dropped and
replaced by the fan's resolved (un-suppressed) versions, so no `pending_fan_resolutions`
survive; proposed MOCs are concatenated (build_from_wire merges same-name across both);
daily_updates + tag_handler_groups come from the primary (the fan has none). Reusing the
single build_from_wire over the union gets member-stem→id binding and cross-wire MOC
membership for free. The parser fires this only when BOTH `--suggestions-json` and
`--fan-resolve-json` are edited wires; a single edited wire warns and falls back to the
markdown merge (mixed markdown/JSON authority across the two docs is unsupported).
Verified on the real Hashi wires: 22 confirmed (21 atomic + 1 MOC), 0 stranded.

## Attachment round trip — four sites, one delimiter bug (spec 031, T3.4)

WHY `attachments` was added to exactly four sites, matching `audio_peer`'s
established pattern site-for-site: the wire projection at the `build_from_wire`
`confirmed_items.append({...})` literal, the markdown-path defaults dict inside
`parse_section`, a new `elif key == "attachments":` branch in the field-line
dispatch chain (alongside `tags`), and the markdown-path projection at the parser's
own `confirmed_items.append({...})` call. Both projection dicts are the
explicit-enumeration silent-drop trap this file already documents for
`audio_peer`: `result`/`w` are never passed through wholesale, so a field present
on either but absent from its literal projection dict never reaches the output —
with no error. The site count was verified by `rg audio_peer
tomo/scripts/suggestion-parser.py` before implementing (four hits, same four line
numbers a hand-derived audit found), not assumed from the plan — this repo has a
standing, repeatedly-observed failure mode where a plan names one site and the code
has two.

WHY `unresolved_embeds` was NOT added to any of these four sites, despite riding
the same analyst contract as `attachments`: it is diagnostic and one-way (see
`suggestions-reducer.md`'s Should-have note) — there is no user decision to
round-trip, so it never reaches `confirmed_items` and needs no parser site at all.
Adding one would have been scope creep with no consumer.

WHY `_parse_attachments` extracts backtick-DELIMITED segments
(`re.findall(r"`([^`]*)`", value)`) instead of splitting the line on `","`: the
renderer emits `` **Attachments:** `path one`, `path two` `` — the backticks are
the actual field delimiter; the comma between entries is incidental formatting, not
a separator the format is built on. Splitting on `,` first, then stripping
backticks, silently fragments any ORDINARY filename that happens to contain a comma
(e.g. `"Screenshot 2026-01-01 at 10.30.15, edited.png"`) into two bogus paths that
do not exist in the vault. Those bogus paths would still round-trip cleanly through
every existing test — the renderer and parser AGREE on the split, they are just
both wrong together — and would ride the manifest into `move_asset` actions with
nonexistent sources; Hashi skips a source that doesn't exist, so the real
attachment silently never moves and the inbox silently does not empty, which is
precisely the failure this whole spec exists to close. This is why a round-trip or
golden test (render → parse → render, or build_from_wire == markdown-parse)
structurally cannot catch this class of bug: both halves of the contract were
written by the same author from the same assumption, so they are consistent with
each other and both wrong. Only a case derived independently of the renderer's own
output shape — a filename containing the format's incidental separator — breaks the
tie. A literal backtick in a filename is a known, accepted, unfixed limitation
shared with the render side (`suggestions-reducer.py` wraps each path in a single
unescaped backtick pair) — not worth an escaping scheme for a character this
specific to fix a case that has not occurred.

## The suppressed-block Force-Atomic path needs branch (b), not just (c) (#165, v0.26.0)

WHY the section-level Force-Atomic loop consults `resolve_sections_by_stem`
before parking a stem, duplicating logic the daily-driven loop above already
has: without it the loop parked unconditionally, and the resolve subflow it
was parking *for* could never complete.

The three-way lookup documented above the daily-driven loop — (a) primary-doc
section, (b) resolve-doc section, (c) neither, so park — was only ever wired
for stems that come from daily-note log entries. `force_atomic_stems` is built
exclusively from `daily_updates[].log_entries[]`. A suppressed low-worthiness
per-item block (#88) has no daily-note log entry, so it never entered that
loop at all and was handled instead by the section-level loop added for #88,
which had (c) and nothing else.

The result was a livelock. Pass 2 parked the stem and generated a
Force-Atomic Resolve doc; the user approved the proposal in it; the next Pass 2
parked the same stem again and regenerated the same doc. Forever. The approved
proposal parsed perfectly and landed in `resolve_sections_by_stem`, where
nothing read it. Worse, the run reported *"you left its Approve box unticked
in the fan doc"* — pointing the user at the one thing that was already correct.

Found by spec 031's T6.5 live validation, which force-atomic'd a suppressed
fixture to exercise the attachment path through the resolve route.

Two things to preserve if this loop is ever reworked:

- **The (c) branch must stay reachable.** Parking is the correct outcome
  the first time round, when no companion doc exists yet, and also when the
  resolve doc's own Approve box is genuinely unticked. Both cases are covered
  by tests; a fix that promotes unconditionally would consume proposals the
  user has not agreed to.
- **`resolve_promoted_ids` is shared with the daily-driven loop** and must
  stay shared. A stem reachable from both loops would otherwise be promoted
  twice, once per loop.

## _promote_entry omitted two fields of the canonical shape (#161, v0.26.0)

WHY `_promote_entry` carries `audio_peer` and `attachments`: it builds its
entry dict field-by-field rather than copying the section, and both fields
were missing from that list while being present in the canonical
confirmed-item shape assembled for a normally-approved section. A promoted
item therefore lost its audio peer and its attachments on the way to
`instruction-render`.

This was filed as a latent defect and became load-bearing the moment #165 was
fixed: wiring branch (b) into the suppressed-block path without this would
confirm the note, file it to its destination, delete the source — and leave
the image behind in the inbox. That is precisely the residue failure spec 031
exists to eliminate, so the two had to land together.

Note the failure mode is silent rather than loud: `instruction-render` reads
`item.get("attachments", [])`, so a missing key degrades to "no attachments"
rather than raising. That is why the test asserts the key is *present and
empty* for an item with no attachments, not merely that the populated cases
work — an absent key would otherwise pass every positive assertion by
accident.

## One derivation function replaces `_stem_of` (spec 034 T2.6, v0.27.0)

WHY `_stem_of` had to go: it lowercased and stripped every `source_path` /
`source_stem` down to a bare filename before using it as a join key —
`sections_by_stem`, `already_in`, `seen_pending`, the `force_atomic_stems`
match in the daily-log loop, and the final MOC-member → confirmed-id binding
all keyed on that bare, lowercased stem. Two notes with the same filename in
different subfolders collapsed to one key at every one of those sites: one
namesake's Force Atomic tick could silently sweep in or suppress the other,
and a proposed MOC's member binding could resolve to whichever namesake
happened to iterate last. Recursive inbox discovery (spec 034) makes that
collision reachable for the first time — a flat inbox can't have two notes
share a name.

WHY one module-level function, not a `main()`-local closure: `_stem_of` lived
inside `main()` purely as an implementation convenience — it has no closure
state. Hoisting `_item_key_of` to module scope makes both call sites
(the daily-log `source_stem` path and the primary/resolve-doc `source_path`
path) provably the same callable, which is the exact invariant #165's fix
depends on (see the section above): if the two paths ever compute identity
differently again, #165's livelock returns in a form the original,
flat-fixture regression test cannot see. `tests/test_034_t2_6_parser_single_
derivation.py` re-proves #165 against a subfolder source for this reason.

WHY the value is now the path verbatim, not a re-derived stem: ADR-1 (spec
034) defines the item key as the vault-relative path, unmodified — no slug,
no hash, no lowercasing. `_item_key_of` just guards `None`/empty and
delegates to `lib.item_key.derive`. A visible side effect: `pending_
fan_resolutions[].stem` and similar internal fields now carry the source's
original casing instead of a lowercased stem — existing tests asserting a
lowercased literal there were updated to match (they were pinning `_stem_of`'s
incidental lowercasing, not a documented contract).

WHY `_stem_lower` is gone (T2.3b): it was a byte-similar duplicate a few
hundred lines above, serving `build_from_wire`'s ADR-026 JSON-only path,
which joined on `w.get("stem")` — the wire's deliberately-bare display stem
(CON-4). T2.6 had to leave it: collapsing it into `_item_key_of` needed the
wire to carry `item_key` first. T2.3b added that projection
(`suggestions-render._wire_note`), so `build_from_wire` now resolves
`member_ids` through `id_to_item_key` and binds them via `_item_key_of`.
With its last three call sites re-keyed, `_stem_lower` had no caller left and
was deleted rather than kept as a second, divergent derivation — the exact
duplication #165 punished.

WHY `confirmed_items` gained a dedicated `item_key` field instead of
`source_path` being overwritten with the path: `source_path` is display text
(ADR-2) and feeds `render_actions`, which emits `source_stem`/`target_stem`
to Hashi. CON-4 fixes those as bare filenames; overwriting `source_path`
would push a path at that emission boundary and break a cross-repo contract.
A separate field lets identity and display coexist —
`instructions-diff.derive_expected` prefers `item_key` and falls back to
`source_path`, so the markdown path (which mints no `item_key`) is unaffected.

## Daily-Entry Identity, Part 1: The Plain-Markdown Path Recovers From the Doc, By Content (spec 034 T5.0; narrowed spec 035 T4.2b)

WHY `enrich_daily_updates_with_item_keys` exists, and why — as of spec 035
F9 — it serves only the plain-markdown parse path now:

A daily-only item — one whose content is fully captured in a daily note —
produces no per-item section, so the rendered document shows it only as a
daily-note entry with a bare display stem. Pass 2 nonetheless emits a
`delete_source` for it, so its identity has to survive somehow. Originally
(spec 034 T5.0) the wire could not carry it at all: the wire's daily entries
were `additionalProperties: false` and the wire is the Hashi Suggestions
Editor's contract, so widening it needed a coordinated cross-repo change —
that change is spec 035 F9, described in Part 2 below. Until then, the key
was recovered from `suggestions-doc.json` (Tomo-owned) on BOTH parser paths:
`main()` did it after `parse_daily_updates`, and the now-retired
`_restore_daily_item_keys` did it after `build_from_wire` (see Part 2 for
its retirement).

The recovery joins on daily-note stem + bucket + the entry's own
discriminating field (tracker name / log content / link target), NOT on
position — and this reasoning still holds for THIS mechanism, which is
exactly why it survives F9 for the plain-markdown path: that path parses
TEXT A HUMAN MAY HAVE HAND-EDITED. A user who deletes a line from the
rendered document shifts every subsequent entry; a positional join across
that edit boundary would silently rebind a surviving entry's key to the
wrong note. Matching on content sidesteps that, because content survives a
deletion elsewhere in the document while position does not. A discriminator
that maps to more than one distinct key is left UNSET rather than guessed —
an absent key falls back to the reconstruction, which may be wrong; a
guessed key names a specific wrong note, which is worse.

## Daily-Entry Identity, Part 2: The Wire Now Carries It, By A Positional Join (spec 035 F9 / T4.2b)

F9 widened the wire itself: `source_item_key` is now required on all three
daily buckets, including `log_links` — the one bucket that had never
carried any identity at all (it does now; see the separate WHY doc note on
the `RE_DAILY_LOG_LINK_LINE` parsing fix this required).
`suggestions-render.build_wire_payload` populates it with
`_join_daily_source_item_keys`, which joins the parsed-markdown daily
buckets **positionally** against the structured `daily_notes_updates` block
that markdown was rendered from.

WHY positional is safe HERE, when Part 1 just said positional is unsafe for
the discriminator-recovery mechanism: the two mechanisms sit on opposite
sides of a human-edit boundary. `_join_daily_source_item_keys` runs inside
ONE render call, joining two things both freshly derived from the SAME
`suggestions-doc.json` in that SAME call — the parsed markdown
(`pm.parse_daily_updates(d["rendered_daily_updates_md"])`) and the
structured source it was rendered from a moment earlier
(`d["daily_notes_updates"]`). No human ever sees or edits either list in
between. Verified by reading `suggestions-reducer.py`:
`render_daily_notes_updates_block` (lines ~730-842) renders every tracker /
log_entry / log_link of every day unconditionally, in list order — no
filter, no dedup, no suppression skips one — and the loop building
`daily_groups` (lines ~1873-2274; the `daily_groups[daily_stem] = {...}`
construction around line 2078 carries its own cross-reference comment now)
only ever appends, never reorders. `parse_daily_updates` recovers the same
entries, from that same rendered text, in that same order. Two entries
sharing an identical discriminating value in the same bucket on the same
day — the exact case Part 1's recovery has to decline — still resolve
correctly here, because position, not content, is what's compared, and
position is exactly what the two sides agree on by construction.

WHY this doesn't quietly reintroduce Part 1's failure mode: "position is an
assumption" is still true here too — it depends on `daily_groups`'s
construction never changing to drop, reorder, or dedup an entry. What
changed is what happens when that assumption is violated.
`_join_daily_source_item_keys` guards length and absence explicitly: a day
or bucket missing from `daily_notes_updates` entirely, or shorter than the
parsed list, raises `ValueError` — naming the day, the bucket, and a
metadata-only locator (never `log_entries[].content`; MiYo Constitution L2)
— instead of silently mis-pairing an entry with the wrong key or writing
`None`. So the assumption's failure mode moved from "silent, possibly
wrong" to "loud, at render time, before anything reaches the vault" — the
same shift F9-AC4 made to the lossy recovery it retired.

`_restore_daily_item_keys` — the wire-round-trip recovery this section used
to also describe — is RETIRED. `build_from_wire`'s verbatim passthrough now
reproduces `source_item_key` with no restore step, because the wire itself
carries it. `enrich_daily_updates_with_item_keys` (Part 1) is unchanged and
now has exactly one remaining caller: the plain-markdown parse path.

## `item_key` on `skipped_items` (spec 034 T5.0)

WHY the wire path's `skipped_items` gained `item_key` alongside `source_path`:
Pass 2 emits both a `skip` action and, for the "Delete source" disposition, a
`delete_source` for these items. Both addressed the note by display stem, so a
user ticking "Delete source" on a subfolder note asked to delete the inbox
root. `source_path` stays the display stem (ADR-2); `item_key` is the identity
(ADR-1). The markdown path mints no key here for the same reason it mints none
on confirmed items — the document carries no path (T5.1).

## The Markdown Path Recovers Identity From the Doc, Not the Markdown (spec 034)

WHY `item_keys_by_section_id` / `bind_section_item_key` exist, and why they are
not what T5.1 does:

The markdown path — `main()`, what `synthesis-conductor.md:105` invokes in the
normal flow — minted no `item_key`, so every subfolder note carrying a template
was dropped by the Pass-2 `#116` guard before it could be rendered. The premise
recorded for that gap was that the rendered document carries only a bare
display stem and a path cannot be recovered from one.

That premise is true of the markdown FILE and false of the markdown PATH. The
same invocation passes `--suggestions-doc tomo-tmp/suggestions-doc.json`, and
that document carries `sections[].item_key` keyed by the very id the heading
shows:

    markdown:  ### S01 — Bohnen aus Äthiopien      **Source:** [[Bohnen]]
    doc:       {"id": "S01", "stem": "Bohnen",
                "item_key": "100 Inbox/Places/Bohnen.md"}

So the key is joined back on the section id. Nothing about the rendered
document changes, and ADR-2 still holds — `source_path` stays the display stem,
which is what the note title is derived from.

**T5.1 would not have closed this.** T5.1 path-qualifies source links only for
same-filename GROUPS. A subfolder note with a globally unique filename keeps
its bare `[[Bohnen]]` link, so after T5.1 as specified it would still have had
no path to recover. The two tasks are independent: this one is identity, T5.1
is display — the user still cannot tell two `[[Dresden]]` links apart.

Three properties the join has to hold:

- **Both id spaces are registered.** F-41 gives a multi-atomic source several
  headings from one section, and the heading shows the flat `suggestion_id`,
  not the section id. Every atomic of one source shares that source's key, so
  the two id spaces cannot disagree.
- **The stem is cross-checked before binding.** The user owns this document and
  may retype the Source line. An id match alone is not evidence; on a mismatch
  the key is left unset and the item falls back to the reconstruction. A wrong
  key names a specific wrong note, which is worse than a fallback that finds
  nothing. Compared on the basename, so a path-qualified link (T5.1) still
  binds.
- **No doc means no key.** `synthesis-conductor.md:117` runs the parser bare,
  and `_load_json_doc` returns `{}` for anything it cannot read, so the lookup
  is empty and every item behaves exactly as it did before this existed. Note
  that `_default_doc_path` prefers a `suggestions-doc.json` SIBLING of the
  markdown before the cwd-relative fallback, and the pipeline writes the two
  side by side — so the bare invocation usually still finds the doc. Omitting
  the flag is therefore not enough to exercise the no-doc path in a test; the
  markdown has to live somewhere the doc does not.

One asymmetry deliberately left in place: `build_from_wire` falls back to
`w.get("item_key") or stem`, putting a display stem in an identity field when
the wire carries no key, while the markdown path leaves it None. Real documents
always carry the key (the doc schema requires it with `minLength: 1`), so the
two agree in practice; `tests/test_suggestions_wire_golden.py` strips the field
from both sides for its parity compare and says why.

## A Source Link's DISPLAY Text Is Parsed, Not Its Target (spec 034 T5.1)

WHY `_wikilink_display` exists beside `_extract_wikilink`, and why the two
Source-line sites use it: T5.1 path-qualifies a source link when two items in a
run share a filename, so the renderer now emits
`**Source:** [[100 Inbox/Places/Dresden|Dresden]]`. `RE_WIKILINK` captures the
TARGET and drops the alias, which would have put `100 Inbox/Places/Dresden`
into `source_path` and into a log entry's `source_stem`.

WHY that is wrong even though the value would have been more precise:

- `build_from_wire` records the bare `stem` in the same field, with the comment
  that identity lives in `item_key` and this field is display. Taking the
  target on the markdown path makes the two parser paths disagree exactly when
  a collision occurs — the one case they exist to handle — while
  `tests/test_suggestions_wire_golden.py` proves parity on a fixture that has
  no collision and so cannot see it.
- `test_034_t2_8_end_to_end_key_trace.py` asserts no confirmed item's
  `source_path` contains a `/`. That is ADR-2 applied to the parsed output, and
  it was written knowing T5.1 was coming.
- Identity was already solved: `main()` mints `item_key` by joining the
  suggestions doc on the suggestion id. A path in the display field buys
  nothing and costs the invariant.

The Force-Atomic join (`_item_key_of(source_path)` against
`_item_key_of(source_stem)`) keys both sides through the same display value, so
it continues to match. It also continues to collapse two namesakes onto one
join key — unchanged by this task, which is display-only, and noted here so it
is not mistaken for something T5.1 introduced.

An unaliased link is returned verbatim, so every pre-T5.1 document parses
exactly as it did. The site that genuinely wants the path — Force-Atomic
resolution in `inbox-triage.py` — reads the raw link and hands it to
`narrow_candidates`, which strips the alias itself and narrows on the path.
That site is unchanged and was already written for the qualified form.

### The `build_from_wire` Fallback: Reviewed Under T5.1, Deliberately Kept

T5.1 was asked to decide whether to make both paths agree on `None` rather than
inherit the asymmetry recorded above. The decision is to keep it, for reasons
that are about where the defect actually lives, not about effort:

- **The parser is not its origin.** `suggestions-render.py` writes
  `"item_key": section.get("item_key") or section["stem"]` into the wire, for
  "a section minted before item_key became required". So a stem reaches the
  `item_key` field one hop upstream. Returning `None` in `build_from_wire`
  would not remove the violation; it would only move where it becomes visible.
- **`None` and absent are not the same shape.** The markdown path omits the
  field; the wire path would set it to `None`. The golden parity test strips it
  from both sides either way, so the change buys no new assertion.
- **It flips an invariant every Pass-2 consumer relies on.** `item_key` is
  currently always truthy on `confirmed_items[]`, which is what T5.0's
  key-addressed Pass 2 was built against. Making it sometimes falsy inside a
  display task — with no test able to reach the branch through the real
  emitter, because the doc schema requires the key with `minLength: 1` — is how
  a silent regression gets in.

What this needs is a back-compat decision about pre-034 wires, taken where the
fallback is minted, with the Pass-2 consumers swept. That is a task; it is not
a rename in the parser.

## `_merge_proposed_mocs_by_name` Folds Its Key (spec 034 T6.0c)

WHY the by-Name merge compares case-folded: under CON-6 this filesystem is
case-insensitive, so `Travel (MOC)` and `travel (MOC)` are one file. The
2026-06-17 decision that shapes this function — merge on Name only, first
occurrence's parent kept — was written for exact same-name proposals, and left
a case-only pair intact. T6.0 then folded the downstream destination keys
(`_build_create_moc_actions`' `by_dest` and its paired consumer
`resolve_section_names`' `create_moc_by_dest`), so from that point the builder
emitted ONE `create_moc` for a pair the parser still confirmed as two.

WHY that mattered enough to be its own task: `derive_expected`
(`instructions-diff.py`) counts one expected `create_moc` per confirmed item and
does no destination comparison, so it expected two where one was emitted. The
audit printed `create_moc expected=2 actual=1 [DIFF]` plus a `[MISSING]`
per-item row, both of which set `hard_fail`, and `synthesis-conductor.md`'s
coverage audit step is STRICT: stop and report the diff verbatim. The user read that as Tomo
drifting from its own instruction set and could not finish the run without
renaming a proposal. Before T6.0 the same input completed and dropped the merged
proposal's children on apply — a change in failure mode, not new data loss, but
one that had to be closed either way.

WHY upstream rather than a subtraction in the audit: folding here removes the
case-only pair before any consumer sees it. `by_dest`'s fold then becomes the
defence-in-depth its own comment already claims to be, and `derive_expected`
counts what is actually emitted without needing a destination comparison of its
own. The alternative — teaching `instructions-diff` to subtract the builder's
merges, mirroring `_subtract_skipped_assets` — would have needed the builder to
report its merges on the wire, owing the usual triad (strip-before-wire, paired
consumer count, schema test) for a divergence that did not have to exist.

WHY `casefold()` and not `.lower()`: `ß` folds to `ss` under `casefold()` and is
left alone by `.lower()`. These are German notes, so `Straße (MOC)` and
`STRASSE (MOC)` are one destination on this filesystem. Same form as T5.2's
`resolve_destination_clashes` and T5.3's `validate_destinations`
`[ref: SDD/CON-6, ADR-4]`.

The key folds; nothing folded is written back. The survivor keeps the spelling
its author wrote in `title`, `destination` and `topic`, so the user always reads
back the name they typed.

### Idempotent Across the Markdown Path's Double Merge

WHY the tests cover the same fold three times: there are three call sites and
the two parser paths do not match. The wire path merges **once**
(`build_from_wire`, after building `wire_mocs`). The markdown path merges
**twice** — per-document inside `parse_proposed_mocs`, then again over
`primary_pmocs + fan_pmocs`. A case-only pair inside one document is collapsed
by the first merge; a third spelling arriving from the fan doc is only visible
to the second. The fold has to hold across both, and the covered path is the one
`derive_expected` consumes: `confirmed_items` from
`tomo-tmp/parsed-suggestions.json`, post-merge. This spec has already been
bitten by the two paths diverging (T5.1), so neither is assumed from the other.

### What the Fold Does NOT Recover: the Losing Spelling's Up-Bullet

WHY this is recorded rather than fixed: T6.0's implementer claimed the upstream
fold would also close the `in_set` bullet loss. Traced at HEAD under T6.0c, it
does not. `resolve_target_moc_paths`' `in_set` is keyed by the EXACT
`_moc_stem(title)` and stays that way by measurement — `b9d34e1` folded it, saw
two `create_moc` in *different* folders collide on one key and last-write-wins
redirect one MOC's bullets into the other's destination, and reverted. So the
merge survivor is indexed under its own spelling only, and a `link_to_moc`
minted from a note whose author wrote the parent as the losing spelling misses
that key. Tier 2 (Kado `search_by_name`) cannot help either: the MOC does not
exist in the vault yet. The action keeps `target_moc_path: null`.

Pinned hard-coded in `tests/test_034_t6_0c_merge_proposed_mocs_case_folded.py`
so the finding is recorded as an assertion rather than an assumption. Closing it
needs the `in_set` collision handled — a different-folder disambiguation, not a
fold — and that is not this task.

WHAT the null actually costs, traced rather than assumed: the action is **not**
dropped. `filter_unappliable_relationships` only inspects `add_relationship`
actions carrying an `error` key and never looks at `link_to_moc`. Instead:

- `lib/render_md.py` renders it as a normal instruction —
  `### Add link to [[<losing spelling>]] — <note>` with `- [ ] Applied` and
  `- **Target:** [[<losing spelling>]]`. Only the `- **Path:**` row is
  suppressed (it is emitted `if action.get("target_moc_path")`), and the anchor
  falls to its unresolved branch, which tells the user to **open the MOC** and
  find its first editable callout — in a MOC that will never exist.
- It validates clean. `$defs/link_to_moc` requires
  `[id, action, target_moc, anchor, placement, line_to_add]`;
  `target_moc_path` is nullable and NOT required. `$defs/add_relationship`
  **does** require it — that asymmetry is why one kind has a
  `filter_unappliable_relationships` guard and the other has none.
- Every gate passes it: `instructions-dryrun.py` omits the field from
  `REQUIRED_FIELDS_BY_KIND["link_to_moc"]`, and `instructions-diff.py`'s link
  coverage keys the `target_moc` **stem**, never the path, so it counts `[OK]`.

This violates CON-2 — the user approves on what the document says, and the
document presents a tickable instruction with every check green. It is **not**
case-specific: it fires whenever both resolution tiers miss, so it is a
pre-existing defect this task surfaced rather than caused. Tracked as **T6.0d**.

## The Merge Says What It Did (spec 034 T6.0c)

WHY `_merge_proposed_mocs_by_name` now records what it absorbed: T6.0c's fold
widened what a single run collapses, and the merge was mute — no `[warn]`, no
needs-attention line, no audit row. Every sibling guard in this spec surfaces
its decision; this one did not. Under **CON-2** the user approves on what the
document says, so a run that emits ONE MOC where TWO proposals were approved has
to say so. Raised as the assumption T6.0c's own diff could not verify: if a
case-only pair is ever two MOCs the user meant to keep apart, the old behaviour
lost one with nothing to read.

WHY the record is a **group per surviving name** rather than a pair: a pairwise
`(survivor, absorbed)` record is the natural first guess and it breaks on a
three-way collapse, emitting two records where one survivor exists.
`validate_destinations` already solved this shape — it carries `dropped: [...]`
inside one clash record rather than one record per dropped claimant — so the
record here is survivor plus a **list** of absorbed spellings, with `case_only`
beside it exactly as the clash record carries it.

WHY the absorbed list **appends and is never a `set()`**: it sits beside the
`tags` and `member_stems` folds, which are ordered and unsorted, and its order
is asserted. `primary_pmocs + fan_pmocs` puts the primary document first, so the
encounter order is deterministic — but only while the coalescing appends. A set
is the natural instinct for "do not record the same absorption twice" and would
make the order implementation-defined, which only the two-stage fixture exposes.

### WHY the Carrier Is an Internal Field, Not a Return Value

The markdown path calls the merge **twice** — per-document inside
`parse_proposed_mocs`, then again over `primary_pmocs + fan_pmocs` — and the
second call has no memory of the first. A record built fresh per call emits a
*second* independent record for a survivor stage 1 had already merged: two
records where there is one survivor, failing for a reason nothing about the fold
would suggest.

The function already solves this for its own data one line away. `member_stems`
and `topic` ride as internal fields on the moc dict across repeated merge calls
and are popped only at the end — the merge site's own comment about "a name
merged from multiple topics" is exactly this reentrancy. `absorbed_names` gets
the same treatment: carried on the survivor, extended in place when a later call
absorbs another spelling into an already-merged survivor, and lifted out by
`_lift_merged_moc_records` at the same two sites where `member_stems` and
`topic` are stripped.

#### Reentrancy Has TWO Halves, and a Three-Way Fixture Only Reaches One

WHY the tests carry a four-way fixture as well as a three-way one — **do not
trim it back.** Found by mutation, after the plan and its gate had both approved
the three-way fixture alone.

- **Half 1 — the merged survivor SEEDS the second call.** Primary has the
  case-only pair, the fan document adds a third spelling. In stage 2 the stage-1
  survivor is the first moc encountered, so it seeds `merged` carrying its own
  list, and the third spelling is appended to that list in place. This half is
  falsified by dropping the inherited carrier at the seeding branch, and the
  three-way fixture catches it.
- **Half 2 — the moc being ABSORBED is itself a survivor.** Both documents merge
  internally first, so in stage 2 the fan's survivor arrives carrying its own
  `absorbed_names`, and only `head_absorbed.extend(...)` carries that group
  across. **The three-way fixture cannot reach this line at all** — deleting the
  `extend` left it green. Without it the fan pair's losing spelling vanishes
  from the report while its supporting item is still merged into the MOC: a
  silent under-report, the same CON-2 defect the record exists to fix, one level
  down.

A reader who trims the four-way fixture as redundant loses half the reentrancy
coverage, and every remaining test still passes.

### WHY There Is No Schema Test for It

An earlier draft of this task asked for one. It cannot fail:
`instructions.schema.json` closes each action `$def` and the top level but
**exempts the `tomo` block by design** ("kept permissive... so Tomo can evolve
the block without a coordinated round-trip"), which is where `destination_clashes`
and `attachment_suppressions` already live. The carrier is popped before its
dict becomes a `create_moc`, the lifted record is a plain Python dict that is
never schema-checked, and `suggestion-parser.py` calls no validator at all. A
schema assertion here would assert a property of the schema file — true whatever
the implementer does, the same true-by-construction shape Phase 5 shipped once.

What the record does owe, and has: a **strip test** (the carrier never reaches a
confirmed item, like `member_stems` and `topic`) and a **paired-consumer count**
that fails when a site is forgotten. The strip test earns its place on consumer
clarity, not validation.

### The Reason String Is Restated, Not Imported

`render_actions._CASE_NOTE` says the same sentence about a destination clash.
`_MERGE_CASE_NOTE` restates it rather than importing: the parser has no
dependency on the action builder, and buying one for a single sentence is the
worse trade. If the wording is ever revised, both sites want revising.

## A Document's Own `doc_type` Names the Structured Doc It Was Rendered From (spec 034 T6.4a, v0.33.0)

WHY `_default_doc_path` takes the document's text and dispatches on
`tomo.doc_type` instead of always resolving `suggestions-doc.json`:

The identity join above ("The Markdown Path Recovers Identity From the Doc")
recovers each `item_key` from the structured document the markdown was rendered
FROM. `_default_doc_path` named that document by a constant, so it always named
the PRIMARY document — including when the input markdown was a **fan** document,
which is rendered from `suggestions-fan-doc.json`. The fan document's section
ids do not appear in the primary document's map, so the join silently left every
key unset, and the Pass-2 render fell back to composing `<inbox>/<stem>.md`.

Found by a live vault run, 2026-09-08, not by the suite:

    suggestions-fan.json     item_key  "100 Inbox/Fotos/Kai.md"   correct
    parsed-suggestions.json  item_key  null, source_path "Kai"
    instruction-render.py    probes    "100 Inbox/Kai.md" — absent, item dropped

A regression this spec created in its own new capability: before recursive
discovery a note in an inbox subfolder was never discovered, so it could never
reach the Force-Atomic path at all.

WHY provenance rather than a second special case: `_extract_tomo_doc_type` already
existed for `_is_moc_proposal_doc`, and `suggestions-render.py` already stamps a
fan document `doc_type: suggestions-fan`. So the fix is a lookup table keyed by
the value the document already declares — `_STRUCTURED_DOC_BY_TYPE` — and a
fourth document type costs one entry, not a third branch. A type absent from the
table resolves to `suggestions-doc.json`, which is what every pre-fan type did.

WHY the whole call site moved, not just the item-key lookup: `load_doc_anchor_map`
(placement anchors), `item_keys_by_section_id` (identity), `_topic_member_stems`
(proposed-MOC members) and the daily-updates enrichment all read the SAME
resolved path, so all four were binding a fan document against the primary
document. One variable — renamed `_own_doc_path`, because it is no longer the
primary one — fixes all four. `_restore_daily_item_keys` (since retired —
spec 035 F9/T4.2b, see "Daily-Entry Identity, Part 2" above) and the
moc-proposal `_parent_marker_from_doc` branch were threaded the same way for
uniformity; neither changed behaviour at the time, since a moc-proposal
document is absent from the table.

WHY no defensive test for a WRONG key: both documents number their sections
independently, so an `S01` can collide across them when a stale
`suggestions-doc.json` sits in `tomo-tmp/`. `bind_section_item_key`'s stem
cross-check rejects the mismatched entry before assignment, so the failure
degrades to the same `None` the no-doc case already produces. Pinned by
`TestThePrimaryDocumentIsUnchanged::test_a_fan_doc_beside_a_stale_primary_doc_binds_no_primary_key`.

WHY the wire path was left alone: `build_from_wire` / `build_from_wire_companion`
read `item_key` straight off the wire and never touch `_default_doc_path`, so
they never had the defect. `garden-audit-parser.py` calls none of these
functions and is always invoked with `--wire`.

## The Companion Resolve Document Is a Document Too (spec 034 T6.4a, v0.34.0)

WHY the `--fan-resolve-file` loop now resolves `_resolve_doc` and calls
`bind_section_item_key`:

The standalone fix above joined a fan document against the wrong structured
document. The COMPANION flow (`synthesis-conductor.md:111`) had the same
consequence from a different cause — it attempted **no join at all**.
`parse_section(section_id, lines)` was called with no anchor argument, the
resolve sections never reached `bind_section_item_key`, and `_promote_entry`
therefore read `item_key: None` off every one of them. A subfolder note ticked
`[x] Force Atomic Note` was promoted with no identity and dropped by the `#116`
guard, exactly as on the standalone path — and this is the invocation a
Force-Atomic run with an approved primary actually takes.

WHY it was mechanical: the resolve document is stamped `doc_type:
suggestions-fan` by the same `suggestions-render.py:28-34` branch that stamps
the standalone one (both are rendered from a doc whose `doc_variant ==
"fan-resolve"`), so `_default_doc_path(args.fan_resolve_file, resolve_text)`
resolves it with the table already in place. No second mechanism.

WHY the hard-coded `tomo-tmp/suggestions-fan-doc.json` for `fan_members` could
be DELETED rather than left standing: it named the same file `_resolve_doc` now
resolves, only cwd-relative and with no sibling preference. Both consumers read
one loaded doc, so the document is read once instead of three times
(`anchor_map_from_doc` exists to make that possible — `load_doc_anchor_map`
keeps its path-taking signature for its existing callers). Removing that line
also removed a function-local `import os` that shadowed the module-level import
for the whole of `main()`; any `os.` use earlier in the function would have
raised `UnboundLocalError`, which is what happened when a mutation probe added
one.

WHY the anchor pairing in the tests is two documents, not one: `load_doc_anchor_map`
has no stem cross-check — unlike `bind_section_item_key`, which rejects a
mismatched entry — so reading the wrong document binds a WRONG anchor rather
than degrading to none. An anchored fan doc on its own would only prove
empty-versus-populated. The fixtures therefore place a stale primary doc
carrying a DIFFERENT anchor for the same section id and the same MOC beside the
fan doc, on both the standalone and the companion path. Reverting either
resolution binds `WRONG — primary doc`, which is what makes the assertion a
guard. The rendered `**Placement:**` line is absent in these fixtures (the
reducer leaves `anchor: null` without Kado), so the doc-JSON map is the sole
source and the assertion cannot be satisfied by the line override.

## An Unlisted `doc_type` Falls Back Loudly (spec 034 T6.4a, v0.35.0)

WHY `_STRUCTURED_DOC_BY_TYPE` now lists `suggestions` and `moc-proposal`
explicitly, even though both answer with the primary doc:

The table's fallback is correct for every type in use today. It is also
invisible. A future render type whose entry someone forgets would silently
rejoin against the primary document — the T6.4a defect, dormant. Listing every
type in use makes an ABSENT entry mean "nobody decided" rather than "the primary
is right", so it can be reported instead of guessed. An unlisted type still
resolves to the primary doc and proceeds; it just says so on stderr, naming the
type and the document it fell back to.

WHY `None` and `""` stay silent: a document with no `tomo.doc_type` is a legacy
document, and the primary doc is its correct answer, not a mistake. Warning on
it would train the reader to ignore the line.

## An Empty Wikilink Is Absence, Not a Value (v0.39.0)

WHY `_wikilink_or_text` exists instead of the plain `wl or val` fallback it
replaced at four sites (`parent` on both the markdown and the wire path,
`destination`, `template`):

The suggestions document renders an unset field as a placeholder the user is
invited to fill in — `- **Parent:** [[]]    ← change parent MOC if needed`.
`RE_WIKILINK` requires at least one character between the brackets, so that
placeholder never matches, `_extract_wikilink` returns `None`, and the fallback
keeps the literal `"[[]]"` as though the user had named a MOC by that name.

Observed on the 2026-09-15 run. MOC01 parsed with `parent_moc: "[[]]"`, which
travelled three further hops before anyone could see it:

1. `instruction-render` tried to resolve it as a MOC path, could not, and
   withheld the `link_to_moc`.
2. The withheld-link notice then named a remedy nobody can act on — *"MOC not
   found — create it"* for a MOC with an empty name, with the arrow pointing
   away from the very MOC the same instruction set creates in `I01`.
3. The placeholder reached the rendered note body, where the MOC template
   wrapped it a second time: `> up:: [[[[]]]]`. That note was already in the
   inbox awaiting a `move_note`, so the broken link would have been carried
   into the Atlas verbatim.

WHY the fix belongs in the parser rather than the renderer: leaving an optional
field blank is the ordinary case — a top-level MOC has no parent — and only the
parser knows that `[[]]` came from a placeholder rather than from a user who
typed brackets around something. By the time the renderer sees a string it can
only ask whether a note by that name exists, and "no" is the wrong answer to a
question that should never have been asked.

WHY `destination` and `template` were changed alongside a defect neither one
exhibited: they carry the identical fallback shape. A placeholder in either
becomes a note's target folder or its template lookup, and the shape is the
defect — fixing only the site that happened to fire leaves the other three
waiting for a document that renders a placeholder into them.

WHY the `parent moc` field at the `Link to MOC` site needed no change: it is
already written as `if wl:` and discards a non-matching value instead of
falling back to it.

## An Impossible Rename Resolves to `ignore`, Not `keep_in_inbox` (spec 037 T2.4, v0.40.0)

WHY `_resolve_attachment_remedy` treats a ticked-but-impossible rename (the
rename line carrying `RENAME_IMPOSSIBLE_MARKER`, rendered when
`proposed_name` is `null`) as `ignore` rather than falling back to the safe-looking
`keep_in_inbox`, even though `keep_in_inbox` is what the SAME line ships
pre-ticked with by `render_attachment_conflicts_block` (SDD ADR-4 exception):

The two states look identical at a glance — both leave the file where it is —
but they are reached by different owners. The pre-tick is *nobody's* decision;
`keep_in_inbox` is correct there because it is what ADR-4's own rule says a
safe, unread default should be. A ticked-but-impossible rename is the
opposite: the owner actively cleared a box that told them clearing it does
nothing, or ticked a box that was never meant to move. That is a deliberate,
malformed instruction, and ADR-4's rule for a deliberate override is the
loudest of the three outcomes, not the quietest — `keep_in_inbox` would
silently discard the tick with no trace that anything was overridden.

WHY passing `remedy: rename` through was never on the table: Pass 2 composes
the move target as `_asset_dest_join(asset_folder, proposed_name)`. With
`proposed_name: null` that call has no basename to join, and the SDD's Rule 6
promises the strongest outcome this feature can produce is a move to a free
name — never a write with no destination.

**Correction (fix/037, v0.40.1): `"no free name available"` was a bare
literal, duplicated in this file's `rename_impossible = "no free name
available" in label` check and in `suggestions-reducer.py`'s rendered line —
no shared symbol tied the detection to the wording it detects.** The
rendered line had already been reworded twice in this phase for reasons
unrelated to this check (dropping an internal retry count, dropping an
executor name — see `docs/tomo/scripts/suggestions-reducer.md`'s
corrections). Neither reword happened to touch this exact substring, but
nothing would have caught it if one had: this parser has no test that
renders through the reducer, so a drift here would have kept every test in
this file green while every real "no free name" document silently stopped
being detected. Now reads `RENAME_IMPOSSIBLE_MARKER` from
`lib/attachment_conflict_states.py`, imported by both files, so the two can
no longer say different things about what this state looks like on the
page — a wording change to one is a compile-time-visible change to the
other's import, not a silent divergence.

This constant fixes the WORDING coupling only. The semantic mapping this
section documents above — impossible-and-ticked resolves to `ignore`, never
`rename` — still lives entirely in `_resolve_attachment_remedy` and is not
protected by the constant at all; a change to that function's logic would
pass with the constant untouched. `tests/test_037_fix_render_parse_round_
trip.py` closes that gap by running the reducer's real rendered output
through this parser and asserting the resolved remedy, rather than adding
another hand-typed fixture like this file's own `test_037_t2_4_parse_
remedy.py` (which pins the same mapping, but never via a real render).

## `_walk_attachment_conflicts` Reads Only the First Section (spec 037 T2.4, v0.40.2)

WHY the walker stops at the first `## ` heading that isn't `## Attachment
Conflicts` and never resumes, rather than skipping past an interstitial
heading to pick up a second `## Attachment Conflicts` section further down:
a code-quality review found the loop shape did this by accident — `break`
exits the whole scan the first time it meets a non-matching `## ` line
after entering the section, so a document with two such sections silently
returns only the first section's entries, with no error and no signal.

The decision, once surfaced, is to keep the behaviour and state it on
purpose. The renderer (`suggestions-reducer.py`) emits at most one
`## Attachment Conflicts` section per document, so a second one can only
arrive via a hand edit or a bad merge. At that point which section carries
the owner's actual intent is genuinely ambiguous — scanning on and merging
both risks combining two sections that contradict each other, which is a
worse failure than dropping the second one outright. First-section-wins is
the defensible contract for an out-of-band input; it is documented in the
function's own docstring so it reads as a decision, not as leftover loop
shape.

Pinned by `tests/test_037_t2_4_parse_remedy.py::
test_two_attachment_conflicts_sections_only_parses_first` — a fixture with
two `## Attachment Conflicts` sections separated by an unrelated `##`
heading. Named mutation: replacing the terminating `break` with a
continue-style re-entry (drop `in_section` back to `False` and `continue`
instead of breaking) so the second section is also scanned — this pins the
CURRENT contract against exactly the "fix" a well-meaning reader would
otherwise apply.

Phase 3 (Pass 2's consumer of this parser's output) is left a note in its
Phase Context to decide, with this in hand, whether its consumer needs to
notice a partial result — not resolved here, since the parser's contract
does not change.

## The Remedy Reaches Pass 2 by Joining Two Sources, Not by Re-Reading One (spec 037 T3.0, v0.40.3)

T2.4 shipped `parse_attachment_conflict_remedies` and nothing called it. The
function reads the owner's ticks correctly, returns `{source, remedy}` per
entry, and its result went nowhere: `main()` never invoked it and the `output`
dict never carried it. T3.0 built the missing edge.

**Why the join, and why from the JSON.** A remedy alone is not actionable.
`rename` needs the name to rename *to*, and that name — `proposed_name` — is
computed by the reducer in Pass 1 and lives in the structured
`suggestions-doc.json`'s `attachment_conflicts[]`. It is also rendered into the
markdown, on the rename checkbox line. Reading it back off that line would have
worked, and it was rejected: the backlog already carries two render/parse
couplings, where the reducer writes a string one way and the parser must keep
matching it. A third would have been the cheapest to add and the most expensive
to keep. `main()` already loads the structured doc (`_own_doc_path`), so
`_join_attachment_conflict_remedies` joins there instead, on `source` — T1.5's
grouping key, so the join agrees with whatever rendered the entry.

**Why a missing source joins to `None` rather than raising.** The markdown is
the authority on `remedy`; the JSON is the authority on `proposed_name`. A
hand-edited or stale document can carry a `### ` entry whose source the JSON
does not know. Raising there would abort a whole Pass 2 over one unmatched name
in a document the owner is allowed to edit by hand. `None` is what the reducer
itself writes when no free name exists within 99 attempts, so the downstream
already has to handle it — the unmatched case reuses a path that must work
anyway rather than inventing a second one.

## The Wire Path Now Projects `attachment_conflicts[]`, It Did Not Used To (spec 037 T3.0 → spec 038 T2.3, v0.40.4)

**Superseded premise, kept for history.** From spec 037 T3.0 through spec 038
T2.1/T2.2, `build_from_wire` (ADR-026, the JSON-only parse path) hardcoded
`attachment_conflict_remedies` to `[]`, on the premise that the `_suggestions.json`
wire carried no Attachment-Conflicts data at all — that block existed only in
the structured `suggestions-doc.json` the markdown path reads. `[]` was the
honest and complete answer for a path where the question did not apply.

Spec 038 T2.2 added a top-level `attachment_conflicts[]` array to the wire
itself (038's ADR-1 supersedes 037's ADR-5), so the premise stopped holding:
the wire now has something to say, and continuing to hardcode `[]` would
silently discard a decision the owner made — the lost-remedy defect fixed by
`tests/test_037_remedy_lost_on_the_wire_path.py`. T2.3 replaced the hardcoded
`[]` with a projection of `wire.get("attachment_conflicts", [])` into the same
`{source, remedy, proposed_name}` triple `_join_attachment_conflict_remedies`
yields for the markdown path, dropping `destination`/`same_file` — wire-only
display context the outcome triple does not carry (SDD/ADR-3).

CON-5's parity requirement still holds, for a different reason: on a
conflict-free run the wire's `attachment_conflicts` is `[]` (the reducer omits
the doc's key entirely — `suggestions-render.py` projects that through `or []`
— spec 038 T2.2), so the projection is `[]` too, matching the markdown path's
empty result. The three golden tests in `tests/test_suggestions_wire_golden.py`
that pin `build_from_wire`'s output equal to the markdown parse's now include the
field in that comparison instead of comparing against a constant one side could
never disagree with. They do **not** prove the conflicted case: measured, those
fixtures carry no `attachment_conflicts` entry at all, so both sides produce `[]`
and the only behaviour covered there is the empty one. The conflicted case is
pinned by `tests/test_037_remedy_lost_on_the_wire_path.py`'s cross-path equality
instead. This is the same caveat this file already records earlier in the file
(see "A Source Link's DISPLAY Text Is Parsed, Not Its Target") — the golden
tests "prove parity on a fixture that has no collision and so cannot see it" —
and it is worth stating twice, because a golden test's fixtures decide what its
parity claim is worth.

## One Flag, Two Producers, Two Different Constant Values (spec 038 T3.2)

WHY `name_is_owner_supplied` is set in two places and never computed — `True`
unconditionally in `build_from_wire`'s projection (`:508`), `False`
unconditionally in `_join_attachment_conflict_remedies` (`:2419`).

A flag that is a constant in both producers looks like a flag that should not
exist, so the reason it does is the whole of this entry. It is not describing a
property of the name; it is recording which path the record came down, because
the two paths differ in what they can honestly claim about the name's
provenance.

On the wire path the name can have been edited and this script cannot tell
whether it was. `build_from_wire` reads a `proposed_name` out of the consumer's
JSON, and the consumer's editor — Hashi, or any future wire editor — can change
that value in place. The record arrives carrying no trace of the edit: no
original to compare against, no dirty marker, no provenance field of its own.
So the only honest claim available on this path is **"could have been edited"**,
and `True` is that claim. It is deliberately not "was edited". Treating a name
as owner-supplied when the owner left it untouched costs a check that passes;
treating it as computed when the owner did retype it is the defect spec 038
closes.

On the markdown path the name is read from the structured suggestions document,
and the rendered markdown text is never consulted for it —
`_join_attachment_conflict_remedies` joins `remedy` from the ticked markdown but
takes `proposed_name` from `doc["attachment_conflicts"]`. The owner's ticks
decide the remedy; the document supplies the name. Since no owner keystroke can
reach the name on this path, `False` is a statement of fact rather than a
default, and the consequence is that `check_typed_name` never runs on it
(`render_actions.py`'s gate) — which is what keeps Pass 1's own computed names
out of scope, per F3's ninth acceptance criterion.

### WHY the Wire Path Cannot Just Compare Against the Doc's Computed Name

The obvious improvement is to make the flag mean something: on the wire path,
compare the incoming `proposed_name` against the one the suggestions document
computed, and set `True` only when they differ. That would turn "could have been
edited" into "was edited", and it would be strictly more precise.

It was rejected because it re-couples the JSON-only path to the **structured**
document. `--suggestions-doc` is optional on this script, and Phase 2's T2.5
measured the path working without it — `--file` plus `--suggestions-json`, no
`--suggestions-doc` argument at all (`plan/phase-2.md:448`; the markdown `--file`
is still required, since the wire supplements it rather than replacing it). A
comparison against the doc's computed name would promote that optional argument
to a requirement for the sole purpose of deciding a flag, trading the path's
independence for precision on a check whose false positive costs one validation
that passes.

Phase 4's T4.2 revisits this once a typed name's extracted text can be compared
against the doc's, which is the right place for it: it is a question about
reconciling two sources, not about the projection. The current wording in
`_join_attachment_conflict_remedies`' docstring says "not implemented here"
rather than "not possible", because the deferral is a sequencing decision and
should not read as a limitation.

### WHY the Flag Is Internal to This Script's Output

`name_is_owner_supplied` appears in the dict this script emits and in no schema
and no wire field. It travels from here into
`attachment_conflict_remedies[]`, is read once by `_build_move_asset_actions`,
and stops.

That boundary is deliberate and it is cheap to keep: adding it to the wire would
mean a schema version, a consumer round-trip, and a field Hashi has no use for,
all to carry a value that only Tomo's own Pass 2 consults.

"Hashi has no use for it" was an inherited claim when this entry was first
written — reasoned from the field's absence from any schema, with a prior spec's
"zero references, checked 2026-09-28" as the only evidence. T3.5's implementer
flagged it as unverified rather than let it stand, so it was **read directly on
2026-10-02** (Hashi is read-only to this repo, but reading is the point).
Confirmed, and more strongly than the claim needed: across Hashi's `.ts`, `.js`
and `.json` sources there are **zero** references to `name_is_owner_supplied`,
and zero to `proposed_name`, `refusal_reason` and `attachment_conflict_remedies`
as well. Its vendored `src/schema/suggestions-wire.schema.json` pins
`schema_version` to `const: "2"` and contains none of those fields, nor
`skipped_assets`. The grep is sound rather than mis-aimed: the same search finds
`suggestions` in 98 files, `move_asset` in 17 and `schema_version` in 54.

So the consumer does not yet know the remedy exists at all — Tomo moved this wire
to `schema_version` 3 in T2.1 and projected the remedies onto it in T2.2, and
Hashi is still reading 2. That is the expected state, not a defect: Phase 5 owes
the handoff that tells them. It is recorded here because it is the concrete
starting position for that conversation, and because a field's absence from a
consumer is the kind of fact that rots silently — the test that would compare our
vendored snapshot against theirs is skipped on this very wire (see
`docs/XDD/backlog.md`, "the upstream-parity check skips silently"), so a green
suite proves nothing about it either way. CON-4's reasoning for
the permissive `tomo` block applies in the same direction — a field with no
external reader does not belong on the wire — and the one-week-earlier argument
over `kind`'s reader-less presence in `instructions.json`
(`docs/tomo/scripts/instruction-render.md`, the spec 038 T3.2 reversal) is the
precedent for taking that question seriously rather than adding fields
speculatively. The difference between the two cases is that `kind` had become
non-derivable and this flag is not on the wire at all.

## The Name Comes From the Markdown Now, Not From the Document (spec 038 T4.2, v0.41.0)

WHY `_join_attachment_conflict_remedies` stopped reading `proposed_name` out of
`doc["attachment_conflicts"]` and reads the rendered rename line instead.

Until this task the markdown accepted the owner's keystrokes and dropped them.
`parse_attachment_conflict_remedies` parsed the ticks and nothing else; the name
came from the structured document by `source`, so a name typed into the rename
line changed nothing about where the attachment was filed. That is the defect
spec 038 exists to close, and `tests/test_037_typed_rename_target_is_ignored.py`
pinned it as a strict xfail until T4.2 removed it.

`rename_target` — the rename line's backtick text — now rides on the record
`parse_attachment_conflict_remedies` yields, and the join decides the name from
it. The document's record is still read, but for its `destination` and for the
comparison below, never as the answer. The former `{source: proposed_name}`
lookup is **gone rather than kept as a fallback**: a stale document must not win
over the owner's keystrokes, and a fallback is exactly the shape in which it
would (SDD/Implementation Gotchas).

`rename_target` is consumed inside the join and does not reach this script's JSON
output, whose remedy records keep the `{source, remedy, proposed_name,
name_is_owner_supplied}` shape the wire path also yields. One shape, two
producers — which is what makes T4.4's convergence criterion expressible at all.

### WHY the Renderer's Own Folder Join Is Un-Rendered First

The markdown shows a PATH where the document carries a BARE NAME.
`render_attachment_conflicts_block` writes
`_asset_dest_join(asset_folder, proposed_name)` into the backticks, so the
natural owner edit — retype the filename, leave the folder alone — arrives here
with a separator in it, and T3.1 refuses separators. So the join is undone before
the remainder is judged: the folder is recovered from the record's own
`destination` (itself `_asset_dest_join(asset_folder, source)`, so it carries the
same normalised prefix) and stripped from the extracted text on an **exact prefix
match only**. Owner ruling 2026-10-02.

**This is not sanitising and it leaves ADR-5 intact.** What is removed is the
join this program printed, not owner input. A folder the owner typed themselves
does not match the prefix, so it is still refused `separator_present`. State this
plainly, because a reader comparing F3-AC1 ("a typed name carrying a separator is
refused") against the code will otherwise read the strip as a contradiction:
F3-AC1 keeps its teeth, and the only separator that stops being refused is one
this program wrote.

An exact prefix match rather than `rsplit("/", 1)[-1]` is the load-bearing
choice, and the case that rules out the `basename()` form is a *different* folder
typed into the line — `Archive/karte-dresden-1938.png`. A `basename()` would
accept it by silently discarding the folder the owner typed, which is the ADR-5
rewrite this spec exists to prevent. The two bare-name rows (folder left in
place, folder deleted too) pass under either implementation, so they establish
only that the output must be a bare name, never how it may become one. A reader
who takes them as sufficient evidence will also take them as sufficient coverage
and drop the row doing the real work.

### WHY `name_is_owner_supplied` Became a Comparison, and What It Compares

It is no longer a constant on this path: `proposed_name != doc_name`, where
`proposed_name` is the **post-strip** remainder and `doc_name` the document's
bare name. That is comparing like with like — on an untouched default the two are
equal, the flag is `False`, and the name is byte-identical to the pre-T4.2
answer, which is the regression floor this task had to hold.

Comparing the **pre-strip** extracted text against the bare name instead — the
form this task's brief originally specified — fails twice over, and measured
2026-10-02: every untouched default looks owner-supplied, *and* the guard is
handed the full rendered path, so it refuses `separator_present`. That is the
exact outcome the flag exists to prevent. The two failures are distinguishable
and a draft of the test's own docstring credited the wrong one to the wrong
mutation, which is why the test asserts the whole record rather than the flag.

Two cases keep the pre-T4.2 answer — the document's name, flag `False`:

- **the markdown named nothing** (`rename_target is None`): no rename line at
  all, or the narrowed `rename_impossible` override fired. Nothing was typed, so
  there is nothing to honour and nothing to check.
- **a `source` in the markdown that the document does not carry** (a hand-edited
  or stale document) joins to `proposed_name: None` rather than raising, exactly
  as in 037. Without the record there is no folder to un-render with, so the
  extracted text cannot be told apart from a typed one, and degrading to the
  documented "a rename that lost its name" route is honest where guessing is not.

Everything else is the owner's and is carried verbatim, blank included.

### WHY the `rename_impossible` Override Turns on the Absence of a Name

T4.1 gave the impossible-rename line an empty backtick pair to type into, which
means the marker can now sit on a line that also carries a name. The override
therefore turns on the **absence of a name**, not on the presence of the marker,
and it is settled BEFORE the typed-name guard can see the line. Owner ruling
2026-10-02.

Both halves of that ordering matter, in opposite directions:

- Keep the old `marker in label` test and a name typed into T4.1's new backticks
  is discarded and the entry resolves to `ignore` — T4.1 ships a box that does
  nothing.
- Drop the override entirely and an *untouched* empty backtick pair is reported
  as an owner-supplied blank name, so T3.4 renders a refusal bullet for a name
  nobody typed.

An emptied set of backticks on an **ordinary** conflict (no marker) is a
different state and must not resolve alike: it yields `""` with the flag `True`
— **not** `rename` with a null name, which is the destination-less move Rule 6
forbids. `check_typed_name("")` verdicts that `blank`.

What Pass 2 reports for it today is not the refusal, and the distinction was
measured 2026-10-02: K1 (`attachment_plan._decide`, row 5) degrades a `rename` with any
falsy `proposed_name` to keep-in-inbox **before** `name_is_owner_supplied` is
consulted, so the owner reads the `vault_collision_held` sentence rather than a
refusal. Both withhold the move; only the wording differs, and that ordering
belongs to K1, not here.

### Supersedes the Markdown Half of "One Flag, Two Producers" Above

The spec 038 T3.2 entry above describes `name_is_owner_supplied` as a constant in
both producers, `False` on the markdown path "as a statement of fact rather than
a default", because no owner keystroke could reach the name. That was true when
it was written and T4.2 ended it: a keystroke now reaches the name, and the flag
on this path is computed. The entry is otherwise still current — the wire half is
unchanged, and its "WHY the Wire Path Cannot Just Compare Against the Doc's
Computed Name" subsection names T4.2 as the place the comparison belongs and is
the reason the comparison landed here rather than there. Read it as the
provenance argument and this section as the markdown half's current answer; its
title is the stale part.

## The Two Paths Converge, and Where They Deliberately Do Not (spec 038 T4.4)

WHY the phase closes with one test that drives the SAME decision down both paths
— `tests/test_038_t4_4_the_two_paths_converge.py` — rather than with per-path
tests on each side of the join.

Each path had tests. What neither side could show is that they agree, and
agreement is the whole of F1's and F2's shared criterion: one decision, one
`move_asset` destination, whichever surface the owner edited. The test runs this
script's `main` twice over the same document — once with no wire, once with an
edited one — and drives each run's own `attachment_conflict_remedies` through
`_build_move_asset_actions`, so a divergence is asserted where the owner would
see it rather than on an intermediate record.

**That test can pass while proving nothing, and the reason is worth keeping.**
ADR-026's gate returns the wire only when it was edited, so a test that publishes
a wire without staling its `emit_digest` runs the markdown path twice and passes
— asserting convergence while exercising one path, with nothing about it looking
wrong. There are three routes into that state, not one: a matching digest,
unparseable JSON, and a `schema_version` that is not the schema's current one.
The third is the one a fixture is most likely to hit, because the accepted version
is read from the schema itself and never from a literal, so a hand-built wire
drifts the moment the schema moves — and this spec moved it. Hence two
construction rules that read as fussy and are not: build the wire through
`build_wire_payload`, and assert the positive stderr line
(`suggestions-json: edited wire is authoritative (JSON-only path)`), which closes
all three routes at once.

**The staling knob wants two properties, and the obvious one has only the
first.** It must be orthogonal to the decision under test — staling the digest
with the attachment remedy itself would mean the two paths no longer carry the
same decision, so an identical destination would prove nothing and a differing
one would be correct behaviour misread as a defect. It should also be
**output-free**, and ticking a candidate MOC is not: it makes the wire run's
`parent_mocs` diverge, which is correct behaviour and still a cost, because it
drags the cross-path comparison down to the two fields a move is built from and
leaves a documented exception in the one test that proves the phase. Rewriting
the `reason` of a proposed MOC that ships `decision: "skip"` has both
properties — `build_from_wire` skips the whole record when the decision is not
`approve`, so the field reaches no output at all. Measured 2026-10-03: the two
runs' **entire** parser outputs are then identical but for
`name_is_owner_supplied`, so the test compares the whole output and asserts the
`decision: "skip"` precondition the knob's output-freedom rests on, rather than
comparing two fields and explaining an exception.

**The convergence is about guard-passing names, and the one exception is
deliberate.** Because the wire claims `name_is_owner_supplied: True`
unconditionally and the markdown computes it, an untouched **computed** name is
run through `check_typed_name` on the wire and not on the markdown. For any name
that passes the guard the destinations are identical. For a computed name the
vault forbids but macOS permits — `foo*bar (2).png` is a real one, since
`_propose_asset_name` sanitises nothing — the wire refuses it
`forbidden_character` and the markdown files it. ADR-5 confines rejection to
names an owner could have typed, so refusing it on the markdown path would refuse
a name Pass 1 itself generated, which F3's ninth acceptance criterion forbids.

That asymmetry is recorded in T3.2 and in the deviations row of 2026-10-02 and is
**pinned as its own test case** rather than fixed, so the next reader finds it
documented instead of discovering it as a failure. It is pinned as whole records
on both sides — the wire's `skipped_assets` entry in full, the markdown's
`move_asset` in full — because "the wire refuses and the markdown permits" would
also pass on an implementation that diverged for the wrong reason, or on a broken
one.

## The Folder Line Is Read, Recorded Verbatim, and Never Decided Here (spec 039 T3.3, v0.42.0)

WHY the parser reads the `  - Folder: \`<dir>\`` sub-line at all: Pass 1
(T3.2) renders it under the Rename line so the owner can choose where a renamed
attachment goes (PRD F1-AC3). A line the markdown offers and Pass 2 ignores is
exactly the defect spec 038 closed for the name — keystrokes accepted and
dropped. The wire carries the same decision as
`attachment_conflicts[].proposed_dir` (F1-AC4), so both paths now emit remedy
records with the same six keys: `source, remedy, proposed_name,
name_is_owner_supplied, proposed_dir, dir_is_owner_supplied`.

WHY verbatim, with no normalisation: the parser records, Phase 4's attachment
plan decides. `dir_is_owner_supplied` is True iff the text differs **exactly**
from `dirname(destination)` of the doc record — the folder Pass 1 printed — the
same provenance rule the name uses. A default folder with a trailing `/` is
therefore owner-supplied and gets refused `trailing_separator` downstream on
both paths alike; normalising it here would make the markdown path accept what
the wire path refuses. The wire path has no `destination` to compare with, so
it calls any non-null value owner-supplied (the 038 T2.5 rule for names); null
means the configured asset folder and is never owner-supplied. The two paths
spell the untouched default differently (rendered text vs `null`, both not
owner-supplied); they converge where the plan resolves "not owner-supplied" to
the configured folder, which is why the 038 convergence test reads those two as
one value.

WHY the line is matched as the literal prefix `- Folder:` at the comparison
site: the decision-inventory join harvests comparison literals from this file
and requires each to be claimed by an inventory row. D26's `parser_label` is
that literal, so a renamed or removed folder line breaks the join instead of
silently going unread.

WHY malformed input becomes `""`, not the default and not a guess. The body
must be exactly one backtick pair spanning the rest of the line; the text
between the **outer** pair is taken, so a vault folder whose name contains a
backtick round-trips unchanged (the rename line's first-pair regex would
truncate it and report a folder nobody typed). No backticks, a lone backtick,
or text after the closing backtick yields `""`: owner-supplied (unless the
rendered folder was itself `""`), refused `blank` downstream, move withheld.
Falling back to the default would silently drop an edit; taking the raw text
would guess at intent. The refusal sentence will say "blank" for a line that
was not literally blank — accepted as the price of never guessing.

WHY two disagreeing folder lines in one entry collapse to `""`: first-wins and
last-wins each silently discard one of two owner edits. Agreeing duplicates
read as one. Disagreement is ambiguous intent, and the only outcome that drops
nothing is to withhold the move and say so.

WHY no doc record means `None` / False: the name degrades the same way — with
no `destination` there is no rendered folder to tell an edit from the default,
and the entry already has no name to move under.

WHY a folder typed **inside the rename backticks** is still refused
`separator_present` (F1-AC8): the folder line is a separate control. Reading it
does not change what the rename line's backticks may contain; the un-render
strips only the prefix Tomo printed.

WHY the walker's per-entry state became one `_ConflictEntry` dataclass: each
field used to be declared, listed `nonlocal`, and reset in three places, and
this task added a seventh. One object per entry makes the reset a single
assignment and removes the bug class where a new field is added to two of the
three sites.

## `_merge_proposed_mocs_by_name` Keys by `path_key` (spec 039 W7)

WHY the by-Name merge key gained NFC normalisation on top of `casefold()`: it is
the upstream half of `_build_create_moc_actions`' `by_dest`, and the two must
agree on what one destination is (Rule 2: paths compare ignoring case and
Unicode normalisation form). The `casefold()` rationale above still holds;
`path_key` is NFC then `casefold()`.

## Link Member Lines Are Children but Never Candidate Stems (spec 042 T2.3, SDD ADR-7)

WHY `enumerate_all_moc_sections` and `enumerate_moc_sections_split` skip a
Children line carrying `LINK_MEMBER_MARKER` (` — linked with `) when they build
`candidate_stems`, while `children` still lists it: the squelch signature hashes
the top five sorted `candidate_stems`. A link member that sorts into the top five
would change the signature of a proposal the user already rejected, and the
rejected proposal would resurface. Link members are found through the link graph,
which drifts between runs; topic members are the stable identity of a cluster.

A link line is `- [ ] [[stem]] (<up annotation>) — linked with [[A]], [[B]]`. The
member wikilink stays first, so the first wikilink on the line is the member and
the bridge wikilinks after the marker are never read as members. The marker is
one constant in `lib/link_members.py`; this script imports it and holds no copy.
The text is a parse contract and must not be localised.

`parse_moc_proposal_doc` and `moc-proposal-parser.py` need no marker logic: a
ticked link line is a ticked Children line, so it reaches `children` /
`supporting_items` like a topic member, and an unticked one does not.

Recognition is by the marker substring on a Children line, not by position. A
member whose own stem contains ` — linked with ` would be treated as a link line
and left out of the signature only; it is still a child. Accepted: such a title
is vanishingly rare and the cost is one stem missing from the hash input.

## `around:` Sections Never Reach the Squelch Registry (spec 042, owner decision)

WHY: the owner decided that `around:` proposals are not squelched. Discovery
already neither reads nor writes the registry for `--around`, but rejection is a
second door: `lib/squelch_persist.persist_rejected_clusters` hashes every
section `enumerate_all_moc_sections` returns that is not accepted, and
`enumerate_moc_sections_split` hands its unticked list to `squelch-unticked.py`.
Without a filter, unticking the seed of an `around:` proposal would store a
signature for a hand-picked seed and silently hide a later topic proposal that
happens to share its stems.

Both functions therefore skip a section whose body has a line starting
`**Trigger:** around:`. That line is rendered by the reducer into every section
(not only the frontmatter), so the marker travels with the section and needs no
new field. The prefix is anchored at the value start: a topic trigger such as
`tag:around` does not match. `enumerate_moc_sections_split` skips an around
section only in the unticked list; a ticked one is still returned, because
ticked sections feed instruction building, not the registry.
`parse_moc_proposal_doc` is untouched: an accepted around section is a normal
proposal.

## Extension Sections Are Skipped Entirely, Keyed on `**Extends:**` (spec 042 T4.3, SDD ADR-5, v0.44.0)

WHY: an `around:<MOC>` extension section (`### MOCxx — Extend [[X]]`) proposes
missing members of an existing MOC. It has no topic cluster, so it must never
produce a squelch signature, and it is not a new-MOC proposal, so it must never
appear as one. `moc-proposal-parser.py` is the only reader that turns it into
an item (`extend_moc`).

WHY a second key next to the `around:` Trigger skip: the Trigger skip rests on
one rendered line. If that line is missing or edited by the user, the section
would fall through to the squelch registry and a rejected extension would hide
a later topic proposal sharing its stems. The `**Extends:**` line is what makes
the section an extension, so the skip keys on it too. The regex is anchored at
the line start, like `RE_AROUND_TRIGGER`.

WHY only the section header counts (lines before the first `#### `, v0.44.1):
`moc-proposal-parser` reads `**Extends:**` only there. Matching the line
anywhere let an `**Extends:**` text in a create section's Why body hide that
create section from squelch and from parsing, while moc-proposal-parser still
created it — the two parsers disagreed about the same section.

WHY "entirely": unlike an `around:<note>` section, an extension is dropped from
all three readers — `enumerate_all_moc_sections`, BOTH lists of
`enumerate_moc_sections_split` (an accepted one is not instruction-builder
input here either), and `parse_moc_proposal_doc`. The last matters for the
CLI's moc-proposal branch: a `ConfirmedMOCProposal` built from an extension
would carry the MOC's name as a title to create. `squelch_persist` needs no
change: it hashes `enumerate_all − accepted`, and an extension is in neither.

## The Markdown Walkers Live in `lib/`, the Parser Re-Exports Them (D-08, epic #25, v0.45.0)

WHY: the file had grown to 3280 lines, far past the ~300–500 LOC guidance of
Constitution L2. Four section walkers were self-contained, each depending only
on a handful of shared line primitives. They moved out:
`lib/moc_proposal_doc.py`, `lib/daily_updates_doc.py`, `lib/tag_handler_doc.py`
and `lib/attachment_conflicts_doc.py`, with the primitives in `lib/suggestion_md.py`.
The parser keeps `main()`, the section parser, the wire builders and the
section item-key binding: about 1750 lines.

WHY re-export instead of updating every caller: `main()`, `lib/squelch_persist.py`
and about 80 test files reach these functions as attributes of the parser
module. Re-exporting each moved name keeps all of them working unchanged, and
the move changes no behaviour. The parser output over all 48 Markdown
fixtures in `tests/` was compared byte for byte before and after.

WHY the primitives moved too: a module under `lib/` cannot import from the
hyphenated `suggestion-parser.py`. Anything a walker uses has to live below it.

Two tests read the parser's source rather than calling it, and now read the
moved modules as well: the spec 038 literal harvest (`PARSER_SOURCES`, same 63
literals as before) and the ADR-7 marker test in `tests/test_link_members.py`.
The rationale sections above still describe the moved functions. Only their
file changed.

## `source_run_ids` Names the Pass 1 Runs Behind the Output (spec 052 T2.2, v0.46.0)

WHY: Pass 2 may delete a source only if its body is still the one Pass 1 read. Those hashes are
stored under the id of the Pass 1 run, and `parsed-suggestions.json` is all the renderer gets, so
the parser has to pass the id on. The list holds the id of the document, then the id of a merged
fan. A document without a usable id adds nothing.

WHY the id follows the authority of the run: an edited wire is the only source of its output
(ADR-026), so its id counts and the frontmatter is not asked, even if the wire has none. When the
Markdown is used, the ids come from the frontmatter.

WHY the companion merge sets the field again: `build_from_wire` sees one combined wire that carries
the primary's id only. Without the fan's id the sources the fan read would be judged by the text the
primary run read.

The rules for a single id are in `lib/source_run_ids.md`.

## Places and Members Go by the Shown Number (spec 052 T5.5, v0.47.0)

WHY `anchor_map_from_doc` and `item_keys_by_section_id` both read `section_ids.by_heading`: the first went by
`sections[].id`, the heading shows `suggestion_id`. See `docs/tomo/scripts/lib/section_ids.md`.

WHY the members of a proposed MOC go by the suggestion, not by its source: they went from the number to the source's
name and from there to whichever confirmed note of that name came last. A source with two notes put the wrong one into
the MOC, on both paths, and the wire already had the right number. The rule is in
`docs/tomo/scripts/lib/proposed_moc_block.md`.

## Force Atomic Note Goes by the Source (spec 052 T5.5, v0.49.0)

WHY every step of the reconciliation compares `Sources.of`: see `docs/tomo/scripts/lib/source_identity.md`. The
earlier "one derivation for both paths" (#165) still holds: there is one function, it only takes the path now.

WHY a proposal of an unclear source stops its name: it can be the one that was asked for. Parking the tick would ask for
the same proposal again on every run.

WHY two edited wires keep an approved main note unless the companion has an approved one of the same source: the
companion's version replaces a deferred note. Dropped without a replacement, the main note was not filed, and its
accepted daily entry counted as all there was of the source and deleted it.

## The Approved Groups Travel in the Output (spec 052 T5.5, v0.50.0)

WHY `tag_handler_groups` stands beside the ids: an id is the same in every run, and the files behind it belong to the last
one. The parser knows the run of the document, so it looks the groups up, also for an edited wire. The key is there
whenever the document has a group, and empty when the user has declined them all (v0.51.0): the renderer then knows that
the document was decided. See `docs/tomo/scripts/lib/approved_groups.md`.

WHY `main` adds it and not `build_from_wire`: neither the wire nor the document holds the place of a group, and
`build_from_wire` gets the wire alone.

WHY the attachment remedies use the same document as everything else (v0.50.1): they read `suggestions-doc.json` whatever
run it was from. See `docs/tomo/scripts/lib/suggestions_doc_source.md`.

WHY suggestions, new MOCs, the day and attachments are read from the document without the Tag-Handler Updates section
(v0.51.1): the text of a group can hold any line. See `docs/tomo/scripts/lib/tag_handler_doc.md`.

WHY a suggestion begins only at `### S01 — …` or at an id the document offered (v0.52.0): a heading of the user's such as
`### T5.5 done` or `### S24 Ultra` was read as a suggestion. It took the lines below it, ticks included. The user can change
the heading of a suggestion, for example take the dash out. Its number is in the structured document then, so it still
counts. A document without any such heading is written by hand or older than the renderer, and is read by the old rules.
The rules for where a part ends and what a box says are in `docs/tomo/scripts/lib/suggestion_md.md`.

WHY a box in the list of MOCs has to begin with the link: `- [x] Ask [[Anna]]` there made a MOC of that note. A box without a
link no longer takes the Placement line away from the MOC above it.

WHY only the line `**Decision …**` ends that list (v0.52.1): any bold label did, also one of the user's (`**Important:** ask
Anna`). The ticked MOCs below it were read as decisions about the note, and their links were lost without a word.

WHY a MOC is compared with those the document offered (v0.53.0): a name can hold what ends a link. `[[…/[JIRA-1] Nights]]` was no
link, so its tick was lost without a word. `[[…/C# nights]]` was a MOC `C`, and the entry went to whatever note was found
under that name. The same rule as for the log links, see `docs/tomo/scripts/lib/daily_updates_doc.md`.

WHY emphasis marks in front of a link in the list of MOCs are passed over (v0.53.1): the user can add a MOC by hand and make it bold.

WHY the boxes below the daily entries are read last (v0.54.0, spec 052 T5.6): whether a note is made of the source is known only after the
Force Atomic promotions. The rules are in `docs/tomo/scripts/lib/delete_box.md`.

WHY the boxes of a suggestion are read together after its last line (v0.54.1): what a box with more words than its label says depends on the
others. See `docs/tomo/scripts/lib/suggestion_md.md`. The decision line tells which boxes are those of the document. A suggestion without
one, the light block, offers no `Approve`, so a task such as `Approve the budget` is none there.

WHY `Keep source files` beats `Delete source` (v0.54.1): with both ticked on a declined suggestion the note was deleted.

WHY a declined suggestion with `Keep source files` ticked carries a cause (v0.54.2): only approved suggestions took the tick along. The note was
deleted all the same, for an accepted line of the day, for another suggestion of it that was approved, or for `Delete source` at another one.
The cause goes the way of the Delete box (`docs/tomo/scripts/lib/delete_box.md`): it holds back every deletion of the note in one place, the
coverage check knows about it, and the user reads why the note stays.

WHY `Keep source files` at a suggestion survives `Force Atomic Note` (v0.54.3, spec 052 T5.6): a weak suggestion with entries for the day
offers both boxes. The note from the companion document took the place of the suggestion, and its record went with it, so an
accepted entry deleted the note all the same. Now the note from the companion document takes the tick along. When none is made, the
record of the declined suggestion stays. The same holds for the two JSON files.
