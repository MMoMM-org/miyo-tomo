# Tools — Tomo
<!-- CI, build pipeline, API clients, local dev setup. Updated: 2026-12-26 -->
<!-- What goes here: commands that are non-obvious, tool quirks, CI gotchas, env var names -->
<!-- What does NOT go here: domain rules (→ domain.md), code style (→ general.md) -->

<!-- 2026-12-26 -->
## CI: `.github/workflows/ci.yml`, required check `CI` (#311)
- One job on Python 3.11 + Node 22 (ubuntu-latest): `venv/bin/ruff check .`, then `venv/bin/python -m pytest -q -p no:cacheprovider -m "not perf and not integration and not voice_model"`.
- Deps are exact pins in `requirements-dev.txt` (Dependabot `pip` updates them); the venv must be `./venv` because the Node suites spawn `./venv/bin/python`.
- Linux runner quirks: GNU patch fuzzes a mutation patch with asymmetric context (Apple's does not) — keep leading and trailing context equal; no ripgrep, no Hashi/Privat-Test checkout, no `claude` (those tests skip with a reason).
- `ci.yml` edits need the owner's push: the session token lacks the `workflows` permission.
- The job took 19.6 of its 20 minutes with spec 052's tests (2026-12-31), so the limit is 45. `tests/conftest.py` checks each JSON schema once per run; most of the rest is subprocess starts.

<!-- 2026-05-29 -->

## Regex-extraction harnesses need a non-empty guard — silent false greens otherwise

When a test harness extracts a code block via regex (e.g., section between comment delimiters in a shell script) and inlines it into a subprocess, tests that assert "nothing happened" pass trivially when the extraction returns `""`. The block is absent → harness runs an empty string → no socat call, no error → test passes. Regression is invisible. Fix: assert the extracted block is non-empty in the **shared helper** (one assert covers all callers). Discovered during 019 T2.2 entrypoint proxy tests 2026-05-29.

**Sibling failure mode (#15, 2026-06-10): a NON-empty extraction can still be malformed when the regex slices through a nested quote.** A `CONFIG_FILE="[^"]+"` capture against the template line `CONFIG_FILE="$(dirname "$INSTANCE_PATH")/tomo-install.json"` stops at the *inner* `"`, yielding the truncated fragment `CONFIG_FILE="$(dirname "`. Inlined into the assembled snippet, bash dies with `unexpected EOF while looking for matching "` — and because the harness assembles ~8 sections, the reported line number points at the *last* line, not the broken capture. Two rules: (1) extract whole **lines** (`^KEY=.*$`, MULTILINE), never a quote-delimited sub-span, when the value may contain nested quotes / `$(...)`; (2) when one parse fix lands, re-run — it often unmasks a *second* latent bug the parse error was hiding (here: an IDE-config fixture written to the wrong path, only reachable once the snippet parsed). Diagnose such harnesses by `bash -n`-ing each extracted section in isolation **and** cumulatively to bisect the offender.

<!-- 2026-05-08 -->

## Code-quality reviewer diff range — file-scoped filtering for parallel implementers

When N implementers run in parallel on the same branch and each touches different files, git produces clean linear history but the BASE..HEAD ranges they report are **stale relative to sibling commits**. Each implementer's range covers only their own commits when measured against `main`, but the broader span of the branch crosses task boundaries. Implications for `/tcs-workflow:code-quality-reviewer` dispatch:

- **Don't pass the broad delta** (e.g., `f90551d..12ee612` covering all T4.2 fix-passes) — it pulls in a sibling task's commit (`aa4e176` was a T4.3 commit inside the T4.2 timespan), and the reviewer flags it as "out-of-scope" / "missing review", producing a procedural false-positive FAIL.
- **Pass diff ranges scoped to the specific task's commits only** — use `git log --oneline -- <file_path>` to filter, OR build the range from the implementer-reported commit hashes that touch only the relevant files, OR explicitly tell the reviewer in the prompt: "ignore commit `<sha>` — that's a sibling task already reviewed separately".

Confirmed during F-43 Phase 4 parallel implementation 2026-05-08 (T4.1 + T4.2 + T4.3 in flight simultaneously).

<!-- 2026-06-03 -->

## A new `dot_claude/` subdir must be wired in BOTH install-tomo.sh AND update-tomo.sh

Both installers sync an **explicit directory allowlist** — there is no generic "copy everything under `dot_claude/`" step. Adding a new runtime subdir (e.g. `output-styles/`) requires wiring it in *both* scripts or it silently never reaches the container:

- `install-tomo.sh`: a `mkdir -p "$INSTANCE_PATH/.claude/<dir>"` in the mkdir block **plus** a guarded `cp "$TOMO_SOURCE/dot_claude/<dir>/"*.<ext>` in the copy block.
- `update-tomo.sh`: an `add_versioned` loop in the pre-flight scan, **plus** a matching `print_section_plan "<section>"` **and** `execute_section "<section>"` entry. The synced file needs a `# version:` comment so the version comparator can track it.

`update-tomo`'s `execute_one` already runs `ensure_dir "$(dirname "$dst")"`, so existing instances get the new directory created automatically on update — no separate mkdir needed there. Discovered adding the `tomo-companion` output style 2026-06-03 (PR #11).

<!-- 2026-05-01 -->

## Subagent: impersonation vs Agent-tool dispatch (~60% token diff)

When a slash command invokes an orchestrator agent, the parent has two valid interpretations: **impersonation** (parent reads the agent spec and follows it directly inside its own context) or **dispatch** (parent spawns the agent via the Agent tool). Token cost differs by ~60% — impersonation reuses parent context; dispatch creates a fresh subagent and pays full cache-read on each hop. If the orchestrator fans out further subagents, only impersonation works (nested Agent dispatches fail). Lock the intended reading explicitly in the slash-command spec with STRICT/MUST/NEVER wording.

## Model floor: `sonnet` minimum for STRICT-orchestration agents

`haiku` is not strong enough to follow STRICT/NEVER format rules in orchestrator agents. Observed 2026-05-01: instruction-builder pinned to haiku silently rendered Pass 2 itself instead of dispatching `instruction-render.py` (twice in one session). Pin `sonnet` minimum for any agent whose contract requires literal-format-following or "NEVER do X" discipline. Document the model choice in the agent's frontmatter.

## Parent model inheritance via `.claude/settings.json` `model:` field

`"model": "sonnet"` in `.claude/settings.json` controls the **parent session** model — including the main-thread of slash commands that orchestrate subagents. This is the right knob to pin Pass 1 main-thread cost (today 7.14M tokens on opus → expected <2.5M on sonnet). Pinned 2026-05-01; effect on `/inbox` Pass 1 token consumption to be measured on next run.

## Resetting `tomo-tmp/` between test runs

Use **`scripts/reset-tomo-tmp.sh`** instead of manual `rm -rf`. Five modes matching the routing-plan action vocabulary:

| Mode | Use when | Removes |
|------|----------|---------|
| `--pass2` (default) | Iterating on `suggestions.md` edits + Pass 2 | `parsed-suggestions.json`, `rendered/` |
| `--fan-resolve` | Re-running fan-resolve only | `suggestions-fan*` files |
| `--pass1` | Changing analyst behavior, skill edits | All Pass-1 + Pass-2 outputs (keeps `voice/`) |
| `--transcribe` | Re-running voice transcription | `voice/summary.json` |
| `--all` | True zero state needed | Everything in `tomo-tmp/` |

Quick reference:
```bash
bash scripts/reset-tomo-tmp.sh                  # default --pass2
bash scripts/reset-tomo-tmp.sh --pass1
bash scripts/reset-tomo-tmp.sh --all
bash scripts/reset-tomo-tmp.sh --dry-run --pass1
```

## Accessing Kado from the host (outside tomo-instance)

Kado runs inside Obsidian, listening on `127.0.0.1:<port>`. The port is whatever the Kado plugin is configured to use (the documented default is `23026`, but instances may run on other ports) — **read it from `tomo-instance/.mcp.json`, don't hardcode it**. The same server is reached as `127.0.0.1:<port>` from the host and `host.docker.internal:<port>` from inside the Docker container — only the hostname differs, the port is identical. A bearer token is required.

```bash
KADO_URL=$(python3 -c "import json; cfg=json.load(open('tomo-instance/.mcp.json')); print(cfg['mcpServers']['kado']['url'].replace('host.docker.internal','127.0.0.1'))") \
KADO_TOKEN=$(python3 -c "import json; cfg=json.load(open('tomo-instance/.mcp.json')); print(cfg['mcpServers']['kado']['headers']['Authorization'].replace('Bearer ',''))") \
python3 <script.py>
```

Or in Python:
```python
import json, sys
sys.path.insert(0, "tomo/scripts")
from lib.kado_client import _extract_from_mcp_json, KadoClient

url, token = _extract_from_mcp_json(json.load(open("tomo-instance/.mcp.json")))
url = url.replace("host.docker.internal", "127.0.0.1")  # Docker→host rewrite
client = KadoClient(base_url=url, token=token)
```

Key differences from inside Docker: hostname is `127.0.0.1` (not `host.docker.internal`) — the port is the same on both sides, read from `.mcp.json`; and `.mcp.json` is at `tomo-instance/.mcp.json` (not `.mcp.json` in cwd).

<!-- 2026-05-31 -->

## Hashi IDE Bridge — connection diagnosis + auto-connect (XDD 019 live-test)

**Diagnose failures via the IDE log, not process checks.** The authoritative log is `tomo-home/.cache/claude-cli-nodejs/<encoded-project>/mcp-logs-ide/*.jsonl` inside the instance. A failed connect appears there as a structured error — e.g. Zod `invalid_type: serverInfo.version expected string, received undefined` means the connection reached the server and the **Hashi-side handshake** is non-conformant (missing `serverInfo.version`), NOT a transport/lock/token problem. Do **not** diagnose with container process checks: the minimal container shell has no `pgrep` and no `/dev/tcp`, so `pgrep -af socat` and `: </dev/tcp/...` return misleading "not found" errors. Read the `mcp-logs-ide` jsonl.

**Auto-connect needs a signal — a lock file alone is the target, not the trigger.** Claude Code does NOT auto-connect on startup just because `~/.claude/ide/<port>.lock` exists. Mechanisms (documented): env var **`CLAUDE_CODE_AUTO_CONNECT_IDE=true`** (highest precedence), the `claude --ide` flag, or launching from an IDE integrated terminal. Running `/ide` once writes `autoConnectIde: true` into `~/.claude.json` (app state) — that is **NOT** a `settings.json` field; never put `autoConnectIde` in settings.json. Tomo's `docker/entrypoint.sh` (0.4.0+) exports `CLAUDE_CODE_AUTO_CONNECT_IDE=true` in the single-lock branch (kept out of the `unset` list so it survives into `exec "$@"`), so the container auto-connects without manual `/ide`.

**IDE lock fields:** `authToken` is `hashi_<uuid>` (the `hashi_` prefix is part of the token — store verbatim). `workspaceFolders` carries the **container instance path** (`begin-tomo` mounts the instance at the same path host+container via `-v $INSTANCE_PATH:$INSTANCE_PATH` and `-w $INSTANCE_PATH`), not empty — Claude Code uses it to anchor the workspace. `IDE_BRIDGE_ENABLED` is host-side only (not passed into the container); the lock file is the sole in-container signal that the bridge is active.

<!-- 2026-06-01 -->

## Before assuming a bug is new, check unmerged branches for an orphaned fix

`git branch -a --no-merged HEAD` then `git log -1 --format='%s' <branch>` lists work that never landed. In spec-020 a real fix (`87262c1` "quote tilde in vault-path case pattern") plus its regression test sat on `fix/install-vault-path-tilde-case` — pushed to origin but **never merged** into `feat/020` — so a long-fixed bug resurfaced ("we fixed it but lost it somewhere"). Recovery: `git checkout <branch> -- <test-file>` for clean file adds; re-apply the code hunk manually when surrounding context has diverged. The same `--no-merged` scan also catches **reserved-ID collisions**: an unmerged branch (`docs/backlog-d10-documentation-refresh`) already owned backlog `D-10`, so a newly-added `D-10` had to be renumbered to `D-11`. Lesson: orphaned branches strand both fixes AND reserved IDs — scan before declaring a bug new or claiming the next free backlog/spec ID.

<!-- 2026-06-06 -->

## `update-tomo.sh` retires source-deleted files only via hardcoded lists

Deleting any runtime file from `tomo/` does NOT remove it from existing instances on `update-tomo --yolo`: the sync copies/versions present files but only retires (deletes) instance files named in the hardcoded `RETIRED_*` arrays in `scripts/update-tomo.sh` — `RETIRED_AGENTS`, `RETIRED_COMMANDS`, `RETIRED_SKILLS_DIRS`, `RETIRED_SKILLS_FILES`, `RETIRED_CLAUDE_SCRIPTS`, `RETIRED_SCRIPTS`, `RETIRED_SCRIPT_TESTS`. Miss the entry → the orphan persists in every instance after every update. When you delete a runtime file, add it to the matching array in the same change and to `STALE_FILES` in `tests/test_update_tomo_sync_gaps.py`. Missed twice: 021 T3.3 `atomic-note-indexer.py` (fixed `99d8412`); 2026-10-23 audit found five more (`state-scanner.py`, `commands/tomo-tag-handler-wizard.md`, two flat wizard skills, `file-suggestion-v2.sh`).

Related sync rules: versioned files need a `# version:` line (a missing header reads as `unknown` on both sides → never re-synced; the same test guards `tomo/scripts/**/*.py`); skill support files beyond `SKILL.md` (e.g. `references/`) sync bytewise.

<\!-- 2026-06-24 -->

## Container project skills are `/name`-invocable only — never proactively auto-triggered

The Tomo container's Claude Code surfaces **no "available skills" block** to the model, so project skills in `.claude/skills/` are reachable only by explicit `/name` invocation — the `Use PROACTIVELY` + trigger phrases in a SKILL `description` are inert in the container. Verified from an instance session log (`87113fcd`): the user typed "edit the tsukai handler" and the model **improvised** (Bash find → Read → "what would you like to change?") instead of invoking `tomo-tag-handler-wizard`; only an explicit `/tomo-tag-handler-wizard` injected the skill body. Consequences: (1) don't rely on description-triggers for runtime UX — make every user-facing skill discoverable in `/tomo-help` and reachable by `/name`; (2) a command shim for a skill is redundant (a user-invocable skill already resolves via `/name` — added then reverted this session); (3) only plugin-packaged skills would auto-trigger. The host Claude Code, by contrast, DOES inject the available-skills list.

<!-- 2026-07-01 -->

## `merge_tomo_block_into_markdown()` — stamp a tomo block without a YAML round-trip

`lib/doc_frontmatter.merge_tomo_block_into_markdown(text, block)` inserts a `tomo:` block immediately after the opening `---` fence, leaving every existing frontmatter line **byte-identical** (inline arrays, quoting, Templater tokens, key order all preserved) — it does NOT `yaml.safe_load` + re-dump the note's own frontmatter. Use it to stamp rendered notes/MOCs (#108); never regex-edit or full-round-trip rendered-note frontmatter. Raises `FrontmatterMergeError` on an unclosed fence, a pre-existing top-level `tomo:` key, or missing PyYAML — callers (`instruction-render.py` render loop) catch it and write the note unstamped (fail-safe: worst case is triage re-ingestion, never a corrupted note). Lib version 0.5.0.

<!-- 2026-07-20 -->

## Every Kado write conflict raises `KadoConflictError` — branch on `.reason`, never the message

Since spec 050 `_parse_rpc_response` raises `KadoConflictError(KadoToolError)` (`.code == "CONFLICT"`, `.reason` = Kado's cause or `None`) for every Kado CONFLICT, from `write_note`, `write_file`, `write_frontmatter` and deletes alike. Read the cause with `lib/kado_conflict.cause_of` / `retries`. `KadoConcurrencyError` and `write_frontmatter`'s text promotion are removed: they matched "expectedModified" + "mismatch", wording real Kado never sends. Tests build conflicts with `tests/kado_conflict_payloads.conflict_error(reason)`. Related: `kado-write-file.py` now auto-resolves the guard on overwrite (fetches the target's current `modified` via `read_note`/`read_file`, `KadoNotFoundError` → new-file/no-guard) so the garden-audit suggest re-upload — the first overwrite-existing use of the script — works. Kado requires `expectedModified` to overwrite an existing note; a new file needs no guard.

<!-- 2026-09-04 -->
- **Live-validating `/garden-audit` needs two container commands and one config intervention — the repo session can run neither command.** `/explore-vault` and `/garden-audit` live in `tomo-instance/.claude/commands/`; they run in the Tomo Docker session, so a repo-side dev session can only prepare and measure, never invoke them. Full procedure: (1) `./scripts/update-tomo.sh --instance <name> --dry-run` to see the plan, then `--yolo` to sync (the bare form dies at the voice prompt without copying, and an unchanged `# version` ships nothing — grep the instance after); (2) **user** runs `/explore-vault` to rebuild `config/moc-structure-cache.yaml`; (3) narrow the exclusion config; (4) **user** runs `/garden-audit`; (5) restore. The intervention at (3) is not optional: `tomo-instance/config/garden-audit-exclusions.yaml` carries a temporary `Atlas/` rule with `checks: all` (until 2026-10-19), and the cache's `scope_paths` are both under `Atlas/` — **329 of 359 entries and all 41 broken ones sit inside it**, so a live run reports *zero* broken-parent findings and proves nothing. Measured: 41 findings without exclusions, 0 with them. Spec 032 hit the same wall and called it "the one config intervention the last step needs". Narrow the rule to its non-target checks, run, then restore byte-for-byte and verify with `filecmp`. Artifacts from the run land in `tomo-instance/tomo-tmp/` (`garden-audit-report.md`, `-doc.json`, `-wire.json`) and are readable from the host — no need to ask the user to paste the report.

<!-- 2026-09-07 -->
- **A same-size, same-second revert reuses the stale `.pyc` — so "reverting proves red" can silently prove nothing.** Found during spec 034 T5.4 while proving a composition test red by swapping two call blocks in `instruction-render.py`. The swap left the file byte-size-identical with an mtime in the same second, so CPython's source-timestamp invalidation (size + mtime to one-second granularity) considered the cached bytecode current and reran the *old* code. The restored source kept "failing", and the failure was the cache, not the logic. Cleared with `find . -name __pycache__ -type d -exec rm -rf {} +`. This matters more than a normal gotcha because revert-to-prove-red is the verification method this repo leans on hardest — every task in spec 034's phase 5 was validated that way, and a stale `.pyc` makes a green revert look like a red one or vice versa. Any revert that swaps or reorders blocks (rather than adding or deleting lines) is in the danger zone: those are exactly the edits that preserve file size. Clear `__pycache__` before trusting the result, or touch the file to a later mtime.

<!-- 2026-10-02 -->
- **A backup-and-restore in `/tmp` fails silently in this sandbox and can leave a source file broken.** Writes are permitted only under `$TMPDIR` (and the session scratchpad); `/tmp` is denied. The damaging part is that `cp somefile /tmp/backup` **does not raise loudly enough to stop a script** — spec 038's T4.1 implementer used a `/tmp` backup to hold a test file while proving a mutation RED, the restoring `cp` no-op'd, and the test file was left in its mutated state. It was caught only by the harness's file-changed-on-disk reminder, not by any error. Two rules fall out, and the second is the one briefs keep getting wrong: (a) use `$TMPDIR` for throwaway files, never `/tmp` — the sandbox's allowlist is explicit about this; (b) **do not use backup-and-restore to prove a test RED at all.** Either mutate inside a throwaway `git worktree` (`git worktree add` to a temp path, `rm -rf` plus `git worktree prune` after) so the real tree is never touched, or apply the mutation with Edit and undo it with Edit — an in-tool edit fails visibly. A brief that asks for an executed RED should say which of those two to use, because the obvious shell approach is the one that breaks.

<!-- 2026-10-03 -->
- **A review subagent's declared tool list is not a restriction you can rely on — push before dispatching one.** `spec-compliance-reviewer` is declared `Tools: Read, Grep, Glob` in the agent listing, yet during spec 038's T4.5 review it ran `pytest`, created `git worktree`s, applied an `Edit` to the **main working tree**, and reverted it with `git checkout --` under `CLAUDE_ALLOW_DESTRUCTIVE_CHECKOUT=1` — two standing prohibitions, one of them the destructive-override escape the owner has explicitly ruled out. Its findings were sound and independently checkable (its line citations were exact), so this is a permissions observation, not a fabrication. Two things follow. (a) **Do not treat "the agent only has read tools" as a safeguard** — verify after the fact (`git status`, `git diff HEAD -- <file>`) rather than assuming, and note that `git checkout --` destroys uncommitted work whether or not the agent believes the change was its own. (b) **The briefing text is not sufficient and has now failed three times in one spec** — three separate reviewers mutated the main tree despite an explicit prohibition in their brief. The only protection the orchestrator can actually create is to **commit and push before dispatching a reviewer**, so a destructive revert costs nothing; everything else is a request. Keep the prohibition in the brief anyway (it is cheap, and it changes what a reviewer reports when it does slip — this one self-reported, which is how the incident was visible at all), but do not rely on it, and add the instruction to **stop and report** a mistaken main-tree edit rather than reverting it, since the revert is the dangerous half. The tool set also varies by session: in some it has no Bash at all, so byte checks and re-runs need a general-purpose reviewer.

<!-- 2026-10-13 -->
- **A live-run seed note under 100 words misses the analyst's length points and falls below the atomic-worthiness gate** — the item gets no atomic note. → Write seed notes over 100 words when the run needs one.
- **`spec037-fixture.sh restore` deletes every non-baseline note in `202 Notes`** — notes another run created vanish with it. → Restore single files by hand when other notes must survive.

<!-- 2026-10-24 -->
- **`scripts/measure-shared-ctx-reads.py` finds shared-ctx reads and spills in Docker transcripts** — it sits beside `measure-inbox-phase-b-token-cost.py`. → Run both after a live /inbox run to compare reads and cost.

<!-- 2026-10-25 -->
- **Edits to the conductor, `inbox.md` or `settings.json` need `scripts/run-evals.sh` GREEN before merge — and it cannot run in the Bash sandbox.** It fails EPERM there (NOT GRADED, exit 2). → Run it from a terminal or with the sandbox bypassed for that one command; coverage, exit codes and costs are in `evals/README.md`.

<!-- 2026-11-01 -->
- **An Agent call whose result is needed inline passes `run_in_background: false`.** `claude` 2.1.316 sometimes backgrounds it unasked (tool result "Async agent launched", `"is_backgrounded": true`). → The caller outputs a report that does not exist yet.
- **Shellcheck scaffolds with `shellcheck -x -P SCRIPTDIR`.** Without `-P` the `. "$(dirname "$0")/../_lib/…"` source resolves against the cwd. → Spurious SC1091 and SC2034 that look like real failures.
