---
title: "Applying a set never overwrites what the user changed since"
status: approved
version: "1.3"
---

# Solution Design Document

## Validation Checklist

### CRITICAL GATES (Must Pass)

- [x] All required sections are complete
- [x] No [NEEDS CLARIFICATION] markers remain
- [x] Architecture pattern is clearly stated with rationale
- [x] **All architecture decisions confirmed by user**
- [x] Every interface has specification

### QUALITY CHECKS (Should Pass)

- [x] All context sources are listed with relevance ratings
- [x] Project commands are discovered from actual project files
- [x] Constraints → Strategy → Design → Implementation path is logical
- [x] Every component in diagram has directory mapping
- [x] Error handling covers all error types
- [x] Quality requirements are specific and measurable
- [x] Component names consistent across diagrams
- [x] A developer could implement from this design
- [x] Implementation examples use actual schema column names (not pseudocode), verified against migration files
- [x] Complex queries include traced walkthroughs with example data showing how the logic evaluates

---

## Output Schema

### SDD Status Report

| Field | Value |
|-------|-------|
| specId | 052-v5-stale-write-guards |
| architecture | Optimistic locking per action: the producer states what it read, the consumer compares while writing |
| adrs | ADR-1 to ADR-9 |
| nextSteps | Decompose; wait for Hashi's reply on the contract |

---

## Constraints

- **CON-1:** Python 3 standard library in `tomo/scripts`, plus what the image already ships (`python3-yaml`, `python3-jsonschema`). No new dependency; `lib/set_check.py` also works without jsonschema.
- **CON-2:** No eval-gated file changes: `synthesis-conductor.md`, `suggestion-conductor.md`, `suggest-handling/SKILL.md`, `inbox.md`, `settings.json`. All new work sits in scripts those files already call.
- **CON-3:** Logs, stderr and the run log carry metadata only (Constitution L2). Old values exist in the instruction set, the suggestions document and its wire file, nowhere else.
- **CON-4:** `tomo/schemas/hashi-instructions.schema.json` and `hashi-suggestions-wire.schema.json` stay byte-identical to Hashi's vendored copies. Hashi writes the released schema text from Tomo's handoff, as for v5.
- **CON-5:** The instruction wire stays `"5"` and the suggestions wire stays `"4"` (owner, 2026-12-27). Kokoro records the exception.
- **CON-6:** Hashi releases first. Tomo merges after the release and after Kokoro's record.
- **CON-7:** Tomo reads and writes the vault only through Kado, and writes only to the inbox.
- **CON-8:** Live checks run only on throw-away vaults or `tomo-instance`, after the owner's go. `tomo-privat` is never touched.

## Implementation Context

### Required Context Sources

#### Documentation Context

```yaml
- doc: docs/XDD/specs/052-v5-stale-write-guards/requirements.md
  relevance: CRITICAL
  why: "45 criteria; this document assigns each to one owner"
- doc: docs/XDD/specs/051-note-amend/solution.md
  relevance: HIGH
  why: "ADR-2 fingerprint, ADR-3 release order: the pattern extended here"
- doc: docs/XDD/specs/036-delete-outlives-its-justification/
  relevance: HIGH
  why: "depends_on semantics and the withdrawal of deletions"
- doc: docs/instructions-json.md
  relevance: HIGH
  why: "Wire reference to update; still says Tomo's intent wins for trackers"
- doc: ../Kokoro/global/decisions/ADR-038-tomo-hashi-instruction-wire-v5.md
  relevance: HIGH
  why: "Contract record to amend"
```

#### Code Context

```yaml
- file: tomo/scripts/lib/render_up_preservation.py
  relevance: CRITICAL
  why: "Builds add_relationship; reads the note and discards the old line"
- file: tomo/scripts/lib/render_garden_actions.py
  relevance: CRITICAL
  why: "Builds add_relationship without reading the note"
- file: tomo/scripts/lib/render_inbox_actions.py
  relevance: CRITICAL
  why: "Builds update_tracker without the current value"
- file: tomo/scripts/lib/render_source_actions.py
  relevance: CRITICAL
  why: "Four sites that build delete_source, plus the audio peer"
- file: tomo/scripts/lib/render_resolve.py
  relevance: CRITICAL
  why: "_merge_new_section_links and _serialize_new_sections, both retired here"
- file: tomo/scripts/lib/review_section_plan.py
  relevance: HIGH
  why: "Builds replace_between_markers; has the old block in hand"
- file: tomo/scripts/lib/note_actions.py, tomo/scripts/note-instructions.py
  relevance: HIGH
  why: "/note's delete_source"
- file: tomo/scripts/shared-ctx-builder.py
  relevance: HIGH
  why: "Runs before every analyst, knows the run id, already holds a Kado client"
- file: tomo/scripts/suggestions-reducer.py, tomo/scripts/lib/daily_updates_doc.py
  relevance: HIGH
  why: "Tracker proposals: build, render, parse"
- file: ../Hashi/src/executor/InstructionExecutor.ts, planner.ts
  relevance: HIGH
  why: "Apply loop and dependencies (consumer side)"
```

#### External APIs

Obsidian's plugin API, used by Hashi only. Measured on 2026-12-27 with Obsidian 1.15.0 in a throw-away vault:

| Question | Result |
|---|---|
| `fileManager.renameFile`, "Automatically update internal links" on | Resolves after 3 ms; the links in other notes are already rewritten on disk |
| Setting off | The file moves, a dialog opens, and the promise waits for the answer |
| Answer "Always update" or "Just once" | Links are rewritten when the promise resolves. "Always update" also turns the setting on |
| Answer "Do not update" | The promise resolves; links stay as they are |
| `fileManager.processFrontMatter` | The body stays byte-identical, also when the note had no frontmatter. YAML comments are lost |

So the text before and after `await renameFile` shows exactly what the rename changed, whatever the user answers. Kado checks this setting before it offers renames; Hashi does not.

### Implementation Boundaries

- **Must Preserve:** the approval flow, `depends_on` on `delete_source`, `expected_section_sha256`, the "Not deleted" report, v3/v4 behaviour.
- **Can Modify:** the producers above, `instructions-dryrun.py`, `instructions-diff` where bullets are counted, the Markdown renderer, both vendored schemas (from Hashi's release).
- **Must Not Touch:** eval-gated files (CON-2), Kado, Hashi (handoff only), `/connect` (its own spec).

### External Interfaces

#### System Context Diagram

```mermaid
graph LR
    User -->|approves| Doc[suggestions document]
    Vault -->|reads via Kado| Tomo
    Tomo -->|proposes, shows current values| Doc
    Tomo -->|set with expectations| Inbox
    Inbox --> Hashi
    Hashi -->|compares, then writes| Vault
    Hashi -->|refusal, current text beside proposal| User
```

#### Interface Specifications

| Interface | Direction | Format | Change |
|---|---|---|---|
| Instruction wire v5 | Tomo → Hashi | JSON | Expectations, `depends_on`, `new_section` (ADR-1, ADR-4) |
| Suggestions wire v4 | Tomo ↔ Hashi | JSON | Optional `current_value` on trackers (ADR-5) |
| Kado `kado-read` | Tomo → Kado | MCP | More full reads: one per source, daily note and relationship target |

### Project Commands

```bash
# Tests (host, repo venv)
./venv/bin/python -m pytest -q -p no:cacheprovider -m "not perf and not integration and not voice_model"
# Lint
./venv/bin/ruff check .
# Check a delivered set
./venv/bin/python tomo/scripts/instructions-dryrun.py <set.json>
# Live walk, owner starts it
node scripts/live-walk/walk.mjs run <walk> --hold
```

---

## Solution Strategy

- **Architecture Pattern:** optimistic locking per action. Tomo writes into each action what it read. Hashi compares at the moment of writing, inside Obsidian's write callback.
- **Integration Approach:** extend what exists. `edit_frontmatter.expected` and `expected_section_sha256` already work this way.
- **Justification:** the check and the write see the same text, so no edit can slip in between. Each action stands alone, which gives the per-change refusal the owner asked for.
- **Key Decisions:** ADR-1 to ADR-9.

## Building Block View

### Components

```mermaid
graph LR
    ctx[shared-ctx-builder] --> bl[source_baselines]
    bl --> state[(state/source-baselines.json)]
    red[suggestions-reducer] --> tv[tracker_values]
    ren[instruction-render builders] --> rel[relationship_lines]
    ren --> tv
    ren --> bl
    ren --> dep[action_dependencies]
    ren --> gt[guard_text]
    par[suggestion-parser] --> ren
    ren --> lo[left_out]
    lo --> diff[instructions-diff]
    note[note-instructions] --> gt
    rev[review_section_plan] --> gt
    rev --> rb[review_block_log]
    rb --> state2[(state/review-blocks.json)]
    bl --> gt
    ren --> set[(instruction set v5)]
    dry[instructions-dryrun] --> set
```

| Component | Status | Responsibility |
|---|---|---|
| `lib/guard_text.py` | new | The canonical texts and their SHA-256: block and note body. Pure |
| `lib/source_baselines.py` | new | Records and looks up what a run read of each inbox source |
| `lib/pass1_baselines.py` | new | Picks the sources of a Pass 1 run, bounds the wait for Kado, words the warnings |
| `lib/source_run_ids.py` | new | Reads the run ids of the approved documents |
| `lib/certain_deletions.py` | new | Decides which text counts for a source (ADR-2, ADR-8) and withholds uncertain deletions |
| `lib/text_at_top.py` | new | Tells text from properties in the block at the top of a note. Pure |
| `lib/tracker_values.py` | new | Finds a tracker's current value as Hashi does. Pure |
| `lib/relationship_lines.py` | new | Finds a marker line as Hashi does; builds the one action per note and marker. Pure |
| `lib/action_dependencies.py` | new | Sets `depends_on` for actions that need a moved or created note, and withdraws dependents when an action is withdrawn. Pure |
| `lib/left_out.py` | new | One record per action that was left out or replaced by another kind: id, kind, note, field, cause |
| `lib/left_out_notices.py` | new | The user's words for each change left out |
| `lib/render_dependents.py`, `lib/render_member_lines.py`, `lib/new_moc_parents.py` | new | Withdraw what depends on a dropped action, take back lines that point at a MOC which is not created |
| `lib/instructions_diff_left_out.py` | new | Settles each record against exactly one approved change |
| `lib/guard_state.py` | new | Loads and saves the two state files; tells unreadable from damaged |
| `lib/review_block_log.py` | new | Remembers the hash of every block and "Tomo Review" section that `/review` delivered |
| Existing producers | modified | Call the libraries; keep their own logic |
| `lib/tracker_expectations.py`, `lib/tracker_proposals.py` | new | The value a tracker change replaces; two proposals for one field and day; the tracker configuration for both passes |
| `lib/relationship_producers.py`, `lib/garden_relationship_lines.py` | new | Markers with defaults, one read per note, records; the garden's changes to one line |
| `lib/new_section_place.py`, `lib/render_new_sections.py` | new | A place for a new section where no existing entry changes its heading; one heading for its entries in the readable file |
| `lib/moc_entry_place.py`, `lib/hashi_link.py`, `lib/moc_hidden_text.py` | new | One placement for all MOC entries of a set, checked on the set as Hashi applies it; Hashi's `link_to_moc` on a text; what Obsidian does not show |
| `lib/landed_set.py`, `lib/note_resume.py` | new | Whether a set in the inbox is the draft's own, ignoring what Hashi writes; how a `/note` draft goes on after it |
| `lib/set_check.py` | new | Checks a set against Hashi's vendored schema and the rules it cannot express. Every delivery path asks it before writing |
| `instructions-dryrun.py` | modified | The same check by hand, on any set |

### Directory Map

```
tomo/
├── scripts/
│   ├── shared-ctx-builder.py          # MODIFY: record baselines (one call)
│   ├── suggestions-reducer.py         # MODIFY: read trackers' current values, render them
│   ├── suggestion-parser.py           # MODIFY: emit source_run_ids
│   ├── instruction-render.py          # MODIFY: pass baselines and carried bodies to the builders
│   ├── instructions-dryrun.py         # MODIFY: required expectations
│   ├── note-instructions.py           # MODIFY: body hash at `new`, in meta.json
│   └── lib/
│       ├── guard_text.py              # NEW
│       ├── source_baselines.py        # NEW
│       ├── pass1_baselines.py         # NEW: which sources Pass 1 records, how long it waits, what the user hears
│       ├── source_run_ids.py          # NEW: the run ids of the approved documents
│       ├── certain_deletions.py       # NEW: which text counts for a source; withholds uncertain deletions
│       ├── text_at_top.py             # NEW: tells text from properties between the first two fences
│       ├── tracker_values.py          # NEW
│       ├── relationship_lines.py      # NEW
│       ├── action_dependencies.py     # NEW
│       ├── left_out.py                # NEW
│       ├── left_out_notices.py        # NEW: the user's words for changes left out
│       ├── render_dependents.py       # NEW: the one pass that withdraws what depends on a dropped action
│       ├── render_member_lines.py     # NEW: takes back the lines built for a new MOC that is not created
│       ├── new_moc_parents.py         # NEW: which new MOCs will not be created, asked before rendering
│       ├── instructions_diff_left_out.py  # NEW: settles each record against one approved change
│       ├── tracker_expectations.py, tracker_proposals.py            # NEW
│       ├── relationship_producers.py, garden_relationship_lines.py  # NEW
│       ├── new_section_place.py, render_new_sections.py             # NEW
│       ├── moc_entry_place.py, hashi_link.py, moc_hidden_text.py    # NEW
│       ├── landed_set.py, note_resume.py                            # NEW
│       ├── set_check.py                                             # NEW
│       ├── review_block_log.py        # NEW
│       ├── review_block_edits.py      # NEW: the blocks of a delivery, and the question "edited?" for the planners
│       ├── review_landed.py           # NEW: what of a delivered review is in the note already (T5.0)
│       ├── guard_state.py             # NEW: load, save and damaged-file handling of the two state files
│       ├── hashi_anchor.py            # MODIFY: public `non_body_mask`, `frontmatter_close`
│       ├── daily_updates_doc.py       # MODIFY: parse the current value
│       ├── render_up_preservation.py  # MODIFY: through relationship_lines
│       ├── render_garden_actions.py   # MODIFY: read the note, same builder
│       ├── render_moc_actions.py      # MODIFY: new_section stays on the action
│       ├── render_resolve.py          # MODIFY: retire merge, serialise and rewrite of new sections
│       ├── render_withhold.py         # MODIFY: withdrawal across all kinds with depends_on
│       ├── render_inbox_actions.py    # MODIFY: expected_value
│       ├── render_source_actions.py   # MODIFY: expected_body_sha256 or no deletion
│       ├── render_md.py               # MODIFY: group bullets of one new section
│       ├── review_section_plan.py, review_actions.py  # MODIFY: expected_block_sha256, stop `block-edited`
│       ├── note_actions.py, note_meta.py        # MODIFY
│       └── instructions_diff_*.py     # MODIFY: reconcile left-out and replaced actions
├── schemas/
│   ├── instructions.schema.json, suggestions-wire.schema.json, suggestions-doc.schema.json  # MODIFY
│   └── hashi-instructions.schema.json, hashi-suggestions-wire.schema.json                   # REPLACE from release
├── dot_claude/skills/periodic-review/SKILL.md  # MODIFY: the block-edited question (not eval-gated)
└── CHANGELOG.md                       # MODIFY: wire history
```

```
docs/
└── tomo/scripts/lib/                  # WHY pages for every new or changed file, among them
    └── guard_text.md, guard_state.md, source_baselines.md, review_block_log.md, review_block_edits.md, review_landed.md,
        tracker_values.md,
        relationship_lines.md, action_dependencies.md, left_out.md  # NEW
```

```
tests/
├── fixtures/052-guard-vectors/        # NEW: texts, trackers, lines; shared with Hashi
├── guard_vectors/texts.test.mjs       # NEW: the text vectors in Node
└── test_052_*.py                      # NEW: one file per library
```

### Interface Specifications

#### Interface Documentation References

`docs/instructions-json.md` is updated with the fields below. Its statement that Hashi ignores unknown fields is wrong and is corrected.

#### Data Storage Changes

`state/source-baselines.json` in the Tomo instance, next to `moc-squelch.json`:

```json
{
  "version": 1,
  "sources": {
    "100 Inbox/Schlaf.md": {
      "2026-12-27-120000-ab12": {"body_sha256": "<64 hex>", "read_at": "2026-12-27T12:00:03Z"}
    }
  }
}
```

A source that could not be read is stored with `"body_sha256": null`, which blocks its deletion. So is a source whose block between the first two `---` lines holds text instead of properties, with `"why": "text-at-top"`: that text is neither filed nor part of the hash.

`state/review-blocks.json` has the same form: target path → start marker → list of delivered hashes, newest first, at most 5.

Hashes, paths and times only. Written atomically, like the squelch registry. A path's runs older than 180 days are dropped on write.

#### Internal API Changes

```python
# lib/guard_text.py
def block_sha256(lines: Sequence[str]) -> str
def body_sha256(content: str) -> str              # canonical body, see Data Models

# lib/source_baselines.py
def record(client, run_id: str, paths: Iterable[str], registry: Path) -> list[str]   # paths not read
def lookup(registry: Path, path: str, run_ids: Iterable[str]) -> str | None
    # Runs without an entry for the path are ignored. None: no entry at all, a null entry, or different hashes.

# lib/tracker_values.py
def current_value(content: str, field: str, syntax: str, section: str | None) -> str | None  # "" = no value, None = field absent

# lib/relationship_lines.py
def find_line(content: str, marker: str) -> str | None        # without callout prefix and bullet, right-trimmed
def build(content, path, marker, *, add=(), remove=(), replace_all=None, resolve=None, config, next_id) -> tuple[dict | None, str | None]
    # (action, cause when left out). `add` appends, `remove` cuts one link each, `replace_all` sets the links.

# lib/action_dependencies.py
def annotate(actions: list[dict], occupied=()) -> None     # adds to depends_on, never replaces; `occupied`: places already taken in the vault
def withdraw(actions: list[dict], dropped_ids: set[str]) -> list[dict]     # to a fixpoint; returns what was withdrawn

# lib/left_out.py
def record(kind: str, note: str, field: str | None, cause: str, action_id: str | None, replaced_by: str | None = None, merged_into: str | None = None, source: str | None = None) -> dict

# lib/set_check.py
def require_deliverable(instruction_set: dict | str, script: str) -> None     # raises when Hashi would refuse the set

# lib/review_block_log.py
def remember(log: Path, target: str, start_marker: str, lines: Sequence[str]) -> None
def edited(log: Path, target: str, start_marker: str, lines: Sequence[str]) -> bool | None    # None: unknown
```

#### Application Data Models

**Instruction wire v5, additions.** "Required" applies to `schema_version` `"5"` only. In `"3"` and `"4"` the fields are optional and absent.

| Action | Field | Type | Required | Compared with |
|---|---|---|---|---|
| `add_relationship` | `expected_line` | string | yes | The marker line without callout prefix, bullet and trailing whitespace; marker included |
| `update_tracker` | `expected_value` | string | when `syntax` is not `checkbox` | The trimmed value; `""` for none |
| `replace_between_markers` | `expected_block_sha256` | 64 hex | yes | The lines between the markers |
| `delete_source` | `expected_body_sha256` | 64 hex | when `source_path` ends in `.md`, in any case (`.MD`) | The canonical body |
| `insert_under_marker` | `expected_absent_marker` | string | no | `find_line` finds no line for this marker, anywhere in the note: callout prefix and bullet stripped, frontmatter and code included |
| `link_to_moc` | `new_section` | string | no | Not a comparison: the heading to create or extend (ADR-4) |
| `link_to_moc`, `add_relationship`, `insert_under_marker`, `edit_frontmatter` | `depends_on` | array of ids | no | As on `delete_source` |
| every action kind | `dropped` | `true` | no | Written by Hashi only: the user dropped the change. Never together with `applied: true` |

**Canonical texts**

- **Block:** the lines between the markers, one trailing `\r` removed per line, joined with `\n`. Identical to `expected_section_sha256`.
- **Body:**
  1. Drop one leading U+FEFF. Turn `\r\n` into `\n`. Split on `\n` only.
  2. Remove the frontmatter: a first line that is exactly `---`, up to and including the next line that is exactly `---`. Without a closing line there is no frontmatter.
  3. On every line, strip trailing space, tab and `\r` (`[ \t\r]+$`), nothing else.
  4. Drop empty lines at the start and the end.
  5. Join with `\n`, encode as UTF-8 without Unicode normalisation, SHA-256, lowercase hex.

  The language's own `strip` functions are not used: Python's and JavaScript's differ on U+001C to U+001F, U+0085 and U+FEFF.

**Suggestions wire v4:** `daily_updates[].trackers[].current_value`, optional, `string | null`. `""` means no value, `null` means unknown, and an absent field means the document is from before the update. The Markdown shows ` (no value yet)` for `""`, so that it can be told apart too.

#### Integration Points

- **Hashi:** everything under "Consumer contract" below, by handoff.
- **Kokoro:** amendment of ADR-038, register rows in ADR-029 (C1 instruction wire, C10 contracts, and the suggestions wire), by handoff.

**Consumer contract (Hashi)**

1. Order inside an action: locate, then "already at the target" (done), then compare (refuse), then write. For `expected_absent_marker`, "block already present" comes first.
2. A refusal is a `failed` outcome whose reason names note, kind and field and says that it changed since Tomo read it. No values, no text.
3. **Changes by the same set.** For every pending expectation, Hashi evaluates before and after each action whether it holds. When it held before and not after, Hashi replaces it with the value found after. Replaced expectations are saved in the set together with the `applied` flags, so a second run knows them. The limits:
   - Only expectations of the **same set**. A second set applied together sees the first one's change as a conflict.
   - Directly around the handler. What a hook changes counts as an edit.
   - After a rename (`move_note`, `move_asset`, `create_moc`), only when before and after differ in link targets alone. An edit that arrives while the "Update links" dialog waits stays a conflict.
   - Never for `expected_absent_marker`.
   - Hashi re-reads only the notes an action can change; for `move_note`, `move_asset` and `create_moc` every note with a pending expectation.
   - "Link targets alone": the texts are equal once the whole inside of every `[[…]]`, `![[…]]` and `](…)` is replaced by a placeholder, alias included.
   - An expectation on a path that does not exist at the start is checked first directly after the action that creates it. No Tomo producer does this today.
   - Accepted residual (owner, 2026-12-27): an edit that lands on the same note between the read before and the read after a handler counts as the set's own change. The window is the handler's duration.
4. A refused action never satisfies a dependency. Neither does an action with `dropped: true`, in this and every later run; it is not attempted again. For the clean-up after a full apply, handled means `applied`, `skipped-already`, `dropped`, or withheld because a dependency was dropped; a source stays only when a `delete_source` names it and that deletion was not applied; every other source in `tomo.sources` is trashed as before, the suggestions document included (Hashi 0.36.0, Kokoro ADR-018 §4).
5. `new_section`: see ADR-4. The heading text is compared without its `#`s, trimmed, after `toLowerCase()`. "Already done" is checked only within that section. `anchor` and `placement` stay required and are used when the heading is not found. A new heading is always `##`. `placement: "inside"` cannot hold a new heading: when the heading is not found, Hashi reports `failed` and writes nothing (2026-12-28). Tomo never sends `inside` together with `new_section`; it sends `before`, and `after` at a `line` or `block` anchor (the last line or the last lines of the MOC), where the document promises the place at the end. Entries with `new_section` get smaller ids than every other `link_to_moc` of the set, also than the entries of an extended MOC, so a section is written before any other entry for the same MOC. Tomo places all entries of a set for one MOC together and checks the places on the set as Hashi applies it (`lib/moc_entry_place.py`, `lib/hashi_link.py`): no line of the MOC and no entry without a section ends up under the new heading. An entry without a section can also carry a `block` anchor with `after` (the last lines of the MOC). At a heading it is always `before`, or the section would take over that heading's entries. When no place is safe, `anchor.value` stays null and Hashi reports this one entry as failed.
6. "Apply anyway" stores the text just shown as the new expectation and runs this one action. The normal comparison then catches a change in between (F6-AC4). Its dependents wait for the next run of the set.
7. `delete_source` reads the file from disk directly before trashing it.
8. The comparison rule for each text stands under "Canonical texts" and in the shared vectors. The vectors decide.
9. An empty `marker` or `expected_absent_marker` breaks the schema (`minLength: 1`, every schema version), and Hashi refuses the whole set. Tomo treats an empty configured marker as not configured.

### Implementation Examples

#### Example: which state counts for a source (traced)

A source `Schlaf.md` is processed by run R1. H1 is the hash of the text the analyst read.

| Case | Registry | Text Pass 2 read | Body carried verbatim? | `expected_body_sha256` | At apply |
|---|---|---|---|---|---|
| Nothing edited | R1: H1 | H1 | either | H1 | deleted |
| Edited after the set was built | R1: H1 | H1 | either | H1 | body is H2 → kept |
| Edited between the passes, note template with the body | R1: H1 | H2 | yes | H2 | deleted; the new text is in the filed note |
| Edited between the passes, summary only | R1: H1 | H2 | no | H1 | body is H2 → kept |
| Tomo or a plugin wrote frontmatter | R1: H1 | H1 | either | H1 | deleted |
| No usable entry, body filed whole | – | H2 | yes | H2 | deleted; the text is in the filed note |
| No usable entry, not filed whole | – | H2 | no | none | no deletion in the set, "Not deleted" with the reason |
| Text instead of properties between the first two `---` lines, written before the set was built | any | any | either | none | no deletion in the set, "Not deleted" with the reason (written later: see Known Technical Issues) |
| Pass 2 could not read it, or an approved note of it was not made | any | – | – | none | no deletion in the set, "Not deleted" with the reason |

"Carried verbatim" means: the canonical body of at least one filed note of this source contains the lines of the source's canonical body, as whole lines and in one piece. An empty body is never "carried". Frontmatter and title do not count. A body carried verbatim counts even when Pass 1 has no entry, a null entry or differing hashes (ADR-8). A failed read in Pass 2, an approved note of the source that was not made, or text in the place of the properties outranks it.

#### Example: a tracker (traced)

Field `Schlaf`, proposal `6`.

| Daily note at Pass 1 | Shown | Ticked | `expected_value` | Daily note at apply | Result |
|---|---|---|---|---|---|
| `Schlaf:: 7` | `7` → `6` | no | – | – | no action |
| `Schlaf:: 7` | `7` → `6` | yes | `"7"` | `Schlaf:: 7` | 6 |
| `Schlaf:: 7` | `7` → `6` | yes | `"7"` | `Schlaf:: 8` | refused, 8 stays |
| no daily note | `6` (no value yet) | yes | `""` | `Schlaf::` | 6 |
| no daily note | `6` (no value yet) | yes | `""` | `Schlaf:: 0` | refused |
| `Schlaf:: 6` | not proposed | – | – | – | – |

#### Example: the set's own change (traced)

`I01 move_asset` renames `foto.png`. `I02 delete_source` for `Schlaf.md` expects H1; the note embeds the picture.

1. Before I01: the body hashes to H1. The expectation holds.
2. I01 runs. Obsidian rewrites the embed, or not, depending on the setting and the user's answer.
3. After I01: the body hashes to H3. It held before and does not now, so the expectation becomes H3.
4. I02 compares H3 with H3 and deletes.

Had the user edited the note earlier, the expectation would not have held at step 1. It would stay H1, and I02 is refused.

#### Test Examples as Interface Documentation

`tests/fixtures/052-guard-vectors/` (`texts.json`, `trackers.json`, `lines.json`) holds inputs and expected results for marker lines, tracker values, blocks and bodies, with CRLF, callout, bullet, empty and duplicate cases. Both repos run the same files.

## Runtime View

### Primary Flow

#### Primary Flow: `/inbox` from reading to applying

```mermaid
sequenceDiagram
    participant U as User
    participant P1 as Pass 1 scripts
    participant K as Kado
    participant P2 as Pass 2 scripts
    participant H as Hashi
    P1->>K: read every source of the run
    P1->>P1: record body hashes under the run id
    Note over P1: analysts read the sources
    P1->>K: read daily notes with tracker proposals
    P1->>U: suggestions, "7 → 6", not ticked
    U->>P2: approve
    P2->>K: read relationship targets and sources
    P2->>H: set with expectations and dependencies
    loop each action
        H->>H: dependency met? expectation holds?
        H->>H: write, or refuse this one action
    end
    H->>U: report; refused changes open in the Instruction Fixer
```

**Which sources.** `shared-ctx-builder.py` reads `routing-plan.json` beside its `--output`: `fresh_sources[].path` and `handled[].path` in the suggest flow, `force_atomic_items[].item_key` in the fan flow. Its call does not change. **Which run.** `suggestion-parser.py` emits `source_run_ids`, the run ids of the suggestions document and of a merged fan document, taken from the wire or the document's frontmatter.

The baseline is recorded before the analysts start. An edit made while they work counts as the user's edit: the safe direction.

**Relationship lines** are read in Pass 2, when Tomo builds the new line from the old one. The user approved a parent, not the old line, so this is the state the change is based on. An edit after that is refused.

### Error Handling

| Situation | Behaviour |
|---|---|
| Kado cannot read a source in Pass 1 | No baseline; the run goes on; no deletion later, unless a filed note holds the whole body Pass 2 read |
| Kado cannot read a source in Pass 2 | Today the body counts as empty. New: no deletion for it, with the reason |
| Registry missing or damaged | Treated as empty: no deletion unless a filed note holds the whole body, reported. Never a crash |
| Several runs contributed to one source with different hashes | No deletion unless a filed note holds the whole body, reported |
| Current tracker value unknown, or a document from before the update | Pass 2 reads it. No value: proceed. A value: leave the change out and say so |
| Relationship target not readable | Leave the change out and say so. No guess from an empty text |
| Marker line missing | ADR-7 |
| A suggestions document is approved after a newer Pass 1 replaced the files of the analysis | It is read by the files of its own run: its wire, and the record of its tag-handler groups in `tomo-tmp/`. What neither knows is left out and named |
| Hashi: expectation does not hold | This action is refused; dependents are skipped |
| Hashi: place not found | Failed as today |

| A tracker change is left out | Its action id stays in the `depends_on` of its source's deletion, which is therefore withdrawn and reported. The list never becomes empty: `[]` means "delete unconditionally" |
| Any action is withdrawn | `action_dependencies.withdraw` also withdraws what depends on it, until nothing changes, and reports each |

**Coverage check.** `instructions-diff` stops a run when an approved item has no action. Every action that is left out, or replaced by another kind (ADR-7), is recorded through `left_out`, stands in the set's `tomo` block, and is reconciled there. Only a pass that drops an action another one depends on needs a name in `WITHDRAWAL_GUARDS`; the gated evals list those names, so a new one means an edit there. The user sees them in the existing report lines ("Not deleted: …" and the unappliable changes), so no gated prose changes.

### Complex Logic

**One action per note and marker (F1-AC5).** `relationship_lines.build` receives everything approved for a note and marker and returns one action. Untouched links and plain text stay as they are.

| Producer | Operation |
|---|---|
| New MOC becomes parent, existing parent moves (rule 4.2) | `up::` `replace_all` with the new MOC; `related::` `add` the old one |
| New MOC beside the parent (4.5), or no parent yet (4.1, 4.4) | `add` |
| Garden: file an orphan | `add` |
| Garden: repoint a broken parent | `remove` the broken link, `add` the new one |
| Garden: remove a broken parent, together with one of the above | `remove`, in the same action |
| Garden: dead link on the marker line, together with one of the above | resolved in the same action; elsewhere in the note it stays `resolve_dead_link` |

Two new parents approved for one note: with several parents allowed, both are written. With `relationships.parent.multi: false`, the first is written and the other reported; this counts newly approved links only.

**A displaced parent is never lost (2026-12-29).** The `up::` action depends on the action that writes the old parent to `related::`. When `related::` has no certain place or takes no further link, the `up::` change is left out as well (`parent-cannot-move`).

**Deletion after a mixed source.** When a source fed a note and a daily entry, its deletion depends on the moves, the assets **and** the daily actions. Today the daily ones are missing. The audio file of a transcript depends on the transcript's deletion, so both stay or both go.

## Deployment View

### Single Application Deployment

`update-tomo` delivers the scripts and schemas. `state/` exists in every instance and is not overwritten. Every managed file with a changed content gets a new `# version:`.

### Multi-Component Coordination

1. Handoffs to Hashi and Kokoro after the ADRs are confirmed.
2. Hashi implements and releases. Its schema files become Tomo's vendored copies.
3. Tomo's libraries and baselines can be built before that. Everything that puts new fields on the wire waits for the release.
4. Kokoro records the amendment. Then Tomo merges.
5. The user applies waiting sets, updates Hashi, then Tomo.

Inbox notes read before the update have no baseline. Tomo deletes them only when a filed note holds the whole text; it keeps the others and says so. The release notes mention it.

---

## Cross-Cutting Concepts

### Pattern Documentation

- Fingerprints: spec 051 ADR-2.
- Local state with atomic writes: `lib/squelch.py`.
- "Not deleted" reports: spec 036.
- Pure mirrors of Hashi's text rules with shared vectors: `lib/hashi_anchor.py`.

### User Interface & UX

**Suggestions document.** The line keeps its form and gets a suffix, so older documents still parse:

```markdown
- **Schlaf** → `6` (currently `7`)
  - Reason: …
  - [ ] Accept
```

Unknown values read `(current value unknown)`. Without a current value there is no suffix.

**Hashi.** The Suggestions Editor shows `7 → 6`. After a refusal, the Instruction Fixer shows the current text and the proposal with "Apply anyway" and "Drop". For a deletion, the proposal is the deletion and the current text is the note's body, because the set holds only a fingerprint. Layout and wording are Hashi's.

### System-Wide Patterns

- **Security and privacy:** the registry holds no text. The reducer reads tracker values by script; they reach the model only if it opens the suggestions document. `PRIVACY.md` names the new reads and values.
- **Logging:** new log lines name path, kind and field. The checks this spec adds to `instructions-dryrun.py` print no expectation; the older lines for `edit_frontmatter` and `replace_section` keep their form (specs 032, 051).
- **Performance:** one more full read per source and per daily note in Pass 1, one per relationship target in `/garden-audit` sets. Kado's limit of 20 calls per 5 seconds applies; the client's retry handles it.

## Architecture Decisions

- [x] **ADR-1: Expectations are required fields in v5.** Table under Application Data Models.
  - Rationale: a producer cannot forget the check. Short values as text allow a useful comparison; longer texts leave only a hash.
  - Trade-offs: sets with these actions from before the update are refused as a whole; Hashi and Tomo must be updated one after the other.
  - User confirmed: yes (2026-12-27)
- [x] **ADR-2: Source baselines live in `state/source-baselines.json`, recorded by `shared-ctx-builder.py`.**
  - Rationale: the script runs before every analyst in both Pass 1 flows, knows the run id and has a Kado client, so no gated file changes. One place covers tag-handler sources too.
  - Trade-offs: a new instance has no baselines and deletes only what it filed whole or read itself. The script gets a second duty, kept to one library call.
  - User confirmed: yes (2026-12-27)
- [x] **ADR-3: Hashi carries expectations along while a set runs, and saves them with the `applied` flags.**
  - Rationale: works for every kind of own change, link rewrites included, and never hides a user's edit. Measured: the text is final when the rename returns.
  - Alternatives: skipping touched notes would lose user edits; changing the order is impossible, because moves must come first.
  - Trade-offs: extra reads per action in Hashi, limited to notes with a pending expectation.
  - User confirmed: yes (2026-12-27)
- [x] **ADR-4: One `link_to_moc` per note, with `new_section`; `depends_on` on every action that needs a filed note.**
  - Behaviour: Hashi looks for a heading with this text at any level, ignoring case, and takes the first. When it exists, the entry goes after the last list item of the text directly below it, before any sub-heading or callout; without a list, directly under the heading. Otherwise Hashi writes `## <text>`, a blank line, the entry and a blank line at the action's anchor.
  - Example: a new section above a footer callout. The first entry creates it before the footer. The second goes after the first entry, not after the footer. The order is the order of the ids.
  - Tomo retires `_merge_new_section_links`, `_serialize_new_sections` and `_rewrite_existing_section_anchors`.
  - Rationale: one failed move costs one entry. A shared action would be marked done as a whole, and the missing entry never retried.
  - Trade-offs: a new ability in Hashi; Tomo's coverage check and Markdown view change where they counted merged bullets.
  - User confirmed: yes (2026-12-27)
- [x] **ADR-5: Current tracker values are read in the reducer and travel as optional `current_value`.** The suggestions wire stays `"4"`.
  - Rationale: the daily notes are already probed there; the user sees the value where they decide.
  - Trade-offs: Hashi must ship the field before Tomo sends it, as with v5.
  - User confirmed: yes (2026-12-27)
- [x] **ADR-6: Refusals are decided in Hashi's Instruction Fixer**, which gains "Apply anyway" and "Drop" and can run a single action.
  - Rationale: the Fixer already edits actions of a set. No second screen.
  - Trade-offs: the largest piece of work in Hashi in this spec.
  - User confirmed: yes (2026-12-27)
- [x] **ADR-7: A missing `up::` or `related::` line is inserted only where the place is certain.**
  - Configured position `connect_callout` and the note has a `[!connect]` callout: `insert_under_marker` inside it, with `expected_absent_marker`. Position `frontmatter`: `edit_frontmatter` with `expected_absent`. Anything else: left out and reported.
  - Rationale: today Tomo sends `add_relationship`, which always fails without the line. Asking for a place belongs to `/connect`.
  - Trade-offs: some notes still get no line, but now the user learns why.
  - User confirmed: yes (2026-12-27)
- [x] **ADR-8: The body Pass 2 read counts as the source's state only when a filed note contains it verbatim.** Otherwise the Pass 1 baseline counts.
  - Rationale: a summary made from the older text does not carry a later addition.
  - Trade-offs: a template that changes the body, for example by moving attachments, falls back to the stricter Pass 1 state.
  - User confirmed: yes (2026-12-27)

- [x] **ADR-9: `/review` notices edited blocks and asks.** It remembers the hash of each block it delivered. When the block in the note matches none of them, the plan stops with `block-edited` and the choices keep and replace.
  - Rationale: the expectation in the set only covers edits after the run. The question reuses the stop mechanism for moved or broken blocks. The "Tomo Review" section is treated the same way. When its text is kept but sections send their items there, a second stop `items-without-place` lists them, so that no approved item is dropped unsaid.
  - Trade-offs: a block delivered before the update, or from another Tomo instance, is unknown and leads to one question.
  - User confirmed: yes (2026-12-27)

---

## Quality Requirements

- **Protection:** 0 overwritten or deleted user edits in the tests of all four kinds, in both repos.
- **No needless refusal:** 0 refusals in the live walk without a user edit, with the link setting on and off.
- **Coverage of the guards:** 100 % of v5 sets from all producers pass the dry-run with the required fields.
- **Privacy:** 0 values or note text in stderr, the run log and `state/`, by test.
- **Kado load:** at most one additional full read per source, daily note and relationship target.

## Acceptance Criteria

Every PRD criterion has one owner. "Hashi" criteria are proven by its tests; Tomo proves that the set carries what they need.

| Criterion | Owner | Realised by |
|---|---|---|
| F1-AC1, F1-AC2 | Hashi | `expected_line` |
| F1-AC3 | Hashi | `expected_absent_marker` |
| F1-AC4, F1-AC5 | `relationship_lines` | leave out and report; one action per note and marker |
| F2-AC1, F2-AC3, F2-AC4 | `suggestions-reducer` | `tracker_values`, `current_value`, suffix; the editor view is Hashi's |
| F2-AC2 | `render_inbox_actions` | existing accept filter |
| F2-AC5, F2-AC6, F2-AC7 | Hashi | `expected_value` |
| F2-AC8 | `tracker_expectations` | conflicting proposals left out and reported through `left_out`; the source is kept |
| F3-AC1, F3-AC2 | Hashi | `expected_block_sha256` |
| F3-AC3, F3-AC4 | `review_section_plan` | ADR-9, `review_block_log` |
| F4-AC1 to F4-AC4 | Hashi | `expected_body_sha256` on the canonical body |
| F4-AC5 | `certain_deletions` | ADR-2, ADR-8 |
| F4-AC6 | `certain_deletions` | same check on all four sites |
| F4-AC7 | `source_baselines` | no baseline, no deletion |
| F5-AC1 | Hashi | per-action outcome |
| F5-AC2 | `render_source_actions` | deletion depends on moves, assets and daily actions; Hashi already honours it |
| F5-AC3 | Hashi | `depends_on` set by `action_dependencies` |
| F5-AC4, F5-AC5 | Hashi | `new_section` with one action per note |
| F5-AC6 | Hashi | ADR-3 |
| F6-AC1 to F6-AC7 | Hashi | ADR-6, `dropped`, the consumer contract |
| F7-AC1 | `lib/set_check.py` | required fields per kind, asked before every write of a set |
| F7-AC2 to F7-AC4 | Hashi | schema rule for `"5"`; closed schema in 0.35.0 |
| F7-AC5 | release notes | both repos; wording pinned by a test in Tomo |
| F8-AC1 to F8-AC3 | documentation | `docs/workflows/`, `docs/troubleshooting.md`, `PRIVACY.md` |

## Risks and Technical Debt

### Known Technical Issues

- **Accepted gap:** text written between the first two `---` lines of a source after the set was built is deleted with the source. The canonical body leaves that place out, so Hashi's comparison does not see it. Until the set is written, Tomo looks at every source it is about to delete, in `/inbox` and in `/note`; `/amend` and `/review` delete none. Closing the rest needs a change of the shared fingerprint in both repos.
- `add_relationship` for a note without the line always fails today. ADR-7 ends that.
- `read_note_body` returns an empty text when Kado fails, and the run goes on. The deletion that follows would lose the note. The new check on a missing read ends that.
- An entry in the daily log can also point to the wrong note when a move fails (`update_log_link`). The PRD covers MOC entries only. The backlog entry comes with T4.3.
- Hashi's `edit_frontmatter` puts values into its reasons today. Named in the handoff, not part of this spec.

### Technical Debt

- `suggestions-reducer.py` (2999 lines), `render_md.py` (1412), `instruction-render.py` (1272) and `shared-ctx-builder.py` (992) are over the size guidance. New logic goes into the new libraries; the files get calls only.

### Implementation Gotchas

- Fill `depends_on` when the action list is complete and before any pass that withdraws actions. Spec 036 names the ordering bug this avoids.
- A `depends_on` works only on an action that runs earlier in Hashi's kind order. Moves and new MOCs do. A deletion that depends on another deletion needs the smaller id.
- `{{body}}` survives rendering unchanged; rewriting an attachment embed does not, and then ADR-8 falls back to the Pass 1 state.
- Action ids are given at build time and not renumbered. Without merging, more `link_to_moc` ids appear; golden files change.
- Tomo's own templates hold two `[!connect]` callouts (navigation, then categories). Hashi's callout anchor takes the first, which is the right one; the vectors pin it.
- `tracker_values` must follow Hashi's priority: a line of its own, then `[field:: x]`, then `(field:: x)`; first match only.
- Obsidian matches the frontmatter fence as `---`; a CRLF note needs the line-end step first.
- Tomo's `_compute_checksum` in triage and `body_after_frontmatter` follow other rules (`strip`, `splitlines`). Do not reuse it.

## Glossary

### Domain Terms

| Term | Definition |
|---|---|
| Refused | A change not made because the place differs from what the approval was based on |
| Baseline | What Tomo read of a source when it analysed it, kept as a hash |
| MOC | Map of Content: a note that lists other notes |

### Technical Terms

| Term | Definition |
|---|---|
| Expectation | The field of an action that says what Tomo read |
| Marker line | The first line of a note that starts with `up::` or `related::` |
| Pass 1, Pass 2 | `/inbox`: making suggestions, then building the instruction set |

### API/Interface Terms

| Term | Definition |
|---|---|
| Instruction wire | The JSON set Hashi applies, `schema_version` `"5"` |
| Suggestions wire | The JSON twin of the suggestions document, `schema_version` `"4"` |
