# 049 live-walk fixtures

`turn-1.jsonl` and `turn-2.jsonl` are the two turns of the #289 spike: a weekly
`/review` driven headless with `claude -p --output-format stream-json --verbose`
against a Tomo container on the test vault. Turn 1 runs the skill and stops at a
question (no subagent). Turn 2 answers it and dispatches two subagents, so its
events carry `parent_tool_use_id`.

The raw traces held test-vault text, so these files are redacted. They keep:

- every event, in order, with `type`/`subtype`, the ids (`session_id`, `uuid`,
  `tool_use_id`, `parent_tool_use_id`, `task_id`, `agent_id`), timestamps, usage
  and cost numbers, and the `task_started`/`is_backgrounded` fields;
- every tool call's name and input keys, Bash commands, file paths under the
  instance, and Agent `subagent_type`/`run_in_background`/`description`.

Replaced with numbered markers (`<redacted assistant text 2>`, `<redacted result 1>`, …):
assistant and user text, thinking, tool results, Agent prompts, Write content,
task summaries and the `result` frame's text. The `result` marker differs from
the last assistant text marker, so a test can tell `last_message` from `result`.
Note names under `100 Inbox/` became `<note>.md`. Keys outside the keep list
(the init event's tool, plugin and memory inventories, message diagnostics) were
dropped.

They are test data for `tests/test_049_grader_eval.py`. Do not regenerate them
from a new run without the same redaction.

## `vault/`

A synthetic stand-in for the test vault, for `tests/test_live_walk_snapshot.py`
(T2.1). Every note says "Placeholder"; the secrets are fake and named so
(`kado_00000000-fixture-fake-key-…`, `fixture-fake-bridge-token-…`). It holds
what `snapshot` must keep or drop: five community plugins (the four allowed ones
plus `smart-connections`), `.smart-env/`, `logs/`, `.trash/`,
`.spec-040-archive/`, a `.zip`, review documents and instruction sets in
`100 Inbox` (one nested), inbox notes that must stay, a `workspace.json` with
`2026-Q1 Review.md` open, and dailies 2026-09-01 to 2026-09-12 (the deliberate
gap after the 12th).
