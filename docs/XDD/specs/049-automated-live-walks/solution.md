---
title: "Automated live walks"
status: approved
version: "1.4"
---

# Solution Design Document

> v1.4 (2026-12-26, changed by spec 051 / #299): amend walks. A walk may set `kind: "amend"` (default `review`),
> must then name `set_check` (`required`, `if-delivered` or `none`), and may set `disallowed_tools` (amend walks:
> `["AskUserQuestion"]`) and `shared_graders` (groups under `walks/_graders/`). `run` gains `--hold`: after the grading
> the run's own Obsidian stays open until Enter or Ctrl-C, with the container and the credentials file already gone; not
> with `--runs` above 1. `scripts/live-walk/README.md` is the living description.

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
- [x] Implementation examples use actual schema column names (not pseudocode), verified against migration files. Here that means real field names verified against the Kado source, the stream-json spike trace and `review_doc_parse.py`; there are no migrations.
- [x] Complex queries include traced walkthroughs with example data showing how the logic evaluates

---

## Constraints

- **CON-1:** Runs on the macOS host only. Requirements:
  - Node ≥ 22, the same as docs-shots.
  - The repo venv at `./venv/bin/python`.
  - Docker, with the existing `miyo-tomo:latest` image.
  - Obsidian at `/Applications/Obsidian.app`, or wherever `OBSIDIAN_BIN` points.

  A real run starts outside Claude Code's sandbox, because Obsidian dies with SIGTRAP inside it.
- **CON-2:** No new dependencies:
  - Node: built-ins only, as in docs-shots.
  - Python: what the venv already has (`yaml`, `jsonschema`).

  Shell code follows bash 3.2. Every file starts with a `# version: X.Y.Z` header (`// version:` in JS), like the rest of `scripts/`.
- **CON-3:** Privacy and safety:
  - Constitution L1 and L2 apply: local-first, no telemetry, and no deletion outside the run's own temp folders.
  - The results area must be gitignored.
  - Only the verdict line and the results path are ever quoted.
  - The live instance `tomo-privat`, the dev instance `tomo-instance`, the dev home `tomo-home`, the instance registry and the test vault are never written.
  - The 1Password CLI is called only by the driver when the owner starts it. The assistant never calls it.
- **CON-4:** Cost. Every real run costs model time. Walks are never part of the test suite, CI or a merge gate.

## Implementation Context

### Required Context Sources

#### Documentation Context

```yaml
- doc: docs/XDD/specs/049-automated-live-walks/requirements.md
  relevance: HIGH
  why: "The 55 criteria this design must satisfy"
- doc: docs/XDD/ideas/2026-12-15-automated-live-walks.md
  relevance: HIGH
  why: "Approved design and the Phase 0 spike results (trace shape, agent behaviour, doc_path location)"
- doc: scripts/docs-shots/README.md
  relevance: HIGH
  why: "The pattern this harness follows: host Node command, throwaway Obsidian, Python helper, exit codes 0/1/2"
- doc: scripts/CLAUDE.md
  relevance: HIGH
  why: "Blast-radius rules for scripts/ (guarded rm, isolated install flags)"
- doc: evals/README.md
  relevance: HIGH
  why: "Grader file format and semantics reused by walk graders"
- doc: Kouzou/evolution/2026-12/2026-12-15_pr-reviewer.md
  relevance: MEDIUM
  why: "The setup-token + 1Password + CLAUDE_CODE_OAUTH_TOKEN pattern reused for the login"
- doc: docs/XDD/specs/047-review-chunked-read/live-walk.md
  relevance: MEDIUM
  why: "The manual walk this automates; its R4 run is the shape of review-weekly-cold"
```

#### Code Context

```yaml
- file: scripts/docs-shots/lib/launch.mjs
  relevance: HIGH
  why: "withObsidian, freePort, stopProcess: reused unchanged"
- file: scripts/docs-shots/lib/session.mjs
  relevance: HIGH
  why: "Temp-root naming and assertRemovable: the prefix becomes a parameter (ADR-1)"
- file: scripts/docs-shots/lib/emergency.mjs
  relevance: HIGH
  why: "createEmergencyCleanup: reused; removal is checked at registration, not in the handler"
- file: scripts/docs-shots/lib/hashi.mjs
  relevance: HIGH
  why: "HASHI_DATA (bridge off, no instance), snapshotVault/changedPaths: reused"
- file: scripts/docs-shots/lib/wait.mjs
  relevance: MEDIUM
  why: "waitFor: polling Kado readiness"
- file: scripts/lib/docs_demo.py
  relevance: MEDIUM
  why: "Folder-under-temp guard (_checked_out_dir) and the Python-helper-called-from-Node pattern"
- file: tests/grader_patterns.py
  relevance: HIGH
  why: "Offline grader evaluator; moves to scripts/lib/grader_eval.py (ADR-3)"
- file: tomo/scripts/lib/kado_client.py
  relevance: HIGH
  why: "read_note / write_note with expected_modified; retries 429/503 itself, not CONFLICT"
- file: tomo/scripts/lib/review_doc_parse.py
  relevance: HIGH
  why: "What counts as approved: column-0 '- [x] Approved', %%sN%% section boxes, %%tN%% items"
- file: tests/review_deliver_helpers.py
  relevance: MEDIUM
  why: "schema_errors (Draft 2020-12) for instruction-set validation"
- file: scripts/install-tomo.sh
  relevance: HIGH
  why: "Isolated install flags; copies host credentials (1393-1407), which the driver removes"
- file: scripts/lib/begin-tomo.sh.template
  relevance: HIGH
  why: "The docker run block the parity test reads (ADR-2); must stay unchanged"
- file: docker/entrypoint.sh
  relevance: MEDIUM
  why: "Runs from the mounted home; exits on >1 ide lock; exec \"$@\""
- file: /Volumes/Moon/Coding/MiYo/Kado/src/core/config-normalize.ts
  relevance: MEDIUM
  why: "apiKeys[].id passes through unchecked; server merged with defaults"
```

#### External APIs

```yaml
- service: Claude Code CLI (claude -p) in the Tomo container
  doc: spike trace, docs/XDD/ideas/2026-12-15-automated-live-walks.md
  relevance: HIGH
  why: "stream-json events: system/init, assistant, user, system/task_started, task_notification, result{total_cost_usd, model_usage_since_last_result, is_error, subagent_stats}"
- service: Kado MCP (HTTP, Streamable)
  doc: tomo/scripts/lib/kado_client.py
  relevance: HIGH
  why: "Vault actions and the readiness and key probes"
- service: 1Password CLI (op read)
  doc: Kouzou pr-reviewer guide
  relevance: MEDIUM
  why: "Reads the walk token at start, only when the owner runs the command"
```

### Implementation Boundaries

- **Must Preserve:**
  - `begin-tomo.sh.template` and every generated launcher.
  - The docs-shots behaviour and its 223 harness tests. The prefix parameter defaults to the docs-shots value.
  - The behaviour of `tests/grader_patterns.py` for its four importing test files. It becomes a re-export.
  - `install-tomo.sh` unchanged.
- **Can Modify:**
  - `scripts/docs-shots/lib/session.mjs`, to make the removal guard's options parameters: root prefix, vault name, removable children and `resolveLinks` (realpath comparison), each validated, with the docs-shots defaults.
  - `scripts/docs-shots/lib/launch.mjs`, so `withObsidian` passes the session options to the guard before it registers anything with the emergency cleanup.
  - `tests/grader_patterns.py`, which shrinks to a shim.
  - `.gitignore`, only if `tomo-tmp/` were not already ignored. It is, so no change.
  - `scripts/CLAUDE.md`, to list the new contents.
- **Must Not Touch:**
  - `/Volumes/Moon/Apps/tomo/**` (tomo-privat), `tomo-instance/`, `tomo-home/` and `~/.tomo/instances.json`.
  - The test vault `/Volumes/Moon/Coding/MiYo/temp/Privat-Test`. The snapshot command only reads it.
  - Kouzou's PR-reviewer files and its token reference.
  - Any runtime file under `tomo/`.

### External Interfaces

#### System Context Diagram

```mermaid
graph TB
    Owner[Owner in a terminal] -->|walk.mjs run/snapshot| Driver[Live-walk driver]
    Assistant[Assistant] -->|writes walks, reads reports| Repo[(scripts/live-walk/walks)]
    Repo --> Driver
    Driver -->|op read| OnePW[1Password CLI]
    Driver -->|spawn, CDP| Obsidian[Throwaway Obsidian + Kado on run port]
    Driver -->|docker run/exec/stop| Container[Tomo container, claude -p]
    Container -->|MCP over host.docker.internal:port| Obsidian
    Driver -->|python helper| Helper[live_walk.py]
    Helper -->|MCP over localhost:port| Obsidian
    Helper -->|read only| TestVault[(Privat-Test)]
    Helper --> Golden[(~/.tomo/live-walk/golden)]
    Driver --> Results[(tomo-tmp/live-walks/)]
```

#### Interface Specifications

```yaml
inbound:
  - name: "walk.mjs CLI"
    type: command line
    format: "node scripts/live-walk/walk.mjs snapshot [--source <vault>] | run <walk> [--keep] [--hold] [--runs N (1–20)] | list"  # --hold: v1.4
    data_flow: "Owner starts snapshot or run; exits 0 pass, 1 fail/abort, 2 usage/host"

outbound:
  - name: "claude -p turn"
    type: docker exec subprocess
    format: "stream-json lines on stdout"
    authentication: "CLAUDE_CODE_OAUTH_TOKEN passed by name (docker exec -e NAME), value in the driver's env only"
    criticality: HIGH
  - name: "Kado MCP"
    type: HTTP
    format: "MCP tools/call (kado-read, kado-write)"
    authentication: "Bearer: the run's minted key"
    criticality: HIGH
  - name: "1Password"
    type: subprocess
    format: "op read <op:// reference> → token on stdout"
    criticality: MEDIUM

data:
  - name: "Golden snapshot"
    type: folder ~/.tomo/live-walk/golden (0700)
    connection: filesystem
    data_flow: "Written by snapshot only; copied per run"
  - name: "Results"
    type: folder tomo-tmp/live-walks/<UTC>-<walk>[-N]/, with changed-files.txt and transcripts/ (*.jsonl only)
    connection: filesystem
    data_flow: "Written per run, never deleted by the driver"
```

### Cross-Component Boundaries

- **Changed for the harness only:** docs-shots' `session.mjs` gains parameters. Its docs-shots defaults keep its own behaviour identical, and its harness tests prove it.
- **Read, never changed:** the Kado source, the Tomo runtime, Kouzou. No cross-repo handoff is needed. Kado is only read, and its behaviour is used as it ships.

### Project Commands

```bash
# Tests (the harness unit tests run in the normal suite)
Unit/All: ./venv/bin/python -m pytest tests/
Node harness: node --test tests/live_walk/*.test.mjs   # also run from pytest, as tests/test_docs_shots.py does
Lint: ./venv/bin/ruff check scripts/lib/live_walk*.py scripts/lib/grader_eval.py tests/

# The command (owner, host terminal, unsandboxed)
Snapshot: node scripts/live-walk/walk.mjs snapshot
Run: node scripts/live-walk/walk.mjs run review-weekly-cold [--keep]
List: node scripts/live-walk/walk.mjs list
```

## Solution Strategy

- **Architecture pattern:** a host orchestrator in Node with one Python helper for the domain work. This is the docs-shots and `docs_demo.py` split (ADR-1).
  - Node owns the processes: Obsidian, the container, turns, limits, teardown and the report.
  - Python owns everything that already exists in Python: the Kado client, the review-document grammar, the schemas and the grader evaluator. This keeps one implementation of each.
- **Integration approach:**
  - The driver talks to Tomo only through `claude -p`, as the owner does.
  - It talks to the vault only through the run's own Kado. The one exception is seeds, which are written to disk before Obsidian starts.
- **Justification:**
  - The Phase 0 spike proved `claude -p --resume` drives a skill as the interactive session does.
  - docs-shots already solved the hardest host problems: throwaway Obsidian, plugin trust and emergency cleanup.
  - Reuse keeps the guards and the grader semantics single-sourced.
- **Key decisions:** ADR-1 to ADR-4 below, confirmed by the owner on 2026-12-15.

## Building Block View

### Components

```mermaid
graph LR
    CLI[walk.mjs<br/>CLI + verdict] --> Def[definition.mjs<br/>load + validate walk]
    CLI --> Env[environment.mjs<br/>prepare + teardown]
    CLI --> Dlg[dialogue.mjs<br/>turns, matching, limits]
    CLI --> Rep[report.mjs<br/>report + results folder]
    Env --> DS[docs-shots lib<br/>withObsidian, guards, cleanup]
    Env --> Box[container.mjs<br/>docker args, run, exec, stop]
    Env --> Login[login.mjs<br/>token or fallback]
    Dlg --> Box
    Env --> Py[live_walk.py]
    Dlg --> Py
    Rep --> Py
    Py --> GE[grader_eval.py]
    Py --> KC[kado_client.py]
```

The diagram shows the components that own a feature. `walk.mjs` also uses three helpers that own no feature of their own: `lib/args.mjs`, `lib/run-steps.mjs` and `lib/commands.mjs`. `lib/deps.mjs` is the one place that builds the real world (processes, Obsidian, files, clock) and refuses inside a test run or CI. Every component takes it as an injected `deps` object.

| Component | Responsibility (exactly one) | PRD features |
|---|---|---|
| `walk.mjs` | Argument parsing, host preconditions, the run sequence, the owner-state hash before and after each run, the exit code. Helpers: `lib/args.mjs` (arguments, exit codes, path layout), `lib/run-steps.mjs` (preconditions, owner-state hash, grade, scan, versions), `lib/commands.mjs` (`list`, `snapshot`) | F2-AC5, F7-AC5, F8-AC2 (via deps), F12 |
| `definition.mjs` | Load a walk file and validate it statically | F4-AC1, F4-AC8, F9 (walk content) |
| `environment.mjs` | Build and tear down one run's world: temp root, vault copy, Obsidian, instance, home | F2-AC6, F2-AC7, F8-AC1, F8-AC4, F11 |
| `container.mjs` | The docker argument list, the image check, container start and stop, and one `claude -p` turn as a process. A turn resolves `{events, timedOut, stdout, code, spawnError, stderr, killError}`; `stderr` is never logged. | F2-AC4, F5-AC2 |
| `login.mjs` | Get the Claude token, or decide the fallback; remove credentials | F3 |
| `dialogue.mjs` | Play the steps: the turn loop, question matching, answers, vault-action dispatch, limits, abort kinds | F4-AC2–AC6, F5 |
| `report.mjs` | Results folder, report text, cost lines, and calling the secret scan | F7-AC1–AC4 |
| `live_walk.py` | The Python side: `snapshot`, `prepare-vault`, `install`, `vault-action`, `probe`, `grade`, `validate-set`, `scan-secrets`, `hash-state`. One entry point; the subcommands live in `live_walk_snapshot.py`, `live_walk_vault.py`, `live_walk_install.py`, `live_walk_kado.py` and `live_walk_checks.py`, the shared output contract and path guards in `live_walk_common.py` | F1, F2-AC2/3, F4-AC6/7/9, F6, F7-AC4 |
| `grader_eval.py` | Evaluate eval-format graders on a trace (moved from `tests/grader_patterns.py`) | F6-AC1/2/3 |

### Directory Map

**Component**: live-walk harness

```
scripts/
├── live-walk/                           NEW
│   ├── README.md                        NEW: how to snapshot and run, exit codes, token setup
│   ├── walk.mjs                         NEW: CLI entry
│   ├── lib/
│   │   ├── args.mjs                     NEW: arguments, exit codes, error classes, path layout
│   │   ├── commands.mjs                 NEW: list, snapshot
│   │   ├── definition.mjs               NEW
│   │   ├── deps.mjs                     NEW: realDeps() / testDeps(); refuses in a test run or CI
│   │   ├── session-options.mjs          NEW: LIVE_WALK_SESSION, the shared guard options (resolveLinks: true)
│   │   ├── environment.mjs              NEW
│   │   ├── container.mjs                NEW
│   │   ├── login.mjs                    NEW
│   │   ├── dialogue.mjs                 NEW
│   │   ├── report.mjs                   NEW
│   │   ├── run-steps.mjs                NEW: preconditions, owner-state hash, grade, scan, versions
│   │   └── python.mjs                   NEW: one place that spawns live_walk.py and parses its JSON
│   └── walks/
│       ├── review-weekly-cold.json      NEW
│       └── review-weekly-cold/graders/  NEW: *.md graders (eval format)
├── lib/
│   ├── live_walk.py                     NEW: the one entry point; loads the modules below
│   ├── live_walk_common.py              NEW: output contract, path guards, tmp_base()
│   ├── live_walk_snapshot.py            NEW: snapshot
│   ├── live_walk_vault.py               NEW: prepare-vault
│   ├── live_walk_install.py             NEW: install
│   ├── live_walk_kado.py                NEW: probe, vault-action
│   ├── live_walk_checks.py              NEW: grade, validate-set, scan-secrets, hash-state
│   └── grader_eval.py                   NEW (moved from tests/grader_patterns.py)
├── docs-shots/lib/session.mjs           MODIFY: prefix and vault name become options with docs-shots defaults
└── CLAUDE.md                            MODIFY: list live-walk/ and the two Python files
tests/
├── grader_patterns.py                   MODIFY: re-export from scripts/lib/grader_eval.py
├── live_walk/                           NEW: *.test.mjs (node --test) + fakes.mjs + trace fixtures
├── test_live_walk_cli.py                NEW: the entry point and its output contract
├── test_live_walk_snapshot.py           NEW: snapshot
├── test_live_walk_vault.py              NEW: prepare-vault
├── test_live_walk_install.py            NEW: install
├── test_live_walk_kado.py               NEW: probe, vault-action (fake Kado)
├── test_live_walk_checks.py             NEW: grade, validate-set, scan-secrets, hash-state
├── test_live_walk.py                    NEW (Phase 3): the pytest wrapper that runs node --test tests/live_walk/*.test.mjs
└── fixtures/049-live-walks/             NEW: redacted spike traces (turn-1/2, note text replaced by markers; see its README);
                                         vault/ (fixture vault with fake data.json files), install/ (vault-config.yaml), checks/ (graders)
```

Outside the repo, at run time:

```
~/.tomo/live-walk/            0700
├── golden/                   the slim snapshot (no working keys)
├── golden.json               snapshot manifest: source path, time, excluded items, file count
└── claude-token.ref          the op:// reference only (created by the owner)
$TMPDIR(real)/tomo-live-walk-<runid>/   0700, removed at teardown unless --keep
├── vault/  profile/  instance-root/  home/
<repo>/tomo-tmp/live-walks/<UTC>-<walk>/     results (gitignored via tomo-tmp/)
```

### Interface Specifications

#### Interface Documentation References

```yaml
interfaces:
  - name: "Walk definition"
    doc: scripts/live-walk/README.md (section "Walk files")
    relevance: HIGH
  - name: "Grader files"
    doc: evals/README.md (reused as is, plus the optional `turn:` key)
    relevance: HIGH
  - name: "live_walk.py subcommands"
    doc: the module docstring and --help (CLAUDE.md: docs live in the script)
    relevance: HIGH
```

#### Data Storage Changes

There is no database. The new on-disk data is:

- The golden folder and its `golden.json` manifest.
- Per-run temp roots.
- Results folders.

The formats are defined under Application Data Models.

#### Internal API Changes

`live_walk.py` is called as `python live_walk.py <subcommand> [args]`. The module docstrings of `live_walk.py` and `live_walk_*.py` are the authoritative reference; this table summarises them.

- It prints exactly one JSON object on stdout, always.
- Exit 0 means a usable result, including `{"ok": false, ...}` verdicts. This follows the "exit 0 for usable output" rule.
- Exit 2 means wrong arguments, a refused guard, a file-system error, an internal error, or a subcommand module that failed to load (which fails every subcommand, naming the module). stdout is then `{"ok": false, "error": "<reason>"}`; an internal error's reason starts with `internal error:`.
- stderr is never merged into stdout. Tracebacks and the installer's output go to stderr only.

| Subcommand | Input | Output (stdout JSON) |
|---|---|---|
| `snapshot` | `--source <vault> --dest <golden>` | `{ok, dest, manifest, files, bytes, excluded:[...], plugins:[...]}`. The manifest is written as `<dest>.json` |
| `prepare-vault` | `--golden --dest --port --seeds <json>` | `{ok, vault, key_ref, port, seeded:[...], seed_skipped:[...]}`. The minted key goes into `<root>/key` (0600), never to stdout; `key_ref` is that file's path |
| `install` | `--root --name --vault --port --key-file --review-block-from <vault-config> --login token\|fallback [--max-duration-s N]` | `{ok, name, instance_path, home, config_file, port, login}`. `--max-duration-s` is required with `fallback` |
| `probe` | `--port --key-file --owner-ports 23026,23027` | `{ok, ready, write_ok, owner_refused:{"<port>":bool}, owner_status:{"<port>":str}, error?}` |
| `vault-action` | `--port --key-file --action <json>` | `{ok, path, attempts, conflict_retries, ticked?, error?}` |
| `grade` | `--turns <dir> --graders <dir> [--vault <copy>]` | `{results:[{name, turn, passed, detail}], canary:bool}`. `--vault` is needed when the folder holds vault graders |
| `validate-set` | `--vault --period` | `{ok, set_json, set_md, schemas:[...], errors:[...]}` |
| `scan-secrets` | `--dir --key-file [--token-env NAME]` | `{clean, hits:[{file, kind}]}`. A hit names the file and the kind, never the value |
| `hash-state` | `--paths ...` | `{<path as given>: sha256-of-tree \| "missing"}`. An entry that cannot be read is hashed as an `unreadable` marker plus its path, so the call still answers and the hash differs |

`scan-secrets` kinds:

- `minted_key`: the exact key in `--key-file`.
- `kado_key`: any other `kado_<uuid>`.
- `hashi_token`: `hashi_<uuid>`, the shape Hashi mints its IDE bridge token in.
- `env_token`: the exact value of the variable `--token-env` names. The value is read from the environment, never taken as an argument. Skipped without `--token-env`.
- `env_token_fragment`: a token-shaped piece of that value that is not all of it.
- `claude_token`: any other `sk-ant-<kind>-<20+ chars>`.
- `forbidden_file`: a file named `.credentials.json`, `.mcp.json` or `data.json`.

The scan reads plain bytes only: a secret stored as UTF-16, base64 or `\u`-escaped JSON is not found. A folder it cannot list or a file it cannot read refuses with exit 2, and the runner must turn that into FAIL: a scan that cannot see everything must not pass.

#### Application Data Models

**Walk definition** (`scripts/live-walk/walks/<name>.json`). The example shows the shape only; the amend fields `kind`, `set_check`, `disallowed_tools` and `shared_graders` are in the v1.4 note at the top. The exact question patterns and Pass 2 steps of `review-weekly-cold` are copied from `periodic-review` (`SKILL.md`, `reference/pass2.md`) when the walk is written:

```json
{
  "name": "review-weekly-cold",
  "period": "2026-W36",
  "seed": [],
  "steps": [
    {"send": "/review 2026-W36"},
    {"expect_end_of_pass": "Edit the document in Obsidian"},
    {"vault": {"tick": {"path_from": "doc_path", "approve": true, "sections": "first-with-items", "items": 1}}},
    {"send": "/review 2026-W36"},
    {"expect": "Deliver", "answer": {"option": "^Deliver$"}}
  ],
  "end": "instruction set waits for Hashi|Next: review and apply the instruction set",
  "limits": {"max_turns": 8, "max_cost_usd": 6.0, "turn_timeout_s": 1500}
}
```

| Step kind | Fields | Meaning |
|---|---|---|
| `send` | `send: string` | Send text as the next turn (the first one starts the session) |
| `expect` + `answer.option` | `expect: regex on the question line`, `option: regex on an option label` | Match the question, then send the matching option's number |
| `expect` + `answer.free` | `free: string` | Match a question that has no options, then send the text |
| `expect_end_of_pass` | regex on the last line | The turn ends without a question, here the end of Pass 1. Continue with the next step |
| `vault` | one of `tick`, `replace`, `create` | A Kado write into `100 Inbox` only |

`end` is matched against every line of the last turn's result text. When the steps run out, that turn must hold it, whatever the last step kind.

`tick` fields:

- `path_from: "doc_path"` takes the path from the last `review-doc.py write` result in the trace. The runner resolves it and adds a concrete `path` before it calls `vault-action`, which only uses `path`.
- `approve` (optional) ticks the first column-0 `- [ ] Approved` line. Absent or `false` leaves that line as it is.
- `sections`: `"first-with-items"` (the first `## ` section holding a Tomo item) or a list of section headings, matched without their `%%…%%` ids.
- `items`: how many `%%tN%%` items to tick in each chosen section, at least 1. These are the first N items that are still unticked; `[x]` and `[X]` count as ticked.
- Nothing to tick, or `approve: true` with no Approved line, is `ok: false`.

Seed entry: `{"kind": "dailies", "from": "2026-09-01", "to": "2026-09-06"}`. Dates must lie inside `period`.

`period` is an ISO week `YYYY-Www`, a month `YYYY-MM` or a quarter `YYYY-Qn`.

`create` and `replace` fields:

- `create`: `{path, content}`.
- `replace`: `{path, find, with}`. `find` is literal text, not a regex, and must not be empty.
- `path` must lie strictly below `100 Inbox/`: not absolute, no `..`, `.` or empty segment, no backslash, no control character.
- A `tick` has no path in the file. The runner checks at run time that the path it takes from the trace lies below `100 Inbox/`, and `vault-action` checks it again in Python with the same rule (a test runs both).
- `create` never overwrites an existing note. `replace` replaces the first occurrence of `find` only; absent text is `ok: false`.
- `tick` and `replace` write with `expectedModified`. On a CONFLICT they re-read and re-apply, up to 3 writes in all.

Each step has exactly one kind. The first step is a `send`. Unknown fields are refused.

**Grader file**: the eval format (`type`, `target`, `match`, `pattern` / `tool` / `input_match` / `min` / `max` / `before` / `after`), plus an optional `turn: <n>` (a positive integer). `target: last_message` means the CLI's last assistant text event, the same as the plugin eval.

A grader with `turn: <n>` reads only `turn-<n>.jsonl`, and fails if that turn has no trace. A grader without `turn:` is graded across the whole walk:

- A regex grader sums its per-turn counts. `not_contains` passes only if every turn is clean, `contains` if any turn matches, and `count:N` applies to the walk total. `last_message` is each turn's own last assistant text.
- `tool_used` and `tool_order` read the turns joined in turn-number order.

**Vault grader**: a grader file in the same folder whose frontmatter is:

- `type: vault_exists | vault_absent | vault_matches`;
- `path`: vault-relative, for example `100 Inbox/2026-W36_review_instructions.json`;
- `pattern`: a Python `re.search` pattern without flags, for `vault_matches` only.

`grade --vault <copy>` reads them from the vault copy at the moment it runs, which is the end state, and appends them to `results` with `turn: null`, in file-name order. `vault_exists` passes when the path exists, `vault_absent` when it does not, and `vault_matches` when it is a regular file whose text matches `pattern`. A path whose symbolic link leads out of the vault fails every vault grader. The eval gate never sees them, because `grader_eval` skips a type it does not know.

Refused (exit 2): a vault grader without `--vault`, a `vault_*` type not in the list, a path that is absolute, has a `..` segment or leaves the vault, a `vault_matches` without a valid pattern.

**Run record** (`<results>/run.json`), the machine-readable twin of `report.md`:

```json
{"walk": "review-weekly-cold", "run_id": "…", "verdict": "PASS|FAIL|ABORTED", "abort_kind": null,
 "abort_reason": null, "abort_text": null, "failures": [], "started_at": "…", "duration_s": 144.0, "login": "token|fallback",
 "turns": [{"n": 1, "sent": "/review 2026-W36", "cost_usd": 0.13, "duration_s": 6, "pending_agents": 0}],
 "vault_actions": [{"step": 2, "action": "tick", "path": "…", "ok": true}],
 "session_cost_usd": 0.34, "graders": [{"name": "…", "turn": null, "passed": true, "detail": null}],
 "secrets": {"clean": true, "hits": [], "error": null},
 "versions": {"tomo": "…", "kado": "…", "hashi": "…", "claude": "…"},
 "owner_state": {"before": {}, "after": {}, "unchanged": true, "changed": []},
 "changed_vault_files": [], "transcripts": [], "kept": null, "teardown_errors": [], "results": "…"}
```

- `abort_text` is null or the text of a behaviour abort, verbatim (F4-AC4). It is the turn's whole result text for an unexpected question, a turn with no question and no end line, and a last turn without the end line. For "option matched N times" it is the last line only. `report.mjs` takes it from the dialogue's `abort.text`.
- `failures` lists every finding that made the verdict FAIL, for example `check failed: <name>`, `secret in results: <file> (<kind>)`, `owner state changed: <paths>` and `teardown failed: <step>: <message>`.
- `teardown_errors` lists the teardown steps that failed, each as `{"step", "message"}`. `step` is one of `container`, `obsidian`, `credentials` and `folders`; `environment.mjs` exports them as `TEARDOWN_STEPS`.
- `owner_state.after` is null and `owner_state.error` is set when the second hash failed.
- `secrets` is null until the scan has run; `secrets.error` is set when the scan could not see everything.

**Golden manifest** (`~/.tomo/live-walk/golden.json`): `{source, created_at, files, bytes, plugins, excluded, key_placeholder: true, hashi_neutralised: true}`.

#### Integration Points

```yaml
- from: walk.mjs (container.mjs)
  to: Tomo container
  protocol: docker exec … claude -p
  data_flow: "Turn text in; stream-json out to <results>/turns/turn-<n>.jsonl"
- from: live_walk.py
  to: run Kado
  protocol: MCP over HTTP via kado_client (base_url=http://localhost:<port>/mcp, token from key file)
  data_flow: "probe, tick/replace/create in 100 Inbox"
- from: Tomo container
  to: run Kado
  protocol: MCP over host.docker.internal:<port>
  data_flow: "Tomo's own reads and writes"
- from: walk.mjs (login.mjs)
  to: 1Password
  protocol: op read
  data_flow: "Token into the driver's env only"
```

### Implementation Examples

#### Example: question matching and answer (dialogue.mjs)

**Why this example**: matching decides between PASS, behaviour abort and wrong answers. It is the heart of F4-AC2 to F4-AC5.

```javascript
// Turn result text = `.result` of the last `result` event of the turn.
// The question line is its last non-empty line.
// Options look like "1 Continue · 2 Start over · 3 Discard · 4 Abort".
const OPTION = /(\d+)\s+([^·]+?)\s*(?=·|$)/g;
function answerFor(step, resultText) {
  const line = resultText.trim().split('\n').at(-1);
  if (!new RegExp(step.expect).test(resultText)) return { abort: 'behaviour', reason: 'unexpected question', text: resultText };
  if (step.answer.free !== undefined) return { send: step.answer.free };
  const options = [...line.matchAll(OPTION)].map(m => ({ n: m[1], label: m[2].trim() }));
  const hit = options.filter(o => new RegExp(step.answer.option).test(o.label));
  if (hit.length !== 1) return { abort: 'behaviour', reason: `option matched ${hit.length} times`, text: line };
  return { send: hit[0].n };
}
```

Traced with the spike's turn 1 text, `…\n\n1 Continue · 2 Start over · 3 Discard · 4 Abort`:

- The step was `{expect: "open review", answer: {option: "^Discard$"}}`.
- `options` comes out as `[{1,Continue},{2,Start over},{3,Discard},{4,Abort}]`.
- Exactly one option matches, so the walk sends `"3"`.
- If a later skill version reorders the list to `1 Discard · 2 Continue …`, the walk sends `"1"`. That is F4-AC2.

#### Example: turn end and abort classification

```javascript
// After the docker exec process exits (or the turn timer fires):
const results = events.filter(e => e.type === 'result');
const last = results.at(-1);
if (timedOut) return abort('harness', `turn ${n} exceeded ${limits.turn_timeout_s}s`);   // container.mjs kills the run container
if (!last) return abort('harness', 'no result event (process died)');
if (last.is_error || last.api_error_status) return abort('model', last.api_error_status ?? last.subtype);
const started = events.filter(e => e.subtype === 'task_started' && e.task_type === 'local_agent').map(e => e.task_id);
const done = new Set(events.filter(e => e.subtype === 'task_notification').map(e => e.task_id));
if (started.some(id => !done.has(id)) || last.subagent_stats?.started_in_background > 0)
  return abort('harness', 'agent still pending at turn end');                              // F5-AC5
turnCost = sum(last.model_usage_since_last_result[*].costUSD);                             // per turn
sessionCost = last.total_cost_usd;                                                         // cumulative across --resume
```

Traced with the spike's turn 2:

- Two `local_agent` `task_started` events, `a5ea…` and `a710…`, and both have a `task_notification`. So no agent is pending.
- `total_cost_usd` is 0.3415, the session cost.
- `model_usage_since_last_result` sums to 0.2141, the cost of turn 2.
- Turn 1's 0.1275 plus turn 2's 0.2141 is 0.3416. That confirms `total_cost_usd` is cumulative.

#### Example: the approval tick (live_walk.py vault-action)

```python
# Lines as review_doc_parse accepts them (column 0, no leading space):
#   "- [ ] Approved"                       -> "- [x] Approved"
#   "- [ ] <section text> %%s3%%"          -> "- [x] ... %%s3%%"   (first section that has items)
#   "- [ ] <item text> %%t17%%" under s3   -> "- [x] ... %%t17%%"  (first `items` items in that section)
note = client.read_note(path)                       # content, modified
new = tick(note["content"], approve=True, sections="first-with-items", items=1)
for attempt in range(3):
    try:
        client.write_note(path, new, expected_modified=note["modified"]); break
    except KadoToolError as e:
        if not is_conflict(e): raise
        note = client.read_note(path); new = tick(note["content"], ...)   # F4-AC7: re-read, re-apply
```

#### Test Examples as Interface Documentation

```javascript
// tests/live_walk/dialogue.test.mjs
test('an unexpected question aborts as behaviour with the full text', async () => {
  const text = 'Before I start…\n1 Continue · 2 Start over · 3 Discard · 4 Abort';
  const run = await play(walk([{ send: '/review 2026-W36' }, { expect: '^Review document written', answer: { free: 'x' } }]), fakeContainer([turn(text)]));
  assert.equal(run.abort.kind, 'behaviour');
  assert.match(run.abort.reason, /unexpected question/); assert.equal(run.abort.text, text); // run.json: abort_text
});
```

## Runtime View

### Primary Flow

#### Primary Flow: `walk.mjs run review-weekly-cold`

1. **Preconditions** (exit 2 on failure, before anything is created):
   - The host checks, first of all, with docs-shots' `resolveHost` and `hostFailure`: macOS, Node 22 or newer, and the Obsidian binary (`OBSIDIAN_BIN` when set, made absolute against the current folder before the check, else `/Applications/Obsidian.app/Contents/MacOS/Obsidian`). They run before any process starts: no git, docker, login, owner-state hash or results folder. On a failure the command exits 2 with `live walk cannot run here; missing: <items>.`. The items are joined by `; `: `a macOS host (this is <platform>)`, `Obsidian at <bin> (set OBSIDIAN_BIN for another path)`, `Node 22 or newer (this is <version|unknown>)`. Live walks set no minimum Obsidian version. The resolved binary goes to the environment as `obsidianBin`.
   - Docker is checked by the image check: a docker that cannot start, or a `docker image inspect` that exits non-zero, exits 2. The latter says `docker image inspect miyo-tomo:latest failed (exit <code>): the image is missing or Docker is not running`, and never quotes docker's stderr.
   - The image exists with the labels `tomo.voice_enabled` and `tomo.has_socat`.
   - `git check-ignore tomo-tmp/live-walks/x` passes.
   - No `PYTEST_CURRENT_TEST`, `NODE_TEST_CONTEXT` or `CI` is set. This is checked inside the real dependency factory.
   - The golden folder and its manifest exist, and the walk definition validates.
2. **Login.** `login.mjs` reads `~/.tomo/live-walk/claude-token.ref` and runs `op read`; the token lives only in the driver's env. If the reference is missing, the fallback (F3-AC3) applies. The login is unlocked once for all `--runs`. Steps 3 to 10 repeat for each run.
3. **Owner state.** After the login, for each run: `hash-state` hashes the registry (`TOMO_REGISTRY_FILE` when set), `tomo-instance/`, `tomo-home/` and the test vault named as `source` in `golden.json`. If it fails, the command exits 2 before a results folder exists. These are excluded from the hashes, because the owner's running Obsidian or session writes them:

   - the `.smart-env` folder;
   - the Kado logs (`logs/`);
   - `.obsidian/workspace*.json`;
   - `tomo-home/.claude/{projects,todos,statsig,shell-snapshots}`.

   The exclusion list is fixed in `live_walk.py` and covered by a test.
4. **Environment** (`environment.mjs`):
   1. Create the temp root `realpath($TMPDIR)/tomo-live-walk-<runid>` (0700) and register it with the emergency cleanup. The guard checks it at registration.
   2. `prepare-vault`: copy the golden folder, write the seeds, mint a key into Kado's `apiKeys[0].id`, and set the port to `freePort()`, excluding 23026, 23027 and 23030. `server.host` stays `127.0.0.1`.
   3. `withObsidian` starts Obsidian on the copy, with `bin` set to the `obsidianBin` option of `withRunEnvironment` (required, an absolute path, from step 1) and no minimum version.
   4. `probe`: wait until Kado answers on the port, one test write in `100 Inbox` succeeds and is removed again, and the owner's ports refuse the minted key.
   5. `install`: refuses first if the name `live-walk-<runid>` is already in the owner's registry (only read). Then `install-tomo.sh --non-interactive`, with these settings:
      - Instance location: `--instance-location <root>/instance-root`.
      - Instance name: `--instance-name live-walk-<runid>`.
      - Home: `--home-dir <root>/home`.
      - Config file: `--config-file <root>/instance-root/live-walk-<runid>/tomo-install.json`.
      - `TOMO_REGISTRY_FILE=<root>/registry.json`.
      - `--kado-host host.docker.internal` and `--kado-port <run port>` only. The key is not passed to the installer, because a command-line argument shows in the process list.
      - `--profile`: the profile the source `vault-config.yaml` names, default `miyo`.

      The installer's environment is only `PATH`, `HOME`, `TMPDIR`, `LANG`, `LC_*` and `TOMO_REGISTRY_FILE`, so the owner's git, XDG, Claude or Anthropic settings never reach it. In token mode it runs with an empty scratch `HOME`, so it finds no Claude login to copy. It runs in its own process group, killed whole after 300 s.

      Then `install` writes `Authorization: Bearer <key>` into the instance's `.mcp.json` itself (0600). It copies the review setup from `tomo-instance/config/vault-config.yaml` (read only): each key path of `REVIEW_SETUP_KEYS` (`review`, `naming.calendar_patterns`, `concepts.calendar`, `concepts.inbox`, `templates.mapping`, `templates.base_path`, `trackers`) that the source has replaces the installer's value at that path whole. A path the source lacks keeps the installer's value, and no other key is copied. The `review:` block alone is not enough: `review_config.setup_present` needs both `naming.calendar_patterns.<granularity>` and `review.<granularity>`, and the other paths say where review notes, templates and trackers are. The flag keeps the name `--review-block-from`, but reads this whole review setup.

      With the token: delete `home/.claude/.credentials.json` and make `home/.claude.json` exactly `{"hasCompletedOnboarding": true}`. With the fallback: the copied login's `claudeAiOauth.expiresAt` must lie more than `--max-duration-s` ahead, or the copy is removed and the install refused. On any failure after the installer starts, `.credentials.json` and `.claude.json` are removed from the home, in both modes.
   6. Guard (F8-AC4): the instance's `.mcp.json` servers are exactly `kado`, at `http://host.docker.internal:<run port>/mcp`. `install` checks this before it returns.
5. **Container** (`container.mjs`): `docker run -d --rm` with the driver's own argument list (ADR-2), `--name tomo-live-walk-<runid>` and the label `tomo.live-walk=<runid>`, running `sleep infinity`.
6. **Dialogue** (`dialogue.mjs`): for each step, run the turn with `docker exec -e CLAUDE_CODE_OAUTH_TOKEN -w <instance> <ctr> claude -p <text> (--session-id <uuid> | --resume <uuid>) --output-format stream-json --verbose --dangerously-skip-permissions`. Store each turn under `<results>/turns/turn-<n>.jsonl`. Then classify the turn, check the limits, and match or perform the step.
7. **Grade.** Only a run that finished without an abort is graded. `grade --vault <copy>` runs the walk's graders over the turn files and the vault graders over the copy, and `validate-set` checks the delivered set.
8. **Report.** `report.mjs` writes `report.md` and `run.json`, and copies the session transcripts from `home/.claude/projects/**`. `scan-secrets` then checks the results folder for the minted key, the token and pieces of it, Kado and Hashi token shapes, Claude token shapes and forbidden files (see the kinds above). A hit turns the verdict into FAIL, with the file named. A scan that exits 2 (a file or folder it could not read) also turns the verdict into FAIL. The scan also runs when something inside the environment throws, before teardown, over whatever is already in the results; the original error still ends the run. After teardown and the second hash, `report.md` and `run.json` are written once more with the owner state and teardown notes; these final writes are metadata only and are not re-scanned.
9. **Teardown** (in `finally`):
   - `docker stop` by label.
   - Obsidian quits.
   - `home/.claude/.credentials.json` is removed in every case.
   - The temp root is removed unless `--keep` is set.

   A failed step is recorded as `{step, message}` and the remaining steps still run. When the environment rejects, with the run's own error or with a host error (exit 2), it sets the same list on the error as `error.teardownErrors`, without wrapping the error, so `walk.mjs` sees teardown failures on every path. A thrown primitive, or a frozen or sealed error, cannot carry the list: the rejection is then a new `Error` with the same text, the original as `cause`, its `exitCode` kept. A teardown step that throws a primitive is recorded with that value's text.
10. **Owner state again.** `hash-state` runs a second time. A difference turns the verdict into FAIL (F2-AC5).
11. **Exit.** The driver exits with the verdict.

```mermaid
sequenceDiagram
    actor Owner
    participant W as walk.mjs
    participant P as live_walk.py
    participant O as Obsidian+Kado
    participant C as Container
    Owner->>W: run review-weekly-cold
    W->>W: op read token (once for all runs)
    W->>P: hash-state (before)
    W->>P: prepare-vault (copy, seeds, key, port)
    W->>O: withObsidian(copy)
    W->>P: probe (ready, write, owner refuses)
    W->>P: install (isolated)
    W->>C: docker run -d … sleep infinity
    loop steps
        W->>C: docker exec claude -p … (turn n)
        C->>O: MCP via host.docker.internal
        C-->>W: stream-json (turn-n.jsonl)
        W->>P: vault-action (tick) when the step says so
    end
    W->>P: grade, validate-set, scan-secrets
    W->>C: docker stop (label)
    W->>O: quit
    W->>P: hash-state (after)
    W-->>Owner: verdict line, exit code
```

### Error Handling

| Error | Detected by | Verdict | Cleanup |
|---|---|---|---|
| Wrong arguments, invalid walk, host unfit (not macOS; Node missing or older than 22; Obsidian missing, Obsidian being `OBSIDIAN_BIN` when set), image missing or wrong labels, Docker not running, results area not ignored, test or CI context | `walk.mjs`, `definition.mjs`, deps factory | exit 2, no run | nothing was created |
| Golden folder missing | `walk.mjs` | exit 2 with "run snapshot first" | none |
| Owner state cannot be hashed before the run | `walk.mjs` | exit 2 | nothing was created |
| Token unlock fails or is cancelled, fallback not allowed | `login.mjs` | ABORTED(harness) | none; one results folder with an ABORTED(harness) report, owner state not checked |
| Kado not ready, test write refused, owner port accepts the key | `probe` | ABORTED(harness) | full teardown |
| Install fails or times out (300 s), name already registered, fallback login expires too soon, `.mcp.json` guard | `install` | ABORTED(harness) | `.credentials.json` and `.claude.json` removed by `install`; full teardown |
| Turn timeout, no `result` event | `container.mjs`, `dialogue.mjs` | ABORTED(harness) | `docker kill <run container>` (the image has no procps), then teardown |
| Agent pending at turn end | `dialogue.mjs` | ABORTED(harness) | teardown |
| `is_error` or `api_error_status` | `dialogue.mjs` | ABORTED(model) | teardown |
| Unexpected question, no question and no end line, option matched ≠ 1 time, steps used up and the last turn holds no end line, tick finds no `doc_path` in the trace | `dialogue.mjs` | ABORTED(behaviour) | teardown |
| Limit reached (turns before each turn; cost `>=` before each turn and after the last) | `dialogue.mjs` | ABORTED(behaviour), naming the limit | teardown |
| Vault action: CONFLICT ×3, `ok: false` (including nothing to tick), path outside inbox at runtime | `live_walk.py` | ABORTED(harness) | teardown |
| A grader fails, the set is invalid | `grade`, `validate-set` | FAIL | teardown |
| Secret found in results | `scan-secrets` | FAIL | teardown; results kept for the owner to inspect and delete |
| Secret scan cannot read a file or folder (exit 2) | `scan-secrets` | FAIL | teardown; results kept |
| Owner state changed, or cannot be hashed after the run | `walk.mjs` | FAIL, with paths or the error | none possible; report names what changed |
| Unexpected error inside the run | `walk.mjs` | ABORTED(harness), "run error"; FAIL when the teardown failed to remove the credentials or stop the container | teardown |
| A teardown step fails | `environment.mjs` | FAIL for credentials removal or container stop, on every path: `teardown failed: <step>: <message>` in `failures` and `✗ teardown: <step>: <message>` in the report; a failed Obsidian quit or folder removal is only listed as `teardown: <step>: <message>` | the remaining steps still run; after a host error the exit stays 2, and stderr and `report.md` name the teardown failure |
| Ctrl-C or SIGTERM | emergency cleanup | no verdict (interrupted) | Obsidian killed; registered dirs removed; `docker stop` by label |

A secret hit, a scan exit 2, a changed or unhashed owner state, or a failed credentials removal or container stop gives FAIL even when the run aborted.

### Complex Logic

The guard for removing a folder, F8-AC1:

```
allowed(path):
  real = realpath(path)                      # resolves symlinks; a missing path is not removable
  root = realpath(tmpdir) + "/tomo-live-walk-" + runid
  return real == root or (dirname(real) == root and basename(real) in {"vault","profile","instance-root","home"})
```

The check runs when the folder is registered. The emergency handler only removes folders that are already registered.

Traced examples:

| Path | Result | Reason |
|---|---|---|
| `$HOME` | refused | not under the root |
| `<root>/vault/../..` | refused | its realpath is the temp dir |
| a symbolic link `<root>/vault` pointing at the golden folder | refused | its realpath lies outside the root |
| `<root>/home` | allowed | a listed child |

## Deployment View

### Single Application Deployment

- **Environment:** the owner's Mac, run from a host terminal. Nothing is deployed and nothing is installed beyond the repo itself.
- **Configuration:** `OBSIDIAN_BIN` and `LIVE_WALK_PYTHON` are optional overrides, as in docs-shots. Everything else is fixed:
  - the golden folder and the token reference under `~/.tomo/live-walk/`;
  - the results under `tomo-tmp/live-walks/`.
- **Dependencies:**
  - Docker running.
  - `miyo-tomo:latest` built by a normal `begin-tomo.sh` launch.
  - The 1Password CLI, for the token path.
- **Performance:**
  - A light walk like W36 takes under 5 minutes, of which Obsidian start-up is about 30 s.
  - Cost is reported only.

## Cross-Cutting Concepts

### Pattern Documentation

```yaml
- pattern: docs-shots host harness (scripts/docs-shots/)
  relevance: HIGH
  why: "Process lifecycle, guards, emergency cleanup, exit codes, deps injection for tests"
- pattern: eval graders (evals/README.md, grader_eval.py)
  relevance: HIGH
  why: "Single grader semantics for evals and walks"
- pattern: "Scripts exit 0 for usable output; never merge stderr into JSON" (project memory)
  relevance: MEDIUM
  why: "live_walk.py's contract with walk.mjs"
```

### User Interface & UX

The terminal output follows docs-shots:

```text
[live-walk] review-weekly-cold run 20261215T160012Z-a1b2c3
turn 1  /review 2026-W36  46.0 s  $0.2100
turn 2  /review 2026-W36  38.0 s  $0.3300
turn 3  1  12.0 s  $0.0400
vault tick 100 Inbox/2026-W36 Review.md  ok
✓ pass2-read-before-step-6
✓ subagent-canary
✓ set-valid
no secret in results
owner state unchanged
changed vault files: 2
versions: tomo … kado … hashi … claude …
PASS review-weekly-cold  3 turns  $0.5800  2.4 min
Results: <repo>/tomo-tmp/live-walks/20261215T160012Z-review-weekly-cold
```

Costs have 4 decimals and seconds 1 decimal; a turn line shows the text sent (an option number, not its label); vault actions are listed after the turns. `Results:` prints the absolute path.

An abort adds `abort: <reason>` after the checks. When the abort has a text (`abort_text`), `report.md` follows that line with `abort text:` and the text verbatim, each line indented by four spaces, so no line of it can read as a verdict. The terminal prints only `abort text: in report.md` there.

### System-Wide Patterns

- **Security.** The run's own key is minted per run, and the golden folder holds no working secrets. The token is passed by name only. Credentials are removed in `finally`. The secret scan runs before results are final. Guards are checked at registration.
- **Error handling.** Every stop writes `report.md` and `run.json` up to that point. Abort kinds tell harness, model and behaviour apart.
- **Logging.** Only `report.md`, `run.json` and the stored traces. Nothing leaves the machine except the model calls the run is for.

## Architecture Decisions

- [x] **ADR-1 Split: a Node orchestrator and one Python helper.**
  - Choice: `scripts/live-walk/walk.mjs` with `lib/*.mjs` owns the processes, turns, limits and report. `scripts/lib/live_walk.py` owns snapshot, vault preparation, install, probes, vault actions, grading, set validation, the secret scan and state hashing. The docs-shots `session.mjs` gains guard options (prefix, vault name, removable children, `resolveLinks`) instead of being copied. The live-walk values live in one shared, exported options object with `resolveLinks: true`, so no caller can drop the link check.
  - Rationale: the same split as docs-shots and `docs_demo.py`. Each existing implementation stays single: the Kado client, the review grammar, the schemas, the grader evaluator and the deletion guard.
  - Trade-offs: two languages and a JSON process boundary. Mitigation: one Node module (`python.mjs`) owns that boundary, and its contract is tested.
  - User confirmed: Yes, 2026-12-15.

- [x] **ADR-2 Container arguments: the driver's own list, with a parity test.**
  - Choice: `container.mjs` builds its own `docker run` arguments. A test parses the `docker run` block of `begin-tomo.sh.template`. It asserts that the walk's list has the same required parts: `--add-host host.docker.internal:host-gateway`, `-w`, `TZ`, the `TOMO_INSTANCE_DIR`, `TOMO_INSTANCE_NAME` and `TOMO_VERSION` env, `CLAUDE_CODE_DISABLE_TERMINAL_TITLE=1`, the same-path instance mount, the home mount and the label `tomo.live-walk=<runid>`. It also asserts the list has no `-p`, no `-it` and no `build`.
  - Rationale: the launcher, including the live `tomo-privat` launcher, stays unchanged. The walk never triggers the launcher's interactive prompt, its notify bridge or its image rebuild.
  - Trade-offs: two argument lists. Drift is caught by the parity test, not prevented by construction.
  - User confirmed: Yes, 2026-12-15.

- [x] **ADR-3 Graders: share the Python evaluator.**
  - Choice: `tests/grader_patterns.py` moves to `scripts/lib/grader_eval.py`. Its dependency on `eval_kit` is replaced by a repo-root lookup. `tests/grader_patterns.py` re-exports it, so the four importing test files stay unchanged. `live_walk.py grade` uses the same functions and adds only `turn:` scoping and the subagent canary.
  - Rationale: one grader semantics for evals and walks, already checked against the CLI bundle (spec 043).
  - Trade-offs: a test helper becomes production code under `scripts/lib`, with its tests.
  - User confirmed: Yes, 2026-12-15.

- [x] **ADR-4 Locations.**
  - Choice:
    - Golden folder: `~/.tomo/live-walk/golden/` (0700), with `golden.json`.
    - Token reference: `~/.tomo/live-walk/claude-token.ref`. It holds only the `op://` reference.
    - Per-run temp root: `realpath($TMPDIR)/tomo-live-walk-<runid>/`.
    - Results: `tomo-tmp/live-walks/<UTC>-<walk>/`, which is already gitignored.
    - Walks and graders: `scripts/live-walk/walks/`.
  - Rationale: secrets and the vault snapshot stay outside the repo tree, out of reach of `git clean` and of indexers. The results follow the eval precedent (`tomo-tmp/evals/`).
  - Trade-offs: state lives in two places outside the repo. `walk.mjs` prints both paths.
  - User confirmed: Yes, 2026-12-15.

Further decisions taken before this SDD and logged in the spec README:

- the login comes from 1Password;
- old review documents are dropped from the golden folder;
- the constitution reading for results;
- the first period, 2026-W36.

## Quality Requirements

- **Safety:** zero changes to the owner's state on every run, proven by `hash-state` before and after. Every guard has a test that turns red when the guard is removed.
- **Reliability:** three consecutive `review-weekly-cold` runs on an unchanged tree end PASS.
- **Cost of the harness itself:** the unit tests need no model, no Obsidian and no Docker, and run in under 30 s within the normal suite.
- **Operability:** a light walk takes under 5 minutes wall clock. The owner's attention is the start (one Touch ID unlock) and reading the report.
- **Fidelity:** `grade` and the plugin eval agree on the recorded fixtures, enforced through the shared evaluator (ADR-3).

## Acceptance Criteria

Each PRD criterion maps to exactly one owning component (the responsibility matrix):

| PRD criteria | Owner | System-level check |
|---|---|---|
| F1-AC1 to AC7 | `live_walk.py snapshot` | Fixture vault snapshot test: plugin allowlist, exclusion list, no review documents, key placeholder, `HASHI_DATA`, gap kept, 0700; the source vault's hash is unchanged |
| F2-AC1, F2-AC2 | `live_walk.py prepare-vault`, `probe` | Port excludes 23026, 23027 and 23030; host `127.0.0.1`; the minted key is in `apiKeys[0].id`; the owner ports refuse it, and a refused connection is a pass |
| F2-AC3 | `live_walk.py install` | The argv holds the isolated flags and a temp `TOMO_REGISTRY_FILE`, and no key; the name is unique and not in the owner's registry; the review setup (`REVIEW_SETUP_KEYS`) and profile are copied |
| F2-AC4 | `container.mjs` | Parity test (ADR-2); no `build`; the spawned host processes are only obsidian and docker (fake spawn records) |
| F2-AC5 | `walk.mjs` + `hash-state` | Before and after hashes compared on every run; a difference means FAIL |
| F2-AC6, F11 | `environment.mjs` | Teardown by label and by registered dirs only; `--keep` keeps vault, instance and home |
| F2-AC7 | `environment.mjs` | Never addresses `tomo-privat`: the container filter is the exact run label; no path under `/Volumes/Moon/Apps/tomo` |
| F3-AC1 to AC4 | `login.mjs` | The token travels as `-e NAME` with no value in argv; `.credentials.json` is absent at container start and after teardown; the fallback checks expiry against `max_turns × turn_timeout_s` |
| F4-AC1, AC8 | `definition.mjs` | Static validation: step kinds, answers need an `expect`, inbox-only vault paths, `tick.items ≥ 1`, seeds inside `period` |
| F4-AC2 to AC5 | `dialogue.mjs` | Matching examples above: option by label, free text, unexpected question, no question |
| F4-AC6, AC7 | `live_walk.py vault-action` | The tick yields text `review_doc_parse` reads as approved with at least one landing item; CONFLICT is re-read and retried |
| F4-AC9 | `live_walk.py prepare-vault` | Seeds are written to the copy before Obsidian starts; the golden folder's hash is unchanged |
| F5-AC1 to AC6 | `dialogue.mjs`, `container.mjs` (kill) | The abort-classification example; a timeout kills the run container; partial reports are written |
| F6-AC1 to AC3 | `grader_eval.py` + `live_walk.py grade` | Shared evaluator; `turn:` scoping; the canary fails on a trace with no subagent event |
| F6-AC4, AC5 | `live_walk.py validate-set` / vault graders | Both schemas plus Hashi's vendored copy when present; read from the copy at the end |
| F7-AC1, AC2, AC3, AC5 | `report.mjs`, `walk.mjs` | Verdict line first; per-grader lines; per-turn and session cost; new folder per run; exit codes |
| F7-AC4 | `live_walk.py scan-secrets` | Planted key, token or OAuth shapes make the run FAIL; credential and settings files are never copied |
| F8-AC1 | docs-shots `session.mjs` (parametrised) | RED proofs: `$HOME`, the repo, the golden folder, a symlink escape |
| F8-AC2 | `walk.mjs` deps factory | Refuses under `PYTEST_CURRENT_TEST`, `NODE_TEST_CONTEXT` or `CI` |
| F8-AC3 | `walk.mjs` precondition | `git check-ignore` fails, so exit 2 |
| F8-AC4 | `environment.mjs` guard | `.mcp.json` port ≠ run port, so ABORTED before turn 1 |
| F9-AC1 to AC3 | `walks/review-weekly-cold.json` + graders | The walk file and its five graders plus the canary; cost lines without a grader |
| F10-AC1, AC2 | `tests/live_walk/*.test.mjs`, `tests/test_live_walk_*.py` | Fakes only; each guard and secret check has a removal test that goes red |
| F12-AC1 | `walk.mjs` | `--runs N` (1–20, capped for cost): fresh environments, one login, and a summary line when N > 1 |

## Risks and Technical Debt

### Known Technical Issues

- `total_cost_usd` is cumulative across `--resume`, as the spike showed. Per-turn cost must come from `model_usage_since_last_result`.
- The CLI's `last_message` is the last assistant text event, not the `result` text. The spike graded `9-no-leak` against `result`, which was wrong; the walk graders use the CLI meaning.
- Kado logs a failed port bind and still loads. Readiness must be an HTTP probe.

### Technical Debt

- There are two `docker run` argument lists, kept in step by a parity test (ADR-2).
- `grader_eval.py` keeps the known engine differences listed in its docstring (JS against Python `re`).

### Implementation Gotchas

- `/var/folders` is a symlink. Use `realpath` for every temp path that Docker mounts or a guard compares.
- The temp base must be the same in both languages. Python's `live_walk_common.tmp_base()` mirrors Node's `realpathSync(os.tmpdir())`: the first non-empty of `TMPDIR`, `TMP`, `TEMP`, else `/tmp`, symbolic links resolved. It must match `realTmpBase` in `session.mjs`. Python's `tempfile.gettempdir()` is not used, because it orders `TEMP` before `TMP` and falls back to the current folder.
- `install-tomo.sh` copies the host's `.credentials.json` and `.claude.json` auth fields into `--home-dir`. In token mode `install` runs it with an empty scratch `HOME`, so there is nothing to copy, and still removes both files afterwards.
- `install-tomo.sh` takes the Kado key only as an argument, which every process can see. `install` leaves the key out and writes the `Authorization` header into `.mcp.json` itself.
- The entrypoint exits 1 on more than one `~/.claude/ide/*.lock`. The walk home gets none, and the IDE bridge stays off.
- The Hashi bridge default port is 23027 and the test vault's Hashi uses 23030. `HASHI_DATA` turns the bridge off.
- The test vault's `workspace.json` has `100 Inbox/2026-Q1 Review.md` open. The snapshot leaves out `.obsidian/workspace*.json`, so Obsidian opens a fresh layout.
- Inside a kept plugin folder the snapshot copies only `main.js`, `manifest.json`, `styles.css` and `data.json`, no sub-folder. After the copy it searches every copied file for the source's Kado keys and Hashi bridge token; a hit refuses the snapshot and nothing is kept.
- `docker exec` returning on a timeout does not stop `claude` inside the container. The image has no procps, so `container.mjs` runs `docker kill <run container>`; a failed kill is named in the abort reason.
- The emergency handler removes registered folders without checking them again. Check at registration.

## Glossary

### Domain Terms

| Term | Definition | Context |
|------|------------|---------|
| Walk | One scripted, unattended run of a Tomo workflow against a throwaway vault | A walk file in `scripts/live-walk/walks/` |
| Golden copy | The slim, secret-free snapshot of the test vault that every walk copies | `~/.tomo/live-walk/golden/` |
| Owner state | The registry, `tomo-instance`, `tomo-home` and the test vault, which a walk must never change | Hashed before and after each run |
| Abort kind | harness, model or behaviour: why a run stopped before its end | The verdict line |

### Technical Terms

| Term | Definition | Context |
|------|------------|---------|
| Turn | One `claude -p` process: one message in, the events until Tomo waits | `turns/turn-<n>.jsonl` |
| Canary grader | A grader asserting that the trace contains a subagent event at all | Guards `not_contains` graders from passing hollowly |
| Minted key | A Kado key written into the run copy's `data.json` for this run only | `apiKeys[0].id` |

### API/Interface Terms

| Term | Definition | Context |
|------|------------|---------|
| `result` event | The stream-json line ending a `-p` exchange, with cost and error fields | The last one per turn is authoritative |
| `model_usage_since_last_result` | Per-model cost since the previous `result`, which is the turn's own cost | Per-turn cost line |
