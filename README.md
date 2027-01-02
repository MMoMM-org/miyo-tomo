
<p align="center">
  <img src="assets/tomo_banner_clean.svg" alt="MiYo Tomo — Personal Knowledge Companion" width="680">
</p>

# MiYo Tomo (友)

> ⚠️ **Alpha** — Tomo is under active development. Expect breaking changes, rough edges, and evolving commands. Feedback and issues welcome.

**Tomo (友, "friend") is an AI knowledge companion for your Obsidian vault** — not just an inbox processor. It helps you make sense of what you capture and shape it into knowledge you can navigate: triaging your inbox, exploring vault structure and MOC hierarchy, and suggesting how to connect, file, and shape each item into well-formed notes. You stay the author throughout — Tomo proposes the changes, you review and apply them.

Tomo runs inside an isolated Docker container. It reads and writes your vault through [MiYo Kado](https://github.com/MMoMM-org/miyo-kado) — no direct filesystem access to your Obsidian vault.

<p align="center">
  <img src="assets/tomo-hanko.png" alt="Tomo hanko seal (友)" width="140">
</p>

## What Tomo Does

- **`/inbox`** — 2-pass inbox processing: analyses files, proposes actions, generates detailed instructions
- **`/explore-vault`** — Discovers vault structure, MOC hierarchy, frontmatter patterns, tag taxonomy
- **`/garden-audit`** — Audits the whole vault for structural problems (unparented notes, orphans, broken `up::`, parents that exist but aren't tagged as MOCs, dead wikilinks, duplicate stems, stale MOCs) and writes a severity-ordered review report to your inbox. You tick the fixes you want, optionally ask Tomo to suggest repoint/filing targets, then apply via `/inbox` — same propose-then-approve model as the inbox
- **`/hashi-hook`** — Guided authoring of a [Tomo Hashi](https://github.com/MMoMM-org/miyo-tomo-hashi) `before`/`after` hook: drafts the `.cjs`, risk-classifies it, and delivers it plus a handoff doc to your inbox for you to review and place in `.tomo-hashi/hooks/`
- **`/note`** — Writes a note from one of your vault templates: picks the template, asks about the points your material leaves open, and delivers the filled note plus an instruction set to your inbox for you to apply in [Tomo Hashi](https://github.com/MMoMM-org/miyo-tomo-hashi)
- **`/amend`** — Changes one section of a note you already filed: adds text under a heading or replaces the text under it, and delivers the change as an instruction set to your inbox for you to apply in [Tomo Hashi](https://github.com/MMoMM-org/miyo-tomo-hashi)
- **`/connect`** — Connects one note you already filed: proposes its parent MOC, an entry in that MOC, related notes and tags in one list, and delivers what you approve as an instruction set to your inbox for you to apply in [Tomo Hashi](https://github.com/MMoMM-org/miyo-tomo-hashi)
- **`/review`** — Reviews a finished week, month or quarter from your daily notes, follows up what the previous review left open, and writes a review document to your inbox where you keep, edit or drop each item; the approved items go into your weekly, monthly or quarterly note via an instruction set for [Tomo Hashi](https://github.com/MMoMM-org/miyo-tomo-hashi), filling your own template sections where you mapped them. See [Review a week, month or quarter](docs/workflows/review.md); where the journal content it reads rests is in [PRIVACY.md](PRIVACY.md#where-read-content-rests).
- **Voice memo transcription (optional, local)** — drop audio files (`.m4a`, `.mp3`, `.wav`, …) into the inbox and `/inbox` transcribes them locally via [faster-whisper](https://github.com/SYSTRAN/faster-whisper) before Pass 1. Opt-in via the install wizard; the audio and the speech model stay on your machine, and the transcript is then processed like any other inbox note
- **IDE Bridge (optional, local)** — gives Claude Code inside the container live editor context from Obsidian (active file, selection, cursor) with each message you send, via the [Tomo Hashi](https://github.com/MMoMM-org/miyo-tomo-hashi) plugin. Opt-in via the install/update wizard; a `socat` proxy forwards a container-localhost port to the host, with no port exposed. The selected text comes from Hashi, not through Kado, so Kado's deny rules do not apply to it, see [PRIVACY.md](PRIVACY.md#in-every-session)
- Framework-agnostic — ships MiYo and LYT profiles; copy one to adapt it to your own framework

## How It Works

Tomo uses a **2-pass proposal model**. You always stay in control.

### Pass 1 — Suggestions

1. You trigger `/inbox` — Tomo reads inbox via Kado, classifies each file, matches to MOCs
2. Tomo writes a **suggestions document** with alternatives and confidence scores
3. You review in Obsidian — edit fields, pick alternatives, tick the `Approve` checkbox on each suggestion you want, and `Keep source files` where the original notes should stay
4. You tick the top-level `[x] Approved` checkbox when the whole document looks right

### Pass 2 — Instructions

5. You trigger `/inbox` again — Tomo detects the `[x] Approved` suggestions doc
6. Tomo deterministically produces three artifacts in the inbox:
   - **Rendered note files** — new markdown files with tokens resolved from your templates
   - **`instructions.md`** — human-readable instruction set with per-action `[ ] Applied` checkboxes
   - **`instructions.json`** — canonical machine-readable version (schema: `tomo/schemas/instructions.schema.json`, consumer contract: [`docs/instructions-json.md`](docs/instructions-json.md)), consumed by Tomo Hashi plugin
7. You apply each action manually in Obsidian (move files, add MOC links, update daily notes) and tick `[x] Applied` per action

### Cleanup

8. Applied documents stay in your inbox until you remove them, or Tomo Hashi does with its setting **Clean up after full apply** (off by default). `/inbox` reports `idle` for this work

**Tomo proposes, you decide, you apply.**

## Architecture

### 4-Layer Knowledge Stack

| Layer | What | Format |
|-------|------|--------|
| Universal PKM Concepts | Framework-agnostic vocabulary | Skill logic |
| Framework Profiles | Framework-specific defaults (MiYo, LYT) | YAML |
| User Config | Your vault-specific ground truth | YAML |
| Discovery Cache | Auto-discovered vault semantics | YAML (advisory) |

User config always wins over profile defaults. Discovery cache informs but never overrides.

### Security Model

- Tomo's vault access goes through Kado MCP (5-gate permission chain). One exception, off by default: the IDE Bridge hands Claude the text you select in Obsidian, past Kado
- Docker container isolation — no vault filesystem mount
- MVP execution boundary: Tomo writes only to the inbox folder
- Every change is a proposal — user approval required before application

## Quick Start

```bash
git clone https://github.com/MMoMM-org/miyo-tomo.git
cd miyo-tomo
bash scripts/install-tomo.sh
bash ~/MiYo/Tomo/<name>/begin-tomo.sh   # generated at the instance location you chose, builds image on first run
```

The install script walks you through vault path, framework profile selection, concept folder mapping, git user, and Kado connection. It then generates a `begin-tomo.sh` launcher at your chosen instance location with all paths baked in. See [docs/installation.md](docs/installation.md) for the lean install path or [docs/setup.md](docs/setup.md) for the interactive walkthrough and post-install ops.

**Launcher flags** (`bash begin-tomo.sh --help`):
- `--rebuild-image` — force Docker image rebuild
- `--auto` — auto-permission mode (Claude Code's classifier approves safe actions)
- `--yolo` — skip all permission prompts (trusted use only)
- `--bash` — launch a bash shell instead of Claude Code (debugging)

OAuth re-auth: run `claude login` inside the container. Port 10000 (the OAuth callback) is **not** exposed by default — normal operation runs off the mounted credentials. Pass `--auth-port` (or set `"exposeAuthPort": true` in `tomo-install.json`) to expose it for the in-container login.

## Prerequisites

- Docker
- Git, jq
- [MiYo Kado](https://github.com/MMoMM-org/miyo-kado) v1.5.0+ running and accessible (default: `127.0.0.1:23026`). From 1.5.0 Kado says why it refused a write, so Tomo can tell you what to do; see [Blocked Writes (Kado Conflicts)](docs/troubleshooting.md#blocked-writes-kado-conflicts)
- Python 3 (for host-side scripts)

### Kado API Key Configuration

Tomo's API key in Kado must have:
- **Read access** to all concept folders configured in `vault-config.yaml`
- **Write access** to the inbox folder (for writing suggestions and instruction sets)
- **Tag read access (all tags)** — Tomo's `/explore-vault` uses `listTags` to discover your full tag taxonomy (prefixes, types, states). If the API key restricts tag access to specific prefixes, Tomo will only see those and miss the rest. For best results, allow unrestricted tag read access.
- **Lifecycle tag access** for the tag prefix (default: `#MiYo-Tomo`). Kado will return `FORBIDDEN` on tag searches if this prefix is not whitelisted. Add `MiYo-Tomo` (or your custom prefix) to the key's allowed tag prefixes in Kado's settings.

## Repository Structure

```
miyo-tomo/
├── tomo/                  # Source of truth — deployed to instance
│   ├── .claude/           # Agents, commands, skills, rules
│   ├── config/            # Example configs and reference templates
│   └── profiles/          # Framework profiles (miyo.yaml, lyt.yaml)
├── scripts/               # Install, update, and utility scripts
│   ├── lib/               # Shared Python library (Kado client)
│   ├── install-tomo.sh    # Setup wizard
│   ├── update-tomo.sh     # Update managed files in existing instance
│   ├── cleanup-tomo.sh    # Remove install artifacts (for re-install / testing)
│   ├── backup-tomo.sh     # Archive instance config + cache to a tarball
│   ├── restore-tomo.sh    # Re-hydrate an instance from a backup tarball
│   ├── begin-tomo.sh.template # Launcher template rendered into each instance
│   ├── docs-shots/        # Maintainer tool: retakes the pictures in docs/images/
│   ├── vault-scan.py      # Vault structure scanner (/explore-vault step 1)
│   ├── topic-extract.py   # Topic keyword extraction
│   ├── moc-tree-builder.py # MOC discovery + hierarchy
│   ├── cache-builder.py   # Discovery cache assembly
│   ├── token-render.py    # Template token resolution
│   ├── suggestions-reducer.py # Pass-1 fan-out reducer
│   ├── suggestions-render.py  # Pass-1 suggestions-doc rendering
│   ├── suggestion-parser.py   # Parse approved suggestions
│   ├── instruction-render.py  # Pass-2 deterministic rendering (notes + instructions.{json,md})
│   ├── instructions-dryrun.py # Validate instructions.json is machine-consumable
│   ├── state-init.py / state-update.py  # Lifecycle state
│   ├── read-config-field.py   # Batch read vault-config values
│   ├── vault-reset.sh         # Reset the test vault inbox between pipeline stages
│   └── yaml-fixer.py          # YAML error recovery
├── tests/                 # Python unit tests (host-only; not synced to instance)
│   ├── test-008-phase1.py        # instruction-render: actions, schema, MD
│   ├── test-instructions-diff.py # diff coverage audit
│   ├── test-vault-config-writer.py # tags section writer
│   └── test-shared-ctx-tags.py   # shared-ctx prefix filtering
├── tomo/schemas/          # JSON schemas (suggestions, item-result, instructions)
├── evals/                 # Runtime-prose eval gate ([evals/README.md](evals/README.md))
├── docs/                  # Setup, troubleshooting, specs
├── docker/                # Dockerfile and entrypoint (source of truth)
├── tomo-instance/         # (gitignored) dev instance only; normal instances live at ~/MiYo/Tomo/<name>/
├── tomo-home/             # (gitignored) dev instance only: Docker /home/coder mount
└── begin-tomo.sh          # (gitignored) dev instance only: launcher
```

Maintainers retake the documentation pictures with [scripts/docs-shots/README.md](scripts/docs-shots/README.md).

## Agents

| Agent | Role |
|-------|------|
| `vault-explorer` | Scans vault structure, builds MOC tree, generates discovery cache |
| `voice-transcriber` | Phase 0a of `/inbox` — transcribes audio files to sibling `.md` via local faster-whisper (opt-in) |
| `suggestion-conductor` | Pass 1 orchestrator — fans out over inbox sources, collects analyst results, writes suggestions doc |
| `inbox-analyst` | Pass 1 subagent — classifies ONE item per invocation |
| `synthesis-conductor` | Pass 2 orchestrator — renders instructions from approved suggestions, writes rendered notes + `instructions.{json,md}` |
| `moc-architect` | MOC proposal — discovers topic clusters, proposes new MOCs, emits proposal doc to inbox |
| `garden-auditor` | Garden audit — scans the vault for structural problems, renders the review report + wire, and enriches suggest targets on request |
| `review-digester` | `/review` subagent (Haiku) — condenses ONE week (or part of one) of the period read |
| `review-carryover` | `/review` subagent (Sonnet) — takes the open items, intentions and themes of the previous reviews |
| `review-proposer` | `/review` subagent (Sonnet) — writes the proposals for the whole period from the condensed weeks and the carried items |

## Commands

| Command | Description |
|---------|-------------|
| `/inbox` | Process inbox (auto-detects: cleanup → Pass 2 → Pass 1) |
| `/explore-vault` | Scan vault and build discovery cache |
| `/tomo-setup` | Post-install wizard (vault discovery, user rules, templates, trackers, daily log). Sub-sections: `rules`, `templates`, `trackers`, `daily-log`. |
| `/note` | Write a note from one of your vault templates: asks about the points your material leaves open, then delivers the filled note plus an instruction set to the inbox. `--process <template>` creates or changes that template's process file. See [Write a note from a template](docs/workflows/note.md). |
| `/amend` | Change one section of a note you already filed: add text under a heading or replace the text under it, delivered as an instruction set for Tomo Hashi to apply. See [Change a note you already filed](docs/workflows/amend.md). |
| `/connect` | Give a note you already filed its parent MOC, an entry in that MOC, related notes and tags, delivered as an instruction set for Tomo Hashi to apply. See [Connect a note you already filed](docs/workflows/connect.md). |
| `/review` | Review a finished week, month or quarter from your daily notes: `/review week`, `/review month`, `/review quarter`, `/review 2026-W13`, `/review 2026-Q1`, or `/review setup` to configure it (including which template sections the review fills). Writes a review document to the inbox; the approved items go into the mapped sections of the periodic note, the rest into its review section. An open review you no longer want can be discarded: Tomo marks it `discarded`, leaves the file in the inbox for you to delete, and no longer offers it (#270). See [Review a week, month or quarter](docs/workflows/review.md). |
| `/moc-propose` | Propose a new MOC for a topic, folder, classification, or whole-vault scan. |
| `/garden-audit` | Audit the vault for structural problems (orphans, dead links, broken `up::`, stale MOCs, …); writes a review report to apply via `/inbox`. Sub-modes: `configure` (exclusion wizard), `suggest` (candidate repoint/filing targets), `stats` (read-only overview). |
| `/hashi-hook` | Author a [Tomo Hashi](https://github.com/MMoMM-org/miyo-tomo-hashi) `before`/`after` hook; risk-classifies the generated code and delivers it plus a handoff doc to the inbox. |
| `/tomo-help` | Context-aware help inside the session. Pass a topic keyword (e.g. `inbox`, `kado`, `docker`, `login`) or run with no argument for a topic menu. |

## `@` File Picker

Tomo replaces Claude Code's built-in filesystem `@` picker with a vault-aware
one (`tomo/dot_claude/scripts/file-suggestion.sh`). When you type `@` in a
Tomo session:

- **Empty `@`** — shows your currently-open Obsidian notes first, then inbox,
  then other vault files (total: 15 results).
- **`@<query>`** — fuzzy-matches across open notes + inbox + vault in one pass
  (via `fzf --filter`), head 15.

No scope prefixes — one unified candidate stream. Results are cached (inbox:
30 s TTL, vault: 1 h TTL, invalidated by `/explore-vault`). Open-note
awareness requires Kado v0.7.0+ (`kado-open-notes`); older Kado versions
silently fall back to inbox + vault only.

Picked notes insert as `@Calendar/301 Daily/2026-03-26.md` into your prompt.
Claude Code tries to `Read` them locally, hits `ENOENT` (paths are
vault-relative), and the session falls back to `kado-read` — so expect one
extra tool call per pick.

## Platform Support

| Platform | Status |
|----------|--------|
| macOS    | Supported |
| Linux    | Supported |
| Windows  | PRs welcome — not maintained by us |

On native Linux Docker, desktop notifications from a Tomo session do not arrive: the host notify bridge listens on loopback only, and the container reaches the host through the Docker bridge gateway.

## Part of MiYo

- **Kokoro** (心) — Architecture and decisions (private)
- **Kouzou** (構造) — Claude Code infrastructure (private)
- **[Kado](https://github.com/MMoMM-org/miyo-kado)** (門) — MCP server for Obsidian vault access
- **Tomo** (友) — AI workflows (this repo)
- **Tomo Hashi** (友橋) — Obsidian plugin that reads `instructions.json` and executes actions in the vault. Tomo writes instruction sets in wire v5, which needs Tomo Hashi 0.36.0 or later; an older Hashi refuses sets that carry the new checks, so update Tomo Hashi first. Before Hashi replaces text or deletes a note, it compares the note with what Tomo read and refuses the change if you edited it since, see [If you edit a note before you apply](docs/workflows/inbox.md#if-you-edit-a-note-before-you-apply). Consumer contract: [`docs/instructions-json.md`](docs/instructions-json.md). Tomo can scaffold Hashi's `before`/`after` hooks for you via `/hashi-hook`.

## License

MIT

### Acknowledgements

Tomo's format-knowledge skills (`obsidian-markdown`, `obsidian-bases`, `obsidian-canvas`) draw on
format conventions documented in [kepano/obsidian-skills](https://github.com/kepano/obsidian-skills)
(MIT). Used as reference material; no source code copied.

The `obsidian-dataview` skill draws on the official
[blacksmithgu/obsidian-dataview](https://github.com/blacksmithgu/obsidian-dataview) documentation
(MIT). Used as reference material; text is original, no source copied.
