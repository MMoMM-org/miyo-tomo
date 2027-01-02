---
title: "/amend: change a filed note through Hashi, with the user's approval"
status: approved
version: "1.11"
date: "2026-12-26"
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
| specId | 051-note-amend |
| architecture | see below |
| sections | all COMPLETE |
| adrs | ADR-1 to ADR-9 CONFIRMED |
| validationPassed | 15 |
| validationPending | 0 |
| nextSteps | Implementation (Phase 1); merge after Kokoro's record |

### ArchitectureSummary

| Field | Value |
|-------|-------|
| pattern | Script-owned lifecycle (new → stage → deliver / drop) with a pure Hashi-mirror module; the model writes only the draft text; delivery through the existing staged inbox writer |
| keyComponents | `amend-instructions.py` (CLI), `lib/hashi_anchor.py` (Hashi mirror, fingerprint, draft checks), `lib/amend_meta.py` (stage state), `lib/amend_set.py` (instruction set + readable file), `note-amend` skill + `/amend` shim, `tomo-note-view` mod, `instructions-dryrun.py`, wire schemas v5, `/review` fingerprint adoption |
| externalIntegrations | Kado MCP gateway (read `.md`, write new inbox files); Hashi ≥ 0.35.0 (accepts `schema_version` "5", checks the fingerprint; heading rules of 0.34.4) |

### SectionStatus

| Name | Status | Detail |
|------|--------|--------|
| Constraints | COMPLETE | |
| Implementation Context | COMPLETE | |
| Solution Strategy | COMPLETE | |
| Building Block View | COMPLETE | |
| Runtime View | COMPLETE | Traced walkthroughs for anchor location and the fingerprint |
| Deployment View | COMPLETE | Release order Hashi → Tomo |
| Cross-Cutting Concepts | COMPLETE | |
| Architecture Decisions | COMPLETE | ADR-1 to ADR-8 confirmed 2026-12-21; ADR-9 2026-12-22 |
| Quality Requirements | COMPLETE | |
| Acceptance Criteria | COMPLETE | 40 PRD criteria traced (PRD v1.2) |
| Risks and Technical Debt | COMPLETE | |
| Glossary | COMPLETE | |

### ADRStatus

| ID | Name | Status |
|----|------|--------|
| ADR-1 | New script, own stage root, pure Hashi-mirror module; the model writes only the draft | CONFIRMED |
| ADR-2 | Section fingerprint: SHA-256 hex, exact bytes, no salt | CONFIRMED |
| ADR-3 | Wire goes to `schema_version` "5" globally, in one step, after Hashi's release | CONFIRMED |
| ADR-4 | The fingerprint is required on every `replace_section`; `/review` computes it too | CONFIRMED |
| ADR-5 | Replace availability is static: Tomo's schema copy decides | CONFIRMED |
| ADR-6 | Templater syntax is refused, never escaped | CONFIRMED |
| ADR-7 | Sections that hold a Tomo marker are refused for both kinds | CONFIRMED |
| ADR-8 | No hook that blocks `kado-write`; docs recommend an inbox-only write key | CONFIRMED |
| ADR-9 | The Kado read is the visibility gate; approval and Hashi's apply are the write gate | CONFIRMED |

---

## Constraints

- **CON-1:** Python 3 standard library only in `tomo/scripts` (runs in the Tomo container). No new dependency.
- **CON-2:** Runtime prose in `tomo/dot_claude` holds only imperatives. Each decision's reason is written to `docs/tomo/<mirrored-path>.md` **before** runtime text is written or changed (repo CLAUDE.md). Every edited managed file bumps its `# version:` header. Skill files are authored through `tcs-helper:skill-author`.
- **CON-3:** No eval-gated file is touched: `synthesis-conductor.md`, `suggestion-conductor.md`, `suggest-handling/SKILL.md`, `inbox.md`, `settings.json`. The new skill uses the existing `Bash(python3 scripts/*.py*)` permission.
- **CON-4:** Tomo writes only new files to the top level of the inbox, through Kado. It never writes the target note (MVP execution boundary; PRD Constraints).
- **CON-5:** Script output and logs carry metadata only. Fields that carry note text exist only on stdout, are named in the privacy test's allowlist with a reason, and never reach stderr (Constitution L2; spec 044 CON-3).
- **CON-6:** The instruction wire is a shared contract. Tomo's `hashi-instructions.schema.json` and Hashi's vendored `src/schema/instructions.schema.json` stay byte-identical. For v5, Hashi wrote the schema text from Tomo's handoff and released it in 0.35.0; Tomo copies the released file byte for byte (Hashi reply 2026-12-22). `instructions.schema.json` is Tomo's producer schema, kept in parity by `tests/test_tomo_schema_parity.py` and `tests/test_035_schema_identity.py`. A schema change follows ADR-029 §7: Hashi accepts and releases first, Tomo moves second.
- **CON-7:** The target is read only through Kado, as a full read (no `partial`): Kado returns `app.vault.read(file)` unchanged (`Kado/src/obsidian/note-adapter.ts:158-176`). A partial read would hash a different string.
- **CON-8:** Live checks run only on `tomo-instance` with the test vault, started by the owner. `tomo-privat` is never touched.

## Implementation Context

### Required Context Sources

#### Documentation Context
```yaml
- doc: docs/XDD/specs/051-note-amend/requirements.md
  relevance: HIGH
  why: "39 criteria this design traces (v1.1 after this SDD)"
- doc: docs/XDD/specs/051-note-amend/README.md
  relevance: HIGH
  why: "Owner decisions and the research synthesis (2026-12-21)"
- doc: _outbox/for-hashi/2026-12-21_tomo-to-hashi_amend-replace-section-guard-and-gaps.md
  relevance: HIGH
  why: "The ask to Hashi; the follow-up handoff fixed the contract in ADR-2; Hashi released it in 0.35.0 (_inbox/from-hashi/2026-12-22_hashi-to-tomo_wire-v5-released-0.35.0.md)"
- doc: docs/XDD/specs/044-note-from-template/solution.md
  relevance: HIGH
  why: "The /note lifecycle (stage, deliver, drop, view, privacy test) this design mirrors"
- doc: docs/XDD/specs/045-weekly-monthly-review/solution.md, docs/XDD/specs/046-review-template-sections/solution.md
  relevance: MEDIUM
  why: "Hashi heading mirror, section_end, replace_section on marked sections (ADR-4 touches this)"
- doc: PRIVACY.md
  relevance: MEDIUM
  why: "Section per workflow; /amend adds one (F7-AC2)"
- doc: evals/README.md
  relevance: LOW
  why: "Confirms no gated file changes (CON-3)"
```

#### Code Context
```yaml
- file: tomo/scripts/note-instructions.py
  relevance: HIGH
  why: "Template for the CLI: subcommands, JSON stdout, exit codes 0-3 (45-56), _create_stage (225-235), _payloads (429-438), remove_view"
- file: tomo/scripts/lib/note_meta.py, tomo/scripts/lib/note_io.py, tomo/scripts/lib/note_paths.py
  relevance: HIGH
  why: "draw_stem (89), mark_step_done/failed (179-191), atomic_write_text, vault_note / is_inside"
- file: tomo/scripts/lib/staged_delivery.py
  relevance: HIGH
  why: "StagedDelivery (86), deliver_step (125), DeliveryStop (49), stable_block (60)"
- file: tomo/scripts/lib/render_md.py
  relevance: HIGH
  why: "render_instructions_md (1001); insert_under_marker (319-341) and replace_section (343-358) blocks; tomo block (605-625)"
- file: tomo/scripts/lib/doc_frontmatter.py
  relevance: MEDIUM
  why: "merge_tomo_block_into_markdown (177)"
- file: tomo/scripts/lib/review_hashi_text.py, tomo/scripts/lib/review_md.py
  relevance: HIGH
  why: "split_lines (65), fenced_mask (74), hashi_headings (88), bare (103); section_end (96)"
- file: tomo/scripts/lib/review_actions.py
  relevance: HIGH
  why: "replace_section emission (342-344) carries the fingerprint (ADR-4); `_resolved` was removed in T3.5, `_first` (192-196) stays beside `hashi_anchor.headings`/`occurrences` (T3.5 refusals: `_insertion` 218-244, `_existing_note` 314-364)"
- file: tomo/scripts/lib/template_syntax.py
  relevance: MEDIUM
  why: "TEMPLATER_RE (32) for the refusal (ADR-6)"
- file: tomo/scripts/lib/kado_client.py, tomo/scripts/lib/wire_version.py
  relevance: HIGH
  why: "read_note (173) returns content + modified; wire_schema_version (30)"
- file: tomo/scripts/instructions-dryrun.py
  relevance: HIGH
  why: "REQUIRED_FIELDS_BY_KIND (24-36) lacks every modify action; describe (54-99)"
- file: tomo/schemas/instructions.schema.json, tomo/schemas/hashi-instructions.schema.json
  relevance: HIGH
  why: "const \"4\" vs enum [\"3\",\"4\"]; the v5 change (ADR-3)"
- file: tomo/dot_claude/skills/tomo-note-view/hooks/register.tsx, tomo/dot_claude/skills/note-from-template/SKILL.md, tomo/dot_claude/commands/note.md
  relevance: MEDIUM
  why: "VIEW_PATH (12); the skill + shim pattern /amend copies"
- file: tests/test_note_privacy.py, tests/test_review_privacy.py, tests/note_fake_vault.py, tests/test-instructions-dryrun.py, tests/test_review_instructions.py, tests/test_review_section_plan.py
  relevance: HIGH
  why: "Privacy allowlist walk; the fake vault; dry-run per-kind tests; the /review suites that pin the mirror"
- file: /Volumes/Moon/Coding/MiYo/Hashi/src/actions/replaceSection.ts, insertUnderMarker.ts, anchorResolver.ts, sectionLocator.ts, markdownStructure.ts, blockInsert.ts, processResolved.ts
  relevance: HIGH
  why: "What Hashi does at apply (read at 8fca827, then PR #222 = 0.34.4 and PR #223 = 0.35.0); ADR-2's span; markdownStructure.ts:65-86 the patched heading rules"
```

#### External APIs
```yaml
- service: Kado (MiYo MCP gateway)
  doc: Kado/src/obsidian/note-adapter.ts:158-176
  relevance: HIGH
  why: "Full note read returns the raw file text"
- service: Hashi (miyo-tomo-hashi)
  doc: Hashi src/schema/validator.ts:85-113; src/actions/*.ts
  relevance: HIGH
  why: "Schema-only validation, version check, modify-action executors"
```

### Implementation Boundaries

- **Must Preserve:**
  - `/note`: its stage root `tomo-tmp/note/`, `note-session` listing, `view.md`, STEPS and messages; only its view removal changes (it also removes `tomo-tmp/amend/view.md`, exclusive views, T4.3 review).
  - `/review` behaviour, except the added fingerprint on its `replace_section` (ADR-4) and the T3.5 refusals of anchors Hashi 0.34.4+ would fail or misplace (ambiguity counted through `hashi_anchor.occurrences`; with off-limits rows the whole-note `hashi_anchor.mirrors_agree` check; see Error Handling, T3.5 producer refusals). `tests/test_review_instructions.py` and `tests/test_review_section_plan.py` stay green without edits in Phases 1-2; in Phase 3 only the `schema_version` lines, the new-field assertions and the T3.5 refusal cases change (T3.2, T3.3, T3.5).
  - The exit-code meanings of `note-instructions.py` and `review-instructions.py`.
  - Every other producer's set shape (only `schema_version` moves to "5").
- **Can Modify:**
  - `instructions-dryrun.py`; `review_actions.py` (fingerprint, T3.5 refusals); `review_section_plan.py`, `review_delivery.py` and `periodic-review/reference/pass2.md` (T3.5 refusals); `suggestions-reducer.py` (T3.5 tag-handler marker guard); both instruction schemas (ADR-3); the `tomo-note-view` mod (second view path, neutral `/note-draft` replies); `note-instructions.py` and `lib/note_meta.py` (exclusive views: `VIEW_FILE` defined once, `remove_view` shared); `/tomo-help` (menu entry); `PRIVACY.md`; user docs (`docs/workflows/amend.md`, `docs/workflows/note.md`, `docs/setup.md`, `docs/usage.md`, `docs/README.md`, `README.md`).
- **Must Not Touch:** eval-gated files (CON-3); `note-from-template` skill and `note.md`; Kado; Hashi (changes there go through the handoff).

### External Interfaces

#### System Context Diagram

```mermaid
graph LR
    U[Amender] -->|"/amend or plain words"| S[note-amend skill]
    S -->|Bash| A[amend-instructions.py]
    S -->|writes draft.md| T[(tomo-tmp/amend/STEM)]
    A --> T
    A --> H[lib/hashi_anchor]
    A --> M[lib/amend_set]
    A -->|read_note full| K[(Kado)]
    A -->|StagedDelivery: 2 new files| K
    K --> V[(Vault inbox)]
    V -->|"STEM_instructions.json + .md"| HA[Hashi]
    HA -->|vault.process: check fingerprint, write| N[(Target note)]
    R[review-instructions.py] --> H
```

#### Interface Specifications

| Interface | Direction | Shape | Notes |
|-----------|-----------|-------|-------|
| `kado-read` `operation=note` | Tomo → Kado | `{path}` → `{content, created, modified, size}` | Full read only (CON-7). `KadoNotFoundError` and any non-conflict `KadoToolError` both become `unreadable`; transport and auth errors are exit 1 |
| `kado-write` (create) | Tomo → Kado | two new files at `<inbox>/<stem>_instructions.json` and `.md` | Through `StagedDelivery`; identical existing text = done, other text = `exists` (exit 3) |
| Instruction set v5 | Tomo → Hashi | see Internal API Changes | Hashi validates against its schema, applies, writes the run log |
| `hashi-capabilities` | — | none | Not used (ADR-5) |

### Project Commands

```bash
# Tests (host, repo venv)
./venv/bin/python -m pytest -q -p no:cacheprovider
./venv/bin/python -m pytest -q tests/test_amend_instructions.py tests/test_hashi_anchor.py tests/test_amend_privacy.py tests/test-instructions-dryrun.py
# Lint
./venv/bin/ruff check tomo/scripts tests
# Mod tests (tomo-note-view)
./venv/bin/python -m pytest -q -p no:cacheprovider tests/test_tomo_note_view_mod.py  # wraps `claude plugin test` on an installed-layout copy; the mod has no package.json
# Dry-run a delivered set
python3 tomo/scripts/instructions-dryrun.py <set.json>
# Sync to the test instance (owner starts live checks)
scripts/update-tomo.sh --instance tomo-instance
```

## Solution Strategy

- **Architecture pattern:** a script owns the whole lifecycle, as `/note` does: `new` (read and check the target), `stage` (check the draft, write the view), `deliver` (re-read, build, write two inbox files), `drop`. The model's only write is the draft text (`draft.md`). It never reads the vault itself and never writes JSON. Every decision Hashi will repeat at apply (which heading, which span, whether the block is already present) is computed by a pure module that mirrors Hashi line for line.
- **Integration approach:** additive. A new script, two new lib modules, a new skill and shim. Existing pieces are called, not changed: `KadoClient.read_note`, `StagedDelivery`, `render_instructions_md`, `stable_block` with `sources=[]`, `review_hashi_text`, `review_md.section_end`. The changes to existing files are confined to the dry-run, the schemas (v5), `/review`'s `replace_section` (fingerprint), the view mod (second path) and docs.
- **Justification:** the research found `/review` already delivering modify actions into existing notes through exactly these pieces, and its insert-only sets apply live. A separate stage root keeps `/note` untouched (owner decision). A pure mirror module makes every refusal testable without Kado or Hashi.
- **Key decisions:** ADR-1 to ADR-8 below.

## Building Block View

### Components

```mermaid
graph TD
    SK[note-amend SKILL.md] --> CLI[amend-instructions.py]
    SH[commands/amend.md] --> SK
    CLI --> META[lib/amend_meta.py]
    CLI --> ANC[lib/hashi_anchor.py]
    CLI --> SET[lib/amend_set.py]
    SET --> ANC
    SET --> RMD[lib/render_md.render_instructions_md]
    SET --> SD[lib/staged_delivery.stable_block]
    CLI --> SDL[lib/staged_delivery.StagedDelivery]
    CLI --> KC[lib/kado_client.read_note]
    ANC --> RHT[lib/review_hashi_text]
    ANC --> RMS[lib/review_md.section_end]
    RA[lib/review_actions] --> ANC
    MOD[tomo-note-view mod] -.reads.-> VIEW[(tomo-tmp/amend/view.md)]
    DRY[instructions-dryrun.py]
```

| Component | Single responsibility |
|-----------|----------------------|
| `note-amend` skill | The conversation: gather target, heading, kind and placement; write the draft; ask for approval; report. Calls only `amend-instructions.py`. |
| `commands/amend.md` | Shim: invokes the skill in this session. |
| `amend-instructions.py` | CLI: argparse, dispatch, output contract, exit codes; stage files, delivery and drop (≤ ~400 LOC). |
| `lib/amend_target.py` | Target checks for `new`: inbox path, full Kado read, `unreadable` mapping, `locate`, marker, availability (ADR-5). |
| `lib/hashi_anchor.py` | Pure Hashi mirror: headings, anchor location, ambiguity count (`occurrences`), agreement with `review_hashi_text` (`body_headings`, `mirrors_agree`), section span and body, fingerprint, block presence, draft findings, marker detection. |
| `lib/amend_meta.py` | Stage state: `AmendMeta`, stage root, read/write `meta.json`, list stages. |
| `lib/amend_set.py` | Build the action, the set envelope, the readable file and the view text. |
| `instructions-dryrun.py` | Accepts and describes `insert_under_marker` and `replace_section` (with the fingerprint in v5). |
| Wire schemas | `instructions.schema.json` `const "5"` with the required fingerprint; `hashi-instructions.schema.json` = Hashi's v5 copy. |
| `review_actions.py` | Adds the fingerprint to its `replace_section` through `hashi_anchor.section_fingerprint`; T3.5: `place-ambiguous`, the "Tomo Review" replace's `place-missing` / `user-heading-collision` checks, `landing-off-limits` on mirror disagreement. |
| `lib/review_section_plan.py` | T3.5: `section-ambiguous` counted through `hashi_anchor.occurrences`; with off-limits rows headings read after the frontmatter (`body_headings`) and mapped inserts and re-run replaces stop `landing-off-limits` unless `mirrors_agree`. |
| `lib/review_delivery.py` | T3.5: `place-ambiguous` joins `REFUSING`. |
| `suggestions-reducer.py` | T3.5: `annotate_tag_handler_group_guards` counts the marker heading through `hashi_anchor.occurrences`: more than one → `marker_ambiguous`, none → `marker_missing` (no Approve box either way). |
| `periodic-review/reference/pass2.md` | T3.5: the `place-ambiguous` branch; `user-heading-collision` worded for any same-name heading. |
| `tomo-note-view` mod | Shows `tomo-tmp/amend/view.md` beside the approval question, as it does `/note`'s view. |

### Directory Map

```
tomo/scripts/
├── amend-instructions.py            # NEW: drafts / new / stage / deliver / drop
├── note-instructions.py             # MODIFY: view removal also removes the amend view (T4.3 review)
├── instructions-dryrun.py           # MODIFY: modify-action kinds, v5 fingerprint
├── suggestions-reducer.py           # MODIFY: tag-handler marker_ambiguous / marker_missing guard (T3.5)
└── lib/
    ├── hashi_anchor.py              # NEW: pure Hashi mirror (+ fingerprint)
    ├── amend_meta.py                # NEW: AmendMeta, stage root tomo-tmp/amend/, remove_view (both views)
    ├── note_meta.py                 # MODIFY: VIEW_FILE defined once for both stage roots
    ├── amend_set.py                 # NEW: action, envelope, readable file, view
    ├── amend_target.py              # NEW: target checks for `new`
    ├── review_actions.py            # MODIFY: fingerprint on replace_section (ADR-4), T3.5 refusals
    ├── review_section_plan.py       # MODIFY: occurrences, body_headings, mirrors_agree (T3.5)
    └── review_delivery.py           # MODIFY: place-ambiguous in REFUSING (T3.5)
tomo/schemas/
├── instructions.schema.json         # MODIFY: const "5", fingerprint required on replace_section
└── hashi-instructions.schema.json   # REPLACE: byte copy of Hashi's v5 schema
tomo/dot_claude/
├── commands/amend.md                # NEW: shim
├── commands/tomo-help.md            # MODIFY: /amend menu entry and topic
└── skills/
    ├── note-amend/SKILL.md          # NEW
    ├── periodic-review/reference/pass2.md  # MODIFY: place-ambiguous branch (T3.5)
    └── tomo-note-view/hooks/register.tsx  # MODIFY: VIEW_PATHS (amend first)
docs/tomo/
├── scripts/amend-instructions.md    # NEW WHY page
├── scripts/note-instructions.md     # MODIFY: exclusive views
├── scripts/lib/note_meta.md         # MODIFY: VIEW_FILE
├── scripts/lib/hashi_anchor.md      # NEW
├── scripts/lib/amend_meta.md        # NEW
├── scripts/lib/amend_set.md         # NEW
├── scripts/lib/review_actions.md    # MODIFY: fingerprint (ADR-4), T3.5 refusals
├── scripts/lib/review_section_plan.md  # MODIFY: T3.5 ambiguity and mirror agreement
├── scripts/lib/review_delivery.md   # MODIFY: place-ambiguous (T3.5)
├── scripts/suggestions-reducer.md   # MODIFY: marker_ambiguous guard (T3.5)
├── dot_claude/commands/amend.md     # NEW
├── dot_claude/commands/tomo-help.md  # MODIFY: /amend entry
├── dot_claude/skills/periodic-review.md  # MODIFY: place-ambiguous (T3.5)
└── dot_claude/skills/note-amend.md  # NEW (+ tomo-note-view.md update)
tests/
├── test_hashi_anchor.py             # NEW (+ shared fingerprint vectors)
├── test_amend_meta.py               # NEW
├── test_amend_set.py                # NEW
├── test_amend_instructions.py       # NEW (lifecycle, refusals, delivery, resume)
├── test_amend_privacy.py            # NEW (allowlist walk)
├── test_amend_docs.py               # NEW (WHY pages, guide, PRIVACY, Hashi version)
├── test_note_amend_skill.py         # NEW (prose pins)
├── test_amend_e2e.py                # NEW
├── test_051_t3_2_wire_v5.py         # NEW (v5 schemas, producers, vendored pin)
├── test_051_t3_3_review_fingerprint.py  # NEW (/review replace fingerprint)
├── test_051_t3_5_ambiguous_anchors.py  # NEW (no producer emits an ambiguous anchor; mirror agreement)
├── wire_v5_fixture.py               # NEW (shared fingerprint constant, pre-v5 schema helper; not collected)
├── test_tag_handler_group_guards.py  # MODIFY (marker_ambiguous, marker_missing on count 0)
├── test_note_instructions.py        # MODIFY (exclusive views)
├── test_tomo_note_view_mod.py       # MODIFY (amend view path, header regex)
├── test_044_why_docs.py             # MODIFY (exclusive-view pins)
├── test_051_close_out_gaps.py       # NEW (close-out)
├── test-instructions-dryrun.py      # MODIFY
├── test_046_t6_1_wire_v4.py         # MODIFY (producer list + v5 version lines)
└── test_review_*, test_046_t6_4_*, other v4-pinned tests  # MODIFY (T3.2 list)
tomo/schemas/shapes/instructions.shape.json  # MODIFY (v5)
tests/fixtures/048-docs-shots/expected/instructions_json.json  # MODIFY (v5)
tomo/dot_claude/skills/tomo-note-view/  # MODIFY: register.tsx, its test, plugin.json
PRIVACY.md, docs/setup.md             # MODIFY: "During /amend", inbox-only key, Hashi 0.35.0 first
docs/workflows/amend.md               # NEW: user guide (+ links in docs/README.md, docs/usage.md, README.md; docs/workflows/note.md reply text)
docs/XDD/specs/051-note-amend/live-walk.md, close-out.md  # NEW (Phase 5)
```

### Interface Specifications

#### Interface Documentation References

```yaml
- doc: tomo/schemas/instructions.schema.json
  relevance: HIGH
  sections: [insert_under_marker, replace_section, schema_version]
- doc: docs/tomo/scripts/amend-instructions.md (new)
  relevance: HIGH
  sections: [output contract, exit codes]
```

#### Data Storage Changes

No database. Local stage under the instance root:

```
tomo-tmp/amend/<stem>/
  meta.json      # AmendMeta (no note text)
  section.md     # the heading block before the target, the target section with its subsections,
                 # and the heading block after: what the model drafts from (a note of only
                 # two or three heading blocks and no preamble is copied whole)
  draft.md       # the new text, written by the model
  payloads.json  # set JSON + readable file text during delivery (resume)
tomo-tmp/amend/view.md  # approval view, rewritten by stage, removed at the start of every subcommand
```

The full note text is never stored. `deliver` re-reads it.

#### Internal API Changes

**CLI `amend-instructions.py`** (run from the instance root; stdout is one JSON object with `status`; exit 0 answered state, 1 Kado transport/config, 2 invocation/config/local I/O, 3 inbox name taken):

| Subcommand | Arguments | Output (`status` and fields) |
|------------|-----------|------------------------------|
| `drafts` | — | `ok`, `drafts:[{stem, target, anchor, kind, created, steps_done, failed_step, frozen}]`, `stale:[stem]` (from `AmendListing.stale_stages`) |
| `new` | `--target <vault .md>` `--anchor "<heading>"` `--kind insert\|replace` `[--placement inside\|before]` | `ok`: `stem, target, anchor, level, kind, placement, section_file`; `refused`: `problems:[in-inbox \| unreadable \| anchor-missing \| anchor-duplicate \| anchor-templater \| marked-section \| replace-unavailable]`, `headings?:[{text, level}]`, `occurrences?:[{text, level, line}]` |
| `stage` | `--stem S` `[--placement inside\|before]` | `ok` (view written) or `refused`: `check:{ok, findings:[{check, status: "FAIL", detail, fix}]}` (shape of `template_syntax._finding`), `target, anchor, kind, placement` |
| `deliver` | `--stem S` `[--restem]` | `delivered`: `instructions_json, instructions_md, target, anchor`; `changed`: `frozen, stem` (note differs from `new`); `refused`: `problems:[unreadable], frozen, stem` (note moved or deleted since `new`; nothing written, stage kept) or `check:{ok: false, findings}, target, anchor, kind, placement, frozen, stem` (the draft fails against the full re-read note; nothing written, stage kept); `failed`: `step, stem` (exit 1; `step` is `kado_config` when Kado is not configured, else the upload step); `exists`: `step, exists_path, frozen, stem` (exit 3; `--restem` only when not frozen; `stem` is the draft's stem as the run ended, the new one after `--restem`) |
| `drop` | `--stem S` | `ok`: `removed, steps_done, landed:[inbox paths]`; an unknown stem answers `ok` with `removed: false` |

`new --placement` defaults to `inside` (end of section). `findings[].check` ∈ `blank | already-present | heading-level | open-fence | templater`. `detail` names the class and a draft line number, never text.

**`lib/hashi_anchor.py`** (pure; no Kado, no clock):

```python
Heading = Tuple[int, int, str]                       # (line, level, hashi_text)
def headings(text: str) -> List[Heading]            # Hashi 0.34.4 rules: one trailing \r ignored, frontmatter headings dropped
def body_headings(lines: Sequence[str]) -> List[Heading]   # review_hashi_text.hashi_headings(lines) without the leading frontmatter's headings
def mirrors_agree(text: str) -> bool               # body_headings(split_lines(text)[0]) == headings(text): same line, level, text; differs only on a body line ending in \r
def occurrences(text: str, value: str) -> int      # headings(text) whose text is exactly value (closing hashes kept): Hashi's ambiguous-anchor count
@dataclass(frozen=True)
class Located:
    status: Literal["found", "missing", "duplicate"]
    heading: Optional[Heading]        # set when found
    occurrences: List[Heading]        # every bare()-equal heading when duplicate

def locate(text: str, wanted: str) -> Located
def section_span(text: str, heading: Heading) -> Tuple[int, int]   # [start, end) over split_lines(text)[0]; ValueError if heading not in headings(text)
def section_body(text: str, heading: Heading) -> str               # "\n".join(lines[start:end])
def section_fingerprint(text: str, heading: Heading) -> str        # ADR-2
def marked(text: str, heading: Heading) -> bool                    # ADR-7
def block_present(text: str, content: str) -> bool                 # whole note: stricter than Hashi's section-scoped check (deliberate)
def draft_findings(content: str, anchor_level: int, note_text: str) -> List[dict]   # {check, status "FAIL", detail "<check> at draft line N", fix}
```

**`lib/amend_set.py`** (pure; every function raises `ValueError` on a missing or duplicate anchor, a placement outside `inside|before`, or a replace fingerprint that differs from `meta.section_sha256`):

```python
def build_action(meta: AmendMeta, content: str, note_text: str) -> dict   # one action I01; insert content trimmed + one final blank line; replace content + final "\n"
def build_set(meta: AmendMeta, content: str, note_text: str) -> dict      # envelope: schema_version (wire_schema_version), type, generated, profile, md_peer, [action]
def render_readable(meta: AmendMeta, actions: list) -> str                # render_instructions_md + view line + stable_block(..., sources=[])
def render_view(meta: AmendMeta, content: str, note_text: str) -> str     # header + diff fence (inbox names from meta.stem)
def needs_blank_after(lines: List[str], point: int) -> bool               # review_section_plan rule, copied
```

**`lib/amend_meta.py`**: `AMEND_STEPS = ("instructions_json", "instructions_md")`; `stage_root(base)`, `stage_dir(base, stem)` (ValueError on a malformed stem), `read_meta(stage) -> AmendMeta` (`MetaError`, class-only messages; enforces placement None iff kind == replace, insert placement in inside|before, non-empty stem/target/anchor), `write_meta(stage, meta)` (serialise first, atomic write), `list_stages(base) -> AmendListing(drafts, stale_stages)`, `remove_stage(base, stem) -> bool`, `create_stage(base, now=None) -> (stem, stage)` (draws from `note_meta.draw_stem`, skips taken seconds), `restem_stage(base, meta) -> (stem, stage)` (drops `payloads.json`, writes the new stem into `meta.json`, renames the stage onto the reserved empty one; on failure the old stem goes back and the reserved one is removed), `finish_restems(base)` (called by `drafts` before it lists: does the rename a cut `restem_stage` left out), `step_targets(meta)` (`<inbox><stem>_instructions.json|.md`), `write_payloads(stage, payloads)` / `read_payloads(stage)` (`MetaError` when missing or unusable), `remove_view(base)` (removes both `tomo-tmp/amend/view.md` and `tomo-tmp/note/view.md`; `VIEW_FILE` comes from `note_meta`), plus the small stage-file helpers moved from the CLI.

**`lib/amend_target.py`** (Kado through an injected client factory): `read_amend_config(path) -> {inbox, profile}` (`ConfigError`), `replace_available() -> bool` (ADR-5, reads `$defs.replace_section.properties` of the schema copy), `pre_read_problems(target, anchor, kind, inbox) -> [problem]` (no Kado), `read_target(client, target) -> TargetRead | None` (one full read; None on NOT_FOUND or a non-conflict tool error), `check_anchor(text, anchor) -> AnchorCheck`, `section_context(text, heading) -> str`, `check_new(client_factory, target, anchor, kind, inbox) -> NewCheck` (the client is built only after the pre-read checks pass).

**Wire v5** (Hashi 0.35.0's shape; the producer `instructions.schema.json` uses the same conditional so `tests/test_tomo_schema_parity.py` rule 2 holds):

```json
"schema_version": {"const": "5"},              // producer; Hashi's mirror: enum ["3","4","5"]
"replace_section": {
  "required": ["id", "action", "target_path", "anchor", "content"],
  "properties": {"expected_section_sha256": {"type": "string", "pattern": "^[0-9a-f]{64}$"}}
},
// top level: if schema_version == "5" then every action with action == "replace_section" requires expected_section_sha256
```

ADR-5 reads availability from the presence of the `expected_section_sha256` property on `replace_section`.

`insert_under_marker` is unchanged. Tomo emits `anchor.type = "heading"` and `placement ∈ {inside, before}` only.

#### Application Data Models

```pseudocode
ENTITY: AmendMeta (NEW, tomo-tmp/amend/<stem>/meta.json)
  FIELDS:
    stem, run_id, created, generated, profile, inbox
    target            # vault path, .md
    anchor            # Hashi heading text as emitted
    anchor_level      # 1-6
    kind              # insert | replace
    placement         # inside | before | null (replace)
    note_sha256       # SHA-256 of the full note text at `new`
    section_sha256    # ADR-2 fingerprint at `new` (replace; also recorded for insert)
    note_modified     # Kado int, diagnostic only
    steps_done, failed_step
  BEHAVIORS:
    frozen() -> bool  # steps_done or failed_step in the amend steps (mirrors note_meta.is_frozen): an upload may have landed unrecorded
```

#### Integration Points

```yaml
- from: amend-instructions.py
  to: Kado
  protocol: MCP via KadoClient
  data_flow: "1 full read at new; at most 5 calls at deliver (1 full read, 2 path checks, 2 creates)"
- from: Hashi
  to: target note
  protocol: Obsidian vault.process
  data_flow: "re-resolve anchor; for replace compare expected_section_sha256; write or fail"
```

### Implementation Examples

#### Example: locating the anchor (traced)

Note text (`Atlas/202 Notes/Ikigai.md`):

```
---
# a yaml comment
title: Ikigai
---
# Ikigai
## Hintergrund: Ikigai
Text A
### Herkunft
Text B
## Notizen
```

`headings(text)` (Hashi 0.34.4 rules: column 0, any level, fenced lines skipped, **frontmatter skipped**, one trailing `\r` ignored). Implementation: `hashi_headings` over the lines with one trailing `\r` stripped, then drop the headings inside the frontmatter span (line 0 is `---` after trimming trailing JS whitespace only, as Hashi's `trimEnd`; through the next such line; no closing line means no frontmatter). The frontmatter lines are not blanked: Hashi computes the fence mask over all lines.

| line | level | hashi_text |
|------|-------|-----------|
| 4 | 1 | `Ikigai` |
| 5 | 2 | `Hintergrund: Ikigai` |
| 7 | 3 | `Herkunft` |
| 9 | 2 | `Notizen` |

- `locate(text, "Hintergrund: Ikigai")` → one candidate → `found (5, 2, "Hintergrund: Ikigai")`.
- `locate(text, "Ikigai")` → candidates are compared by `bare()`, so line 4 only → `found`. A second `# Ikigai` anywhere → `duplicate` with both occurrences. `bare()` is deliberately conservative: `## X` and `## X ##` count as duplicates although Hashi tells them apart.
- `section_span(text, (5,2,…))` → `section_end((headings, []), index, n_lines, cut_at_rule=False)` (it takes the heading's index) stops at the next heading of level ≤ 2 → line 9 → span `[6, 9)` = `Text A`, `### Herkunft`, `Text B`. Sub-heading included (PRD Rule 1).
- `insert inside` lands before line 9; `insert before` lands before line 5.

#### Example: the fingerprint (shared vectors with Hashi)

```python
def section_fingerprint(text, heading):
    start, end = section_span(text, heading)
    lines = split_lines(text)[0][start:end]          # split("\n"), last "" dropped
    lines = [l[:-1] if l.endswith("\r") else l for l in lines]
    return sha256("\n".join(lines).encode("utf-8")).hexdigest()
```

| note | heading | body | sha256 |
|------|---------|------|--------|
| `# T\n\n## A\nx\n\n### s\ny\n## B\nz\n` | `A` | `x\n\n### s\ny` | `34facf5e30e84d478fd73330747250878f91fd0b39e1e42c4548870494088249` |
| same | `B` (EOF) | `z` | `594e519ae499312b29433b7dd8a97ff068defcba9755b6d5d00e84c524d67b06` |
| `## E\n## F\n` | `E` (empty) | `` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |

Never `str.splitlines()`: it also splits on `\x0b`, `\x1c-\x1e`, `\x85`, `\u2028`, `\u2029` and would hash a different span.

#### Test Examples as Interface Documentation

```python
def test_fingerprint_matches_hashi_vector():
    note = "# T\n\n## A\nx\n\n### s\ny\n## B\nz\n"
    h = hashi_anchor.locate(note, "A").heading
    assert hashi_anchor.section_fingerprint(note, h) == "34facf5e30e84d478fd73330747250878f91fd0b39e1e42c4548870494088249"

def test_new_refuses_duplicate_heading(fake_vault):
    fake_vault.put("Atlas/N.md", "## X\na\n## X\nb\n")
    out = run("new", "--target", "Atlas/N.md", "--anchor", "X", "--kind", "insert")
    assert out["status"] == "refused" and out["problems"] == ["anchor-duplicate"]
    assert not inbox_files(fake_vault)
```

## Runtime View

### Primary Flow

#### Primary Flow: add a section (#299 ikigai case)

1. User: "Add a section on the origin of the ikigai diagram under 'Hintergrund: Ikigai' in my ikigai book note" (or `/amend …`). The skill fires (F1-AC1/2).
2. Skill runs `amend-instructions.py drafts`; if any, it offers resume or drop first (F6-AC2).
3. Skill asks in plain text for anything missing (F1-AC3), then runs `new --target … --anchor … --kind insert --placement inside`.
4. Script: inbox check → full Kado read → `locate` (CRLF lines read as Hashi's patched parser does) → marker check → writes `meta.json` (with `note_sha256`, `section_sha256`) and `section.md` → `ok`.
5. Skill reads `section.md`, writes `draft.md` in the note's language, runs `stage`.
6. Script (no Kado call): `draft_findings` against `section.md` → on pass writes `view.md` → `ok`. On a finding → `refused`, no Deliver (F3-AC6/7/8).
7. Skill asks Deliver / Change something / Abort with the view in every option preview; the mod shows `view.md` (F3-AC4). Without AskUserQuestion, or when the user asks to see the draft, the same question in plain text after the full view.
8. Deliver → script re-reads the note; unreadable → `refused unreadable`, nothing written; `sha256(content) != note_sha256` → `changed`, nothing written (F4-AC5); `draft_findings` against the full note fails → `refused` with `check`, nothing written. Else (`--restem` moves the stage only now) builds the set and readable file, runs `StagedDelivery` (json, then md), removes the stage → `delivered`.
9. Skill reports both inbox files, target, heading and the next step (F4-AC7).
10. User applies in Hashi; Hashi re-resolves the heading in `vault.process`, inserts, writes the run-log row `target#heading (inside)`.

```mermaid
sequenceDiagram
    actor U as User
    participant S as note-amend skill
    participant A as amend-instructions.py
    participant K as Kado
    participant H as Hashi
    U->>S: add X under Y in note Z
    S->>A: new
    A->>K: read_note (full)
    K-->>A: content, modified
    A-->>S: ok + section.md
    S->>A: stage (draft.md)
    A-->>S: ok + view.md
    S->>U: preview: Deliver / Change / Abort
    U->>S: Deliver
    S->>A: deliver
    A->>K: read_note (full), compare note_sha256
    A->>K: create STEM_instructions.json, then .md
    A-->>S: delivered
    U->>H: apply set
    H->>H: vault.process: resolve heading (replace: compare sha256), write
```

### Error Handling

| Error | Where | Behaviour |
|-------|-------|-----------|
| Target inside the inbox | `new` | `refused in-inbox`; nothing read or written (F1-AC4) |
| Kado NOT_FOUND / FORBIDDEN / other tool error | `new`, `deliver` | `refused unreadable` ("may not exist or the key may lack read access") (F2-AC2) |
| Kado transport, auth, conflict (`KadoConflictError`), rate limit (`KadoRateLimitError`) or budget (`KadoBudgetExhausted`) | any | exit 1, nothing written beyond completed steps |
| Kado not configured | `new`, `deliver` | `new`: exit 1, no JSON; `deliver`: `failed step: kado_config`, exit 1, stage kept, not frozen |
| Target not a vault `.md` path (absolute, hidden, `..`, other extension) | `new` | exit 2, no JSON (usage error); the skill builds and checks the path before calling `new` |
| Heading missing / duplicate / contains `<%` | `new` | `refused anchor-missing` + `headings` / `anchor-duplicate` + `occurrences` / `anchor-templater` (F2-AC3/4) |
| Section holds a Tomo marker | `new` | `refused marked-section`; skill points to `/review` (ADR-7) |
| Replace without v5 wire | `new` | `refused replace-unavailable`; skill offers insert (F5-AC4, ADR-5) |
| Draft blank / present / heading level / open fence / Templater | `stage` | `refused` with findings; no view, no Deliver (F3-AC6/7/8) |
| Draft present elsewhere in the note | `deliver` | `refused` with `check`; nothing written, stage kept |
| `draft.md` changed since the last `stage`, or never staged (unfrozen draft; `stage` records `staged_sha256`, T4.6) | `deliver` | `refused` with `check` finding `draft-changed`, before any Kado call; nothing written, stage kept; the skill reruns `stage` and shows the view again. `/note` answers the same case `failed` with an empty `step`. A frozen `/amend` draft skips the check (`payloads.json` is the truth); a frozen `/note` draft rebuilds from `draft.md`, so it is checked too whenever a hash was recorded (a pre-T4.6 draft with none still resumes) |
| `kado_config` stop on a draft frozen by an upload in flight | `deliver` | `failed` with `step: kado_config`; `meta.json` keeps the upload step in `failed_step`, so the draft stays frozen (`lib/note_meta.mark_step_failed`, T4.6; `/note` too) |
| Note changed since `new` | `deliver` | `changed` with `frozen`, `stem`; nothing written; not frozen: skill offers to draft again; frozen: only drop, naming the landed file (F4-AC5) |
| `stage`, or `deliver --restem`, on a frozen draft | `stage`, `deliver` | exit 2, no JSON (the skill never offers it) |
| Name taken in the inbox | `deliver` | `exists`, exit 3; not frozen: skill offers rename (`--restem`) or abort; frozen: only drop, naming the landed file (F4-AC6) |
| Step write fails | `deliver` | `failed step`, exit 1; stage kept; resume later (F6-AC1/3) |
| Local stage I/O fails (`write_meta`, stage removal) | any | exit 2; no partial `meta.json` (atomic write). Exception: stage removal after both files landed still answers `delivered`; the left stage is listed by `drafts` and a re-deliver counts both files as done (a partial removal without `meta.json` shows under `stale`, and once Hashi applied the set a re-deliver answers `changed` with `frozen: true`; `drop` cleans both) |
| Replace applied on a changed section | Hashi | action `failed`, nothing written, run-log row names target and heading (F5-AC2) |

**T3.5 producer refusals.** Hashi 0.34.4+ fails a heading anchor whose exact text more than one heading carries; Tomo's other producers refuse such an anchor before it reaches a set. Every count goes through `hashi_anchor.occurrences`.

| Error | Where | Behaviour |
|-------|-------|-----------|
| The insert anchor's heading text occurs more than once in the existing target note | `/review` `review_actions._insertion` (emitted anchor) | `place-ambiguous`, no action; `pass2.md` offers the numbered heading list |
| A mapped section's heading, or the heading an insert is sent to, occurs more than once | `/review` `review_section_plan` | `section-ambiguous` stop, no block |
| Off-limits rows exist and `hashi_anchor.mirrors_agree(text)` is false (any CRLF body heading) | `/review`: "Tomo Review" insert into an existing note or a new note's template, mapped inserts, re-run replaces | `landing-off-limits`, no action for that landing |
| The heading above the Tomo marker (the last `hashi_anchor.headings` heading before it) is missing or not in `review_hashi_text.hashi_headings` at the same line; with off-limits rows also when `mirrors_agree` is false | `/review` "Tomo Review" replace | `place-missing`, mode `replace`, no action |
| Another heading carries the exact text of the heading above the marker, or it is an own section | `/review` "Tomo Review" replace | `user-heading-collision`, no action |
| Tag-handler marker heading occurs more than once in the target (`occurrences > 1`) | Pass 1 reducer `suggestions-reducer.annotate_tag_handler_group_guards` | guard `marker_ambiguous`: block without an Approve box, so Pass 2 emits no instruction |
| Tag-handler marker is no heading Hashi sees (`occurrences == 0`: absent, not a heading, fenced, frontmatter only) | same | guard `marker_missing`, no Approve box |
| No Kado client (`--no-kado`, fan-resolve) or a read error | same | guard stays `ok` (fail-open; the note can also change between passes) |

### Complex Logic

**Draft findings (`draft_findings`)**, all over `split_lines(content)` and Hashi's fence toggle:

```
blank           : content.strip() == ""
already-present : block_present(note_text, content)   # whole lines anywhere in the note (PRD F3-AC6 "word for word"); stricter than Hashi 0.34.4's section scope; no substring match ("Ja" in "Jahr")
heading-level   : any hashi heading in content with level <= anchor_level
open-fence      : count of fenced_mask toggles in content is odd
templater       : "<%" in content   # any TEMPLATER_RE match contains "<%", so this is the whole rule
```

**Deliver re-check:** the comparison is on the full note's SHA-256, not on Kado's `modified`. `modified` moves on a touch without a text change (sync, plugins) and would refuse needlessly.

## Deployment View

### Single Application Deployment

- Tomo scripts, skill, command, mod and schemas ship through `update-tomo.sh` (version-gated; every managed file bumps `# version:`). The skill list is cached at session start: users restart Tomo after the update.

### Multi-Component Coordination

Release order (ADR-3, CON-6):

1. Done: Hashi released the heading-rule patch in 0.34.4 and wire v5 in 0.35.0 (schema text written by Hashi from Tomo's handoff, `md_peer` description verbatim from Tomo).
2. Tomo copies Hashi 0.35.0's released schema into `hashi-instructions.schema.json`, moves `instructions.schema.json` to `const "5"` with the same conditional, and ships `/amend` and the `/review` fingerprint in the same release.
3. A user who updates Tomo without Hashi gets Hashi's "Schema version mismatch" for every set: nothing applied, nothing lost. User docs and the release note say "update Hashi to 0.35.0 first" (pinned by `tests/test_amend_docs.py`).
4. Merge condition: Kokoro's record (ADR number in `_inbox/from-kokoro/`), after the handoff update of 2026-12-22.

## Cross-Cutting Concepts

### Pattern Documentation

```yaml
- pattern: Script-owned lifecycle with stage dir and resumable StagedDelivery (spec 044, 045)
  relevance: HIGH
  why: "new/stage/deliver/drop, frozen stems, identical-text-is-done"
- pattern: Hashi mirror in pure Python (spec 045 review_hashi_text)
  relevance: HIGH
  why: "Tomo refuses exactly what Hashi would mis-resolve"
- pattern: Expected-value guard on a modify action (ADR-028 §3, edit_frontmatter)
  relevance: HIGH
  why: "The fingerprint is the same idea for replace_section"
- pattern: Privacy allowlist walk (tests/test_note_privacy.py, tests/test_review_privacy.py)
  relevance: HIGH
  why: "Every stdout field that carries note text is named and justified"
```

### User Interface & UX

- Plain-language entry and `/amend` (F1). The skill asks in plain text for a missing target, heading or kind; a bare `/amend` with no resumed draft asks for all three, and a named note without its vault path gets a plain-text question for the path.
- Question forms: the approval is the only AskUserQuestion dialog (Deliver / Change something / Abort, the full view in every preview); every other question is plain text, the content first and a numbered option line last.
- Frozen stops (`changed` or `exists` once part of the set may have landed) ask a one-option `1 Drop`; any other answer keeps the draft for the next `/amend`. A drop names the paths in `landed`; for a frozen draft with an empty `landed` it says a file starting `<stem>_` may still be in the inbox.
- Approval view (`view.md`, shown by the mod and in every option preview): a header line `Target · Heading · Placement (end of section | above the heading | replaces the section) · Inbox files`, then a `diff` fence (longer than the longest backtick run in its body, so a code block in the section cannot close it) from the heading line to the next heading line: two spaces for context, `+ ` new, `- ` removed (replace), and for replace the line "Subsections under this heading are replaced too."
- The readable instructions file says it is a view: changes happen in Tomo before delivery.

### System-Wide Patterns

- **Security / access:** only notes read through Kado in the same run reach the wire (owner decision, Constitution L2). The skill has no `kado-write` tool. Hashi writes outside Kado, as for every Tomo set (ADR-9).
- **Privacy:** no full note copy at rest; stage removed on deliver, drop and abort; inbox files carry new text, target path, heading and (replace) the fingerprint, never old text.
- **Logging:** stderr carries error classes only; stdout fields with text are allowlisted.

## Architecture Decisions

- [x] **ADR-1 New script, own stage root, pure Hashi-mirror module; the model writes only the draft**
  - Choice: `amend-instructions.py` (≤ ~400 LOC: argparse and dispatch) + `tomo-tmp/amend/<stem>/` + `lib/hashi_anchor.py`, `lib/amend_target.py`, `lib/amend_meta.py`, `lib/amend_set.py`. The model writes `draft.md`; scripts do every Kado read and build every JSON. The stage keeps the section with its neighbours, not the full note.
  - Rationale: `/note` stays untouched (owner); `NoteDraftMeta` requires template fields and `note-session` lists every folder under `tomo-tmp/note/`. Hand-built sets were the failure in #300's session. No full copy at rest (privacy).
  - Trade-offs: some duplication with `note-instructions.py` (stage creation, output helpers); `/review`'s `_first`/`_resolved` stay as they are, so two callers of the mirror exist until a later merge.
  - User confirmed: Yes (2026-12-21)

- [x] **ADR-2 Section fingerprint: SHA-256 hex, exact bytes, no salt**
  - Choice: `expected_section_sha256` = lowercase hex SHA-256 of the UTF-8 bytes of the section lines (after the heading line, up to the next heading of the same or higher level, or EOF; sub-headings included), split on `"\n"`, last empty element after a final newline dropped, one trailing `"\r"` per line removed, joined with `"\n"`. No other normalisation. Hashi checks it inside `vault.process`, after resolving the heading and **before** the identical-body skip; a mismatch fails the action and writes nothing.
  - Rationale: any change refuses (PRD Rule 2). No salt: the hash rests in the user's own inbox, and anyone who can read it can read the note itself. The PRD wording becomes "contains no copy of the old text".
  - Trade-offs: a user's Linter or format-on-save refuses a pending replace (safe; redo the amend). A lost `applied:true` flush after a successful write reports "changed" on retry (same stance as `edit_frontmatter`).
  - User confirmed: Yes (2026-12-21)

- [x] **ADR-3 Wire goes to `schema_version` "5" globally, in one step, after Hashi's release**
  - Choice: no phases. `/amend` (insert and replace) and the v5 wire ship together, after Hashi accepts "5". Every Tomo set then carries "5".
  - Rationale: `wire_schema_version` is one constant for all producers (spec 035 ADR-5); a per-set version would need wire_version, wire_gate and manifest changes.
  - Trade-offs: `/amend` cannot ship before Hashi's release; an un-updated Hashi refuses every Tomo set loudly (nothing applied).
  - User confirmed: Yes (2026-12-21)

- [x] **ADR-4 The fingerprint is required on every `replace_section`; `/review` computes it too**
  - Choice: the v5 schema requires `expected_section_sha256` on `replace_section`. `review_actions` adds it through `hashi_anchor.section_fingerprint` on the text it already holds.
  - Rationale: an optional field leaves hand-written sets unguarded (ADR-028 lesson 3).
  - Trade-offs: touches spec 045/046 code and the tests that assert `/review`'s action dicts.
  - User confirmed: Yes (2026-12-21)

- [x] **ADR-5 Replace availability is static: Tomo's schema copy decides**
  - Choice: `new --kind replace` answers `replace-unavailable` unless `instructions.schema.json` declares `expected_section_sha256` on `replace_section`. No Hashi detection at runtime.
  - Rationale: with ADR-3 the schema moves only after Hashi's release, so the copy is the capability. An older Hashi refuses v5 sets as a whole and applies nothing. No new inbox file, no Hashi work.
  - Trade-offs: PRD F5-AC4 is reworded from "the installed Hashi" to "the wire Tomo ships"; the user learns of a stale Hashi at apply time, without loss.
  - User confirmed: Yes (2026-12-21)

- [x] **ADR-6 Templater syntax is refused, never escaped**
  - Choice: `stage` refuses new text containing `<%`; `new` refuses a heading containing `<%`. The readable file carries nothing else from the vault.
  - Rationale: the readable file is a new inbox `.md` that Templater processes on creation; escaping the JSON changes the approved text, escaping only the readable file makes view and JSON disagree. `/note` already refuses `<%` (`template_syntax`).
  - Trade-offs: Templater syntax cannot be amended into a note (documented; same limit as `/note`).
  - User confirmed: Yes (2026-12-21)

- [x] **ADR-7 Sections that hold a Tomo marker are refused for both kinds**
  - Choice: `new` refuses a target heading whose section contains a line starting `%% tomo-`, `%% tomo:` or `%% /tomo:` (`/review` start and end markers), for insert and replace, and points to `/review`. A marker line inside a code fence counts too (deliberately conservative).
  - Rationale: a replace would delete `/review`'s marker; an insert would be wiped by `/review`'s next `replace_section`.
  - Trade-offs: the user cannot hand-add text inside a `/review`-owned section through `/amend`.
  - User confirmed: Yes (2026-12-21)

- [x] **ADR-8 No hook that blocks `kado-write`; docs recommend an inbox-only write key**
  - Choice: no PreToolUse hook. The `note-amend` skill has no `kado-write` tool; the setup docs recommend a Kado key whose write scope is the inbox.
  - Rationale: a hook lives in `settings.json`, which is eval-gated (CON-3); the risk (a direct write when no skill fires) predates this spec.
  - Trade-offs: a session where no skill fires can still write the target directly if the key allows it. Recorded as a risk and in the backlog.
  - User confirmed: Yes (2026-12-21)

- [x] **ADR-9 The Kado read is the visibility gate; the user's approval and Hashi's apply are the write gate**
  - Choice: `/amend` proposes changes only to notes Tomo read through Kado in the same run. Hashi applies them through Obsidian, outside Kado's write ACL. No Kado write-permission probe is used (Kado offers none).
  - Rationale: this is how every Tomo set already works: Hashi moves notes to any destination, writes MOC links and `/review` sections, all outside Kado, after the user approved the set (ADR-009: approval lives upstream in Tomo's review). `/amend` is stricter than those flows, because it also requires a successful Kado read of the target.
  - Trade-offs: a note the key can read but not write is still amendable through Hashi. Kokoro records this reading of the L2 gateway rule in the v5 ADR.
  - User confirmed: Yes (2026-12-22)

## Quality Requirements

- **Correctness:** `hashi_anchor` produces the same headings, span and fingerprint as Hashi for the shared vectors and for every mirror case pinned by `/review`'s suites (Herkunft, closing hashes, fences), plus the rules of Hashi's patch (PR #222): frontmatter skipped, a CRLF heading line resolves like its LF twin.
- **Safety:** 0 delivered sets naming the target in `tomo.sources`; 0 inbox files after a refusal or abort; 0 replacements of a changed section in tests and the live walk.
- **Privacy:** the privacy walk passes: no marker on stderr, no marker outside allowlisted fields, every allowlisted field hit, no stage left after deliver, drop and abort.
- **Wire:** every delivered set validates against both schemas and passes `instructions-dryrun.py`.
- **Kado load:** at most 6 calls per amend (1 read at `new`; at most 5 at `deliver`: 1 read, 2 path checks, 2 creates).

## Acceptance Criteria

PRD v1.1 criteria traced to the owning component (tests named in the plan):

| PRD criteria | Owner | System-level behaviour |
|--------------|-------|------------------------|
| F1-AC1, F1-AC2, F1-AC3 | `note-amend` skill + `/amend` shim | Command and plain-word triggering; plain-text question for a missing part; live-walk row for AC2 |
| F1-AC4 | `lib/amend_target` | `refused in-inbox` before any read |
| F2-AC1, F2-AC2 | `lib/amend_target` | Full Kado read in the same run; `unreadable` wording |
| F2-AC3, F2-AC4, F2-AC5 | `lib/hashi_anchor.locate` | `anchor-missing` + headings; `anchor-duplicate` + occurrences; Hashi heading rules |
| F2-AC6 | `amend-instructions.py` | No delivery path from a refused `new` (stage requires an ok meta) |
| F3-AC1, F3-AC4, F3-AC5, F3-AC9 | `note-amend` skill | Placement choice; Deliver/Change/Abort with the view; full revision shown again; draft in the note's language, questions and replies in the user's language, headings verbatim |
| F3-AC2, F3-AC3 | `lib/amend_set` (view) + mod | `+`/`-` view with context; subsection notice for replace |
| F3-AC6, F3-AC7, F3-AC8 | `lib/hashi_anchor.draft_findings` | blank / already-present; heading-level / open-fence; templater (ADR-6) |
| F4-AC1, F4-AC2, F4-AC3 | `lib/amend_set` + `instructions-dryrun.py` | One action, top-level inbox; both schemas + dry-run accept; `tomo.sources: []` |
| F4-AC4, F4-AC6 | `amend-instructions.py deliver` (`StagedDelivery`) | json then md, stop on failure; `exists` + `--restem` when not frozen, drop when frozen |
| F4-AC5 | `amend-instructions.py deliver` | Full-note SHA-256 re-check → `changed` |
| F4-AC7 | `note-amend` skill | Report: both files, target, heading, next step |
| F4-AC8 | `amend-instructions.py` + `tests/test_amend_privacy.py` | Allowlisted stdout, clean stderr |
| F5-AC1, F5-AC2 | Hashi 0.35.0 (apply; consumer-owned, evidenced by Hashi's tests and the live walk) + `hashi_anchor.section_fingerprint` | Fingerprint match → replace; mismatch → fail, nothing written |
| F5-AC3 | `lib/amend_set` | Set and readable file carry no old section text |
| F5-AC4 | `lib/amend_target` (ADR-5) | `replace-unavailable` while the wire lacks the field |
| F5-AC5 | Hashi (consumer-owned) + docs | Hashi's version check refuses v5 on older Hashi; the docs say to update Hashi to 0.35.0 first; live walk |
| F6-AC1 – F6-AC6 | `amend-instructions.py` + `lib/amend_meta` | Kept draft on failure; `drafts` listing; identical step = done; drop names landed files; abort removes stage; no stage after delivery |
| F7-AC1, F7-AC2 | Docs | User guide section; `PRIVACY.md` "During /amend" |

## Risks and Technical Debt

### Known Technical Issues

- Before Hashi PR #222 no heading anchor resolved in a CRLF note; the patch fixes it and keeps the note's CRLF endings on insert and replace. `hashi_anchor` follows the patched rule (one trailing `\r` ignored when parsing a heading line), so CRLF notes are amendable; the fingerprint already drops one trailing `\r` per line (ADR-2), so CRLF and LF notes hash the same.
- Hashi 0.34.4 (PR #222) skips frontmatter when parsing headings, fails `insert_under_marker` and `replace_section` on an ambiguous heading (`ambiguous anchor: heading '<text>' occurs N times`), scopes the duplicate check to the section and limits cleanup to the inbox; a heading anchor never matched a callout (Hashi's correction). `hashi_anchor` mirrors the heading rules. The ambiguous-heading failure also applies to Tomo's existing producers. T3.5 made them refuse it first: `/review` answers `place-ambiguous`, `section-ambiguous` or `user-heading-collision`, and the tag-handler guard in the Pass 1 reducer renders `marker_ambiguous` without an Approve box, so `render_actions` emits no such anchor (Error Handling, T3.5 producer refusals). What T3.5 left open (mapped section positions and the off-limits gate still on `review_hashi_text` positions, CRLF over-refusals, the template analysis's fence parse) is in `docs/XDD/backlog.md`.
- `md_peer`: Hashi derives the peer by stem and never reads the field. Tomo keeps writing it and corrects the schema description in v5 (owner decision 2026-12-21).

### Technical Debt

- Two ways to pick a heading: `review_actions._first` (a `bare()` match over a heading list, filtered by `hashi_anchor.headings` and counted by `hashi_anchor.occurrences`) and `hashi_anchor.locate`, until a later merge (spec option C). `_resolved` was removed in T3.5.
- `review_hashi_text.hashi_headings` still has the pre-0.34.4 rules: frontmatter `#` lines count as H1 and a CRLF heading line is no heading. The divergence is guarded, not removed: T3.3 refuses a replace under a heading that exists only in the frontmatter; T3.5 takes the heading above the marker from `hashi_anchor.headings` and requires `review_hashi_text` to see it at the same line, and with off-limits rows requires `hashi_anchor.mirrors_agree` for the whole note. Open → `docs/XDD/backlog.md`: the T3.5 update of "`/review`'s Hashi mirror still counts frontmatter `#` lines as headings" and "`/review` template analysis and Hashi parse disagree on fences and odd line ends".
- `/review` sets may hold actions before their `replace_section`; if one lands inside the replaced span, the fingerprint (computed before the set) refuses the replace. T3.3 proves no earlier action touches the span, or guards it.
- A session where no skill fires can write the target directly if the Kado key allows it (ADR-8).

### Implementation Gotchas

- Never `str.splitlines()` for spans or fingerprints (ADR-2).
- `section_end` takes the heading's index, not the heading; always `cut_at_rule=False` (Hashi has no thematic-break cut).
- The view mod opens on an option labelled `deliver` (any case) or, in any language, on an option preview that holds the target or the heading from the view's header line (`tomo-note-view` `register.tsx`); a German approval with translated labels opens through the header marks.
- Always a full Kado read; a `partial` read hashes a different string (CON-7).
- Every insert ends in one blank line and every replace content ends in `"\n"`, so the block never glues to the next heading. `needs_blank_after` copies `review_section_plan`'s rule; through `build_action` it is always true (both insertion points are a heading line or EOF).
- One shared helper splits lines (one trailing `\r` dropped) and trims blank lines with `JS_WS`, for both the presence check and the emitted block.
- The two approval views never coexist: every subcommand of `note-instructions.py` and `amend-instructions.py` that removes its own view also removes the other one (`lib/amend_meta.remove_view`), so a view left by an interrupted `/amend` or `/note` (PRD Secondary User Journey 4, Interrupted delivery) never wins over the next run's draft. The mod's `VIEW_PATHS` order (amend first) is only a fallback.
- Templater may also act on the readable file through other triggers (spec 046 walk); refusal of `<%` does not cover a user's own template rules on the inbox folder.

## Glossary

### Domain Terms

| Term | Definition | Context |
|------|------------|---------|
| Amend | A proposed change to a note outside the inbox: insert under a heading, or replace a section | `/amend`, this spec |
| Target note | The filed note the amend changes | Read through Kado; written only by Hashi |
| Section | The lines under a heading up to the next heading of the same or higher level, or the end of the note | PRD Rule 1; ADR-2 |

### Technical Terms

| Term | Definition | Context |
|------|------------|---------|
| Fingerprint | `expected_section_sha256`, the SHA-256 of the section Tomo read | ADR-2, Hashi check |
| Hashi mirror | Python code that reproduces Hashi's heading and section rules | `lib/hashi_anchor.py`, `lib/review_hashi_text.py` |
| Stage | `tomo-tmp/amend/<stem>/`, the run's local working files | ADR-1 |
| Readable file | `<stem>_instructions.md`, the view of the set for the user; also called MD peer, named by the set's `md_peer` field | `render_instructions_md` |
| Anchor | The target heading, as Hashi's heading text | CLI `--anchor`, `anchor-*` problems |
| `note_sha256` | SHA-256 of the whole note at `new`, the deliver re-check; not the wire fingerprint | `AmendMeta` |

### API/Interface Terms

| Term | Definition | Context |
|------|------------|---------|
| `insert_under_marker` | Hashi action that inserts a block relative to an anchor | Placement `inside` / `before` only |
| `replace_section` | Hashi action that replaces a heading's section body | Requires the fingerprint in v5 |
| `schema_version` "5" | The wire version that carries the fingerprint | ADR-3 |
