---
title: "Docs screenshots from a demo vault, taken on command"
status: approved
version: "1.1.4"
date: "2026-12-09"
---

# Solution Design Document

> v1.1 (2026-12-09): spec validation findings. ADR-3 now freezes the clock instead of normalising stamps (owner decision); harness tests and expected documents move under `tests/` (owner decision, ADR-2 amended); instruction set rendered through a staging folder; F2-AC5 compares item ids; PRIVACY.md documents the maintainer tooling; reference corrections.
>
> v1.1.1 (2026-12-09): re-check findings. F2-AC5 joins through the staging manifest ids; the parser and renderer inputs are pinned (config, cwd, file names); the approval ticking step is specified; token-render runs in a subprocess outside the freeze, so demo templates carry no clock tokens; the `time` stand-in keeps `strftime`.
>
> v1.1.3: aligned to the Phase 3 code. Hashi preview closed with at most two Escape keys; vault check (mtime, size, added or removed files) runs before the PNG is written; `modal` region is `.hashi-execution-modal`; interrupt during the Hashi download; note picture clip and its 2000 px cap; `withObsidian` waits for the reloaded page; viewport width; scrollbars hidden; `Demo vault kept:` line; Hashi manifest checks; `capture.mjs` in the directory map.
>
> v1.1.4 (2026-12-26, 982ca2b4, spec 051 / #299): `HASHI_DATA` gains a fourth field, `tomoInboxFolder: "100 Inbox"`, so Hashi lists the sets of its inbox folder (a live-walk `--hold` world found the execute picker empty). F4-AC3's three fields still hold.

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

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| specId | string | Yes | Spec identifier (NNN-name format) |
| architecture | ArchitectureSummary | Yes | Architecture overview |
| sections | SectionStatus[] | Yes | Status of each SDD section |
| adrs | ADRStatus[] | Yes | Architecture decision statuses |
| validationPassed | number | Yes | Validation items passed |
| validationPending | number | Yes | Validation items pending |
| nextSteps | string[] | Yes | Recommended next actions |

### ArchitectureSummary

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| pattern | string | Yes | Selected architecture pattern |
| keyComponents | string[] | Yes | Main system components |
| externalIntegrations | string[] | No | External services integrated |

### SectionStatus

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| name | string | Yes | Section name |
| status | enum: `COMPLETE`, `NEEDS_DECISION`, `IN_PROGRESS` | Yes | Current state |
| detail | string | No | What decision is needed or what's in progress |

### ADRStatus

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| id | string | Yes | ADR identifier (e.g., ADR-1) |
| name | string | Yes | Decision name |
| status | enum: `CONFIRMED`, `PENDING` | Yes | Confirmation state |

---

## Constraints

CON-1 **Host and languages.** The capture runs on the macOS host only, with Obsidian installed and Node ≥ 22 (built-in `WebSocket` and `fetch`). The builder and every test are Python ≥ 3.9 with the repo venv (`./venv/bin/python`; PyYAML and jsonschema, both already in the venv). No npm install, no `package.json`, no new Python package (ADR-1).

CON-2 **Repo layout and runtime.** `tomo/` and every Tomo instance stay unchanged: this is maintainer tooling. User-invoked entry points live in `scripts/` (`scripts/CLAUDE.md`), Python helpers they call in `scripts/lib/`, and everything a test reads or runs (harness unit tests, expected documents) in `tests/` (host-only, never synced); `scripts/docs-shots/` holds only the command, its modules, its registry and its demo input. The renderers are called, never copied or modified.

CON-3 **Privacy and network (MiYo constitution L1).** The public repo holds no personal data: every demo note, name and path is invented; absolute paths use `/Users/you`. The only network call is the Hashi download in the capture command, run on the owner's command; pytest makes none. No code is shared with Hakobi or Hashi (ported, not imported). `PRIVACY.md` names both surfaces of this maintainer tool (the GitHub download and the loopback CDP port of the separate Obsidian) as not shipped to users (constitution L1: network surfaces are documented there).

CON-4 **The owner's Obsidian is untouchable.** The capture never starts Obsidian through `open -a` or an `obsidian://` URL and never reads or writes the owner's Obsidian profile (`~/Library/Application Support/obsidian/`) or any of their vaults.

CON-5 **Perf runs are not gates** (owner standard): the 5-minute KPI is measured once with the owner; no test asserts a duration.

## Implementation Context

**IMPORTANT**: You MUST read and analyze ALL listed context sources to understand constraints, patterns, and existing architecture.

### Required Context Sources

#### Documentation Context

```yaml
- doc: docs/XDD/specs/048-docs-screenshots/requirements.md
  relevance: CRITICAL
  why: "The 28 acceptance criteria this design owns"

- doc: /Volumes/Moon/Coding/MiYo/Hakobi/docs/live-testing.md
  relevance: CRITICAL
  why: "`live:open` and `docs:screenshots`: the launch, isolation, capture and cleanup behaviour being ported"

- doc: scripts/CLAUDE.md
  relevance: HIGH
  why: "What may live in scripts/ and scripts/lib/; the contents list gets an entry"

- doc: docs/vault-compatibility.md
  relevance: MEDIUM
  why: "`## Checked items are crossed out`: how a user enables the miyo-tomo-doc snippet; the demo vault does the same"

- doc: docs/XDD/ideas/2026-11-01-docs-ia-plan.md
  relevance: MEDIUM
  why: "Step 7: the picture convention docs/images/<page>-<subject>.png with written alt text"
```

#### Code Context

```yaml
- file: /Volumes/Moon/Coding/MiYo/Hakobi/test/obsidian/cdp.ts
  relevance: CRITICAL
  why: "CDP client (target list, id-matched calls, timeouts) to port"

- file: /Volumes/Moon/Coding/MiYo/Hakobi/test/obsidian/launch.ts
  relevance: CRITICAL
  why: "withObsidian(): spawn with --user-data-dir/--remote-debugging-port, layoutReady, basePath check, plugin trust (after the reload it waits until the reloaded page, without the stale-page marker, is laid out: the old page already reports plugins on because isEnabled() reads the flag just set), stop"

- file: /Volumes/Moon/Coding/MiYo/Hakobi/test/obsidian/session.ts
  relevance: CRITICAL
  why: "Temp root plan (vault, profile/obsidian.json, plugin copy), assertRemovable deletion guard"

- file: /Volumes/Moon/Coding/MiYo/Hakobi/test/obsidian/emergency.ts
  relevance: HIGH
  why: "SIGINT/SIGTERM/exit cleanup"

- file: /Volumes/Moon/Coding/MiYo/Hakobi/scripts/docs-screenshots.ts
  relevance: HIGH
  why: "Runner: viewport override, hover reset, captureScreenshot with clip, atomic PNG write, per-shot failure"

- file: /Volumes/Moon/Coding/MiYo/Hakobi/test/obsidian/docShots.ts
  relevance: HIGH
  why: "Registry shape, --only parsing, CLEAN_CSS, lightThemeSnippet, grownHeight, textLiteral whitelist"

- file: tomo/scripts/suggestions-render.py
  relevance: CRITICAL
  why: "Pass 1 document; render_* functions joined by main() (lines 576-588); input schema tomo/schemas/suggestions-doc.schema.json"

- file: tomo/scripts/instruction-render.py
  relevance: CRITICAL
  why: "Pass 2 set; creates KadoClient() when confirmed items exist (lines 429-435); main() takes no arguments and parses sys.argv (line 332); reads the clock at 473-474; writes rendered notes, a manifest and relay files into --output-dir and its parent"

- file: tests/fixtures/034-t6-2-instructions-golden/record.py
  relevance: HIGH
  why: "The offline Pass 2 chain (suggestion-parser.py, then instruction-render.main() with KadoClient replaced); its normalise() lists the stamps a render carries"

- file: tomo/scripts/lib/review_doc.py
  relevance: CRITICAL
  why: "render_document(DocInput) -> (text, counts) (line 421); DocInput (line 325); carried marks (_LABELS)"

- file: tomo/scripts/garden-audit-render.py
  relevance: HIGH
  why: "render_frontmatter(d) + render_report(d) form the document (main(), lines 1364-1365; render_report has no frontmatter); profile resolved from tomo/profiles"

- file: tomo/scripts/suggestions-reducer.py
  relevance: HIGH
  why: "render_moc_proposal_doc(report, config) -> (filename, body) (line 1657); config.max_results optional, default 5; reads the clock at 104 and 1708-1710"

- file: tomo/scripts/lib/doc_frontmatter.py
  relevance: MEDIUM
  why: "build_tomo_block sets updated_at = _utc_now() (line 129, _utc_now at 247-250); TOMO_DOC_CSSCLASS"

- file: tomo/config/snippets/miyo-tomo-doc.css
  relevance: MEDIUM
  why: "Copied into the demo vault's .obsidian/snippets/"

- file: tests/test_pass2_flat_instruction_golden.py
  relevance: HIGH
  why: "Shows the stamps a render carries today (generated, updated_at, the YYYY-MM-DD_HHMM_ prefix); the drift check freezes them instead (ADR-3)"

- file: scripts/notify-bridge.js
  relevance: MEDIUM
  why: "Precedent: a zero-dependency Node script on the host"
```

#### External APIs

```yaml
- service: Chrome DevTools Protocol (Obsidian's Electron)
  doc: https://chromedevtools.github.io/devtools-protocol/
  relevance: CRITICAL
  why: "Runtime.evaluate, Emulation.setDeviceMetricsOverride/clearDeviceMetricsOverride, Input.dispatchMouseEvent, Page.captureScreenshot"

- service: GitHub release downloads (public, no auth)
  doc: https://github.com/MMoMM-org/miyo-tomo-hashi/releases/latest
  relevance: HIGH
  why: "Assets main.js, manifest.json, styles.css (0.33.4 at writing)"

- service: Tomo Hashi plugin (miyo-tomo-hashi)
  doc: /Volumes/Moon/Coding/MiYo/Hashi/src/commands/registerCommands.ts
  relevance: HIGH
  why: "Command miyo-tomo-hashi:execute-instructions-document (lines 142-198); modal content element `.hashi-execution-modal`, scroller `.hashi-execution-modal-body`; DEFAULT_SETTINGS (src/types/index.ts:160-183)"
```

### Implementation Boundaries

- **Must Preserve:** every renderer's output and signature; `tomo/`; the existing golden tests; the owner's Obsidian profile and vaults.
- **Can Modify:** `scripts/CLAUDE.md` (contents list), the four docs pages that receive pictures, `docs/images/`, `PRIVACY.md` (maintainer tooling note), `docs/XDD/ideas/2026-11-01-docs-ia-plan.md` (step 7), `docs/ai/memory/memory.md` (Critical Documentation).
- **Must Not Touch:** `tomo/**`, Tomo instances, the Hakobi and Hashi repos, `~/Library/Application Support/obsidian/`.

### External Interfaces

#### System Context Diagram

```mermaid
graph TB
    Owner[Owner on macOS host] -->|node scripts/docs-shots/shoot.mjs| Harness[Capture harness]
    Contributor -->|pytest| Tests[tests/test_docs_shots.py]
    Harness -->|python scripts/lib/docs_demo.py build| Builder[Demo builder]
    Tests -->|import| Builder
    Builder -->|calls| Renderers[Tomo renderers in tomo/scripts]
    Harness -->|spawn + CDP| Obsidian[Separate Obsidian, temp profile]
    Harness -->|HTTPS| GitHub[miyo-tomo-hashi latest release]
    Harness -->|writes| Images[docs/images/*.png]
    Tests -->|node --test| HarnessTests[tests/docs_shots]
```

#### Interface Specifications

```yaml
# Inbound Interfaces
inbound:
  - name: "Capture command"
    type: CLI
    format: "node scripts/docs-shots/shoot.mjs [--only <name>[,<name>…]] [--keep]"
    authentication: none
    doc: scripts/docs-shots/README.md
    data_flow: "Builds the demo vault, takes registered pictures, writes docs/images/"

  - name: "Builder CLI"
    type: CLI
    format: "./venv/bin/python scripts/lib/docs_demo.py build --out <dir> | refresh"
    authentication: none
    data_flow: "build: demo/ -> vault at <dir> with the five documents; refresh: rewrites tests/fixtures/048-docs-shots/expected/"

  - name: "Test suite"
    type: pytest
    format: "./venv/bin/python -m pytest tests/test_docs_shots.py"
    data_flow: "Drift, privacy and registry checks; runs node --test"

# Outbound Interfaces
outbound:
  - name: "Obsidian (Electron) over CDP"
    type: WebSocket (Chrome DevTools Protocol)
    format: JSON-RPC
    authentication: none (loopback, port chosen per run)
    doc: https://chromedevtools.github.io/devtools-protocol/
    data_flow: "Runtime.evaluate snippets; viewport; screenshot PNG (base64)"
    criticality: HIGH

  - name: "GitHub release download"
    type: HTTPS
    format: "GET https://github.com/MMoMM-org/miyo-tomo-hashi/releases/latest/download/{main.js,manifest.json,styles.css}"
    authentication: none
    data_flow: "Hashi plugin files into the temp vault"
    criticality: MEDIUM (only the Hashi picture depends on it)

# Data Interfaces
data:
  - name: "Picture registry"
    type: JSON file
    connection: scripts/docs-shots/shots.json (read by harness and pytest)
    doc: this SDD, "Picture registry" below
    data_flow: "Which pictures exist, their file, page, document and region"

  - name: "Build manifest"
    type: JSON file
    connection: "<vault>/.docs-demo.json written by the builder, read by the harness"
    data_flow: "Vault-relative path of each built document by key"
```

### Cross-Component Boundaries

- **API Contracts:** the picture registry (`shots.json`) and the build manifest (`.docs-demo.json`) are the only contract between the Python builder and the Node harness. Changing a key in either needs both sides and the registry test.
- **Team Ownership:** single maintainer.
- **Shared Resources:** `docs/images/` is written only by the harness; `tests/fixtures/048-docs-shots/expected/` only by `docs_demo.py refresh`.
- **Breaking Change Policy:** a renderer change that alters a demo document fails the drift test (F5-AC1); that is the intended signal, not a break.

### Project Commands

```bash
# Core Commands (discovered from project files)
Install: none (the venv already holds PyYAML; Node ≥ 22 and Obsidian are host prerequisites)
Dev:     node scripts/docs-shots/shoot.mjs --keep        # macOS host
Test:    ./venv/bin/python -m pytest -q tests/test_docs_shots.py   (pyproject.toml [tool.pytest.ini_options])
Harness tests: node --test "tests/docs_shots/*.test.mjs"   # the bare-folder form fails on Node 22
Lint:    ./venv/bin/ruff check scripts/lib/docs_demo*.py tests/test_docs_shots.py tests/docs_shots_*.py   (owner habit: ruff at phase gates)
Refresh: ./venv/bin/python scripts/lib/docs_demo.py refresh
```

## Solution Strategy

- **Architecture Pattern:** a two-stage pipeline joined by files. Stage 1 (Python builder) turns checked-in invented content into a throwaway vault holding the five documents, by calling Tomo's real renderers. Stage 2 (Node harness) opens that vault in a separate Obsidian and captures registered regions. The builder runs the renderers under a frozen clock, so a document depends only on the demo input and the renderer code. The drift test runs stage 1 only and compares its documents byte for byte to a checked-in state.
- **Integration Approach:** the builder imports the renderers the way existing tests do (scripts on `sys.path`, hyphenated modules through importlib) and replaces `KadoClient` for the instruction set with a stand-in over the demo notes. The harness is a port of Hakobi's `docs:screenshots` with a Tomo picture registry.
- **Justification:** the documents must be produced by the same code a real run uses (F2-AC2), which is Python; the capture is a close port of working Node code with no new dependency (ADR-1); a file interface keeps the two languages apart and lets pytest check everything except the pixels.
- **Key Decisions:** ADR-1 to ADR-5 below.

## Building Block View

### Components

```mermaid
graph LR
    Content[Demo content<br/>scripts/docs-shots/demo] --> Builder[Demo builder<br/>scripts/lib/docs_demo.py]
    Builder --> Renderers[Tomo renderers]
    Builder --> Vault[Temp demo vault + .docs-demo.json]
    Registry[Picture registry<br/>shots.json] --> Harness
    Vault --> Harness[Capture harness<br/>scripts/docs-shots/shoot.mjs + lib]
    Harness --> HashiFetch[Hashi fetch]
    Harness --> Images[docs/images]
    Builder --> Expected[Checked-in documents<br/>tests/fixtures/048-docs-shots/expected]
    Checks[Checks<br/>tests/test_docs_shots.py] --> Builder
    Checks --> Expected
    Checks --> Registry
    Checks --> Images
```

| Component | Owns | PRD |
|---|---|---|
| **Demo content** (`scripts/docs-shots/demo/`) | The invented notes, templates, dailies, MOC, and the renderer inputs | F1-AC1 (what is in it) |
| **Demo builder** (`scripts/lib/docs_demo.py`) | Building the temp vault from the content, enabling the snippet, rendering the five documents under the frozen clock, the Kado stand-in, the instruction-set staging, writing the build manifest, `refresh` | F1-AC2, F1-AC3, F2-AC1, F2-AC2, F2-AC3, F2-AC4, F2-AC5 |
| **Capture harness** (`scripts/docs-shots/shoot.mjs`, `lib/`) | Host checks, temp profile and vault, launching and stopping Obsidian, CDP, view normalisation, region capture, atomic PNG write, `--only`, `--keep`, cleanup, Hashi fetch and preview | F3-AC1 to F3-AC7, F4-AC1 to F4-AC4, F7-AC1 |
| **Picture registry** (`scripts/docs-shots/shots.json`) | The list of pictures: name, file, docs page, document key, region | data for F3-AC4, F5-AC4 |
| **Checks** (`tests/test_docs_shots.py`, `tests/docs_shots/*.test.mjs`) | Drift comparison, privacy scan, registry completeness, picture embedding and links, the harness unit tests | F1-AC4, F5-AC1 to F5-AC4, F6-AC1, F6-AC2 |
| **Docs** (4 workflow pages, `scripts/docs-shots/README.md`, `scripts/CLAUDE.md`, `PRIVACY.md`) | Pictures with alt text in place; maintainer page; network note | F6-AC3 (F6-AC1/AC2 content; their checks belong to Checks) |

### Directory Map

**Component**: docs-shots (harness, registry, content) and its checks
```
.
├── PRIVACY.md                        # MODIFY: maintainer tooling note (GitHub download, loopback CDP), not shipped
├── scripts/
│   ├── CLAUDE.md                     # MODIFY: contents list names docs-shots/ and lib/docs_demo.py
│   ├── lib/
│   │   ├── docs_demo.py              # NEW: demo builder (build, refresh)
│   │   ├── docs_demo_clock.py        # NEW: the frozen clock (split out for file size)
│   │   └── docs_demo_kado.py         # NEW: read-only Kado stand-in (split out for file size)
│   └── docs-shots/
│       ├── README.md                 # NEW: maintainer page (F6-AC3)
│       ├── shots.json                # NEW: picture registry
│       ├── shoot.mjs                 # NEW: entry point
│       ├── lib/
│       │   ├── cdp.mjs               # NEW: CDP client (port of Hakobi cdp.ts)
│       │   ├── launch.mjs            # NEW: withObsidian (port of launch.ts)
│       │   ├── capture.mjs           # NEW: per-picture scenes, region clip, atomic PNG write
│       │   ├── session.mjs           # NEW: temp root + profile, deletion guard (port of session.ts)
│       │   ├── emergency.mjs         # NEW: signal cleanup (port of emergency.ts)
│       │   ├── wait.mjs              # NEW: polling (port of wait.ts)
│       │   ├── host.mjs              # NEW: macOS + Obsidian + Node checks, version (config.ts, version.ts)
│       │   ├── shots.mjs             # NEW: registry load, --only/--keep, literal whitelists, region and normalise snippets
│       │   └── hashi.mjs             # NEW: release download, settings seed, preview snippets, vault snapshot
│       └── demo/
│           ├── vault/                # NEW: invented notes, dailies of the demo week, templates, MOC (no attachments)
│           └── inputs/               # NEW: suggestions-doc.json, approvals.json, vault-config.yaml, review groups, garden-audit doc, MOC report
├── tests/
│   ├── test_docs_shots.py            # NEW: drift, privacy, registry, embedding + links, maintainer page, node --test wrapper
│   ├── docs_shots_privacy.py         # NEW: privacy scanner helper
│   ├── docs_shots_links.py           # NEW: wikilink and action-target resolver helper
│   ├── test_048_close_out_gaps.py    # NEW (only if the close-out finds a gap)
│   ├── docs_shots/
│   │   └── *.test.mjs                # NEW: node --test (cdp fake transport, session, host, shots, launch, runner, hashi)
│   └── fixtures/048-docs-shots/
│       └── expected/                 # NEW: the six document files as last refreshed
└── docs/
    ├── images/                       # NEW: the six PNGs
    ├── workflows/
    │   ├── inbox.md                  # MODIFY: three pictures + alt text
    │   ├── review.md                 # MODIFY: one picture
    │   ├── garden-audit.md           # MODIFY: one picture
    │   └── moc-propose.md            # MODIFY: one picture
    ├── XDD/ideas/2026-11-01-docs-ia-plan.md      # MODIFY: step 7 done, amended to the demo vault
    ├── XDD/specs/048-docs-screenshots/close-out.md  # NEW
    └── ai/memory/memory.md           # MODIFY: Critical Documentation entry
```


### Interface Specifications

#### Interface Documentation References

```yaml
- doc: docs/XDD/specs/048-docs-screenshots/solution.md (this section)
  relevance: CRITICAL
  sections: [Picture registry, Build manifest, Builder API]
  why: "The two file contracts and the builder's Python API"
```

#### Data Storage Changes

No database. Files only:

- `tests/fixtures/048-docs-shots/expected/` — one file per document key (below), named `<key>.md`, for the JSON key `instructions_json.json` (`docs_demo.expected_name()`), byte for byte as rendered under the frozen clock (ADR-3), written only by `docs_demo.py refresh`.
- `docs/images/<page>-<subject>.png` — written only by the harness.

#### Internal API Changes

**Builder API (`scripts/lib/docs_demo.py`):**

```yaml
build(out_dir: Path) -> Manifest
  # out_dir must lie under the system temp directory (tempfile.gettempdir()) and not exist or be empty;
  # copies demo/vault, enables the snippet, renders the documents, writes out_dir/.docs-demo.json, returns the manifest
render_documents(content_dir: Path) -> dict[str, str]
  # key -> document text, in memory, under frozen_clock(); used by the drift test and by build()
frozen_clock()  # context manager
  # RUN_AT = 2026-03-09T09:30:00Z; time zone pinned to UTC (TZ=UTC + time.tzset(), restored on exit);
  # replaces lib.doc_frontmatter._utc_now, the `datetime` name in the loaded instruction-render module
  # (a datetime subclass whose now() returns RUN_AT), and the `time` name in the loaded suggestions-reducer
  # module (a stand-in that delegates everything to the real `time` module, including strftime, except
  # localtime()/gmtime() called without an argument, which return RUN_AT); unsets TOMO_VERSION; restores everything on exit
refresh() -> list[str]
  # rewrites tests/fixtures/048-docs-shots/expected/ from render_documents(); returns the keys that changed
CLI: build --out <dir> | refresh      (exit 0 ok, 1 on any render, schema or completeness error, message on stderr)
```

**Instruction-set staging.** The builder ticks the demo approvals into a copy of the rendered suggestions document: for every suggestion id listed in `demo/inputs/approvals.json` it turns the one `- [ ] Approve` box inside that suggestion's own rendered section from `[ ]` to `[x]` (one toggle pattern, no other markdown; the top-level gate box stays open, `suggestion-parser.py` does not read it). The ticked copy is the `suggestions` document in the vault and in `expected/` (the picture shows what a user sees before Pass 2). It writes the ticked copy to `<scratch>/stage/suggestions.md` and runs `suggestion-parser.py` on it with `cwd=<scratch>` and `--suggestions-doc scripts/docs-shots/demo/inputs/suggestions-doc.json` (as `record.py` does; without it items lose their `item_key`), writing `<scratch>/stage/parsed-suggestions.json` (a fixed name, because `source_suggestions` in the instruction set is its base name, `parsed-suggestions.json`). It then runs `instruction-render.main()` with `--suggestions <scratch>/stage/parsed-suggestions.json --output-dir <scratch>/stage/out --config scripts/docs-shots/demo/inputs/vault-config.yaml --shared-ctx <scratch>/absent-shared-ctx.json --tag-handler-groups-dir <scratch>/absent-groups --upstream-type suggestions --upstream-path <vault-relative suggestions path> --run-id docs-demo-instructions` (all paths absolute except the upstream path; the absent paths do not exist), as `record.py:95-104` does; without the three upstream arguments the instruction set's `tomo` block is null. `instruction-render.py` writes `instructions.md`, `instructions.json`, the rendered notes and `manifest.json` into `out/` and two relay files into `stage/`. The builder copies the rendered notes into the vault's `100 Inbox/` and the pair to the Document keys paths. Nothing else from the staging folder reaches the vault.

**Document keys** (shared by manifest, registry and `expected/`):

| Key | Produced by | Vault path (inbox `100 Inbox/`) |
|---|---|---|
| `suggestions` | `suggestions-render.py` render functions (the `main()` chain, lines 576-588), approvals ticked | `100 Inbox/2026-03-09_0930_suggestions.md` |
| `instructions_md` / `instructions_json` | `suggestion-parser.py` + `instruction-render.main()` with the Kado stand-in, via staging | `100 Inbox/2026-03-09_0930_instructions.md` / `.json` |
| `review_week` | `lib.review_doc.render_document(DocInput)[0]` | `100 Inbox/2026-W10 Review.md` |
| `garden_audit` | `garden-audit-render.render_frontmatter` + `render_report` | `100 Inbox/2026-03-09_0930_garden-audit.md` |
| `moc_proposal` | `suggestions-reducer.render_moc_proposal_doc` (returns filename and body) | `100 Inbox/<returned filename>` (`2026-03-09_0930_moc-proposal-<slug>.md`) |

Demo week: 2026-W10 (Mon 2026-03-02 to Sun 2026-03-08); run time 2026-03-09 09:30 UTC for every document. `generated` values in renderer inputs are `2026-03-09T09:30:00Z`; fixed `run_id` per document (`docs-demo-<key>`). The garden-audit wire JSON is not a document key (no picture shows it). The inbox folder name is a design default; the implementation may adjust it, not the keys.

#### Application Data Models

**Picture registry (`scripts/docs-shots/shots.json`):**

```yaml
{ "version": 1,
  "shots": [
    { "name": "inbox-suggestions",            # unique; --only uses it
      "file": "docs/images/inbox-suggestions.png",
      "page": "docs/workflows/inbox.md",
      "document": "suggestions",               # a document key
      "view": "note",                          # note | hashi-preview
      "region": "note-content" },              # note-content | modal
    { "name": "inbox-instructions",   "file": "docs/images/inbox-instructions.png",   "page": "docs/workflows/inbox.md",        "document": "instructions_md", "view": "note",          "region": "note-content" },
    { "name": "inbox-hashi-preview",  "file": "docs/images/inbox-hashi-preview.png",  "page": "docs/workflows/inbox.md",        "document": "instructions_md", "view": "hashi-preview", "region": "modal" },
    { "name": "review-document",      "file": "docs/images/review-document.png",      "page": "docs/workflows/review.md",       "document": "review_week",     "view": "note",          "region": "note-content" },
    { "name": "garden-audit-report",  "file": "docs/images/garden-audit-report.png",  "page": "docs/workflows/garden-audit.md", "document": "garden_audit",    "view": "note",          "region": "note-content" },
    { "name": "moc-propose-proposal", "file": "docs/images/moc-propose-proposal.png", "page": "docs/workflows/moc-propose.md",  "document": "moc_proposal",    "view": "note",          "region": "note-content" } ] }
```

Note: the registry holds six pictures although the PRD counts five documents: the instruction set yields two pictures (the note and Hashi's preview of it). Each view has one region: `note` → `note-content`, `hashi-preview` → `modal`; the registry check enforces the pair. Region `modal` is the element carrying `.hashi-execution-modal` (Hashi's modal content element) with `.hashi-execution-modal-body` as its scroller.

**Build manifest (`<vault>/.docs-demo.json`):** `{ "version": 1, "documents": { "<key>": "<vault-relative path>" } }`.

#### Integration Points

```yaml
- from: Capture harness
  to: Demo builder
  protocol: child process ./venv/bin/python scripts/lib/docs_demo.py build --out <temp>/Tomo-Demo
  data_flow: "exit 0 + manifest file, or exit 1 with the error on stderr (harness stops before Obsidian)"

- from: Checks
  to: Capture harness tests
  protocol: child process node --test over the sorted tests/docs_shots/*.test.mjs files (the bare-folder form fails on Node 22)
  data_flow: "exit code; skipped (not failed) when node is missing"
```

```yaml
External_Service_Integration:
  GitHub:
    doc: https://github.com/MMoMM-org/miyo-tomo-hashi/releases/latest
    sections: [assets]
    integration: "fetch() of three assets, follow redirects, 30 s timeout each"
    critical_data: [manifest.json version]
```

### Implementation Examples

#### Example: drift comparison under the frozen clock (ADR-3), traced

**Why this example:** the only non-trivial logic in pytest; a clock leak either fails every day or a too-wide mask hides real changes.

```text
render_documents() runs every renderer inside frozen_clock()
test_demo_documents_match_expected:   rendered[key] == expected/<key>.md   (bytes, no masking)
test_renders_ignore_the_real_clock:   render under TZ=UTC and under TZ=Pacific/Kiritimati (UTC+14, a different
                                      calendar date most of the day) -> identical; no document contains today's
                                      real date (YYYY-MM-DD) or the real YYYY-MM-DD_HHMM_ prefix
```

Traced: today the review renders `  updated_at: '<now>Z'` from `_utc_now()`, the instruction set names its notes `<local date>_<HHMM>_<slug>` and the MOC proposal writes `created: <local time>`. Under `frozen_clock()` these read `2026-03-09T09:30:00Z`, `2026-03-09_0930_` and `2026-03-09 09:30` on any day, in any zone → equal to `expected/` (F5-AC2). A renderer change that renames the group heading `Recurring themes` changes a line → unequal → the test names `review_week`, the pictures whose `document` is `review_week` (`review-document`) and `./venv/bin/python scripts/lib/docs_demo.py refresh` (F5-AC1). A renderer that starts reading the clock somewhere `frozen_clock()` does not cover puts today's date into a document → `test_renders_ignore_the_real_clock` fails and names the key; the fix is to extend `frozen_clock()`, never to mask.

#### Example: one note picture, harness side

```text
1. openNote(path):   app.workspace.getLeaf(false).openFile(app.vault.getAbstractFileByPath(path), {state: {mode: "preview"}})
2. wait until the active leaf's view.file.path == path and the reading view has rendered (.markdown-preview-view has children)
3. normalise:        light theme, CLEAN_CSS (caret, tooltips, notices, status bar, scrollbars hidden), blur, mouse to (1,1)
4. probe region:     rect of the active leaf's .view-content, cut 24 px below the last rendered block of the reading view's .markdown-preview-sizer; grow viewport height by what the region lacks (laid-out content end plus 24 px), max 2000 px; content taller than the cap is cut there (the picture shows the top of the document), without warning or failure
5. capture:          Page.captureScreenshot {format: png, clip: rect, scale 1}; write <file>.tmp, rename to <file>
```

## Runtime View

### Primary Flow

#### Primary Flow: owner retakes the pictures

1. Owner runs `node scripts/docs-shots/shoot.mjs` on the Mac.
2. Harness checks host (macOS, Obsidian binary, Node ≥ 22), parses `--only` against `shots.json`.
3. Harness creates the temp root and runs the builder into `<temp>/Tomo-Demo`.
4. If any selected picture has `view: hashi-preview`, the harness downloads Hashi into the vault's plugin folder and enables it.
5. Harness writes the temp profile (`obsidian.json` listing only the demo vault, updates off) and starts Obsidian.
6. Per picture: open, normalise, capture, write; one result line each.
7. `withObsidian` stops Obsidian and removes the temp root through the deletion guard (only `profile/` with `--keep`); the harness prints the summary, exits 0 or 1. Before `withObsidian` starts (builder, Hashi download) the harness itself owns the root's cleanup.

```mermaid
sequenceDiagram
    actor Owner
    participant Shoot as shoot.mjs
    participant Builder as docs_demo.py
    participant GitHub
    participant Obs as Separate Obsidian
    Owner->>Shoot: node shoot.mjs [--only]
    Shoot->>Shoot: host checks, registry, temp root
    Shoot->>Builder: build --out temp/Tomo-Demo
    Builder-->>Shoot: exit 0, .docs-demo.json
    Shoot->>GitHub: fetch Hashi assets (if needed)
    GitHub-->>Shoot: main.js, manifest.json, styles.css
    Shoot->>Obs: spawn --user-data-dir --remote-debugging-port
    Shoot->>Obs: CDP: layoutReady, basePath, trust plugins (reload, then reloaded page laid out)
    loop each selected picture
        Shoot->>Obs: open document / run Hashi command
        Shoot->>Obs: normalise, probe region
        Obs-->>Shoot: PNG
        Shoot->>Shoot: write file atomically
    end
    Shoot->>Obs: stop
    Shoot-->>Owner: per-picture lines, Hashi version, exit code
```

### Error Handling

- **Wrong host** (not macOS, no Obsidian, Node < 22): stop before creating anything; message names what is missing; exit 2 (F3-AC7).
- **Unknown `--only` name:** stop before anything; list registered names; exit 2.
- **Builder fails:** stop before Obsidian; show its stderr; remove temp root; exit 1.
- **Hashi download, install or load fails** (an asset fetch fails or exceeds 30 s, or the command `miyo-tomo-hashi:execute-instructions-document` is not registered within the 20 s step timeout): mark the Hashi picture failed with the reason; take every other picture (F4-AC4).
- **Hashi manifest unusable** (`id` not `miyo-tomo-hashi`, `version` empty, `minAppVersion` not dotted-numeric): the Hashi picture fails with the reason; nothing is written to the vault; the other pictures are taken.
- **Obsidian too old / vault chooser shown / basePath mismatch:** stop all pictures with the found and needed state; clean up; exit 1. "Too old" means below the `minAppVersion` of the downloaded Hashi `manifest.json` when the Hashi picture is selected (1.14.4 at writing); without it the demo needs no minimum.
- **One picture times out or its region is missing:** that picture failed with the reason; its file untouched; continue (F3-AC5).
- **SIGINT/SIGTERM/uncaught error:** emergency cleanup kills Obsidian and removes the temp root (profile always; vault unless `--keep`), then re-raises the signal, so the process ends with exit 1 only if it survives the re-raise (F3-AC6). An interrupt during the Hashi download stops the downloads and writes nothing more (`installHashi` takes the run's `AbortSignal`); the harness then cleans up. The cleanup covers the root from its creation: the harness registers it before the builder runs, `withObsidian` registers its own for the Obsidian lifetime.

### Complex Logic

```
ALGORITHM: take pictures
INPUT: selected shots, manifest, page
OUTPUT: per-shot result (written | failed: reason)

FOR shot IN selected (registry order):
  TRY (timeout 20 s per step):
    close dialogs and notices
    IF shot.view == "note": open manifest[shot.document] in reading view; wait rendered
    IF shot.view == "hashi-preview":
       snapshot = mtime and size of every file outside .obsidian/
       open manifest[shot.document]; executeCommandById("miyo-tomo-hashi:execute-instructions-document")
       wait for the rendered action list (.hashi-execution-modal .hashi-execution-modal-body)
    normalise view; rect = probe(shot.region); grow viewport if needed
    png = captureScreenshot(clip=rect)
    IF shot.view == "hashi-preview": close the modal with at most two Escape keys, no clicks (the first cancels the
       preview into Hashi's summary with every action skipped, the second closes it; Execute is never clicked);
       compare mtime and size of every file outside .obsidian/ with the snapshot; fail with the changed, added or
       removed paths, else print "vault unchanged"
    write tmp; rename to shot.file
    result written
  CATCH e: close the modal and compare as above (also when the picture failed); result failed e.message   # file untouched
  FINALLY: clear viewport override
EXIT 1 if any failed else 0
```

## Deployment View

No change to Tomo's deployment: nothing is installed into instances, the container or CI. The harness runs only on the owner's Mac; pytest runs wherever the suite runs (host venv, container).

- **Environment:** macOS host (capture); any (checks).
- **Configuration:** optional `OBSIDIAN_BIN` (default `/Applications/Obsidian.app/Contents/MacOS/Obsidian`); `DOCS_SHOTS_PYTHON` (default `./venv/bin/python`).
- **Dependencies:** Obsidian, Node ≥ 22, network for the Hashi picture.
- **Performance:** all six pictures within 5 minutes (measured once with the owner, CON-5).

## Cross-Cutting Concepts

### Pattern Documentation

```yaml
# Existing patterns used in this feature
- pattern: Hakobi docs:screenshots (Hakobi/docs/live-testing.md)
  relevance: CRITICAL
  why: "Launch, isolation, capture and cleanup, ported"
- pattern: frozen clock around the renderers (new here; the 034 golden masks stamps instead)
  relevance: HIGH
  why: "Drift comparison byte for byte; stable file names and links in the pictures"
- pattern: zero-dependency host Node script (scripts/notify-bridge.js)
  relevance: MEDIUM
  why: "Precedent for ADR-1"

# New patterns created for this feature
- pattern: builder/harness file contract (shots.json + .docs-demo.json)
  relevance: HIGH
  why: "Joins the Python and Node stages"
```

### User Interface & UX

The UI is the CLI output and the pictures.

- One line per picture: `✓ inbox-suggestions → docs/images/inbox-suggestions.png` or `✗ inbox-hashi-preview: <reason>`; then `Hashi <version>` when it was installed; then `<n> written, <m> failed in <s> s`.
- With `--keep`, `Demo vault kept: <absolute path>` comes right before the summary line (after `Hashi <version>`).
- Pictures: light theme, viewport 1200 px wide at 1x, no caret, tooltips, notices, status bar or scrollbars; the picture is its region: the note pane (856 px wide in the live run) or Hashi's modal content.
- Alt text in the docs says what is visible, e.g. "The suggestions document in Obsidian: the Approved box at the top, then two inbox items, each with its proposed actions and their checkboxes."

### System-Wide Patterns

- **Security:** no credentials anywhere; the CDP port is bound to loopback by Electron and lives only for the run; JS snippets take only whitelisted literals (port of `textLiteral`).
- **Error Handling:** per-picture isolation; global stops only before Obsidian starts or when Obsidian itself is unusable.
- **Performance:** no caching; the builder runs once per command.
- **i18n/L10n:** English demo content and English review (PRD Won't: German).
- **Logging/Auditing:** stdout lines only; no files outside `docs/images/` and the temp root.
- **Network:** documented in `PRIVACY.md` as maintainer tooling: HTTPS to github.com for the Hashi assets, and the loopback CDP port of the separate Obsidian for the length of a run.

## Architecture Decisions

- [x] ADR-1 **Harness language:** Node, zero dependencies (`.mjs`, Node ≥ 22 built-in `WebSocket`/`fetch`, tests with `node --test`); builder and checks in Python.
  - Rationale: near 1:1 port of working Hakobi code; no hand-written WebSocket framing; no new dependency; precedent `scripts/notify-bridge.js`; keeps the JS-snippet syntax check.
  - Trade-offs: two languages in one feature, joined by a file contract; Node ≥ 22 on the host.
  - User confirmed: 2026-12-09

- [x] ADR-2 **Layout:** feature folder `scripts/docs-shots/` (harness, `shots.json`, `demo/`, `README.md` as maintainer page), builder `scripts/lib/docs_demo.py`; checks in `tests/` (`test_docs_shots.py`, `docs_shots/*.test.mjs`, `fixtures/048-docs-shots/expected/`).
  - Rationale: the command, its modules and its input in one reviewable place; `scripts/CLAUDE.md` keeps tests out of `scripts/`, so everything a test runs or compares against lives in `tests/`; maintainer page beside the code like `evals/README.md`.
  - Trade-offs: `demo/` is read by both the command and the tests but lives with the command.
  - User confirmed: 2026-12-09; amended 2026-12-09 (tests and expected documents to `tests/`, after validation)

- [x] ADR-3 **Drift comparison:** the builder runs every renderer under a frozen clock (2026-03-09 09:30 UTC, time zone pinned to UTC, `TOMO_VERSION` unset) and compares documents byte for byte, with no masking; a test proves the output does not follow the real clock or time zone.
  - Rationale: the renderers stamp more than `generated`/`updated_at` (file-name prefixes in links and `md_peer`, `created:`, JSON `generated`, `tomo_version`); masking each shape is fragile, and frozen values also keep file names and links in the pictures stable.
  - Trade-offs: `frozen_clock()` patches four in-process clock sources by name; a renderer that reads the clock elsewhere fails the clock test until `frozen_clock()` covers it (deliberate). A fifth source, `token-render.py` (run as a subprocess by `render_via_script`), is out of reach; the demo templates therefore use no clock tokens (`{{uuid}}`, `{{datestamp}}`, `{{updated}}`, `{{date_iso}}`), and the clock test also scans the rendered notes copied into the vault.
  - User confirmed: 2026-12-09 (masking); changed to the frozen clock 2026-12-09 after validation found the extra stamps

- [x] ADR-4 **Hashi source:** the latest GitHub release, three assets downloaded into the temp vault on every run, no cache; version reported from `manifest.json`; network only in the capture command.
  - Rationale: pictures show the Hashi users install; no dependency on the local Hashi checkout.
  - Trade-offs: a retake on a different day may show a newer Hashi; needs network.
  - User confirmed: 2026-12-09

- [x] ADR-5 **Kado stand-in for the instruction set:** the builder has its own read-only stand-in over the demo notes (`read_note`, `search_by_name`, `note_exists`, `resolve_stem_to_path`, `list_dir`), not the test fixture `fake_kado.py`. The demo has no attachments, so the attachment census (`lib/basename_census.py`, which calls `_call_tool`) is not reached.
  - Rationale: tooling must not import test fixtures.
  - Trade-offs: ~60 lines near-duplicate of `tests/fixtures/034-t6-2-instructions-golden/fake_kado.py` (Technical Debt). It has no `graph()`: demo content that makes `lib/render_moc_actions.py` look up MOC link members would fail with an AttributeError; add the method before adding such content.
  - User confirmed: 2026-12-09

## Quality Requirements

- **Performance:** full retake ≤ 5 min wall clock on the owner's Mac (measured once, not gated); `tests/test_docs_shots.py` ≤ 10 s without the node tests.
- **Usability:** one command; no manual step between start and review; every failure names the picture and a reason.
- **Security:** zero personal data (privacy test over `demo/`, `expected/` and built documents); zero reads or writes under the owner's Obsidian profile (session plan test asserts every path is under the temp root).
- **Reliability:** a failed picture never leaves a partial file (atomic rename); the temp root is removed on success, failure and interrupt; the drift test is deterministic across days.

## Acceptance Criteria

**Demo vault and documents (PRD F1, F2)**
- [ ] F1-AC1: WHEN `build` runs, THE SYSTEM SHALL create a vault with `100 Inbox/`, the demo notes, the seven dailies of 2026-W10, the weekly template, at least one MOC, and every note a demo document links to or acts on (checked by resolving every wikilink and every action target that names an existing note against the built vault; notes the instruction set would create are excluded)
- [ ] F1-AC2: WHEN `build` runs, THE SYSTEM SHALL write only under `--out` and its own scratch directory, and SHALL refuse an `--out` that is not under the system temp directory (so never the repo or a vault) or that exists and is not empty
- [ ] F1-AC3: THE SYSTEM SHALL copy `tomo/config/snippets/miyo-tomo-doc.css` to `.obsidian/snippets/` and list it in `.obsidian/appearance.json` `enabledCssSnippets`
- [ ] F1-AC4: THE SYSTEM SHALL fail the privacy test IF any file under `scripts/docs-shots/demo/`, `tests/fixtures/048-docs-shots/expected/` or a built vault contains the current OS user name (whole word, case-insensitive; skipped when the name is shorter than 3 characters or is `you`) or an absolute home or system path (`/Users/`, `/home/`, `/private/`, `/var/`, `/Volumes/` not preceded by a path character, e.g. `(?<![\w.~-])`, so it is also found after a backtick, `=`, `,`, `file://` or a tag) not under `/Users/you`
- [ ] F2-AC1: WHEN `build` runs, THE SYSTEM SHALL write the documents for keys `suggestions`, `instructions_md`, `instructions_json`, `review_week`, `garden_audit`, `moc_proposal` and list them in `.docs-demo.json`
- [ ] F2-AC2: THE SYSTEM SHALL produce each document only through the renderer entry points named in "Document keys"; `docs_demo.py` contains no document markdown apart from the one checkbox-toggle pattern of the approval step, and any entry point that raises fails the build
- [ ] F2-AC3: WHILE building, THE SYSTEM SHALL make no network call and need no Kado or instance (the Kado stand-in is the only `KadoClient` used)
- [ ] F2-AC4: THE SYSTEM SHALL render `review_week` with at least one item in Done, Open and Recurring themes and one carried item marked `still open (previous review)`
- [ ] F2-AC5: THE SYSTEM SHALL fail `build`, naming the missing items, IF the set of item `id`s approved in the ticked suggestions document differs from the set of `id`s in the staging `out/manifest.json`, or IF `instructions_json.tomo.dropped_sources` or `withheld_extensions` is non-empty

**Capture (PRD F3, F4, F7)**
- [ ] F3-AC1: WHEN `shoot.mjs` runs on a valid host, THE SYSTEM SHALL write every registered picture to its `file`
- [ ] F3-AC2: THE SYSTEM SHALL start Obsidian only as `<bin> --user-data-dir=<temp>/profile --remote-debugging-port=<port>` with an `obsidian.json` that lists only the demo vault, and SHALL stop if the opened vault's `basePath` is not the demo vault
- [ ] F3-AC3: WHEN capturing, THE SYSTEM SHALL apply the light theme, viewport width 1200 at scale 1, and hide caret, tooltips, notices, status bar and scrollbars
- [ ] F3-AC4: WHERE `--only` is given, THE SYSTEM SHALL capture only those pictures and leave other files untouched; an unknown name exits 2, lists the registered names and creates nothing
- [ ] F3-AC5: IF a picture fails, THEN THE SYSTEM SHALL print its name and reason, leave its file untouched, continue, and exit 1
- [ ] F3-AC6: WHEN the command ends, fails or receives SIGINT/SIGTERM, THE SYSTEM SHALL stop Obsidian and remove the temp root (the vault kept only with `--keep`)
- [ ] F3-AC7: IF the host is not macOS, Obsidian is missing or Node < 22, THEN THE SYSTEM SHALL exit 2 with the missing item named, before writing any file
- [ ] F4-AC1: WHERE a selected picture has `view: hashi-preview`, THE SYSTEM SHALL install the three release assets into `.obsidian/plugins/miyo-tomo-hashi/`, enable the plugin, and print the version from `manifest.json`
- [ ] F4-AC2: WHEN taking the Hashi picture, THE SYSTEM SHALL run `miyo-tomo-hashi:execute-instructions-document`, capture `.hashi-execution-modal`, close it with at most two Escape keys and no clicks (never Execute), and fail the picture, leaving its file untouched, IF any file outside `.obsidian/` changed its mtime or size, or was added or removed, between a snapshot before the command and the check that runs after the capture and before the PNG is written (and also when the picture failed)
- [ ] F4-AC3: THE SYSTEM SHALL seed Hashi's `data.json` with `chosenInstanceName: null`, `ideBridgeEnabled: false` and `executionMode: "confirm"`, so Hashi has no instance to reach and runs nothing unconfirmed (coverage by configuration; recorded as such in the close-out). Since v1.1.4 it also sets `tomoInboxFolder: "100 Inbox"`.
- [ ] F4-AC4: IF a Hashi asset cannot be fetched within 30 s or its command is not registered within 20 s, THEN THE SYSTEM SHALL fail only the Hashi picture
- [ ] F7-AC1: WHERE `--keep` is given, THE SYSTEM SHALL keep the vault, print its absolute path, and remove only the profile

**Checks (PRD F5)**
- [ ] F5-AC1: WHEN a document from `render_documents` differs from its `expected/` file (`<key>.md`, `instructions_json.json`), THE SYSTEM SHALL fail with the key, the registry pictures with that `document`, and the command `./venv/bin/python scripts/lib/docs_demo.py refresh`
- [ ] F5-AC2: THE SYSTEM SHALL render every document under the frozen clock, so the output is identical under any real date and time zone, proven by rendering under two time zones on different calendar dates and by finding no real current date in any document
- [ ] F5-AC3: WHILE running in pytest, THE SYSTEM SHALL need no Obsidian, Kado or network; the `node --test` wrapper over the sorted `tests/docs_shots/*.test.mjs` files is skipped when `node` is absent
- [ ] F5-AC4: THE SYSTEM SHALL fail IF a registry entry names an unknown document key, a page that does not exist, or a file outside `docs/images/`, or IF a PNG in `docs/images/` has no registry entry

**Docs (PRD F6)**
- [ ] F6-AC1: THE SYSTEM SHALL embed each registered picture in its `page` exactly once, and every relative link and image in those pages resolves (checked by test); placement next to the explaining text is checked by owner review in the close-out
- [ ] F6-AC2: THE SYSTEM SHALL give every image link to `docs/images/` alt text of at least five words that is not the file name (checked by `test_pictures_are_embedded_with_alt_text`)
- [ ] F6-AC3: THE SYSTEM SHALL document in `scripts/docs-shots/README.md` the command, prerequisites, `--only`, `--keep`, `refresh`, and the Hashi network call

## Risks and Technical Debt

### Known Technical Issues

- The renderers read the clock in four in-process places (`lib/doc_frontmatter.py:247-250`, `instruction-render.py:473-474`, `suggestions-reducer.py:104` and `:1708-1710`) and `TOMO_VERSION` (`instruction-render.py:1031`, set in the container by `begin-tomo.sh`); `frozen_clock()` covers these. A fifth, `token-render.py:459`, runs in a subprocess (`instruction-render.py:247-263`, called at `:592`) and inherits only `TZ`; demo templates carry no clock tokens, so it writes no date. The pictures show 2026-03-09 dates; dates are not personal data.
- `instruction-render.py` drops items whose source note is missing (lines 440-458) with only a `[skip]` line on stderr and exit 0; F2-AC5 turns that into a build failure.
- Hashi's preview wording "Preview on / off / No confirmation" in Tomo's docs does not match Hashi's `executionMode` (`confirm` / `auto-run` / `silent`); separate doc fix, not part of this spec.

### Technical Debt

- ADR-5 near-duplicate of `fake_kado.py` (~60 lines).
- The harness is a port, so Hakobi fixes do not flow to Tomo automatically (constitution: no shared code).

### Implementation Gotchas

- Hyphenated scripts (`suggestions-render.py`, `instruction-render.py`, `garden-audit-render.py`, `suggestions-reducer.py`) load through `importlib`; `tomo/scripts` must be on `sys.path` before `lib.*` imports.
- `garden-audit-render` and `instruction-render` read profiles relative to their script directory; call them from the source tree, not a copy.
- `instruction-render.main()` takes no arguments and reads `sys.argv`; set and restore it, and replace `KadoClient` on the loaded module before calling (pattern in `034-t6-2…/record.py:60-112`).
- `instruction-render.py` uses `now.astimezone()` for the file-name prefix, which follows the host time zone; `frozen_clock()` pins `TZ=UTC` and calls `time.tzset()`, and restores both, so a test run in another zone stays byte-identical.
- `render_document` returns `(text, counts)` and `render_moc_proposal_doc` returns `(filename, body)`; `config.max_results` defaults to 5.
- The carried review item must use the shape `render_document` expects for `carried`; build it from a real `review_doc` test fixture, not from the docstring.
- `suggestions-reducer.py` imports `kado_client` at module top; importing is fine offline, constructing a client is not.
- `instruction-render.py` and `suggestion-parser.py` default `--config`, `--shared-ctx`, `--tag-handler-groups-dir` and the MOC template lookup (`suggestion-parser.py:577-589`) to paths relative to the working directory; the builder passes all of them and runs the parser with `cwd=<scratch>`, so running from an instance directory cannot change the output.
- Actions in `instructions.json` carry action ids (`I01…`), not item ids; items join through the staging `manifest.json` (`instruction-render.py:634-642`) and `tomo.dropped_sources` (`:1176-1186`).
- `instruction-render.py` writes relay files into the parent of `--output-dir`; the staging folder keeps them out of the vault and the repo.
- Electron's single-instance lock is per profile; a stale `profile/` from a killed run must be removed before launch (session guard).
- Obsidian may open the settings or a vault chooser on first launch of a fresh profile; the registry (`obsidian.json`) with `open: true` prevents the chooser (Hakobi `session.ts:86-88`).
- Large PNG replies over CDP arrive as one big WebSocket message; Node's built-in `WebSocket` handles it, no size option needed.
- `node --test` inside the container: Node exists there (Claude Code needs it); skip cleanly where it does not.

## Glossary

### Domain Terms

| Term | Definition | Context |
|------|------------|---------|
| Demo vault | A throwaway Obsidian vault built from invented content | Built by the builder, opened by the harness |
| Demo document | One of the Tomo documents rendered into the demo vault | Keys in "Document keys" |
| Picture | A PNG in `docs/images/` taken by the harness | Registered in `shots.json` |
| Drift | A demo document that no longer equals its checked-in state | Detected by `tests/test_docs_shots.py` |
| Refresh | Rewriting `expected/` from the current renderers | `docs_demo.py refresh` |

### Technical Terms

| Term | Definition | Context |
|------|------------|---------|
| CDP | Chrome DevTools Protocol: JSON-RPC over WebSocket to drive Chromium/Electron | Harness ↔ Obsidian |
| Temp root | `$TMPDIR/tomo-docs-shots-*` holding the vault and the Electron profile | Removed at the end of a run |
| Electron profile | The `--user-data-dir` folder Obsidian keeps its app state in | A fresh one per run (CON-4) |
| Golden | A checked-in expected output a test compares against | `expected/` |

### API/Interface Terms

| Term | Definition | Context |
|------|------------|---------|
| `shots.json` | Picture registry: name, file, page, document, view, region | Harness and checks |
| `.docs-demo.json` | Build manifest: document key → vault path | Builder → harness |
| `executeCommandById` | Obsidian API to run a command | Opens Hashi's preview |
