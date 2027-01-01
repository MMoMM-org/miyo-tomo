# WHY: scripts/shared-ctx-builder.py

> Rationale for decisions in `tomo/scripts/shared-ctx-builder.py`.
> Builds the per-run `shared-ctx.json` envelope that every Phase-B
> `inbox-analyst` subagent reads. Only decisions with a non-obvious WHY are
> recorded here; the script docstring + `--help` cover usage.

## `build_placeholder_links` Filters to the MOC Naming Convention (Condition C)

WHY: `moc-tree-builder` detects **every** dead wikilink in MOC bodies — a
placeholder link in the general sense. A dead link may point to a missing MOC
**or** to a missing regular note. `inbox-analyst` Condition C uses this list to
offer MOC *creation* ("you linked `[[X]]`, want me to create that MOC and link
this item?"). Offering MOC creation for a dead link that was never meant to be a
MOC is the same over-detection bug as the date links — only larger.

T4.3 live validation (2026-06-09) measured it on the real vault: of 196 unique
placeholder targets, only **38** followed the vault's MOC naming convention
(`(MOC)` parenthetical or a trailing ` MOC` word). The other 158 were missing
regular notes — `$ Körperliche Fitness 2024`, `011 Index`, bare topic names —
which Condition C must not propose as MOCs.

The filter lives **here, at the Condition C feed**, not in the cache and not in
the detector:
- The cache (`moc-structure-cache.yaml`) stays a complete dead-link record —
  detection remains the general "all placeholder links" primitive (the user's
  terminology: they ARE placeholder links; only the `(MOC)`/` MOC` ones are
  missing MOCs).
- Filtering at the feed keeps the shared-ctx envelope lean (M6) — the 158
  non-MOC links never multiply across N analyst subagents.
- Condition C (the sole consumer) only ever sees genuine missing MOCs, so it
  cannot propose a MOC for a missing regular note.

`_MOC_NAME_RE` uses `\bMOC` so a mid-word "...MOC" (e.g. `COMMOC`) never matches;
the match is case-insensitive and anchored at end-of-string so `[[X (MOC)]]`,
`[[X MOC]]`, and `[[x moc]]` all qualify while `[[X MOC Notes]]` does not. The
convention is currently hardcoded (matches the date-filter precedent in
`lib/placeholder_detect`); promote to vault-config if a vault needs a different
MOC marker.

## `build_placeholder_targets` — names only, each once (spec 040 ADR-7)

The context carries `placeholder_targets`, a sorted list of unique target names,
instead of the `{target, referenced_by}` objects. The analyst's Condition C
compares only the target against the item's theme; `referenced_by` was never
read from the context, and the same target referenced by several MOCs was sent
several times. The filter above (`build_placeholder_links`) is unchanged and
still decides which dead links name a missing MOC; `build_placeholder_targets`
only deduplicates its result. The discovery cache keeps the full records.

The key is always written — `[]` when the vault has no placeholder MOCs — so the
analyst's `--field placeholder_targets` read never exits 1 for an absent key.
The old key was renamed, not reshaped in place, so any prose still expecting
objects fails loudly instead of misreading strings.

## Eligible MOCs and the delivered `name` (spec 040 ADR-1, ADR-5)

The code is in `lib/ctx_inventory.py` since v1.18.2, because `/connect` needs the same list
(see its page). The tag prefixes moved with it. The library raises an error when the prefixes cannot be
read; this script turns it into the same `ERROR:` line and exit 1 as before.

Every analyst will read the *names* of all MOCs and fetch the detail of only the
ones it nominates. A name must therefore resolve to exactly one MOC, which a
title alone does not guarantee. `assign_names` gives each MOC its title, unless
another eligible MOC has the same title (compared by `path_key`, so `Projects`
and `projects` collide as they do in Obsidian). Among colliding MOCs the single
one inside `concepts.map_note` keeps the title — that is the MOC a LYT or MiYo
vault owner means — and the others carry their path, which is unique. When zero
or several of them lie in the MOC folder, all carry their path: there is no
principled way to pick one. The rule runs once here, so "every delivered name
resolves to one MOC" holds by construction rather than by a reader's guess.

MOCs tagged `MiYo/Tomo/exclude/moc` are not eligible. This supersedes spec 021
ADR-13 B-moc for inbox link candidates only: B-moc kept such MOCs (root indexes
like `000 Index`) in the link pool, which the owner reversed on 2026-10-23.
`/moc-propose` still keeps them in its own pool. Exclusion runs before naming,
so an excluded MOC never forces its namesake onto a path.

`mocs[]` is sorted by path so the output is deterministic for golden baselines
and for the prompt cache.

## `build_asset_folder` — threading `concepts.asset` to a process that can't read config (spec 031)

WHY `concepts.asset` is read HERE and written into `shared-ctx.json` as
`asset_folder`, rather than `suggestions-reducer.py` reading `vault-config.yaml`
directly: the reducer has never had a `--config`/`--vault-config` argument — only
`instruction-render.py` does, at instruction-render (Pass-2 apply) time. But the
suggestions document (Pass 1, which the reducer produces) needs to tell the user
where attachments will be filed BEFORE they approve — see
`suggestions-reducer.md`'s "destination is a run-level preamble" note for the full
reasoning. `shared-ctx-builder.py` already reads `vault-config.yaml` once per run
and already writes an envelope the reducer already loads (previously only for the
tracker field→section map); adding one more resolved value to that existing
envelope avoids building a second, parallel config reader for one string.

WHY the default is imported (`from lib.render_actions import
DEFAULT_ASSET_FOLDER`) rather than restated as a literal: `render_actions.py` is
where the destination is ACTUALLY used to build a `move_asset` action's real
destination path (`_asset_dest_join`). A second hardcoded copy of
`"Atlas/290 Assets/295 Attachments/"` here would be a duplicate literal that could
drift from the canonical one — exactly the DRY/SSoT violation this repo has
explicitly rejected elsewhere in this same spec (the `KNOWN_FILE_EXTENSIONS`
relocation, see the spec's decision log). Importing the dotted `lib.render_actions`
module requires the script's own directory on `sys.path` (`sys.path.insert(0,
str(SCRIPT_DIR))`) — distinct from the existing `sys.path.insert(0, str(SCRIPT_DIR
/ "lib"))` used for the BARE-name `kado_client`/`profile_conventions` imports;
both insertions coexist without conflict.

WHY `build_asset_folder` normalises with `folder.rstrip("/") + "/"` (matching
`_asset_dest_join`'s own normalisation exactly), not just `.strip()`: a configured
`concepts.asset` value without a trailing slash (or with a doubled one) would
otherwise make the shared-ctx envelope — and therefore the rendered preamble line —
name a DIFFERENT string than the one `_asset_dest_join` actually builds the real
destination from at apply time. The document would tell the user one folder while
the file lands in another, with nothing erroring — the same "document says one
thing, vault does another" failure class this spec exists to close, just moved one
layer up into the destination string itself instead of into a missing action.
Every existing vault-config value happens to carry a single trailing slash by
convention, which is exactly why this was easy to miss and worth normalising
defensively rather than trusting the convention to hold.

## Why nothing is shed any more: size guards, not a budget (spec 040 ADR-4)

`enforce_budget` is gone. The builder writes every eligible MOC with the full
detail `build_mocs` gives it, and `size_guards` only *warns*.

**Why shedding existed.** Every Phase-B analyst used to read `mocs` whole
(`--field mocs`), so the file's size was multiplied by the fan-out — twelve
times in a normal run. A file-level budget (40960 bytes) was the only lever,
and it was pulled by deleting derived detail: callouts first, then headings
greedily per MOC, then topics. On a growing vault that lever fired on every
run: measured for #173, headings vanished entirely at about 96 MOCs and the
file overflowed even with nothing left to shed at about 216. A MOC without
headings cannot be anchored (spec 022 tier-1), so the analyst's placement got
worse exactly as the vault got richer — silently, because a missing heading
looks like a MOC that has none.

**Why it is gone.** Since spec 040 no reader loads `mocs` whole. Each analyst
reads the name list (`--moc-names`) and fetches detail only for the MOCs it
nominates (`--mocs-from`, at most 20). The cost that the budget protected
against no longer scales with the file, so shedding buys nothing and still
costs fidelity. PRD F2-AC2 requires the nominated MOC to arrive with its
headings and callouts intact; any shedding pass contradicts that.

**Why the guards sit at the single-read level.** What reaches a subagent's
context is a *read*, not the file. So `size_guards` measures the reads an
analyst actually performs, each serialised the way `read-shared-ctx.py`
prints it (compact JSON):

| read | what is measured |
|---|---|
| `names` | the `--moc-names` output |
| `step1` | the Step-1 `--fields daily_notes,classification_keywords,tag_prefixes,asset_folder` object |
| `placeholder_targets` | the `--field placeholder_targets` output |
| `detail` | 20 × the largest single `mocs[]` entry — the worst `--mocs-from` result |

Each read over `--max-bytes` produces one `WARN:` line naming the read and its
size; the file is still written. The default dropped from 40960 to 32768
because it is now a per-read threshold, kept under the smallest observed
tool-result spill (~37.7 KB, `SPILL_FLOOR_BYTES` in
`tests/test_read_shared_ctx.py`; SDD CON-3): above that a Bash result reaches
the model as a 2 KB preview, so a warning must fire before a read gets there. A warning, not an automatic fix: an extreme vault
(e.g. 512 MOCs with 60-character titles, about 32 KB of names) is told so and
the fix is a follow-up, not a silent degradation. The skills already repeat
every `WARN:` line from this call (see below), so the guard reaches the user.

The total file size is still reported (`bytes=`) but no longer judged: the
file is never read whole by an analyst.

## History: why the budget only shed derived data (2026-09-13 to spec 040)

The section below records the earlier fix. Its lesson — curated configuration
(tracker keyword lists) is never shed to save bytes — still holds: with no
shedding pass at all, nothing in the context is altered for size.

`enforce_budget` used to run seven passes. The first four trimmed tracker
descriptions to 200 characters and then emptied `negative_keywords`,
`positive_keywords` and `keywords` — **before touching a single MOC**. Only
then did it start on `editable_callouts`, headings and topics.

That ordering was backwards on every axis:

- **What it shed.** Keyword lists are entered by a person through
  `tomo-trackers-wizard` and are the entire basis of tracker matching. MOC
  inventory is derived from the vault and rebuilt on the next
  `/explore-vault`. Shedding the irreplaceable to protect the regenerable.
- **Where the weight is.** Measured on the live instance 2026-09-13: `mocs`
  held **77%** of a 38.6 KB context (29.7 KB across 64 entries) while every
  tracker field together held 9.6%. The keyword lists inside that are a
  rounding error — emptying all fifteen bought about 1.1 KB.
- **How it failed.** Silently. Nothing logged, nothing validated, and the
  analyst's fallback degrades without complaint. The observable effect was
  that trackers stopped matching, which reads as a classification problem
  rather than a configuration one.

It was firing constantly, not at some rare extreme: untrimmed the same context
was **42104 bytes** against a 40960 budget, so it emptied the keyword lists on
every single run. The user's account — "the trackers worked and then the
keywords were gone" — is exactly this crossing the threshold as the vault grew.

The passes are now: `editable_callouts`, then headings greedily per MOC, then
topics. All three are derived, so shedding them costs a re-derivation and
nothing else. On the same live data the budget is met at 38935 bytes with all
fifteen tracker fields keeping their keywords.

**If the budget cannot be met** after shedding everything derived, the builder
now says so on stderr instead of silently emitting an oversized file. That is
the honest failure: `shared-ctx.json` is read by *every* subagent, so its bytes
are multiplied by the fan-out — twelve times in a normal run — and the fix is
either less MOC inventory or a deliberate `--max-bytes`, not quietly deleting
someone's configuration.

## Why `warn_unusable_trackers` keys on positive_keywords alone

`_seed_keywords` derives `keywords` from the field name, so that list is never
empty. But the analyst's matching rule reads `positive_keywords` and nothing
else — `keywords` reaches the context and is read by no one. Counting it in the
warning would silence the check on precisely the configuration it exists to
report: fifteen fields with seeded keywords, no positive keywords, and no way
to match anything.

The warning stays quiet when `trackers_enabled` is false or a field's `active`
is false. "I do not use trackers" is a configuration, not a gap, and a warning
that fires on a deliberate choice is one people learn to ignore.

## Why the keyword warning no longer says "cannot match"

The warning shipped on 2026-09-13 claiming that a tracker field without
`positive_keywords` "cannot match". The reasoning was sound on paper: the
analyst's documented fallback splits the field's `description` into words and
looks for them in the note body, and every shipped description is English while
the vault this is tested against is German — no overlap exists to find.

The live run on 2026-09-14 refuted it. All fifteen fields were keywordless, the
warning fired, and the analyst filed three tracker updates anyway:

    Sport      = true    "Laufrunde (5km run) matches Sport tracker"
    HealthFood = true    "Haferbrei mit Beeren, ohne Zucker = healthy food"
    ToBed      = "22:45" "Content states bedtime 22:45 (ins Bett)"

`Sport`'s description is *"Did physical activity happen today?"*. No word of it
appears in the note. The analyst is an LLM and matched semantically, ignoring
the mechanical fallback its own definition prescribes.

So the failure is not that nothing fires. It is that **what fires is
unaccountable**: every match lands at a flat 0.5 confidence, and the
negative-keyword suppression step is skipped entirely, because that step is
reached only when a positive keyword hits. A field with keywords can say "yoga
hits, but 'watched a video about' is in the same sentence — suppress". A field
without them cannot. The wording now says that instead.

The same false claim was in `/tomo-setup`'s phase-3b prompt ("Tomo will never
file a tracker update for them") and is corrected there too. A warning that
promises an absence the user then observes happening trains them to ignore it.

## Why the skills must repeat the warning out loud

The warning goes to stderr, the conductor sees it in its Bash result, and in
the same live run it summarised the step as "Shared context built (64 MOCs, no
drops)" — the WARN line never reached the user. Fifteen unusable fields were
reported to nobody.

Both `suggest-handling` and `force-atomic-handling` now carry a `STRICT` at the
`shared-ctx-builder` call telling the runtime to repeat every `WARN:` line
verbatim before dispatching. Nothing else in the pipeline reads stderr, so
without that instruction the check exists only in the transcript.

This is the gap the owner named directly: `/explore-vault` asks about two
missing templates on every single run, while the missing keywords pass
unmentioned.

## A Tracker Field's Configured `syntax` Wins (v1.12.0)

WHY `_field_syntax` now sits between `build_tracker_fields` and `_syntax_for`:

`syntax` is a declared property of a tracker field in
`vault-config-trackers.schema.json` — *"How the field is serialised in the
daily note"* — and `vault-config-writer.py` treats it as **required**,
validating it against the same four-value enum. `build_tracker_fields` then
discarded it, calling `_syntax_for(field_type)` unconditionally and writing a
guess derived from the field's `type` into shared-ctx.

The two rules disagree because they answer different questions. A field's
`type` describes its value; `syntax` describes the shape of the user's
daily-note template. Nothing about `type: text` implies a callout.

Found by Hashi on the 2026-09-15 run, raised as a question rather than a bug
report. From one source note Tomo emitted `Sport` and `HealthFood` as
`inline_field` and `ToBed` as `callout_body` — the first two `type: boolean`,
the third `type: text`. All three are configured `inline_field`, and the vault
settles it: `Calendar/301 Daily/2026-09-08.md` carries

    ## Habit
    ### Yesterday
    - ToBed:: 23:30

an inline field under a heading, with no callout of that name anywhere in the
note. Applying the emitted action against it is a hard `Section not found:
Habit` — one of three tracker actions failing while the other two succeed.

WHY this stayed invisible through a green run: Hashi's QA vault had no such
callout either, so they added one to make our value work rather than reporting
it. The run passed 28/28 and the defect travelled inside a success. It would
have failed on the next vault that took the config at its word — including
ours.

WHY the derivation stays rather than being deleted: a config that omits
`syntax` keeps the behaviour it has today. Only an explicit value overrides,
and a blank string counts as omitted so an empty field never reaches the wire
as a syntax value.

## `daily_log.enabled` reaches the analyst (#199, v1.15.0)

WHY: `vault-example.yaml` documents `daily_log.enabled` ("set false to disable
daily-log updates entirely"), the daily-log wizard writes it, and the analyst's
Step 8b Evaluation 2 branches on it. Until 1.15.0 the builder copied only the keys
in `_DAILY_LOG_DEFAULTS`, which had no `enabled`, and the schema forbade the key.
A user who switched the log off still got log entries, and nothing reported it.

The key now sits in the defaults (`True`, so an absent key keeps today's
behaviour) and is required by the schema, so every built context carries it. It
switches off only the log section (`log_entry` / `log_link`); trackers have
their own `trackers.enabled`.

This went unnoticed because the reader's contract test used a hand-written
fixture that included the field. The fixture is now built by the real builder
(spec 040 T2.2); that is what exposed the gap.

## `--warnings-out`: a saved copy of the WARN lines (spec 043 F4, v1.16.0)

WHY: `suggest-handling` must relay every `WARN:` line to the user before its
first dispatch. Three smokes showed the model noting the warning in thinking
and moving on, under three different prose wordings (spec 043 findings F4).
The relay therefore became the copy of a tool result: step 3 runs
`cat tomo-tmp/setup-warnings.txt` and outputs its stdout. That needs the lines
in a file the skill can print on its own, with nothing else in it.

WHY capture at print time (a stderr wrapper for the run) rather than return the
lines from each producer: `WARN:` lines come from four places
(`warn_unusable_trackers`, `size_guards`, the `moc_proposal` config check and
the tracker description check). A wrapper catches every one of them, including
any added later, and the saved text is byte-for-byte what stderr showed.

WHY rewrite on every run, also on an error exit, and leave an empty file when
there were none: the relay step has no way to tell a stale file from a fresh
one. An empty file prints nothing, which the skill reads as "no warnings".

WHY optional: `force-atomic-handling` runs the same build without the early
relay and does not need the file.

## Tracker Syntax Is Reduced to What the Wire Accepts (#212, v1.17.0)

WHY `task_checkbox` becomes `checkbox` here: the config schema and the writer accept
four syntax values, `instructions.schema.json` accepts three. `render_actions.py`
copies the value into `update_tracker.syntax` and the renderer does not validate the
wire before writing it, so a vault with a `task_checkbox` tracker would have sent an
invalid action to Hashi. Both words mean the same `- [x] Field` line. Normalising at
the builder keeps existing configs working and leaves Hashi's vendored schema alone,
so no cross-repo change is needed.

WHY a `frontmatter` field is dropped with a WARN rather than passed on: no wire syntax
can write it, and the writer already rejects it, so only a config written by hand or
by an older wizard can carry it. Passing it on repeats the invalid action; failing the
run for one tracker costs the whole inbox run. The WARN is what `--warnings-out`
relays, so the owner sees why the tracker is not proposed.

## The Script Also Records What the Run Reads (spec 052 ADR-2, v1.18.0)

WHY here: a source may only be deleted while its body is still the one that was analysed, so
Pass 1 has to store a hash of every source before the analysts start. This script runs before
every analyst in both Pass 1 flows, knows the run id and is called by skills that must not change.
A step of its own would need a new call in an eval-gated skill. The script makes one call;
which sources, the limits and the wording are in `lib/pass1_baselines.py` (see its page).

WHY after the context is written: the recording cannot change the context, and when the
command is killed while it waits for Kado the context is there to look at. The script still returns only when every read has ended.

WHY not with `--skip-reconcile`: that flag means a run without Kado.
