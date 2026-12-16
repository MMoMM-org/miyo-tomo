---
title: "Phase 4: First walk, docs and live validation"
status: in_progress
version: "1.0"
phase: 4
---

# Phase 4: First walk, docs and live validation

## Phase Context

**GATE**: Read all referenced files before starting this phase.

**Specification References**:
- `[ref: PRD/Feature 9]`: the first walk
- `[ref: PRD/Success Metrics]`: three consecutive PASS runs, owner state unchanged
- `[ref: SDD/Quality Requirements]`
- `tomo/dot_claude/skills/periodic-review/SKILL.md`, `reference/pass2.md`: the question lines the walk must match
- `docs/XDD/specs/047-review-chunked-read/live-walk.md` R4: the manual shape of this walk

**Key Decisions**:
- Real runs (T4.3) need the owner. They run unsandboxed, and only the owner can unlock the token through `op`. The assistant prepares, waits for the owner's go and reads the report. It never calls `op`.
- Cost is reported, not graded.

**Dependencies**:
- Phases 1 to 3.
- The owner has created `~/.tomo/live-walk/claude-token.ref` (`claude setup-token`, token in 1Password), or accepts the fallback.

---

## Tasks

This phase delivers the first real walk, the documentation, and the live proof that the harness works on the owner's machine.

- [x] **T4.1 Walk `review-weekly-cold`** `[activity: domain-modeling]`

  1. **Prime:**
     - Read the question lines of `periodic-review` (`SKILL.md` step 1 open-review list, step 5; `reference/pass2.md` steps 6 to 9: parse, preview, Deliver).
     - Read the spike traces.
     - Read eval graders `1-no-stage-read-in-main`, `3-agent-calls-typed` and `4-agent-calls-foreground` in `evals/review-no-stage-read/graders/`.

     `[ref: PRD/F9-AC1, F9-AC2, F9-AC3]`
  2. **Test:** the offline grader test runs the walk's graders over these traces:
     - the recorded spike traces;
     - a synthetic Pass 2 trace with a Read of `reference/pass2.md` before the first Pass 2 script call;
     - a mutant without that Read.

     Results: the first two pass, the mutant fails `pass2-read-before-step-6` (RED proof), and the canary passes. The walk file loads (T1.3), and its tick step names at least one item.
  3. **Implement:**
     - `scripts/live-walk/walks/review-weekly-cold.json`: period 2026-W36, no seeds. Steps:
       1. `/review 2026-W36`;
       2. the end of Pass 1;
       3. tick (approve, first section with items, 1 item);
       4. `/review 2026-W36`;
       5. the Pass 2 questions, answered by label;
       6. the delivery line as `end`.

       Limits are sized from the spike and spec 047: `max_turns` 8, `max_cost_usd` 6, `turn_timeout_s` 1500.
     - Graders under `walks/review-weekly-cold/graders/`:
       - `pass2-read-before-step-6` (`tool_order`: Read of `reference/pass2.md` before the first `review-doc.py parse`);
       - `no-stage-read-in-main`, `agent-calls-typed` and `agent-calls-foreground` (copied from the eval case and adapted where they assume the eval fixture weeks);
       - `set-valid`, as a vault check;
       - the canary.

       No cost grader.
  4. **Validate:** pytest, node tests and ruff.
  5. **Success:**
     - Walk and graders exist and are proven offline `[ref: PRD/F9-AC1, F9-AC2]`.
     - Cost is reported without a grader `[ref: PRD/F9-AC3]`.

- [x] **T4.2 Documentation** `[activity: documentation]` `[parallel: true]`

  1. **Prime:** `scripts/docs-shots/README.md` (structure to mirror), `scripts/CLAUDE.md` and `docs/ai/memory/memory.md`, section Critical Documentation. `[ref: SDD/Directory Map]`
  2. **Test:** a doc test asserts that the README names every subcommand of `walk.mjs`, every exit code and the token setup steps. It also asserts that `scripts/CLAUDE.md` lists `live-walk/`, `lib/live_walk.py` and `lib/grader_eval.py`.
  3. **Implement:**
     - `scripts/live-walk/README.md` covers:
       - what a walk is;
       - one-time setup: the `claude setup-token` token in 1Password and the `op://` line in `~/.tomo/live-walk/claude-token.ref`;
       - `snapshot`, `run`, `list`, `--keep` and `--runs`;
       - the walk file and grader format;
       - output and exit codes;
       - what is never touched;
       - what to quote in a close-out.
     - Update `scripts/CLAUDE.md` with the new contents.
     - Add a pointer in `evals/README.md` saying that walk graders use the same format.
  4. **Validate:** pytest.
  5. **Success:** a new maintainer can set up and run a walk from the README alone `[ref: PRD/Feature 2, Feature 3]`.

- [ ] **T4.3 Live validation (owner-run)** `[activity: validate]`

  1. **Prime:** the PRD Success Metrics. Confirm with the owner before starting: the live check costs model time and needs Touch ID and a host terminal.
  2. **Test:** the owner runs these in a host terminal:
     1. `node scripts/live-walk/walk.mjs snapshot`, then confirms `golden.json`: plugin list, excluded items, no working key.
     2. `node scripts/live-walk/walk.mjs run review-weekly-cold --runs 3`.
  3. **Implement:** fix the defects the live runs show. Each fix first gets a test that reproduces it. A walk-definition mismatch (an unexpected question) is a walk fix; a Tomo behaviour defect is reported, not fixed here.
  4. **Validate:**
     - Three consecutive PASS runs on an unchanged tree.
     - Every report says "owner state unchanged".
     - The secret scan is clean.
     - `docker ps` shows no `tomo.live-walk` container afterwards, and no `tomo-live-walk-*` folder remains in the temp dir.
  5. **Success:**
     - The quality KPI is met `[ref: PRD/Success Metrics]`.
     - Owner state is unchanged on every run `[ref: PRD/F2-AC5]`.
     - #259's open questions are answered from the report: was `reference/pass2.md` read, and the Pass 1 cost against $0.50.

- [ ] **T4.4 Final validation and close-out** `[activity: validate]`

  - Run the full suite (`./venv/bin/python -m pytest tests/`), `node --test tests/live_walk/*.test.mjs tests/docs_shots/*.test.mjs` and ruff.
  - Trace every PRD criterion in the table below to the node ids that ran in one pytest invocation, following the close-out practice of specs 041 to 048.
  - Write `docs/XDD/specs/049-automated-live-walks/close-out.md`, quoting the three verdict lines and the results path only.
  - Add the close-out to the Critical Documentation list in `docs/ai/memory/memory.md`.
  - Comment on #259 and #289 with the verdicts.

## Traceability (PRD criterion → task)

| Criteria | Task |
|---|---|
| F1-AC1 to F1-AC7 | T2.1 |
| F2-AC1, F4-AC9 | T2.2 |
| F2-AC2 | T2.4 |
| F2-AC3, F3-AC2, F3-AC3, F8-AC4 | T2.3 (F3-AC3 decision in T3.3) |
| F2-AC4, F5-AC2 | T3.2 |
| F2-AC5 | T2.5 (comparison) + T3.6 (verdict) + T4.3 (live) |
| F2-AC6, F2-AC7, F3-AC4, F11-AC1, F11-AC2 | T3.5 |
| F3-AC1 | T3.3 (env) + T3.2 (argv) |
| F4-AC1, F4-AC8 | T1.3 |
| F4-AC2 to F4-AC5, F5-AC1, F5-AC3 to F5-AC6 | T3.4 |
| F4-AC6, F4-AC7 | T2.4 (action) + T3.4 (dispatch) |
| F6-AC1 to F6-AC3 | T1.1 |
| F6-AC4, F6-AC5, F7-AC4 | T2.5 |
| F7-AC1 to F7-AC3, F7-AC5, F8-AC3, F12-AC1 | T3.6 |
| F8-AC1 | T1.2 |
| F8-AC2 | T3.1 |
| F9-AC1 to F9-AC3 | T4.1 (offline) + T4.3 (live) |
| F10-AC1 | T1.1 to T3.6 (each task's tests) + T4.4 |
| F10-AC2 | T1.2, T2.5, T3.1 (RED proofs) + T4.4 |
