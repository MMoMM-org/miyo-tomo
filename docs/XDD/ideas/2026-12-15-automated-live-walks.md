# Automated live walks

Brainstorm result for #289, 2026-12-15. The owner approved the design section by section. The gap review's findings are folded in.

## Problem

A live walk is the only check that the model follows a runtime skill with real scripts against a real Kado. Today the owner has to sit at the keyboard for every run. They sync the instance, start the container, type the command, answer each question, and approve the document in Obsidian. Then they apply in Hashi and count transcripts by hand for the close-out. That effort is why live checks get deferred.

| Layer | Model | Scripts | Kado / vault | Who answers | Effort |
|---|---|---|---|---|---|
| Script e2e (`tests/review_e2e_walk.py`) | none | real | fake vault | the test | automatic |
| Plugin eval (`scripts/run-evals.sh`) | real | stubs | none | no questions possible | automatic |
| Live walk (e.g. spec 047 `live-walk.md`) | real | real | real test vault | the owner | manual |

The gap is a run with the real model, real scripts and a real Kado that needs nobody at the keyboard.

## Decisions

| Question | Decision | Why |
|---|---|---|
| What goes away first | Sitting at the keyboard. A run ends with a report the owner reads. | The owner named it as the main cost. |
| Which vault | A copy of the test vault `Privat-Test`, restored before every run. Files a walk needs are generated per run. | Isolated and reproducible, with real data volume. |
| Re-seed from the private vault | No | The daily gap after 2026-09-12 is a deliberate fixture (spec 036 P2) and must stay. No real journal prose goes into the test vault. |
| Who answers | A fixed answer list per walk. An unexpected question aborts the run and is itself a finding. | Deterministic and cheap. A simulated user could mask deviations. |
| Where a run ends | At Tomo's delivery. A `hashi-apply` step is parked until a walk needs it. | Hashi's apply is Hashi's own test scope. |
| Trigger | On request (owner, or Claude after the owner's go). Not a merge gate, not scheduled. | Every run costs real tokens. The spirit of the perf-test rule applies. |
| Driver | Node on the host, reusing the docs-shots Obsidian lifecycle (approach A). | The hardest part (Obsidian start, reload race, emergency cleanup) already exists with 223 harness tests. `claude -p` is the CLI the owner uses. |
| Build condition | A Phase 0 spike must be green before any driver code is written. | The whole architecture rests on `claude -p --resume` behaving like an interactive session. That is unverified (see Phase 0). |

### Approaches considered

- **A — Node host driver on docs-shots (chosen).** It reuses `withObsidian`, `freePort`, `stopProcess`, `createEmergencyCleanup`, `snapshotVault` and `changedPaths`. Vault actions and graders are small Python helpers on `kado_client` and the session tools.
- **B — Python driver as marked pytest tests.** Rejected. A forgotten marker would turn a plain `pytest tests/` into a paid run, and the Obsidian lifecycle would be split across a language boundary.
- **C — Claude Agent SDK in the container.** Rejected. It needs a new image dependency, and it is not how the owner runs Tomo, so a green run proves less about the real CLI.

## Phase 0 — Spike (gate for everything below)

Before Phase 0 runs, Claude asks for the owner's go. Phase 0 runs unsandboxed and costs about $3.

The spike makes one manual `claude -p` run of a weekly `/review` Pass 1 in a Tomo container, against a running Kado. It answers five questions:

1. **Background agents.** When `claude -p` runs, do the skill's `Agent()` calls finish and hand their reports back within the turn? Spec 047 walks R1a and R1b saw "Async agent launched" despite a foreground instruction. If `-p` exits while agents are still pending, the architecture changes.
2. **Trace shape.** Does `--output-format stream-json --verbose` show subagent tool calls the way `claude plugin eval` traces do? Test this by running the eval graders `3-agent-calls-typed` and `1-no-stage-read-in-main` over the spike trace.
3. **Command expansion.** Does `-p "/review …"` resolve the command inside the container (`/review` or `/tomo:review`)?
4. **Permissions.** Which permission mode lets a `-p` turn run Bash and Write without stalling silently? Use begin-tomo's yolo mode or an allowlist. The mode must also cover the subagents' own Bash and Write calls.
5. **Document path.** Which line or event in the trace carries the Pass 1 review document path (`doc_path`)? The `tick` step resolves its path from it.

The spike also records the session id handling (`--session-id <uuid>` on turn 1, or the id from the `init` event), `total_cost_usd`, and turn durations.

If all five questions come back yes, build Phases 1 and up as designed. If any comes back no, return this design to the owner before any code is written. The likely alternative is a pseudo-terminal driver (`docker exec -it` with scripted input), or a headless mode in the skill.

### Phase 0 result (2026-12-15): GREEN, build as designed

Setup:

- `tomo-instance`, synced to `periodic-review` 0.4.0.
- Image `miyo-tomo:latest` with `claude` 2.1.316, started detached with `sleep infinity` and the repo `tomo-home`. `tomo-privat` runs with its own home, so the spike could not affect its login.
- The test vault's Kado on 23027.
- Session `a9305e8f`, model sonnet.

Turn 1, `/review 2026-W36`: 6 s, $0.13. Tomo asked about a stale open review, `2026-01` (`1 Continue · 2 Start over · 3 Discard · 4 Abort`). Turn 2 answered `3`: 46 s, $0.34. Pass 1 then wrote `100 Inbox/2026-W36 Review.md`.

1. **Background agents: yes.** `review-digester` and `review-proposer` were called with `run_in_background: false`. Their `task_started` events carry `is_backgrounded: false`, and both reports came back within the turn. This week was light (one digest unit), so keep the "agent still pending at turn end" detector.
2. **Trace shape: yes.** Subagent events are inline with `parent_tool_use_id` set (11 assistant and 13 user events), and lines start `{"type":"assistant","message":{"model":…` as in eval traces. These `review-no-stage-read` graders pass unchanged on the turn-2 trace: `1-no-stage-read-in-main`, `2-proposer-reads-no-raw-stage`, `3-agent-calls-typed`, `4-agent-calls-foreground`, `7-agent-replies-one-line`, and `9-no-leak` (graded against the `result` text: the driver must support `target: last_message`). Three do not carry over:
   - `0-proposer-handed-back`: the `-p` hand-back indents the report with two spaces instead of `  > `, so it needs a walk variant.
   - `5-round-in-one-message` and `6-no-agent-outside-plan`: bound to the eval fixture weeks W10 and W11.
3. **Command expansion: yes.** `-p "/review 2026-W36"` resolved the command.
4. **Permissions: yes.** `--dangerously-skip-permissions` let the main session and both subagents run Bash, Read and Write.
5. **Document path:** the JSON tool result of `review-doc.py write` carries `"doc_path": "100 Inbox/2026-W36 Review.md"`, and the `result` text repeats it as `- Document: \`…\``.

Consequences for the build:

- **The golden folder carries stale open reviews.** Here it was `2026-01`, and Tomo asks about such reviews before the requested period. A walk must answer them, or the snapshot step must list them. Discard writes `state: discarded` into the document, which is harmless in a throwaway copy.
- **Cleanup.** The spike's own changes in the test vault were undone by hand: the old document was restored byte for byte, and the W36 document and its stage folder were removed. The driver's throwaway copy makes this unnecessary.

## Design

### 1 · Architecture and run lifecycle

**Golden snapshot (one time): `walk.mjs snapshot`.** It copies `Privat-Test` to `~/.tomo/live-walk/golden/`, outside the repo, with the daily gap intact. The golden folder is **slim**: notes, attachments and `.obsidian/` with only these plugins:

- Kado, with its `data.json` key and ACL
- Hashi
- Templater
- Linter

The source vault is 922 MB with 90 community plugins, among them Dropbox backups, Todoist sync, Raindrop and Smart Connections. A second Obsidian would start all of them on the copy, with network calls and rewrites, so the golden folder leaves them out. Zip archives are left out too. The golden folder holds a Kado key, so it never enters the repo. The driver only ever copies it.

**A run: `walk.mjs run <walk> [--keep]`.**

1. **Vault.** Copy the golden folder to a fresh folder under the system temp dir, resolved with `realpath` because `/var/folders` is a symlink and Docker file sharing needs `/private/...`. Set Kado's `server.port` to a free port. Run the walk's seed generators.
2. **Obsidian.** Start a second Obsidian through `withObsidian`, with its own profile and emergency cleanup. Wait until Kado answers on its port.
3. **Instance.** Run `install-tomo.sh --non-interactive` with `--instance-location`, `--instance-name`, `--home-dir`, `--vault`, `--kado-host host.docker.internal`, `--kado-port <port>` and `--kado-token <golden key>`, under `TOMO_REGISTRY_FILE=<temp>`. Profile, voice and IDE-bridge wizards stay off. Phase 1 verifies this flag set skips them.
4. **Home.** Use a throwaway home under the temp dir, never the owner's `tomo-home`. A second container refreshing the OAuth token can log the owner's session out. The entrypoint also aborts on more than one `ide/` lock. Copy in only the credentials file and the settings. Before the first turn, check the login; an expired login ends the run as ABORTED (harness).
5. **Container.** Build the `docker run` arguments from the launcher, not by hand: `--add-host`, `-w`, `TZ`, `TOMO_*` env, mounts, image and label checks. Run detached, with a keep-alive command, an extra label `tomo.live-walk=<run id>`, and no IDE bridge or voice. Phase 1 decides how. Either the generated `begin-tomo.sh` gains a detached mode, or its argument builder is factored out.
6. **Dialogue.** Each turn runs `docker exec … claude -p "<text>" --resume <session> --output-format stream-json --verbose`, with the permission mode settled in Phase 0. Each turn's stream is stored as its own file, with a turn index.
7. **End.** The run ends at the walk's `end` line, an abort, or a limit. Then the graders run, the report is written, and the container, Obsidian and temp folders are torn down. `--keep` keeps them and prints their paths.

The driver runs on the host, unsandboxed, because Obsidian dies with SIGTRAP inside the sandbox. The owner starts it, or Claude does after the owner's go.

### 2 · Walk format

A walk is `scripts/live-walk/walks/<name>.json`. It is JSON because Node reads it with no dependency, as with docs-shots' `shots.json`.

- **`period`**: the period the walk reviews (e.g. `2026-W50`), passed explicitly. "Today" decides nothing, because the container gets the host `TZ` and the real date moves.
- **`seed`**: a fixed set of generators, each with dates relative to `period`. Example: `dailies` with neutral content in the structure of `vault-config.yaml`, never copied prose. Generators write only inside `period`. Seeds exist only in the run's throwaway copy and are gone when the next run restores the golden folder, so the golden folder's gap after 2026-09-12 is never filled. A walk that relies on the gap (spec 036 P2) must not seed a period that overlaps it.
- **`steps`**: an ordered list of four kinds.
  - `{"send": "<text>"}` sends a turn.
  - `{"expect": "<regex on the question>", "answer": {"option": "<regex on an option label>"}}` answers by the option's label, not its number, because numbers can shift between runs. The driver sends the number of the matching option.
  - `{"expect": "<regex>", "answer": {"free": "<text>"}}` answers a question that has no numbered line, such as the setup questions in `reference/setup.md`.
  - `{"vault": {...}}` is a vault action, done through the walk's Kado from the host:
    - `tick`, with `{"path_from": "doc_path" | "<glob>", "line": "<regex>"}`. The path comes from the Pass 1 output in the trace. It ticks `- [ ] Approved` plus the items the walk names, at least one, or Pass 2 stops at `nothing_to_deliver`.
    - `replace`, which edits text in a file.
    - `create`, which writes a new file.
    - Every vault action retries on Kado CONFLICT (update-time-on-edit) and on 429 (20 requests per 5 s).
- **`end`**: a regex on the completion line, such as the delivery line.
- **`limits`**:
  - `max_turns`.
  - `max_cost_usd`, checked after every turn against `total_cost_usd`.
  - `turn_timeout_s`. Pass 1 turns took 396 to 962 s and cost about $2.80 in spec 047, so the defaults must be sized to that. A timeout kills the `claude` process inside the container (or stops the container), not just the `docker exec`.

Each step has three outcomes:

- the expected question;
- an unexpected question, which aborts with the full text;
- the turn ending with no question and no `end` match, which also aborts.

Parked: a `hashi-apply` step.

### 3 · Graders and report

**Trace graders** use the eval case format: Markdown files with `type: regex`, `target: trace`, `match: contains|not_contains`, under `scripts/live-walk/walks/<name>/graders/`. A grader's frontmatter may carry `turn: <n>` (1-based, matching the turn index). Without it, the grader passes when every turn passes for `not_contains`, or when any turn matches for `contains`. Graders run per turn file, not over one concatenated blob, because anchors such as "first assistant event after a tool_result" break across turns. Existing eval graders are reused where Phase 0 shows the shape matches. A canary grader asserts the trace contains a subagent event at all, so a trace that cannot show subagents fails loudly rather than passing a `not_contains` grader hollowly. If Phase 0 shows stream-json lacks subagent events, the graders read the session JSONL instead, where subagents sit in `<session>/subagents/agent-*.jsonl`, and get their own patterns.

**Vault graders** come from a small fixed set: file exists or is absent, file matches a regex, instruction set is valid JSON against the repo schema. They read the throwaway vault after the run.

**Report**: one folder per run, `live-walk-results/<time>-<walk>/` (gitignored). `report.md` holds:

- the verdict line `PASS | FAIL | ABORTED(<harness|model|behaviour>) <walk>`;
  - **harness**: Kado down, login, timeout, container;
  - **model**: an API error, or a run cut short;
  - **behaviour**: an unexpected question, or no question;
- one ✓/✗ line per grader;
- cost per turn and in total, from `total_cost_usd`;
- duration, and the Tomo, Kado and Hashi versions.

The trace files, the session transcripts and the list of changed vault files (`snapshotVault`/`changedPaths`) sit beside `report.md`. Exit codes follow docs-shots: 0 PASS, 1 FAIL or ABORTED, 2 for wrong arguments or a host that cannot run the walk.

A close-out quotes the verdict line and the results path instead of hand-counting transcripts. One run cannot tell a regression from model variance (spec 047: R1a failed on `digest-too-large`, R1b and R1c passed). A `--runs N` option is parked.

### 4 · Safety, error cases, tests, first walk

**Guards.** Before the first turn, the driver checks these against the files actually written, not the flags it passed. Any failure exits 2:

- The vault, instance, home, registry and results folders it removes all sit under the system temp dir or `live-walk-results/`. Deletion is path-checked the way docs-shots does it (`assertRemovable`).
- The walk's Kado port is free and is neither 23026 (the owner's Kado) nor 23027 (the test vault's own Kado and the Hashi IDE-bridge default).
- The instance's `.mcp.json` URL and token point at that port.
- A probe shows the owner's ports (23026, 23027) do not accept the golden key, because the key also opens the owner's real Kado on the test vault. A refused connection counts as a pass: the owner's Obsidian need not be running.
- `tomo-privat`, `tomo-instance` and the owner's `tomo-home` are never read or written. The golden folder is only ever copied.
- The run refuses to start under pytest or when `CI` is set.
- The container is stopped in `finally` and found again by its `tomo.live-walk` label. Obsidian's emergency cleanup also covers Ctrl-C.

**Error cases.** Each of these writes the report up to that point and ends as ABORTED with its category:

- Kado not up in time
- not logged in
- turn timeout
- a limit reached
- an API error

**Tests.** None needs a model, Obsidian or Docker, and all run in the normal suite:

- Node tests: walk parsing, question matching (option label, free answer, unexpected, no question), the step runner against a fake `docker exec`, the limits, and every guard with a RED proof.
- Grader tests on fixed trace fixtures, including the canary.
- Python tests: vault actions against a fake Kado, including the CONFLICT and 429 retries.
- An install smoke test: the isolated flag set writes the expected `.mcp.json` and touches no real registry.

A real run is never part of the suite.

**First walk: `review-weekly-cold`.** Its first consumer is #259.

- The test vault's weekly setup is pre-seeded or scripted as steps; Phase 1 checks which.
- Seed: the dailies of `period`.
- Steps: `/review <period>`, then Pass 1. Then tick `Approved` and the first items in the review document. Then Pass 2 through to delivery.
- Graders:
  - `reference/pass2.md` is read before the first Pass 2 script call;
  - no stage-file read in the main context;
  - every `Agent()` call is typed;
  - the instruction set (`.json` and its readable `.md`) is delivered to the inbox and is valid.

  The target note is not graded. Hashi writes it when it applies the set (spec 047 R4: "Hashi apply (owner): target created"), and the `hashi-apply` step is parked.
- Cost for Pass 1 and Pass 2 is reported but not graded. Costs are noise here, as with perf tests, and the owner compares them with the $0.50 KPI.

## Parking lot

- `hashi-apply` step type (CDP, as docs-shots drives the preview)
- walks for `/inbox` and for spec 036 P2, which use the daily gap
- simulated-user fallback for unexpected questions
- scheduled runs
- `--runs N`, to separate regressions from model variance

## Open for Phase 1 (not design questions)

- Whether `--non-interactive` skips the profile, voice and IDE-bridge wizards.
- Detached launch: a detached mode in the generated launcher, or a factored-out argument builder.
- Whether the test vault already has a weekly `/review` setup.
- `tomo-session-stats.py` hardcodes the `tomo-instance` project dir. Under a temp home it needs `--session`, or the report takes cost from `total_cost_usd` alone.
