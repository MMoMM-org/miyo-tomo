# Tier 2: Inbox Processing Workflow

> Parent: [PKM Intelligence Architecture](../../tier-1/pkm-intelligence-architecture.md)
> Status: Partially stale — see update banner below
> Children: [Inbox Analysis](../../tier-3/inbox/inbox-analysis.md) · [Suggestions Document](../../tier-3/inbox/suggestions-document.md) · [Instruction Set Generation](../../tier-3/inbox/instruction-set-generation.md) · [Instruction Set Apply](../../tier-3/inbox/instruction-set-apply.md) · [Instruction Set Cleanup](../../tier-3/inbox/instruction-set-cleanup.md) · [State Tag Lifecycle](../../tier-3/inbox/state-tag-lifecycle.md)
> Related: [existing workflow doc](https://github.com/MMoMM-org/miyo-kokoro/blob/main/tomo/workflows/inbox-process.md) (Kokoro) · [Inbox Change Detection & Pass Routing](inbox-change-detection.md) (how triage decides what changed + which action)

> **Post-018 Update (2026-05-27)**
>
> XDD 018 (agent architecture cleanup) replaced the pipeline described below. Key changes:
>
> - **Agents:** `inbox-orchestrator` and `instruction-builder` are retired. Replaced by `suggestion-conductor` (Pass 1) and `synthesis-conductor` (Pass 2), both thin orchestrators with domain knowledge in lazy-loaded skills. `suggestion-builder` and `vault-executor` no longer exist.
> - **Triage:** A deterministic Python script (`inbox-triage.py`) now makes all routing decisions before any LLM context is loaded. It produces `routing-plan.json` which conductors consume.
> - **Lifecycle:** Tag-based lifecycle (`#MiYo-Tomo/captured`, `#MiYo-Tomo/active`, etc.) is replaced by frontmatter-based state (`tomo.state`, `tomo.doc_type`). `tag-captured.py` → `mark-captured.py`. State transitions via `state-promoter.py`.
> - **Cleanup:** No vault-executor cleanup phase exists yet. The `active`/`archived` states and archival flow described in §7 are unimplemented. Nothing reads the `[x] Applied` boxes (§5, §8): Hashi plans from the `.json` and ticks them afterwards.
>
> Authoritative sources: [018 SDD](../../../specs/018-agent-architecture-cleanup/solution.md), agent WHY-docs at `docs/tomo/dot_claude/agents/`, skill WHY-docs at `docs/tomo/dot_claude/skills/`.

---

## 1. Purpose

Define the end-to-end inbox processing workflow — Tomo's primary use case. Two-pass model:

```
Capture → Analyse → Suggestions (Pass 1) → User Confirms Direction
        → Instruction Set (Pass 2) → User Applies → Cleanup
```

## 2. Components Used

| Component | Role in Workflow |
|-----------|-----------------|
| User Config | Folder paths, frontmatter schema, templates, lifecycle tags |
| Discovery Cache | MOC matching, classification, tag suggestions |
| Framework Profile | Classification keywords, relationship conventions |
| Template System | Note creation from templates |

## 3. Two-Pass Proposal Model

Inbox processing uses a **two-pass model** where the user reviews Tomo's interpretation before Tomo commits to detailed instructions. The same pattern carries into the Post-MVP Tomo Hashi executor: Pass 1 approves direction, Pass 2 produces the `instructions.md` the user reviews before triggering Hashi to apply the companion `instructions.json`.

| Pass | Tomo Output | User Input |
|------|------------|------------|
| **Pass 1: Direction** | Action Suggestions document — high-level findings, options, alternatives, confidence | Review, approve/deny/modify the *direction* |
| **Pass 2: Details** | Instruction Set — detailed per-note actions based on confirmed direction | Apply the actions manually |

**Why two-pass:**
- User catches Tomo's misclassifications early, before details are generated
- Tomo can offer alternatives ("link to MOC A or MOC B?") with confidence scores
- The instruction set is built from confirmed intent, reducing rejection cycles
- Architecturally consistent with Post-MVP dual vetting (Tomo Hashi reads the Pass-2 `instructions.json` the user approved via the companion `.md`)

## 4. Agents and Executor

| Step | Actor | Responsibility |
|------|-------|----------------|
| Transcribe (Phase 0a, optional) | `voice-transcriber` agent | Transcribe inbox audio files via local Whisper into sibling `.md` fleeting notes |
| Read & Analyse | `inbox-analyst` agent | Read inbox, classify items, find candidates with alternatives |
| Suggest (Pass 1) | `suggestion-builder` agent | Generate Action Suggestions document with options and confidence |
| Review (Pass 1) | **User** | Approve/deny/modify suggestions in Obsidian |
| Build (Pass 2) | `instruction-builder` agent | Read confirmed suggestions, generate detailed Instruction Set |
| Apply (outside inbox) | **User (MVP)** / Tomo Hashi (Post-MVP) | Manually perform approved changes in Obsidian (MVP); Hashi reads `instructions.json` and applies via the Obsidian Plugin API (Post-MVP) |
| Cleanup (inbox-side) | `vault-executor` agent | Tag instruction set, tag inbox items, archive within inbox folder |

> **⚠️ Deviation (XDD-004)**
> **Original**: 4-agent sequential model — `inbox-analyst` analyses all items, then `suggestion-builder` generates a monolithic suggestions document.
> **Actual**: Fan-out pipeline with `inbox-orchestrator` + per-item `inbox-analyst` subagents + reducer.
> - Phase A: Orchestrator builds JSONL state file + distilled shared context (`shared-ctx.json`). Since spec 040 no subagent reads it whole: each reads the MOC names (~1.2 KB at 64 MOCs) plus a ~8 KB settings batch, and fetches full detail only for the MOCs it nominates (at most 20). See [spec 040](../../../specs/040-relevant-mocs-per-item/solution.md).
> - Phase B: 3-5 parallel subagents, one per inbox item, each returns structured JSON
> - Phase C: Orchestrator reduces per-item results into final suggestions document
> - `suggestion-builder` agent was **retired** (merged into orchestrator's reducer logic)
> **Reason**: Context budget constraint — ~50 items at full context hits 200K tokens. Fan-out keeps per-subagent context under 80K.
> **See**: [specs/004-inbox-fanout-refactor/solution.md](../../../specs/004-inbox-fanout-refactor/solution.md)

**MVP execution boundary:** Tomo writes only to the inbox folder. All vault content changes outside the inbox are performed by the user. See [Tier 1 §7 Execution Model](../../tier-1/pkm-intelligence-architecture.md#7-execution-model).

## 4b. Optional Pre-Step: Voice Transcription (Phase 0a)

When `.enabled = true` in `$INSTANCE_PATH/voice/config.json` (opt-in at
install time via the wizard; mirrored from `tomo-install.json`),
`/inbox` runs a conditional Phase 0a before the main pipeline.

- **Agent**: `voice-transcriber` (invoked by `inbox-orchestrator`).
- **Discovery**: `kado-search` the inbox folder for audio extensions
  (`.m4a`, `.mp3`, `.wav`, `.ogg`, `.opus`, `.flac`, `.aac`).
- **Idempotency**: per audio file, skip if a sibling `<basename>.md`
  already exists. Transcription never overwrites a hand-written note.
- **Batch execution**: one `scripts/voice-transcribe.py` invocation for
  the whole run — faster-whisper loads the model once, transcribes all
  queued audios, exits. No daemon.
- **Output**: sibling `<basename>.md` per audio, matching the standard
  inbox-note convention (plain-text metadata block, `---` separator,
  audio embed `![[…]]`, per-segment `> [!voice] mm:ss` callouts).
- **Failure isolation**: any voice failure (missing model, transcription
  error) is confined to the voice summary — the text inbox pipeline
  continues unaffected.

Transcripts are indistinguishable from hand-typed fleeting notes to
the rest of the pipeline — step 1 ("Read Inbox") discovers them the
same way it would any other `.md` in the inbox folder. Pass 1
classification treats them as ordinary content.

**Spec**: [specs/009-voice-memo-transcription](../../../specs/009-voice-memo-transcription/README.md)
(adds Phase 0a to the orchestrator; Phase 0b is the pre-existing resume
detection).

## 5. Workflow (2-Pass)

```
Manual trigger: /inbox
       │
       ▼
  ┌─────────────────────┐
  │  1. Read Inbox       │  inbox-analyst reads all files in inbox folder
  │     via Kado         │  kado-search (listDir) + kado-read per file
  └──────────┬──────────┘
             │
             ▼
  ┌─────────────────────┐
  │  2. Analyse          │  For each file, determine:
  │     Each Item        │  - Type (fleeting note, coding insight, etc.)
  │                      │  - Date relevance
  │                      │  - MOC candidates with alternatives + confidence
  │                      │  - Classification candidates (top N)
  │                      │  - Tracker matches
  │                      │  - Atomic note worth?
  └──────────┬──────────┘
             │
             ▼
  ┌─────────────────────────────────────┐
  │  PASS 1                              │
  │                                      │
  │  3. Generate Action Suggestions      │  suggestion-builder writes ONE
  │                                      │  document to inbox folder.
  │                                      │  Per-item findings with:
  │                                      │  - Source link to inbox file
  │                                      │  - Suggested action(s)
  │                                      │  - Alternative options ranked
  │                                      │    by confidence (e.g., MOC A
  │                                      │    85%, MOC B 60%)
  │                                      │  - Reasoning
  │                                      │  - Optional context links
  │                                      │  Tag: #MiYo-Tomo/proposed
  └──────────┬──────────────────────────┘
             │
             ▼
  ┌─────────────────────────────────────┐
  │  4. User Reviews Suggestions         │  User opens suggestions document
  │     (Direction Approval)             │  in Obsidian. For each item:
  │                                      │  - Approve as-is
  │                                      │  - Pick alternative
  │                                      │  - Modify (write own MOC, tags,
  │                                      │    title, etc.)
  │                                      │  - Deny (skip this item)
  │                                      │
  │                                      │  User then signals "ready" by
  │                                      │  changing the suggestions doc tag
  │                                      │  from #proposed to #confirmed
  └──────────┬──────────────────────────┘
             │
             ▼  next /inbox run picks up #confirmed suggestions docs
  ┌─────────────────────────────────────┐
  │  PASS 2                              │
  │                                      │
  │  5. Build Instruction Set            │  instruction-builder reads the
  │                                      │  confirmed suggestions and
  │                                      │  generates a detailed instruction
  │                                      │  set in the inbox folder.
  │                                      │  Per approved suggestion:
  │                                      │  - Exact action (file path,
  │                                      │    section, link, content)
  │                                      │  - Rendered template content
  │                                      │    (for new notes)
  │                                      │  - Diffs (for modifications)
  │                                      │  Tag: #MiYo-Tomo/instructions
  └──────────┬──────────────────────────┘
             │
             ▼
  ┌──────────────────────────────────────┐
  │  6. APPLY (MVP: User)                 │  USER performs the actions
  │                                       │  in Obsidian:
  │                                       │  - Move new notes from inbox
  │                                       │    to target folder
  │                                       │  - Apply diffs to existing notes
  │                                       │  - Update tracker fields
  │                                       │  - Add MOC links via direct
  │                                       │    [[MOC#Section]] links
  │                                       │
  │                                       │  Post-MVP: Tomo Hashi reads
  │                                       │  instructions.json and applies
  │                                       │  via Obsidian Plugin API (no
  │                                       │  second approval — direction
  │                                       │  was approved in Pass 1 and the
  │                                       │  user signed off on the .md).
  └──────────────┬───────────────────────┘
                 │
                 ▼  user signals done (tag instructions doc as #applied)
  ┌─────────────────────┐
  │  7. Inbox Cleanup    │  vault-executor (inbox-side only):
  │                      │  - Tag processed inbox items: #MiYo-Tomo/active
  │                      │  - Tag suggestions doc: #MiYo-Tomo/archived
  │                      │  - Tag instruction set: #MiYo-Tomo/archived
  │                      │  - Optionally move items to inbox archive folder
  │                      │
  │                      │  All writes via Kado, all within inbox folder
  └─────────────────────┘
```

### Why Two Passes (and not Three)

The user is NOT asked to approve the detailed instruction set separately. Approval happens at the **direction** level (Pass 1). The instruction set is the deterministic expansion of the approved direction. Reviewing details a second time would slow things down without adding meaningful control — the user already saw the alternatives and chose.

When the user applies actions manually in MVP, they read each instruction as they apply it, so they have full visibility regardless.

### State Tracking

State is tracked differently for **source items** vs **workflow documents**:

**Source items** (inbox notes) use frontmatter tags — Tomo-managed:
```
captured  →  active
```

| Tag | What it marks | Set by |
|-----|--------------|--------|
| `#MiYo-Tomo/captured` | Inbox item has been processed by Pass 1 | Tomo (`tag-captured.py` in Phase C) |
| `#MiYo-Tomo/active` | Item's content is now in the vault | Tomo (`vault-executor` cleanup) |

**Workflow documents** (suggestions, instructions) use **checkboxes** — user-facing, no tags:

| Document | State signal | Set by |
|----------|-------------|--------|
| Suggestions | `- [x] Approved` global checkbox at top | User |
| Instructions | `- [x] Applied` per-action checkboxes | User |

Discovery by filename pattern: `*_suggestions.md`, `*_instructions.md`.

> **⚠️ Deviation**
> **Original**: All documents tracked via lifecycle tags (proposed → confirmed → instructions → applied → archived).
> **Actual**: Workflow documents use visible checkboxes instead of tags. Tags on workflow documents were dropped because frontmatter tags are not easily accessible to the user in Obsidian. Source items still use tags because those are Tomo-managed (user never changes them).
> **See**: [specs/006-spec-consolidation/solution.md](../../../specs/006-spec-consolidation/solution.md)

### MVP Execution Boundary

Steps 1-3, 5, and 7 are Tomo operations (read or inbox-folder writes only). Steps 4 and 6 are user operations. Tomo never writes vault content outside the inbox folder.

## 6. Document Formats

### Suggestions Document (Pass 1 output)

- Filename: `YYYY-MM-DD_HHMM_suggestions.md`
- Initial tag: `#MiYo-Tomo/proposed`
- Per-item structure:
  - Source link to inbox file
  - Suggested action with reasoning
  - Alternative options (ranked by confidence)
  - Editable fields (title, MOC choice, tags, classification)
  - Approve / Deny checkbox per item
- User confirms by changing the document tag to `#MiYo-Tomo/confirmed`

### Instruction Set (Pass 2 output)

- Two siblings, same timestamp stem, written in the same Pass-2 run:
  - `YYYY-MM-DD_HHMM_instructions.md` — human-review artifact (per-action
    `- [ ] Applied` checkboxes, visible explanations, wikilinks)
  - `YYYY-MM-DD_HHMM_instructions.json` — canonical machine-readable sibling
    consumed by Tomo Hashi's executor. Contract:
    [`docs/instructions-json.md`](../../../../instructions-json.md) +
    [`tomo/schemas/instructions.schema.json`](../../../../../tomo/schemas/instructions.schema.json).
- Initial tag (on the `.md`): `#MiYo-Tomo/instructions`
- Per approved suggestion: a detailed action ready to be applied
- Action types:
  - **New Note** — Full rendered note content (created in inbox folder by Tomo, user moves to target)
  - **MOC Link** — Direct `[[MOC#Section]]` link, exact text to add
  - **New MOC** — Full rendered MOC content (created in inbox by Tomo, user moves)
  - **Daily Note Update** — Tracker field syntax + value, or content snippet for a section
  - **Tag Update** — Existing note path + tags to add/remove
  - **Note Modification** — Diff (before/after) for an existing note
- User marks as applied by changing tag to `#MiYo-Tomo/applied`

## 7. Multi-Day Coverage

The inbox process covers ALL unprocessed items, not just today's:
- If inbox hasn't been processed for 3 days, all 3 days are covered
- Daily note actions are grouped by date
- Suggestions and instruction sets clearly indicate which date each action relates to

## 8. Run-to-Run State

> **⚠️ Deviation (XDD-004)**
> **Original**: State tracked purely via lifecycle tags on vault documents.
> **Actual**: Fan-out pipeline uses a JSONL state file (`tomo-tmp/state.jsonl`) for intra-run state tracking. Per-item entries are appended as subagents complete. The state file enables resume from partial runs and cross-item deduplication at the reducer stage. Inter-run state uses tags for source items and checkboxes for workflow documents.
> **See**: [specs/004-inbox-fanout-refactor/solution.md](../../../specs/004-inbox-fanout-refactor/solution.md)

`/inbox` is idempotent across runs. On each invocation, Tomo checks for state in this order:

1. **Instruction sets with `[x] Applied` actions?** → Run cleanup (vault-executor) for those, then continue
2. **Suggestions with `[x] Approved`?** → Run Pass 2 (instruction-builder) for those
3. **Fresh inbox items (no `#captured` tag)?** → Run Pass 1 (orchestrator, Steps 1-3)
4. **Nothing pending** → Report idle state, exit

A single user workflow can span multiple `/inbox` invocations:
- Day 1: User runs `/inbox` → gets suggestions, reviews later
- Day 2: User confirms suggestions, runs `/inbox` → gets detailed instructions
- Day 3: User applies instructions, runs `/inbox` → cleanup + new items processed

## 9. Error Handling

- **Kado unavailable:** abort with clear error
- **Partial analysis failure:** skip failed item, continue with rest, report skipped items
- **User confirmed suggestions but introduced contradictions:** report conflict, skip ambiguous items, continue with rest
- **User does not apply some actions in instruction set:** no impact on Tomo — instruction set remains until user tags as applied or deletes
- **Inbox cleanup failure:** log failed cleanup action, continue with remaining; failed cleanups can be retried on next run
- **Stale cache:** warn user, proceed with degraded matching
