---
title: "/connect: give a note its parent, related notes, tags and a place in a MOC"
status: approved
version: "1.2"
date: "2027-01-01"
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
- [x] Implementation examples use actual field names, verified against the wire schema
- [x] Complex logic includes traced walkthroughs with example data

---

## Output Schema

### SDD Status Report

| Field | Value |
|-------|-------|
| specId | 053-note-connect |
| architecture | see below |
| sections | all COMPLETE |
| adrs | ADR-1 to ADR-11 CONFIRMED |
| nextSteps | Decomposition |

### ArchitectureSummary

| Field | Value |
|-------|-------|
| pattern | Script-owned lifecycle over a list of independent items; the model only picks, scripts check, number, build and deliver |
| keyComponents | `connect-instructions.py`, `lib/connect_*` (note state, places, MOC, related, tags, picks, build, items, set), skill `note-connect` |
| externalIntegrations | Kado (read notes, frontmatter, graph, search; write new inbox files); Hashi ≥ 0.36.0 (wire v5, unchanged) |

### ADRStatus

| ID | Name | Status |
|----|------|--------|
| ADR-1 | Own script and stage, shared library for `/connect` and `/note` | CONFIRMED 2027-01-01 |
| ADR-2 | The model writes picks, the script builds everything else | CONFIRMED 2027-01-01 |
| ADR-3 | Related notes come from the MOC section and from shared tags | CONFIRMED 2027-01-01 |
| ADR-4 | A missing line goes directly below a heading the user names | CONFIRMED 2027-01-01 |
| ADR-5 | The place in use wins; two filled places are reported, not changed | CONFIRMED 2027-01-01 |
| ADR-6 | Each item carries its own basis and is checked alone | CONFIRMED 2027-01-01 |
| ADR-7 | Property values come from Kado's frontmatter read and must agree with the text | CONFIRMED 2027-01-01 |
| ADR-8 | `/note` writes into the draft text; only the MOC entry is an action | CONFIRMED 2027-01-01 |
| ADR-9 | "Already listed" is told by Kado's link graph and by the text | CONFIRMED 2027-01-01 |
| ADR-10 | Own MOC context file; the builder's MOC and tag parts move to the library | CONFIRMED 2027-01-01 |
| ADR-11 | A set that may have landed is finished as built, never rebuilt | CONFIRMED 2027-01-01 |

---

## Constraints

- **CON-1:** Python 3 in `tomo/scripts`, no new dependency. PyYAML is there already.
- **CON-2:** Runtime prose in `tomo/dot_claude` holds imperatives only. The reason for each decision goes to `docs/tomo/<mirrored-path>.md` first. Managed files bump `# version:`. Skill files are authored through `tcs-helper:skill-author`.
- **CON-3:** No eval-gated file is touched: `synthesis-conductor.md`, `suggestion-conductor.md`, `suggest-handling/SKILL.md`, `inbox.md`, `settings.json`. The permission `Bash(python3 scripts/*.py*)` covers the new script.
- **CON-4:** Tomo writes only new files at the top level of the inbox, through Kado.
- **CON-5:** stdout fields that carry user text are named one by one in the privacy test. stderr carries problem classes only.
- **CON-6:** The instruction wire stays v5, both schema files stay as they are. Hashi 0.36.0 or later.
- **CON-7:** Hashi's executors set the limits: the same marker or property must not be changed by two actions of one set; `edit_frontmatter` replaces the whole value and compares deep-equal and order-sensitive; `link_to_moc` has no guard of its own.
- **CON-8:** Live checks run on `tomo-instance` with the test vault, started by the owner.

## Implementation Context

### Required Context Sources

#### Documentation Context
```yaml
- doc: docs/XDD/specs/053-note-connect/requirements.md
  relevance: HIGH
  why: "The criteria this design traces"
- doc: docs/XDD/specs/051-note-amend/solution.md
  relevance: HIGH
  why: "Lifecycle, view, privacy test and delivery this design mirrors"
- doc: docs/XDD/specs/052-v5-stale-write-guards/solution.md
  relevance: HIGH
  why: "Expectations per action, ADR-4 (MOC entry places), ADR-7 (missing lines)"
- doc: docs/XDD/specs/040-relevant-mocs-per-item/solution.md
  relevance: MEDIUM
  why: "MOC names first, details of at most six: reused for the choice by meaning"
- doc: docs/XDD/specs/044-note-from-template/solution.md
  relevance: HIGH
  why: "The /note lifecycle that step 2 extends"
```

#### Code Context
```yaml
- file: tomo/scripts/amend-instructions.py, tomo/scripts/lib/amend_meta.py, tomo/scripts/lib/amend_set.py
  relevance: HIGH
  why: "Template for the CLI, the stage state, the view and the set envelope"
- file: tomo/scripts/lib/relationship_lines.py
  relevance: HIGH
  why: "build(): append, replace, fill and missing line in the callout; find_line, links_on"
- file: tomo/scripts/lib/relationship_producers.py
  relevance: HIGH
  why: "relationships_of: markers, position, separator and multi of the vault"
- file: tomo/scripts/lib/moc_entry_place.py, tomo/scripts/lib/new_section_place.py, tomo/scripts/lib/hashi_link.py
  relevance: HIGH
  why: "place_entries gives the anchor; hashi_link.apply shows the exact line before approval"
- file: tomo/scripts/shared-ctx-builder.py, tomo/scripts/read-shared-ctx.py
  relevance: HIGH
  why: "build_mocs, assign_names, build_tag_prefixes; --moc-names and --mocs-from"
- file: tomo/scripts/lib/staged_delivery.py, tomo/scripts/lib/landed_set.py, tomo/scripts/lib/set_check.py
  relevance: HIGH
  why: "Write, resume and check a set"
- file: tomo/scripts/lib/vault_paths.py, tomo/scripts/lib/basename_census.py, tomo/scripts/lib/source_link.py
  relevance: HIGH
  why: "path_key, exact names, namesakes, [[path|name]]"
- file: tomo/scripts/note-instructions.py, tomo/scripts/lib/note_actions.py, tomo/scripts/lib/note_meta.py
  relevance: HIGH
  why: "Changed in step 2 (Feature 10)"
- file: tomo/dot_claude/skills/tomo-note-view/hooks/register.tsx
  relevance: MEDIUM
  why: "VIEW_PATHS needs the third view"
- file: /Volumes/Moon/Coding/MiYo/Hashi/src/actions/editFrontmatter.ts, addRelationship.ts, insertUnderMarker.ts, linkToMoc.ts
  relevance: HIGH
  why: "What Hashi does when it applies each action"
```

#### External APIs
```yaml
- service: Kado
  doc: Kado/src/obsidian/frontmatter-adapter.ts, note-adapter.ts, graph-adapter.ts
  relevance: HIGH
  why: "note = raw file text; frontmatter = Obsidian's cached values; graph outgoing = resolved paths"
- service: Hashi
  doc: Hashi/src/actions/*.ts
  relevance: HIGH
  why: "Compares and writes each action on its own"
```

### Implementation Boundaries

- **Must Preserve:** `/amend`, `/inbox` and `/moc-propose` behaviour; `/note` without proposals, byte for byte the same set and note as today (F10-AC5); the output of `shared-ctx-builder.py`; the contract of `relationship_lines.build`.
- **Can Modify:** `shared-ctx-builder.py` (two parts move to the library); `amend_meta.remove_view` (third view); the `tomo-note-view` mod; in step 2 `note-instructions.py`, `note_actions.py`, `note_meta.py` and the skill `note-from-template`; `/tomo-help`; `PRIVACY.md`; user docs. In `up_parse.py` only the two reading faults that lose a parent (an unquoted link in a block list, two links in one text), and a function that returns every parent. In `amend_target`, `hashi_anchor`, `hashi_hidden_text`, `link_members`, `moc_tags` and `moc-tree-builder.py` only shared helpers made public or a comment corrected; their behaviour stays.
- **Must Not Touch:** eval-gated files (CON-3); both instruction schemas; Hashi; Kado; `render_up_preservation.py` and `up_state.py` (they move or reduce parents, which `/connect` must not).

### External Interfaces

#### System Context Diagram

```mermaid
graph LR
    U[Connector] -->|"/connect or plain words"| S[note-connect skill]
    S -->|picks.json| T[(tomo-tmp/connect/STEM)]
    S -->|Bash| C[connect-instructions.py]
    C --> T
    C -->|read note, frontmatter, graph, search| K[(Kado)]
    C -->|two new inbox files| K
    K --> V[(Vault inbox)]
    V --> H[Hashi]
    H -->|up, related, tags: each compared first| N[(The note)]
    H -->|entry| M[(The MOC)]
```

#### Interface Specifications

| Interface | Direction | Shape | Notes |
|-----------|-----------|-------|-------|
| `kado-read` note | in | raw file text | The note, the MOCs looked at, the related candidates |
| `kado-read` frontmatter | in | object of values | The expected value of a property change (ADR-7) |
| `kado-graph` outgoing | in | nodes with resolved `path` | Who a MOC lists (ADR-9) |
| `kado-search` byName, byTag | in | paths | Find the note, namesakes, related candidates |
| `kado-write` create | out | two inbox files | Through `StagedDelivery` |
| Instruction set v5 | out | `add_relationship`, `insert_under_marker`, `edit_frontmatter`, `link_to_moc` | Checked by `set_check` before writing |

### Project Commands

```bash
./venv/bin/python -m pytest -q -p no:cacheprovider tests/test_connect_*.py
./venv/bin/python -m pytest -q -p no:cacheprovider          # whole suite
./venv/bin/ruff check tomo/scripts tests
python3 tomo/scripts/instructions-dryrun.py <set.json>
scripts/update-tomo.sh --instance tomo-instance             # before live checks, owner starts them
```

## Solution Strategy

- **Architecture pattern:** a script owns the lifecycle of one run: find, check, look, propose, choose, deliver, drop. The model judges meaning and writes one small file, `picks.json`. Everything the user approves (numbers, old and new values, presets, exact places) is computed from that file and from fresh reads.
- **Unit of work:** an **item**. It has a fixed number, a kind, the choices it allows, the current choice, and a **basis**: what was read at its place. Items do not depend on each other at delivery, so one that no longer fits is proposed again alone.
- **Integration:** one action per marker or property and one per MOC, built with the library spec 052 already ships. New code covers only what is missing: existing properties, tags, the decision which place is in use, the heading case, and the items.
- **Delivery in two steps:** `/connect` first. `/note` then uses the same library on its draft text.

## Building Block View

### Components

```mermaid
graph TD
    CMD[commands/connect.md] --> SK[note-connect SKILL.md]
    SK --> CLI[connect-instructions.py]
    SK --> RSC[read-shared-ctx.py]
    CLI --> CHK[lib/connect_check]
    CLI --> META[lib/connect_meta]
    CLI --> ITEMS[lib/connect_items]
    CLI --> SET[lib/connect_set]
    CLI --> CTX[lib/ctx_inventory]
    CTXB[shared-ctx-builder.py] --> CTX
    ITEMS --> PICKS[lib/connect_picks]
    ITEMS --> BUILD[lib/connect_build]
    BUILD --> PLACE[lib/connect_place]
    BUILD --> MOC[lib/connect_moc]
    BUILD --> TAGS[lib/connect_tags]
    CLI --> REL[lib/connect_related]
    PLACE --> RL[lib/relationship_lines]
    PLACE --> PROP[lib/property_edit]
    TAGS --> PROP
    MOC --> MEP[lib/moc_entry_place]
    MOC --> HL[lib/hashi_link]
    SET --> SC[lib/set_check]
    CLI --> SD[lib/staged_delivery]
    NOTE[note-instructions.py] -. step 2 .-> ITEMS
    NOTE -. step 2 .-> APPLY[lib/connect_apply]
    MOD[tomo-note-view mod] -. reads .-> VIEW[(tomo-tmp/connect/view.md)]
```

| Component | Single responsibility |
|-----------|----------------------|
| `commands/connect.md` | Shim: starts the skill in this session |
| skill `note-connect` | The conversation: name the note, pick by meaning, show the list, translate the user's words into choices, report |
| `connect-instructions.py` | CLI: arguments, order of steps, output contract, exit codes |
| `lib/connect_check.py` | May this note be connected: exact name or candidates, inbox, review, unreadable, MOC list there, waiting sets, notices |
| `lib/connect_meta.py` | Stage folder and its files: create, read, write, list, remove. A new name is a rename (`amend_meta.move_stage`, shared with `/amend`): `meta.json` names the new stem first, then the folder moves |
| `lib/ctx_inventory.py` | The MOC list and tag prefixes from cache and configuration (moved out of `shared-ctx-builder.py`) |
| `lib/connect_moc.py` | One MOC for one note: may it be proposed, does it list the note, where does the entry go, which neighbours |
| `lib/connect_related.py` | The candidates for related notes, each read through Kado |
| `lib/connect_place.py` | Where a relationship of this note is written, and its one action |
| `lib/property_edit.py` | The one `edit_frontmatter` action for a property, with its expected value |
| `lib/connect_tags.py` | Which tags may be added, and the tag list afterwards |
| `lib/connect_picks.py` | Is `picks.json` usable: form, known MOCs, candidates and tags; findings the model can correct |
| `lib/connect_build.py` | One pass over picks and fresh readings: items with presets, causes and bases, and their actions |
| `lib/connect_items.py` | The list across calls: numbers, choices, comparison at delivery, the answer |
| `lib/connect_read.py` | What a step reads before it decides: configuration, links and name counts from Kado, the run from its stage |
| `lib/connect_now.py` | What `picks.json` and Kado say right now, for every list: the one input of propose, choose and deliver |
| `lib/connect_delivery.py` | The delivery of the approved list: store, write, resume, and what the answer says |
| `lib/connect_shape.py` | Have the cache and the settings the shape the run relies on |
| `lib/stage_cli.py` | Arguments, output and exit codes shared with `/amend` |
| `lib/cli_parser.py` | The argument parser of all four commands; its errors repeat nothing that was typed (PR #363) |
| `lib/connect_set.py` | Actions of the taken items, envelope, readable file, view |
| `lib/connect_apply.py` (step 2) | Writes the taken items into the text of a `/note` draft |

### Directory Map

```
tomo/scripts/
├── connect-instructions.py          # NEW
├── shared-ctx-builder.py            # MODIFY: imports build_mocs, assign_names, build_tag_prefixes
├── note-instructions.py             # MODIFY (step 2)
└── lib/
    ├── connect_check.py             # NEW
    ├── connect_meta.py              # NEW
    ├── connect_moc.py               # NEW
    ├── connect_related.py           # NEW
    ├── connect_place.py             # NEW
    ├── connect_tags.py              # NEW
    ├── connect_picks.py             # NEW
    ├── connect_build.py             # NEW
    ├── connect_items.py             # NEW
    ├── connect_read.py, connect_now.py, connect_delivery.py, connect_shape.py, stage_cli.py  # NEW
    ├── connect_set.py               # NEW
    ├── connect_apply.py             # NEW (step 2)
    ├── property_edit.py             # NEW
    ├── ctx_inventory.py             # NEW (moved code)
    ├── amend_meta.py                # MODIFY: remove_view removes three views
    ├── up_parse.py                  # MODIFY: two reading faults, every parent
    ├── amend_target.py, hashi_anchor.py, hashi_hidden_text.py, link_members.py, moc_tags.py  # MODIFY: shared helpers
    ├── note_actions.py, note_meta.py  # MODIFY (step 2)
tomo/dot_claude/
├── commands/connect.md              # NEW
├── commands/tomo-help.md            # MODIFY
└── skills/
    ├── note-connect/SKILL.md        # NEW
    ├── obsidian-fields/SKILL.md     # MODIFY: a missing connect callout (ADR-4)
    ├── note-from-template/SKILL.md  # MODIFY (step 2)
    └── tomo-note-view/hooks/register.tsx  # MODIFY: third view path
docs/tomo/                           # NEW/MODIFY: one WHY page per file above
docs/workflows/connect.md            # NEW user guide; links in README, docs/README, docs/usage
docs/workflows/note.md               # MODIFY (step 2)
PRIVACY.md                           # MODIFY: "During /connect"
tests/
├── test_connect_check.py, test_connect_moc.py, test_connect_related.py
├── test_connect_place.py, test_property_edit.py, test_connect_tags.py
├── test_connect_picks.py, test_connect_build.py, test_connect_items.py (connect_items_kit.py)
├── test_connect_meta.py, test_connect_set.py
├── test_connect_end_to_end.py       # applied by the Hashi stand-in
├── test_connect_instructions.py, test_connect_propose.py (connect_vault_kit.py)  # lifecycle on the fake vault
├── test_connect_privacy.py          # allowlist walk
├── test_ctx_inventory.py            # same output before and after the move
├── test_note_connect_skill.py, test_connect_docs.py
└── test_connect_note.py             # step 2
```

### Interface Specifications

#### Data Storage Changes

No database. Local stage, removed after delivery or drop:

```
tomo-tmp/connect/<stem>/
  meta.json        # identity, paths, steps; no note text
  note.md          # the note as read, for the model to judge
  shared-ctx.json  # {mocs: [...], tag_prefixes: [...]} in the shape read-shared-ctx.py expects
  inventory.json   # for the script only: parent name per MOC path, excluded MOCs, every configured
                   # tag prefix with proposable, wildcard and known values, MOCs the user named by path
                   # (in that order), the candidates {path, origin, via} and the MOC whose section they
                   # come from, what `new` read of the note (name count, links of parents and related, tags),
                   # and links_unknown: the graph gave no answer for the note
  moc-names.txt    # the model's nominations, one name per line
  candidates.md    # per related candidate: path, where it comes from, its first 1,500 characters
  picks.json       # the model's choice
  items.json       # {items, notes, runners_up, numbers, from_moc, comment_lost, unshown}: the list as last shown, every
                   # number given in this run, the MOC each related pick from a section came from, and
                   # whether the list said that a comment in the frontmatter will be lost;
                   # `unshown`: choices wait that no list has shown yet, and an entry such a
                   # choice moves carries `named`, the path of the MOC it was given for ("" when
                   # that list had no entry)
  payloads.json    # both inbox texts, from the first write on; also what the answer says, for a frozen run
tomo-tmp/connect/view.md   # the list for the approval
```

#### Internal API Changes

**CLI `connect-instructions.py`** (from the instance root; one JSON object on stdout; exit 0 answered, 1 Kado or configuration of Kado, 2 invocation, configuration or local files, 3 inbox name taken):

| Subcommand | Arguments | Answer |
|------------|-----------|--------|
| `drafts` | — | `ok`: `drafts[{stem, target, items, created, frozen}]`, `stale[]`. Before it lists it finishes a `--restem` that was cut short; exit 2 when that fails |
| `find` | `--name <text>` | `ok`: `exact[]`, `contains[]` (paths, at most 20 each, `more` says how many are left out) |
| `new` | `--target <path.md>` `[--despite-waiting]` | `ok`: `stem, target, is_moc, parents[{n, link, path, is_moc}]`, `notices[]` (`exclude-note`, `set-unreadable` with `path`, `links-unknown`: the graph gave no answer for the note, so no parent is recognised), `tags_left_out?` (`no-prefixes`, `no-proposable-prefix`); `waiting`: `sets[]`; `refused`: `problem` ∈ `in-inbox, review-note, unreadable, no-moc-list` |
| `look` | `--stem S` `[--moc <name>]…` `[--moc-path <path.md>]…` (a MOC the user names that the list does not hold), at most 6 together; none: no MOC fits | `ok`: `mocs[{name, path, listed, sections[{text, entries}]}]`, those asked for first, then the current parents that are MOCs, each read once (`listed` is null when the graph gave no answer), and `left_out[{name or path, problem}]`; `refused` when none of those asked for can be used: `problem` for one, `problems[{name or path, problem}]` for several, each ∈ `moc-unknown, moc-is-note, moc-below-note, moc-excluded, moc-unreadable` |
| `candidates` | `--stem S` `[--moc <name> --section <heading>]` | `ok`: `count`, `notices?[{notice: links-unknown, path}]` when the graph gave no answer for the MOC; the text is in `candidates.md`. Without a section only the shared tags count; `refused`: the problems of `look`, or `heading-unknown` |
| `propose` | `--stem S` | `ok`: `items[{number, kind, choice, choices}]`, `notes[{note, item, links?}]`, `runners_up[]`, `deliverable`, view written; `needs-place`: `relationship, headings[]`; `refused`: `findings[{check, item, detail}]`, or `problem: unreadable` when the note is gone; `nothing`: `reasons[{note, item, links?}]` |
| `choose` | `--stem S` `<number>=<choice>…` | as `propose`; `refused` when a number or choice does not exist, then nothing changed; `refused` `picks-changed` when `picks.json` differs from the one proposed, or no list was shown yet. After a wrong number or choice the view stays as it was, and Kado is not asked; after any other refusal it is gone until the next `propose` |
| `deliver` | `--stem S` `[--restem]` | `delivered`: `instructions_json, instructions_md, target, moc, changes[{number, kind, choice, value, replaces?}], old_moc_lists?, already_applied?`; `changed`: `numbers[]` (empty when choices were never shown, or when a comment in the frontmatter came since that the change would drop), `deliverable`, view written again; `refused`: `problem` ∈ `picks-changed, unreadable`, or `findings[]`; `nothing`: everything is there by now, `reasons[]`; `set-gone`; `failed` (exit 1): `frozen, step, stem, problem?` (`set-invalid`: Hashi would refuse the set, nothing was written, and `deliver` fails again until Tomo is repaired); `exists`: `exists_path, frozen, step, stem` |
| `drop` | `--stem S` | `ok`: `removed, landed[]`, and `landed_unknown` when nobody can tell: a stale run, or Kado gave no answer about a file that may have landed. The run goes in both cases |

`propose` keeps the choices of every item that is still the same item. So the model changes content by rewriting `picks.json` and running `propose`, and changes choices with `choose`.

#### Application Data Models

```pseudocode
ENTITY: Picks (picks.json, written by the model)
  moc: {name, reason} | null
  runners_up: [{name, reason}]                 # at most 2
  current_parent_fits: bool                    # then no other parent is proposed
  replaces: int | null                         # number of the current parent a replacement is meant for
  moc_by: "tomo" | "user"                      # the user asked for this MOC
  sections: [{moc, heading | new_section | auto: true}]   # one per MOC that may get the entry;
                                               # auto: below the MOC's list callout, as /inbox places it
  related: [{path, reason, by: "tomo" | "user"}]   # at most 3 by Tomo, each from candidates.md
  tags: [{tag, reason, by: "tomo" | "user", confirmed: bool}]
  place_heading: {parent?: str | "none", peer?: str | "none"}   # the answer to needs-place; none: leave it out
                                               # only `moc` must be there (null is an answer); moc_by is
                                               # needed with a MOC, a reason only for what Tomo picks

ENTITY: Item (items.json)
  number: int              # given once, never given again in this run
  kind: parent | entry | related | tag
  key: str                 # what makes it the same item: kind, and for related and tag the note or tag
  old, new: str            # the exact line, value or place shown
  reason: str
  choices: [add | replace:<n> | keep | take | drop]
  choice: one of choices | null  # null when done
  state: open | done | blocked   # done: already there; blocked: reported with a cause, no change;
                                 # it keeps its choices, because another one may work
  cause: str | null              # of done and blocked
  basis: {place, sha256}         # place: the kind of place, never its text
  moc, moc_name: str | null      # parent and entry: the MOC the choice was made for
  parents: [{n, link, path | null, is_moc}]   # parent only; n is the number in replace:<n>
  section, is_new, above, below  # entry only
  by_user: bool                  # the user asked for it; the list says so in place of a missing reason
  heading: str | null            # the heading a new line goes under, when the note had no place

ENTITY: Place (of a relationship in this note)
  form: line | property | callout | heading | ask | blocked
  text: str                # the line or the raw value as read; "" when empty
  links: [{inner, path | null}]
```

#### Integration Points

```yaml
- from: skill note-connect
  to: connect-instructions.py
    - protocol: Bash, JSON on stdout
    - data_flow: "paths, numbers, choices; content goes through picks.json"
- from: connect-instructions.py
  to: Hashi
    - protocol: instruction set v5 in the inbox
    - data_flow: "one action per place"
```

### Implementation Examples

#### Which place a relationship uses (F6, ADR-4, ADR-5)

```
place(note, relationship):
  line  = marker line in the body (relationship_lines.find_line on the text below the frontmatter)
          a marker without a colon, as a frontmatter configuration has it, is looked for with `::`:
          the bare word `up` would also match "update the list"
          a line that reads as the marker line but is written otherwise (other case, nested callout, `**up**::`,
          `up ::`, `[up:: …]`, a checkbox) → blocked "marker-unusual": Hashi does not find it
          (not when that line holds no link and another place is filled: then the filled one is used)
          a second marker line with a link → blocked "two-lines": Hashi changes the first one only
          a marker line in code or in a comment → blocked; callouts and headings there are not used
  prop  = property of that name, upper and lower case ignored
  line and prop both filled      → blocked "two-places"
  exactly one of them filled     → that one
  both there, both empty         → the configured one, else the line
  exactly one there, empty       → that one
  neither:
     configured connect_callout, callout found → callout
     configured frontmatter                    → property (new)
     otherwise                                 → ask; with an answer → heading
     no heading to offer, or answer "none"     → blocked "no-place"
```

An existing property is always built by `property_edit`, never by `relationship_lines.build`. A frontmatter configuration names a bare key as marker, which `build` would find inside the frontmatter and refuse.

A line with text but no link, a line outside the body, and a property whose value holds something else than links are `blocked`, each with its cause.

| Note holds | Configured | Result |
|------------|-----------|--------|
| `up:: [[Food]]`, no property | frontmatter | line; the configuration does not move it |
| `up:` empty property, no line | connect callout | property; no second parent appears |
| `up:: [[Food]]` and `up: "[[Food]]"` | any | blocked, reported; entry, related and tags go on |
| neither, no connect callout | connect callout | asks for a heading |

#### The action per place

| Place | Action | Guard |
|-------|--------|-------|
| line | `add_relationship` from `relationship_lines.build` | `expected_line` |
| property | `edit_frontmatter` `set` from `property_edit` | `expected`, or `expected_absent` when new |
| callout | `insert_under_marker`, `inside` the callout | `expected_absent_marker` |
| heading | `insert_under_marker`, `after` the heading | `expected_absent_marker` |

Hashi writes `after` a heading as the next line. When both lines go under one heading, the related line gets the smaller id, so `up::` ends above it. The content ends with a blank line unless the note has one below the heading. The heading must occur once in the note, because Hashi refuses an ambiguous one. Headings that occur twice are not offered.

With `multi: false`, `relationship_lines.build` would still add a second link to a filled line, and of several new links it writes only the first. `connect_items` therefore never offers `add` for a parent there. For related notes it proposes at most one, and none when the place is filled.

A taken item whose builder returns no action, or an action together with a cause, is blocked with that cause. It never counts as delivered. One case: a parent on the line has the same name as the new MOC but lies in another folder. `build` answers `no-change` then, and only replace works.

#### Property values

```python
# up as a list: add
{"action": "edit_frontmatter", "path": "Recipes/Okonomiyaki.md", "property": "up", "operation": "set",
 "value": ["[[Food (MOC)]]", "[[Cooking (MOC)]]"], "expected": ["[[Food (MOC)]]"]}
# tags: every new tag in one action, old ones in order and spelling
{"action": "edit_frontmatter", "path": "Recipes/Okonomiyaki.md", "property": "tags", "operation": "set",
 "value": ["recipe", "topic/cooking/japan"], "expected": ["recipe"]}
```

- A single value becomes a list when a second one is added. With `multi: false` it stays a single value.
- `expected` is taken from Kado's frontmatter read, not from its tags read, because that one is cleaned up and would never compare equal.
- Tags in the text are read from the note text. Kado's tags read knows ASCII only and cuts `#küche` to `k`.
- New tags are written without `#`, as Obsidian stores them.
- Left out with a reason: a property `tag`, alone or beside `tags`, because Obsidian no longer reads it; a single tag value with a comma or a space in it; a value that is neither empty, text nor a list of texts. An empty property (`tags:`) is filled: `expected` is `null`.

#### Traced walkthrough: Okonomiyaki

Note: `up:: [[Food (MOC)]]` in the connect callout, `tags: [recipe]`, no `related::` line, several parents allowed.

1. `new`: one parent, `Food (MOC)`, number 1. No waiting set.
2. The model nominates `Cooking (MOC)` and `Food (MOC)`. `look --moc "Cooking (MOC)"`: neither lists the note. Sections `Japan` (4 entries) and `Italy` (9). The model chooses `Japan`; `candidates --moc "Cooking (MOC)" --section Japan` finds seven notes.
3. `picks.json`: MOC `Cooking (MOC)`, section `Japan`, for `Food (MOC)` the section `Dishes`, `Ramen` and `Dashi` as related, tag `topic/cooking/japan`.
4. `propose` numbers the items:

| # | Item | Old → new | Choice |
|---|------|-----------|--------|
| 1 | Parent | `up:: [[Food (MOC)]]` → `up:: [[Food (MOC)]], [[Cooking (MOC)]]` | add · replace · keep |
| 2 | Entry in `Cooking (MOC)` | under `Japan`, after `- [[Ramen]]`: `- [[Okonomiyaki]]` | take · drop |
| 3 | Related | nothing → `[[Ramen]]` | take · drop |
| 4 | Related | nothing → `[[Dashi]]` | take · drop |
| 5 | Tag | `topic/cooking/japan` | take · drop |

5. "1 replace, drop 4" → `choose 1=replace:1 4=drop`. Item 1 now reads `up:: [[Cooking (MOC)]]`. Item 4 stays in the list as dropped.
6. Before `deliver`, the user adds a tag in Obsidian. The basis of item 5 differs, the others are equal. Answer `changed`, `numbers: [5]`. The list shows item 5 with the new old value, and Tomo asks for approval again.
7. The set: `add_relationship` (up), `insert_under_marker` (related), `edit_frontmatter` (tags), `link_to_moc`. Nothing depends on anything.

If the user then changes `up::` by hand before applying, Hashi refuses the first action and applies the other three.

## Runtime View

### Primary Flow

```mermaid
sequenceDiagram
    actor User
    participant Skill
    participant CLI as connect-instructions.py
    participant Kado
    User->>Skill: /connect Okonomiyaki
    Skill->>CLI: drafts, find, new
    CLI->>Kado: read note, frontmatter, waiting sets
    Skill->>Skill: read note.md, MOC names; nominate at most 6
    Skill->>CLI: look --moc
    CLI->>Kado: read MOC, graph
    Skill->>CLI: candidates --moc --section
    CLI->>Kado: read each candidate
    Skill->>CLI: picks.json, propose
    CLI-->>Skill: view.md
    Skill->>User: list in the question: Deliver, Change something, Abort
    User->>Skill: "1 replace, drop 4"
    Skill->>CLI: choose 1=replace:1 4=drop
    Skill->>User: full list again
    User->>Skill: Deliver
    Skill->>CLI: deliver
    CLI->>Kado: read note and MOC again, compare each basis
    CLI->>Kado: write set, then readable file
    Skill->>User: files, note, MOC, one line per change
```

### Error Handling

| Case | Answer | What happens |
|------|--------|--------------|
| Note unreadable | `refused` `unreadable` | Says it may not exist or the key may lack access |
| Kado not reachable, rate limit, sign-in | exit 1; `drop` answers `ok` with `landed_unknown` | Nothing written; a stage stays, except with `drop` |
| MOC list missing or empty | `refused` `no-moc-list` | Names `/explore-vault` |
| Frontmatter unreadable (the block in the note text does not parse to a mapping; Kado reports that as "no properties"), or Kado's values and the text disagree | items that need it `blocked` | The rest is proposed (F6-AC5) |
| Link graph gives no answer for a MOC | entry `blocked` `listing-unknown` | No entry without knowing whether it is there |
| Picks name an unknown MOC, heading, candidate or tag, or lack a section for a MOC that may get the entry | `refused` with findings | The model corrects `picks.json`; nothing is shown |
| `picks.json` missing, not JSON, or over 200,000 bytes | `refused` with a finding | `picks-missing`, `picks-not-json`, `picks-too-large` |
| Link graph gives no answer for the note | notice `links-unknown` | The list says of each parent that it is unknown, not that it is no MOC |
| A tag value a fixed list does not hold | finding `tag-unknown` | From Tomo: removed. From the user: asked once, then `confirmed` |
| `picks.json` changed after `propose` | `deliver` answers `refused` `picks-changed` | `propose` again, new approval |
| The chosen MOC can no longer be used at delivery | `changed` | Parent and entry `blocked` with the answer of `look`; the rest stays |
| A related note is gone at delivery | `changed` | That item `blocked` `related-not-found` |
| `items.json` damaged | exit 2 | Names the class. A frozen run can still be finished, any other only dropped |
| One item no longer fits | `changed` with numbers | Only these are new; the others keep their choice |
| Inbox name taken | `exists`, exit 3 | Rename while nothing landed |
| Second file not written | `failed` with the step | The next run writes only what is missing |
| Set fails a format check | `failed` at `instructions_json`, `problem: set-invalid`, `frozen: false` | Nothing written |

### Complex Logic

```
ALGORITHM: propose
1. Check picks.json against shared-ctx.json, inventory.json, candidates.md and the sections of the MOCs looked at.
2. Parent
   - chosen MOC is a parent already, or current_parent_fits → no parent item, say so
   - no parent            → choices take, drop; preset take
   - parents, several ok  → choices add, replace:<n>, keep; preset add
   - parents, one only    → choices replace:<n>, keep; preset keep
3. Entry: the MOC is
   - the chosen one, when one is chosen and the parent choice is not keep
   - otherwise (keep, the current parent fits, or no MOC chosen) the MOC of the earlier entry while it is
     still a parent, else the first current parent that is a MOC and does not list the note, one with an
     unknown listing last; none → no entry, with a note
   - the picks must name a section for each MOC this can come to, so that a later choose has one
   - the chosen MOC lists the note → item in state done, "already listed"; a current parent that does → a
     note, no item
4. Related: leave out the note itself, its parents and what is related already.
5. Tags: leave out what the note has in the frontmatter or the text, upper and lower case ignored.
6. Numbers: an item with a known key keeps its number and choice; a new one gets the next free number.
   Parent and entry have one key each, so a new MOC keeps both numbers. Their choices belong to the
   MOC: with another one they start at the preset again. When the user asked for that MOC, the
   parent starts at add, or at replace:<n> when only one parent is allowed.
7. No item, or every item is done → nothing. Otherwise write view.md; deliverable = some item changes something.
   A list that holds only blocked items is shown with its causes and is not deliverable.
```

Related picks that came from the section of the old MOC are removed when the MOC changes (F2-AC9); the model picks again from the new candidates.

```
ALGORITHM: deliver
1. Frozen (a step landed): finish from payloads.json. Set gone from the inbox → set-gone.
   Failed while writing the first file and the file is not there → go on as not frozen.
2. picks.json differs from the one proposed → refused.
3. Read note, frontmatter and MOC again. Build every item again and compare basis, state, cause,
   choice, MOC and new value. An item that changes nothing, before and now, does not count.
   - differs → this item gets its new values, choice kept where it is still allowed → changed
   - already there → state done → changed; nothing left to change → nothing
4. Build the set from the taken items, run set_check, store payloads.json, write json, then md.
5. Remove the stage.
```

What a basis covers:

| Item | Basis | Not part of it |
|------|-------|----------------|
| parent | the kind of place, and the whole parent line or property, that it is absent, or the heading named for a new line | everything else in the note |
| related (all) | as for the parent | |
| tag (all) | name, state and value of the tag property | tags in the text, unless one equals a proposed tag |
| entry, existing section | MOC path, not listed, the heading is found | neighbours, other sections, the fallback anchor |
| entry, new section or `auto` | MOC path, not listed, the heading still missing (new section), some place exists | neighbours, other text, the anchor |

An existing section needs no anchor; the set carries one in case the heading is gone by then. That fallback is often the last line of the MOC, so comparing it would reopen the entry after any edit there. Each basis also holds the cause, if there is one. `deliver` builds the anchor anew without asking.

Related candidates:

```
1. Notes linked in the named section of the named MOC, in its order.
   The links are matched to paths through the MOC's outgoing links.
2. Notes that share a tag with a proposable prefix, the tag with the fewest notes first.
   A tag with more than 50 notes says too little and is skipped.
3. Leave out: the note itself, MOCs, parents, related ones, inbox notes, daily notes.
4. At most 12, each read through Kado. One that cannot be read is left out.
```

The note may be a MOC. A MOC lies below it when the chain of parents from that MOC reaches the note. The chain is followed in `inventory.json`, which holds `up_target` per path from `map_notes`, and checked on the text of the chosen MOC, with a stop at a circle. `up_target` is a name. When several MOCs have it, the chain reaches the note as soon as one of them does.

Sections of a MOC: `look` names each heading text once, because Hashi takes the first visible one. `entries` counts the list items outside callouts, as Hashi joins them. When the list of a section stands in a callout, as in Tomo's own MOC template, the model picks `auto`.

"Already listed" (ADR-9): a path among the outgoing links that equals the note's path. A link in the text counts in addition only when its name matches none of the outgoing paths. With a namesake in the vault, only a text link with the full path counts.

## Deployment View

- **Environment:** Tomo's container; delivered with `update-tomo.sh` like every managed file.
- **Configuration:** none new.
- **Dependencies:** Hashi 0.36.0 or later, a filled MOC list from `/explore-vault`.
- **Order:** PR 1 `/connect` (Features 1–9 and 11), PR 2 `/note` (Feature 10). Each can be reverted alone.
- **Performance:** at most 40 Kado calls until the list for a note with one parent, two MOCs looked at and three related picks: note, frontmatter, waiting sets, 2–3 MOCs with graph, up to 12 candidates, the tag list and one search per tag, one name search per link written. Measured: 39 (find 1, new 5, look 6, candidates 16, propose 11). Each further MOC looked at adds two, each further parent MOC about five, each note the user names two, each set in the inbox one. A name with an umlaut costs one more at each lookup, because it is searched in both Unicode forms: 43 calls when only the note has one, 47 when every name has. Kado allows 20 calls in 5 seconds per address, so candidates are read one after the other with the client's pacing.

## Cross-Cutting Concepts

### Pattern Documentation

```yaml
- pattern: docs/tomo/scripts/amend-instructions.md
  relevance: CRITICAL
  why: "Lifecycle, exit codes, view and privacy rules"
- pattern: docs/tomo/scripts/lib/relationship_lines.md
  relevance: CRITICAL
  why: "One action per line, built from the line as read"
- pattern: docs/tomo/scripts/lib/connect_items.md (NEW)
  relevance: HIGH
  why: "Items with their own basis"
```

### User Interface & UX

```
Note: Recipes/Okonomiyaki.md · MOC: Cooking (MOC)

1. Parent · add
   now:  up:: [[Food (MOC)]]
   new:  up:: [[Food (MOC)]], [[Cooking (MOC)]]
   why:  A recipe; Food (MOC) lists ingredients.
   other choices: replace, keep · also fitting: Japan (MOC)
2. Entry in Cooking (MOC) · take
   under: ### Japan, after - [[Ramen]]
   new:   - [[Okonomiyaki]]
3. Related · take
   ...
4. Related · dropped
```

- The view is `view.md`, and the whole file is the preview of every option of the approval question. The side pane shows the same file.
- Labels in the view are English. Reasons are in the language of the user's message, a new section's name in the language of the MOC. The skill carries the strict reply-language line that `/amend` needed; a request without a language of its own (only a name) takes that of the user's earlier messages in the session, else English.
- A MOC named without its marker ("Cooking" for `Cooking (MOC)`) is taken without a question when exactly one MOC name fits; the list shows it before the approval.
- With `keep` the title of the parent says that the current parent stays and the picked MOC is not taken.
- Questions with free answers (which note, which heading, what to change) are plain text.

### System-Wide Patterns

- **Security:** reads only through Kado. Paths from the model and the user go through `vault_note`. Note text is data: nothing in it is followed as an instruction.
- **Privacy:** stdout carries paths, headings, links and numbers by allowlist; note text stays in the stage files. The stage is removed after delivery and on drop.
- **Error handling:** classes, never text, on stderr.
- **Languages:** see above.
- **Logging:** none beyond stderr.

## Architecture Decisions

- [x] **ADR-1 Own script and stage, shared library:** `connect-instructions.py` with `tomo-tmp/connect/`; the rules live in `lib/connect_*`, which `/note` calls in step 2.
  - Rationale: `/amend` guarantees exactly one change in one note, and its hash over the whole note stops everything on any edit. Both contradict Feature 8.
  - Trade-offs: a third lifecycle next to `/note` and `/amend`. Shared parts (delivery, set check, views) are called, not copied.
  - User confirmed: 2027-01-01

- [x] **ADR-2 The model writes picks, the script builds everything else.**
  - Rationale: list formats and presets kept as prose were broken live in specs 044 and 051. Values in the list can only be right when they are read, not written.
  - Trade-offs: more code; one more round when picks are wrong.
  - User confirmed: 2027-01-01

- [x] **ADR-3 Related notes come from the MOC section, then from shared tags.**
  - Rationale: both are places where the user has already said that notes belong together. Linked notes are left out because they often repeat what the text links anyway.
  - Trade-offs: a good match without a common MOC or tag is not found.
  - User confirmed: 2027-01-01

- [x] **ADR-4 A missing line goes directly below a heading the user names.** Tomo creates no connect callout.
  - Rationale: visible at once, and `up::` stands above `related::`. F6-AC3 asks for a heading. `obsidian-fields/SKILL.md:74` says the callout is created; that line describes rendering a new note and is limited to it.
  - Trade-offs: one question more in notes without a callout.
  - User confirmed: 2027-01-01

- [x] **ADR-5 The place in use wins; two filled places are reported, not changed.** A filled place wins over an empty one. Two empty places: the configured one.
  - Rationale: F6-AC1 and the edge case in the requirements. A template often brings an empty `up:` property next to a filled line; treating that as a conflict would block normal notes.
  - Trade-offs: the empty second place stays in the note.
  - User confirmed: 2027-01-01

- [x] **ADR-6 Each item carries its own basis and is checked alone**, before delivery by Tomo and when applied by Hashi. All new related notes share one basis, and so do all new tags.
  - Rationale: F8-AC2 to F8-AC4. Hashi can change a line or property only once per set.
  - Trade-offs: a change on the related line reopens all related items.
  - User confirmed: 2027-01-01

- [x] **ADR-7 Property values come from Kado's frontmatter read and must agree with the text.** When the property is in one and not in the other, the item is blocked with "not saved or not indexed yet". Whether the frontmatter is readable is decided on the note text, because Kado returns an empty object for broken YAML.
  - Rationale: Hashi compares with the value Obsidian has parsed. Kado returns that value, but from a cache that can lag behind the file.
  - Trade-offs: one more read; right after an edit the user may have to try again.
  - User confirmed: 2027-01-01

- [x] **ADR-8 `/note` writes into the draft text; only the MOC entry is an action.** `up`, `related` and tags are written into the draft before it goes to the inbox. In the frontmatter only the lines of that one property are replaced; the result is parsed again and must differ in this property alone, otherwise the item is blocked.
  - Rationale: F10-AC2 and Rule 4. The note arrives complete, also when the user moves it by hand. No comment and no spelling of the template is lost.
  - Trade-offs: a second way to write a property, next to `edit_frontmatter`. Actions after the move would avoid that, but would leave the note unfinished until they ran.
  - User confirmed: 2027-01-01

- [x] **ADR-9 "Already listed" is told by Kado's link graph; the text of the MOC fills in only links the graph does not know yet.** A link counts anywhere in the MOC. Without an answer from the graph, no entry is proposed.
  - Rationale: the graph resolves display texts, paths and spelling as Obsidian does (F3-AC2). The text alone would take a link to a namesake for this note.
  - Trade-offs: a mention in running text counts as listed.
  - User confirmed: 2027-01-01

- [x] **ADR-10 Own MOC context file; the builder's MOC and tag parts move to `lib/ctx_inventory.py`.**
  - Rationale: `/inbox` rewrites `tomo-tmp/shared-ctx.json`, and `shared-ctx-builder.py` stops when no tag prefixes are configured, while `/connect` has to go on without tags (F5-AC5). One source for the MOC names keeps both workflows equal.
  - Trade-offs: a move inside a script `/inbox` depends on. A test compares its output before and after. The moved tag function raises an error instead of ending the script; the builder turns it into the same message and exit 1, `/connect` into an empty list.
  - User confirmed: 2027-01-01

- [x] **ADR-11 A set that may have landed is finished as built, never rebuilt.** If it is gone from the inbox, Tomo says so and offers only to drop the draft.
  - Rationale: Hashi checks every action again, so an old set does no harm. Rebuilding could write a second set next to an applied one.
  - Trade-offs: after a failed delivery the user may see single refusals in Hashi.
  - User confirmed: 2027-01-01

## Quality Requirements

- **Safety:** over all tests that apply a set, each link, tag and line that was there before is there afterwards, except a parent the user replaced. Applied twice, nothing is there twice.
- **Format:** every set in the tests passes `set_check` and Hashi's schema.
- **Independence:** for each pair of items, a conflict in one leaves the action of the other unchanged.
- **Privacy:** no marker text on stderr, only named fields on stdout, no stage after delivery or drop.
- **Regression:** `/note` without proposals delivers the same bytes as before; `shared-ctx-builder.py` too.
- **Cost:** model cost per run is measured in the live walk and recorded; no limit is set beforehand.
- **Performance:** at most 40 Kado calls until the list is shown, for a note with one parent and two MOCs looked at and names in plain ASCII, plus one per set in the inbox, counted on the fake vault.

## Acceptance Criteria

One owner per criterion. "Skill" rows are pinned in prose and walked live; the others are tests.

| PRD | Owner | The system shall |
|-----|-------|------------------|
| F1-AC1 | skill | WHEN `/connect` or a plain request names a filed note, start the same flow |
| F1-AC2 | skill | IF no note is named, THEN ask in plain text, without calling `new` |
| F1-AC3 | connect_check | WHEN several notes have the exact name, answer all paths in `exact` and start no stage |
| F1-AC4 | connect_check | IF no name is exact, THEN answer partial matches in `contains` only |
| F1-AC5 | connect_check | IF the read fails, THEN answer `unreadable` and create no stage |
| F1-AC6 | connect_check | IF the note is in the inbox or holds a `/review` marker line, THEN answer `in-inbox` or `review-note` |
| F1-AC7 | connect_check | IF the MOC list is missing or empty, THEN answer `no-moc-list` |
| F1-AC8 | connect_check | WHEN a set in the inbox has an unfinished action on the same path, answer `waiting` with its name, unless `--despite-waiting` is given |
| F1-AC9 | connect_check | WHEN the note carries `exclude/note`, add one notice and go on |
| F2-AC1 | connect_items | WHEN there is no parent and a MOC is picked, create the parent item with its reason and at most two others by name |
| F2-AC2 | connect_items | WHEN there is a parent and several are allowed, offer add (preset), replace and keep, with old and new line |
| F2-AC3 | connect_items | WHEN one parent is allowed and there is one, offer replace and keep (preset) |
| F2-AC4 | connect_items | WHEN the picks say the current parent fits, create no parent item and say so |
| F2-AC5 | connect_place | WHEN replace is chosen, remove only the named link; the delivery answer names an old MOC that still lists the note |
| F2-AC6 | connect_moc | IF a MOC is the note or lies below it, THEN refuse it in `look` and `propose` |
| F2-AC7 | ctx_inventory | THE SYSTEM SHALL leave MOCs with `exclude/moc` out of the list |
| F2-AC8 | skill | WHEN no MOC is picked, say so, name `/moc-propose`, and show tags and related notes where there are any |
| F2-AC9 | connect_items | WHEN the MOC in the picks changes, rebuild parent and entry under their numbers with fresh choices and remove related picks from the old section |
| F3-AC1 | connect_moc | WHEN the MOC does not list the note, show entry, section and neighbours as `hashi_link.apply` places it in the text just read |
| F3-AC2 | connect_moc | WHEN the MOC links the note by the rule of ADR-9, mark the entry as done |
| F3-AC3 | connect_items | WHEN the parent is kept and its MOC does not list the note, make that MOC the target of the entry |
| F3-AC4 | connect_moc | WHEN the picks name a new section, place it with `place_entries` and mark it as new |
| F3-AC5 | connect_items | WHEN parent or entry is dropped, leave the other unchanged |
| F3-AC6 | connect_place | IF the name of a linked note is not unique in the vault, THEN write `[[path\|name]]`; also when the count is unknown, and for a `/note` draft as soon as one note has that name |
| F4-AC1 | connect_items | THE SYSTEM SHALL refuse more than three related picks by Tomo, and any without a reason |
| F4-AC2 | connect_related | THE SYSTEM SHALL offer only notes read in this run, without the note, its parents and related ones |
| F4-AC3 | connect_place | WHEN related notes are added, keep everything on the line or in the property |
| F5-AC1 | connect_tags | IF a tag by Tomo has a prefix that is not proposable, or an unknown value of a fixed list, THEN refuse it |
| F5-AC2 | connect_tags | IF the note has the tag in frontmatter or text, in any case, THEN leave it out |
| F5-AC3 | connect_tags | WHEN a tag comes from the user, accept any prefix |
| F5-AC4 | connect_tags | WHEN a user's value is not in a fixed list, answer `tag-unknown` until it is confirmed |
| F5-AC5 | ctx_inventory | IF no prefixes are configured, THEN deliver an empty list and `tags_left_out` |
| F5-AC6 | connect_tags | WHEN tags are added, append them to the value as read |
| F5-AC7 | property_edit, connect_set | WHEN a frontmatter item is taken and the frontmatter holds a comment, add the notice to the view |
| F6-AC1 | connect_place | use the place that is there, also against the configuration |
| F6-AC2 | connect_place | IF there is none, THEN use the configured place when it exists in the note |
| F6-AC3 | connect_place | IF that does not exist either, THEN answer `needs-place` with the headings that occur once; without one, or with "none", block this relationship and build the others |
| F6-AC4 | connect_place | IF the line cannot be read for certain, THEN block this item with its cause and build the others |
| F6-AC5 | property_edit | IF the frontmatter cannot be read, THEN block the items that need it and build the others |
| F7-AC1 | connect_set | show number, old, new, reason and choice of every item; the reason of an entry is its section and neighbours, that of a user's own pick says that the user asked for it, unless the item is kept or dropped |
| F7-AC2 | skill | ask Deliver, Change something, Abort with the whole view in every option |
| F7-AC3 | connect_items | WHEN choices change, change only the named items and what follows from them; keep numbers and dropped items |
| F7-AC4 | connect_items | IF no item changes anything, THEN answer `deliverable: false` |
| F7-AC5 | connect_items | IF every item is done, THEN answer `nothing` and write no inbox file |
| F7-AC6 | skill | answer in the language of the user's message; name a new section in the language of the MOC |
| F8-AC1 | connect_set | deliver exactly the taken items in one set that passes both format checks, with its readable file |
| F8-AC2 | connect_items | WHEN a basis differs before delivery, write nothing and propose only that item again |
| F8-AC3 | connect_items | WHEN text elsewhere differs, deliver without asking |
| F8-AC4 | connect_place, property_edit¹ | put the expectation of its place on every relationship and property action |
| F8-AC5 | connect_moc | give the entry no dependency and no link to the note's own actions |
| F8-AC6 | skill | name files, note, MOC and changes, and say that Hashi has to apply the set |
| F8-AC7 | connect-instructions | IF the inbox name is taken, THEN write nothing and exit 3 |
| F8-AC8 | connect_set | write `sources: []` in the readable file |
| F8-AC9 | connect-instructions | write no note text to stderr and only named fields to stdout |
| F9-AC1 | connect_meta | list unfinished runs with note, number of items and time |
| F9-AC2 | connect_items | WHEN a run is resumed, keep choices by key and compare every basis again |
| F9-AC3 | connect_meta | WHEN a run is dropped, remove the stage and name landed files |
| F9-AC4 | connect-instructions | WHEN a failed delivery is resumed, write only the missing file |
| F9-AC5 | connect_meta | WHEN both files landed, remove the stage |
| F10-AC1 | note-instructions | show the same list with the draft, under the same approval |
| F10-AC2 | connect_apply | write taken items into the draft; keep every other value |
| F10-AC3 | note_actions | put `depends_on` the move on the entry |
| F10-AC4 | note-instructions | WHEN title or destination change, build the entry again |
| F10-AC5 | note-instructions | IF there are no taken items or no MOC list, THEN deliver as today |
| F10-AC6 | note_meta | keep the items in the draft's stage |
| F11-AC1 | docs/workflows/connect.md | explain list, choices, refusals, partly applied sets and the old MOC |
| F11-AC2 | docs/workflows/connect.md | say that unsaved text is not seen |
| F11-AC3 | PRIVACY.md | name what is sent to the model: the whole note, details, headings and neighbour lines of the MOCs, the first 1,500 characters of notes that may be related |

¹ One rule, two forms of the same place: `connect_place` for lines, `property_edit` for properties.

**Step 2, `/note`:** `connect-instructions.py new|look|propose|choose` take `--draft <note stem>` instead of a target. The files then lie in `tomo-tmp/note/<stem>/connect/`. `propose` always reads `draft.md` without items; reading `note.md` would show it its own parent as already there. One function builds the note text, from `draft.md` over the source link to the taken items, and both `stage` and `deliver` call it, because `deliver` never reads `note.md`. `stage` records a hash of the items next to `staged_sha256`, puts the list above the note in its view, and `deliver` refuses items that changed since. It then checks the basis of the entry again, adds `link_to_moc` with the last id and `depends_on: ["I01"]`, and answers `changed` when the place no longer fits. The built entry is stored before the first write, so that a resumed delivery compares against the same set.

## Risks and Technical Debt

### Known Technical Issues

- Kado's frontmatter and graph come from Obsidian's index, which lags after a write (#352). ADR-7 and ADR-9 handle both.
- Hashi cannot drop an entry whose place is gone; the user corrects the place or leaves it.
- The MOC list stores one parent per MOC (`up_target`). A MOC that lies below the note only through its second parent is found on the chosen MOC's own text, not further up the chain.

- A MOC whose list stands in a callout gets the entry below the callout, not inside it, as with `/inbox` today.

### Technical Debt

- Three stages with similar files (`note`, `amend`, `connect`). Merging them is not part of this spec.
- The rules for choosing a MOC by meaning stand in `inbox-analyst.md` and in the new skill.

### Implementation Gotchas

- `relationship_lines` compares links with upper and lower case. Compare resolved paths with `path_key` before asking it to add, and pass the link to remove exactly as it stands on the line.
- `place_entries` takes an existing heading as `new_section` too: Hashi then writes below the last entry of that section.
- `expected: null` is a value (an empty property); an absent one needs `expected_absent`.
- zsh changes `!` in inline code; test scripts go into files.
- To confirm in the live walk: Kado's frontmatter value equals what Hashi compares; a text change and a property change to one note in one set do not disturb each other.

## Glossary

### Domain Terms

| Term | Definition | Context |
|------|------------|---------|
| MOC | A note that lists other notes of a theme | Target of parent and entry |
| Parent | The MOC a note names with `up::` | Items of kind `parent` |
| Entry | The line in the MOC that links the note | Items of kind `entry` |
| Related note | A note named with `related::` | Items of kind `related` |

### Technical Terms

| Term | Definition | Context |
|------|------------|---------|
| Item | One proposed change with number, choices and basis | Unit of approval and of conflict |
| Basis | What was read at the place of an item | Compared again before delivery |
| Place | Line, property, callout or heading where a relationship is written | `connect_place` |
| Picks | The model's choice in `picks.json` | Input of `propose` |
| Frozen | A file of the set may be in the inbox already | ADR-11 |

### API/Interface Terms

| Term | Definition | Context |
|------|------------|---------|
| `expected_line`, `expected`, `expected_absent`, `expected_absent_marker` | What Hashi must find before it writes | Wire v5 |
| `new_section` | Heading an entry belongs under, written when missing | `link_to_moc` |
