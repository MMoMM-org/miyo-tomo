# instructions.json + instructions.md — Tomo Hashi Consumer Contract

> Last reviewed: 2026-12-30 (052: a change that would overwrite or delete text carries what Tomo read there — `expected_line`,
> `expected_value`, `expected_block_sha256`, `expected_body_sha256`, `expected_absent_marker`; `link_to_moc.new_section`; `depends_on` on four more kinds;
> `dropped`, written by Hashi; the wire stays `schema_version` "5"; Tomo Hashi 0.36.0 or later. Every part compared with Hashi 0.36.0 and with Tomo's scripts).
> Prior: 2026-12-23 (051: wire `schema_version` "5" — every `replace_section` carries the required `expected_section_sha256`, emitted by `/review` and `/amend`; Tomo no longer emits a heading anchor whose text occurs more than once in the target; Tomo Hashi 0.35.0 or later).
> Prior: 2026-11-17 (046: wire `schema_version` "4" and the new `replace_between_markers` action, emitted by `/review`; the MD peer's `tomo.sources` per producer, which Hashi's cleanup trashes — `/review` peers now carry it, T6.3).
> Prior: 2026-09-05 (031: `move_asset`'s "Who emits it" updated — the deterministic
> `/inbox` pipeline now emits it via `_build_move_asset_actions`, not only session-composed sets).
> Prior: 2026-05-27 (018: supporting_items accepts string|array|null; related:: aggregation confirmed Tomo-side; add_relationship mode field NOT added — Hashi always replaces; up:: regex handles callout/list prefixes).

**Audience:** Authors and integrators of [Tomo Hashi (友橋)](https://github.com/MMoMM-org/miyo-tomo-hashi)
— the Obsidian community plugin that reads Tomo's Pass-2 instruction set
and executes it inside the vault. This document is the authoritative
consumer specification for both companion artefacts. What it says about Hashi
is what Hashi 0.36.0 does.

**Canonical schema:** [`tomo/schemas/instructions.schema.json`](../tomo/schemas/instructions.schema.json)
— JSON Schema Draft 2020-12, stricter than this prose (it has the final
word on required fields and enum values). Every set Tomo writes meets it.
[`hashi-instructions.schema.json`](../tomo/schemas/hashi-instructions.schema.json)
beside it is Hashi's own file, byte for byte. It has the same rules and also
accepts the versions "3" and "4".

**Producer:** [`scripts/instruction-render.py`](../tomo/scripts/instruction-render.py)
builds the sets of `/inbox`. The `synthesis-conductor` agent runs it in Pass 2,
once per approved document: a suggestions document, merged with its Force Atomic
companion if there is one, a `/moc-propose` proposal or a `/garden-audit`
report. [`scripts/upload-rendered.py`](../tomo/scripts/upload-rendered.py) then
writes the files to the vault inbox, the `.json` via `kado-write
operation="file"`, because `operation="note"` only accepts `.md`.

`/note` (a note written from a vault template) produces instruction sets of the same shape, so Tomo Hashi applies them exactly like those from `/inbox`.
`/review` and `/amend` (a change to an existing note) do too: `/review` with `insert_under_marker`, `replace_section`, `replace_between_markers` and `move_note`, `/amend` with `insert_under_marker` and `replace_section`.
`/connect` gives a note its parent, its related notes, its tags and its entry in a MOC, with `add_relationship`,
`insert_under_marker`, `edit_frontmatter` and `link_to_moc`.
`/inbox` sends `insert_under_marker` as well: for the block of a tag-handler group, and for an `up::` or `related::` line a note does not have yet.

## Two files, one contract

An instruction set is a pair of files with the same name, directly in the inbox folder:

| File | Role | Who reads it |
|---|---|---|
| `<name>_instructions.json` | The actions and their state. Hashi carries out the actions from this file alone. | **Tomo Hashi** |
| `<name>_instructions.md` | The same actions for people, each with a checkbox `- [ ] Applied`. | The **user**, in Obsidian. Hashi ticks the boxes. For its [clean-up](#the-md-peers-tomosources--what-hashis-cleanup-trashes) it reads `tomo.sources`. |

| Set from | `<name>` |
|---|---|
| `/inbox` | `YYYY-MM-DD_HHMM`, local time |
| `/note`, `/amend`, `/connect` | `YYYY-MM-DD_HHMMSS`, local time |
| `/review` | the period and `_review`, for example `2026-W13_review` |

Hashi finds a set by its file name. A run over the whole inbox takes every file
directly in the inbox folder whose name ends in `_instructions.json`, in the
order of the names. A run on one set takes the `.json` that is open or picked,
or the one with the same name beside an open `.md`. Without the `.json` Hashi
applies nothing: it never reads an action from the `.md`.

**Sync contract**: the `.json` holds the state, the `.md` shows it. Hashi plans
a run from `applied` and `dropped` in the `.json` alone. At the end of the run
it writes the new state there. Only then does it tick `- [ ] Applied` in the
`.md`, for each action it completed (action `I##` ↔ heading `### I## — …`). An
action that failed keeps an empty box, and Hashi reports the reason.

A box is no input for Hashi. One that the user ticks or unticks by hand changes
nothing: the next run attempts the action all the same. What Hashi does with an
action that the user carried out by hand:
[An action done by hand](#an-action-done-by-hand).

---

## Top-level structure

```json
{
  "schema_version": "5",
  "type": "tomo-instructions",
  "source_suggestions": "parsed-suggestions.json",
  "generated": "2026-03-09T09:30:00Z",
  "profile": "miyo",
  "tomo_version": "0.12.0",
  "action_count": 7,
  "md_peer": "2026-03-09_0930_instructions",
  "actions": [ ... ],
  "tomo": { ... }
}
```

| Field | Type | Meaning |
|---|---|---|
| `schema_version` | `"5"` (const in the producer schema) | The version of the format. Hashi 0.36.0 and later accept `"3"`, `"4"` and `"5"`; v3 and v4 sets carry none of the first five fields and run unguarded (the fields are listed under [What Tomo read](#what-tomo-read-the-expectation-of-a-change)). A set of another version is refused with a message that names the accepted ones. An older Hashi refuses a set that carries the fields of spec 052 as a whole, so nothing of it is applied. When the number rises, and the one time it did not: [Schema and version evolution](#schema-and-version-evolution). |
| `type` | `"tomo-instructions"` (const) | Tells the set from other JSON files in the inbox. |
| `source_suggestions` | string \| null | Only in sets from `/inbox`. The name of a work file of Tomo, always `parsed-suggestions.json`. It does not name the document the set was built from; `tomo.sources` does. |
| `generated` | ISO-8601 UTC | When the set was built. To compare sets, use this and not the time of the file. Hashi does not read it. |
| `profile` | string \| null | Active PKM profile (miyo / lyt / custom). Hashi shows it in the Instruction Fixer. |
| `tomo_version` | string \| null | Only in sets from `/inbox`. The version of the Tomo instance, `"unknown"` or `null` when it is not known. Hashi does not read it. |
| `action_count` | integer | Only in sets from `/inbox`. The length of `actions[]` when Tomo wrote the set. Hashi does not check it. |
| `md_peer` | string | The name of the readable file without `.md`, the same as that of the `.json`. Hashi does not read this field: it takes the `.md` with the name of the `.json`. If that file is missing, the run goes on without ticks, and the clean-up leaves the set alone. |
| `actions[]` | array | The executable payload. See below. |
| `tomo` | object | Only in sets from `/inbox`. Tomo's own record: the block of the `.md` (`doc_type`, `state`, `run_id`, `updated_at`, `sources`), and what Tomo left out of the set and why. Hashi allows more fields in it and reads none of them. |

---

## Action lifecycle

1. The user applies each action in the vault, by hand or via Tomo Hashi.
2. **What Hashi attempts.** A set that breaks the schema, or another rule for
   whole sets on this page, is refused, and nothing of it is applied. Of a valid
   set Hashi attempts every action that is neither `applied` nor `dropped`, in
   the [execution order](#execution-order). An action that fails or is withheld
   stops only the actions that depend on it.
3. **What Hashi writes into a set.** A run writes `applied`, and a new value for
   an expectation that the set's own changes moved (see [What Tomo
   read](#what-tomo-read-the-expectation-of-a-change)). In the Instruction Fixer
   the user can also write `dropped`, the current text of the note as the new
   expectation, and a corrected field of an action that failed or was skipped,
   for example its anchor or its path. Hashi never adds, removes or reorders
   actions.
4. **`applied`** is the state of an action, and only the one in the `.json`
   counts. Hashi writes `true` when it made the change, and also when the change
   was there already (`skipped-already`). It never writes `false`. It writes all
   flags of a set together at the end of the run, also when the user cancelled
   the run. A run that breaks off, because of an error or because Obsidian was
   closed, writes none. The next run then attempts the same actions again and
   finds the changes in place, except for an `edit_frontmatter`, which it
   refuses (see [below](#an-action-done-by-hand)).
5. A missing `applied` counts as `false`. `/inbox` writes `false` on every
   action; `/note`, `/review`, `/amend` and `/connect` leave the field out.
6. **`dropped: true`** (spec 052) is the other end state. Hashi writes it when
   the user drops a change it refused. The action is never attempted again,
   and what depends on it is withheld in every later run. Tomo never emits it.
   A set with an action that is both applied and dropped is refused as a whole.
7. An action and its entry in the `.md` have the same id. Their positions can
   differ: the `.md` groups the actions. The ids have gaps where Tomo took an
   action out again.

### An action done by hand

Nothing in the `.json` says that the user carried out an action by hand, so the
next run attempts it like every open action and looks at the note. With
`skipped-already` the action is complete: Hashi writes `applied: true`, ticks
the box and runs what depends on it.

| Kind | The user did what the action says | The user did it differently |
|---|---|---|
| `create_moc`, `move_note`, `move_asset` | `skipped-already`. A note keeps the property `tomo`, which Hashi removes only when it moves the note itself. | `failed`: a file moved to another place is missing at both paths, a copied one is at both. |
| `link_to_moc`, `insert_under_marker`, `update_log_entry`, `update_log_link` | `skipped-already` when the lines are the same, character for character, and stand where this kind looks for them | The lines are added again. With `expected_absent_marker` the action is refused. |
| `add_relationship`, `update_tracker`, `replace_section`, `replace_between_markers` | `skipped-already` when the place reads exactly as the action writes it | Refused, because the place no longer holds what Tomo read. A tracker that is a checkbox is set all the same. In a v3 or v4 set these kinds carry no expectation, so the place is overwritten. |
| `edit_note_text`, `resolve_dead_link`, `remove_up_link` | `skipped-already`: the text or the link is gone. If there is a second one, Hashi changes that. | The same |
| `edit_frontmatter` | **Refused.** This kind compares first, and the property no longer holds what Tomo read. | Refused |
| `delete_source` | `skipped-already`: the file is gone | The same, when the file was moved away |
| `skip` | `applied`, as always | — |

For an `edit_frontmatter` that is done, *Drop* closes the action but also
withholds what depends on it. To run what depends on it, write `applied: true`
on that action into the `.json` by hand: Hashi skips the action and treats it as
a success. This works for every kind.

### XDD 012 — Force-Atomic Resolve actions are indistinguishable

Actions that originated from an XDD-012 Force-Atomic resolve subflow
(i.e. the user ticked `Force Atomic Note` on a log entry whose inbox
item had no analyst-proposed atomic section, and Tomo wrote a second
suggestions doc for it) render identically to normal atomic-note
actions in `instructions.json`. There is no `force_atomic` flag, no
`from_resolve` marker, no extra execution rule — just the usual
`move_note`, `link_to_moc` and `delete_source` for the atomic, plus any
approved daily-note actions linking to it. Tomo Hashi needs no
special-case handling.

---

## Companion markdown: `<name>_instructions.md`

The `.md` shows the same actions to the user, who can read them there, carry them
out by hand and keep track with the boxes. Hashi takes nothing from it for a
run. It writes the ticks into the file. Its clean-up takes `tomo.sources` from it
and writes `tomo.state: applied`.

### File shape

`…` stands for entries that are left out here.

```markdown
---
type: tomo-instructions
cssclasses: [miyo-tomo-doc]
tomo:
  doc_type: instructions
  state: pending-apply
  run_id: docs-demo-instructions
  updated_at: '2026-03-09T09:30:00Z'
  sources:
  - path: 100 Inbox/2026-03-09_0930_suggestions.md
generated: 2026-03-09T09:30:00Z
profile: miyo
action_count: 7
---

# Instructions

**By hand:** take the steps from the top to the bottom, and tick the box of each one that is done. A change that is there already is done too. If its place is missing or taken, or the step says to change nothing or to keep the note, leave it undone and its box empty.

## New Files

### I01 — Move note: Feeding ratio for a rye starter
- [ ] Applied
- **Rendered file:** [[2026-03-09_0930_feeding-ratio-for-a-rye-starter]]
- **From:** `100 Inbox/2026-03-09_0930_feeding-ratio-for-a-rye-starter.md`
- **To:** `Notes/Feeding ratio for a rye starter.md`
- **Source (reference):** [[Starter notes]]
- **After moving:** run `Templater: Replace Templates in Active File` via Cmd+P

…

## MOC Links

### I03 — Add link to [[Sourdough (MOC)]] — Feeding ratio for a rye starter
- [ ] Applied
- **Only if step I01 is done.** Otherwise change nothing.
- **Target:** [[Sourdough (MOC)]]
- **Path:** `Maps/Sourdough (MOC).md`
- **Anchor:** `[!blocks] Key Concepts` (callout, placement: after)
- **Open the MOC and find that callout**, then add the line below immediately after it.
- **Add this line:** `- [[Feeding ratio for a rye starter]]`

…
```

### Layout rules

| Rule | Detail |
|---|---|
| Frontmatter | `type: tomo-instructions`, and the block `tomo:` with `doc_type: instructions`, `state: pending-apply` and `sources`. `state` becomes `applied` only in Hashi's clean-up, right before the file is removed. The file has no tags. |
| Sections | The entries stand in groups under `## New Files`, `## Attachments`, `## MOC Links`, `## Daily Updates`, `## Tag-Handler Updates`, `## Source Deletions` and `## Skips`, each only when it is needed. So their order is not that of `actions[]`. Any other `##` heading holds no action; it says what Tomo left out, merged or could not check. |
| Action entries | An entry begins with `### <id> — <what to do>`. The text after the id is for the user. Hashi looks for the line that begins with `### <id>` and a space. A line `### Section …` has no id: it introduces the entries of a new MOC section. |
| Applied checkbox | The first bullet of an entry is `- [ ] Applied`. Hashi takes the first line of the entry that reads `- [ ] Applied` or `- [x] Applied`, spaces around it aside, and ticks it when it is empty. The entry ends at the next line that begins with `###`. |
| Wikilinks | A note in the inbox is named by its stem, `[[<stem>]]`, or by its path when two notes in the file have the same name. The paths of a move stand in full, as code. |
| Warning bullets | An entry may carry a `- ⚠️ **<label>:** …` bullet — e.g. `move_asset` whose destination Pass 1 found occupied and the user chose to send anyway. It is prose for the user, never a parameter. No line before the box may read `- [ ] Applied`, indented or not: Hashi would take it for the box. |

### What NOT to parse out of the `.md`

Tomo Hashi **must not** derive action parameters (source path,
destination path, section name, tracker value, etc.) from the markdown.
Those come from the `.json`. The markdown may be edited by the user —
what Hashi carries out stays pinned to the JSON.
If the markdown is missing or damaged, Hashi runs the set all the same and
leaves out the ticks. It does not write the file anew.

### Cleanup contract — Tomo has no cleanup phase

**Tomo cleans nothing up.** An earlier design gave `/inbox` a cleanup phase that read the
`.md`'s per-action `- [x] Applied` checkboxes and advanced source items `captured` → `active`.
It was never built, and neither the phase nor the `active` state exists: `determine_action`
routes only to `suggest`, `synthesize`, `transcribe`, `fan-resolve` or `idle`, and nothing in
Tomo reads the `[x] Applied` checkboxes at all.

What actually happens after a full apply: the next `/inbox` reports **`idle`**. Tomo set the
document to `approved` when it built the set (a proposal or a report to `accepted`), and a plain
`/inbox` does not read such a document again. `/inbox --pass2` does read approved suggestions
documents, but one that an instruction set in the inbox names under `tomo.sources` counts as
covered, unless its text changed since. The applied set and its source stay in the inbox until
the user deletes them, or until Hashi does: its setting "Clean up after full apply", off by
default, moves both to the trash once the set is finished (see the next section). Removing them
by hand is safe — but it also removes the coverage record, so `/inbox --pass2` would build a set
again from an approved suggestions doc that is still there.

See [tier-3 instruction-set-cleanup](XDD/reference/tier-3/inbox/instruction-set-cleanup.md),
whose "Not implemented" banner (2026-05-27) is the authoritative statement for Tomo, and
[state-tag-lifecycle](XDD/reference/tier-3/inbox/state-tag-lifecycle.md) for the same note about
the `active` transition.

### The MD peer's `tomo.sources` — what Hashi's cleanup trashes

Hashi (not Tomo) has an optional cleanup after a full apply (setting "Clean up after full apply",
`cleanupAfterFullApply`, off by default; Kokoro ADR-018 §4, Hashi #146). What it removes stands in
the `tomo.sources[]` array in the `.md` peer's frontmatter `tomo:` block: it merges
`tomo.state: applied` into the peer, trashes every `sources[].path` (a path already gone only
warns), then the peer, then the `.json`. An empty array means that only the pair goes. Without the
array, or without the peer, the whole set stays. A source outside the inbox is never trashed. When
a file cannot be trashed, the cleanup of this set stops there. "Trash" is what the user chose in
Obsidian under "Deleted files"; that can be for good.

Since Hashi 0.36.0 the cleanup runs when every action is applied, already in place, dropped, or
withheld because of a dropped one, and a source stays when a `delete_source` names it and that
deletion was not applied; every other source is trashed as before. Every entry is `{path}` with an
optional `checksum` (`doc-frontmatter.schema.json`); `sources` follows `updated_at` in the block.
The `checksum` is for Tomo: it shows that the document was edited after the set was built.

| Producer | `sources` of the peer |
|---|---|
| `/inbox` | the document the set was rendered from (`path` + `checksum`): the suggestions document, the proposal or the report. Its `.json` and a Force Atomic companion merged into it are not named, so the cleanup leaves them in the inbox. |
| `/review` | the review document `<inbox>/<period> Review.md`, then — for a new-note delivery — the new note's inbox copy (`<inbox>/<period>.md`, gone after the move). **Never** the week, month or quarter note itself. |
| `/review` withdrawn set (`drop`) | `[]`: the cleanup removes only the set pair; the document stays |
| `/note`, `/amend`, `/connect` | `[]`: the cleanup removes only the set pair |

---

## Execution order

The order of `actions[]` does not matter. Tomo Hashi applies the actions
by kind, in the order below, and within one kind by the number in the id.
Both count: a `depends_on` may name an earlier kind, or the same kind with a
smaller id.

```
 1. create_moc              — new MOC files (must exist before link_to_moc hits them)
 2. move_note               — atomic notes (move + rename); note files only
 3. move_asset              — attachments (images, PDFs, audio); never note files
 4. link_to_moc             — insert content lines at MOC anchors (callout/heading/line)
 5. insert_under_marker     — insert a block at an anchor in an existing note
 6. replace_section         — replace a heading section's body (fingerprint-guarded)
 7. replace_between_markers — replace the lines between two marker lines
 8. edit_note_text          — literal match/replace in a note body
 9. edit_frontmatter        — set or remove a frontmatter property
10. remove_up_link          — remove one link from the up:: line
11. resolve_dead_link       — unlink or repoint a dead wikilink
12. add_relationship        — replace Dataview inline-field lines (up::/related::) in a note
13. update_tracker          — daily note tracker fields
14. update_log_entry        — daily log prose lines
15. update_log_link         — daily log wikilink lines
16. delete_source           — remove leftover inbox items (incl. paired move_note origins)
17. skip                    — informational only, no-op
```

A run over several sets carries out one set after the other, in the order of
their file names. `depends_on` names actions of its own set only.

---

## Common invariants

- **All paths are vault-relative.** No leading slash, no URL encoding.
  (Example: `Atlas/202 Notes/Sapporo — Hauptstadt.md`.) See the
  [Path Shape Contract](#path-shape-contract).
- **Wikilinks** in rendered content use **bare stems**: `[[Sapporo — Hauptstadt]]`
  — no folder prefix, no `.md` extension, Obsidian resolves by name. Two
  exceptions: when the run files two notes under one name, the link names the
  path (`[[Atlas/202 Notes/Dresden|Dresden]]`); when the title holds a character
  that a file name cannot have, the title follows as display text
  (`[[Tea- a primer|Tea: a primer]]`).
- **Unicode** (emoji, umlauts, em-dashes) is preserved as-is in all strings.
  Don't normalise / re-encode filenames on write.
- **IDs** (`I01`, `I02`, …) are stable within a single instruction set but
  not across runs. Don't store them long-term. They can have gaps.
- **`null` vs. missing** — the schema declares `null` where a field is
  defined but intentionally empty. Missing keys are never valid on required
  fields; treat that as a schema violation.
- **`applied` (boolean, optional, default `false`)** — valid on every
  action kind. Hashi writes `true` when the change is made or was there
  already. See [Action lifecycle](#action-lifecycle).
- **`dropped` (`true`, optional)** — valid on every action kind, written by
  Hashi only (spec 052). An action that is not dropped omits the field;
  `false` is a schema violation. Never together with `applied: true`.
- **`depends_on` (string[])** — action ids this action must not outlive. Hashi
  runs it only when **every** id is applied or already in place. Required on
  `delete_source`; optional on `link_to_moc`, `add_relationship`,
  `insert_under_marker` and `edit_frontmatter` (spec 052), where Tomo names
  the `create_moc` and `move_note` whose note the change writes into or
  links to. So a note that could not be filed gets no entry in a MOC. Each id must
  name an action that runs earlier (kind order, then id); a set that names a
  later one is refused as a whole. An id that no action of the set has is never
  met, so the action is withheld. One dependency Hashi finds by itself: a
  `link_to_moc` or `add_relationship` waits for the `create_moc` whose
  `destination` it writes into.
- **Unknown fields refuse the set.** Every kind is `additionalProperties:
  false`: Hashi applies nothing of a set that holds a field it does not know.

---

## What Tomo read: the expectation of a change

A change that overwrites or deletes text says what Tomo read at that place
(spec 052). Hashi compares it with the note in the same step as the write.

| Kind | Field | At `schema_version` "5" | Compared with |
|---|---|---|---|
| `add_relationship` | `expected_line` | required | the marker line |
| `update_tracker` | `expected_value` | required, unless `syntax` is `checkbox` | the tracker's value |
| `replace_section` | `expected_section_sha256` | required | the section body |
| `replace_between_markers` | `expected_block_sha256` | required | the lines between the markers |
| `delete_source` | `expected_body_sha256` | required when `source_path` ends in `.md`, in any case | the note body |
| `insert_under_marker` | `expected_absent_marker` | optional | no line for this marker in the note |
| `edit_frontmatter` | `expected` or `expected_absent` | exactly one, in every version | the property |

- **Order:** find the place; already as wanted → `skipped-already`; compare;
  write. Applying a set twice is therefore never a refusal. The one exception
  is `edit_frontmatter`, which compares first; there `applied: true` keeps an
  action from running twice.
- **A difference refuses this one action:** it is `failed`, nothing is written,
  and everything that does not depend on it still runs. The reason names kind,
  field and note, never a value.
- **The user decides** in Hashi's Instruction Fixer. *Apply anyway* stores the
  text just shown as the new expectation and runs the action; *Drop* writes
  `dropped: true`. `expected_absent_marker` and `edit_frontmatter` offer only
  *Drop*.
- **The set's own changes are no conflict.** When an earlier action of the set
  changed the place, Hashi replaces the expectation with what stands there
  afterwards. It does so for the first five fields only, and after a move only
  when nothing but link targets differs. A set read back can thus hold other
  values than Tomo wrote.
- **When Tomo cannot know the value** it leaves the change out and says so in
  the `.md` peer. It never sends a guess, and never the action without its
  field.
- v3 and v4 sets carry none of the first five fields and run unguarded.

---

## Format conventions per syntax / position mode

> *Tomo emits canonical action payloads. Where the action references an
> existing field, line, or section in a vault file, the canonical
> Dataview/Markdown convention applies — fields are matched by **token
> only** (no leading bullet, no leading `>`), positions are line-anchored,
> wikilinks are double-bracket. Where the action inserts new content, the
> emitted format follows the rules below. Hashi must not invent format
> conventions; if a convention is not documented here, treat it as a
> Tomo-side oversight and file a handoff.*

This section is the explicit line-shape contract for the action kinds
whose `syntax` / `position` enums imply a specific vault-side format
(`update_tracker`, `update_log_entry`, `update_log_link`). The action-kind
sections below give field semantics; this section gives matchable shapes.

### `update_tracker.syntax`

Tomo always emits double-colon Dataview tokens (`field:: value`).
Single-colon (`field: value`) is **not** a Tomo-supported syntax — Hashi
must not match it.

Tomo (when it reads the current value) and Hashi (when it writes) find a
tracker by the same rules, pinned by shared test vectors
(`tests/fixtures/052-guard-vectors/trackers.json`). Hashi only sets an existing
tracker; it never adds one. A field that is not found is `failed`.

| Value | Where it is searched | What counts as the tracker | What Hashi writes |
|---|---|---|---|
| `inline_field` | The **whole note**, frontmatter and code blocks included. `section` is not used. | `<field>::` on a line of its own, `[<field>:: <value>]` or `(<field>:: <value>)`, see below | Only the value; the form around it stays. |
| `callout_body` | The section named by `section`; when that is null, the section named like the field. | The first line that starts with exactly `> <field>::` | `> <field>:: <value>` |
| `checkbox` | The **whole note**. `section` is not used. | A line that is exactly `- [x] <field>` or `- [ ] <field>`; when both exist, the ticked one wins | Ticking changes the first unticked line, unticking every ticked one. |

The field name is matched literally and case-sensitively, spaces included
(`For Me::`). A space after the colons is optional. The value is trimmed.

**`inline_field`: three forms.** The first match of the highest form wins,
wherever it stands in the note:

1. **A line of its own:** optional indent, optional `- ` or `* `, optional
   `> `, in this order, then `<field>::`. The value is the rest of the line.
2. **In brackets:** `[<field>:: <value>]` anywhere in a line.
3. **In parentheses:** `(<field>:: <value>)` anywhere in a line.

So a line of its own further down beats a bracketed field above it. Of two
matches of the same form the first is read and written, the other stays.

For the field `Sport` these match:

```
Sport:: true
- Sport:: true
> Sport:: true
- > Sport:: true
Heute Workout gemacht. [Sport:: true]
Bewegt heute. (Sport:: true)
```

These do not:

```
> - Sport:: true            ← callout prefix before the bullet
>> Sport:: true             ← nested callout
+ Sport:: true              ← another bullet
- [ ] Sport:: true          ← task box before the field
Sport: true                 ← single colon
sport:: true                ← other case
SportLevel:: true           ← longer name
Sport ::true                ← space before the colons
```

**`callout_body`: the section.** `section` names a heading (exact text without
`#`, any level) or, when no heading has it, a callout by its title, ignoring
case. `[!type] Title` names only a callout. A fold sign belongs to the title:
the callout `> [!note]- Habit` has the title `- Habit`, so `Habit` does not name
it. A heading's section ends at the next heading of the same or a higher level,
a callout's at the first line without `>`. A section that is not found is
`failed`.

**What `expected_value` refers to:** the value of exactly the tracker these
rules find. For `inline_field` that is the first match in the whole note, so a
tracker of the same name elsewhere in the note can be the one compared and
written, whatever `section` says.

**Idempotency:** re-applying with the same value is a no-op. A different
value is overwritten in place only while the tracker still holds
`expected_value`; a value the user entered since is kept and the action is
refused (spec 052). A `checkbox` carries no expectation and is set as asked.

### `update_log_entry` — `content` + `position`

`update_log_entry.content` is emitted as **bare prose** (no leading
bullet, no leading time prefix). Hashi composes the inserted line per the
`position` rule:

| `position`           | Inserted line                                    | Insertion point |
|----------------------|--------------------------------------------------|-----------------|
| `after_last_line`    | `- <content>`                                    | At the bottom of the named section, before the next heading of the same or a higher level. Trigger-phrase positioning — content is verbatim prose. |
| `before_first_line`  | `- <content>`                                    | At the top of the named section, immediately after the heading line. Trigger-phrase positioning — content is verbatim prose. |
| `at_time`            | `- <time>: <content>` (e.g. `- 14:30: Geistesblitz: ...`) | Sorted insertion: scan the section for existing `- HH:MM: ` lines, insert after the last one whose time is not later than `<time>`, or at the top of the section when all are later. Falls back to `after_last_line` if no comparable lines exist. |

**Canonical line shape**: `- HH:MM: <content>`. Hashi writes it for every
profile, see [Profile-driven format](#profile-driven-format-post-mvp).

**Idempotency:** exact-content deduplication. If the section already
contains the formatted line on its own line, skip.

### `update_log_link` — `target_stem` + `position`

Hashi composes the inserted line from `target_stem` and `position`:

| `position`           | Inserted line                                  | Insertion point |
|----------------------|------------------------------------------------|-----------------|
| `after_last_line`    | `- [[<target_stem>]]`                          | Bottom of the named section. |
| `before_first_line`  | `- [[<target_stem>]]`                          | Top of the named section, after the heading. |
| `at_time`            | `- <time>: [[<target_stem>]]` (e.g. `- 14:30: [[Asahikawa — ...]]`) | Sorted insertion alongside `update_log_entry` lines using the same `- HH:MM: ` shape (see above). |

`update_log_entry` and `update_log_link` lines coexist in the same Daily
Log section — they MUST share a single time-prefix shape, otherwise the
section becomes visually and chronologically inconsistent. The contract
above aligns them (`- HH:MM: <payload>`).

**Idempotency:** exact-line deduplication. If the section already
contains `<line_to_insert>` byte-equal on its own line, skip.

**The section** of both kinds is found like that of a `callout_body` tracker:
a heading with exactly this text, at any level, else a callout with this
title. `heading_level` is not used to find it. Hashi never creates the section
or the daily note: when one of them is missing, the action is `failed`.

### Profile-driven format (post-MVP)

The `at_time` line shape `- HH:MM: ` comes from the **miyo** profile. This
contract and Hashi use it for every profile. A shape per profile is planned:
a field `daily_log.entry_time_format` in the `daily_log` shared-context block,
a template string with `<time>` and `<content>`. See backlog F-39.

### General convention statement

- **Token-anchored matching for existing fields.** `update_tracker` and
  any future "find-and-update" action match the named token by the rules
  above. Bullet/indent variants on the matched line are preserved on
  overwrite.
- **Line-anchored insertion for new content.** `update_log_entry` /
  `update_log_link` insert a complete line (`- ...` bullet form) at the
  position derived from `position` + `time`. Surrounding whitespace
  inside the section is left alone.
- **No format inference.** Hashi must not guess the line shape from
  surrounding entries. If the rules above are silent on a case, treat
  the action as a Tomo-side oversight and file a handoff.

---

## Path Shape Contract

Every path-typed field on every action kind conforms to a single canonical
shape. Hashi looks up a path in the vault exactly as it stands in the set. It
does not normalise the path, and it has no error of its own for another shape:
such a path names no file. Most kinds then fail as if the note were missing. A
`delete_source` ends as `skipped-already`, and the file stays. So only Tomo
checks the shape, see [Renderer-side enforcement](#renderer-side-enforcement).

### The five rules

Every emitted path string is:

1. **Vault-relative** — no leading `/`, no `~`, no drive letter (`C:/...`).
2. **Absolute within the vault** — no `..` segments, no `./` prefix, no
   relative-to-something resolution required by the consumer.
3. **Plugin-alias free** — no `{{daily}}`, no Templater `<% ... %>` blocks,
   no `[[wikilink]]` shorthand. Wikilinks live only in fields that hold text for
   a note, such as `line_to_add`, `line` and `content`.
4. **Forward-slash separated** — no backslashes (Tomo runs in a Linux
   container so this is automatic; the rule is stated for completeness).
5. **Control-char free** — no `\n`, `\r`, `\x00`, or other characters in the
   ranges `\x00-\x1f` / `\x7f`.

### Path field inventory

The complete list of path-typed fields, by action kind. A required field is a
non-empty string. A nullable field may be `null`, and an optional field may be
absent. Every value conforms to the contract.

| Action kind | Field | Required? | Notes |
|---|---|---|---|
| `create_moc` | `source` | Required | Vault path of the rendered MOC currently in the inbox. |
| `create_moc` | `destination` | Required | Vault path of the final MOC location (under `Atlas/200 Maps/` by convention). |
| `move_note` | `source` | Required | Vault path of the rendered atomic note in the inbox. |
| `move_note` | `destination` | Required | Vault path of the final atomic-note location (under `Atlas/202 Notes/` by convention). |
| `move_note` | `source_inbox_item` | Optional, nullable | Path of the original inbox item this note was derived from — informational. Cleanup is via `delete_source`, not this field. |
| `move_asset` | `source` | Required | Vault path of the attachment in the inbox. |
| `move_asset` | `destination` | Required | Vault path of its final location, in the configured attachment folder unless the user chose another one. |
| `link_to_moc` | `target_moc_path` | Optional, nullable | Vault path of the MOC. For a MOC the same set creates it is the `destination` of its `create_moc`. The schema allows `null`, but Tomo never sends it, see [`link_to_moc`](#link_to_moc--insert-a-content-line-at-a-moc-anchor). |
| `insert_under_marker` | `target_path` | Required | Vault path of the note to change. |
| `replace_section` | `target_path` | Required | Same as above. |
| `replace_between_markers` | `target_path` | Required | Same as above. |
| `edit_note_text` | `path` | Required | Same as above. |
| `edit_frontmatter` | `path` | Required | Same as above. It must end in `.md`. |
| `remove_up_link` | `path` | Required | Same as above. |
| `resolve_dead_link` | `path` | Required | Same as above. |
| `add_relationship` | `target_moc_path` | Required | Vault path of the note that holds the line, a MOC or not. No `target_moc` fallback — Tomo must resolve before emission. |
| `update_tracker` | `daily_note_path` | Required | Vault path of the daily note. Tomo resolves the date-to-path mapping; Hashi receives the resolved value. |
| `update_log_entry` | `daily_note_path` | Required | Same as above. |
| `update_log_link` | `daily_note_path` | Required | Same as above. |
| `delete_source` | `source_path` | Required | Vault path of the file to delete. |
| `skip` | `source_path` | Required, nullable | Vault path of the inbox item the user chose to skip. |

`link_to_moc.target_moc`, `update_log_link.target_stem`, and the various
`*_stem` traceability fields are **stems** (no folders, no `.md`), not
paths — Obsidian resolves them by name. They are not subject to the path
contract.

### What stays out of path fields

- **No wikilink syntax.** `[[Some Note]]` belongs in `line_to_add`, `line`,
  `content` or `replace` — never in a path field.
- **No Templater syntax.** `<% tp.file.title %>` is rendered into the body
  of an atomic note's content, never into a destination path.
- **No Daily Notes plugin aliases.** `daily_note_path` is the path of the one
  daily note, `{{daily}}` and date formats already resolved. Hashi has no
  resolver for these.

### Renderer-side enforcement

`scripts/instruction-render.py` runs `_validate_action_paths` over the full
action list before it writes the set. A violation ends the run with exit code 2
and without a set. One line per field on stderr names the action ID, the kind,
the field, the value and the broken rule. The function knows all five rules, but
not a wikilink in a path.

The check covers every path field above except those of `edit_note_text`,
`remove_up_link`, `resolve_dead_link`, `replace_section` and
`replace_between_markers`. It runs for the sets of `/inbox` only.

### Filename character handling — Obsidian-forbidden characters

Obsidian rejects filenames containing any of `\ / : * ? " < > |` or null
bytes. External recorders (iOS Voice Memos, desktop audio capture, etc.)
routinely bypass this constraint and drop files into the inbox with names
like `memo 2026-04-20 11:48:29.m4a`. The vault FS tolerates such names on
read, but `kado-write` (Tomo's only vault-write surface) rejects them
with `INTERNAL_ERROR`.

Tomo's contract:

1. **Path fields reflect what is on disk.** When a forbidden-char file
   already exists in the inbox, Tomo emits its real, on-disk path —
   colons and all. Hashi must use that path verbatim to locate the file
   (read, list, trash); it is the only reference that resolves.
2. **Names Tomo gives are safe.** A transcript, and the `destination` of a
   rendered note or MOC, get their name from `sanitize_stem`
   (`tomo/scripts/lib/obsidian_filename.py`), so it never carries forbidden
   chars. The copy that waits in the inbox has a safe name too, but another
   one: take it from `source`, never from the title.
3. **An attachment keeps its name.** The `destination` of a `move_asset` ends in
   the file name of its `source`, unless the user gave it another one. When that
   name holds a forbidden char, Hashi fails the move.

Result: a media + transcript pair derived from a recorder-named audio
file legitimately has **mismatched stems**:

| File | Stem | Why |
|---|---|---|
| `100 Inbox/memo 2026-04-20 11:48:29.m4a` | `memo 2026-04-20 11:48:29` | Original on-disk filename — recorder bypassed Obsidian's sanitiser. |
| `100 Inbox/memo 2026-04-20 11-48-29.md` | `memo 2026-04-20 11-48-29` | Tomo wrote this via `kado-write`, which required sanitisation. |

This is **not a bug** — it is the intended state given an external
recorder upstream. Hashi must not infer one filename from the other:
treat each path verbatim as it appears in the action.

#### Sanitisation rule (informational — Tomo applies it; Hashi does not need to)

`sanitize_stem` is **idempotent** and maps the forbidden set to a single
replacement character:

| Forbidden character | Replacement |
|---|---|
| `\` `/` `:` `*` `?` `"` `<` `>` `\|` | `-` |
| `\x00` (NUL) | `-` |

The mapping is documented here so consumers can understand Tomo's
sanitised filenames at a glance, **not** so consumers can re-derive an
original from a sanitised name (the transform is lossy — `Foo:Bar` and
`Foo-Bar` both map to `Foo-Bar`). Inverse resolution is impossible by
design; if a consumer needs the original on-disk name it must read it
from the action's path field, never reconstruct it.

When forbidden-char filenames at scale become a real ergonomic problem,
the right fix is upstream — sanitise at inbox-arrival time so the vault
never sees forbidden chars in the first place — rather than a downstream
rename action in the instruction set. This is intentionally out of scope;
revisit when the case load justifies it.

---

## Action kinds

Every action has an `id` (`"I01"` …) and an `action` discriminator. Below: one
section per kind with fields, execution semantics, and idempotency.

### `create_moc` — create a new Map of Content

```json
{
  "id": "I01",
  "action": "create_moc",
  "source": "100 Inbox/2026-04-21_1113_brettspiele-moc.md",
  "destination": "Atlas/200 Maps/Brettspiele (MOC).md",
  "title": "Brettspiele (MOC)",
  "rendered_file": "2026-04-21_1113_brettspiele-moc.md",
  "parent_moc": "2700 - Art & Recreation",
  "template": "t_moc_tomo.md",
  "tags": ["type/others/moc", "topic/recreation/board-games"],
  "supporting_items": "S02, S06, S12"
}
```

| Field | Type | Notes |
|---|---|---|
| `source` | string | Current full path of the rendered MOC file in the inbox. This is the file to move. |
| `destination` | string | Target full path including filename (`.md`). Usually under `Atlas/200 Maps/`. |
| `title` | string | The MOC name. The stem of `destination` is this name, with `-` for every character a file name cannot have. |
| `rendered_file` | string | Basename of `source` — redundant, for display. |
| `parent_moc` | string \| null | Up-link parent MOC. Emitted separately as a `link_to_moc` action; this field is metadata only. |
| `template` | string \| null | The template the MOC was rendered from, by its name or its path — traceability. |
| `tags` | string[] | Tags the rendered MOC already has. |
| `supporting_items` | string \| array \| null | Supporting items that justify the new MOC. String (comma-separated SNN IDs from suggestion-parser, e.g. `"S02, S06, S12"`) or array (note stems from moc-proposal-parser, e.g. `["Thought Collisions", "Map of Content"]`). Human context — `link_to_moc` actions are the executable signal. |

**Execution algorithm:**

1. Fail when the file name of `destination` holds a character Obsidian
   rejects.
2. Check `source` and `destination`, see idempotency below. If both are
   missing, fail: the upload in Pass 2 may not have completed.
3. Create the folder of `destination` when it is missing, then rename
   `source` → `destination` through Obsidian, so links follow.
4. Remove Tomo's `tomo:` block from the frontmatter.

**Idempotency:**

- If `destination` already exists and `source` does not: action was applied
  previously. Skip.
- If both `source` and `destination` exist: `failed`; nothing is overwritten,
  and the `link_to_moc` and `add_relationship` actions for this MOC are
  withheld.

---

### `move_note` — move + rename a rendered atomic note

> **Note files only (Hashi ≥ 0.20.1).** `source` **and** `destination` must both end in `.md`,
> `.canvas` or `.base` — the three extensions Obsidian treats as documents. Anything else returns
> `failed`, naming the offending path(s) and the allowed set. Attachments (images, PDFs, audio) use
> the separate **[`move_asset`](#move_asset--move--rename-an-attachment)** kind.
>
> The **renderer** cannot trip this guard: `move_note.destination` is built by `_dest_join`
> (`lib/vault_paths.py`), which hardcodes `.md`, and `source` is always a Tomo-rendered
> note. Session-composed instruction sets can — route by extension there, notes to `move_note` and
> everything else to `move_asset`. Before 0.20.1 an attachment *was*
> accepted, and `vault.process` round-tripped the bytes through a UTF-8 string, persisting `U+FFFD`
> for every invalid sequence: a silently destroyed binary reported as `applied`. Hashi now rejects
> instead of repairing. Frontmatter stripping is also `.md`-only now — a `.base` is YAML and
> legitimately opens with `---`, which is exactly what the strip keys on.

```json
{
  "id": "I02",
  "action": "move_note",
  "source": "100 Inbox/2026-04-21_1113_asahikawa-zweitgroesste-stadt-hokkaidos.md",
  "destination": "Atlas/202 Notes/Asahikawa — zweitgrößte Stadt Hokkaidos.md",
  "title": "Asahikawa — zweitgrößte Stadt Hokkaidos",
  "rendered_file": "2026-04-21_1113_asahikawa-zweitgroesste-stadt-hokkaidos.md",
  "source_inbox_item": "100 Inbox/Asahikawa.md",
  "parent_mocs": ["Japan (MOC)"],
  "tags": ["topic/japan/city", "topic/japan/hokkaido"]
}
```

| Field | Type | Notes |
|---|---|---|
| `source` | string | Current full path of the rendered atomic note in the inbox (what gets moved). |
| `destination` | string | Target full path including filename (`.md`). Usually under `Atlas/202 Notes/`. |
| `title` | string | Final note title. As for `create_moc`, the stem of `destination` can differ from it. |
| `rendered_file` | string | Basename of `source`. |
| `source_inbox_item` | string \| null | Path of the original inbox item this note was derived from. **Cleanup is handled by the separate `delete_source` action** — do NOT delete this file as a side-effect of `move_note`. By default the renderer emits a paired `delete_source` for this source (see § `delete_source`); the user opts out via the suggestions doc's "Keep source files" checkbox. |
| `parent_mocs` | string[] | MOCs this note up-links to. Each is emitted as a separate `link_to_moc` action; these are metadata for display. |
| `tags` | string[] | Tags the rendered note already has, not something to apply. |

**Execution algorithm:**

1. Fail when `source` or `destination` is not a note file, or when the file
   name of `destination` holds a character Obsidian rejects.
2. Then as for `create_moc`; the `tomo:` block is removed from `.md` files only.

**Idempotency:** same as `create_moc`.

**Templater coexistence:** rendered atomic notes may contain `<% ... %>`
Templater blocks that haven't yet resolved. Tomo's convention is that the
user (or Tomo Hashi) runs Obsidian's *Templater: Replace Templates in Active
File* after moving. If Tomo Hashi automates this, do it AFTER the move so
`tp.file.folder` etc. resolve to the correct location.

---

### `move_asset` — move + rename an attachment

Shipped in Hashi **0.20.1** (PR #120). The attachment counterpart to `move_note`: same move, no
content touched.

```json
{
  "id": "I15",
  "action": "move_asset",
  "source": "100 Inbox/Images/dresden-sehenswuerdigkeiten-karte.jpg",
  "destination": "Atlas/290 Assets/295 Attachments/dresden-sehenswuerdigkeiten-karte.jpg",
  "applied": false
}
```

| Field | Type | Notes |
|---|---|---|
| `source` | string | Vault-relative path of the attachment. **Must not** be `.md`/`.canvas`/`.base`. |
| `destination` | string | Vault-relative target path including the filename. Parent folder is created if missing. **Must not** be a note file. |

`additionalProperties: false`. The field set is deliberately small — `title`, `parent_mocs`, `tags`
and `source_inbox_item` are **not** carried, because none of them mean anything for a binary and
Hashi never reads `source_inbox_item` on any kind. Emitting one is rejected rather than silently
dropped.

**Execution:** runs through `fileManager.renameFile`, so embeds (`![[foto.png]]`) and links follow
the file automatically. It never calls `vault.process` — the bytes are never read, which is the
whole reason this is a separate kind from `move_note`.

**Idempotency:** identical matrix to `move_note` — `src✓dst✗` → applied; `src✗dst✓` →
`skipped-already`; both present → `failed` (inconsistent state); neither → `failed` (source
missing). Same illegal-filename-character rejection. Hashi validates and rejects, never repairs.

**Who emits it.** The deterministic `/inbox` pipeline now emits this directly:
`_build_move_asset_actions` (spec 031) reads each manifest entry's `attachments[]` — resolved
inbox-embedded attachment paths, detected and resolved upstream in `inbox-triage.py` — and emits one
`move_asset` per unique resolved path across the whole run, deduplicated globally. `move_asset` also
comes from **session-composed instruction sets**, e.g. a cross-vault import that relocates a folder
of notes together with their images. When composing one by hand, route by extension: notes →
`move_note`, everything else → `move_asset`. A move leaves nothing behind at `source`, so it needs no
`delete_source`.

---

### `link_to_moc` — insert a content line at a MOC anchor

```json
{
  "id": "I10",
  "action": "link_to_moc",
  "target_moc": "Japan (MOC)",
  "target_moc_path": "Atlas/200 Maps/Japan (MOC).md",
  "anchor": {
    "type": "callout",
    "value": "[!blocks] Key Concepts"
  },
  "placement": "inside",
  "line_to_add": "- [[Asahikawa — zweitgrößte Stadt Hokkaidos]]",
  "source_note_title": "Asahikawa — zweitgrößte Stadt Hokkaidos",
  "depends_on": ["I02"]
}
```

An entry that belongs under a heading of its own names it in `new_section`:

```json
{
  "id": "I09",
  "action": "link_to_moc",
  "target_moc": "Japan (MOC)",
  "target_moc_path": "Atlas/200 Maps/Japan (MOC).md",
  "anchor": {
    "type": "callout",
    "value": "[!calendar] Recently changed"
  },
  "placement": "before",
  "line_to_add": "- [[Sapporo — Hauptstadt]]",
  "source_note_title": "Sapporo — Hauptstadt",
  "new_section": "Hokkaido",
  "depends_on": ["I03"]
}
```

| Field | Type | Notes |
|---|---|---|
| `target_moc` | string | MOC stem (no path, no `.md`), for display. |
| `target_moc_path` | string \| null | Resolved vault-relative full path. See "Resolution rules" below. |
| `anchor` | object | `{type: "callout"\|"heading"\|"line"\|"block", value: string\|null}` — where in the MOC to find the insertion point. See "Anchor types" below. |
| `placement` | string | `"inside"`, `"after"`, or `"before"` — where to write relative to the anchor. See "Placement modes". |
| `line_to_add` | string | Pre-formatted content to insert (bullet style, link form, etc. all decided Tomo-side). May be **multi-line** (embedded `\n`). A new heading does not belong here: that is `new_section`. Hashi writes it verbatim for `after`/`before`; for `inside` on a callout anchor it prepends `> ` to **each** line. |
| `source_note_title` | string \| null | Informational — which note's link this represents. |
| `new_section` | string, optional | Text of the heading, without `#`, the entry belongs under (spec 052). See below. |
| `depends_on` | string[], optional | The `move_note` or `create_moc` this entry needs. See [Common invariants](#common-invariants). |

**`new_section`.** Tomo sends one `link_to_moc` per note and MOC. When the MOC has a
heading with this text, at any level, compared trimmed and in lower case, the
first match wins: the entry goes after the last list item directly below it,
or directly under the heading when there is no list, and `anchor` and
`placement` are not used. Without such a heading Hashi writes
`## <new_section>`, a blank line, the entry and a blank line at `anchor` and
`placement`. The next entry with the same `new_section` finds that heading, so
entries share it, and a heading is never written without an entry. Tomo sends
`before` or `after` here, never `inside`: a callout cannot hold the new
heading, and Hashi reports such an entry as failed. "Already there" is checked only
within that section.

**Anchor types** (post-2026-04-30 contract — replaces the old
`section_name` string field):

| Type | `value` shape | Match behaviour |
|---|---|---|
| `callout` | callout opening line content (e.g. `[!blocks] Key Concepts`) | Match the first callout with this type and title, ignoring case. A fold sign (`-`, `+`) belongs to the title, so `value` carries it as it stands in the note. |
| `heading` | heading text without leading `#` (e.g. `Sources`) | Match the first heading with exactly this text, at any level. |
| `line` | literal line content | Match the first line of the whole file that contains `value`. |
| `block` | several lines joined by `\n` | Match the first run of whole lines that equal them, spaces at their ends ignored. Tomo names the end of a MOC so (its last lines), with `after`. |

`anchor.value` is `null` at emission time when the renderer cannot
resolve a concrete value yet. The Pass-2 resolver populates it via Kado
read, for all entries of the set into one MOC together (spec 052 T3.5):
an entry without `new_section` goes below the highest-priority editable
callout, else below a content **heading** (`anchor.type` becomes
`heading`), else before the footer callout, else to the end of the MOC
(`line`, or `block` when one line does not name it). An entry with
`new_section` goes before the footer callout, to the end of the MOC, or
before a heading of level one or two. Every place is one that Hashi finds
and Obsidian shows, also after the earlier actions of the set. When no
place is safe, `value` stays `null` and Hashi reports that entry as failed.
An anchor that arrives with a value is not touched.

**Placement modes:**

- **`inside`** — append `line_to_add` as the **last line of the matched
  anchor's content range**. Valid only when `anchor.type == "callout"`
  (on another anchor type the action fails). Hashi prepends
  `> ` to `line_to_add` before writing so the line lands in the callout
  body.
- **`after`** — insert `line_to_add` immediately **after the matched
  anchor's terminal line** (for callouts: after the closing `>` line; for
  headings: after the heading line; for lines: after the matched line).
  Verbatim, no `> ` prefix.
- **`before`** — insert `line_to_add` immediately **before the matched
  anchor's first line**, verbatim, no `> ` prefix. Used to put an entry, or
  the new heading of `new_section`, ahead of a footer callout: the anchor is
  the first footer-marker callout (`[!video]` / `[!calendar]` / …). Valid for
  any anchor type.

**Placement Tomo sends:** `inside` when the suggestions document puts the entry
inside a callout; `before` at a footer callout, and for a new section also at a
heading; `after` everywhere else.

Hashi treats `placement` as REQUIRED — every emitted action declares it
explicitly. The renderer never elides it.

**Resolution rules for `target_moc_path`:**

- Non-null: use it directly.
- Null: Hashi looks for a file at exactly `target_moc`. A bare stem is no
  path, so the action is `failed` with "MOC target missing". The schema allows
  null, but Tomo never sends it. For a MOC the same set creates, the path is
  the `destination` of its `create_moc`. An entry whose MOC was not found, or
  could not be looked up, is left out of the set, and the `.md` names it under
  "MOC link not offered".

**Execution algorithm:**

1. Open the target MOC. If it is missing, fail.
2. With `new_section`, look for its heading first, see above. When it is
   found, steps 3 and 4 do not apply.
3. Find `anchor` as in the table of anchor types. Callouts and headings inside
   frontmatter and code blocks do not count. If it is not found or its value
   is null, fail.
4. Insert at `placement`.

**Idempotency:**

- If the lines to write already stand anywhere in the MOC, exactly and one
  after the other, skip. With `placement: "inside"` they are compared with
  their `> ` prefix. With `new_section` only that section counts.
- The same link in a line that reads differently does not count: the entry is
  added.
- `link_to_moc` only adds lines, so it carries no expectation.

**Writing inside callouts:**

```markdown
> [!blocks]- Key Concepts
> - [[previous existing line]]
> - [[Asahikawa — zweitgrößte Stadt Hokkaidos]]     ← line_to_add, prefixed with "> "
```

---

### `add_relationship` — replace a Dataview inline-field line in a note

```json
{
  "id": "I12",
  "action": "add_relationship",
  "target_moc_path": "Atlas/200 Maps/Brettspiele (MOC).md",
  "marker": "up::",
  "line": "up:: [[Hobbies (MOC)]]",
  "expected_line": "up:: [[Old Hobbies (MOC)]]",
  "depends_on": ["I01"]
}
```

| Field | Type | Notes |
|---|---|---|
| `target_moc` | string \| null | Stem of the note, for display. Tomo leaves it out. |
| `target_moc_path` | string | Full vault-relative path of the note that holds the line, a MOC or not. Required, there is no fallback to `target_moc`. |
| `marker` | string | Dataview inline-field marker that locates the line to replace, e.g. `up::` or `related::`. Hashi locates the first line in the whole note that starts with this marker after an optional `> ` callout prefix and an optional bullet. Must not be empty: an empty marker refuses the whole set. |
| `line` | string | Pre-formatted full line content to write, e.g. `up:: [[Hobbies (MOC)]]` or `related:: [[A]], [[B]]`. Hashi replaces the located marker line with this verbatim; its callout prefix and its bullet stay. |
| `expected_line` | string | **Required at `schema_version` "5"** (spec 052). The marker line as Tomo read it: without its callout prefix and bullet, trailing whitespace removed, the marker included. An empty field reads `up::`. If the line differs, the action is `failed` and the line stays as the user left it. |
| `depends_on` | string[], optional | The `move_note` or `create_moc` this line needs, and for an `up::` line that moves the old parent the action that writes it to `related::`. See [Common invariants](#common-invariants). |
| `source_note_title` | string \| null | Informational. |

**Why marker-only locator (no `anchor` object):** the marker IS the
anchor. `up:: [[X]]` lives wherever its marker line lives; there is no
"after the marker" or "before the marker" distinction — there's just
the marker line itself, which Hashi replaces wholesale. Multi-link
aggregation for `related::` (`related:: [[A]], [[B]], [[C]]`) is done
**Tomo-side** before emission. Tomo reads the existing `related::`
line, computes the new combined value, and emits one
`add_relationship` action with the final `line`.

**Why both `marker` and `line` (apparent redundancy):** `marker` is a
locator (Hashi's grep prefix); `line` is the verbatim content to
write. Hashi never parses `line`, Tomo never inspects `marker` after
emission. This keeps Tomo in control of formatting (spacing, comma-sep
style, future markers) and Hashi's writing rule trivially small.

**Execution algorithm:**

1. Open the note at `target_moc_path`. If it is missing, fail.
2. Locate the marker line. If there is none, fail.
3. If the line already reads as `line`, skip.
4. Compare it with `expected_line`. If they differ, fail and write nothing.
5. Replace the line with `line`. A callout prefix and a bullet stay, each
   followed by one space.

**A note without the line.** This kind replaces a line, it never creates one.
When the note Tomo read has no such line, Tomo sends `insert_under_marker`
with `expected_absent_marker` (into the `[!connect]` callout) or
`edit_frontmatter` with `expected_absent` (a parent kept in the properties),
where the configured position makes the place certain. Otherwise it leaves the
change out and names it in the `.md` peer.

**Who emits it.** `/inbox`, when it builds the set of an accepted
`/moc-propose` document (the notes under the MOC) or of an approved
`/garden-audit` report. Tomo sends one action per note and marker, with
everything approved for that line in it. Despite its name, `target_moc_path` is the note that is
changed, a MOC or not.

**Idempotency:** a marker line that already reads as `line` is skipped.

---

### `update_tracker` — set a tracker field on a daily note

```json
{
  "id": "I19",
  "action": "update_tracker",
  "daily_note_path": "Calendar/301 Daily/2026-03-26.md",
  "date": "2026-03-26",
  "field": "Sport",
  "value": "true",
  "expected_value": "",
  "syntax": "inline_field",
  "section": "Tracker",
  "source_stem": "Sport",
  "reason": "Went running"
}
```

| Field | Type | Notes |
|---|---|---|
| `daily_note_path` | string | Full vault-relative path. |
| `date` | `YYYY-MM-DD` | Redundant with the filename; use for display/sanity checks. |
| `field` | string | Tracker field name (e.g. `Sport`, `WaterIntake`). |
| `value` | string \| number \| boolean | The value to set. For `checkbox`, Tomo sends `true` or `false` as a JSON boolean. For the other syntaxes the value is text, `"false"` included. String form is canonical for display; coerce as needed for your storage. |
| `expected_value` | string | **Required at `schema_version` "5" unless `syntax` is `checkbox`** (spec 052). The tracker's value as Tomo read it, trimmed, as text; `""` means that it had none, while `"0"` and `"false"` are values. It is the value of the tracker that [the rules for `syntax`](#update_trackersyntax) find: for `inline_field` the first match in the whole note, for `callout_body` the one in `section`. If the tracker holds something else, the action is `failed` and the value stays. A checkbox has no value to compare and carries none. |
| `syntax` | `inline_field` \| `callout_body` \| `checkbox` | How to write it. See below. |
| `section` | string \| null | Read for `callout_body` only: the section to search; null means the section named like the field. For `inline_field` and `checkbox` it is not used, Hashi searches the whole note. |
| `source_stem` | string \| null | Inbox item the tracker was inferred from — informational. |
| `reason` | string \| null | LLM's classification reason — informational. |

**Syntax semantics** — see
[Format conventions § `update_tracker.syntax`](#update_trackersyntax) for
where each syntax is searched and what counts as the tracker.

**Execution algorithm:**

1. Open `daily_note_path`. If it is missing, fail; the user creates the daily
   note and applies the set again.
2. Find `field`: for `inline_field` and `checkbox` in the whole note, for
   `callout_body` in `section`. If the field, or that section, is missing,
   fail.
3. If the field already holds `value`, skip.
4. Compare the current value with `expected_value` (not for `checkbox`). If
   they differ, fail and write nothing.
5. Write the value.

---

### `update_log_entry` — add a prose line to the daily log

```json
{
  "id": "I20",
  "action": "update_log_entry",
  "daily_note_path": "Calendar/301 Daily/2026-03-26.md",
  "date": "2026-03-26",
  "section": "Daily Log",
  "heading_level": 2,
  "position": "after_last_line",
  "time": null,
  "content": "Viel Sport gemacht.",
  "source_stem": "Sport",
  "reason": "Notable activity"
}
```

| Field | Type | Notes |
|---|---|---|
| `daily_note_path` | string | Full vault-relative path. |
| `date` | `YYYY-MM-DD` | For display/consistency. |
| `section` | string | Heading text (e.g. `Daily Log`) — without leading `#`. Hashi takes the first heading with exactly this text, at any level, else a callout with this title. |
| `heading_level` | integer (1–6) | Depth of the section heading as configured. For display; Hashi does not use it to find the section. |
| `position` | `after_last_line` \| `before_first_line` \| `at_time` | Placement within the section. |
| `time` | `HH:MM` \| null | Required when `position == "at_time"`. |
| `content` | string | **Bare prose** (no bullet, no time prefix). Hashi composes the inserted line — see [Format conventions § `update_log_entry`](#update_log_entry--content--position). |
| `source_stem` | string \| null | Informational. |
| `reason` | string \| null | Informational. |

**Position semantics** and **inserted line shape** — see
[Format conventions § `update_log_entry`](#update_log_entry--content--position).
At-a-glance: `after_last_line` / `before_first_line` insert `- <content>`
verbatim; `at_time` inserts `- HH:MM: <content>` in chronological order
using `time` as the sort key, falling back to `after_last_line` if no
comparable `- HH:MM: ` lines exist.

**Execution algorithm:**

1. Open `daily_note_path`. If it is missing, fail, as for `update_tracker`.
2. Find `section`. If it is missing, fail; Hashi never creates it.
3. If the section already holds the composed line, skip.
4. Insert the composed line according to `position`.

**Idempotency:** exact-line deduplication. If the section already
contains the composed line on its own line, skip.

---

### `update_log_link` — add a wikilink line to the daily log

Same shape as `update_log_entry`, but the payload is a wikilink instead of
prose.

> **Composition note (`content` vs. `target_stem` are both structured).**
> Both action kinds carry **bare payloads** — `update_log_entry.content`
> is bare prose (no bullet, no time prefix); `update_log_link.target_stem`
> is the bare wikilink target. Hashi composes the inserted line at
> execute time per the rules in the
> [Format conventions](#format-conventions-per-syntax--position-mode)
> section above. The two action kinds share `position` / `time` /
> `section` / `heading_level` fields and produce coexisting lines in the
> same Daily Log section, so they share a single time-prefix shape
> (`- HH:MM: <payload>`).

```json
{
  "id": "I21",
  "action": "update_log_link",
  "daily_note_path": "Calendar/301 Daily/2026-03-26.md",
  "date": "2026-03-26",
  "section": "Daily Log",
  "heading_level": 2,
  "position": "after_last_line",
  "time": null,
  "target_stem": "Asahikawa — zweitgrößte Stadt Hokkaidos",
  "reason": "Cross-reference to related note"
}
```

| Field | Type | Notes |
|---|---|---|
| `target_stem` | string | Bare note stem to link to (no `.md`, no path). |

The line Tomo Hashi writes is `- [[<target_stem>]]` (default) or
`- HH:MM: [[<target_stem>]]` (when `position == "at_time"`) — see the
[Format conventions](#format-conventions-per-syntax--position-mode)
section for the canonical line shapes. All other fields mirror
`update_log_entry` — same execution, same idempotency rules, also when the
daily note or the section is missing: the action fails.

---

### `delete_source` — remove a source file from the inbox

```json
{
  "id": "I22",
  "action": "delete_source",
  "source_path": "100 Inbox/Sport.md",
  "reason": "Content fully captured in daily note.",
  "depends_on": ["I14"],
  "expected_body_sha256": "b9bdafdbc209eb322771a0f90eb374e3d87bbffd3d65f77b0fdf04456d6c41ed"
}
```

| Field | Type | Notes |
|---|---|---|
| `source_path` | string | Full vault-relative path of the file to delete. The `.md` peer names the same file by its stem, or by its path when two notes there have one name. |
| `reason` | string | Human-readable justification — surface in the UI when confirming. |
| `depends_on` | string[] | Required. Action ids this delete must not outlive: the delete is withheld unless every id is applied or already in place (AND). It names every action that files content of this source: the origin's `move_note` id(s), **the `move_asset` id of every attachment that origin embeds** (spec 039 F6, [#186](https://github.com/MMoMM-org/miyo-tomo/issues/186); Kokoro ADR-029 §7), the daily actions built from it (`update_tracker`, `update_log_entry`, `update_log_link`), also when the source fed a note as well (spec 052), and the `insert_under_marker` of a tag-handler group. The delete of a recording names the same ids and then the `delete_source` of its transcript, which has the smaller id, so a recording stays with a transcript that is not deleted. A `move_asset` that Tomo withholds or withdraws never receives an id, so no delete names it. A shared attachment couples every embedding origin to its one move. Empty array = user-requested delete with no partner action; absent is invalid. |
| `expected_body_sha256` | string | **Required at `schema_version` "5" when `source_path` ends in `.md`, in any case** (spec 052). The fingerprint of the note body whose content was filed. Another file (a recording, an attachment) carries none. See below. |

**The body fingerprint.** Tomo drops one leading U+FEFF, turns `\r\n` into `\n` and splits on `\n`. It removes the
frontmatter: a first line that is exactly `---`, up to and including the next line that is exactly `---`. It strips
trailing spaces, tabs and `\r` from every line, drops the empty lines at both ends, joins with `\n` and takes the
SHA-256 of the UTF-8 text as 64 lowercase hex characters. Hashi computes the same from the file before it moves it to
the trash. If the two differ, the user changed the note after its content was filed: the action is `failed` and the
note stays. Changed frontmatter alone is no difference. Tomo sends no `delete_source` for a note whose text it cannot
be certain of; it names the note under "Not deleted" (`/inbox`) or says that it stays (`/note`).

**Path-shape rules (Hashi consumes verbatim — no resolution):**

- `source_path` is a vault-relative path that names the file as it exists
  on disk, in the inbox folder or in a subfolder of it. For text sources it ends
  in `<stem>.md`; for media sources (audio, video, images, etc.) in
  `<filename-with-real-extension>` — Tomo does NOT append `.md` to a path whose
  wikilink target already carries a non-`.md` extension. See
  `_ensure_md_extension` in `lib/render_helpers.py`; the full extension
  allowlist is in `lib/file_extensions.py`.
- Note titles MAY contain dots (Obsidian permits `Foo.Bar` as a title);
  the renderer treats a trailing segment as an extension only when it
  is ≤4 chars and matches a known Obsidian-resolvable extension.

**Execution algorithm:**

1. If the file is already gone, skip (previous apply).
2. With `expected_body_sha256`: read the file and compare. If it cannot be
   read, or the body differs, fail; the file stays.
3. Delete it through Obsidian, which follows the user's setting for deleted
   files: system trash, `.trash` folder, or for good.

**Emitted in these cases**, told apart by `reason`:

| Case | `reason` |
|---|---|
| The user ticked "Delete source" on a section that has no approved note, or "Delete" for a note that only feeds the daily note and accepted none of its entries | `User marked source for deletion (no atomic note created).` |
| The content went only into a daily note (tracker, log entry, log link) and no note was approved | `Content fully captured in daily note.` |
| Every approved note of the source is filed by a `move_note`, and no item of it has "Keep source files" ticked | `Origin consumed by <N> atomic.`, for several `atomics`, with ` + daily` before the full stop when daily entries were made from it too |
| The recording of a transcript whose deletion is in the set | `Audio peer of consumed origin.` |
| The source went into an approved tag-handler group without "Keep source files" | `Source consolidated into <target path> by <handler> handler.` |
| `/note` made a note from the source and the user did not keep it | `Replaced by a /note note` |

A note of the source that could not be made holds every delete of it back. So
does "Keep source files", also when it is ticked at a suggestion the user declined.

**Two deletes of one source.** An approved note and a daily entry from one
source give one delete, and `depends_on` names the actions of both. A
tag-handler group adds none to a source that already has a delete: its
`insert_under_marker` joins the `depends_on` there. A ticked "Delete source"
always gives a delete of its own. When the user ticks it on one section and
approves another section or a daily entry of the same source, or ticks it on two
sections, the set holds two `delete_source` with the same `source_path`, the same
`depends_on` and the same fingerprint. Hashi carries out the first. The second
finds the file gone and ends as `skipped-already`. If the user edited the note,
both are refused.

**Default origin-delete contract:** confirmed atomic notes produce
a paired delete unless the user ticks "Keep source files" on that
item in the suggestions doc, or Tomo is not certain of the source's text
(see above). This is a behaviour change from the pre-
2026-04-30 contract where origins remained in the inbox by default — see
the 2026-04-30 walk where 11 origins remained behind because no paired
delete was emitted.

**Peer files are independent actions.** A voice memo leaves two files in the
inbox: the recording (e.g. `Voice….m4a`) and its transcript, a sibling
`Voice….md`. Only the transcript has a section in the suggestions document, so
one decision covers both files. Tomo sends a delete of the recording together
with the delete of a transcript whose approved note is filed, and in no other
case. When the content went only into a daily note, or the user ticked "Delete
source", the recording stays in the inbox. Hashi MUST treat the two files
independently:

- Applying `delete_source` for the recording does NOT imply deleting the
  transcript, and vice versa. Each action stands on its own.
- One link exists, and it is written down: the delete of the recording names
  that of the transcript in `depends_on`, so the recording stays when the
  transcript does.
- Hashi MUST NOT infer deletion of a peer file from a shared stem,
  filename prefix, or any other heuristic. The instruction set is the
  authoritative list of files to act on.

---

### `skip` — informational no-op

```json
{
  "id": "I25",
  "action": "skip",
  "source_path": "100 Inbox/Evergreen Notes.md",
  "reason": "Skipped by user (kept in inbox)."
}
```

| Field | Type | Notes |
|---|---|---|
| `source_path` | string \| null | Path of the source item the user chose to skip. |
| `reason` | string \| null | Human-readable. When another action of the set deletes the same note, it says that instead: `Suggestion declined. The inbox note is deleted all the same, because something else you approved or ticked deletes it.` |

**Execution:** nothing changes in the vault. Hashi reports the action as
`applied` and marks it so, so that the set can be complete.

### `edit_note_text` — literal match/replace in a note body

Introduced by spec 030 (garden-audit, ADR-3) for the fix and the removal of dead
links. No Tomo command sends it today, see the note below.

```json
{
  "id": "I11",
  "action": "edit_note_text",
  "path": "020 Active MOC.md",
  "match": "[[023 Sparks MOC]]",
  "replace": "[[023 Sparks (MOC)]]",
  "occurrence": "all"
}
```

| Field | Type | Notes |
|---|---|---|
| `path` | string | Vault-relative note to edit (`.md`). |
| `match` | string | Exact literal text to locate in the body. |
| `replace` | string | Replacement. Empty string removes the matched text (and the now-empty line when the match covered a whole line). |
| `occurrence` | `"first"` \| `"all"` | Default `"first"`. |

**Execution:** literal string replace in the body, line by line — no regex, no
normalization; a `match` with a line break finds nothing. No match in the note:
`skipped-already`. A match only in the frontmatter: `failed`, because this kind
never edits it. A missing note: `failed`.

> **Note (2026-07-24):** garden-audit no longer emits `edit_note_text` — dead
> links moved to the semantic `resolve_dead_link` (below), broken `up::` removal
> to `remove_up_link`. `edit_note_text` stays in the schema for the shipped Hashi
> surface but has no Tomo emitter.

### `resolve_dead_link` — unlink or repoint a dead wikilink (alias-aware)

Introduced 2026-07-24 (semantic, user decision). Supersedes the literal
`edit_note_text` construction for dead links, which built `match = "[[target]]"`
and **silently no-opped on aliased links** `[[target|display]]` (and could not
keep the display text on unlink). A literal string cannot express this, because
the display text differs from link to link, so Hashi resolves it.

```json
{
  "id": "I11",
  "action": "resolve_dead_link",
  "path": "030 Readwise (Kanban).md",
  "target": "X/600 Ressourcen/691 Readwise/Articles/SM - Passages Saved From iOS",
  "replace": ""
}
```

| Field | Type | Notes |
|---|---|---|
| `path` | string | Vault-relative note whose body is edited (`.md`). |
| `target` | string | Bare dead-link target to find — no `[[ ]]`, no alias. |
| `replace` | string | `""` = unlink; `"[[New]]"` = repoint. |

**Execution:** locate every occurrence of the target wikilink in ALL forms —
bare `[[target]]`, aliased `[[target|display]]`, embed `![[target]]` — and:
- `replace = ""` → **unlink**: drop the `[[ ]]`, keep the DISPLAY text
  (`[[t|Nice]]` → `Nice`, `[[t]]` → `t`).
- `replace = "[[New]]"` → **repoint**, preserving any display
  (`[[t|Nice]]` → `[[New|Nice]]`, `[[t]]` → `[[New]]`).

Replaces every occurrence in the body. The target must fill the whole link: a
link with another path or with a `#heading` is another target. No match in the note:
`skipped-already`. A match only in the frontmatter: `failed`, because this kind
never edits it. A missing note: `failed`.

### `remove_up_link` — remove one link from the up:: line

Introduced 2026-07-23 (link-only removal, user decision — replaces the earlier
whole-line `edit_note_text` construction for broken_up empty=remove, which
silently no-opped on multi-link `up::` lines).

```json
{
  "id": "I12",
  "action": "remove_up_link",
  "path": "022 Placeholders MOC.md",
  "link": "021 Fleeting MOC"
}
```

| Field | Type | Notes |
|---|---|---|
| `path` | string | Vault-relative note whose `up::` line is edited (`.md`). |
| `link` | string | Bare stem of the link to remove — no `[[ ]]`. |

**Execution:** locate the first `up::` line as `add_relationship` does; the
marker is always `up::`. Remove the first `[[link]]` or `[[link|name]]` on it
with one comma beside it (`up:: [[A]], [[X]]` → `up:: [[A]]`); all other text on
the line stays. The `up::` **field is
preserved** — when the removed link was the only one, the line becomes an empty
`up:: ` (`up:: [[X]]` → `up:: `), it is **not** deleted (`up::` is a required
structural field; an emptied `up::` correctly resurfaces the note as unparented
on the next scan). No `up::` line, or the link is not on it: `skipped-already`.
A missing note: `failed`.

### `edit_frontmatter` — set or remove a YAML frontmatter property

Introduced by spec 032 (broken-`up` fixes whose parent is declared in a
frontmatter property rather than the note body — see
[`docs/tomo/scripts/garden-audit-parser.md`](tomo/scripts/garden-audit-parser.md)
for why that routing decision exists). Mirrors Hashi's already-shipped
`edit_frontmatter` `$def` (Hashi 0.22.0; split in 0.23.1) byte-equal; Tomo began emitting it
2026-09-02.

```json
{
  "id": "I13",
  "action": "edit_frontmatter",
  "path": "Atlas/202 Notes/Aristotle and Metaphor - Seeing the similarity between things..md",
  "property": "up",
  "operation": "remove",
  "expected": "Philosophy MOC (kit)"
}
```

| Field | Type | Notes |
|---|---|---|
| `path` | string | Vault-relative note whose frontmatter is edited. **Must** be `.md` — Obsidian's `processFrontMatter` is markdown-only. |
| `property` | string | The YAML key to write or remove, e.g. `up`. Any key; nothing is treated specially. Derived from the parent marker of the vault configuration or of the profile — never hardcoded. |
| `operation` | `"set"` \| `"remove"` | `set` writes `value`, creating the key if absent — this is also how a property is *added*. `remove` deletes the key entirely. |
| `value` | any | The whole new value for `property`. Any JSON value, mapped to YAML scalars/lists/maps. **Required when `operation == "set"`; absent (not merely `null`) when `operation == "remove"`.** Tomo reads the current value and sends the complete replacement — there is no list-item add/delete operation, so a multi-value edit re-sends the whole list. |
| `expected` | any | The value that must currently be at `property`, compared **deep-equal and order-significant**. A literal `null` means the property holds a YAML null, not that it's absent. |
| `expected_absent` | `true` | Expect the property NOT to exist — how an add is expressed. Only `true` is accepted; there is no `expected_absent: false`. |
| `depends_on` | string[], optional | The `move_note` or `create_moc` this change needs (spec 052). See [Common invariants](#common-invariants). |

**`expected` and `expected_absent` are mutually exclusive by JSON Schema**
(`oneOf` on the action definition) — supplying both is a **validation
error**, not something with a defined precedence. Every emitted action
carries exactly one of the two; Hashi never needs to decide which wins
because a payload with both never validates.

**"remove" is usually `operation: "set"`, not `"remove"`.** `operation:
"remove"` deletes the **whole property** and is correct only when the
broken link was its sole content. When the property holds a list
(`up: ["Hobbies (MOC)", "Broken (MOC)"]`) and only `Broken (MOC)` is being
fixed, the emitted action is `operation: "set"` with
`value: ["Hobbies (MOC)"]` — reaching for `operation: "remove"` because the
user said "remove the broken parent" would delete a legitimate sibling
parent MOC along with it. `operation` is the only signal for which case
applies; Hashi must not infer it from context.

**Execution algorithm:**

1. Open `path`, read its frontmatter. If the note is missing or is no `.md`
   file, or its frontmatter cannot be parsed, fail.
2. Compare the current value at `property` against `expected`
   (`expected_absent: true` compares against "key does not exist" instead).
   **On mismatch: fail the action and write nothing** — a vault that
   changed between report generation and apply time is never silently
   clobbered.
3. On match: `set` writes `value` at `property` (creating the key when the
   guard was `expected_absent`), or skips when it holds `value` already;
   `remove` deletes `property`.

**Cost — irreversible on success.** Writing through
`processFrontMatter` re-serialises the whole frontmatter block, so a
successful edit **drops any YAML comments in that note's property block**,
permanently. This is disclosed to the user in the garden-audit report
*before* the Apply checkbox — see `_render_property_edit_disclosure` in
`garden-audit-render.py` — because a post-hoc note would be too late.

### `insert_under_marker` — insert a block at an anchor in an existing note

```json
{
  "id": "I01",
  "action": "insert_under_marker",
  "target_path": "Projects/Garden.md",
  "anchor": {"type": "heading", "value": "Ideas"},
  "placement": "inside",
  "content": "- raised beds\n- a second compost bin"
}
```

| Field | Type | Meaning |
|---|---|---|
| `target_path` | string | The existing note to modify, as a full vault-relative path. Modify-only: Tomo checks that the note exists before emitting. |
| `anchor` | object | The shared `anchor` shape (see `link_to_moc`). `heading`, `callout`, `line` and `block` are valid. |
| `placement` | string | `inside` (heading: at the end of its section, above the next heading of the same or a higher level; callout: as its last lines, each with `> ` in front; not for `line` and `block`), `before` or `after`. |
| `content` | string | The block to insert verbatim; may contain `\n`. |
| `expected_absent_marker` | string, optional | A marker such as `up::` that must have no line anywhere in the note, callout prefix and bullet ignored, frontmatter and code included (spec 052). Tomo sets it when the block adds the first such line. If the user added one meanwhile, the action is `failed` and no second line is written. A block that is already there is checked first and is `skipped-already`. Must not be empty. |
| `depends_on` | string[], optional | The `move_note` or `create_moc` this insert needs (spec 052). See [Common invariants](#common-invariants). |

`insert_under_marker` has **no** fingerprint guard: it adds lines and
removes none, so a section the user edited since Tomo read it loses
nothing.

Outcomes: `applied`; `skipped-already` when the same lines already stand in the
section they would land in; `failed` when the note is missing, the anchor is
null, not found or an ambiguous heading, `inside` is used with a `line` or
`block` anchor, or a line for `expected_absent_marker` exists.

A missing relationship line, added to the callout that holds the others:

```json
{
  "id": "I14",
  "action": "insert_under_marker",
  "target_path": "Atlas/202 Notes/Sapporo — Hauptstadt.md",
  "anchor": {"type": "callout", "value": "[!connect] Your way around"},
  "placement": "inside",
  "content": "up:: [[Japan (MOC)]]",
  "expected_absent_marker": "up::",
  "depends_on": ["I03"]
}
```

### `replace_section` — replace a heading section's body

```json
{
  "id": "I02",
  "action": "replace_section",
  "target_path": "Projects/Garden.md",
  "anchor": {"type": "heading", "value": "Status"},
  "content": "Beds built, soil ordered.",
  "expected_section_sha256": "1d4ce9e47767069603adf58345cb9b06e07939d509cf20547be205f4420f83ba"
}
```

| Field | Type | Meaning |
|---|---|---|
| `target_path` | string | The existing note to modify, as a full vault-relative path. Modify-only. |
| `anchor` | object | Must be `type: "heading"`. The heading line stays; its body is replaced. Any other anchor type fails without writing. |
| `content` | string | The new section body; may contain `\n`, blank lines are kept. The old body is discarded. |
| `expected_section_sha256` | string | **Required at `schema_version` "5".** The fingerprint of the section body as Tomo read it, so Hashi can tell whether the section changed since. See below. |

**The section fingerprint.** The section body is every line from the one
after the heading to the one before the next heading of the same or
higher level, or to the end of the note. Tomo removes one trailing `\r`
from each line, joins the lines with `\n`, encodes the result as UTF-8
and takes its SHA-256 as 64 lowercase hex characters; an empty section
hashes the empty string. Hashi computes the same value from the note as
it is now, in the same step as the write. If the two differ, the user
changed the section after Tomo read it: the action is `failed` and
nothing is written, so the user's edit survives. Re-run the producer to
get a set built from the current text. A CRLF note and its LF copy hash
the same.

Outcomes: `applied`; `skipped-already` when the section already reads as
`content`, checked before the fingerprint; `failed` when the note is missing,
the anchor is null, not found, no heading or an ambiguous one, or the
fingerprint differs.

v3 and v4 sets have no fingerprint and replace the section as before;
from v5 on, a hand-written `replace_section` must carry it too.

**Ambiguous headings.** Hashi fails an `insert_under_marker` or
`replace_section` whose heading text occurs more than once in the target
note (headings inside frontmatter and code fences don't count). Tomo
therefore no longer emits a heading anchor whose text appears on more
than one heading of the target; it reports the duplicate to the user
instead of writing an action that would fail.

### `replace_between_markers` — replace a block between two marker lines

Introduced by spec 046 (`/review` fills sections of the user's weekly, monthly
or quarterly note) and the reason the wire moved to `schema_version` "4". The
first delivery lands Tomo's block with `insert_under_marker`, wrapped in an
opaque start marker (`%% tomo:s<N> <period> %%`) and end marker
(`%% /tomo:s<N> <period> %%`). A re-run refreshes only the lines strictly
between the two, so the user's own text in the same section stays byte for
byte. The `$def` mirrors Hashi's (Hashi #179) and has the final say.

```json
{
  "id": "I01",
  "action": "replace_between_markers",
  "target_path": "Calendar/Weekly/2026-W13.md",
  "start_marker": "%% tomo:s1 2026-W13 %%",
  "end_marker": "%% /tomo:s1 2026-W13 %%",
  "scope": {"heading": "What Went Well This Week?", "level": 4},
  "content": "- one\n- two",
  "expected_block_sha256": "3a98d5a78bbcc750be2bc111322c8860e49bdee85b32a070fc29fffec36ab57a"
}
```

| Field | Type | Meaning |
|---|---|---|
| `target_path` | string | The existing note to modify. Modify-only. |
| `start_marker` / `end_marker` | string | Whole marker lines: unfenced, at column 0, compared after trimming trailing whitespace. The start occurs once in the note; the end is the first end marker after it, and any other end-marker line is an error. |
| `scope` | object, optional | `heading` + `level` (1-6): both markers must sit inside that section (level-aware, no callout fallback). It can only turn an apply into a failure. |
| `content` | string | The new lines joined by `\n`, no trailing newline; `""` means zero lines. Hashi gives new lines the start-marker line's line ending, so a CRLF note stays CRLF. |
| `expected_block_sha256` | string | **Required at `schema_version` "5"** (spec 052). The fingerprint of the lines between the markers as Tomo read them, computed like the section fingerprint of `replace_section`: one trailing `\r` removed per line, joined with `\n`, SHA-256; no lines hash the empty string. If the block differs, the action is `failed` and nothing is replaced. |

Outcomes: `applied`; `skipped-already` when the block already equals
`content`; `failed` (target note missing, start marker not found or
duplicated, end marker missing, duplicated or out of order, markers equal,
scope heading not found, markers outside scope, block changed since Tomo read
it), writing nothing. Hashi's
planner runs it after `insert_under_marker` and `replace_section`, whatever
the action ids say.

---

## Worked example (abridged)

A Pass-2 run with two approved notes and one skipped item gives seven actions:
for each note the move, its entry in a MOC and the deletion of its source, and
the skip. This is the set whose `.md` stands under [File shape](#file-shape).

```json
{
  "schema_version": "5",
  "type": "tomo-instructions",
  "source_suggestions": "parsed-suggestions.json",
  "generated": "2026-03-09T09:30:00Z",
  "profile": "miyo",
  "tomo_version": "0.12.0",
  "action_count": 7,
  "md_peer": "2026-03-09_0930_instructions",
  "actions": [
    { "id": "I01", "action": "move_note",     "title": "Feeding ratio for a rye starter", ... },
    { "id": "I02", "action": "move_note",     "title": "Pinching out tomato side shoots", ... },
    { "id": "I03", "action": "link_to_moc",   "target_moc": "Sourdough (MOC)",      "depends_on": ["I01"], ... },
    { "id": "I04", "action": "link_to_moc",   "target_moc": "Balcony Garden (MOC)", "depends_on": ["I02"], ... },
    { "id": "I05", "action": "delete_source", "source_path": "100 Inbox/Starter notes.md",           "depends_on": ["I01"], ... },
    { "id": "I06", "action": "delete_source", "source_path": "100 Inbox/Tomatoes on the balcony.md", "depends_on": ["I02"], ... },
    { "id": "I07", "action": "skip",          "source_path": "100 Inbox/Glue test.md", ... }
  ],
  "tomo": { ... }
}
```

---

## Validating a JSON payload before execution

Use the bundled dry-run. In this repository the script is in `tomo/scripts/`, in
an instance in `scripts/`:

```bash
python3 tomo/scripts/instructions-dryrun.py <path/to/instructions.json>
```

It asks the rules that Tomo asks before it delivers a set, and Hashi's schema
when the package `jsonschema` is installed.

| Exit code | Meaning |
|---|---|
| 0 | Hashi accepts the set. Without `jsonschema` the last line says that Hashi's schema was not checked. |
| 1 | Hashi would refuse the set, or could not make one of its changes. Each `[FAIL]` line says what is wrong and where: in the set as a whole or in which action. |
| 2 | The file is missing, cannot be read, or is not JSON. |

Use this in CI if you generate JSONs during plugin tests.

A thorough consumer can also run the producer's own unit suite to verify a
round-trip:

```bash
python3 tests/test-instructions-diff.py
```

---

## Schema and version evolution

- `schema_version` is a monotonically increasing string. v5 is the current
  contract (v2 renamed `origin_inbox_item` → `source_inbox_item`; v3 made
  `delete_source.depends_on` required; v4 added `replace_between_markers`;
  v5 made `replace_section.expected_section_sha256` required — see
  `tomo/CHANGELOG.md` for the history). Hashi 0.36.0 and later execute
  v3, v4 and v5 sets. Update Tomo Hashi to 0.36.0 first, then Tomo.
- Breaking changes (field removal, type change, new required field) bump
  the version. Tomo Hashi **must** reject unknown versions explicitly.
- Additive changes (new optional field, new action kind) keep the version,
  but they need the Hashi release that knows them: Hashi refuses the whole
  set over a field or an action kind it does not know. So Hashi releases
  first, also for an additive change. (Spec 046 raised the version for a new
  kind as well.)

**The one exception: v5 was extended in place.** Spec 052 made four fields
required (`expected_line`, `expected_value`, `expected_block_sha256`,
`expected_body_sha256`) and kept `"5"`. The owner decided this on 2026-12-27,
because v5 was days old and no other user was known; it is recorded in
Kokoro ADR-038 §Amendment 2026-12-30. It is a one-off: the next
required field raises the version. Until then `"5"` stands for two shapes,
which only the Hashi version tells apart:

- A v5 set from before the update that holds an action which must carry one of
  the four fields and does not is refused by Hashi 0.36.0 as a whole, with a
  message to have Tomo build it again. How:
  [release notes](release-notes.md#rebuild-a-set-that-was-refused).
- A set with the new fields is refused as a whole by a Hashi before 0.36.0.

### The suggestions wire

`<date>_suggestions.json`, which Hashi's Suggestions Editor reads and edits,
stays at `schema_version` `"4"`. Spec 052 added one optional, read-only field,
so open documents stay valid:

| Field | Type | Meaning |
|---|---|---|
| `daily_updates[].trackers[].current_value` | string \| null, optional | The tracker's value in the daily note when Tomo proposed the change. `""` means that it had none, `null` that Tomo could not tell, and an absent field that the document is from before the update. |

Schema: [`tomo/schemas/suggestions-wire.schema.json`](../tomo/schemas/suggestions-wire.schema.json).

When in doubt, compare against the live JSON Schema:
[`tomo/schemas/instructions.schema.json`](../tomo/schemas/instructions.schema.json)
has the final say on required fields, enum values, and type constraints.
