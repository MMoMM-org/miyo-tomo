---
title: "Applying a set never overwrites what the user changed since"
status: draft
version: "1.0"
---

# Solution Design Document

## Validation Checklist

### CRITICAL GATES (Must Pass)

- [x] All required sections are complete
- [x] No [NEEDS CLARIFICATION] markers remain
- [x] Architecture pattern is clearly stated with rationale
- [ ] **All architecture decisions confirmed by user**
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
| adrs | ADR-1 to ADR-8 |
| nextSteps | Confirm the ADRs, send the Hashi and Kokoro handoffs, decompose |

---

## Constraints

- **CON-1:** Python 3 standard library only in `tomo/scripts`. No new dependency.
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
  why: "43 criteria; this document assigns each to one owner"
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
- **Key Decisions:** ADR-1 to ADR-8.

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
    note[note-instructions] --> gt
    rev[review_section_plan] --> gt
    bl --> gt
    ren --> set[(instruction set v5)]
    dry[instructions-dryrun] --> set
```

| Component | Status | Responsibility |
|---|---|---|
| `lib/guard_text.py` | new | The canonical texts and their SHA-256: block and note body. Pure |
| `lib/source_baselines.py` | new | Records and looks up what a run read of each inbox source |
| `lib/tracker_values.py` | new | Finds a tracker's current value as Hashi does. Pure |
| `lib/relationship_lines.py` | new | Finds a marker line as Hashi does; builds the one action per note and marker. Pure |
| `lib/action_dependencies.py` | new | Sets `depends_on` for actions that need a moved or created note. Pure |
| Existing producers | modified | Call the libraries; keep their own logic |
| `instructions-dryrun.py` | modified | Rejects a v5 set without the required expectations |

### Directory Map

```
tomo/
├── scripts/
│   ├── shared-ctx-builder.py          # MODIFY: record baselines (one call)
│   ├── suggestions-reducer.py         # MODIFY: read trackers' current values, render them
│   ├── instruction-render.py          # MODIFY: pass baselines and carried bodies to the builders
│   ├── instructions-dryrun.py         # MODIFY: required expectations
│   ├── note-instructions.py           # MODIFY: body hash at `new`, in meta.json
│   └── lib/
│       ├── guard_text.py              # NEW
│       ├── source_baselines.py        # NEW
│       ├── tracker_values.py          # NEW
│       ├── relationship_lines.py      # NEW
│       ├── action_dependencies.py     # NEW
│       ├── daily_updates_doc.py       # MODIFY: parse the current value
│       ├── render_up_preservation.py  # MODIFY: through relationship_lines
│       ├── render_garden_actions.py   # MODIFY: read the note, same builder
│       ├── render_moc_actions.py      # MODIFY: new_section stays on the action
│       ├── render_resolve.py          # MODIFY: drop merge and serialise of new sections
│       ├── render_inbox_actions.py    # MODIFY: expected_value
│       ├── render_source_actions.py   # MODIFY: expected_body_sha256 or no deletion
│       ├── render_md.py               # MODIFY: group bullets of one new section
│       ├── review_section_plan.py     # MODIFY: expected_block_sha256
│       ├── note_actions.py, note_meta.py        # MODIFY
│       └── instructions_diff_*.py     # MODIFY where merged bullets were counted
├── schemas/
│   ├── instructions.schema.json, suggestions-wire.schema.json, suggestions-doc.schema.json  # MODIFY
│   └── hashi-instructions.schema.json, hashi-suggestions-wire.schema.json                   # REPLACE from release
└── CHANGELOG.md                       # MODIFY: wire history
docs/tomo/scripts/…                    # WHY pages for every new or changed file
tests/fixtures/052-guard-vectors.json  # NEW: shared with Hashi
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

Hashes, paths and times only. Written atomically, like the squelch registry. A path's runs older than 180 days are dropped on write.

#### Internal API Changes

```python
# lib/guard_text.py
def block_sha256(lines: Sequence[str]) -> str
def body_sha256(content: str) -> str              # canonical body, see Data Models

# lib/source_baselines.py
def record(client, run_id: str, paths: Iterable[str], registry: Path) -> list[str]   # paths not read
def lookup(registry: Path, path: str, run_ids: Iterable[str]) -> str | None          # None: missing or not unanimous

# lib/tracker_values.py
def current_value(content: str, field: str, syntax: str, section: str | None) -> str | None  # "" = no value, None = field absent

# lib/relationship_lines.py
def find_line(content: str, marker: str) -> str | None        # without callout prefix and bullet, right-trimmed
def build(content, path, marker, links, config, next_id) -> tuple[dict | None, str | None]    # (action, reason left out)

# lib/action_dependencies.py
def annotate(actions: list[dict]) -> None
```

#### Application Data Models

**Instruction wire v5, additions.** "Required" applies to `schema_version` `"5"` only. In `"3"` and `"4"` the fields are optional and absent.

| Action | Field | Type | Required | Compared with |
|---|---|---|---|---|
| `add_relationship` | `expected_line` | string | yes | The marker line without callout prefix, bullet and trailing whitespace; marker included |
| `update_tracker` | `expected_value` | string | when `syntax` is not `checkbox` | The trimmed value; `""` for none |
| `replace_between_markers` | `expected_block_sha256` | 64 hex | yes | The lines between the markers |
| `delete_source` | `expected_body_sha256` | 64 hex | when `source_path` ends in `.md` | The canonical body |
| `insert_under_marker` | `expected_absent_marker` | string | no | No line in the body starts with this marker |
| `link_to_moc` | `new_section` | string | no | Not a comparison: the heading to create or extend (ADR-4) |
| `link_to_moc`, `add_relationship`, `insert_under_marker`, `edit_frontmatter` | `depends_on` | array of ids | no | As on `delete_source` |

**Canonical texts**

- **Block:** the lines between the markers, one trailing `\r` removed per line, joined with `\n`. Identical to `expected_section_sha256`.
- **Body:**
  1. Turn `\r\n` into `\n`.
  2. Remove the frontmatter: a first line `---` up to and including the next line `---`. Without a closing line there is no frontmatter.
  3. Remove trailing whitespace on every line.
  4. Remove blank lines at the start and the end.
  5. SHA-256 of the UTF-8 text, lowercase hex.

**Suggestions wire v4:** `daily_updates[].trackers[].current_value`, optional, `string | null`. `""` means no value, `null` means unknown.

#### Integration Points

- **Hashi:** everything under "Consumer contract" below, by handoff.
- **Kokoro:** amendment of ADR-038, register rows in ADR-029 (C1 instruction wire, C10 contracts, and the suggestions wire), by handoff.

**Consumer contract (Hashi)**

1. Order inside an action: locate, then "already at the target" (done), then compare (refuse), then write. For `expected_absent_marker`, "block already present" comes first.
2. A refusal is a `failed` outcome whose reason names note, kind and field and says that it changed since Tomo read it. No values, no text.
3. **Changes by the same set.** For every pending expectation, Hashi evaluates before and after each action whether it holds. When it held before and not after, Hashi replaces it with the value found after. Replaced expectations are saved in the set together with the `applied` flags, so a second run knows them.
4. A dropped or refused action never satisfies a dependency.
5. `new_section`: see ADR-4.
6. "Apply anyway" stores the text just shown as the new expectation and runs this one action. The normal comparison then catches a change in between (F6-AC4).
7. `delete_source` reads the file from disk directly before trashing it.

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
| No entry, or Pass 2 could not read it | – | – | – | none | no deletion in the set, "Not deleted" with the reason |

"Carried verbatim" means: every rendered note of this source contains the body Pass 2 read as one piece. With several notes from one source, one that contains it is enough.

#### Example: a tracker (traced)

Field `Schlaf`, proposal `6`.

| Daily note at Pass 1 | Shown | Ticked | `expected_value` | Daily note at apply | Result |
|---|---|---|---|---|---|
| `Schlaf:: 7` | `7` → `6` | no | – | – | no action |
| `Schlaf:: 7` | `7` → `6` | yes | `"7"` | `Schlaf:: 7` | 6 |
| `Schlaf:: 7` | `7` → `6` | yes | `"7"` | `Schlaf:: 8` | refused, 8 stays |
| no daily note | `6` | yes | `""` | `Schlaf::` | 6 |
| no daily note | `6` | yes | `""` | `Schlaf:: 0` | refused |
| `Schlaf:: 6` | not proposed | – | – | – | – |

#### Example: the set's own change (traced)

`I01 move_asset` renames `foto.png`. `I02 delete_source` for `Schlaf.md` expects H1; the note embeds the picture.

1. Before I01: the body hashes to H1. The expectation holds.
2. I01 runs. Obsidian rewrites the embed, or not, depending on the setting and the user's answer.
3. After I01: the body hashes to H3. It held before and does not now, so the expectation becomes H3.
4. I02 compares H3 with H3 and deletes.

Had the user edited the note earlier, the expectation would not have held at step 1. It would stay H1, and I02 is refused.

#### Test Examples as Interface Documentation

`tests/fixtures/052-guard-vectors.json` holds inputs and expected results for marker lines, tracker values, blocks and bodies, with CRLF, callout, bullet, empty and duplicate cases. Both repos run the same file.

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

The baseline is recorded before the analysts start. An edit made while they work counts as the user's edit: the safe direction.

**Relationship lines** are read in Pass 2, when Tomo builds the new line from the old one. The user approved a parent, not the old line, so this is the state the change is based on. An edit after that is refused.

### Error Handling

| Situation | Behaviour |
|---|---|
| Kado cannot read a source in Pass 1 | No baseline; the run goes on; no deletion later |
| Kado cannot read a source in Pass 2 | Today the body counts as empty. New: no deletion for it, with the reason |
| Registry missing or damaged | Treated as empty: no deletion, reported. Never a crash |
| Several runs contributed to one source with different hashes | No deletion, reported |
| Current tracker value unknown, or a document from before the update | Pass 2 reads it. No value: proceed. A value: leave the change out and say so |
| Relationship target not readable | Leave the change out and say so. No guess from an empty text |
| Marker line missing | ADR-7 |
| Hashi: expectation does not hold | This action is refused; dependents are skipped |
| Hashi: place not found | Failed as today |

All "left out" cases use the existing report lines ("Not deleted: …" and the unappliable relationships), so no runtime prose changes.

### Complex Logic

**One action per note and marker (F1-AC5).** `relationship_lines.build` receives all approved links for a note and marker. It keeps existing links in order, appends new ones, and drops duplicates. When the configuration allows one parent only (`relationships.parent.multi: false`) and two are approved, it uses the first and reports the other. Plain text on the line stays.

## Deployment View

### Single Application Deployment

`update-tomo` delivers the scripts and schemas. `state/` exists in every instance and is not overwritten. Every managed file with a changed content gets a new `# version:`.

### Multi-Component Coordination

1. Handoffs to Hashi and Kokoro after the ADRs are confirmed.
2. Hashi implements and releases. Its schema files become Tomo's vendored copies.
3. Tomo's libraries and baselines can be built before that. Everything that puts new fields on the wire waits for the release.
4. Kokoro records the amendment. Then Tomo merges.
5. The user applies waiting sets, updates Hashi, then Tomo.

Inbox notes read before the update have no baseline. Tomo keeps them and says so; the release notes mention it.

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
- **Logging:** new log lines name path, kind and field. `instructions-dryrun.py` does not print expectations.
- **Performance:** one more full read per source and per daily note in Pass 1, one per relationship target in `/garden-audit` sets. Kado's limit of 20 calls per 5 seconds applies; the client's retry handles it.

## Architecture Decisions

- [ ] **ADR-1: Expectations are required fields in v5.** Table under Application Data Models.
  - Rationale: a producer cannot forget the check. Short values as text allow a useful comparison; longer texts leave only a hash.
  - Trade-offs: sets with these actions from before the update are refused as a whole; Hashi and Tomo must be updated one after the other.
  - User confirmed: _pending_
- [ ] **ADR-2: Source baselines live in `state/source-baselines.json`, recorded by `shared-ctx-builder.py`.**
  - Rationale: the script runs before every analyst in both Pass 1 flows, knows the run id and has a Kado client, so no gated file changes. One place covers tag-handler sources too.
  - Trade-offs: a new instance has no baselines and deletes nothing it did not read itself. The script gets a second duty, kept to one library call.
  - User confirmed: location yes (2026-12-27); recording place _pending_
- [ ] **ADR-3: Hashi carries expectations along while a set runs, and saves them with the `applied` flags.**
  - Rationale: works for every kind of own change, link rewrites included, and never hides a user's edit. Measured: the text is final when the rename returns.
  - Alternatives: skipping touched notes would lose user edits; changing the order is impossible, because moves must come first.
  - Trade-offs: extra reads per action in Hashi, limited to notes with a pending expectation.
  - User confirmed: _pending_
- [ ] **ADR-4: One `link_to_moc` per note, with `new_section`; `depends_on` on every action that needs a filed note.**
  - Behaviour: when the MOC has a `##` heading with this text, the entry goes to the end of that section. Otherwise Hashi writes heading, blank line and entry at the action's anchor. Tomo stops merging bullets.
  - Rationale: one failed move costs one entry. A shared action would be marked done as a whole, and the missing entry never retried.
  - Trade-offs: a new ability in Hashi; Tomo's coverage check and Markdown view change where they counted merged bullets.
  - User confirmed: _pending_
- [ ] **ADR-5: Current tracker values are read in the reducer and travel as optional `current_value`.** The suggestions wire stays `"4"`.
  - Rationale: the daily notes are already probed there; the user sees the value where they decide.
  - Trade-offs: Hashi must ship the field before Tomo sends it, as with v5.
  - User confirmed: format yes (2026-12-27); place _pending_
- [ ] **ADR-6: Refusals are decided in Hashi's Instruction Fixer**, which gains "Apply anyway" and "Drop" and can run a single action.
  - Rationale: the Fixer already edits actions of a set. No second screen.
  - Trade-offs: the largest piece of work in Hashi in this spec.
  - User confirmed: decision in Hashi yes (2026-12-27); Fixer as the place _pending_
- [ ] **ADR-7: A missing `up::` or `related::` line is inserted only where the place is certain.**
  - Configured position `connect_callout` and the note has a `[!connect]` callout: `insert_under_marker` inside it, with `expected_absent_marker`. Position `frontmatter`: `edit_frontmatter` with `expected_absent`. Anything else: left out and reported.
  - Rationale: today Tomo sends `add_relationship`, which always fails without the line. Asking for a place belongs to `/connect`.
  - Trade-offs: some notes still get no line, but now the user learns why.
  - User confirmed: _pending_
- [ ] **ADR-8: The body Pass 2 read counts as the source's state only when a filed note contains it verbatim.** Otherwise the Pass 1 baseline counts.
  - Rationale: a summary made from the older text does not carry a later addition.
  - Trade-offs: a template that changes the body, for example by moving attachments, falls back to the stricter Pass 1 state.
  - User confirmed: _pending_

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
| F2-AC8 | `render_inbox_actions` | conflicting proposals dropped and reported |
| F3-AC1, F3-AC2 | Hashi | `expected_block_sha256` |
| F4-AC1 to F4-AC4 | Hashi | `expected_body_sha256` on the canonical body |
| F4-AC5 | `render_source_actions` | ADR-2, ADR-8 |
| F4-AC6 | `render_source_actions` | same check on all four sites |
| F4-AC7 | `source_baselines` | no baseline, no deletion |
| F5-AC1, F5-AC2 | Hashi | per-action outcome; existing `depends_on` |
| F5-AC3 | Hashi | `depends_on` set by `action_dependencies` |
| F5-AC4, F5-AC5 | Hashi | `new_section` with one action per note |
| F5-AC6 | Hashi | ADR-3 |
| F6-AC1 to F6-AC7 | Hashi | ADR-6 and the consumer contract |
| F7-AC1 | `instructions-dryrun` | required fields per kind |
| F7-AC2 to F7-AC4 | Hashi | schema rule for `"5"`; closed schema in 0.35.0 |
| F7-AC5 | release notes | both repos; wording pinned by a test in Tomo |
| F8-AC1 to F8-AC3 | documentation | `docs/workflows/`, `docs/troubleshooting.md`, `PRIVACY.md` |

## Risks and Technical Debt

### Known Technical Issues

- `add_relationship` for a note without the line always fails today. ADR-7 ends that.
- `read_note_body` returns an empty text when Kado fails, and the run goes on. The deletion that follows would lose the note. The new check on a missing read ends that.
- An entry in the daily log can also point to the wrong note when a move fails (`update_log_link`). The PRD covers MOC entries only. Logged in the backlog.
- Hashi's `edit_frontmatter` puts values into its reasons today. Named in the handoff, not part of this spec.

### Technical Debt

- `suggestions-reducer.py` (2999 lines), `render_md.py` (1412), `instruction-render.py` (1272) and `shared-ctx-builder.py` (992) are over the size guidance. New logic goes into the new libraries; the files get calls only.

### Implementation Gotchas

- Fill `depends_on` when the action list is complete and before any pass that withdraws actions. Spec 036 names the ordering bug this avoids.
- Withdrawing a move must also withdraw what now depends on a missing id, or Hashi withholds it with no reason the user understands.
- Action ids are given at build time and not renumbered. Without merging, more `link_to_moc` ids appear; golden files change.
- Tomo's own templates hold two `[!connect]` callouts (navigation, then categories). Hashi's callout anchor takes the first, which is the right one; the vectors pin it.
- `tracker_values` must follow Hashi's priority: a line of its own, then `[field:: x]`, then `(field:: x)`; first match only.
- Obsidian matches the frontmatter fence as `---`; a CRLF note needs the line-end step first.
- Tomo's `_compute_checksum` in triage is a different hash (no whitespace rules). Do not reuse it.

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
