# Specification: 049-automated-live-walks

## Status

| Field | Value |
|-------|-------|
| **Created** | 2026-12-15 |
| **Current Phase** | Implemented |
| **Decomposition tier** | Incremental |
| **Model tier** | hard |
| **Last Updated** | 2026-12-16 |

## Documents

| Document | Status | Notes |
|----------|--------|-------|
| requirements.md | completed | 10 Must, 1 Should, 1 Could; 55 criteria |
| solution.md | completed | 4 ADRs confirmed; 9 components; all 55 criteria mapped |
| plan/ | completed | Incremental tier; 4 phases, 21 tasks (17 deliverables + 4 phase validations) |

**Status values**: `pending` | `in_progress` | `completed` | `skipped`

**Decomposition tier**: `Direct` (no plan) | `Incremental` (phase plan). Set by the classifier at the decomposition step and confirmed by the user; leave the placeholder until then. Read back by `spec.py --read`, which treats anything it does not recognise as absent.

**Model tier**: `routine` | `hard` | `frontier`. The classifier recommends it at the decomposition step and the user confirms it; leave the placeholder until then. `spec.py --read` treats anything it does not recognise as absent.

## Decisions Log

| Date | Decision | Rationale |
|------|----------|-----------|
| 2026-12-15 | Spec created from the brainstorm design `docs/XDD/ideas/2026-12-15-automated-live-walks.md` (#289) | The design was approved section by section by the owner; its Phase 0 spike (`claude -p` in the Tomo container) came back GREEN, which was the condition for building it |
| 2026-12-15 | Research mode: Agent Team (technical, security, integration) | Owner's choice over Standard |
| 2026-12-15 | Claude login: a long-lived `claude setup-token` token from 1Password, through its own `op://` reference file, passed to `docker exec` as `CLAUDE_CODE_OAUTH_TOKEN` via the environment; the throwaway home holds no `.credentials.json`. Fallback: copied credentials only when the token outlives the run's maximum duration | Owner: "2, or ask Kouzou how to get a Claude token, it is in 1Password". Kouzou already runs this pattern for the PR reviewer (`Kouzou/evolution/2026-12/2026-12-15_pr-reviewer.md` step 3). Research found `install-tomo.sh:1393-1407` copies the host login and a refresh race across copies is unverified |
| 2026-12-15 | The golden snapshot leaves out review documents and instruction sets in `100 Inbox` | Owner's choice. A fresh instance has no stage meta and would ask about the stale `2026-01` (pending-approval), `W14` and `Q1` (approved) reviews |
| 2026-12-15 | The constitution's L2 "metadata only" rule does not govern live-walk results (dev harness with invented test data, like the eval traces); results stay local and gitignored, and only the verdict line and path are quoted in PRs and close-outs | Owner's choice |
| 2026-12-15 | First walk period 2026-W36; a heavier seeded walk is parked | Owner's choice. W36 has 6 real dailies, no weekly note and no review, and needs no seeds |
| 2026-12-15 | PRD approved; continue to SDD | 10 Must features, 55 criteria. Real runs that unlock the token are started by the owner, because the assistant may not call the 1Password CLI |
| 2026-12-15 | SDD approved; ADR-1 (Node + one Python helper), ADR-2 (own docker args + parity test), ADR-3 (shared Python grader evaluator), ADR-4 (golden and token ref under ~/.tomo/live-walk, results in tomo-tmp/live-walks) confirmed | Owner confirmed each ADR |
| 2026-12-15 | Decomposition tier: Incremental | Classifier recommended Incremental (change_type=feature; 10 Must features; 55 criteria; 9 new components; no parallel markers). Accepted. |
| 2026-12-15 | Model tier: hard | Classifier recommended hard (adr_count=4 (>= 3); high_risks=2; novel_pattern=false). Accepted. |
| 2026-12-15 | Plan approved; spec Ready for /implement | 4 phases, 21 tasks; live validation (T4.3) is owner-run |
| 2026-12-15 | Plan deviation T1.1: the spike traces go into `tests/fixtures/049-live-walks/` redacted, not copied | The raw traces carry test-vault note text (tool results up to 41k chars) and the repo is public. Event shape, types, tool names, structural tool inputs and `parent_tool_use_id` stay; note text, thinking and assistant prose become placeholders. Owner chose redaction |
| 2026-12-15 | Implementation started: Agent Team mode, branch `feature/289-automated-live-walks`, implementers start at `opus` (tier hard) | Suite baseline on 51fbd40e: 12835 passed, 18 skipped, 0 failing |
| 2026-12-15 | Phase 1 complete (T1.1 grader_eval + grade_walk, T1.2 parametrised removal guard, T1.3 walk loader) | Gate on f6030f88: 13029 passed, 18 skipped; 10 failures in `tests/ide_bridge/test_entrypoint_proxy.py` are environmental — the unchanged baseline 51fbd40e fails the same 10 in this sandbox now (git cannot lock the session's host-sessions gitconfig). Node: 339/339. `node --test <dir>/` does not work on Node 22; plan and SDD commands changed to the `*.test.mjs` glob |
| 2026-12-15 | Carry into Phase 3 (environment.mjs / dialogue.mjs) | (1) pass `resolveLinks: true` to the session guard, or link refusal is off; export one shared live-walk session-options object and have `tests/live_walk/session-guard.test.mjs` import it. (2) A `tick` takes its path from the trace (`path_from: doc_path`), so the runner must check at run time that it lies under `100 Inbox/` — the loader cannot. (3) Unscoped grader semantics chosen in T1.1: regex counts sum across turns (`count:N` = walk total); `tool_used`/`tool_order` read turns joined in turn order |
| 2026-12-15 | Phase 1 drift resolved: SDD updated, live-walk guard options exported | Drift check found 0 Contradicts/Missing, 5 WARN. Owner chose "update SDD + export guard": solution.md now records the four guard options and `launch.mjs` under Can Modify, the period formats, `create`/`replace` fields and path rules, the multi-turn grader semantics, and the redacted fixtures; one shared live-walk options object with `resolveLinks: true` is exported so Phase 3 cannot drop the link check. The 10 `ide_bridge` gate failures: owner ran the file outside the sandbox, 14 passed — environmental, confirmed |
| 2026-12-15 | Phase 2 structure: `scripts/lib/live_walk.py` stays the only entry point (ADR-1); its subcommands live in per-task modules `live_walk_snapshot.py` (T2.1), `live_walk_vault.py` (T2.2), `live_walk_install.py` (T2.3), `live_walk_kado.py` (T2.4), `live_walk_checks.py` (T2.5), with tests `tests/test_live_walk_<area>.py` | Nine subcommands in one file would pass the constitution L2 ~300–500 LOC guideline, and parallel implementers in one file would overwrite each other. Order: T2.1 (creates the entry point with stubs) → T2.2 ∥ T2.5 → T2.3 ∥ T2.4 |
| 2026-12-15 | Phase 2 complete: `live_walk.py` with nine subcommands in five modules (T2.1–T2.5), every task through spec and code review | Gate on 916065be: 13367 passed, 18 skipped; the same 10 environmental `ide_bridge` failures as Phase 1, none new. `--help` lists all nine subcommands. Owner state (`~/.tomo/instances.json`, `tomo-instance/`, `tomo-home/`, test vault) hashed with `hash-state` before and after the full suite: unchanged. No `tomo-live-walk-*` leftovers; ruff clean |
| 2026-12-15 | Carry into Phase 3 (Node side) | (1) `python.mjs` runs the helper with the repo's `venv/bin/python` (jsonschema, PyYAML); a missing module still answers one JSON object, exit 2. (2) Temp base: Python `live_walk_common.tmp_base()` mirrors Node `realpathSync(os.tmpdir())`; add a cross-check test on the Node side. (3) `vault-action` tick needs a concrete `path` added by the runner from the trace (`path_from: doc_path`); the inbox rule is enforced again in Python. (4) `probe` worst case ~135 s when the run Kado hangs: subprocess timeout ≈ 180 s. (5) `install` token mode writes `.claude.json` = `{"hasCompletedOnboarding": true}` — unverified inside the container until the T4.3 live run. (6) `scan-secrets` kinds include `env_token_fragment`; unreadable files/folders refuse (exit 2) and must turn the run's verdict into FAIL, not PASS |
| 2026-12-16 | Phase 2 drift resolved: SDD updated, no code change; `--review-block-from` keeps its name | Owner: "update the SDD, no code change". solution.md now records the split helper (`live_walk.py` + `live_walk_common/_snapshot/_vault/_install/_kado/_checks.py`) and its tests, the full exit contract and output fields, `install` without the key on the command line (header written into `.mcp.json`, allowlisted env, scratch HOME in token mode, 300 s timeout, credentials removed on failure, registry name check), the copied review setup (`REVIEW_SETUP_KEYS` + profile, because `setup_present` needs `naming.calendar_patterns` and `review`), vault graders, `scan-secrets` kinds and its exit 2 = FAIL, the tick details and `tmp_base()`. `tests/test_live_walk.py` stays a Phase 3 deliverable as the Node-test wrapper; Phase 3 tasks name the follow-ups |
| 2026-12-16 | Phase 3 complete: Node orchestrator (T3.1–T3.7) | `scripts/live-walk/walk.mjs` + `lib/{deps,python,container,login,dialogue,environment,report,args,run-steps,commands}.mjs`, `tests/live_walk/*.test.mjs` and the pytest wrapper `tests/test_live_walk.py`. Gate: pytest 13379 passed, 18 skipped, plus the same 10 sandbox-only `ide_bridge` failures as the baseline; node 624/624 (live-walk + docs-shots); ruff clean; no change under `tomo/`; no `tomo-live-walk-*` leftovers. Dry run of the spike traces through the real `grade` and `scan-secrets`: PASS, 0.1275 / 0.2141 / 0.3415, no secret hit. Every task had spec and code review; review findings fixed: missing timeoutMs, no procps in the image (timeout now `docker kill`), cost limit after the last turn, end line after the last step, owner-state hash failures, teardown on every path. T3.6's first commit was written before its tests; mutation sweeps stand in for RED-first there |
| 2026-12-16 | Phase 3 deviations decided by the lead | `docker kill <run container>` replaces `pkill` (image has no procps); `scan-secrets --token-env` optional, omitted in fallback login (no sentinel token); `--runs` capped at 20 for cost; owner-state hash in `walk.mjs`/`run-steps.mjs`; login once before the per-run owner-state hash; turn result carries `stdout`, `code`, `spawnError`, `stderr`, `killError` |
| 2026-12-16 | Phase 3 drift resolved: impl + SDD | Owner: "Impl + SDD". Code: `abort_text` in run.json and an indented `abort text:` block in report.md (F4-AC4); host check (macOS, Node ≥ 22, Obsidian with absolute `OBSIDIAN_BIN`) exits 2 before any process; a failed credentials removal or container stop gives FAIL on every path, including a thrown primitive; checkImage names a stopped Docker. SDD 1.1 → 1.3 records all of it plus the deviations above |
| 2026-12-16 | T4.3 live validation: three consecutive PASS (owner-run) | On tree ddee4ffd, `run review-weekly-cold --runs 3`: `PASS review-weekly-cold  4 turns  $0.3610  1.8 min`, `$0.3916  1.7 min`, `$0.4060  1.8 min` (tomo-tmp/live-walks/20261216T120154Z-, T120345Z-, T120524Z-review-weekly-cold); every report: owner state unchanged, no secret in results, all 7 checks ✓ incl. `pass2-read-before-step-6`. Cold Pass 1 $0.2296 / $0.2529 / $0.2641 against the $0.50 KPI (#259). Two defects found and fixed first, each with a reproducing test: install `instance_path` expected without `/instance` (b04d4758; the fakes carried the same error), and English-prose end patterns against a German `review.language` (ddee4ffd). Known limit: `end` = `_review_instructions\.json` would also match a `name-taken` refusal at `set_json`, which a cold walk cannot reach |
| 2026-12-16 | Implementation complete | feature/289-automated-live-walks at 4edbd0b7: scripts/live-walk/ (walk.mjs + lib modules, walk review-weekly-cold), scripts/lib/live_walk*.py + grader_eval.py; T4.3 three consecutive live PASS on ddee4ffd; close-out.md; PR pending |

## Context

Automated live walks: a real model, real Tomo scripts and a real Kado in a throwaway Obsidian, with nobody at the keyboard. Issue #289. Source design and spike result: `docs/XDD/ideas/2026-12-15-automated-live-walks.md`. First consumer: #259 (periodic-review split into reference files).

---
*This file is managed by the xdd-meta skill.*
