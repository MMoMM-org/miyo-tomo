# instructions.json + instructions.md — Tomo Hashi Consumer Contract

> Last reviewed: 2026-12-30 (052: a change that would overwrite or delete text carries what Tomo read there — `expected_line`,
> `expected_value`, `expected_block_sha256`, `expected_body_sha256`, `expected_absent_marker`; `link_to_moc.new_section`; `depends_on` on four more kinds;
> `dropped`, written by Hashi; the wire stays `schema_version` "5"; Tomo Hashi 0.36.0 or later).
> Prior: 2026-12-23 (051: wire `schema_version` "5" — every `replace_section` carries the required `expected_section_sha256`, emitted by `/review` and `/amend`; Tomo no longer emits a heading anchor whose text occurs more than once in the target; Tomo Hashi 0.35.0 or later).
> Prior: 2026-11-17 (046: wire `schema_version` "4" and the new `replace_between_markers` action, emitted by `/review`; the MD peer's `tomo.sources` per producer, which Hashi's cleanup trashes — `/review` peers now carry it, T6.3).
> Prior: 2026-09-05 (031: `move_asset`'s "Who emits it" updated — the deterministic
> `/inbox` pipeline now emits it via `_build_move_asset_actions`, not only session-composed sets).
> Prior: 2026-05-27 (018: supporting_items accepts string|array|null; related:: aggregation confirmed Tomo-side per §882-886; add_relationship mode field NOT added — Hashi always replaces; up:: regex handles callout/list prefixes).

**Audience:** Authors and integrators of [Tomo Hashi (友橋)](https://github.com/MMoMM-org)
— the Obsidian community plugin that reads Tomo's Pass-2 instruction set
and executes it inside the vault. This document is the authoritative
consumer specification for both companion artefacts.

**Canonical schema:** [`tomo/schemas/instructions.schema.json`](../tomo/schemas/instructions.schema.json)
— JSON Schema Draft 2020-12, stricter than this prose (it has the final
word on required fields and enum values).

**Producer:** [`scripts/instruction-render.py`](../tomo/scripts/instruction-render.py)
inside this repo. Invoked by the `synthesis-conductor` agent at the end
of Pass 2, written to the vault inbox via `kado-write operation="file"`
(because `operation="note"` only accepts `.md`).

`/note` (a note written from a vault template) produces instruction sets of the same shape, so Tomo Hashi applies them exactly like those from `/inbox`.
`/review` and `/amend` (a change to an existing note) do too; they are the producers of `insert_under_marker` and `replace_section`.

## Two files, one contract

Every Pass-2 run produces a matched pair in the inbox:

| File | Role | Who reads it |
|---|---|---|
| `<date>_instructions.json` | Canonical machine-readable contract. Every field and execution rule lives here. | **Tomo Hashi** (primary input) |
| `<date>_instructions.md` | Human-readable view of the same actions, with per-action `- [ ] Applied` checkboxes. | **User** (in Obsidian), **Tomo Hashi** (to sync checkbox state after each execution) |

Both files share a timestamped prefix. They're siblings, written in the
same Pass-2 invocation. If the `.json` is missing, Tomo Hashi must
refuse to execute the `.md` — markdown parsing is not a supported
fallback.

**Sync contract**: Tomo Hashi executes from the `.json`. After each
successful action apply, it ticks the matching `- [ ] Applied` checkbox
in the `.md` (action `I##` ↔ third-level heading `### I## — …`). On
failure, the checkbox is left empty and Tomo Hashi reports the error.
The user can also tick/untick checkboxes manually (e.g. "apply by hand,
then have Tomo Hashi skip"); Tomo Hashi honours the current state on
re-run.

---

## Top-level structure

```json
{
  "schema_version": "5",
  "type": "tomo-instructions",
  "source_suggestions": "2026-04-21_0918_suggestions",
  "generated": "2026-04-21T11:13:18Z",
  "profile": "miyo",
  "tomo_version": "0.7.0",
  "action_count": 25,
  "md_peer": "2026-04-21_1113_instructions",
  "actions": [ ... ]
}
```

| Field | Type | Meaning |
|---|---|---|
| `schema_version` | `"5"` (const in the producer schema) | Bumps when the structure changes in a way an older consumer would refuse (spec 046: v4 adds `replace_between_markers`; spec 051: v5 makes the section fingerprint `expected_section_sha256` required on every `replace_section`). Spec 052 is the one exception: it added required fields and kept `"5"`, see [Schema and version evolution](#schema-and-version-evolution). Hashi 0.36.0 and later accept `"3"`, `"4"` and `"5"`; v3 and v4 sets carry no expectation and apply as before. An older Hashi refuses a set that carries the fields of spec 052 as a whole, so nothing of it is applied. Reject with a clear error if you see a version you don't understand. |
| `type` | `"tomo-instructions"` (const) | Discriminator in case multiple JSON artefacts share the inbox folder. |
| `source_suggestions` | string \| null | Stem(s) of the suggestions doc(s) this set was derived from — traceability only. A normal Pass-2 run produces a single stem. An XDD-012 Force-Atomic reconciliation run (primary doc + companion `*_suggestions-fan.md`) produces a comma-separated list: `"2026-04-21_0918_suggestions, 2026-04-21_1330_suggestions-fan"`. Tomo Hashi SHOULD treat this as opaque text; it's for human trace only and does not affect execution. |
| `generated` | ISO-8601 UTC | Use this (not file mtime) when comparing action sets. |
| `profile` | string \| null | Active PKM profile (miyo / lyt / custom). Useful if your UI adapts to framework conventions. |
| `tomo_version` | string \| null | Tomo runtime version. Log it in case you need to debug a divergence. |
| `action_count` | integer | Length of `actions[]`. Mismatch → file corruption, abort. |
| `md_peer` | string | Stem of the companion human-readable markdown, in the same folder (e.g. `2026-04-21_1113_instructions`). Added 2026-04-23 per Kokoro schema review: explicit linkage rather than inferring from `generated` timestamp + folder convention. Tomo Hashi SHOULD read `<md_peer>.md` alongside the JSON and SHOULD surface a clear error ("peer not found at recorded stem X") if the file is missing, rather than silently falling back to a convention-based search. Always populated by `instruction-render.py` v0.6.0+; older v0.5.x artefacts may lack it (not in the v1 required set — the field is additive). |
| `actions[]` | array | The executable payload. See below. |

---

## Action lifecycle

1. The user applies each action in the vault (manually, or via Tomo Hashi).
2. Tomo Hashi **must** treat the instruction set as a monotonic log. It writes
   three things into an action and nothing else: `applied`, `dropped`, and a
   new value for an expectation (see [What Tomo read](#what-tomo-read-the-expectation-of-a-change)).
3. **Applied-state lives on each action's `applied` boolean inside the JSON**
   (added 2026-04-25). Tomo emits `applied: false` on every action; Hashi
   flips it to `true` after a successful apply and saves the file atomically.
   The transition is monotonic — Hashi never writes `false`. Re-runs are
   additive.
4. The human-readable view (`*_instructions.md`) carries `- [ ] Applied`
   checkboxes per action. Hashi ticks them best-effort to mirror the JSON
   `applied` flag, but the **JSON is the source of truth**. Markdown
   checkboxes are an observation surface for humans, not an authoritative
   state. Hand-editing the JSON to flip an action's `applied` to `true`
   causes Hashi to skip that action on the next run — same semantics as a
   normal Hashi success.
5. Missing `applied` field is treated as `false` (graceful tolerance for
   v0.5.x artefacts produced before the field shipped).
6. **`dropped: true`** (spec 052) is the other end state. Hashi writes it when
   the user drops a change it refused. The action is never attempted again,
   and what depends on it is withheld in every later run. Tomo never emits it.
   A set with an action that is both applied and dropped is refused as a whole.
7. `- [ ] Applied` at action index N corresponds to `actions[N-1]` in the
   JSON (IDs `I01`, `I02`, … align with the markdown's third-level headings).

### XDD 012 — Force-Atomic Resolve actions are indistinguishable

Actions that originated from an XDD-012 Force-Atomic resolve subflow
(i.e. the user ticked `Force Atomic Note` on a log entry whose inbox
item had no analyst-proposed atomic section, and Pass 2 synthesised a
follow-up suggestions doc) render identically to normal atomic-note
actions in `instructions.json`. There is no `force_atomic` flag, no
`from_resolve` marker, no extra execution rule — just the usual
`move_note` + `link_to_moc` pair for the atomic, plus any approved
daily-note actions linking to it. Tomo Hashi needs no special-case
handling. The `source_suggestions` string will list both docs when a
resolve reconciliation happened (see envelope table above).

---

## Companion markdown: `<date>_instructions.md`

The `.md` is a human-readable projection of the same instruction set.
It exists so the user can scan, edit-in-place, and tick Applied
checkboxes in Obsidian. Tomo Hashi uses it as the shared state surface
for applied/not-applied — but never as the source of truth for action
parameters (read those from JSON).

### File shape

```markdown
---
type: tomo-instructions
generated: 2026-04-21T11:13:18Z
tomo_version: "0.1.0"
source_suggestions: "2026-04-21_0918_suggestions"
profile: miyo
action_count: 25
tags:
  - MiYo-Tomo/instructions
---

# Tomo Instructions — 2026-04-21 11:13

Generated from: [[2026-04-21_0918_suggestions]]

## Summary
- 8 new atomic notes ready in inbox folder
- 1 new MOC ready in inbox folder
- 10 MOC link additions
- 1 daily note tracker update
- 2 daily log entries
- 3 source deletions

## Actions

### I01 — create_moc: Brettspiele (MOC)
- [ ] Applied
- **Source:** [[2026-04-21_1113_brettspiele-moc]]
- **Destination:** `Atlas/200 Maps/Brettspiele (MOC).md`
- **Tags:** `type/others/moc`, `topic/recreation/board-games`
- **Reason:** 3 atomic proposals about board-game strategy cluster under a missing MOC.

### I02 — move_note: Asahikawa — zweitgrößte Stadt Hokkaidos
- [ ] Applied
- **Source:** [[2026-04-21_1113_asahikawa-zweitgroesste-stadt-hokkaidos]]
- **Destination:** `Atlas/202 Notes/Asahikawa — zweitgrößte Stadt Hokkaidos.md`
- **Parent MOC(s):** [[Japan (MOC)]]

### … (one H3 per action through I25) …
```

### Layout rules Tomo Hashi depends on

| Rule | Detail |
|---|---|
| Frontmatter tag | `#MiYo-Tomo/instructions` on a fresh set; `#MiYo-Tomo/applied` after the user tags the set as fully done; `#MiYo-Tomo/archived` after cleanup. The lifecycle prefix (`MiYo-Tomo/`) comes from vault-config. |
| Action entries | Each is an H3 heading `### I##  — <action kind>: <title>`. The `I##` ID matches the JSON's `actions[N-1].id`. |
| Applied checkbox | The **first** bullet under each H3 is always `- [ ] Applied` (or `- [x] Applied` after the user ticks it). Tomo Hashi writes the tick after a successful apply; any other checkbox in the entry (if any) is decoration. |
| Action ordering | Identical to `instructions.json.actions[]`. Never re-order. |
| Wikilinks | Sources of rendered files use `[[<stem>]]` (no folder, no `.md`). Destinations are code-fenced full paths for clarity. |
| Warning bullets | An entry may carry a trailing `- ⚠️ **<label>:** …` bullet — e.g. `move_asset` whose destination Pass 1 found occupied and the user chose to send anyway. It is prose for the user, never a parameter. **The invariant is uniqueness, not position:** Hashi's scan matches `- [ ] Applied` anywhere between `###` headings (confirmed 2026-09-29), so the only shape that breaks it is a prose line that *trims* to exactly `- [ ] Applied` before the real checkbox — indentation does not protect it. An earlier version of this row said "never the first bullet", which is true of our renderer and is not the rule that matters. |

### What NOT to parse out of the `.md`

Tomo Hashi **must not** derive action parameters (source path,
destination path, section name, tracker value, etc.) from the markdown.
Those come from the `.json`. The markdown may be edited by the user —
Tomo's internal model of "what to execute" stays pinned to the JSON.
If the markdown is lost or corrupted, Tomo Hashi can regenerate its
Applied state from vault inspection or from a tracked execution log;
the JSON is sufficient to replay.

### Cleanup contract — there is no cleanup phase

**No automated cleanup exists.** An earlier design gave `/inbox` a cleanup phase that read the
`.md`'s per-action `- [x] Applied` checkboxes and advanced source items `captured` → `active`.
It was never built, and neither the phase nor the `active` state exists: `determine_action`
routes only to `suggest`, `synthesize`, `transcribe`, `fan-resolve` or `idle`, and nothing in
Tomo reads the `[x] Applied` checkboxes at all.

What actually happens after a full apply: the next `/inbox` reports **`idle`**, because the
instruction set's `tomo.sources[].path` entries mark their suggestions doc as covered. The
applied set and its source stay in the inbox until the user deletes them. Removing them by hand
is safe — but it also removes the coverage record, so a still-present approved suggestions doc
would be synthesised again.

See [tier-3 instruction-set-cleanup](XDD/reference/tier-3/inbox/instruction-set-cleanup.md),
whose "Not implemented" banner (2026-05-27) is the authoritative statement for Tomo, and
[state-tag-lifecycle](XDD/reference/tier-3/inbox/state-tag-lifecycle.md) for the same note about
the `active` transition.

### The MD peer's `tomo.sources` — what Hashi's cleanup trashes

Hashi (not Tomo) has a cleanup after a full apply (`cleanupAfterFullApply`, Hashi ADR-018 §4,
#146). Its only input is the `tomo.sources[]` array in the `.md` peer's frontmatter `tomo:`
block: it merges `tomo.state: applied` into the peer, trashes every `sources[].path` (a path
already gone only warns), then the peer, then the `.json`. A peer without the array is left
alone. Since Hashi 0.36.0 the cleanup runs when every action is applied, already in place, dropped, or withheld because
of a dropped one, and a source stays when a `delete_source` names it and that deletion was not applied; every other source
is trashed as before. Every entry is `{path}` with an optional `checksum` (`doc-frontmatter.schema.json`);
`sources` follows `updated_at` in the block.

| Producer | `sources` of the peer |
|---|---|
| `/inbox` | the suggestions document the set was rendered from (`path` + `checksum`) |
| `/review` | the review document `<inbox>/<period> Review.md`, then — for a new-note delivery — the new note's inbox copy (`<inbox>/<period>.md`, gone after the move). **Never** the week, month or quarter note itself. |
| `/review` withdrawn set (`drop`) | `[]`: the cleanup removes only the set pair; the document stays |
| `/note` | none (the peer has no `sources`) |

---

## Execution order

The producer emits actions in dependency order. Tomo Hashi applies them
by kind, in the order below, whatever the action ids say; a cautious
batched applier can re-order within each block but MUST NOT move a
`link_to_moc` before its `create_moc`.

```
 1. create_moc              — new MOC files (must exist before link_to_moc hits them)
 2. move_note               — atomic notes (move + rename); note files only
 3. move_asset              — attachments (images, PDFs, audio); never note files
 4. link_to_moc             — insert content lines at MOC anchors (callout/heading/line)
 5. insert_under_marker     — insert a block at a heading in an existing note
 6. replace_section         — replace a heading section's body (fingerprint-guarded)
 7. replace_between_markers — replace the lines between two marker lines
 8. edit_note_text          — literal match/replace in a note body
 9. edit_frontmatter        — set or remove a frontmatter property
10. remove_up_link          — remove one link from the up:: line
11. resolve_dead_link       — unlink or repoint a dead wikilink
12. add_relationship        — replace Dataview inline-field lines (up::/related::) on MOCs
13. update_tracker          — daily note tracker fields
14. update_log_entry        — daily log prose lines
15. update_log_link         — daily log wikilink lines
16. delete_source           — remove leftover inbox items (incl. paired move_note origins)
17. skip                    — informational only, no-op
```

Within each block, actions are ordered by assignment (monotonic `I01` … `INN`).

---

## Common invariants

- **All paths are vault-relative.** No leading slash, no URL encoding.
  (Example: `Atlas/202 Notes/Sapporo — Hauptstadt.md`.)
- **Wikilinks** in rendered content use **bare stems**: `[[Sapporo — Hauptstadt]]`
  — no folder prefix, no `.md` extension, Obsidian resolves by name.
- **Unicode** (emoji, umlauts, em-dashes) is preserved as-is in all strings.
  Don't normalise / re-encode filenames on write.
- **IDs** (`I01`, `I02`, …) are stable within a single instruction set but
  not across runs. Don't store them long-term.
- **`null` vs. missing** — the schema declares `null` where a field is
  defined but intentionally empty. Missing keys are never valid on required
  fields; treat that as a schema violation.
- **`applied` (boolean, optional, default `false`)** — present on every
  action kind. Tomo emits `false`; Hashi writes `true` after a successful
  apply. Missing field is tolerated as `false`. See "Action lifecycle"
  above for the round-trip contract.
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
  later one is refused as a whole.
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
  write. Applying a set twice is therefore never a refusal.
- **A difference refuses this one action:** it is `failed`, nothing is written,
  and everything that does not depend on it still runs. The reason names kind,
  field and note, never a value.
- **The user decides** in Hashi's Instruction Fixer. *Apply anyway* stores the
  text just shown as the new expectation and runs the action; *Drop* writes
  `dropped: true`. `expected_absent_marker` and `edit_frontmatter` offer only
  *Drop*.
- **The set's own changes are no conflict.** When an earlier action of the set
  changed the place, Hashi replaces the expectation with what stands there
  afterwards. A set read back can thus hold other values than Tomo wrote.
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

| Value          | Position Hashi must match (existing field) | Line shape Hashi inserts (new field) | Example matches |
|----------------|--------------------------------------------|--------------------------------------|-----------------|
| `inline_field` | Token `<field>::` in any of the three Dataview positions inside the named `section` (a heading area): line-anchored (with optional bullet / whitespace / `> ` prefix), inline-bracketed `[<field>:: <value>]`, or inline-parenthesized `(<field>:: <value>)`. Multi-word field names with spaces are valid (e.g. `For Me::`, `Learned Words::`). | `<field>:: <value>` (no bullet) under the named `section`. If the existing line carries a bullet/indent/`> ` prefix, preserve it on overwrite. Inline bracketed/parenthesized forms are also preserved on overwrite — Hashi rewrites only the value portion, never reformats. | `Sport:: true`<br>`- Sport:: true`<br>`> Sport:: true`<br>`Heute Workout. [Sport:: true]`<br>`Bewegt: (Sport:: true)`<br>`- For Me:: morgen früh aufstehen` |
| `callout_body` | Token `<field>::` in any Dataview position inside the named callout block. **Same three-position matcher as `inline_field`** — `> ` prefix is optional, not required. Obsidian renders body lines as part of the callout whether or not each line is `> `-led, as long as the line is in the callout-opener's paragraph block. | `> <field>:: <value>` inside the named callout (lead with `> ` for explicit callout-body convention). Preserve the callout opener's fold-state suffix (`[!name]-` collapsed, `[!name]+` expanded), and preserve the existing line's prefixes byte-for-byte on overwrite. | `> Temperature:: 4.8`<br>`> - Temperature:: 4.8`<br>`Temperature:: 4.8` (unquoted callout body)<br>`> Heute kalt. [Temperature:: 4.8]` |
| `checkbox`     | A Markdown task `- [ ] <field>` or `- [x] <field>`. The token after the box is the field name (whitespace separator). | `- [ ] <field>` if `value` is falsy, `- [x] <field>` if truthy. | `- [ ] Sport`<br>`- [x] Sport`<br>`- [ ] Daily Review` |

#### Token-name matching contract (the shared definition)

This is the **single shared definition** of "the field token" used by
both Tomo (producer — when discovering existing tracker lines during
analysis) and Hashi (consumer — when locating the field to overwrite at
apply time). They MUST agree on these rules.

Dataview supports **three positions** for inline fields, and a tracker
field may appear in any of them within the named section/callout. The
matcher MUST recognise all three:

##### Position 1 — Line-anchored

> **A line matches `<field>` if, after stripping any leading whitespace,
> optional Markdown bullet (`- ` or `* ` or `+ `), and optional
> callout-body prefix (`> `, possibly repeated for nested callouts —
> the prefix tokens may appear in any order), the remaining text begins
> with the literal token `<field>::` followed by whitespace or
> end-of-line.**

Regex (anchored, case-sensitive on the field name; `<field>` is
regex-escaped if it contains special characters):

```
^[\s]*(?:>[\s]*)*(?:[-*+][\s]+)?(?:>[\s]*)*<field>::(?:\s|$)
```

Value extent: from after `:: ` (or `::` + end-of-line for empty value)
to the end of the line.

##### Position 2 — Inline-bracketed (Dataview `[Field:: value]`)

> **A line matches `<field>` if it contains the substring `[<field>:: `
> followed by zero or more characters (the value) followed by `]`,
> anywhere on the line. The line need NOT start with the field; any
> prose, code, or other content may precede or follow the bracketed
> field. Multiple bracketed inline fields may coexist on one line.**

Regex (case-sensitive; non-greedy on value to allow multiple inline
fields per line):

```
\[<field>::\s*([^\]]*)\]
```

Value extent: capture group 1 (between `:: ` and the closing `]`).

##### Position 3 — Inline-parenthesized (Dataview `(Field:: value)`)

Same as Position 2 but with parentheses instead of brackets. Dataview
hides parenthesized inline fields entirely from reader-mode rendering;
they're functionally identical to the bracketed form for matching.

```
\(<field>::\s*([^\)]*)\)
```

Value extent: capture group 1 (between `:: ` and the closing `)`).

##### Match priority and resolution rules

Hashi's matcher evaluates positions in order and uses the **first match
that occurs lexically earliest** in the named section/callout:

1. Scan each line in the section for Position 1 (line-anchored).
2. If no Position-1 match in the section, scan all lines for Position 2
   (bracketed) and Position 3 (parenthesized) — first occurrence wins.
3. If multiple lines match Position 1, the **first** one wins. Tomo
   does not emit duplicate trackers; if a daily note has two
   `Sport:: ...` lines, it's a vault-side anomaly — Hashi rewrites the
   first and leaves the rest alone.

When overwriting, Hashi **preserves the line's existing prefixes
byte-for-byte** (whitespace, bullet, `> `, surrounding prose, brackets,
parens) and rewrites only the value portion. The matcher's
optional-prefix logic exists to **find** the field; overwrite is
in-place.

##### Examples — given `<field> = "Sport"`, all of these MATCH

Position 1 (line-anchored):
```
Sport:: true
- Sport:: true
> Sport:: true
> - Sport:: true            ← Marcus's callout-body convention
- > Sport:: true            ← bullet then callout-line marker
>> Sport:: true             ← nested callout (no-space)
> > Sport:: true            ← nested callout (with space)
```

Position 2 (inline-bracketed):
```
Heute Workout gemacht. [Sport:: true]
[Sport:: true] und gut geschlafen.
> Tagebuch: hatte einen guten Tag mit [Sport:: true].
```

Position 3 (inline-parenthesized):
```
Bewegt heute. (Sport:: true)
> Aktivität war ok (Sport:: true) trotz wenig Schlaf.
```

##### Examples — multi-word field names

Given `<field> = "For Me"` (one of the actual Privat-Test trackers):

```
For Me:: morgen früh aufstehen
- For Me:: lange spazieren gehen
> For Me:: ein gutes Buch lesen
[For Me:: Tee mit Yuki]
```

The literal `<field>` text in the regex is `For Me` (with a space).
Hashi must regex-escape the field name OR use a literal-string scan
that handles whitespace inside the name verbatim.

##### Examples — these do NOT match

```
Sport: true                 ← single colon (YAML, not Dataview)
sport:: true                ← case mismatch
SportLevel:: true           ← longer name (no `::` directly after `Sport`)
Sport ::true                ← whitespace between name and `::`
SportPlus:: true            ← prefix-only — token is `SportPlus`, not `Sport`
[Sport: true]               ← single colon inside brackets
{Sport:: true}              ← curly braces (not a Dataview position)
```

##### Why these rules

- **Three Dataview positions, not just line-anchored.** Real users
  embed inline fields mid-prose using `[]` or `()` for stylistic
  reasons — to keep daily-log lines readable while still tracking a
  field. Tomo's contract must accept all three since the analyst
  reads notes as the user wrote them.
- **Bullet prefix optional on line-anchored.** Vaults differ on
  whether tracker lines carry a leading `- `. Both forms are common.
- **Callout `>` prefix optional.** Inside a callout body, Obsidian
  renders subsequent paragraph lines as part of the callout regardless
  of whether each line is led with `> `. Users who lead every line
  with `> ` (Marcus's convention) and users who only lead the opener
  both produce valid callout bodies.
- **Prefix order flexible.** `- > Sport:: true` (bullet outside
  callout-line marker) and `> - Sport:: true` (callout-led bullet
  line) are both valid line-anchored forms.
- **Case-sensitive on field name.** `Sport` and `sport` are different
  trackers — vault-config defines exact casing.
- **Single colon explicitly excluded.** Tomo uses Dataview-style
  double colons. Single-colon (`Sport: true`) is YAML-frontmatter
  syntax, not a Dataview inline field, and is reserved for a separate
  (future) syntax enum value.

##### Section locator vs. matcher

**The matcher is identical for `inline_field` and `callout_body`.**
The only difference between the two `syntax` values is **where** to
look (section locator) and **how to format** when inserting a new
field:

| `syntax` | Section locator | Insertion format (new line, position 1 only) |
|----------|-----------------|------------------------------------------------|
| `inline_field` | The named `section` is a Markdown heading area (`## <name>` then body until next heading at same/shallower level). Search every line inside that body for any of the three positions. | `<field>:: <value>` — no bullet, no `> ` prefix. |
| `callout_body` | The named `section` is a callout opener (`> [!<callout_id>]` line). Search every line inside the callout's paragraph block (lines under the opener until the next blank-line paragraph break OR the next non-callout content) for any of the three positions. | `> <field>:: <value>` — with `> ` prefix for explicit callout-body convention. |

When **inserting a new field** (no existing match in the section),
Hashi uses the line-anchored insertion format above. Bracketed and
parenthesized inline forms are NOT used for new inserts — they exist
only to allow Hashi to recognise existing user-authored fields in
those positions.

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
| `after_last_line`    | `- <content>`                                    | At the bottom of the named section, before the next heading at `heading_level` or shallower. Trigger-phrase positioning — content is verbatim prose. |
| `before_first_line`  | `- <content>`                                    | At the top of the named section, immediately after the heading line. Trigger-phrase positioning — content is verbatim prose. |
| `at_time`            | `- <time>: <content>` (e.g. `- 14:30: Geistesblitz: ...`) | Sorted insertion: scan the section for existing `- HH:MM: ` lines, find the chronological position for `<time>`, insert there. Falls back to `after_last_line` if no comparable lines exist. |

**Canonical line shape**: `- HH:MM: <content>` matches the miyo daily-log
convention. Other profiles MAY differ — see "Profile-driven format"
below.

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

> **Note on the prior contract.** Earlier prose in this doc described the
> `update_log_link.at_time` shape as `HH:MM - - [[stem]]` (no leading
> bullet, em-dash separator, then a second bullet). That shape was an
> artefact of asymmetric link-vs-entry formatting and produced
> visually-inconsistent lines next to `update_log_entry` content. The
> current contract above replaces it with the symmetric form
> `- HH:MM: [[stem]]`. Hashi v0.1 should implement the new shape; any
> earlier Hashi prototype matching the two-hyphen form will need to be
> updated.

**Idempotency:** exact-line deduplication. If the section already
contains `<line_to_insert>` byte-equal on its own line, skip.

### Profile-driven format (post-MVP)

The `at_time` line shape `- HH:MM: ` is the canonical default for the
**miyo** profile. The convention is hardcoded in this contract for
Tomo 0.8.x; profile-driven override is a planned follow-up.

When discovery is added, the time-prefix shape will live in the
`daily_log` shared-context block — proposed field
`daily_log.entry_time_format` (template string with `<time>` and
`<content>` placeholders). Until that ships, Hashi should hardcode
`- HH:MM: ` for the miyo profile and refuse to apply at_time entries for
other profiles unless explicitly opted in. See backlog F-37 (post-MVP).

### General convention statement

- **Token-anchored matching for existing fields.** `update_tracker` and
  any future "find-and-update" action match the named token within the
  named section. Bullet/indent variants on the matched line are
  preserved on overwrite.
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
shape. Tomo Hashi's path-safety pipeline (schema → normalize → vault-root
containment → deny-list → `fs.realpath` symlink-escape check → execute)
assumes paths are already in this form; non-conforming values fail closed
with non-actionable errors (`Path escapes vault root`, `path-symlink-escape`).
The renderer (`scripts/instruction-render.py` v0.7.1+, helper
`_validate_action_paths`) refuses to write `instructions.json` if any path
violates these rules — a Pass-2 run aborts with exit 2 and per-violation
diagnostics on stderr.

### The five rules

Every emitted path string is:

1. **Vault-relative** — no leading `/`, no `~`, no drive letter (`C:/...`).
2. **Absolute within the vault** — no `..` segments, no `./` prefix, no
   relative-to-something resolution required by the consumer.
3. **Plugin-alias free** — no `{{daily}}`, no Templater `<% ... %>` blocks,
   no `[[wikilink]]` shorthand. Wikilinks live only in `line_to_add` /
   `target_stem` payload fields, never in path fields.
4. **Forward-slash separated** — no backslashes (Tomo runs in a Linux
   container so this is automatic; the rule is stated for completeness).
5. **Control-char free** — no `\n`, `\r`, `\x00`, or other characters in the
   ranges `\x00-\x1f` / `\x7f`.

### Path field inventory

The complete list of path-typed fields, by action kind. Required fields
must be non-empty strings; nullable fields may be `null` (or absent on the
optional-but-not-required `move_note.source_inbox_item`) but must conform
to the contract when set.

| Action kind         | Field                  | Required? | Notes |
|---------------------|------------------------|-----------|-------|
| `create_moc`        | `source`               | Required  | Vault path of the rendered MOC currently in the inbox. |
| `create_moc`        | `destination`          | Required  | Vault path of the final MOC location (under `Atlas/200 Maps/` by convention). |
| `move_note`         | `source`               | Required  | Vault path of the rendered atomic note in the inbox. |
| `move_note`         | `destination`          | Required  | Vault path of the final atomic-note location (under `Atlas/202 Notes/` by convention). |
| `move_note`         | `source_inbox_item`    | Optional, nullable | Path of the original inbox item this note was derived from — informational. Cleanup is via `delete_source`, not this field. |
| `link_to_moc`       | `target_moc_path`      | Optional, nullable | Resolved vault path of the MOC. `null` is legitimate when the target doesn't exist yet (sibling `create_moc`) or Kado was unreachable at render time. Hashi falls back to `target_moc` (a stem, **not** a path). |
| `add_relationship`  | `target_moc_path`      | Required  | Resolved vault path of the target MOC. No `target_moc` fallback — Tomo must resolve before emission. |
| `update_tracker`    | `daily_note_path`      | Required  | Vault path of the daily note. Tomo resolves the date-to-path mapping; Hashi receives the resolved value. |
| `update_log_entry`  | `daily_note_path`      | Required  | Same as above. |
| `update_log_link`   | `daily_note_path`      | Required  | Same as above. |
| `delete_source`     | `source_path`          | Required  | Vault path of the file to move to Obsidian's trash. |
| `skip`              | `source_path`          | Optional, nullable | Vault path of the inbox item the user chose to skip. |

`link_to_moc.target_moc`, `update_log_link.target_stem`, and the various
`*_stem` traceability fields are **stems** (no folders, no `.md`), not
paths — Obsidian resolves them by name. They are not subject to the path
contract.

### What stays out of path fields

- **No wikilink syntax.** `[[Some Note]]` belongs in `line_to_add`,
  `target_stem`, or `content` — never in a path field.
- **No Templater syntax.** `<% tp.file.title %>` is rendered into the body
  of an atomic note's content, never into a destination path.
- **No Daily Notes plugin aliases.** Tomo expands `{{daily}}` /
  date-formatted aliases into a concrete `daily_note_path` at Pass-2 time.
  Hashi has no resolver for these and will not gain one in v0.1.

### Renderer-side enforcement

`scripts/instruction-render.py` (v0.7.1+) runs `_validate_action_paths` over
the full action list immediately before serialising `instructions.json`.
Any violation aborts the run with exit code 2 and prints one diagnostic
line per offending field, naming the action ID, kind, field, value, and
which rule was broken. The check is defensive — production paths come from
config + suggestion data and should already conform — but it makes any
upstream regression visible inside Tomo rather than at Hashi execute time.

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
2. **New files Tomo writes are sanitised at creation.** Anything Tomo
   produces through `kado-write` (transcripts, rendered atomic notes,
   new MOCs) goes through `sanitize_stem` before the path is built, so
   the stem never carries forbidden chars. The transform is the single
   source of truth in `tomo/scripts/lib/obsidian_filename.py`.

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
rename action in the instruction set. This is intentionally out of scope
for v0.1; revisit when the case load justifies it.

---

## Action kinds

Every action has `id` (`"I01"` …) and a `action` discriminator. Below: one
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
| `title` | string | The MOC name (also the stem of `destination`). |
| `rendered_file` | string | Basename of `source` — redundant, for display. |
| `parent_moc` | string \| null | Up-link parent MOC. Emitted separately as a `link_to_moc` action; this field is metadata only. |
| `template` | string \| null | Template filename used at render time — traceability. |
| `tags` | string[] | Tags already applied to the rendered MOC body. |
| `supporting_items` | string \| array \| null | Supporting items that justify the new MOC. String (comma-separated SNN IDs from suggestion-parser, e.g. `"S02, S06, S12"`) or array (note stems from moc-proposal-parser, e.g. `["Thought Collisions", "Map of Content"]`). Human context — `link_to_moc` actions are the executable signal. |

**Execution algorithm:**

1. Verify `source` exists. If missing, the Pass-2 Kado write step may not have
   completed — surface the error; do not synthesize content.
2. Move + rename `source` → `destination`. Atomic if possible (FS-level rename
   within the vault).
3. (Obsidian) Ensure the new path is linked by index — Obsidian picks up file
   moves through its workspace watcher; no extra wiring needed.

**Idempotency:**

- If `destination` already exists and `source` does not: action was applied
  previously. Skip.
- If both `source` and `destination` exist: inconsistent state. Surface an
  error rather than overwriting.

---

### `move_note` — move + rename a rendered atomic note

> **Note files only (Hashi ≥ 0.20.1).** `source` **and** `destination` must both end in `.md`,
> `.canvas` or `.base` — the three extensions Obsidian treats as documents. Anything else returns
> `failed`, naming the offending path(s) and the allowed set. Attachments (images, PDFs, audio) use
> the separate **[`move_asset`](#move_asset--move--rename-an-attachment)** kind.
>
> The **renderer** cannot trip this guard: `move_note.destination` is built by `_dest_join`
> (`lib/render_emit.py:55`), which hardcodes `.md`, and `source` is always a Tomo-rendered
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
| `title` | string | Final note title — also the stem of `destination`. |
| `rendered_file` | string | Basename of `source`. |
| `source_inbox_item` | string \| null | Path of the original inbox item this note was derived from. **Cleanup is handled by the separate `delete_source` action** — do NOT delete this file as a side-effect of `move_note`. By default the renderer emits a paired `delete_source` for this source (see § `delete_source`); the user opts out via the suggestions doc's "Keep source" checkbox. |
| `parent_mocs` | string[] | MOCs this note up-links to. Each is emitted as a separate `link_to_moc` action; these are metadata for display. |
| `tags` | string[] | Tags in the rendered note body — already present, not something to apply. |

**Execution algorithm:**

1. Verify `source` exists.
2. Move + rename `source` → `destination`.

**Idempotency:** same shape as `create_moc`.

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
`move_note`, everything else → `move_asset`. Pair a `delete_source` for the origin exactly as you
would for a note; link and embed integrity does not depend on it.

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
| `target_moc` | string | MOC stem (no path, no `.md`) — the name Obsidian resolves by. |
| `target_moc_path` | string \| null | Resolved vault-relative full path. See "Resolution rules" below. |
| `anchor` | object | `{type: "callout"\|"heading"\|"line"\|"block", value: string\|null}` — where in the MOC to find the insertion point. See "Anchor types" below. |
| `placement` | string | `"inside"`, `"after"`, or `"before"` — where to write relative to the anchor. See "Placement modes". |
| `line_to_add` | string | Pre-formatted content to insert (bullet style, link form, etc. all decided Tomo-side). May be **multi-line** (embedded `\n`). A new heading does not belong here: that is `new_section`. Hashi writes it verbatim for `after`/`before`; for `inside` on a callout anchor it prepends `> ` to **each** line. |
| `source_note_title` | string \| null | Informational — which note's link this represents. |
| `new_section` | string, optional | Text of the heading, without `#`, the entry belongs under (spec 052). See below. |
| `depends_on` | string[], optional | The `move_note` or `create_moc` this entry needs. See [Common invariants](#common-invariants). |

**`new_section`.** Tomo sends one `link_to_moc` per note. When the MOC has a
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
| `callout` | callout opening line content (e.g. `[!blocks] Key Concepts`) | Match the callout opening line in the MOC body. Hashi re-adds `> ` prefix when scanning. |
| `heading` | heading text without leading `#` (e.g. `Sources`) | Match any `# Sources` / `## Sources` / etc. line. |
| `line` | literal line content | Match the first line that contains `value`. |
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
  (heading and line anchors have no defined "inside"). Hashi prepends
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

**Default placement for new emissions:**

- Supporting-items down-links (new MOC's content callout): `inside` on
  `callout` anchor — content bullets land inside the callout body.
- Parent-MOC up-links (parent MOC gains a child-listing): also `inside`
  on `callout` anchor today; `after` on `heading`/`line` anchors when a
  future emission targets a non-callout MOC layout.

Hashi treats `placement` as REQUIRED — every emitted action declares it
explicitly. The renderer never elides it.

**Resolution rules for `target_moc_path`:**

- Non-null: use it directly.
- Null: fall back to `target_moc` by name. Legitimate reasons for null:
  1. Renderer couldn't find the MOC at Pass-2 time (Kado unreachable, no
     name match, disambiguation needed).
  2. Target is being created by a sibling `create_moc` in the same
     instruction set — renderer synthesises from the sibling's
     `destination` but may fail to resolve at emission time. Hashi
     resolves at execute time.

**Execution algorithm:**

1. Open the target MOC file (using `target_moc_path` if set, else locate
   by name).
2. Locate `anchor`:
   a. `callout`: scan for the line `> [!<type>][...] <title>` matching
      `anchor.value` byte-for-byte (after stripping the `> ` prefix).
   b. `heading`: scan for any `# <value>` / `## <value>` / etc. line.
   c. `line`: scan for the first non-callout, non-heading body line
      whose stripped content equals or contains `anchor.value`.
3. Apply `placement`:
   - `inside` (callout only): insert `line_to_add` (with `> ` prefix
     added by Hashi) as the last line of the callout body — i.e. before
     the next non-`>` line or end of file, whichever comes first.
   - `after` (any anchor type): insert `line_to_add` verbatim
     immediately after the anchor's terminal line.

**Idempotency:**

- If the target section already contains an exact match for
  `line_to_add` (byte-equal after trim), skip.
- `link_to_moc` only adds lines, so it carries no expectation.
- Partial matches (the wikilink appears in a different bullet) are
  intentional duplicates — Hashi skips rather than deduplicating
  aggressively.

**Writing inside callouts:**

```markdown
> [!blocks]- Key Concepts
> - [[Asahikawa — zweitgrößte Stadt Hokkaidos]]     ← line_to_add, prefixed with "> "
> - [[previous existing line]]
```

Preserve the callout's fold state suffix (`[!name]-` = collapsed,
`[!name]+` = expanded). Don't change it on write.

**Migration note (2026-04-30):** the previous `section_name` (string)
field has been removed. Hashi handlers reading the old shape will
encounter `KeyError` / missing-field on new emissions; rebuild any in-
flight instruction set after the contract lands.

---

### `add_relationship` — replace a Dataview inline-field line on a MOC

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
| `target_moc` | string \| null | MOC stem for human-readable display (no path, no `.md`). |
| `target_moc_path` | string | Resolved vault-relative full path of the target MOC. Required (no `target_moc` fallback). |
| `marker` | string | Dataview inline-field marker that locates the line to replace, e.g. `up::` or `related::`. Hashi locates the first line whose stripped content (after optional `> ` callout prefix) starts with this marker. Must not be empty: an empty marker refuses the whole set. |
| `line` | string | Pre-formatted full line content to write, e.g. `up:: [[Hobbies (MOC)]]` or `related:: [[A]], [[B]]`. Hashi replaces the located marker line with this verbatim, preserving the line's leading `> ` prefix if the marker was inside a callout. |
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

1. Open the target MOC at `target_moc_path`.
2. Locate the line whose stripped content (after optional `> `
   callout-body prefix) starts with `marker`.
3. Compare it with `expected_line`. If they differ, fail and write nothing.
4. Replace that whole line with `line`. Preserve the line's leading
   `> ` prefix if the marker was inside a callout — Hashi adds `> ` to
   the replacement only when the original line was prefixed.
5. **Hard fail** if no line starting with `marker` is found in the
   target note. Hashi reports `target_moc_path` and `marker`.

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

**Idempotency:** if the located marker line is byte-equal to `line`
(after trim), Hashi skips the write.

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
| `expected_value` | string | **Required at `schema_version` "5" unless `syntax` is `checkbox`** (spec 052). The tracker's value as Tomo read it, trimmed, as text; `""` means that it had none, while `"0"` and `"false"` are values. If the tracker holds something else, the action is `failed` and the value stays. A checkbox has no value to compare and carries none. |
| `syntax` | `inline_field` \| `callout_body` \| `checkbox` | How to write it. See below. |
| `section` | string \| null | Hint for which section the tracker belongs under. |
| `source_stem` | string \| null | Inbox item the tracker was inferred from — informational. |
| `reason` | string \| null | LLM's classification reason — informational. |

**Syntax semantics** — see
[Format conventions § `update_tracker.syntax`](#update_trackersyntax) for
the line-shape contract (token-anchored matching, double-colon only,
bullet/indent preservation on overwrite).

**Execution algorithm:**

1. Open `daily_note_path`. If it is missing, fail; the user creates the daily
   note and applies the set again.
2. Find `field` in `section`, according to `syntax`. If the section or the
   field is missing, fail.
3. If the field already holds `value`, skip.
4. Compare the current value with `expected_value`. If they differ, fail and
   write nothing.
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
| `section` | string | Heading text (e.g. `Daily Log`) — without leading `#`. |
| `heading_level` | integer (1–6) | Depth of the section heading. Combine with `section` to form the full marker (`## Daily Log`). |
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
2. Find `section` at `heading_level`. Create it if missing.
3. Insert the composed line according to `position`.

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
> (`- HH:MM: <payload>` for the miyo profile).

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
`update_log_entry` — same execution, same idempotency rules.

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
| `source_path` | string | Full vault-relative path of the file to delete. Byte-equal to the wikilink target rendered in the `.md` peer (with `.md` re-appended only when the target is a bare or dotted note name). |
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
  on disk. For text sources this is `<inbox>/<stem>.md`; for media sources
  (audio, video, images, etc.) it is `<inbox>/<filename-with-real-extension>`
  — Tomo does NOT append `.md` to a path whose wikilink target already
  carries a non-`.md` extension. See `_ensure_md_extension` in
  `instruction-render.py` for the full extension allowlist.
- Note titles MAY contain dots (Obsidian permits `Foo.Bar` as a title);
  the renderer treats a trailing segment as an extension only when it
  is ≤4 chars and matches a known Obsidian-resolvable extension.

**Execution algorithm:**

- Move the file to Obsidian's trash (respects the user's trash-folder
  setting). **Do not hard-delete.**
- If the file is already gone: treat as a no-op (previous apply).

**Emitted in three cases:**

1. The user ticked `[ ] Delete source` on a SKIPPED atomic-note suggestion
   — explicit intent on a non-accepted item.
2. Daily-only inference: the source item's content landed entirely in a
   daily note (tracker / log entry / log link) with no atomic note
   created. The renderer infers deletion from `source_stem` cross-checks
   between the suggestions doc's confirmed items and daily-update items.
3. **Paired with `move_note`** (post-2026-04-30): for every confirmed
   atomic note that emits a `move_note` action, the renderer emits a
   paired `delete_source` for its `source_inbox_item` UNLESS the user
   opted out via the suggestions doc's "Keep source" checkbox. The
   reason field reads `"Origin consumed by move_note <id>."`. This
   removes the inbox source after Tomo has transformed its content into
   the rendered atomic note — without the user having to tick "Delete
   source" twice.

The `reason` field distinguishes the three cases.

**Default origin-delete contract:** confirmed atomic notes ALWAYS produce
a paired delete unless the user explicitly checks "Keep origin" on that
item in the suggestions doc. This is a behaviour change from the pre-
2026-04-30 contract where origins remained in the inbox by default — see
the 2026-04-30 walk where 11 origins remained behind because no paired
delete was emitted.

**Peer files are independent actions.** Voice memos and similar workflows
produce two files in the inbox — the media (e.g. `Voice…m4a`) and a
transcript peer (`Voice…m4a.md` or a sibling `Voice…md`). Even when these
files share a stem-prefix, **each file gets its own `delete_source` (or
`skip`) action emitted from a separate user decision** in the suggestions
review. Hashi MUST treat them independently:

- Applying `delete_source` for the media does NOT imply deleting the
  transcript, and vice versa. Each action stands on its own.
- The user CAN delete the audio while keeping the transcript (or
  vice versa) — this is a real, supported workflow.
- One link exists, and it is written down: the delete of a recording that
  Tomo pairs with its transcript's delete names that delete in
  `depends_on`, so the recording stays when the transcript does.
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
| `reason` | string \| null | Human-readable. |

**Execution:** nothing. Tomo Hashi may still surface it in the UI as
"skipped" for transparency, but it's not an executable action.

### `edit_note_text` — literal match/replace in a note body

Introduced by spec 030 (garden-audit, ADR-3). Emitted for dead-link fixes and
removals.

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

**Execution:** literal string replace — no regex, no normalization. On
no-match: skip and report (no error, no partial write).

> **Note (2026-07-24):** garden-audit no longer emits `edit_note_text` — dead
> links moved to the semantic `resolve_dead_link` (below), broken `up::` removal
> to `remove_up_link`. `edit_note_text` stays in the schema for the shipped Hashi
> surface but has no Tomo emitter.

### `resolve_dead_link` — unlink or repoint a dead wikilink (alias-aware)

Introduced 2026-07-24 (semantic, user decision). Supersedes the literal
`edit_note_text` construction for dead links, which built `match = "[[target]]"`
and **silently no-opped on aliased links** `[[target|display]]` (and could not
keep the display text on unlink). Tomo can't express this as a literal string
(it never sees the note body / display), so Hashi resolves it.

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

Replaces every occurrence. On no-match: skip and report — no error, no partial write.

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

**Execution:** locate the `up::` line with the same marker regex used by
`add_relationship`; remove the `[[link]]` occurrence on that line INCLUDING a
dangling separator (`up:: [[A]], [[X]]` → `up:: [[A]]`). The `up::` **field is
preserved** — when the removed link was the only one, the line becomes an empty
`up:: ` (`up:: [[X]]` → `up:: `), it is **not** deleted (`up::` is a required
structural field; an emptied `up::` correctly resurfaces the note as unparented
on the next scan). On no-match (no `up::` line, or the link is not on it): skip
and report — no error, no partial write.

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
| `property` | string | The YAML key to write or remove, e.g. `up`. Any key; nothing is treated specially. Derived from the active profile's parent marker — never hardcoded. |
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

1. Open `path`, read its frontmatter.
2. Compare the current value at `property` against `expected`
   (`expected_absent: true` compares against "key does not exist" instead).
   **On mismatch: fail the action and write nothing** — a vault that
   changed between report generation and apply time is never silently
   clobbered.
3. On match: `set` writes `value` at `property` (creating the key when the
   guard was `expected_absent`); `remove` deletes `property`.

**Cost — irreversible on success.** Writing through
`processFrontMatter` re-serialises the whole frontmatter block, so a
successful edit **drops any YAML comments in that note's property block**,
permanently. This is disclosed to the user in the garden-audit report
*before* the Apply checkbox — see `_render_property_edit_disclosure` in
`garden-audit-render.py` — because a post-hoc note would be too late.

### `insert_under_marker` — insert a block at a heading in an existing note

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
| `anchor` | object | The shared `anchor` shape (see `link_to_moc`). `heading` matches the heading text without the `#` prefix; `callout` and `line` are also valid. |
| `placement` | string | `inside` (for a heading: below the heading, above the next heading of the same or higher level), `before` or `after`. |
| `content` | string | The block to insert verbatim; may contain `\n`. |
| `expected_absent_marker` | string, optional | A marker such as `up::` that must have no line anywhere in the note, callout prefix and bullet ignored, frontmatter and code included (spec 052). Tomo sets it when the block adds the first such line. If the user added one meanwhile, the action is `failed` and no second line is written. A block that is already there is checked first and is `skipped-already`. Must not be empty. |
| `depends_on` | string[], optional | The `move_note` or `create_moc` this insert needs (spec 052). See [Common invariants](#common-invariants). |

`insert_under_marker` has **no** fingerprint guard: it adds lines and
removes none, so a section the user edited since Tomo read it loses
nothing.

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
scope heading not found, markers outside scope), writing nothing. Hashi's
planner runs it after `insert_under_marker` and `replace_section`, whatever
the action ids say.

---

## Worked example (abridged)

A Pass-2 run with 9 confirmed items (8 atomic + 1 new MOC), 2 daily updates,
2 skipped items produces 25 actions. The envelope looks like:

```json
{
  "schema_version": "5",
  "type": "tomo-instructions",
  "source_suggestions": "2026-04-21_0918_suggestions",
  "generated": "2026-04-21T11:13:18Z",
  "profile": "miyo",
  "tomo_version": "0.7.0",
  "action_count": 25,
  "actions": [
    { "id": "I01", "action": "create_moc",   "title": "Brettspiele (MOC)", ... },
    { "id": "I02", "action": "move_note",    "title": "Asahikawa — ...",    ... },
    { "id": "I03", "action": "move_note",    ... },
    ...
    { "id": "I09", "action": "move_note",    ... },
    { "id": "I10", "action": "link_to_moc",  "target_moc": "Japan (MOC)",   ... },
    { "id": "I11", "action": "link_to_moc",  "target_moc": "Brettspiele (MOC)", ... },
    ...
    { "id": "I19", "action": "update_tracker", ... },
    { "id": "I20", "action": "update_log_entry", ... },
    { "id": "I21", "action": "update_log_entry", ... },
    { "id": "I22", "action": "delete_source",  ... },
    { "id": "I23", "action": "delete_source",  ... },
    { "id": "I24", "action": "delete_source",  ... },
    { "id": "I25", "action": "skip",            ... }
  ]
}
```

---

## Recommended Tomo Hashi implementation shape

A minimal plugin maps 1:1 onto the action kinds:

```ts
// Pseudocode — adapt to your plugin's Obsidian API surface
interface ExecResult { applied: boolean; skipped?: string; error?: Error }

async function apply(action: Action, vault: Vault): Promise<ExecResult> {
  switch (action.action) {
    case "create_moc":
    case "move_note":       return moveFile(action.source, action.destination, vault)
    case "link_to_moc":     return appendLineToSection(action, vault)
    case "update_tracker":  return writeTrackerField(action, vault)
    case "update_log_entry":
    case "update_log_link": return insertIntoDailyLog(action, vault)
    case "delete_source":   return trashFile(action.source_path, vault)
    case "skip":            return { applied: false, skipped: "no-op" }
  }
}
```

**Run loop:**

1. Read `instructions.json` + `instructions.md` from the inbox.
2. For each action in JSON order, check the corresponding `- [ ] Applied`
   checkbox in the MD. If ticked, skip.
3. Apply. On success, tick the checkbox (write back to the MD). On failure,
   leave unchecked and report.
4. When every action has been ticked, the set is complete — `/inbox`
   cleanup will archive it on the next Tomo run.

---

## Validating a JSON payload before execution

Use the bundled dry-run:

```bash
python3 scripts/instructions-dryrun.py <path/to/instructions.json>
```

Exit 0 = every action has its required fields and a known `action` type.
Exit 1 = schema violation (surfaces which action and which field). Use this
in CI if you generate JSONs during plugin tests.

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
  first, also for an additive change.

**The one exception: v5 was extended in place.** Spec 052 made four fields
required (`expected_line`, `expected_value`, `expected_block_sha256`,
`expected_body_sha256`) and kept `"5"`. The owner decided this on 2026-12-27,
because v5 was days old and no other user was known; it is recorded in
Kokoro ADR-038 §Amendment 2026-12-30. It is a one-off: the next
required field raises the version. Until then `"5"` stands for two shapes,
which only the Hashi version tells apart:

- A v5 set from before the update that holds one of the four guarded kinds is
  refused by Hashi 0.36.0 as a whole, with a message to have Tomo build it
  again. How: [release notes](release-notes.md#rebuild-a-set-that-was-refused).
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
