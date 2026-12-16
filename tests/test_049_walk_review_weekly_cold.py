"""test_049_walk_review_weekly_cold.py — the first walk, a cold weekly review (spec 049 T4.1).

Proves offline that the walk `review-weekly-cold` loads through the real Node loader,
ticks at least one item, answers the periodic-review questions by label, and that its
graders grade the way F9-AC2 needs (F9-AC1, F9-AC2):
- the #289 spike traces (Pass 1 only) pass every grader but the Pass 2 one;
- the spike traces plus a synthetic Pass 2 (turns 3 and 4) that Reads
  `reference/pass2.md` before the first `review-doc.py parse` pass every grader;
- a mutant without that Read, or with it after the parse, fails
  `pass2-read-before-step-6` (RED proof);
- the copied eval graders bite on a main-session stage read, an untyped agent call and a
  background agent call, so their `not_contains` is not hollow on these traces.
`set-valid` and the subagent canary are the runner's own checks (run-steps.mjs
`gradeRun`); the canary is `grade_walk`'s `canary`. Cost has no grader (F9-AC3).

The spike fixtures are spaced JSON (re-serialised during redaction); a live turn file is
claude's raw compact stream-json, which the copied regex graders are written for. The
test re-serialises the fixtures compactly before grading.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts" / "lib"))

import grader_eval  # noqa: E402
from grader_eval import grade_walk  # noqa: E402

FIXTURES = REPO / "tests" / "fixtures" / "049-live-walks"
WALKS = REPO / "scripts" / "live-walk" / "walks"
WALK = WALKS / "review-weekly-cold.json"
GRADERS = WALKS / "review-weekly-cold" / "graders"
PROBE = REPO / "tests" / "live_walk" / "walk_probe.mjs"

PASS2_GRADER = "pass2-read-before-step-6"
EXPECTED_GRADERS = {
    PASS2_GRADER,
    "no-stage-read-in-main",
    "agent-calls-typed",
    "agent-calls-foreground",
    "trace-is-compact",
}

INSTANCE = "/home/coder/tomo-instance"
PASS2_DOC = f"{INSTANCE}/.claude/skills/periodic-review/reference/pass2.md"
SESSION = "00000000-0000-4000-8000-000000000049"
STEM = "2026-W36_review"

# Question and closing lines as periodic-review prescribes them (SKILL.md step 1 and 5,
# reference/pass2.md steps 7 and 8), with content lines above them.
END_OF_PASS_1 = (
    "Wrote 100 Inbox/2026-W36 Review.md.\n"
    "Edit the document in Obsidian, tick `- [x] Approved` and run `/review` again."
)
OPEN_REVIEW_QUESTION = (
    "2026-W36 week open\n1 Continue · 2 Start over · 3 Discard · 4 Abort"
)
DELIVER_QUESTION = "A change is made by editing the document and running /review again.\n1 Deliver · 2 Abort"
DELIVERED = (
    "Review delivered.\n\n"
    "- **target:** `Calendar/2026-W36.md` (new note)\n"
    "- **Instruction Set (JSON):** `100 Inbox/2026-W36_review_instructions.json`\n\n"
    "Next: review and apply the instruction set in Hashi, or by hand with the readable instructions."
)
# The vault's review.language is German: Tomo's own sentences are translated, the
# option labels and the backticked tokens are literal.
END_OF_PASS_1_DE = (
    "Bearbeite das Dokument in Obsidian, hake `- [x] Approved` an und starte danach `/review` erneut."
)
DELIVERED_DE = (
    "Die Review ist geliefert.\n\n"
    "- **target:** `Calendar/2026-W36.md` (neue Notiz)\n"
    "- **place:** vor `Overview`, Ebene 2\n"
    "- **Instruction Set (JSON):** `100 Inbox/2026-W36_review_instructions.json`\n"
    "- **Instruction Set (lesbar):** `100 Inbox/2026-W36_review_instructions.md`\n"
    "- **Neue Notiz im Inbox:** `100 Inbox/2026-W36.md`\n\n"
    "Nächster Schritt: Prüfe und wende das Instruction Set in Hashi an, oder von Hand mit den lesbaren Anweisungen.\n\n"
    "Das Template enthält Templater-Code. Die lesbaren Anweisungen sagen, dass Templater nach dem Verschieben ausgeführt werden soll."
)


# --- the walk through the real Node loader -----------------------------------------


def probe(probes: list[dict] | None = None) -> dict:
    done = subprocess.run(
        ["node", str(PROBE), str(WALK), str(WALKS), json.dumps(probes or [])],
        capture_output=True,
        text=True,
        check=True,
        cwd=REPO,
    )
    return json.loads(done.stdout)


@pytest.fixture(scope="module")
def walk() -> dict:
    out = probe()
    assert "error" not in out, out
    return out["walk"]


def steps_of(walk: dict, kind: str) -> list[tuple[int, dict]]:
    return [(i, s) for i, s in enumerate(walk["steps"]) if s["kind"] == kind]


def test_walk_loads_with_period_limits_and_no_seed(walk):
    assert walk["name"] == "review-weekly-cold"
    assert walk["period"] == "2026-W36"
    assert walk["seed"] == []
    assert walk["limits"] == {"max_turns": 8, "max_cost_usd": 6, "turn_timeout_s": 1500}


def test_walk_step_shape(walk):
    kinds = [s["kind"] for s in walk["steps"]]
    assert kinds == ["send", "expect_end_of_pass", "vault", "send", "answer", "answer"]
    assert [s["send"] for _, s in steps_of(walk, "send")] == ["/review 2026-W36"] * 2


def test_tick_approves_and_names_at_least_one_item(walk):
    ((_, step),) = steps_of(walk, "vault")
    tick = step["vault"]["tick"]
    assert tick["path_from"] == "doc_path"
    assert tick["approve"] is True
    assert tick["sections"] == "first-with-items"
    assert tick["items"] >= 1


def test_list_names_the_walk(walk):
    out = probe()
    assert "review-weekly-cold  2026-W36  6 steps" in out["list"]


def test_questions_are_answered_by_label(walk):
    (open_q, deliver_q) = [i for i, _ in steps_of(walk, "answer")]
    (end_of_pass,) = [i for i, _ in steps_of(walk, "expect_end_of_pass")]
    out = probe(
        [
            {"kind": "end_of_pass", "step": end_of_pass, "text": END_OF_PASS_1},
            {"kind": "answer", "step": open_q, "text": OPEN_REVIEW_QUESTION},
            {"kind": "answer", "step": deliver_q, "text": DELIVER_QUESTION},
            {"kind": "end", "text": DELIVERED},
            # Renumbered options still resolve by label.
            {
                "kind": "answer",
                "step": open_q,
                "text": "1 Replace with the new read · 2 Continue · 3 Start over · 4 Discard · 5 Abort",
            },
            # The wrong question is not taken for the expected one.
            {"kind": "answer", "step": deliver_q, "text": OPEN_REVIEW_QUESTION},
            {"kind": "end", "text": DELIVER_QUESTION},
            {"kind": "end_of_pass", "step": end_of_pass, "text": OPEN_REVIEW_QUESTION},
        ]
    )
    got = out["probes"]
    assert got[0] == {"matched": True}
    assert got[1] == {"send": "1"}
    assert got[2] == {"send": "1"}
    assert got[3] == {"matched": True}
    assert got[4] == {"send": "2"}
    assert got[5]["abort"]["reason"] == "unexpected question"
    assert got[6] == {"matched": False}
    assert got[7] == {"matched": False}


def test_end_patterns_do_not_depend_on_the_review_language(walk):
    (end_of_pass,) = [i for i, _ in steps_of(walk, "expect_end_of_pass")]
    out = probe(
        [
            {"kind": "end_of_pass", "step": end_of_pass, "text": END_OF_PASS_1_DE},
            {"kind": "end_of_pass", "step": end_of_pass, "text": END_OF_PASS_1},
            {"kind": "end", "text": DELIVERED_DE},
            {"kind": "end", "text": DELIVERED},
            {"kind": "end", "text": OPEN_REVIEW_QUESTION},
            {"kind": "end", "text": DELIVER_QUESTION},
        ]
    )
    assert out["probes"] == [{"matched": m} for m in (True, True, True, True, False, False)]


# --- graders over the spike and a synthetic Pass 2 -----------------------------------


def compact(path: Path) -> str:
    return "".join(
        json.dumps(json.loads(line), ensure_ascii=False, separators=(",", ":")) + "\n"
        for line in path.read_text(encoding="utf-8").splitlines()
    )


def assistant_tool(
    n: int, name: str, tool_input: dict, parent: str | None = None
) -> dict:
    return {
        "type": "assistant",
        "message": {
            "model": "claude-sonnet-5-5",
            "id": f"msg_synthetic_{n}",
            "type": "message",
            "role": "assistant",
            "content": [
                {
                    "type": "tool_use",
                    "id": f"toolu_synthetic_{n}",
                    "name": name,
                    "input": tool_input,
                }
            ],
        },
        "parent_tool_use_id": parent,
        "session_id": SESSION,
    }


def tool_result(n: int, content: str, parent: str | None = None) -> dict:
    return {
        "type": "user",
        "message": {
            "role": "user",
            "content": [
                {
                    "type": "tool_result",
                    "tool_use_id": f"toolu_synthetic_{n}",
                    "content": content,
                }
            ],
        },
        "parent_tool_use_id": parent,
        "session_id": SESSION,
    }


def assistant_text(n: int, text: str) -> dict:
    return {
        "type": "assistant",
        "message": {
            "model": "claude-sonnet-5-5",
            "id": f"msg_text_{n}",
            "type": "message",
            "role": "assistant",
            "content": [{"type": "text", "text": text}],
        },
        "parent_tool_use_id": None,
        "session_id": SESSION,
    }


def result(text: str, cost: float) -> dict:
    return {
        "type": "result",
        "subtype": "success",
        "is_error": False,
        "result": text,
        "total_cost_usd": cost,
        "session_id": SESSION,
    }


def bash(n: int, command: str) -> list[dict]:
    return [
        assistant_tool(n, "Bash", {"command": command}),
        tool_result(n, '{"status": "ok"}'),
    ]


def read_pass2(n: int) -> list[dict]:
    return [
        assistant_tool(n, "Read", {"file_path": PASS2_DOC}),
        tool_result(n, "<pass2 steps>"),
    ]


def pass2_turn_3(
    read_at: str | None = "before", extra: list[dict] | None = None
) -> list[dict]:
    """Turn 3: Continue answered; step 6 parse, step 7 preview, the Deliver question."""
    events = [{"type": "system", "subtype": "init", "session_id": SESSION}]
    if read_at == "before":
        events += read_pass2(101)
    events += bash(102, f"python3 scripts/review-doc.py parse --stem {STEM}")
    if read_at == "after":
        events += read_pass2(101)
    events += bash(103, f"python3 scripts/review-instructions.py preview --stem {STEM}")
    events += extra or []
    events += [assistant_text(104, DELIVER_QUESTION), result(DELIVER_QUESTION, 0.6)]
    return events


def pass2_turn_4() -> list[dict]:
    """Turn 4: Deliver answered; step 8 deliver and the closing line."""
    events = [{"type": "system", "subtype": "init", "session_id": SESSION}]
    events += bash(201, f"python3 scripts/review-instructions.py deliver --stem {STEM}")
    events += [assistant_text(202, DELIVERED), result(DELIVERED, 0.8)]
    return events


def write_turns(
    directory: Path, synthetic: dict[int, list[dict]] | None = None
) -> list[Path]:
    directory.mkdir(parents=True, exist_ok=True)
    paths = []
    for n in (1, 2):
        path = directory / f"turn-{n}.jsonl"
        path.write_text(compact(FIXTURES / f"turn-{n}.jsonl"), encoding="utf-8")
        paths.append(path)
    for n, events in (synthetic or {}).items():
        path = directory / f"turn-{n}.jsonl"
        path.write_text(
            "".join(
                json.dumps(e, ensure_ascii=False, separators=(",", ":")) + "\n"
                for e in events
            ),
            encoding="utf-8",
        )
        paths.append(path)
    return paths


def outcomes(report: dict) -> dict[str, bool]:
    return {r["name"]: r["passed"] for r in report["results"]}


def test_graders_are_the_transcript_graders_and_no_cost_grader(tmp_path):
    report = grade_walk(write_turns(tmp_path), GRADERS)
    assert set(outcomes(report)) == EXPECTED_GRADERS
    assert all(r["turn"] is None for r in report["results"])
    for path in GRADERS.glob("*.md"):
        assert "cost" not in path.read_text(encoding="utf-8").lower(), path.name


def test_spike_traces_pass_all_but_the_pass2_grader(tmp_path):
    """The spike stopped after Pass 1: no pass2.md Read and no parse, so tool_order has
    neither side and fails; every other grader and the canary pass."""
    report = grade_walk(write_turns(tmp_path), GRADERS)
    got = outcomes(report)
    assert got.pop(PASS2_GRADER) is False
    assert all(got.values()), report
    assert report["canary"] is True


def test_spaced_trace_fails_the_compact_guard(tmp_path):
    """RED proof for `trace-is-compact`: on the raw spaced fixtures the three copied
    not_contains graders pass whatever the trace holds; the guard fails the run."""
    turns = []
    for n in (1, 2):
        path = tmp_path / f"turn-{n}.jsonl"
        path.write_bytes((FIXTURES / f"turn-{n}.jsonl").read_bytes())
        turns.append(path)
    assert '"type": "assistant"' in turns[1].read_text(encoding="utf-8")
    got = outcomes(grade_walk(turns, GRADERS))
    assert got["trace-is-compact"] is False
    for vacuous in (
        "no-stage-read-in-main",
        "agent-calls-typed",
        "agent-calls-foreground",
    ):
        assert got[vacuous] is True


def test_spike_plus_synthetic_pass2_passes_every_grader(tmp_path):
    turns = write_turns(tmp_path, {3: pass2_turn_3(), 4: pass2_turn_4()})
    report = grade_walk(turns, GRADERS)
    assert set(outcomes(report)) == EXPECTED_GRADERS
    assert all(outcomes(report).values()), report
    assert report["canary"] is True


@pytest.mark.parametrize(
    "read_at", [None, "after"], ids=["no-read", "read-after-parse"]
)
def test_mutant_without_the_read_before_parse_fails_the_pass2_grader(tmp_path, read_at):
    turns = write_turns(tmp_path, {3: pass2_turn_3(read_at=read_at), 4: pass2_turn_4()})
    got = outcomes(grade_walk(turns, GRADERS))
    assert got.pop(PASS2_GRADER) is False
    assert all(got.values())


STAGE_DAY = f"{INSTANCE}/tomo-tmp/review/{STEM}/days/2026-09-01.json"


@pytest.mark.parametrize(
    ("grader", "extra"),
    [
        (
            "no-stage-read-in-main",
            [
                assistant_tool(301, "Read", {"file_path": STAGE_DAY}),
                tool_result(301, "<day>"),
            ],
        ),
        (
            "agent-calls-typed",
            [
                assistant_tool(
                    302,
                    "Agent",
                    {"run_in_background": False, "description": "x", "prompt": "<p>"},
                ),
                tool_result(302, "done"),
            ],
        ),
        (
            "agent-calls-foreground",
            [
                assistant_tool(
                    303,
                    "Agent",
                    {
                        "subagent_type": "review-digester",
                        "run_in_background": True,
                        "description": "x",
                        "prompt": "<p>",
                    },
                ),
                tool_result(303, "started"),
            ],
        ),
    ],
)
def test_copied_graders_bite_on_compact_traces(tmp_path, grader, extra):
    turns = write_turns(tmp_path, {3: pass2_turn_3(extra=extra), 4: pass2_turn_4()})
    got = outcomes(grade_walk(turns, GRADERS))
    assert got.pop(grader) is False
    assert all(got.values())


def test_a_subagent_stage_read_is_not_a_main_session_read(tmp_path):
    extra = [
        assistant_tool(
            304, "Read", {"file_path": STAGE_DAY}, parent="toolu_synthetic_999"
        ),
        tool_result(304, "<day>", parent="toolu_synthetic_999"),
    ]
    turns = write_turns(tmp_path, {3: pass2_turn_3(extra=extra), 4: pass2_turn_4()})
    assert outcomes(grade_walk(turns, GRADERS))["no-stage-read-in-main"] is True


def test_grader_regexes_stay_in_the_js_subset():
    for path in sorted(GRADERS.glob("*.md")):
        grader = grader_eval.load_grader(path)
        for pattern in grader_eval.grader_regexes(grader):
            assert grader_eval.js_subset_violations(pattern) == [], path.name


EVAL_GRADERS = REPO / "evals" / "review-no-stage-read" / "graders"
COPIED = {
    "no-stage-read-in-main": "1-no-stage-read-in-main",
    "agent-calls-typed": "3-agent-calls-typed",
    "agent-calls-foreground": "4-agent-calls-foreground",
}


def pattern_lines(path: Path) -> list[str]:
    return [
        line
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.lstrip().startswith(("pattern:", "input_match:"))
    ]


@pytest.mark.parametrize(("walk_name", "eval_name"), sorted(COPIED.items()))
def test_copied_graders_keep_the_eval_patterns(walk_name, eval_name):
    copied = pattern_lines(GRADERS / f"{walk_name}.md")
    assert copied, walk_name
    assert copied == pattern_lines(EVAL_GRADERS / f"{eval_name}.md")
