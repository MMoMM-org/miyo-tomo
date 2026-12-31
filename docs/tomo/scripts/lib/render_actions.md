# WHY: lib/render_actions.py

> Rationale for decisions in `tomo/scripts/lib/render_actions.py`.
> Instruction-set action builders: turns the rendered manifest, confirmed
> items, and daily/skip inputs into the ordered `actions[]` list. Only
> non-obvious decisions are recorded here.

## Module Layout: a Facade Over Nine Builder Modules (#216)

WHY the file was split: at 2682 lines it was far past the Constitution's
~300–500 LOC of dense logic per file. The split moved code verbatim along the
seams below; no behaviour changed. `render_actions.py` stays the public facade
and re-exports every name it used to define, so `from lib.render_actions
import X` keeps working for every caller and test.

| Module | Holds |
|---|---|
| `render_actions.py` | `build_actions`, the path-shape contract (`_check_path_shape`, `_validate_action_paths`, `_CONTROL_CHARS_RE`), `assert_no_dangling_dependencies`, `DEFAULT_ASSET_FOLDER`, `_build_skip_actions`, re-exports |
| `render_emit.py` | `_next_id`, `_inbox_join`, `_wikilink`, `_origin_key`, `_disambiguate_filename` |
| `render_up_preservation.py` | Rule 4.x: `emit_up_preservation_actions`, `_build_up_preservation_actions` |
| `render_moc_actions.py` | `_build_create_moc_actions`, `_link_to_moc_action`, `_build_link_to_moc_actions`, `_build_moc_extension_actions`, `_moc_linked_members`, `_link_key` |
| `render_garden_actions.py` | `build_garden_audit_actions`, edit_note_text and edit_frontmatter builders, `UnsupportedShapeError` |
| `render_inbox_actions.py` | `_build_move_note_actions`, `_build_move_asset_actions`, `_resolve_daily_path`, `_build_daily_update_actions` |
| `render_source_actions.py` | `group_id` loader, `_tag_handler_group_has_resolvable_target`, insert_under_marker and delete_source builders |
| `render_withhold.py` | `validate_destinations` and its clash helpers, the shared withdrawal machinery |
| `render_dependents.py` | `declare_dependencies`, `withdraw_dependents`, `withdraw_unjustified_deletes` (spec 052) |
| `render_member_lines.py` | `MemberLines`: the relationship lines of the notes MOCs list, one action per note and marker (spec 052) |
| `garden_relationship_lines.py` | `GardenLines`: the garden-audit fixes that meet on one parent line (spec 052) |
| `relationship_producers.py` | Configuration, note reads and records both of them share (spec 052) |
| `render_attachment_withhold.py` | `suppress_moves_for_unfiled_attachments`, `claimed_rendered_files`, `manifest_without_withheld_staging` |
| `render_contested_links.py` | `contested_note_names`, `qualify_contested_moc_links` |

WHY the path-shape contract stayed in the facade: `instruction-render.py`
imports `_validate_action_paths` from here, and a test patches
`render_actions._check_path_shape` to watch the guard run. A function looks
names up in its own module, so the guard and the function it calls stay
together where the patch lands.

WHY the gate, the insert builder and the delete builder share one module:
the gate is ADR-5's single predicate, and a test patches it once to prove
both builders consult it. That only works when both builders read it from
the same module, so all three moved together and the test now patches
`lib.render_source_actions`.

The rationale sections below still apply. Each names the function it
explains; the table says which module holds it now.

## `_dest_join` / `_asset_dest_join` Live in `lib/vault_paths.py` (spec 039 T1.4)

Both path helpers moved to `lib/vault_paths.py` so the shared folder lookup
(`lib/vault_folder_lookup.py`) can key by them without importing this module.
This module re-exports both names. Why `_asset_dest_join` exists at all is
recorded in `docs/tomo/scripts/lib/vault_paths.md`.

## Global Dedup, Not Per-Item (spec 031)

WHY `_build_move_asset_actions`'s `seen` set spans the WHOLE manifest instead
of resetting per manifest entry, unlike the `audio_peer` precedent at `:2157`
(`{mn.get("audio_peer") for mn in moves if mn.get("audio_peer")}`, which
dedups within one ORIGIN-STEM GROUP): an audio peer belongs to exactly one
origin note by construction, so per-group dedup is correct there. An
attachment has no such constraint — two entirely unrelated notes can embed
the same image — and PRD Feature 4 requires exactly one `move_asset` for it
regardless of how many notes embed it. Keying the `seen` set on the resolved
FULL PATH (never the basename) matters independently of dedup scope: two
different files sharing a basename in different folders must NOT collapse
into one entry (that is the destination-collision case below, a different
outcome). Tests exist for both failure directions — basename-keyed dedup and
per-item-scoped dedup — because each fails silently (no exception, just a
wrong count) if reintroduced.

## Destination Collision: Skip and Report, Never Overwrite (ADR-3)

WHY a destination-claim map (`claimed: dict[destination -> path]`) rather than
letting a second attachment silently overwrite the first at apply time: two
DIFFERENT source files can share a basename in different subfolders
(`Images/karte.jpg` and `Scans/karte.jpg`), and the flat asset folder gives
both the same destination filename. ADR-3 chose skip-and-report over
renaming (a Should-have, deferred) or failing the whole run: the first claim
wins, the second is skipped, printed as a `[warn]` to stderr, and returned in
`_build_move_asset_actions`' second return value (see below) so the user
sees it in the rendered document, not just in a log they may never read.

## `_build_move_asset_actions` Returns `(actions, skipped)`

WHY the function returns a tuple instead of always emitting an action (with
an `error` sentinel to be filtered post-hoc, the `filter_unappliable_relationships`
pattern used elsewhere in this codebase): that pattern exists because the
add_relationship failure (a missing or non-markdown child note) is discovered
at a LATER Kado-resolution step, after the action has already been built —
sentinel-then-filter is the only way to surface it. `_build_move_asset_actions`
knows whether an attachment is filable (basename present, no collision) at
build time, before it ever constructs an action dict, so it can simply not
emit the bad one and return the reason directly — no sentinel field ever
needs to reach (and then be stripped from) an action shaped for the wire.
`build_actions()` propagates this as its own second return value,
`skipped_assets`, which is why its signature changed from `-> list[dict]` to
`-> tuple[list[dict], list[dict]]` — every existing and new caller unpacks
the tuple.

`concepts.asset` is read via `cfg.get("concepts.asset", DEFAULT_ASSET_FOLDER)`,
not `cfg["concepts.asset"]` (unlike `cfg["concepts.inbox"]`, read by bracket
access a few lines above it): bracket access would `KeyError` on every
pre-existing test across the suite that builds a bare `cfg` dict for
`build_actions()` without that key — ten-plus call sites, most outside this
module's ownership. `DEFAULT_ASSET_FOLDER` is a module constant here
(`"Atlas/290 Assets/295 Attachments/"`) so `instruction-render.py`'s
`CONFIG_DEFAULTS["concepts.asset"]` can reference the SAME value instead of
restating the literal — two independent layers (`load_config()` for real
profile loads, this `.get()` for hand-built test cfgs) sharing one source of
truth rather than two copies that could silently drift apart.

## ADR-5 Makes an Attachment `delete_source` Structurally Impossible

WHY `_build_move_asset_actions` needed no `delete_source` guard code at all,
unlike `audio_peer` (which required an explicit exclusion elsewhere):
`_build_delete_source_actions` only ever reads `move_notes` (the list
`_build_move_note_actions` returns) as its source-of-truth for which origins
to delete — it never sees the manifest, and attachments never ride the
`move_note` action (ADR-5's `attachments` field lives only on `move_asset`,
built by a wholly separate function). There is no code path by which an
attachment path could reach `_build_delete_source_actions` at all, so ADR-6
("an attachment move never implies a deletion") holds by construction, not by
a filter someone could forget to update. `tests/test_031_t2_2_move_asset_emission.py`
pins this at the `build_actions()` level rather than merely assuming it —
mutation-tested by temporarily emitting a leaked `delete_source` for an
attachment path and confirming the test catches it.

## Every Inbox Path Goes Through One Resolver (spec 034 T5.0)

WHY the five sites that used to compose `<inbox>/<stem>` inline now all call
`render_helpers.resolve_source_path`: the composition was correct only while
inbox discovery ran at `depth=1`, which guaranteed every note sat at the inbox
root. Phase 3 made discovery recursive and removed that precondition — but not
the code, in four files that never adopted `item_key`. Five separate spellings
of the same assumption is how the same defect survives four task-level reviews:
each diff is locally correct and none of them shows the assumption.

The resolver takes `item_key` (the vault-relative path, verbatim — ADR-1) and
falls back to the reconstruction only when no key is present, so a suggestions
document produced before spec 034 still renders exactly as it did. Verified by
comparison against the pre-change builder: for a keyless input the emitted
action list is byte-identical; with a key, the action count and every action's
key set are unchanged and only path VALUES move (CON-4 — a correctness fix, not
a shape change).

`audio_peer` deliberately uses `resolve_sibling_path`, not `resolve_source_path`:
`item_key` is the note's path, and the audio file is not the note. Triage pairs
audio to a transcript by containing folder plus stem
(`inbox-triage.check_audio`), so the peer's folder is the note's folder — the
inbox root is wrong for it whenever the note is not at the root.

The tag-handler group site (source 4 of `_build_delete_source_actions`) routes
through the resolver too even though its `source_paths` are vault-relative by
contract and the fallback can never fire. One rule for every inbox path in the
module means there is no second spelling left to drift.

## `:967` Is the Site That Could Delete the Wrong Note (spec 034 T5.0)

WHY the daily-only `delete_source` gets a comment when the other four do not:
it is the only one of the five that emits a DELETE for a note the run never
rendered, and it had no bare-stem guard at all — it composed the inbox root
unconditionally. Reachability was established with a fixture before the fix
rather than assumed: a subfolder note whose content is fully captured in a
daily note produces exactly one `delete_source`, and on both parser paths it
named `<inbox>/<stem>.md`. With a same-named note at the inbox root that the
run did not include (one left over from an earlier run, say), that action names
the root note. Hashi executes instruction sets, so this is a wrong delete at
the CON-4 boundary.

A daily-only item gets no per-item section, so the display stem is the only
thing the rendered document carries for it — which is why its identity is
recovered from the structured doc rather than from the markdown
(`suggestion-parser.enrich_daily_updates_with_item_keys`).

## The Delete Bookkeeping Joins on the Note, Not the Filename (spec 034 T5.0b)

`_build_delete_source_actions` joins three inputs that describe the same inbox
note in three different spellings — a confirmed item (`source_path`, display
text), a move_note origin (`source_inbox_item`, already a resolved path) and a
daily entry (`source_stem`, display text). Six collections carried that join:
`confirmed_stems`, `expected_by_stem`, `keep_source_stems`, `seen`,
`daily_stems`, `moves_by_origin`. All six keyed on the bare filename stem, and
recursive discovery (Phase 3) lets two notes in different inbox subfolders
share one. Each collection therefore collapsed two distinct notes into one
bucket. They now key on `_origin_key` — the resolved vault-relative path
(ADR-1), which is per note.

`_origin_key` strips a trailing `.md` and nothing else. That is not cosmetic:
the three inputs disagree about exactly that one extension (a confirmed item's
`source_path` carries it, a daily entry's `source_stem` does not, a move_note
origin has been through `_ensure_md_extension`), and they must still land in
one bucket. Every other extension is significant — an `.m4a` origin and an
`.md` note of the same name are different files, and the old `_stem` (which
also stripped only `.md`) already treated them as such. Preserving that is what
keeps a `keep_source` on a voice source from suppressing a same-named note's
delete.

### What the OQ6 Denominator Now Counts

`expected_by_key` is the completion gate's denominator: the gate holds a
`delete_source` back until every approved atomic for an origin is represented
in `move_notes` (OQ6 / PRD/A9). It now counts **the approved atomics of one
specific note, identified by its path** — not of every note sharing that
filename.

That is the meaning the gate was always reaching for. The gate exists to answer
one question about one file: *is everything I am about to delete already
captured somewhere else?* A namesake in another inbox folder is a different
file, and how many atomics it produced, or whether they rendered, says nothing
about whether this one is fully captured. Sharing a denominator got that wrong
in both directions, and neither was a rounding error:

- **Under-count → permanent defer.** Two namesakes, two atomics from A (both
  rendered) and one from B (dropped before rendering): the shared denominator
  read 3 against a shared bucket of 2 moves, so `2 < 3` deferred — and it
  deferred A's delete, which was complete, on the strength of B's incomplete
  work.
- **Coincidental pass.** Two namesakes with one atomic each: the denominator
  read 2 against a bucket of 2, the gate passed, and `moves[0]` emitted a
  single delete — one origin deleted, the other silently left behind.

The re-key was not made to turn a test green; the two tests that pin these
(`test_oq6_denominator_counts_this_notes_atomics_only`,
`test_two_confirmed_namesakes_each_get_their_own_delete`) assert the meaning
above, and the emitted count differs from the old behaviour in both.

### The Reason Strings Are Part of the Fix, Not Cosmetics

Under CON-2 the user approves on what the rendered document says, so a reason
that is wrong about *which* note did what is a wrong basis for approval even
when the resulting action is safe. Two strings were:

- `"Origin consumed by N atomics."` named A while one of those atomics came
  from B (`moves_by_origin`).
- `"+ daily"` credited A with B's daily capture (`daily_stems`).

Both now derive from the same per-note key, so each names the note that caused
it. `test_daily_suffix_still_fires_for_the_note_that_earned_it` is the positive
control: re-keying must not make the suffix unreachable, only correctly
attributed.

### Fail-Safe Before, Correct Now

Every direction of the old collapse failed *safe* — the second note's source was
left undeleted and re-proposed next run; the wrong note was never deleted. That
is why T5.0 deliberately left this alone: re-keying the completion gate changes
that gate's logic, which is a behaviour change rather than an addressing fix,
and it did not belong inside a task about addressing. It is recorded here so
the reason the old code looked defensible is not lost: it was not a latent
data-loss bug, it was lost cleanup plus a mis-described review document.

### Reachability Dictated How Each Case Is Driven

`tests/test_034_t5_0b_delete_bookkeeping_item_key.py` drives the two
confirmed-namesake cases by calling `_build_delete_source_actions` directly,
because they are wire-path-only today: the `#116` filter
(`render_resolve.filter_missing_source_notes`) drops two confirmed items
carrying templates on the markdown path before `build_actions` ever runs. Put
through a markdown-path fixture those cases never reach the function and pass
vacuously against broken code. The two daily-entry cases are live on both
parser paths — T5.0 recovers `source_item_key` from the suggestions doc for
markdown and wire alike — so both are parametrised over both paths, and each
asserts the keys actually arrived before asserting the deletes.

### The Paired Consumer Collapsed Too — Closed by T5.0c

`instructions-diff.py`'s `derive_expected()` — its `confirmed_stems` set and the
`daily_only_seen` collision check inside it — derived the EXPECTED
`delete_source` count with the same shape this section removes: both were
stem-keyed, so a daily-only namesake's expected deletion was suppressed by a
same-named confirmed item. Two of the four cases above (the daily-only pair, and
confirmed-plus-daily-only) emitted one more `delete_source` than that module
expected, so `/inbox` reported count drift on a correct instruction set.

Why the old code looked defensible: its own `NOTE` called the stem key a
"residual collapse point until T2.3b" — a deliberate, dated deferral to a real
task. T2.3b had since landed, and nothing re-read the comment when it did, so a
stale justification kept reading as a live one.

T5.0b left it out deliberately rather than by oversight: it is a second module
with its own key semantics, and a mechanical copy of `_origin_key` breaks there.
The emitter always holds `inbox_path` and resolves every key to one canonical
spelling before comparing, so plain equality is correct here; the differ has no
`inbox_path` and must reconcile a full `item_key` against a bare `source_stem`
that names the same note. T5.0c closed it with `_same_note_as_any` — `_keys_match`
applied in both directions — rather than a set dedup. See
`docs/tomo/scripts/instructions-diff.md` (0.15.0).

## The Pass-2 Destination Guard (spec 034 T5.3)

`validate_destinations` is the binding half of PRD Feature 7. Pass 1
(`suggestions-reducer.resolve_destination_clashes`) proposes a distinct name
when two items would land on one path, but ADR-4 makes that advisory: the user
edits the suggestions document *after* Pass 1 has rendered, so nothing it
proposed can bind. This pass runs after `build_actions`, over the whole
assembled action list, and is the last point at which two `move_note` actions
claiming one destination can be stopped before Hashi executes them.

### Why Both Claimants Are Dropped

`_build_move_asset_actions` is the reporting shape this follows and the
resolution is deliberately inverted. There, the first attachment keeps the
destination and the second is skipped, because nothing is lost by skipping a
duplicate file — the note that embeds it still resolves. Here both names were
set by the user, so choosing between them would itself be a guess, and letting
emission order pick the loser leaves an approved item unfiled with no record of
why (ADR-4).

The two behaviours look alike in code and differ in exactly the place that
matters: `for claimant in claimants` versus `for claimant in claimants[1:]`. A
shape copied without noticing the inversion ships a guard that keeps one
claimant — a silent overwrite wearing the appearance of a working guard. Test
`test_two_items_claiming_one_destination_lose_both_moves` exists for that one
character; reverting it turns fourteen tests red.

### A Dropped Move Takes Its Paired Delete With It

This is the trap the task did not name and the reason the guard is not a pure
filter. `_build_delete_source_actions` emits `delete_source` for every origin
its atomics fully consume, plus one for the origin's audio peer. Dropping the
move while leaving those deletes would remove the user's inbox note *and* its
audio while refusing to file the rendered atomic — the guard would cause the
loss it exists to prevent, and on the CON-4 boundary where Hashi acts.

So the pass withdraws, for each dropped move, the `delete_source` whose
`source_path` is that move's `source_inbox_item` or `audio_peer`. The join is
the resolved vault-relative path (ADR-1), not a bare filename, so a namesake in
another inbox folder that the user explicitly marked for deletion keeps its own
delete.

`withdrawn_deletes` on the report names the deletes that were **actually**
removed, not every path a dropped move touched. An item the user marked "Keep
source files" has no paired delete, so listing its origin there would make both
the rendered report and the coverage audit claim a withdrawal that never
happened. The list is filled in after the filtering pass, from what the filter
actually took out.

The withdrawal is also correct for a *partial* drop. An origin with two atomics
of which one clashes is no longer fully consumed, which is exactly the
condition the OQ6 completion gate defers on (`len(moves) < expected`). The
surviving atomic is still filed; the origin keeps its source.

`link_to_moc` actions for a dropped note are deliberately **not** removed. The
bullet lands on the parent MOC as an unresolved forward link, which Obsidian
renders as such and which resolves the moment the user renames and re-applies.
Removing them would need a title join, and a third item filed to a different
folder under the same title would be dropped with them — a real loss traded for
a cosmetic one.

### The Vault Half Reads a Listing, Never a Probe

`make_folder_listing` issues one `list_dir(folder, depth=1)` per distinct
destination folder, cached for the life of the closure. This is not a style
preference. A per-name `note_exists` probe answers with whatever Kado's own
case semantics decide, and CON-7 forbids this spec from running against a live
vault to find out what those are — so a probe would make the guard's
correctness depend on an unmeasured behaviour. A listing returns the folder's
real filenames, which puts the fold in Tomo where a test can reach it, and
carries the vault's own spelling for the report.

It was the twin of the Pass-1 reducer's folder lookup until spec 039 T1.4
re-based it on that lookup: `make_folder_listing` is now the `.md` view of
`lib/vault_folder_lookup.VaultFolderLookup`, so Pass 1 and Pass 2 compose
through `_dest_join` and fold the same way by construction, and a lookup handed
in is shared with every other reader of the same folder. Why the cache holds
the raw listing and how folder state is classified: see
`docs/tomo/scripts/lib/vault_folder_lookup.md`.

The cache key is the folder `_dest_join` derives, not the raw string. T5.2
shipped a raw-`location` cache and fixed it in `00eb712`, where a trailing slash
listed one folder twice. The pass itself derives the folder from the already
composed destination, so it cannot reach `make_folder_listing` with an
unnormalised spelling — which is why
`test_one_listing_per_folder_however_the_folder_is_spelled` asserts on the
closure directly. Driven through the pass, that test passed against a
raw-keyed cache: it was vacuous, and the mutation sweep is what found it.

Kado failing is not a collision. An unreachable folder reads as empty, so the
vault half degrades and the run-internal half keeps working (ADR-4). The
alternative — treating an error as a clash — would drop two legitimate moves on
a transport blip.

### Folding Is Fail-Safe, Not a Claim About the Filesystem

Destinations compare `casefold()`-equal (CON-6). `casefold()`, not `.lower()`:
these are German notes and `ß` folds to `ss`, which `.lower()` leaves alone —
`Strasse` and `Straße` are one file on a folding filesystem and would otherwise
both be emitted.

CON-6 records this host as case-insensitive, verified. Tomo is not only run
here, and on a case-sensitive filesystem `Dresden.md` and `dresden.md` really
are two files, so folding invents a clash — and ADR-4 drops both claimants, so
a false positive costs two legitimate moves. Fold anyway, because the two
errors are not comparable: not folding on a folding filesystem loses a note
silently and unrecoverably; folding on a case-sensitive one costs a rename the
user can see and undo. CON-7 forbids resolving this by measurement, so the
asymmetry is the reason, not a guess about what is underneath.

Only the comparison folds. Every destination the report displays keeps the
casing its author wrote — the claimants' as the user named them, the vault's as
the vault holds it — and a case-only clash SAYS the difference is case. On a
case-sensitive filesystem those are two visibly different names, and "duplicate
name" alone would read as a bug in Tomo rather than a warning.

### The Report Leads the Document

`render_md` puts the clash block **first**, before every action section. Every
other report in that file is a skip the user can act on later; this is the only
place where an item the user approved was deliberately not filed, so it must be
read before the action list rather than after it. It names both claimants by
their source notes, states that those sources are untouched in the inbox, and
says the remedy: rename one and re-run Pass 2, no need to restart the run.

The same list reaches `instructions.json` under the permissive `tomo` block, so
Hashi ignores it and the wire schema is untouched (CON-4). Metadata only: ids,
titles, paths and the reason — never note content.

### The Paired Consumer, Fixed Here Rather Than Deferred

`instructions-diff.derive_expected` counts an expected `move_note` per confirmed
item and an expected `delete_source` per non-kept origin. A withheld move is
neither, so before `_subtract_destination_clashes` the audit reported
`RESULT: FAIL — count or coverage mismatch` on a **correct** instruction set:
`move_note 2 → 0`, `delete_source 2 → 0`, and `file=[MISSING]` against both
items. `synthesis-conductor.md`'s coverage audit step makes that fatal — STRICT, stop, report
the diff verbatim — so a clash would have halted the run with a message
blaming Tomo for drift instead of naming the clash.

T5.0b deferred an equivalent divergence to T5.0c and was right to: that one
pre-existed its diff. This one does not — the withholding is what T5.3 adds, so
the expectation it invalidates is T5.3's to repair. The subtraction mirrors
`_subtract_skipped_daily`, and the audit now emits a note naming how many moves
were withheld and pointing at the `Not filed` section.

The move join is `_keys_match`, not set membership: a clash entry's
`source_inbox_item` is the inbox-joined path a rendered action carries, while
`by_item`'s key comes from `confirmed_items` and is never inbox-prefixed — the
same asymmetry T5.0c had to respect one function over. Deletions match on the
raw path first and the bare stem second, because `derive_expected` appends an
audio peer under its full path and an origin under its stem.

### Found While Sweeping, Deliberately Not Fixed

A repo-wide grep for destination composition (`_dest_join`, `_asset_dest_join`,
`"destination":` writes) and claim tracking (`claimed`, `by_dest`, `seen`,
`used_filenames`) turned up three sites this guard does not cover. None is
fixed here; each is recorded so the next task does not have to re-find it.
**(1) and (3) were folded together by T6.0 — see "Three Keys Folded, One Left
Exact" below. (2) is still open and is now T6.0b.**

1. **`_build_create_moc_actions`'s `by_dest` compares destinations by exact
   string.** — **CLOSED by T6.0.** Two approved MOC proposals named
   `Travel (MOC)` and `travel (MOC)` in one folder both emit a `create_moc`,
   and the second overwrites the first on apply — dropping the first's
   children, which is the `#67` failure that guard was written for. The guard
   is real; it just does not fold, and CON-6 says this filesystem does.
   `validate_destinations` does not close it: it groups `move_note` only.
2. **An atomic and a MOC can compose the same destination** — an atomic named
   `Travel (MOC)` filed into the MOC folder. `_build_create_moc_actions` dedups
   create_moc against create_moc, `_build_move_note_actions` has no guard at
   all, and Pass 1's check compares atomics against atomics. T5.2 recorded this
   in `docs/tomo/scripts/suggestions-reducer.md`; T5.3's brief does not cover
   it either. Dropping a `create_moc` cascades into the `link_to_moc` and
   up-preservation actions that target it, which is a behaviour change, not an
   addressing fix.
3. **`render_resolve.py:213`'s `create_moc_by_dest`** keys the same composed
   destination by exact string. — **CLOSED by T6.0, in the same change as
   (1).** It is a paired consumer of (1) and would need the same treatment if
   (1) ever folds.

## An Attachment Clash Keeps Its Note in the Inbox (spec 034 T5.4)

`suppress_moves_for_unfiled_attachments` is the second post-pass over the built
action list, sibling to `validate_destinations` and wired beside it in
`instruction-render.py`. It **reverses spec 031 T2.4**
(`docs/XDD/specs/031-inbox-attachment-filing/plan/phase-2.md:85`), which
required that an attachment collision leave the note's own move alone. That
phase-2 line is left intact as the historical record; the reversal is recorded
here and in the inverted test's module docstring
`[ref: PRD/Feature 8, SDD/ADR-6]`.

WHY the reversal: a note filed into the permanent collection while the file it
embeds stays in the inbox depends on that file indefinitely. Moving a note does
not carry its attachments, and nothing is ever moved that was not instructed —
so "next run will file it" is false. T2.4's decision was correct while a flat
inbox made a basename clash unreachable; recursive discovery made it reachable.

### WHY a Post-Pass Rather Than an Inline Suppression

Inside `build_actions`, `_build_move_asset_actions` runs *before*
`_build_delete_source_actions`. The paired `delete_source` for a note's origin
and its audio peer therefore does not exist yet at the moment an attachment is
skipped, so an inline suppression has nothing to withdraw. Dropping the move
and leaving the delete standing is strictly worse than the bug being fixed: the
note stays in the inbox and its source is deleted anyway, losing the note
outright instead of filing it incompletely. The post-pass sees the finished
list and can withdraw both.

### WHY the Skipped Entry Carries `owner_source_items`

A skipped entry was `{"source", "destination", "reason", "kind"}` — nothing on
it named the note that embedded the attachment, so a post-pass receiving it
could not tell which move to suppress. The owner is recorded as the note's
**resolved source path**, derived through `resolve_source_path` +
`_ensure_md_extension`, exactly as `_build_move_note_actions` derives
`source_inbox_item`. One derivation, one helper: composing `<inbox>/<stem>.md`
by hand is what T5.0 caught silently dropping every subfolder note in Pass 2,
and here it would suppress the wrong note — proven by reverting the join to a
stem composition, which files the real owner (`100 Inbox/Reise/Elbe.md`) and
suppresses an unrelated root-level namesake (`100 Inbox/Elbe.md`) instead.

It is a **list**, not a single key: the global `seen` dedup examines each
attachment path once, but several notes can embed that one path. A link
recording only the first note leaves the others filed with an embed pointing
into the inbox — the same residue, one note over.

The field is invisible to both existing `skipped_assets` consumers:
`render_md.py` renders `source`/`reason`/`kind`, and `instruction-render.py`
projects `source`/`destination`/`reason` into the JSON. Neither changes.

### WHY the Withdrawal Mechanism Is Shared, Not Copied

`_paired_delete_candidates` and `_drop_moves_with_paired_deletes` were
extracted from `validate_destinations` and are used by both passes. The two
drop moves for different reasons and report them separately, but the withdrawal
itself is one behaviour. A second copy is the duplication `docs/XDD/backlog.md`
records twice for this file, and the drift a second copy produced in
`instructions-diff` cost T5.0c a task of its own.

`withdrawn_deletes` names deletes that actually existed. A `keep_source` item
has no paired delete, so listing its origin would make both the document and
the coverage audit claim a withdrawal that never happened — the over-claim T5.3
shipped and fixed in `76ae8be`.

### WHY the Two Passes Compose Without Double-Counting

`instruction-render.py` runs `validate_destinations` first and the attachment
pass over its output. A move that pass already dropped is simply absent, so it
is never withheld or reported twice, and its already-withdrawn delete cannot be
counted again. Suppressions whose `dropped` list is empty are not returned at
all: the attachment itself is already reported through `skipped_assets`, and an
empty entry would render a section heading over nothing.

### WHY Its Own Section in `instructions.md`

"Two items claim one destination" is fixed by renaming a **note**; "its
attachment could not be filed" by renaming a **file**. Under CON-2 the user
approves on what that document says, so a reader who cannot tell the two apart
cannot act on either. Hence a separate `## Not filed — an attachment could not
be filed with it` section rather than a second bullet kind under the clash
heading.

### The Paired Consumer, and a Pre-Existing FAIL Closed Here

`_subtract_destination_clashes` was renamed to `_subtract_withheld_moves` and
is now called for both withholding lists — one function over both, for the same
reason the emitter shares one withdrawal.

Measured on HEAD before this change, a skipped attachment **already** produced
`RESULT: FAIL` on a correct instruction set: `derive_expected` counts one
expected `move_asset` per distinct attachment path on the confirmed items,
while `_build_move_asset_actions` deliberately emits none for a refused one
(`move_asset expected=2 actual=1 [DIFF]`). That gap dates to spec 031 and was
unreachable until recursion made a basename clash possible. It is closed here
by `_subtract_skipped_assets`, not because T5.4 caused it, but because T5.4
makes the clash a normal outcome and `synthesis-conductor.md`'s coverage audit
step halts the run on a diff mismatch — a guard whose own audit stops the run is not
shippable.

### Found While Sweeping, Deliberately Not Fixed

The T5.3 sweep above listed three exact-string destination sites. The same grep
run against the **attachment** half turns up a fourth, previously unlisted:

4. **`_build_move_asset_actions`'s `claimed` dict keys on the exact destination
   string.** — **CLOSED by T6.0; see "Three Keys Folded, One Left Exact"
   below.** `100 Inbox/A/Ufer.jpg` and `100 Inbox/B/ufer.jpg` compose two
   different keys, so both emit a `move_asset` into the flat asset folder and
   the second overwrites the first on a case-insensitive filesystem (CON-6) —
   with no skip recorded, so T5.4's suppression never fires and both notes are
   filed. Same shape as (1) and (3), one function over. Not fixed here:
   folding this key changes which attachments are skipped, which changes what
   T5.4 suppresses, and that is a behaviour change rather than the join this
   task is about.

### An SDD Inconsistency, Recorded Not Resolved

`solution.md`'s "Complex Logic: the destination validation pass" walkthrough,
step 3, says that on an attachment clash "**neither** is emitted, and each
suppresses its own note's move". PRD Feature 8's second acceptance criterion
says the opposite and the plan repeats it: "the first note and its attachment
are filed normally — one note's clash does not hold up the other". The PRD is
the requirement of record and is what the code does; the attachment guard stays
first-claim-wins and only the refused claimant's note is held back.

## A Withheld Move Takes Its MOC Bullets With It (spec 034 T5.5)

Found by reading the rendered instruction document as prose, after 3596 tests
and six review gates had passed. Both Dresden moves were withheld by
`validate_destinations`, and the document still instructed the user to add
`- [[Dresden]]` to `Travel (MOC)` — a bullet pointing at
`Atlas/202 Notes/Dresden.md`, a path this run had just guaranteed would hold
nothing. The guard exists to stop one note overwriting another; it was writing
a dead link instead. T5.3 shipped naming this exact risk as the assumption its
diff could not verify ("that `link_to_moc` bullets for a dropped note are
harmless"); the T5.5 document is the counter-example.

### WHY Withdrawal, Not a Separate Report

The alternative was to leave the bullet and warn about it. That fails the
user's actual workflow: they apply the checklist top to bottom, and a warning
elsewhere in the document does not stop a checkbox from being ticked. It also
contradicts what the section already promises — "no move was emitted for the
items below, deliberately" — while emitting the move's consequence. Withdrawal
is the same treatment the paired `delete_source` already gets, for the same
reason: an action that only makes sense alongside a move must not outlive it.

### WHY the Join Is the Title, Not the Path (and Why That Is Not the ADR-1 Trap)

Everywhere else in this module an item is addressed by `item_key` / resolved
path, never by display stem — a stem is shared by two notes in different inbox
folders. A `link_to_moc` is the one exception, and deliberately: `_emit` dedups
by `(target MOC, source title)`, so one bullet can have **several** authors and
there is no single origin path to join on. Title is not a weaker proxy for the
link's identity here; it *is* the link's identity, the key it was minted under.

`_orphaned_link_titles` therefore withdraws on "no surviving author", not on
"some author was dropped": the dropped titles minus the titles still written by
a surviving `move_note` or `create_moc`. That subtraction is what answers the
question the brief asked — can a `link_to_moc` legitimately exist for a note
with no move? Yes, three ways, and each is protected by it:

1. **A `create_moc`'s own parent bullet.** A new MOC has no `move_note` at all.
   Blanket "no move ⇒ withdraw" would strip the up-link of every new MOC in
   every run that also happened to hit a clash.
2. **The garden-audit branch.** `build_garden_audit_actions`' `file_note`
   emits a `link_to_moc` for a note **already in the vault** and no `move_note`
   whatsoever. `validate_destinations` runs over that branch too.
3. **A surviving namesake.** A `create_moc` titled `Dresden` can be the
   remaining author of `- [[Dresden]]` after two atomic notes of that name
   clash with each other. The bullet stays; it now describes only the MOC.

### WHY It Lives in `_drop_moves_with_paired_deletes`

Both post-passes withhold moves, and the withdrawal is one mechanism with two
callers — the shape T5.0c had to repair one module over after a second copy
drifted. `_links_for` splits the run's withdrawn bullets between the two
reports on the same title key they were withdrawn under, so the two can never
disagree about which bullet belongs to which section.

### The Paired Consumer

`instructions-diff.derive_expected` counts one expected `link_to_moc` per item
per parent MOC. Withdrawing a bullet without subtracting it makes the audit
report `RESULT: FAIL — count or coverage mismatch` on a correct instruction
set and halts the conductor. `_subtract_withheld_moves` now subtracts the
withheld item's own `expected_links` alongside its `move_note`.

That subtraction was already owed **before** this change: two same-titled items
under one MOC expect 2 bullets and emit 1 (the emitter dedups, the audit does
not), so the pre-fix scenario failed the audit as well — a latent FAIL the
clash path had never exercised, because every existing fixture built its items
with `parent_mocs: []`. Deriving the subtraction from `expected_links` rather
than from the emitter's `withdrawn_moc_links` report lands correctly on both:
drop one of two authors and 1 is subtracted while the shared bullet survives;
drop both and 2 is subtracted while the bullet goes.

`withdrawn_moc_links` is still recorded on each report — it is what
`render_md` conditions its "withdrawn with it" sentence on, and it makes the
withdrawal visible in `instructions.json`. The audit deliberately does not read
it: an audit that trusts the emitter's account of itself is not an audit.

## The Vault-Collision Sentence Names Two Paths Only When They Differ (spec 034 T5.5)

`_destination_clash_reason`'s single-claimant branch rendered "a note already
exists at `Atlas/202 Notes/Elbe.md`, where this run would file
`Atlas/202 Notes/Elbe.md`". The two-path form was written for the case-only
collision (the vault holds `elbe.md`, the run would file `Elbe.md`), where the
user must see both spellings to know which name the vault actually holds. On an
exact match — the common case — it names one path twice and reads like a
rendering bug, which costs the sentence its credibility exactly where it is
asking the user to go rename something.

The branch keys on `vault_note == claim_dests[0]`, not on the `case_only` flag.
The flag is computed from a spelling count and answers a related but different
question; the sentence's own condition is whether it is about to print the same
string twice, so that is what it tests.

## A MOC Bullet Outlives the Run That Wrote It (spec 034 T5.5)

`link_to_moc`'s `line_to_add` was `- [[Dresden]]`. Unlike every other line in
the instruction document, this one is written **into the vault** and stays
there. It resolved on the day it was applied, because the destination guard had
withheld the two other Dresden claimants and only one Dresden existed.

It stops resolving the moment the user does what the guard's own report tells
them to do: rename one withheld claimant and re-run Pass 2. The other claimant
then files as `Atlas/202 Notes/Dresden.md`, a second Dresden exists, and the
already-applied bullet is permanently ambiguous — in a MOC nobody revisits. The
ambiguity arrives later than the instruction, which is what makes it easy to
miss and expensive to find.

### WHY Two Passes With Opposite Timings

The fix needs two facts that are only true at different points in the pipeline,
which is why it is a pass and not a choice made at emit time:

- **`contested_note_names`** runs on the action list as built, **before** the
  two withholding passes. The withheld twin is exactly the note that comes
  back, so the claim set must include it. Taken from the survivors, the set
  sees one Dresden and renders the bare link the guard's own outcome
  invalidates.
- **`qualify_contested_moc_links`** runs **after** both guards, over their
  output, because the path it writes has to be one that will exist. The first
  implementation qualified at emit time and named the *withheld* claimant's
  `Atlas/202 Notes/Dresden.md` — a bullet pointing at a note the guard had just
  guaranteed would not exist, which is worse than the bare link it replaced. A
  test caught that before it shipped.

Since spec 052 each entry names its own move in `depends_on`, and its path is
taken from there. Before, the first surviving namesake gave the path to all.

### WHY the Display Text Comes From the Bullet, Not From `source_note_title`

`source_note_title` is the **sanitised** stem. Rebuilding from it would drop the
alias `_wikilink` writes for a forbidden-char title, so `[[Q- one|Q: one]]`
would become `[[…/Q- one]]` and the user would lose the name they typed. The
pass parses the existing bullet and keeps its display half, so the two alias
uses compose: `[[Atlas/202 Notes/Q- one|Q: one]]`.

### WHY Run-Scoped and Not Vault-Scoped

The brief asked this explicitly, because a bullet that outlives its run is a
weaker case for run-scoping than a transient document is. Run-scoped, for three
reasons and with one stated limit:

1. **The scenario is run-internal.** What makes the bullet go ambiguous is the
   run's own withheld claimant returning. Including the withheld claims covers
   it exactly.
2. **A vault answer is not cheaply available.** Kado has no basename index, so
   "does a Dresden exist anywhere" means listing folders this run never writes
   to — an unbounded scan (Constitution L1) for a display decision, and CON-7
   forbids this spec's tests from reaching a vault to calibrate against.
3. **A vault namesake in a folder this run writes to is already handled.**
   `validate_destinations`' vault half withholds that move outright, so no
   bullet is emitted for it.

**The limit, stated rather than hidden:** a namesake already sitting in a folder
this run does not touch is not seen, and its bullet renders bare. Closing that
needs a basename index Kado does not have; it is a Kado capability question, not
a render-time one.

### A Pre-Existing Limitation This Exposes But Does Not Fix

`_emit` dedups by (target MOC, source title), so two *surviving* notes with the
same filename and the same parent MOC produce ONE bullet — the MOC lists one of
them. `survivors.setdefault` therefore names the first, which is strictly better
than resolving to whichever the vault picks, but the missing second bullet is a
separate defect in the emitter's dedup key and is not this task's.

## Three Keys Folded, One Left Exact (spec 034 T6.0)

The T5.3 and T5.4 sweeps above recorded four exact-string sites and fixed none.
T6.0 folds three of them — sites (1), (3) and (4) — and deliberately leaves the
fourth shape, `seen`, exact. Site (2) is unchanged and is now T6.0b.

`casefold()`, never `.lower()`: `ß` folds to `ss` and these are German notes.

### WHY Fold at All

Same asymmetry T5.3 recorded and T5.2 acts on. On a case-insensitive filesystem
(CON-6, verified on this host), not folding loses data and cannot be undone. On
a case-sensitive one, folding costs a rename, and the user can undo it. The
fail-safe direction is the folding one.

Only comparison keys fold. `_CASE_NOTE` promises the user always reads the real
spelling, so no folded string reaches a `destination`, a `source`, a `title`, a
`reason`, or anything rendered. Every folded dict follows T5.2's shape: the key
is folded, the value is the string as its author wrote it.

### WHY `seen` Is Not a Fourth Site

`_build_move_asset_actions` keeps two exact-string collections and they are not
the same shape. `claimed` keys the **destination**; `seen` keys the **source
path**, and the asymmetry inverts there:

- Not folding `seen` on a case-insensitive filesystem: `100 Inbox/Ufer.jpg` and
  `100 Inbox/ufer.jpg` are one file seen twice. The first moves; the second
  meets a folded `claimed` and is recorded as a collision skip, so T5.4 keeps
  its note in the inbox. Wrong about the cause, conservative in effect, and
  *reported* — the user reads a line naming both paths and renames one.
- Folding `seen` on a case-sensitive filesystem: two genuinely distinct files
  collapse to one. One moves, the other is dropped with **no skip recorded at
  all** — the exact silence T5.4's guard exists to break, re-created one layer
  up.

The second bullet is what makes this a decision rather than an oversight, and it
is only unreachable *because* `claimed` folds. The pair is load-bearing: folding
`claimed` without `seen` is correct, folding both is not, and folding neither
leaves site (4) open. `test_case_differing_sources_in_one_folder_are_each_accounted_for`
pins the invariant that carries the argument — every attachment path leaves this
pass with either a move or a skip, never with nothing.

### Site (1) Has a Second Paired Consumer — Folded, Then Reverted

The T5.3 sweep named `render_resolve.py`'s `create_moc_by_dest` as *the* paired
consumer of `by_dest`. There are two. The second was found by grepping the shape
rather than visiting the named site, folded, and then reverted — the revert is
the part worth recording.

**`resolve_target_moc_paths`' `in_set`** is keyed by title stem and runs *before*
`resolve_section_names` in `instruction-render.py` (`:596` vs `:607`). Once
`by_dest` merges `travel (MOC)` into `Travel (MOC)`, a `link_to_moc` minted
against the merged spelling misses tier 1, misses tier 2 as well (the MOC does
not exist in the vault yet), and keeps `target_moc_path: null`. That action is
NOT dropped — see "What a Null `target_moc_path` Actually Does" below; the claim
that `filter_unappliable_relationships` intercepts it is wrong, and the real
consequence is worse.

Folding `in_set` fixes that and introduces something worse. `by_dest` keys the
full composed destination, so two create_moc whose titles differ only in case
survive it when they sit in **different folders**. A folded `in_set` collides
those two on one key, and `in_set[key] = dest` is last-write-wins. Measured:

    folded:  I03 target_moc='Travel (MOC)' -> 'Atlas/300 Other/travel (MOC).md'
             I04 target_moc='travel (MOC)' -> 'Atlas/300 Other/travel (MOC).md'
    exact:   I03 target_moc='Travel (MOC)' -> 'Atlas/200 Maps/Travel (MOC).md'
             I04 target_moc='travel (MOC)' -> 'Atlas/300 Other/travel (MOC).md'

The fold sends the first MOC's bullets into the second MOC. It also lets tier 1
pre-empt tier 2 for case-only matches, which redirects a bullet from an existing
vault MOC to a newly created one on a case-sensitive filesystem.

Redirecting an action is a behaviour change, not an addressing fix — the same
line T6.0b is held behind — so `in_set` stays exact and the cost is recorded
instead. `test_two_in_set_mocs_differing_only_in_case_keep_their_own_links`
guards the revert.

**The cost, stated plainly:** when two MOC proposals in ONE folder differ only in
case, `by_dest` merges them, and any `link_to_moc` minted against the merged
spelling loses its `target_moc_path`. The merged proposal's `supporting_items`
still reach the survivor, so its down-links survive; what is at stake is the
up-bullet. Closing this needs the collision handled, not the key folded — the
upstream fold at `_merge_proposed_mocs_by_name` (T6.0c, below) removes the
case-only pair before either consumer sees it, but does **not** recover the
up-bullet: a link minted from the LOSING spelling still misses the survivor's
exact key.

### What a Null `target_moc_path` Actually Does — Traced Under T6.0c

An earlier revision of this section said the unresolved `link_to_moc` "is dropped
by `filter_unappliable_relationships`". That is wrong, and the correction matters
because the real behaviour is worse than a dropped bullet.

`filter_unappliable_relationships` only inspects `add_relationship` actions
carrying a truthy `error` key. It never looks at `link_to_moc`. What actually
happens to a `link_to_moc` with `target_moc_path: null`:

- **It renders as a normal, actionable instruction.** `lib/render_md.py` emits
  `### Add link to [[<losing spelling>]] — <note>` followed by `- [ ] Applied`
  and `- **Target:** [[<losing spelling>]]`. The `- **Path:**` line is emitted
  only `if action.get("target_moc_path")`, so the null case is the same block
  minus one row. The anchor falls to its unresolved branch, which prints
  `- **Open the MOC**, find the first editable callout (e.g. `> [!blocks]`) or
  the matching section.` — instructing the user to open a MOC that will never
  exist. No warning, no degraded marker, no Skipped-section entry.
- **It validates clean.** In `tomo/schemas/instructions.schema.json`,
  `$defs/link_to_moc` requires `[id, action, target_moc, anchor, placement,
  line_to_add]`; `target_moc_path` is `{"type": ["string","null"]}` and is NOT
  required. The asymmetry is the whole reason one kind has a guard and the other
  does not: `$defs/add_relationship` **does** require `target_moc_path`, so a
  null there would be rejected by Hashi's `additionalProperties:false` wire
  schema — which is exactly why `filter_unappliable_relationships` exists for
  that kind and nothing equivalent exists for `link_to_moc`.
- **Every downstream gate passes it.** `instructions-dryrun.py`'s
  `REQUIRED_FIELDS_BY_KIND["link_to_moc"]` omits the field, and its `describe()`
  prints only `target=[[…]]`. `instructions-diff.py`'s coverage check matches on
  `source_note_title`, and `links_by_source` keys the `target_moc` **stem**,
  never the path — so the action is counted `[OK]`.

**This violates CON-2**: the user approves on what the document says. The document
says "add a link to this MOC", the checkbox invites them to tick it, and every
automated gate reports green — while the target does not and will not exist.

**Not case-specific, and pre-existing.** Nothing above depends on a case-only
collision. It fires whenever both resolution tiers miss — an unresolvable
`target_moc` of any origin. T6.0's fold and T6.0c's merge fold only made one more
route to it reachable; neither created it. Tracked as its own task, **T6.0d**.

### Found While Folding, Closed by T6.0c

**`derive_expected` counted a case-only MOC pair as two, and the fold emits one
— closed upstream.** `instructions-diff.py` counts one expected `create_moc` per
confirmed item and does no destination comparison, so two confirmed proposals
named `Travel (MOC)` and `travel (MOC)` expected two actions where the folded
builder emits one. The audit reported `create_moc expected=2 actual=1 [DIFF]`
plus a `[MISSING]` coverage row for the merged item, and `synthesis-conductor.md`'s
coverage audit step makes a diff mismatch fatal.

That was a change in failure mode, not a new data loss: before the fold the run
completed and dropped the merged proposal's children on apply; after it, the run
stopped and said so. Loud beats silent — but it was the same shape T5.4 had to
close with `_subtract_skipped_assets` ("a guard whose own audit stops the run is
not shippable"), so it was carried as T6.0c rather than left standing.

**Resolved 2026-09-08 by folding `_merge_proposed_mocs_by_name`**
(`suggestion-parser.py`), the first of the two candidate remedies recorded here
and the smaller, more honest one: it removes the divergence instead of teaching
the audit to tolerate it. The parser now confirms ONE item for a case-only pair,
so `derive_expected` and the builder agree and `by_dest` returns to being the
defence-in-depth its own comment claims it is. The rejected alternative was a
subtraction in `instructions-diff` mirroring `_subtract_skipped_assets`, which
would have needed the builder to report its merges on the wire — owing the usual
triad (strip-before-wire, paired-consumer count, schema test) for a divergence
that did not have to exist. Full rationale, including why `casefold()` rather
than `.lower()` and why the fold has to hold across the markdown path's double
merge, lives in `docs/tomo/scripts/suggestion-parser.md`.

**Still open: the losing spelling's up-bullet.** T6.0's implementer claimed the
upstream fold would also close the `in_set` bullet loss recorded above. T6.0c
traced it at HEAD and it does not. `in_set` keys the EXACT `_moc_stem(title)`
and stays exact by measurement (`b9d34e1`), so the merge survivor is indexed
under its own spelling only and a `link_to_moc` minted from the losing spelling
still misses it, keeping `target_moc_path: null` — Kado's `search_by_name` tier
cannot help either, because the MOC does not exist in the vault yet. Pinned
hard-coded in `tests/test_034_t6_0c_merge_proposed_mocs_case_folded.py`. Closing
it needs the different-folder `in_set` collision handled, not a fold.

What the null then does is the subject of "What a Null `target_moc_path` Actually
Does" above: the action is not dropped, it renders as an actionable `- [ ] Applied`
checkbox naming a MOC that will never exist, and every gate reports green. That
is a CON-2 violation, it is not case-specific, and it is tracked as **T6.0d**.

### Report-Only Sites From the T6.0 Shape-Grep

Two more destination-ish collections were examined and are **not** the same
shape:

- **`instruction-render.py:352`'s `used_filenames`** keys rendered filenames in
  `tomo-tmp/`, not vault destinations, and `slugify` lowercases its input — a
  case-only pair is already one key there. No fold needed.
- **`instructions-diff.py:454`'s `attachments_seen`** counts one expected
  `move_asset` per distinct attachment path, keyed exactly. It is the paired
  consumer of `_build_move_asset_actions`' `seen`, which stays exact — so the
  two still agree, and `_subtract_skipped_assets` already accounts for the extra
  skips the `claimed` fold produces.

## What the Null Does Now — Withheld, With Its Cause (spec 034 T6.0d)

WHY the action is **withheld** rather than emitted with an "unresolved" marker:
an emitted marker would have to be honoured by Hashi's wire schema, which means
making `target_moc_path` required on `link_to_moc` — a breaking change to a
cross-repo contract, owed a Kokoro migration note, for an action Hashi could not
apply anyway (Hashi modifies, never creates: there is no MOC to write the bullet
into). And a marked action still renders a `- [ ] Applied` checkbox unless the
renderer suppresses it, so the marker alone does not close the CON-2 gap it was
supposed to close. Withholding costs one wire field nothing and reuses the guard
`add_relationship` already has.

WHY the guard is `filter_unresolvable_moc_links`, shaped exactly like
`filter_unappliable_relationships`: both are pure functions over a marker set at
the point the cause is known, both return `(kept, skipped)`, and both surface the
skipped items through stderr and the instructions.md Skipped section. The
asymmetry that produced this defect — `add_relationship` defended, its sibling
not — is closed by giving the sibling the same shape rather than a new one.

### The Cause Is Recorded Where It Is Known, Never Reconstructed

`resolve_target_moc_paths`' tier 2 returns `None` for three reasons, and only one
of them means the MOC does not exist:

| cause | condition | what it means |
|---|---|---|
| `absent` | `not hits` | Kado answered; there is no such note |
| `unchecked` | `client is None` | no Kado client — nothing was asked |
| `probe-failed` | the call raised, or a hit carried no path | the lookup failed |

WHY they must not be collapsed into "unresolved": withholding on a bare null and
reporting every one as a MOC that will never exist would, on an offline run or a
transient Kado failure, tell the user that MOCs already sitting in their vault
are gone — and invite them to re-create or rename them. That is a worse outcome
than the defect being repaired. `client is None` is a single condition set once
for the whole run, so it is exactly the case where a wrong sentence would be
repeated for every link in the run.

WHY the cause is cached alongside the path, per stem, rather than derived at the
call site: two links to the same MOC must report the same reason, and a reason
derived a second time can differ from the first if Kado's state changes mid-run.

#### `absent` Cannot Distinguish "No Such Note" From "Not Permitted to Look"

**Known limitation, accepted 2026-09-08. Do not treat this as a defect to fix in
Tomo.**

`absent` is inferred from Kado returning an empty result, and an empty result has
two meanings Kado does not separate. `filterItemsByScope`
(`Kado/src/obsidian/search-adapter.ts:91-97`) drops out-of-scope items silently,
and returns `[]` outright when the caller has no scope patterns at all. Kado's
`FORBIDDEN` code is raised only for *tag* permission failures, never for path
scope. So a MOC that exists in the vault but sits outside Tomo's permitted paths
comes back from `search_by_name` as an empty list — byte-identical to a MOC that
genuinely is not there.

The consequence, stated plainly so nobody rediscovers it as a bug: for such a MOC
the instructions say **"MOC not found — create it"** about a note the user can see
in Obsidian and already owns. Following that advice creates a duplicate.

WHY it is left this way: the distinction lives in Kado's search contract, not in
Tomo. Tomo could only recover it by reading its own ACL and re-deriving what Kado
already knows — duplicating a sibling component's responsibility, which the MiYo
constitution's architecture rules exclude. Kado is not changing for this, and the
behaviour cannot be exercised from Tomo's test suite: the fake client *defines*
`[]` as absence, so no fixture here can tell the two apart.

Surfaced by T6.0d's implementer as the assumption its diff could not verify, then
checked against the Kado source rather than left open. The wording stays as it is;
this note is the record.

### The Marker's Lifetime

`UNRESOLVED_MOC_FIELD` (`unresolved_moc`) lives on the action from the resolver
until `filter_unresolvable_moc_links` removes the action carrying it — every
action stamped with it is withheld, so none survives to the wire. It is
nevertheless added to `_strip_internal_link_fields`' list as defence in depth,
for the same reason `alt_headings` is there: Hashi's `link_to_moc` schema is
`additionalProperties: false`, and a future change that moves or removes the
filter must not silently start shipping a Tomo-internal field.

### The Filter Runs Beside the Resolver, Not Beside the Other Two Filters

WHY it is called immediately after `resolve_target_moc_paths` rather than next to
`filter_missing_daily_notes` and `filter_unappliable_relationships`: the anchor
resolution sits between those two points and reads every `link_to_moc` (a Kado
read per target MOC). Spending one on a MOC nobody will open is waste.

## `source_note_title` Is Display Text, `source_note_stem` Is the Vault Key

**Spec 034 T6.4b**, found by the T6.4 live run on 2026-09-08.

`_emit` wrote `sanitize_stem(source_title)` into `link_to_moc.source_note_title`,
deliberately, for `#69`: every reference to a forbidden-char note had to
round-trip to the renamed file. Meanwhile `instructions-diff.py`'s coverage audit
joins that field against the item's **raw** title — its own comment at `:1056`
says so ("links carry source_note_title == item title"). Any title containing a
character `sanitize_stem` replaces (`\ / : * ? " < > |`) therefore never matched,
and the audit hard-failed a run whose instruction set was correct.

Observed live on `Elbe-Schifffahrt: Tschechischer Pegel bei Usti nad Labem`. Two
sibling items in the same run passed **only because their titles happened to
carry no forbidden character**. The analyst produced that colon unprompted, so
this fires on ordinary content, not on a constructed edge case.

**WHY the field was split rather than the audit taught to sanitise.** Under ADR-2
`source_note_title` is display text; a filename in it is the category error, and
making both sides of the audit compare sanitised forms would have hidden that
while making the field mean different things to different readers. But the
sanitised value is genuinely load-bearing — three passes join on it, and all
three compute `sanitize_stem` on their own side:

| site | joins against |
|---|---|
| `_orphaned_link_titles` / `_drop_moves_with_paired_deletes` | `sanitize_stem(action["title"])` of dropped moves |
| `_links_for` | `sanitize_stem(d["title"])` of a withholding's dropped set |
| `qualify_contested_moc_links` | `contested_note_names`, itself keyed on `sanitize_stem` |

So the value stays and gets an honest name. Two fields, two jobs, neither lying —
the same shape ADR-2 gave `item_key` and `stem` one layer up.

### Its Lifetime, and Why the Garden Branch Does Not Carry It

`source_note_stem` is emitted by `_emit`, read by the three passes above,
and removed by `_strip_internal_link_fields` before the wire.

**WHY `_build_garden_audit_actions`' `file_note` branch deliberately omits it**,
even though it emits `link_to_moc`: `scripts/gen-garden-audit-hashi-example.py`
calls that builder **directly** and embeds the result verbatim in a Hashi handoff
document, without `_strip_internal_link_fields` ever running. An internal field
there reaches Hashi, whose `link_to_moc` schema is `additionalProperties: false`,
and the action is rejected. Adding it broke
`test_garden_audit_hashi_example.py` immediately — the guard did its job. There is
also no consumer: the three joins act on `move_note` / `create_moc`, which that
branch never emits. A garden item is already in the vault, so its on-disk stem is
both its display name and its key.

### The Report Record Carries the Title Only

`removed_moc_links` entries are serialised into `instructions.json`'s `tomo`
block as `withdrawn_moc_links`, and rendered to the user by `render_md`. They
carry `source_note_title` alone — `_links_for` derives the key with
`sanitize_stem` the same way the dropped side does, so both halves of the join
agree by construction without an internal field crossing that surface.

### A Second Failure Path, From the Same Cause

`instructions-diff.py`'s `_subtract_unresolvable_links` (`:902`) joins a
withholding record's `source_note_title` against the item's raw title as well. A
colon-titled note whose target MOC could not be confirmed therefore had its link
withheld by the renderer and then counted as missing by the audit — a second hard
fail on a correct run, from one cause. Found while tracing this fix's blast
radius, not by the live run; covered by
`test_a_withheld_unresolvable_link_subtracts_for_a_colon_title`.

## T6.4c — Why a Withheld Move Also Withholds Its Staging Note

Found by the T6.4 live run on 2026-09-09: a destination clash withheld both
claimants and left two `2026-09-08_1813_elbe-schifffahrt-*` files in the inbox,
one per withheld claimant. Not data loss and not a loop — `pending-move` is
excluded from fresh-source discovery, so nothing re-ingests them — but nothing
clears them either, and the remedy the document prints ("rename one and re-run
Pass 2") renders a fresh pair on every attempt.

### WHY the Fix Lives at the Manifest, Not at the Render Step

The plan offered "render after validation" as the larger of two directions. It is
not available: `build_actions` is built **from** the manifest, so rendering
cannot follow a validation that needs its output. That is circular, not merely
risky.

What made a smaller fix possible is that `instruction-render.py` never writes a
staging note to the vault at all. It renders to a local directory and lists each
file in `manifest.json`; a **separate process**, `upload-rendered.py`, writes one
vault note per manifest entry. The residue is produced there. So the manifest is
rewritten after the guards, the upload never sees the withheld entry, and no
step's ordering moves. The Kado write the plan hoped to save is saved as a side
effect — the note is never uploaded in the first place.

`upload-rendered.py` is deliberately untouched: it reads the manifest it is
given, and that contract is what makes it the right place to steer from.

### WHY the Join Is `rendered_file`, Not the Action `id`

The clash record's `dropped` entries carry the action `id`, which is a fresh
`_next_id` counter value — it does not join back to the manifest entry the action
was built from. `rendered_file` is the only key both sides hold, and both action
builders copy it verbatim from the entry.

### WHY `claimed_before` Exists

The pass compares the claims **before** the guards against the claims after.
Without that first half, "no surviving action claims this file" and "no action
was ever built for this file" are the same observation, and a run whose action
building produced nothing would have its entire manifest emptied — the note
dropped rather than withheld. Three existing tests that stub `build_actions` to
return no actions caught exactly that during implementation. An entry no action
ever claimed is kept, because nothing withheld it.

### WHY Both Guards, When the Task Named One

`suppress_moves_for_unfiled_attachments` withholds `move_note` through the same
`_drop_moves_with_paired_deletes` helper and produces the same `dropped` record
shape, so it leaves the same residue. Working from the surviving actions rather
than from either withholding report covers both in one pass, and a third guard
would need no change here.

Not covered, and deliberately: the by-Name `create_moc` merge in
`_build_create_moc_actions` drops a duplicate claim **inside** `build_actions`,
so the absorbed entry has no claim in `claimed_before` either. That path is
defense-in-depth for a merge `suggestion-parser.py` already performs upstream, it
emits no record, and reaching it means the parser missed. If it ever becomes
reachable, the residue returns and needs its own record — this pass will not see
it.

### WHY `detect_orphaned_state` Could Not Have Covered It

`inbox-triage.py:1438` flags captured source items whose downstream docs have all
vanished. A withheld-clash run always uploads `instructions.md` and
`instructions.json`, so `state.instructions_hits` is non-empty and the detector
returns `[]` by design. Different case, not a gap in that detector.

## The Path-Keyed Delete Withdrawal Retires (spec 036 T2.3, ADR-4)

`_drop_moves_with_paired_deletes` used to do the delete withdrawal itself: a
dropped move's origin and audio-peer paths went into `withdrawn_paths`
(`_paired_delete_candidates`), and any `delete_source` whose `source_path`
matched one of those paths was dropped from the list right there, in the same
loop that removes the moves and the orphaned `link_to_moc` bullets.

### WHY That Was the T5.0c Drift Risk, Not Just a Style Choice

That join is a **second, independent implementation** of "which delete belongs
to which move" — the first is `_build_delete_source_actions`, which already
knows the relationship when it builds the delete (site 3's `origin_path` /
`audio_peers` come straight from the same `moves` list). Path equality is how
the withdrawal side re-derives a relationship the build side already had by
construction, and re-deriving a relation instead of declaring it once is
exactly the shape that drifted in T5.0c: `backlog.md` records that spec as "an
emitter moved and its paired consumer did not" — two independent copies of one
relation, kept in step by discipline rather than by structure, until one task
edited one copy and not the other. `_drop_moves_with_paired_deletes`'s own
docstring names the same risk for the `link_to_moc` half it still owns ("a
second copy is what drifted apart in T5.0c one module over"); the delete half
carried an identical risk one relation earlier — path-equality is itself a
re-derivation, not a declaration, even with only one copy of the join.

### WHY an Id-Keyed Pass Supersedes It

Spec 036 changes the declaration side: every `delete_source` now carries
`depends_on`, the ids of the actions that justify it, populated once at build
time (T1.1/T1.2/T1.3) by the same code that already knows the relationship.
`withdraw_unjustified_deletes` (T2.1) then asks one question — "are this
delete's declared ids still present in the action set?" — instead of
re-deriving the relationship from path equality. The dangling-id invariant
holds **by construction**: the pass cannot leave behind a delete naming an
absent id, because that is exactly what it removes (SDD ADR-1 for spec 036).
Wired once, after every drop site (ADR-2) — `instruction-render.py`, between
`filter_unappliable_relationships` and `_validate_action_paths` — so it is the
single place a delete can be withdrawn for having outlived its justification,
covering drop sites the path-keyed join never reached (`filter_missing_daily_notes`
and `filter_unappliable_relationships` drop actions site-2 and site-4 deletes
depend on, and neither guard in this module ever saw those drops).

### What Stays, and Why

Only the removal `continue` retires. `_paired_delete_candidates`, the
`withdrawn_paths` claim-once accumulator, and the per-clash fill in
`validate_destinations` and `suppress_moves_for_unfiled_attachments` all stay:
`withdrawn_deletes` is a **report** field — read by
`instructions-diff.py`'s `_subtract_withheld_moves` (the paired consumer) and
by the six-plus existing tests pinning that report — and reporting which
candidate paths actually had a `delete_source` is a different job from
removing that action from the list. The two now agree by construction rather
than by one shared join: site 3 emits each origin/audio-peer delete with
`depends_on = move_ids`, and `_paired_delete_candidates` derives its candidate
paths from that same `moves` list — same input, two independent readings, and
the equivalence is what `tests/test_036_t2_3_paired_delete_report_equivalence.py`
proves rather than assumes.

`_drop_moves_with_paired_deletes` keeps computing `removed_deletes` exactly as
before (the `.add()` call was never inside the branch that retires) — it just
no longer `continue`s past appending the action to `kept`. That is the
"cleanest shape" for keeping the report populated without removing the action:
no restructuring, because the report bookkeeping and the removal were already
two separate statements sharing one `if`.

The `link_to_moc` withdrawal (`_orphaned_link_titles` / `_orphaned_link_targets`
/ `_links_for`) is untouched — it is genuinely different in kind: nothing
declares a `depends_on` for a MOC bullet, there is no id to check, and the
title/target join it uses is the only mechanism it has ever had.

### `withdraw_unjustified_deletes` Fails Closed on an Absent Declaration (T2.3, owner decision 2026-09-17)

T2.1 shipped `withdraw_unjustified_deletes` reading `action.get("depends_on")
or []` — a missing `depends_on` key and an explicit `depends_on: []` both
collapsed to the same outcome, kept. That collapse is what
`test_the_clash_never_reaches_the_wire` caught: its fixture (`_CLASHING_MOVES`,
predating spec 036) carries a `delete_source` with no `depends_on` key at all,
and under the `or []` reading that delete survived `validate_destinations`'
move drop and reached the wire — the exact outcome the guard exists to
prevent, because `[]` on a *destructive* action means "perform it
unconditionally," and reading an *absence* of information the same way as
that positive assertion is fail-**open**.

The owner's decision inverts the reading for the undeclared case only:

- `depends_on: []` (or, equivalently, every named id present) → **kept**.
  Unchanged — this is a declared assertion, not silence.
- `depends_on` absent, or explicitly `None` → **withdrawn**. Absence of a
  declaration is not the same fact as a declaration of nothing, and a
  destructive action does not get the benefit of that ambiguity. `None` is
  read identically to a missing key — an artifact that explicitly nulled the
  field declared nothing more than one that omitted it.

This matches the stance already taken at T1.3, one level down: a delete whose
partner id could not be *resolved* (site 4, no `insert_under_marker` built) is
withheld at build time rather than emitted with a guessed `depends_on: []`.
T2.3 extends the same fail-closed posture to the *reading* side — an artifact
that never declared its justification is treated exactly like one whose
declared justification evaporated, not like one that declared none was
needed.

**Report shape.** The withdrawal record for a dangling-id delete keeps
`missing_dependencies: [ids...]` — it names what was declared and did not
survive. Stuffing a synthetic entry into that same field to represent "nothing
was ever declared" would misreport the cause (there is no missing *id* to
name, only a missing *declaration*), so the undeclared case instead carries
`missing_dependencies: None` and a separate `depends_on_declared: False`. Both
outcomes remain in `withdrawn`, both still carry `id`, `source_path`, and
`reason` — only the shape of "why" differs, on purpose, so a reader of the
withdrawal report (or a future consumer keying off `missing_dependencies`)
cannot mistake "declared but gone" for "never declared."

**Test-harness fallout, not a design regression.** Three existing tests in
`tests/test_034_t5_3_destination_validation.py` and two in
`tests/test_034_t5_4_attachment_clash_suppression.py` called
`validate_destinations` / `suppress_moves_for_unfiled_attachments` directly
and asserted a paired delete absent from the returned `kept` — a check that
held for free while removal happened inline, and stopped holding once removal
moved to `withdraw_unjustified_deletes` one step later. Each `_diff()` helper
in those two files had the same gap one level up: it built `instrs["actions"]`
straight from `kept`, never running the id-keyed pass, so the coverage audit
subtracted a withdrawal via the path-keyed report while the emitted set it was
comparing against still carried the delete. `tests/test_034_t5_5_orphaned_moc_link.py`'s
`test_the_withdrawal_reconciles_with_the_coverage_audit` had the identical gap
— it predates the T2.1/T2.3 split and hand-assembles `instrs` the same
incomplete way. All six were fixed identically: call
`withdraw_unjustified_deletes` on `kept` before checking or comparing it, the
same step `instruction-render.py` already takes in production. None of the
assertions changed shape — "this delete is gone" is still asserted — only the
setup was completed to match the two-step pipeline these tests now run
against.

### `assert_no_dangling_dependencies` Is a Tripwire, Not a Live Filter (T4.2, ADR-6)

`withdraw_unjustified_deletes` (T2.1/T2.3, above) already withdraws every
`delete_source` this audit would catch — both a missing/`None` `depends_on`
and one naming an id absent from the surviving set. So on every real run
`assert_no_dangling_dependencies` returns `[]`, and that is the expected
state, not a sign it is dead code: ADR-6 records that "under ADR-1 the audit
should be vacuous, so a violation means an unknown-shaped bug" upstream of
it, not in it.

**Why it exists anyway, given the filter already covers the same ground.** A
set whose delete semantics cannot be trusted is worse than no set at all, so
a violation aborts the run with exit 2 and writes nothing — matching
`_validate_action_paths`' own abort shape. The executor deletes via
`vault.trash`; where the user has configured permanent deletion, a wrong
delete is unrecoverable, and that asymmetry is what justifies a second,
independent check over trusting the filter to have worked.

**Why it covers every kind (v0.35.0, spec 052 T2.4)**: spec 036 kept it to
`delete_source`, because no other kind had the field. Spec 052 ADR-4 gives it to
four more. An unknown id there means that a pass took an action out without
reporting it, and the change would never be applied. Only a deletion must have the
field at all.

**Why self-reference and cycles are NOT checked** — a deliberate non-goal.
The audit tests existence only, not semantic well-formedness.

**Why `depends_on: []` is never a violation** while a missing key is: `[]`
is a positive assertion ("nothing conditions this delete"), and conflating
the two is exactly the fail-open the owner decision closed on 2026-09-17
(`withdraw_unjustified_deletes Fails Closed on an Absent Declaration`,
above). The audit mirrors that same missing-vs-empty-list distinction.

**Why the two failure modes are untestable through the real pipeline, and
how the tests work instead.** `assert_no_dangling_dependencies` cannot see
a dangling id or a missing `depends_on` in a live run, because
`withdraw_unjustified_deletes` has already removed it upstream. The tests
therefore patch `_ir.withdraw_dependents` — the binding in
`instruction-render`'s own namespace, never `lib.render_actions`'s — to
make the offending delete survive to the audit. Each abort test carries an
**unpatched control run** asserting exit 0 and a written file: if a refactor
ever changes the import shape, the patch silently stops intercepting, and
without the control the test would quietly revert to a tautology (asserting
exit 2 against a fixture that was never going to trigger it) instead of
failing loudly.

## `_resolve_daily_path`'s Fallback Does Not Trust the Config Value (standalone fix, 2026-09-17)

WHY the fallback branch of `_resolve_daily_path` normalises
`daily_path_cfg` with `.strip().rstrip("/ ")` instead of the bare
`.rstrip("/")` it carried before: a vault-config value for
`concepts.calendar.granularities.daily.path` can carry trailing
whitespace after its trailing slash (confirmed live —
`"Calendar/301 Daily/ "` in the owner's instance config, real folder
`301 Daily` with no trailing space). `.rstrip("/")` alone leaves the
slash in place because a space sits after it, producing a
double-separator path (`Calendar/301 Daily/ /2026-09-15.md`) that never
matches a real note — every daily note then reads as missing, which
downstream (spec 036 `filter_missing_daily_notes`) drops every daily
action and withdraws the paired deletes: a config typo silently firing a
data-loss-adjacent guard.

**The intent was already established elsewhere, just not here.**
`shared-ctx-builder.py` reads the same `daily.path` config key and
already treats it as untrusted (`raw_path.strip().rstrip("/").strip()`
composed into `+ "/"`). `_resolve_daily_path` read the identical key but
never got the same treatment — this fix brings it in line with that
established intent, not a new policy.

**Why `.strip().rstrip("/ ")` and not `.rstrip("/").strip()`.** Order
matters. `.rstrip("/").strip()` passes a single `"trailing space after
slash"` case but fails a value with slashes and spaces interleaved at the
end (e.g. `"Calendar/301 Daily / / "`) — a single `.rstrip("/")` pass
stops at the first non-`/` character (a space) and never removes the
slash behind it. Stripping whitespace first, then stripping any run of
trailing `/` or space characters in one pass, handles both orders.

**What the test matrix pins** (`tests/test_resolve_daily_path.py`), so a
future "simplification" back to bare `.rstrip("/")` fails loudly: the
happy path (`"Calendar/301 Daily/"`), no trailing slash, the live bug
(trailing space after slash), trailing space with no slash, leading AND
trailing whitespace, a doubled trailing slash, mixed trailing
slashes-and-spaces, and both `""` and `None` falling back to the default
without crashing. A ninth row pins the *other* branch
(`daily_note_path`, already `.strip()`ed) as a regression guard, not a
fix.

**Other sites reading the same class of config value were found but
deliberately not touched** (out of scope for this fix — see the task
that produced it): `_inbox_join` (`lib/render_actions.py`) reads
`cfg["concepts.inbox"]` and joins it with the same bare `.rstrip('/')`,
with no leading `.strip()` — the identical defect shape, unconfirmed
live. A repo-wide sweep of `rstrip("/")` call sites is a separate task.

## A Parameter Accepted and Deliberately Ignored (spec 037 T3.0, v0.26.3)

*Superseded by spec 039 T4.3 — the builder now projects the attachment plan; see the T4.3 section.*

`_build_move_asset_actions` gained `attachment_conflict_remedies` and does not
read it. `build_actions` forwards it and does not read it either.

This is deliberate and scoped. T3.0's whole job was the transport — proving the
owner's remedy travels from the reviewed markdown all the way to the function
that will act on it. T3.1 is the task that consults it, to pick a `rename`
destination, withhold a `keep_in_inbox` move, or leave an `ignore` move
unchanged. Splitting them means the wiring is proven green before any behaviour
depends on it, so a later failure is unambiguously about the decision logic and
never about whether the data arrived.

The parameter is pinned by a test asserting this function's output is identical
with and without it, which is the assertion that would fail the moment someone
implements T3.1 — at which point that test is meant to be replaced, not
weakened. An unused parameter is normally a smell; here it is a seam with a
named successor and a dated one. If T3.1 is ever abandoned, this parameter goes
with it rather than being left as decoration.

**Superseded by T3.1 below.** The identity assertion above now holds only for
a source `attachment_conflict_remedies` does not name — a matched source
changes the outcome, by design. `tests/test_037_t3_0_remedy_transport.py`'s
test was narrowed to the unmatched case rather than deleted, since it still
anchors something real (T3.1's own "conflict gone by Pass 2" rule).

## The Remedy Lookup Sits Between the Basename Guard and the Claimed Check (spec 037 T3.1, v0.26.4)

*Superseded by spec 039 T4.3 — the builder now projects the attachment plan; see the T4.3 section.*

`_build_move_asset_actions` now consults `remedy` at one specific point in the
loop: after `_asset_dest_join(asset_folder, path)` has already succeeded (the
no-basename skip is unconditional — a malformed inbox path is a defect in
`path` itself, orthogonal to any remedy), and before `claimed.get(destination.
casefold())` is ever read. That ordering is load-bearing, not incidental:

- **After the basename guard** — a remedy can only apply to an attachment
  that resolved to a real destination. There is no `remedy` case for a path
  with no basename; conflating the two would need a second reason string
  vocabulary for the same failure.
- **Before the claimed check** — `rename` and the degraded-`keep_in_inbox`
  cases replace `destination` (or skip claiming it at all) BEFORE the
  collision guard runs, so the guard always sees the destination that will
  actually be requested, never the pre-Pass-1 one. `ignore` and "no remedy at
  all" leave `destination` as computed from `path` and fall through to the
  exact same `claimed.get(...)` / `claimed[...] = ...` lines every other
  attachment uses — no separate code path, no separate collision logic.

**What breaks if a future task moves the lookup below the claimed check:** a
`rename`'s recomputed destination would never be compared against `claimed`, so
two renames landing on the same new name would both be emitted and the second
would overwrite the first on apply. `test_a_remedys_destination_still_goes_through_the_claimed_check`
catches exactly this — **measured, 2026-09-27**, by moving the whole remedy
block below the claimed check and registration: the test fails on
`assert len(actions) == 1`, seeing two moves both bound for `orig.png`.

The implementer's own report claimed this test "would pass by accident" because
it asserts the skip rather than the ordering, and the first version of this
paragraph repeated that. Both were wrong: the test asserts an action *count*
alongside the skip, and the count is what bites. Recorded rather than quietly
deleted, because a WHY doc that claims a test is weaker than it is invites
someone to bolt on a redundant one. **What breaks if it moves above the
basename guard:** a malformed `path` with a coincidentally-matching remedy
record would need `_asset_dest_join` to succeed on `path` before the remedy
branch could even ask about `proposed_name`, which it cannot — the ValueError
path has no destination to hand to a `rename` or `keep_in_inbox` branch, so
moving the lookup earlier would need it to catch and re-decide on the same
exception the guard already handles, duplicating that logic rather than
sequencing it.

**One outcome, two reasons, deliberately not told as one.** `keep_in_inbox`
and a `rename` that arrived with no name share a branch — both withhold the
move and both record `kind: vault_collision_held` — but they do NOT share their
`reason` string, and the split is the point rather than an inconsistency.

A held attachment is the owner's own instruction: they ticked *keep in inbox*.
A degraded rename is the opposite — they asked for the file to be filed, under
a name this run could not recover. Reporting the second with the first's "the
owner chose not to file" wording tells them they decided something they never
decided, in the one place they find out which file stayed behind.

Every other assertion about these two cases stays green if the strings are
merged, because the outcome really is identical; only
`test_a_degraded_rename_is_not_reported_as_the_owners_choice` separates them.
Found by the T3.1 code-quality review, which read the string rather than only
the control flow.

*Superseded by spec 039 (K2): Pass 2 now looks up the final target in the vault — see below.*

**Why `ignore` and "no remedy" are the same branch, not two.** Semantically
they answer different questions Pass 1 asked — one is an owner's explicit
choice, the other is "no conflict was ever recorded for this path" — but
Pass 2 never re-checks the live vault (`SDD/Error Handling`: the asset-folder
listing is a Pass-1-only read), so there is no destination Pass 2 could
compute that would differ between them. Two branches producing identical code
would be a maintenance seam for no behavioural reason; the docstring names
both explicitly instead so a reader does not have to infer their equivalence
from the fall-through.

**`rename` with `proposed_name: None` degrades to `keep_in_inbox`, not
`ignore`** — owner ruling 2026-09-25 (`SDD/Runtime View`, "A rename that lost
its name"). This is checked in the SAME branch as `keep_in_inbox` itself
(`remedy == "keep_in_inbox" or (remedy == "rename" and not proposed_name)`)
rather than as a separate `elif`, because the two cases are the same outcome
by the owner's ruling, not a coincidence a future refactor should undo.

**`vault_collision_held` excluded from `suppress_moves_for_unfiled_
attachments`.** That pass holds an owning note for every OTHER
`skipped_assets` `kind` by default — it was written before this `kind`
existed, so a new kind inherits "hold the note" unless it opts out. The
exclusion is a single `continue` keyed on `entry.get("kind")`, placed as the
FIRST statement in the `for entry in skipped_assets` loop, so the entry never
reaches `moves_by_source` lookup, `dropped_ids`, or `pending` — it produces no
suppression record at all, not an empty or no-op one. `requirements.md:374-
382` records this as the owner's standing ruling: *keep in inbox* names the
attachment, not the note.

## `reason` Is Rendered Text, Not a Self-Contained Record (v0.26.7, spec 037 T4.4)

WHY the three `skipped_assets` reasons no longer name the skipped attachment,
and spell paths in backticks rather than through `!r`.

T4.4's live run rendered this line:

    - ⚠️ **Attachment not filed:** `100 Inbox/Scans/karte.png` — kept in inbox:
      the owner chose not to file '100 Inbox/Scans/karte.png' over the occupied
      destination 'Atlas/290 Assets/295 Attachments/karte.png'. no action needed…

One path, twice, in two quoting styles, inside twenty words. All three kinds did
it — `no_basename` also said "has no filename" in both the reason and the
remedy, telling the owner one fact in a two-clause sentence.

**Why removing the path is safe, and how that was established rather than
assumed.** `reason` has exactly one consumer: `render_md.py`'s "Attachment not
filed" bullet, which opens with `` `{source}` `` for every kind. The path is
also carried structurally in the entry's own `source` field. Hashi does not read
`skipped_assets` at all — checked across its source tree on 2026-09-28, zero
references. So nothing renders `reason` without the path beside it.

A test asserted the opposite contract — *"the reason is the one place the owner
learns which file stayed put"* — and that premise was simply wrong about the
rendered document. It was corrected rather than honoured, with the measurement
recorded in the test.

**What stays.** A collision's CLAIMANT has no field of its own, so it remains in
`reason`. And `_asset_dest_join`'s `ValueError` message still names the path: an
exception can surface anywhere, so it must stand alone. The `no_basename` entry
now builds its own user-facing reason instead of reusing `str(exc)` — the two
have different audiences and only one of them has a bullet lead.

Pinned by `tests/test_037_t4_4_rendered_text.py`'s
`test_a_skipped_attachment_is_named_exactly_once_in_its_bullet`, a **count**
assertion. The pre-existing tests asserted presence, which stays true when a
path appears twice — which is how four reason strings carried a duplicate
across three specs without one test noticing.

## A Refused Typed Name Reports Prose and a Code, Not One Doing Both Jobs (spec 038 T3.2, v0.26.9)

WHY `_typed_name_refusal_reason` exists as a function, and why the entry it
feeds carries both a `reason` sentence and a separate `refusal_reason` code for
the same fact.

The three sentences it returned at spec 038 T3.2 (historical; the sentences now live in `lib/refusal_sentences.py`, see the T2.1 paragraph below) are not interchangeable phrasings of one
refusal. Each one sends the owner somewhere different: a path separator means
they tried to express a folder in a field that takes a basename, a forbidden
character means one character has to go, and blank means nothing arrived at all.
They share a register with the reasons immediately above them in the same
builder — `kept in inbox: …` and `destination collision: …` — a label, a colon,
then the specific fact, and none of them repeats `source`/`path`, because the
only consumer (`render_md.py`'s "Attachment not filed" bullet, and this file's
own `_attachment_suppression_reason`) already opens with the path in backticks.
Spec 037's T4.4 is why that restraint is written down rather than assumed: four
reason strings carried the same path twice across three specs, and the sentence
the owner read said one path, in two quoting styles, inside twenty words.

The function names the TYPED name as the thing at fault and nothing else. Not
the inbox path, which was never the problem here, and not what will happen on
re-run, which belongs to the remedy text — F3's seventh acceptance criterion
restricts the text to what was verified, and "the move will succeed next time"
is not a verified fact about a run that has not happened.

`refusal_reason` carries the bare `REFUSAL_REASONS` code beside the sentence
rather than instead of it, which is the part worth arguing because it looks like
duplication. It is not: the two fields have different readers with different
needs. A renderer that wants to branch per refusal class — which T3.4 then did —
needs a value it can compare, and the alternative is parsing the prose, which is
exactly the practice spec 038 exists to stop anyone having to adopt. Three
branches keyed on an enum are also why the sentence lookup (then in `_typed_name_refusal_reason`, now `typed_name_sentence`) branches on
the code and never re-inspects the string.

Measured at T3.5 (historical, against the pre-T1.5 inline function) by disabling the `separator_present` branch: the fall-through
is worse than the obvious guess. Because the function branches on the CODE and
never re-inspects the string, a disabled separator branch does not re-label a
separator as a forbidden character — it falls past that check too and announces
a separator to the owner as **blank**.
`test_each_refusal_class_has_its_own_exact_prose_sentence` is red on that, which
is why it asserts all three classes in one loop rather than one apiece.

**Spec 039 T1.5 (v0.26.14): an unknown code raises.** The function used to end in
an unguarded `return` of the blank sentence, so that measured fall-through was
live for any code outside the three. `blank` now has its own branch and anything
else raises `ValueError`. WHY raise instead of defaulting: a misreported reason
tells the owner their name was blank when it was not, and the owner cannot tell
the sentence is wrong. A raise is caught by tests the moment a fourth member joins
`REFUSAL_REASONS`, never by an owner. It cannot fire in production today: the only
caller, `_build_move_asset_actions`, passes `check_typed_name`'s verdict reason,
which is drawn from the closed three-member set. (PRD F5-AC5, SDD ADR-6.)

**Spec 039 T2.1 (v0.26.15): the sentences moved out.** The text above describes
the function as it was at specs 038/039 T1.5 and is kept as history. Today the
sentences live in `lib/refusal_sentences.py` (SDD K16) and
`_typed_name_refusal_reason` became a one-line delegate to `typed_name_sentence`;
the delegate was removed in the spec 039 T4.3 tidy once no production caller
remained, and its tests call `typed_name_sentence` directly. `REFUSAL_REASONS` has five
members (`breaks_link` and `unsafe_sequence` joined the original three). The
branching on the code, and the `ValueError` on an unknown code, now live in
`typed_name_sentence`; see `docs/tomo/scripts/lib/refusal_sentences.md`.

### WHY the Three Fields Divide As They Do — Following a Convention, Not Inventing One

`kind` is what renderers branch on. `reason` is prose for a human and must never
be parsed. `refusal_reason` is a second-level machine-readable discriminator
under one `kind`.

That division is already this codebase's documented convention and the point of
saying so here is that it was **not** invented for spec 038. The precedent is the
dropped-sources report at `docs/tomo/scripts/instruction-render.md:383-387`,
which states it in nearly those words for `dropped_missing_source`: *"`kind`
(`not-found` / `unverifiable`) is what renderers branch on; the `reason` is for a
human and must never be parsed."* `refusal_reason` is the only genuinely new
element, and it is a refinement rather than a departure — a discriminator one
level below `kind`, for a kind that has three internal cases where the others
have none.

**T3.2's first attempt broke it**, and that is the reason this subsection is
here rather than left implicit. The first version put the bare enum code in
`reason`. Because `reason` is rendered verbatim by two consumers, the owner-facing
sentence came out as:

    cannot be filed — forbidden_character — … To fix: correct that inbox path

An enum literal where a sentence belongs, and attached to the wrong remedy: the
inbox path was never the problem. Two defects in one line, live at the time it
was written rather than deferred to T3.4, because
`suppress_moves_for_unfiled_attachments` is reached unconditionally in production
(`instruction-render.py:673-675`). Caught by spec-compliance review, fixed in
`e2a67b9`.

What makes it worth a WHY entry is the shape of the fix that was chosen. The
reads of a `reason` key were counted before deciding, rather than patching the
first consumer that showed the symptom.

**Do not re-count this without reading the scope, because the number depends
entirely on it.** The figure below counts: expressions matching
`.get("reason")` or `["reason"]`, in exactly `lib/render_actions.py`,
`lib/render_md.py` and `instruction-render.py`, excluding `refusal_reason` and
`withdrawal_reason`, and excluding comments that merely mention the key. On that
scope, re-counted 2026-10-02 at T3.5: **14**. T3.2's own note said 13. A
repo-wide `grep -rn 'get("reason")\|\["reason"\]' tomo/scripts/` gives 15 across
seven files, because it picks up `garden-audit-configure.py`,
`suggestions-reducer.py`, `suggestion-parser.py` and `lib/render_helpers.py`
reads of unrelated `reason` fields that have nothing to do with a skipped
attachment. Widening that same grep to accept single quotes as well takes it to
25 across eight files — so even "repo-wide" is not one number.

Three scopes, three numbers, and none of them is wrong — which is the actual
point. The load-bearing fact is the order of magnitude: `reason` had more than a
dozen readers, so it was a shared prose contract rather than one function's
private string, and that is what settled the fix. The conclusion was to
restore the invariant at the producer rather than teach one consumer to
special-case an enum — because a prose field that is prose except in one case is
no longer a prose field, and the next consumer to be written would have had no
way to know which case it was looking at. The convention held; what nearly failed
was noticing that it had been broken.

### WHY a Computed Name Is Never Checked — the Gate on `name_is_owner_supplied`

`check_typed_name` runs only when the remedy record carries
`name_is_owner_supplied: True`. A record with the flag `False`, or absent on an
older or foreign record, reaches `_asset_dest_join` exactly as it did before
T3.2.

The principled reason is ADR-5's scope: rejection is confined to names an owner
could have typed, and `proposed_name` itself carries no provenance — the string
`karte (2).png` looks identical whether the owner typed it or Pass 1 computed it.
The gate is the only thing that knows the difference, which is why it is read
from the record rather than inferred from the value.

The measured reason is the stronger half, and it is the one to keep. Pass 1
computes these names with `_propose_asset_name`
(`suggestions-reducer.py:573-577`), which rebuilds `f"{stem} ({n}).{ext}"` from
the raw basename and **sanitises nothing** — zero `sanitize` calls in the whole
function, confirmed 2026-10-02. So Pass 1 can legally emit a basename that
Obsidian forbids, because the forbidden sets differ: of the ten members of
`FORBIDDEN_CHARS` (`\x00 " * / : < > ? \ |`), only `/` and NUL are actually
illegal in a macOS POSIX basename. Everything else — `*`, `"`, `|`, `<`, `>`,
`\`, `:`, `?` — is a character a real file on the owner's disk can contain and
Obsidian will refuse.

Checking every name would therefore refuse names Tomo itself computed, which
F3's ninth acceptance criterion ("this feature constrains typed names only")
forbids. The size of that blast radius is easy to under-estimate, so it was
measured rather than asserted, against a sample tabulated in the plan so the
figure stays reproducible (`plan/phase-3.md:137-144` — `karte.png`,
`foo*bar.png`, `quote"name.png`, `a|b.png`, `note<draft>.png`, `back\slash.png`,
`Q&A notes.png`, each with the reducer's `f"{stem} ({n}).{ext}"` applied):
**five of those seven are refused** by `check_typed_name`, re-run and confirmed
2026-10-02 at T3.5.

The mechanism is the part that outlives the sample, and it is the better thing
to reason from. Of `FORBIDDEN_CHARS`' ten members (`\x00 " * / : < > ? \ |`),
only `/` and NUL are actually illegal in a macOS POSIX basename — the other
eight (`"`, `*`, `:`, `<`, `>`, `?`, `\`, `|`) are characters a real file on the
owner's disk can contain and Obsidian will refuse. So the failure rate on
real-world input is high rather than marginal, whichever seven names one picks:
a ratio depends on the sample, but the eight-character overlap does not. (A
differently-chosen sample at T3.5 gave six of seven, by including a path
separator and a pasted Windows path — which is the reason to cite the plan's
tabulated set rather than any ad-hoc one.)

The check also runs BEFORE `_asset_dest_join` rather than letting it reject the
name: an unusable name must never reach the join, not even to be refused there,
because the join's `ValueError` path is about a malformed `path` and conflating
the two would need one reason vocabulary to cover both.

`test_whitespace_only_proposed_name_without_flag_still_degrades_as_before` is
the guard on the gate's existence, and T3.5 measured what removing it costs:
replacing the gate with `if True:` turns that test red, because the same `" "`
string that must fall through to `_asset_dest_join` on the computed path
instead becomes a `typed_name_refused` skip. Worth naming because deleting the
gate reads as *tightening* a check, which is how it would get removed.

### WHY `_attachment_suppression_reason` Needed a Third Branch

*Superseded by spec 039 T4.3 — the builder now projects the attachment plan; see the T4.3 section.*

A reader who cannot tell which of three things happened cannot act, and the
three remedies are genuinely different: a destination clash (`collision`) is
fixed by renaming one of the two **files**, a refused typed name
(`typed_name_refused`) by retyping a usable **name**, and the remaining kind
reaching this function (`no_basename`) by correcting the inbox **path**.

Before T3.2 added the middle one, a refused typed name fell through to the
generic `else` and was handed `no_basename`'s remedy — "correct that inbox path"
— which is not merely unhelpful but actively misdirecting, since the inbox path
in that scenario is fine and the owner would go looking for a problem that is
not there. Found by execution rather than by reading the control flow, which is
the only way it could have been found: the branch was syntactically unremarkable
and every assertion about the entry's `kind` stayed green.

`vault_collision_held` never reaches this function at all — it is excluded at
the top of `suppress_moves_for_unfiled_attachments` — so there is no fourth
branch to add for it, and the docstring says so to stop someone adding one
defensively.

T3.5 measured both halves of this. Disabling the `typed_name_refused` branch
reproduces the shipped defect verbatim, with
`test_owner_facing_suppression_sentence_names_no_inbox_path_and_no_refusal_code`
red on an exact-string compare whose diff is `. To fix: retype a usable name for
it` against `. To fix: correct that inbox path`. That test asserts the exact
sentence rather than a containment rule for a reason recorded in its own body:
the sentence quotes the owner's typed name verbatim, and arbitrary input cannot
be excluded by a `not in` check. The one containment assertion it does keep —
`"inbox path" not in` — is sound because that phrase is ours and fixed, never the
owner's input.

The same test carries a second guarantee that is easy to miss, and T3.5 gave it
its own named mutation: `assert move_notes == []` is the whole of T3.3.
`typed_name_refused` holds its owning note by **not** being excluded from the
suppression pass, so the guarantee is the absence of a line, and the only
mutation that can falsify it is adding `typed_name_refused` to the
`vault_collision_held` exclusion. Run 2026-10-02: red, with the owning note
filed. An absence is the hardest kind of guarantee to protect, because nothing
in the diff of a future change that adds the exclusion would look like a
deletion.

## The Move Builder Is a Projection of the Attachment Plan (spec 039 T4.3)

`_build_move_asset_actions(manifest, plan, counter, inbox_path)` decides
nothing. Every branch it used to hold — no basename, keep in inbox, the
degraded nameless rename, the typed-name check, the run collision — is a row of
the plan's decision table (`lib/attachment_plan.py`, SDD ADR-1), alongside the
rows that need the vault (typed folder, occupied target). The rationale that
the sections above give for each branch (why collisions are reported rather
than renamed, why `seen` stays exact, why a refused name carries no
destination) now applies to the plan's rows; the reason strings and entry
shapes are byte-identical, which is what kept every pre-existing assertion
unchanged.

What stays here is projection:

- **Order and ids come from the manifest.** The builder walks the manifest as
  before and visits each attachment once, so ids and order are today's. The
  plan is ordered by the confirmed list, which can differ.
- **Unrendered items emit nothing.** A source only an unrendered item embeds is
  in the plan but in no manifest entry: no move, no skipped entry, as before.
  A withheld entry's `owner_source_items` is narrowed to owners that rendered,
  because the plan names every owner.
- **A manifest attachment missing from the plan raises.** It means the plan was
  built from a different list than the one that rendered — a wiring error that
  must not degrade into a silently unfiled attachment.
- **The `[warn]` lines are the plan's.** It prints them when it decides; the
  projection does not print them again.
- **`move_ids_by_origin` names every owner.** The old builder recorded only the
  first owner of a moved attachment. `build_actions` stores the map on the plan
  for the delete guard (T5.2).

### Two New Withheld Kinds, Two New Sentences

`typed_folder_refused` and `vault_occupied` hold their owning notes in
`suppress_moves_for_unfiled_attachments` without any change there: the pass
excludes only `vault_collision_held`, so a new kind holds by construction (the
same absence-of-a-line guarantee T3.3 recorded for `typed_name_refused`).
`_attachment_suppression_reason` does need a branch for each: its `else` tells
the owner to "correct that inbox path", which is wrong for both. The head is
the entry's own `reason` (phrased by `lib.refusal_sentences`); the remedy names
what to change — the folder, or the occupied target.

### `build_actions` Without a Plan

WHY: no production fallback. A manifest that carries attachments and no plan
raises `ValueError`. The fallback it replaced fabricated "every folder
unanswered, every census unknown", which silently flags every move unchecked
and qualifies every embed with no error anywhere. A manifest with no
attachments has nothing to plan and proceeds. The test harnesses that have no
vault go through `build_actions_without_vault` in `tests/attachment_plan_fakes.py`.
The rules live once, in the plan.

## `validate_destinations` Asks Each Folder Once (spec 039 T4.5, v0.29.0)

The vault half asked `folder_listing(folder)` once per contested-or-not
destination. With a raw-cached lookup that costs no extra Kado call, but every
call re-derives the folder's `.md` map from the raw entries — the T1.4 review
measured about 4.7 ms per rebuild for a 3000-note folder, paid once per note
filed into it. The pass now keeps the map per folder for the duration of the
call. It holds nothing across calls: re-running Pass 2 still lists afresh.

`make_folder_listing` stays, with both branches: Pass 2 no longer calls it (it
hands `validate_destinations` its own lookup's `notes` view), but the 034/036
destination-guard harnesses build their view through it from a client, and
the T1.4 tests pin the lookup branch. The plan's "drop the `isinstance` path"
was conditional on it becoming dead; it did not.

## `validate_destinations` Keys by `path_key` (spec 039 W7, v0.29.2)

The destination guard groups claimants and looks up the vault's `notes` view
under `lib.vault_paths.path_key` (NFC, then casefold) — the key the view itself
is built with. Folding case alone let an NFD-spelled destination pass beside an
NFC note or an NFC-spelled claimant. `_unique_in_order` counts visible
spellings (`same_spelling`, equal after NFC), so `case_only` and the
`_CASE_NOTE` stay false for an NFC/NFD-only pair, and the sentence does not
name one visible path twice.

## `_build_create_moc_actions` Keys by `path_key` Too (spec 039 W7, v0.29.3)

WHY `by_dest` moved from `casefold()` to `path_key` after this guard did: the
guard groups `create_moc` destinations under `path_key`, so a merge keyed on
`casefold()` alone left an NFC/NFD pair of MOC destinations unmerged, and the
guard then dropped both as a run collision, losing the MOC and its supporting
items. The merge must be at least as coarse as the guard it feeds. Its paired
consumer `resolve_section_names` (`create_moc_by_dest`, `lib/render_resolve.py`)
and the upstream parser merge (`_merge_proposed_mocs_by_name`) key the same way,
so a `link_to_moc` with an NFD `target_moc_path` still finds its in-set NFC
`create_moc` template and its anchor. Tests:
`tests/test_039_t4_7_nfc_target_keys.py`.

## WHY the Origin's Delete Waits for Its Attachment Moves (spec 039 T5.2, ADR-10, #186)

A `move_note` never carries its attachments, so an origin's `delete_source`
that outlived a failed or withdrawn `move_asset` would delete the only copy of
a file the filed note still embeds. Site 3 of `_build_delete_source_actions`
therefore appends, after the origin's `move_note` ids, the ids of the
`move_asset` actions for the attachments that origin embeds
(`move_ids_by_origin`, the map `_build_move_asset_actions` returns from the
attachment plan's FULL owner list, not the first owner). The audio-peer delete
names the identical list. Asset ids follow the move builder's emission order
(first appearance of the attachment in the manifest), so the list is
deterministic.

- A withheld move never receives an id, so no delete can name it (F6-AC4); an
  attachment kept in the inbox by the owner emits no move and leaves the
  delete's `depends_on` as it was (F6-AC5).
- A shared attachment couples every owner's delete to its single id (F6-AC3,
  accepted trade-off): if that move is withdrawn, all of them are.
- A `move_asset` dropped by a later guard is handled by the existing id-keyed
  `withdraw_unjustified_deletes`, which is kind-agnostic; no new withdrawal
  code exists.
- Keys are joined through `_origin_key` on both sides, the same normalisation
  site 3 already applies to its own origin bucket.
- Kokoro accepted this as option 1 of #186 in ADR-029 §7 (2026-10-12) and
  closed ADR-029's open item; the contract this implements is that ADR's, not
  a Tomo-local choice.
- The consumer's cascade (Hashi) needs no change; the vendored
  `hashi-instructions.schema.json` was refreshed in T6.2 (F6-AC6).
  Tests: `tests/test_039_t5_2_delete_waits_for_attachment_moves.py`.

## Executor trace: a failed attachment move keeps the origin (spec 039 T5.3)

PRD F6-AC7: the consumer's executor needs no change, asserted against its
dependency cascade rather than assumed. Tomo-side proof:
`tests/test_039_t5_3_executor_needs_no_change.py` (every `delete_source.depends_on`
id names an action in the set; every depended-on kind is allowed by the
vendored schema; the produced set validates; the vendored schema records no
kind order, so the ordering claim lives only in this trace). The rest is
this trace, read from the Hashi tree, confirmed by Hashi in T6.2 (see below).

Traced tree: `/Volumes/Moon/Coding/MiYo/Hashi`, branch
`feat/attachment-conflict-control`, HEAD `4119be0598a229d46825711823e19856e4988812`
("docs(mockup): attachment conflicts rev 3 ..."), working tree clean at
trace time (2026-10-12). Paths below are relative to that tree.

1. Kind order. `src/executor/planner.ts:39` `KIND_ORDER` lists `create_moc`,
   `move_note`, `move_asset` (line 42) ... `delete_source` (line 54), `skip`.
   Records are emitted kind by kind at `planner.ts:209` (`for (const kind of
   KIND_ORDER)`), so every `move_asset` is executed before any
   `delete_source`.
2. Declared edges. `planner.ts:264` unions the `depends_on` ids of EVERY
   action into the dependency edges (read structurally by
   `declaredDependencies`, `planner.ts:285`), so `delete_source.depends_on`
   naming `move_asset` ids needs no new planner code.
3. Dangling ids. `findDanglingDependencies` (`planner.ts:305`) collects any
   id absent from the same set; `computeRemaining` returns them
   (`planner.ts:185-186`) and `InstructionExecutor.ts:360` seeds
   `unsatisfiedIds` with them, so a delete naming an absent id is skipped.
   Tomo's test above keeps that case at zero.
4. Skip on an unsatisfied dependency. `InstructionExecutor.ts:416`
   `findDependencyFailure` (defined `:755`, loops the record's dependency
   keys and returns the first one present in `unsatisfiedIds`) feeds the
   `skipped-dependency` outcome at `:418`, which adds the skipped record to
   `unsatisfiedIds` itself (`:428`) so the skip cascades.
5. What enters `unsatisfiedIds`: a `failed` handler outcome (`:486-487`), a
   handler throw (`:479`), a failed before-hook (`:448`), a missing action
   (`:438`), cancellation (`:409`), and a skipped dependency (`:428`).
   `applied` and `skipped-already` do not.
6. `move_asset` outcomes (`src/actions/moveAsset.ts`): both source and
   destination present is `failed` "Inconsistent state" (`:73-74`); source
   gone and destination present is `skipped-already` (`:77-78`); neither
   present is `failed` "Source missing" (`:81-82`); otherwise the folder is
   created and the file renamed, `applied` (`:85-88`). Illegal characters or a
   note extension fail earlier.

Verdict on a `skipped` move_asset: a `skipped-already` is NOT in
`unsatisfiedIds`, so the dependent `delete_source` RUNS (the executor treats
the end-state as present, and graduates it to `applied: true`,
`InstructionExecutor.ts:537-542`). It arises only when the attachment is
already gone from the inbox and something sits at the target. A `failed` move
skips the delete (F6-AC2 holds): the failing cases that leave the file in the
inbox (target occupied while the source is still present; source missing is
the other side) are `failed`, not `skipped-already`.

Consequences:

- Ignore, target occupied, source still in the inbox: Tomo sends the move to
  the original destination unchanged (F1-AC6); at apply both paths exist, so
  the move `failed`s and the origin's delete is skipped. Origin and
  attachment both stay in the inbox. Consistent with F6-AC2.
- Unchecked target (Kado could not check): the move is emitted; if the target
  turns out occupied while the source is present, same `failed`, same result.
- The one divergence from the owner-facing sentence ("if the move fails, the
  source note stays in the inbox"): `skipped-already` is not a failure. If the
  inbox attachment was already removed and a file occupies the target, the
  delete proceeds. Nothing is lost from the inbox (the attachment is not
  there), but the file at the target is not verified to be the embedded one.
  This does not contradict F6-AC2 (which is about a FAILED move) and is not a
  Tomo defect; it is stated here so the owner-facing wording is not read more
  strongly than the executor behaves.

Wording divergence (resolved in T6.2): the `delete_source.depends_on`
description said Hashi "withholds the delete unless every id here is applied
(AND semantics)", but the executor (`InstructionExecutor.ts:536-543`) also lets
`skipped-already` satisfy a dependency.

Answer from Hashi (2026-10-13, tree `c217f66`): a `skipped-already`
`move_asset` stays out of `unsatisfiedIds`, so a dependent `delete_source`
runs; `failed` puts it in, so the delete ends `skipped-dependency`. This is
intended: an interrupted apply that is re-run must still be able to delete
origins. Hashi accepts that it does not verify the file at the target is the
embedded one. The contract now reads "applied or already in place", applied
verbatim to `tomo/schemas/instructions.schema.json` and to the vendored
`hashi-instructions.schema.json` (Hashi's own file with the same one-string
patch). Tests: `tests/test_039_t6_2_vendored_v4.py`.

## `_attachment_suppression_reason` Reads Its Remedy From K16 (spec 039 T5.4)

The "Not filed" line used to compose its own remedy per kind ("retype a usable
folder for it, then re-run Pass 2"), while the "Attachments still in the inbox"
bullet and the shell relay carried a different one for the same item. Owner
ruling 2026-10-12: one remedy per withheld kind. The head (what was withheld
and why) stays here; the remedy is `refusal_sentences.withheld_attachment_remedy`,
shared with `render_md._render_skipped_asset_notice`. The command semantics
behind each remedy are recorded in `docs/tomo/scripts/lib/refusal_sentences.md`.

## An Existing `up::` Target Is Checked Against Obsidian's Link Graph (#82, v0.31.0)

*Superseded by spec 042 T5.3d (v0.33.0): the check and Rule 4.3 are gone — see "No User-Written `up::` Is Dropped" below. Kept as the record of why a check existed.*

`emit_up_preservation_actions` has to know whether a child's existing
`up:: [[X]]` points to a real note. Before v0.31.0 it asked
`resolve_stem_to_path(X)`, a `kado-search byName` substring search that falls
back to "any .md" when no stem matches exactly. That was wrong in two ways:

- **A broken target could look valid.** `up:: [[Map]]` with no note `Map`
  but a note `Mapping Method.md` resolved to that note. Rule 4.2 then moved
  the dead `[[Map]]` into `related::` instead of dropping it (Rule 4.3).
- **A target outside the key's scope looked broken.** Kado search filters by
  scope, so a real parent the key cannot read returned nothing, and Rule 4.3
  silently dropped a link the user had set.

Now the check is two-sided, from the child note's own links as Obsidian
resolved them (`kado-graph`, `KadoClient.graph`):

- **Valid** when a node of `outgoing` matches the target: its stem, or its
  path without `.md` for a path-qualified link, compared case-insensitively
  like Obsidian. `outgoing` includes frontmatter links (verified live
  2026-10-27: `020 Active MOC.md` links `000 Index` only in `up:`, and
  `outgoing` returned `000 Index.md`).
- **Broken** only when `dangling` lists the target (raw link text, alias
  stripped).
- **Neither** means the target resolved to a note outside the key's scope:
  `kado-graph` omits such nodes from `outgoing`, and they are not dangling.
  The link is kept as valid. Keeping a link the user set is the safe side;
  dropping it is not reversible from the instruction set.

The child's own path is still found with `resolve_stem_to_path`: there is no
source note to start a graph walk from. That substring risk is unchanged and
out of scope here.

## An Accepted Extension Expands Into Existing Action Kinds (spec 042 T4.4, ADR-6, v0.32.0)

`_build_moc_extension_actions` turns each `extend_moc` item (an accepted
`around:<MOC>` extension) into `add_relationship` and `link_to_moc` actions.
`extend_moc` itself never reaches the wire: Hashi's schema has no such kind,
and both halves of the change already have one.

WHY it reads `confirmed`, not the manifest: the render loop only puts items
with a template into the manifest. An extension has no template (it creates
no note), so it is never in the manifest.

WHY `emit_up_preservation_actions` is reused unchanged: the PRD asks for "the
same existing-`up::` and Override rules as a new MOC's children" (F1-AC5,
F3-AC3). A second copy of Rule 4.x would drift. Its quirks (first inline `up::`
only, exact comparison to the MOC name) apply to extension members too.

WHY one `outgoing(moc)` call decides which members get a MOC line (Rule 3,
F3-AC4): only `outgoing` keeps direction. `neighbors` also holds backlinks, so
a member that links to the MOC would read as "already listed" and never get its
line. The comparison is `_link_key` (stem or path,
case-insensitive), so a member counts as linked exactly when Obsidian
resolves a link from the MOC to it. `limit` is never passed, because Kado
applies it before the scope filter.

WHY a failed `outgoing` emits a line for every member, not none: a missing
line is silent, while a duplicate line is visible in the MOC and cheap to
delete. The run says the check could not run (`outgoing_checked: false`), so
the user knows to look for duplicates.

WHY the builder reports to a caller-owned list (`extension_reports`) instead
of putting fields on the actions: `add_relationship` and `link_to_moc` are
`additionalProperties: false` on the wire. Every Tomo-only field on them has
to be stripped again later; a separate record needs no stripping. The record
holds only names and flags (Constitution L2): `members`, `already_linked`,
`outgoing_checked`, and `no_relationship`, a list of members that got no
`add_relationship` and why (`up-already-points-to-moc`, or the sentinel error
`child-missing` / `non-markdown-asset` that `filter_unappliable_relationships`
drops later). `instructions-diff` needs all of these to tell a correct run
from a lost action.

WHY the MOC path comes from the item: `filter_missing_extension_targets`
(instruction-render) already resolved it and stamped `target_moc_path`. Asking
Kado again could return a different answer. When nothing was stamped (a direct
`build_actions` caller), the builder resolves the MOC itself with the same
lookup.

WHY the extension's members are de-duplicated (case-insensitive by stem, order
kept): `_parse_supporting_items` does not de-duplicate, and a member listed
twice would otherwise get two `add_relationship` and two `link_to_moc` actions.

## No User-Written `up::` Is Dropped — Rule 4.3 Retired (spec 042 T5.3d, v0.33.0)

Owner decision (2026-10-29): an existing `up::` is always kept, whatever its
target. Rule 4.3 ("Override unticked + broken existing `up::` → `up::
<newMOC>` only, the broken target dropped") is retired, and with it
`up_target_is_broken` and its two `kado-graph` calls (`outgoing`, `dangling`).

`emit_up_preservation_actions` now treats every existing target the same way:

- Override unticked → Rule 4.2: `up:: <newMOC>` + `related:: <old target>`.
- Override ticked → Rule 4.5: the old `up::` stays untouched, `related::
  <newMOC>`.
- The self-link guard stays: an existing target equal to the new MOC stem is a
  no-op.

WHY: a live T5.3 run labelled 41 notes "existing `up::` broken — ignored"
(19 whose target is a note but not a MOC, 22 whose target does not exist),
while render kept every target `kado-graph` could resolve as `related::`. The
doc and the instructions disagreed, and the label promised a deletion the user
had not asked for. The owner's rule removes the disagreement at its source:

- A target that is a note but not a MOC is a parent the user chose. It is a
  real link; demoting it to `related::` keeps it.
- A target that does not exist may be a MOC the user meant to create. Keeping
  it as `related::` keeps the intent visible and lets Obsidian show it as an
  unresolved link; dropping it is not reversible from the instruction set.

WHY no check is left at all: once every outcome is "keep", a check could only
change which marker a dead link lands on, and both rules already decide that
from the Override alone. The check cost one or two Kado calls per child and
was the only reason the render needed `kado-graph` here.

Scope: `emit_up_preservation_actions` has two callers, both in this module —
`_build_up_preservation_actions` (accepted new MOCs from a `/moc-propose`
doc; gated on `override_preserve_existing_up`, which inbox-flow `create_moc`
items never carry) and `_build_moc_extension_actions` (accepted `around:<MOC>`
extensions). Both get the new behaviour. `build_garden_audit_actions` does not
call it: garden-audit repoints or removes broken `up::` lines through its own
`garden_action` items, which the owner confirms one by one.

instructions-diff (the paired consumer) needs no change: it checks per
extension member that SOME `add_relationship` names `[[MOC]]`, and counts no
`add_relationship` actions per child, so one action (old 4.3) or two (4.2)
both reconcile.

## The Entries of Extended MOCs Are Numbered With All MOC Entries (spec 052 T3.5, v0.38.1)

WHY: Hashi runs `link_to_moc` actions by id, and a new section must be written before any other entry of the set for the
same MOC. `_build_moc_extension_actions` ran earlier and numbered its entries first. It now hands them to
`_build_link_to_moc_actions` (`docs/tomo/scripts/lib/render_moc_actions.md`). The list of actions therefore holds them
at step 5, after the moves; their relationship lines stay at step 2.

## WHY a Skip Can Say That the Note Is Deleted (spec 052 T5.6, v0.39.0)

"Skipped by user (kept in inbox)." stood in the same set as the deletion of that note, when an entry for the day was accepted and the
suggestion declined. `correct_skip_reasons` compares both on the final list, because a guard can take the deletion out, and then the
first words are true. Only the text of `reason` changes.
