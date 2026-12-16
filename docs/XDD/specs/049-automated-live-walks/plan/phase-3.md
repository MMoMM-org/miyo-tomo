---
title: "Phase 3: Node orchestrator"
status: in_progress
version: "1.0"
phase: 3
---

# Phase 3: Node orchestrator

## Phase Context

**GATE**: Read all referenced files before starting this phase.

**Specification References**:
- `[ref: SDD/Building Block View/Components]`: `walk.mjs`, `environment.mjs`, `container.mjs`, `login.mjs`, `dialogue.mjs`, `report.mjs`, `python.mjs`
- `[ref: SDD/Runtime View]`: Primary Flow, Error Handling
- `[ref: SDD/Implementation Examples]`: question matching, turn end and abort classification
- `[ref: SDD/Cross-Cutting Concepts/User Interface & UX]`: terminal output
- `[ref: SDD/ADR-2]`

**Key Decisions**:
- ADR-2: `container.mjs` owns its own docker argument list and never calls or changes the launcher. A parity test reads `scripts/lib/begin-tomo.sh.template`.
- Every external process (`docker`, `op`, `python`, Obsidian) is spawned through an injected `deps` object, as docs-shots does. The real factory refuses under `PYTEST_CURRENT_TEST`, `NODE_TEST_CONTEXT` or `CI`.
- The token is passed to `docker exec` as `-e CLAUDE_CODE_OAUTH_TOKEN` (by name), never with its value in argv.

**Dependencies**:
- Phase 1: T1.2 (guard) and T1.3 (definition).
- Phase 2: all subcommands.
- T3.1 comes first. T3.2, T3.3 and T3.4 can run in parallel after it, and T3.5 comes before T3.6.

---

## Tasks

This phase delivers the runnable command: preparing the environment, the turn loop, limits, abort kinds, the report and the exit codes. All of it is tested with fake processes.

- [x] **T3.1 Python boundary and deps factory** `[activity: backend-api]`

  1. **Prime:** `scripts/docs-shots/shoot.mjs:105-106` (deps merge) and `tests/docs_shots/fakes.mjs`. `[ref: SDD/Interface Specifications/Internal API Changes]` `[ref: PRD/F8-AC2]`
  2. **Test:**
     - `python.mjs` runs `scripts/lib/live_walk.py` with the repo's `venv/bin/python` (it has jsonschema and PyYAML), unless `LIVE_WALK_PYTHON` overrides it. It parses exactly one JSON object from stdout and keeps stderr separate.
     - Exit 2 becomes a typed refusal, and a non-JSON stdout becomes a harness error.
     - Each call has a subprocess timeout; `probe`'s is about 180 s, above its documented worst case of about 135 s (`live_walk_kado.py`).
     - A cross-check test runs `live_walk_common.tmp_base()` and asserts it equals `realTmpBase()` from `session.mjs` under the same `TMPDIR`, `TMP` and `TEMP`.
     - The real deps factory throws when `PYTEST_CURRENT_TEST`, `NODE_TEST_CONTEXT` or `CI` is set (RED proof: remove the check and the test fails).
  3. **Implement:** `scripts/live-walk/lib/python.mjs` and the `realDeps()` / `testDeps()` split in `scripts/live-walk/lib/deps.mjs`.
  4. **Validate:** node tests and the version header.
  5. **Success:** a real run is refused in tests and CI `[ref: PRD/F8-AC2]` `[ref: PRD/F10-AC2]`.

- [x] **T3.2 `container.mjs` and the parity test** `[activity: platform]` `[parallel: true]`

  1. **Prime:** `scripts/lib/begin-tomo.sh.template` (the `docker run` block, around lines 560-650), `docker/entrypoint.sh`, and `docker/Dockerfile:91`. `[ref: SDD/ADR-2]` `[ref: SDD/Risks and Technical Debt/Implementation Gotchas]`
  2. **Test:**
     - The parity test parses the template's `docker run` block. The walk list has to contain `--add-host host.docker.internal:host-gateway`, `-w <instance>`, the `TZ`, `TOMO_INSTANCE_DIR`, `TOMO_INSTANCE_NAME` and `TOMO_VERSION` env, `CLAUDE_CODE_DISABLE_TERMINAL_TITLE=1`, the same-path instance mount, the home mount and the label `tomo.live-walk=<runid>`. It must contain no `-p`, no `-it` and no `build`.
     - The image check exits 2 when the image or its labels (`tomo.voice_enabled`, `tomo.has_socat`) are missing.
     - A turn's argv carries `-e CLAUDE_CODE_OAUTH_TOKEN` with no `=value`.
     - On a turn timeout the module runs `docker kill <ctr>`, then reports the timeout.
     - Stop filters on the exact run label.
     - The recorded spawns contain only `docker` (and nothing else from this module).
  3. **Implement:** `scripts/live-walk/lib/container.mjs`: `checkImage`, `start`, `turn(text, {sessionId, resume, timeoutS}) → {events, timedOut, stdout, code, spawnError, stderr, killError}`, `stop`.
     - Note: the test bullet first planned `docker exec <ctr> pkill -f "claude -p"`. The image has no procps, so it was replaced by `docker kill <ctr>`, which ends `claude` with the container. A failed kill is returned as `killError` and named in the abort reason.
     - Note: `stderr` is returned raw and is never logged or reported, because it may hold secrets.
  4. **Validate:** node tests.
  5. **Success:**
     - Existing image only, no build, no extra host processes `[ref: PRD/F2-AC4]`.
     - A timeout ends the model process `[ref: PRD/F5-AC2]`.
     - The token stays out of argv `[ref: PRD/F3-AC1]`.

- [x] **T3.3 `login.mjs`** `[activity: backend-api]` `[parallel: true]`

  1. **Prime:** `Kouzou/evolution/2026-12/2026-12-15_pr-reviewer.md` (step 3) and the spec README login decision. `[ref: PRD/Feature 3]`
  2. **Test:** with a fake `op`:
     - A present reference file leads to `op read <ref>`, and the token is stored only in the returned env map.
     - A failed or cancelled `op` gives a harness abort with a reason.
     - A missing reference file selects fallback mode and hands `max_turns × turn_timeout_s` to `install`.
     - The token value never appears in any logged line or result file.
  3. **Implement:** `scripts/live-walk/lib/login.mjs`.
  4. **Validate:** node tests.
  5. **Success:**
     - Unlocked once at start and passed via env `[ref: PRD/F3-AC1]`.
     - The fallback is decided `[ref: PRD/F3-AC3]`.

- [x] **T3.4 `dialogue.mjs`** `[activity: backend-api]` `[parallel: true]`

  1. **Prime:** `[ref: SDD/Implementation Examples; question matching; turn end and abort classification]` and the spike traces in `tests/fixtures/049-live-walks/`. `[ref: PRD/Feature 4, Feature 5]`
  2. **Test:** with a fake `container.turn` that replays recorded or synthetic event streams:
     - An answer by option label survives renumbering.
     - A free-text answer is sent as given.
     - An unexpected question aborts as `behaviour` with the full text.
     - A turn without a question and without the end line aborts as `behaviour`.
     - An option that matches zero or two times aborts as `behaviour`.
     - `expect_end_of_pass` continues.
     - The `tick` step resolves `path_from: doc_path` from the last `review-doc.py write` tool result, checks that it lies below `100 Inbox/`, adds it as the concrete `path` and calls `vault-action`.
     - `max_turns` and `max_cost_usd` abort with the named limit.
     - A pending `local_agent` without its `task_notification` aborts as `harness`, and so does `subagent_stats.started_in_background > 0`.
     - `is_error` or `api_error_status` aborts as `model`.
     - A missing `result` event aborts as `harness`.
     - Per-turn cost is taken from `model_usage_since_last_result` and session cost from the last `total_cost_usd`. Checked on the spike: 0.1275, 0.2141, 0.3415.
     - Every abort still returns the turns played so far.
  3. **Implement:** `scripts/live-walk/lib/dialogue.mjs` → `playWalk(walk, {container, python, limits}) → RunState`.
  4. **Validate:** node tests.
  5. **Success:**
     - Answers by label `[ref: PRD/F4-AC2]` and free text `[ref: PRD/F4-AC3]`.
     - Unexpected-question abort `[ref: PRD/F4-AC4]` and no-question abort `[ref: PRD/F4-AC5]`.
     - The tick is dispatched `[ref: PRD/F4-AC6]`.
     - Limits `[ref: PRD/F5-AC1]` and the three abort kinds `[ref: PRD/F5-AC3, F5-AC4, F5-AC5]`.
     - Partial state is kept `[ref: PRD/F5-AC6]`.

- [x] **T3.5 `environment.mjs`** `[activity: platform]`

  1. **Prime:** `[ref: SDD/Runtime View/Primary Flow; steps 4, 5, 9]`, `scripts/docs-shots/lib/launch.mjs` (`withObsidian`, `freePort`, `stopProcess`), `emergency.mjs` and `wait.mjs`. `[ref: PRD/Feature 2, Feature 11]`
  2. **Test:** with fakes for Obsidian, Python and the container:
     - The order is root → prepare-vault → Obsidian → probe → install → `.mcp.json` guard → container.
     - Each failure triggers the right teardown and abort kind (the SDD Error Handling table).
     - The teardown order is container stop → Obsidian quit → credentials removal → root removal. Every folder removed was registered through the T1.2 guard, called with `LIVE_WALK_SESSION` from `scripts/live-walk/lib/session-options.mjs`.
     - `--keep` keeps vault, instance and home, removes the credentials file and prints the paths.
     - No path under `/Volumes/Moon/Apps/tomo` and no container name other than the run's is ever addressed.
     - An emergency (SIGINT) stops the container by label and removes the registered folders.
  3. **Implement:** `scripts/live-walk/lib/environment.mjs` → `withRunEnvironment(walk, opts, fn)`.
  4. **Validate:** node tests.
  5. **Success:**
     - Teardown touches only the run's own things `[ref: PRD/F2-AC6]`.
     - The live instance is never addressed `[ref: PRD/F2-AC7]`.
     - Keep for inspection `[ref: PRD/F11-AC1, F11-AC2]`.
     - Credentials are removed in every case `[ref: PRD/F3-AC4]`.

- [x] **T3.6 `report.mjs` and `walk.mjs`** `[activity: backend-api]`

  1. **Prime:** `[ref: SDD/Interface Specifications/Application Data Models; Run record]`, `[ref: SDD/Cross-Cutting Concepts/User Interface & UX]`, `[ref: SDD/Runtime View/Primary Flow; steps 1, 2, 3, 8, 10, 11]`. `[ref: PRD/Feature 7, F8-AC3, F12]`
  2. **Test:**
     - The verdict line comes first: `PASS`, `FAIL`, or `ABORTED(<kind>)`, then the walk name.
     - There is one line per grader, the per-turn and session cost, the duration, and the Tomo, Kado, Hashi and claude versions.
     - `run.json` mirrors `report.md`.
     - Each run gets a new folder under `tomo-tmp/live-walks/<UTC>-<walk>/`, and no older folder is ever removed.
     - The session transcripts are copied. `.credentials.json`, `.claude.json`, `.mcp.json`, `tomo-install.json` and any `data.json` are never copied.
     - A `scan-secrets` hit turns PASS into FAIL with the file named, and so does a `scan-secrets` exit 2 (a file or folder it could not read).
     - A difference in owner state turns PASS into FAIL with the paths named.
     - A failing `git check-ignore` exits 2 before anything starts.
     - Exit codes: 0 for PASS, 1 for FAIL or ABORTED, 2 for usage or host problems.
     - `--runs N` runs N fresh environments and prints a summary line.
     - `list` and `snapshot` dispatch correctly.
  3. **Implement:** `scripts/live-walk/lib/report.mjs` and `scripts/live-walk/walk.mjs`.
  4. **Validate:** node tests.
  5. **Success:**
     - Verdict first `[ref: PRD/F7-AC1]`.
     - Report contents `[ref: PRD/F7-AC2]`.
     - Results stored and never deleted `[ref: PRD/F7-AC3]`.
     - Exit codes `[ref: PRD/F7-AC5]`.
     - The ignore precondition `[ref: PRD/F8-AC3]`.
     - Repeat runs `[ref: PRD/F12-AC1]`.

- [ ] **T3.7 Phase validation** `[activity: validate]`

  - Run `node --test tests/live_walk/*.test.mjs tests/docs_shots/*.test.mjs` and `./venv/bin/python -m pytest tests/`, and confirm that ruff is clean.
  - A dry run with test deps plays the spike traces end to end. The result: a report with the verdict line, the costs 0.1275 / 0.2141 / 0.3415 and no secret hit.
