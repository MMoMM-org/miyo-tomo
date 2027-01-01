# WHY: instructions-diff.py

> Rationale for decisions in `tomo/scripts/instructions-diff.py`.
> Pass-2 coverage audit: parsed-suggestions.json vs instructions.json — the
> conductor's mandatory coverage audit step.

## Version 0.24.0 — logic split into `lib/instructions_diff_*.py` (#216)

The script grew to 1427 lines, past the Constitution's ~300–500 LOC guideline
for core-behaviour files. The logic moved into six lib modules, cut along the
audit's own seams. The CLI file stays at its path and becomes thin. The
function-level rationale in the sections below still applies; only the file
that holds each function changed.

| Module | Holds |
|---|---|
| `instructions-diff.py` | CLI: argparse, `load_json` (exit 2), `_load_tag_handler_groups`, `main`, re-exports |
| `lib/instructions_diff_keys.py` | identity and parsing helpers: `_stem`, `_moc_stem`, `_key_segments`, `_keys_match`, `_confirmed_key`, `_daily_key`, `_same_note_as_any`, `_unique_members`, `_parse_supporting_items` |
| `lib/instructions_diff_expected.py` | `derive_expected`, `summarize_actual`, `links_per_item`, the `group_id` load from `tag-handler-group.py` |
| `lib/instructions_diff_left_out.py` | the `left_out` records, dropped sources, trackers and inserts by name (spec 052) |
| `lib/instructions_diff_reconcile.py` | every `_subtract_*`, `_unresolvable_link_notes` |
| `lib/instructions_diff_extensions.py` | `_reconcile_extensions` (extend_moc per-member check) |
| `lib/instructions_diff_garden.py` | garden-audit mode: `GARDEN_ACTION_ORDER`, `_GARDEN_EXPECTED_KINDS`, `_is_garden_parsed`, `_garden_item_covered`, `run_diff_garden` |
| `lib/instructions_diff_report.py` | `ACTION_ORDER`, `run_diff` (suggestions-mode report and exit code) |

WHY the CLI stays at `tomo/scripts/instructions-diff.py` with unchanged args,
exit codes and output: `synthesis-conductor.md` calls it by path and relays its
`RESULT:` line verbatim. That file is eval-gated, so the split had to be
invisible to it. The output was checked byte for byte before and after on 79
recorded `run_diff` inputs plus the missing-file, invalid-JSON and `--help` paths.

WHY every moved name is re-exported from the CLI: tests load the script by path
via importlib and reach `derive_expected`, `run_diff`, `_subtract_*`,
`_GARDEN_EXPECTED_KINDS` and others as attributes of the loaded module. No test
patches a name on this module, so no call site has to look a name up through it.

WHY `group_id` is loaded in `instructions_diff_expected.py`, not in the CLI:
`derive_expected` is its only user. The load mirrors `lib/render_actions.py`,
which resolves `tag-handler-group.py` relative to `scripts/lib/`. It runs once
per process, when the lib module is first imported, instead of on every load
of the CLI file.

WHY `load_json` and `_load_tag_handler_groups` stay in the CLI: they are the
script's file I/O, and `load_json` owns exit code 2. The lib modules take
parsed dicts and stay I/O-free except for printing the report.

## Version 0.25.0 — deliberate gaps are matched by name (spec 052 T2.4)

WHY: Pass 2 leaves changes out on purpose and records them. How the records are matched is in
`lib/instructions_diff_left_out.md`. Three reported drops stopped a correct run and no longer do:

- a source Kado could not confirm (`tomo.dropped_sources`);
- a new MOC whose place is taken, and the entries into it;
- a clash on a note whose source has two deletions, one ticked and one of its own.

For the last one, every withdrawn deletion is subtracted by its own record in `delete_withdrawals`. The path
lists of the two move guards count only in a set without such a record, so the filter by guard name
(`_CLASH_WITHDRAWAL_GUARDS`) is gone. `tomo.skipped_daily` is matched by kind and day.

## Version 0.7.0 — dedicated garden-audit mode (2026-07-23)

WHY garden-shaped envelopes (confirmed_items carrying `garden_action`) route to
`run_diff_garden` instead of the suggestions math: `derive_expected` branches on
`item.action == "create_moc"` else counts a move_note — garden items carry
`garden_action`, not `action`, so EVERY garden fix was miscounted as an expected
move_note and the audit hard-failed (`move_note expected=N actual=0`) on any
garden-audit doc with confirmed items. Since the conductor's coverage audit step is mandatory
("NEVER skip the coverage audit"), this pre-existing gap blocked every real
garden apply. The garden mode mirrors `render_actions.build_garden_audit_actions`
count math (edit_note_text→1, remove_up_link→1, add_relationship→1, file_note→
link_to_moc + add_relationship) plus path-anchored per-item coverage;
acked_advisories are displayed but expect no actions (they stamp the pushback
ledger, not instructions). Detection is shape-based (all items carry
garden_action) rather than a CLI flag so the conductor invocation stays unchanged.

## Version 0.8.0 — resolve_dead_link in the garden count math (2026-07-24)

WHY `_GARDEN_EXPECTED_KINDS` maps `resolve_dead_link → ("resolve_dead_link",)` (replacing the
`edit_note_text` entry) and `_garden_item_covered` anchors it on path + target: garden-audit's
dead_link fix moved from `edit_note_text` to the semantic `resolve_dead_link` action (see
garden-audit-parser.md 0.11.0), so the coverage audit must expect+match the new kind or every
dead-link fix would read as an uncovered item.

## Version 0.15.0 — the daily-only suppression joins on the note (spec 034 T5.0c)

WHY `derive_expected`'s `confirmed_stems` set and `daily_only_seen` loop were
re-keyed onto the note's identity: this module is the paired consumer of
`render_actions._build_delete_source_actions`, and T5.0b re-keyed that emitter's
six delete-bookkeeping collections onto the resolved vault-relative path
(ADR-1). The audit kept the removed shape — bare filename stems — so once
recursive discovery (Phase 3) let two inbox notes share a filename, the two
modules disagreed by one on two of T5.0b's four cases (two daily-only
namesakes; one confirmed plus one daily-only). Nothing was misdeleted and
nothing was missed: the instruction set was right and only the expectation was
stale. But `derive_expected` feeds `delete_source coverage: expected=N
actual=M`, which is the artefact the user reads to judge whether Pass 2 did the
right thing, so a correct run reported `[DIFF]`.

The stale `NOTE` that used to head that block deferred the work "until T2.3b",
which had already landed (`phase-2.md:153`) — a comment deferring to a closed
task reads as a live justification, which is why the collapse survived T2.3b's
own sweep.

### Why `_origin_key` Was Not Copied Across

`render_actions._origin_key` is not importable as the answer here, and copying
its shape mechanically breaks the mixed input. The emitter always holds
`inbox_path`, so it resolves EVERY key to one canonical spelling
(`resolve_source_path`) before comparing, and plain equality is then correct.
This module has no `inbox_path` — it reads only the parsed suggestions — so its
two sides can legitimately carry the same note in two spellings: a confirmed
item's full `item_key`, and a daily entry that fell back to its bare
`source_stem` because `enrich_daily_updates_with_item_keys` found the
discriminator ambiguous and declined to guess. Under set equality those two
split, the audit expects a deletion the emitter does not make, and the fix
would have moved the false `[DIFF]` rather than removed it — the direction that
bites hardest, because a note at the inbox ROOT is the common case.

`_same_note_as_any` is therefore `_keys_match` applied in BOTH directions.
`_keys_match` already encodes exactly the tolerance needed — a key may carry
one extra leading segment where the other was never inbox-joined — but it was
written for the move_note join, where the expected side is known to be the
unqualified one. Here either side may be, so the direction cannot be assumed.
The tolerance stays narrow in the way that matters: two qualified keys in
different inbox subfolders share no path suffix and remain distinct, which is
the collapse the task existed to remove. It remains deliberately tolerant for a
multi-segment `source_stem`, which ADR-2 says cannot occur — `source_stem` is
display text, a bare filename.

### The Appended Value Stays a Bare Stem

`expected_deletions` holds display stems, not keys, and the daily-only branch
still appends one — deliberately, not by omission. Only its LENGTH reaches the
coverage line, but source 4 (tag-handler groups) dedups against
`set(expected_deletions)` by comparing `_stem(source_path)`. Appending a full
path there would silently stop that dedup from matching a daily-only entry.
Sources 1, 3 and 4 all append stems; the collections that JOIN are keyed on
identity, the list that is merely counted is not. That split is the same one
source 3 (`paired_origins_seen`) already made.

## Guard-Withheld Moves Are Not Coverage Gaps (spec 034 T5.3, T5.4)

Renamed to `_subtract_withheld_moves` by T5.4 and now called for **both**
withholding lists — `destination_clashes` and `attachment_suppressions`.
They report the same shape (a `dropped` list of moves, a `withdrawn_deletes`
list of paths) because the emitter withdraws deletes through one shared
mechanism; a second subtraction here is exactly the drift that produced
T5.0c one module over.

`_subtract_withheld_moves` removes, from the expected tallies, the moves
the Pass-2 destination guard withheld and the paired deletes it withdrew with
them. Without it the audit reported `RESULT: FAIL — count or coverage mismatch`
on a **correct** instruction set — `move_note 2 → 0`, `delete_source 2 → 0`,
`file=[MISSING]` on both items — and `synthesis-conductor.md`'s coverage audit
step makes a mismatch fatal, so a destination clash would have halted the run with a message
blaming Tomo for drift rather than naming the clash.

Two details the shape does not make obvious:

- The move join is `_keys_match`, not set membership. A clash entry's
  `source_inbox_item` is the inbox-joined path a rendered action carries, while
  `by_item`'s key comes straight from `confirmed_items` and is never
  inbox-prefixed. This is the same asymmetry `_same_note_as_any` exists for.
- Deletions are matched by the raw path first, the bare stem second, because
  `derive_expected` appends an audio peer under its full path and an origin
  under its stem. Matching on one alone leaves the other counted.

The note counts moves and withdrawn deletes separately rather than implying one
delete per move — a kept-source item has none — which is only accurate because
`withdrawn_deletes` itself names real removals.

The withheld count is emitted as an observation naming the `Not filed` section
of `instructions.md`, so the audit points at the real report instead of
restating a number. See `docs/tomo/scripts/lib/render_actions.md`, "The Pass-2
Destination Guard".

## An Unfiled Attachment Is Not a Coverage Gap Either (spec 034 T5.4)

`_subtract_skipped_assets` removes, from the expected `move_asset` tally, the
attachments the renderer deliberately did not file — every path K1
(`attachment_plan._decide`) withholds and records in `skipped_assets`. The kind
set (`no_basename`, `vault_collision_held`, `typed_name_refused`,
`typed_folder_refused`, `collision`, `vault_occupied` at time of writing) is K1's.

This closes a gap that predates T5.4 and was measured on HEAD before it:
`derive_expected` counts one expected `move_asset` per distinct attachment path
on the confirmed items, while `_build_move_asset_actions` emits none for a
refused one, so the audit reported `move_asset expected=2 actual=1 [DIFF]` and
`RESULT: FAIL` on a correct instruction set. It dates to spec 031 and was
unreachable until recursive discovery let two files share a basename. It is
fixed here rather than backlogged because T5.4 makes the clash a normal outcome
and the coverage audit step of `synthesis-conductor.md` halts the run on a mismatch.

The subtraction is per skipped entry rather than per path lookup because
`expected` keeps only the count, and `_build_move_asset_actions`' global `seen`
set already guarantees one entry per distinct path.

## A Withheld Move's MOC Bullets Are Not Coverage Gaps Either (spec 034 T5.5)

`_subtract_withheld_moves` already removed a withheld move and its paired
deletes from `expected`. It did not remove that item's expected `link_to_moc`
bullets, because until T5.5 the emitter did not withdraw them — it emitted a
bullet naming a note it had just refused to file. Now that
`_drop_moves_with_paired_deletes` withdraws them, the subtraction is owed, or
the audit reports `RESULT: FAIL — count or coverage mismatch` on a correct
instruction set and `synthesis-conductor.md`'s coverage audit step halts the run
blaming Tomo for its own guard.

### The Subtraction Is Derived, Not Reported

The emitter records `withdrawn_moc_links` on each withholding, and this
function deliberately ignores it, subtracting `info["expected_links"]` — the
audit's own derivation from `confirmed_items` — instead. An audit that accepts
the emitter's account of what the emitter emitted checks nothing.

### It Also Closes a Pre-Existing FAIL

`derive_expected` counts one bullet per item per parent MOC;
`_build_link_to_moc_actions._emit` dedups by `(target MOC, title)`. Two
same-titled items under one MOC therefore expect 2 and emit 1, and that
mismatch was already live before T5.5 — the clash path just never exercised it,
because every fixture that reached this function built its items with
`parent_mocs: []`. Deriving from `expected_links` lands correctly on both
shapes: drop one of two authors and 1 is subtracted while the shared bullet
survives; drop both and 2 is subtracted while the bullet is withdrawn.

Since spec 052 both sides count one entry per item: the emitter tells two notes
of one title apart, and so does the check (`links_per_item`, see
`docs/tomo/scripts/lib/instructions_diff_expected.md`).

## Withheld MOC Links: Subtract for All Three Causes, Observe Them Separately (spec 034 T6.0d)

`_subtract_unresolvable_links` removes the links `filter_unresolvable_moc_links`
withheld from `expected["counts"]["link_to_moc"]` and from the withholding item's
own `expected_links`, the way `_subtract_skipped_daily`, `_subtract_withheld_moves`
and `_subtract_skipped_assets` do for their causes.

WHY the count table subtracts for **all three** causes even though the causes are
not equivalent: the count table answers one question — did the renderer emit what
the document promised — and under every cause the renderer withheld the link. A
raw `[DIFF]` for two of the three would misdiagnose a deliberate withholding as
drift, halt the run at `synthesis-conductor.md`'s coverage audit step, and tell the user Tomo
lost an instruction it in fact refused to write.

WHY the distinction is kept in `observations` instead: that channel is
non-blocking, compatible with exit 0, and printed unconditionally when non-empty,
so an offline run is still visibly different from one where Kado confirmed the
MOC absent. Silence would be the conflation; a hard fail would be the wrong
diagnosis. The observation is the third state that already exists.

WHY **one aggregated note per cause, never one per link**: `client is None` is a
single condition set once for the whole run, so every tier-2 miss in that run
shares it — a run with Kado down would emit a note per link and bury the one
fact that matters. Every other withholding note here aggregates a count plus a
pointer to the itemised detail in `instructions.md`; these follow that template.
The two "nothing was checked" causes keep **two** notes rather than one merged
one, because merging them re-collapses the distinction the table exists to draw.

WHY every matching expectation is subtracted rather than the first: a missing MOC
withholds the entries of all items with that title, and the record names only the
title. A second record of the same title then finds nothing left to subtract.

### The Garden Audit Owes the Same Subtraction

A garden `file_note` whose File-under value is a user-typed stem leaves the
parser with `target_moc_path: None` and is resolved by the same tier-2 lookup in
the same `main()`, so it reaches the same guard. `run_diff_garden` keeps its own
count table and its own per-item coverage, so both had to learn about the
withholding independently — without that, withholding a garden link turns
`link_to_moc expected=2 actual=0 [DIFF]` plus two `[MISSING]` items out of a
correct instruction set. Pinned by a garden-shaped case in
`tests/test_034_t6_0d_unresolvable_moc_links.py`.

## No New Arithmetic for spec 037's Asset-Collision Remedies (T3.2, proven not assumed)

Spec 037 gave Pass 1 three attachment-collision remedies (`rename`,
`keep_in_inbox`, `ignore`) plus a degraded-rename fallback, all consulted by
`_build_move_asset_actions` (`lib/render_inbox_actions.py:65-125`). ADR-3 claimed this
file needed no change to account for any of them. `tests/test_037_t3_2_audit_
needs_no_new_arithmetic.py` demonstrates that claim instead of asserting it —
`git diff main...HEAD -- '*instructions-diff*'` for spec 037 is empty, and the
test file runs all four outcomes, mixed and isolated, through the real
`run_diff` unmodified.

WHY no change was needed: `derive_expected`'s `move_asset` count
(`:481-493`) keys on the attachment's SOURCE path from the confirmed item and
counts with `len()`; `summarize_actual` (`:520-523`) is a raw per-kind tally
over `instructions.json["actions"]`. Neither reads a `move_asset`'s
`destination`. A `rename`'s new basename — successful or degraded — is
therefore invisible to both sides of the audit: `ignore` and a successful
`rename` are counted exactly like a conflict-free attachment, because from
this file's perspective there is no difference. Only `keep_in_inbox` and a
degraded `rename` change anything the audit can see, and both change it the
same way: they add a `skipped_assets` entry, and `_subtract_skipped_assets`
(`:922-946`) already decrements expected `move_asset` for every entry it
finds there — regardless of `kind`. `instruction-render.py` (`:980-984`)
does not even project `kind` into `instructions.json`; the subtraction was
never keyed on it and could not be even if a future edit tried.

WHY the six cases split into two kinds of evidence, which the first version of
this paragraph got backwards.

**The subtraction's loop is pinned by three of the five happy-path tests** —
`keep_in_inbox`, the degraded `rename`, and the mixed run. Each carries a real
`skipped_assets` entry from the render pipeline through the unmodified
subtraction, so gutting `_subtract_skipped_assets` to `return 0` fails exactly
those three. **Measured 2026-09-27** in a worktree, twice: by the T3.2
code-quality review and again independently. `ignore` and a successful `rename`
produce no entry at all, so they are untouched by that mutation — correctly, as
the audit is meant to treat them like any other move.

**The sixth test pins something else, and is still worth having.** It takes the
`keep_in_inbox` fixture's own `instructions.json` projection and strips the
`skipped_assets` entry, then asserts `RESULT: FAIL` with `move_asset`
specifically mismatched (expected 1, actual 0). That is a DATA-OMISSION fault —
a renderer bug, a truncated write, a hand edit — and it is independent of
whether the subtraction code is intact. It cannot detect a gutted loop, because
it empties the list the loop would have iterated.

This paragraph originally claimed the sixth test was *the only* one sensitive to
removing the loop. That was false in both halves: the sixth is insensitive to it
and three of the others are sensitive. The wrong claim entered in the task text
that commissioned the test, and was copied into the test file and this document
before anyone ran the mutation. Recorded rather than quietly rewritten, because
a reader who trusts it would protect the wrong test.

WHY this could have gone the other way: the mechanism holds because both
`derive_expected` and `_subtract_skipped_assets` are generic — one counts
confirmed attachments by source path, the other subtracts one expected
`move_asset` per `skipped_assets` entry, neither aware of *why* an entry
exists. A future remedy that changes the **count** of `move_asset` actions
per attachment (e.g. splitting one attachment into several destination
candidates before settling on one) would desync this counting, because
`attachments_seen` on the expected side is built from the confirmed item's
attachment list, one entry per listed path — it has no way to expect more or
fewer `move_asset` actions than attachments listed.

Not *silently*, though, and the first draft of this paragraph said so wrongly.
A single such fault surfaces as a visible `[DIFF]`: over- or under-subtracting
from `expected` without a matching change on the `actual` side always leaves a
detectable imbalance. Going quiet takes **two** independent faults of opposite
sign cancelling across different attachments — which is a pre-existing
limitation of counting `move_asset` in aggregate rather than per item, not
something spec 037 introduced. Corrected 2026-09-27 after the T3.2 compliance
review traced the concrete violation scenarios instead of accepting the
wording; a WHY doc that calls a detectable failure silent invites someone to
build a guard against a problem the audit already catches. The audit is safe today
because every spec 037 remedy still resolves to *at most one* `move_asset`
per attachment (filed, renamed-and-filed, or withheld) — never more.

## `_subtract_skipped_assets` Does Not Enumerate Withheld Kinds (spec 039 T4.3)

WHY the docstring names K1 (`attachment_plan._decide`) instead of listing the
withheld kinds: the plan owns the kind set and grew it in spec 039
(`typed_folder_refused`, `vault_occupied`, ...). A list here would be a second
copy that goes stale. The arithmetic is unchanged — one subtraction per
`tomo.skipped_assets` entry, whatever the kind.

## An Extension Is Checked Per Member, Not as a Move (spec 042 T4.4)

Before 0.23.0, every confirmed item that was not `create_moc` was expected to
be a `move_note`. An `extend_moc` item would have been counted as a missing
move and a missing paired delete. It has no `source_path`, so it was audited
by an empty key. Extensions now get their own branch. They are left out of
`by_item`, the move count and the delete count.

WHY the already-linked set comes from `instructions.json`: whether the MOC
already links a member is decided at render time from `outgoing(moc)` (ADR-6),
and this script has no Kado access. The renderer records each extension in
`tomo.extensions`: `members`, `already_linked`, `outgoing_checked`,
`no_relationship`. This script trusts those records only for what the
renderer saw in Kado. The member list comes from `parsed-suggestions.json`.

WHY the member list is de-duplicated (order-preserving, case-insensitive) before counting or checking: the renderer expands a member listed twice in `supporting_items` once, so the raw list would make the diff expect link lines that are never emitted and hard-fail a correct render.

WHY `already_linked` and `no_relationship` names are matched case-insensitively (casefold, v0.23.2): the member list is de-duplicated case-insensitively, so the record's spelling of a member and the parsed spelling can differ only in case. An exact-case check would treat such a member as not already linked (or as owing a relationship) and hard-fail a correct render.

For each member of each extension it checks:

- **One `add_relationship`:** at least one on the member that names the MOC, in
  whatever spelling, on the line it was approved for. A member listed in
  `no_relationship` owes none. A record in `tomo.left_out` about that line can
  explain the gap, unless the change was merged into the line or the record is
  about another part of it. Any other gap is a hard fail.
- **Link lines:** exactly one `link_to_moc` from the member to the MOC when it
  is not in `already_linked`, and none when it is. A missing line or an extra
  line is a hard fail (F3-AC3, F3-AC4).

WHY `add_relationship` is checked per member but kept out of the count table:
the table has never counted `add_relationship`. A new MOC's children get
theirs without any expectation here. Adding the kind to the table would make
every existing moc-proposal run fail.

A record missing from `tomo.extensions` is a hard fail: the extension was
confirmed and not rendered. An extension listed in `tomo.withheld_extensions`
is expected to produce nothing. Its member links are still reported as an
observation, so the withholding is visible.

## Version 0.26.0 — no action counts twice (spec 052 T2.4)

A replacing insert is matched by its marker, a merged change by the id of the action that makes it, and an approved
handler text without its group is missing. A parent line into a MOC that is not created is refused. See
`docs/tomo/scripts/lib/instructions_diff_left_out.md`.

## Version 0.28.0 — the groups come from the parsed file (spec 052 T5.5)

`--groups-dir` still works and `synthesis-conductor.md` still passes it, but it only counts for a parsed file that names no
groups. Before, renderer and check read the same wrong files and agreed. The check now also compares the text of each
insert and refuses one nobody approved. See `docs/tomo/scripts/lib/instructions_diff_left_out.md`.
