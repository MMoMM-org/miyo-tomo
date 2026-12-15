"""test_049_grader_eval.py — the shared grader evaluator for live walks (spec 049, T1.1).

Proves that scripts/lib/grader_eval.py grades walk traces the way the offline eval
grader does (F6-AC1), scopes a grader to one turn or aggregates across turns (F6-AC2),
and fails its subagent canary on a trace that shows no subagent event (F6-AC3).
Fixtures: tests/fixtures/049-live-walks/turn-{1,2}.jsonl, the #289 spike traces with
all prose redacted (README there).
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts" / "lib"))

import grader_eval  # noqa: E402
from grader_eval import evaluate, grade_walk, grader_files, last_message  # noqa: E402

FIXTURES = REPO / "tests" / "fixtures" / "049-live-walks"
TURN_1 = FIXTURES / "turn-1.jsonl"
TURN_2 = FIXTURES / "turn-2.jsonl"

# Present in exactly one fixture each (asserted in test_fixture_markers_are_one_sided).
ONLY_TURN_1 = r"review-session\.py start"
ONLY_TURN_2 = r"review-digester"
IN_NEITHER = r"no-such-marker-anywhere"


def write_grader(directory: Path, name: str, **frontmatter) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    lines = [f"{key}: {json.dumps(value)}" for key, value in frontmatter.items()]
    path = directory / f"{name}.md"
    path.write_text("---\n" + "\n".join(lines) + "\n---\nbody\n", encoding="utf-8")
    return path


def result_of(report: dict, name: str) -> dict:
    (found,) = [r for r in report["results"] if r["name"] == name]
    return found


def regex(pattern: str, match: str, **extra) -> dict:
    return {"type": "regex", "target": "trace", "match": match, "pattern": pattern, **extra}


# --- the move: one module, re-exported -------------------------------------------


def test_shim_is_the_moved_module():
    import grader_patterns

    assert grader_patterns.evaluate is grader_eval.evaluate
    assert grader_patterns._apply_match is grader_eval._apply_match
    assert grader_patterns.FIXTURES_DIR == grader_eval.FIXTURES_DIR


def test_repo_root_lookup_replaces_eval_kit():
    assert grader_eval.REPO == REPO
    assert grader_eval.EVALS == REPO / "evals"
    source = (REPO / "scripts" / "lib" / "grader_eval.py").read_text(encoding="utf-8")
    assert "eval_kit" not in source


def test_fixture_markers_are_one_sided():
    one, two = TURN_1.read_text(encoding="utf-8"), TURN_2.read_text(encoding="utf-8")
    assert re.search(ONLY_TURN_1, one) and not re.search(ONLY_TURN_1, two)
    assert re.search(ONLY_TURN_2, two) and not re.search(ONLY_TURN_2, one)


# --- F6-AC1: same result as the offline grader -----------------------------------


def test_parity_has_graders():
    """An empty grader list would turn the parity test into a silent skip."""
    assert len(grader_files()) > 0


@pytest.mark.parametrize("trace_file", [TURN_1, TURN_2], ids=["turn-1", "turn-2"])
@pytest.mark.parametrize("grader_file", grader_files(), ids=lambda p: f"{p.parent.parent.name}/{p.stem}")
def test_walk_grade_matches_offline_grader(tmp_path, grader_file, trace_file):
    """Every grader the eval suite ships, scoped to one turn, gives evaluate()'s result."""
    graders = tmp_path / "graders"
    graders.mkdir()
    turn = int(trace_file.stem.split("-")[1])
    text = grader_file.read_text(encoding="utf-8")
    scoped = text.replace("---\n", f"---\nturn: {turn}\n", 1)
    (graders / grader_file.name).write_text(scoped, encoding="utf-8")

    report = grade_walk([TURN_1, TURN_2], graders)
    expected = evaluate(grader_eval.load_grader(grader_file), trace_file.read_text(encoding="utf-8"))

    got = result_of(report, grader_file.stem)
    assert got["passed"] is expected.passed
    assert got["turn"] == turn
    assert got["detail"] == f"count={expected.count}"


# --- F6-AC2: turn scoping and aggregation ----------------------------------------


@pytest.mark.parametrize(
    ("turn", "pattern", "passed"),
    [(1, ONLY_TURN_1, True), (2, ONLY_TURN_1, False), (1, ONLY_TURN_2, False), (2, ONLY_TURN_2, True)],
)
def test_turn_scopes_a_grader_to_that_turn(tmp_path, turn, pattern, passed):
    write_grader(tmp_path, "scoped", turn=turn, **regex(pattern, "contains"))
    got = result_of(grade_walk([TURN_1, TURN_2], tmp_path), "scoped")
    assert got["passed"] is passed
    assert got["turn"] == turn


def test_turn_with_no_trace_fails(tmp_path):
    write_grader(tmp_path, "missing", turn=3, **regex(IN_NEITHER, "not_contains"))
    got = result_of(grade_walk([TURN_1, TURN_2], tmp_path), "missing")
    assert got["passed"] is False
    assert "turn 3" in got["detail"]


@pytest.mark.parametrize(
    ("pattern", "passed"),
    [(IN_NEITHER, True), (ONLY_TURN_1, False), (ONLY_TURN_2, False)],
    ids=["no-turn-matches", "first-turn-matches", "last-turn-matches"],
)
def test_unscoped_not_contains_needs_every_turn(tmp_path, pattern, passed):
    write_grader(tmp_path, "never", **regex(pattern, "not_contains"))
    got = result_of(grade_walk([TURN_1, TURN_2], tmp_path), "never")
    assert got["passed"] is passed
    assert got["turn"] is None


@pytest.mark.parametrize(
    ("pattern", "passed"),
    [(IN_NEITHER, False), (ONLY_TURN_1, True), (ONLY_TURN_2, True)],
    ids=["no-turn-matches", "first-turn-matches", "last-turn-matches"],
)
def test_unscoped_contains_needs_any_turn(tmp_path, pattern, passed):
    write_grader(tmp_path, "some", **regex(pattern, "contains"))
    got = result_of(grade_walk([TURN_1, TURN_2], tmp_path), "some")
    assert got["passed"] is passed


def test_unscoped_last_message_is_read_per_turn(tmp_path):
    """Each turn's own last message counts, not only the final turn's."""
    write_grader(tmp_path, "first", target="last_message", match="contains",
                 type="regex", pattern=r"<redacted assistant text 1>")
    write_grader(tmp_path, "never", target="last_message", match="not_contains",
                 type="regex", pattern=r"<redacted assistant text 1>")
    report = grade_walk([TURN_1, TURN_2], tmp_path)
    # turn-1's last text is marker 1; turn-2's is marker 2 (marker 1 is earlier there).
    assert result_of(report, "first")["passed"] is True
    assert result_of(report, "never")["passed"] is False


TOOL_USE = r'"type": "tool_use"'


def per_turn_count(pattern: str) -> tuple[int, int]:
    return tuple(len(re.findall(pattern, t.read_text(encoding="utf-8"))) for t in (TURN_1, TURN_2))


def test_unscoped_count_is_the_walk_total(tmp_path):
    one, two = per_turn_count(TOOL_USE)
    assert len({one, two, one + two}) == 3 and one and two
    write_grader(tmp_path, "total", **regex(TOOL_USE, f"count:{one + two}"))
    write_grader(tmp_path, "turn-2-only", **regex(TOOL_USE, f"count:{two}"))
    write_grader(tmp_path, "turn-1-only", **regex(TOOL_USE, f"count:{one}"))
    report = grade_walk([TURN_1, TURN_2], tmp_path)
    assert result_of(report, "total")["passed"] is True
    assert result_of(report, "turn-2-only")["passed"] is False
    assert result_of(report, "turn-1-only")["passed"] is False


def test_scoped_detail_reports_that_turns_count(tmp_path):
    """The parity test's detail check sees only zero counts on these fixtures; this pins
    a non-zero one."""
    one, two = per_turn_count(TOOL_USE)
    write_grader(tmp_path, "t1", turn=1, **regex(TOOL_USE, "contains"))
    write_grader(tmp_path, "t2", turn=2, **regex(TOOL_USE, "contains"))
    report = grade_walk([TURN_1, TURN_2], tmp_path)
    assert result_of(report, "t1")["detail"] == f"count={one}"
    assert result_of(report, "t2")["detail"] == f"count={two}"


def test_unscoped_last_message_count_sums_each_turns_last_text(tmp_path):
    """Each turn has one last text (markers 1 and 2): the walk total is 2, not the
    final turn's 1."""
    for name, count in (("two", 2), ("one", 1)):
        write_grader(tmp_path, name, type="regex", target="last_message",
                     match=f"count:{count}", pattern=r"<redacted assistant text \d>")
    report = grade_walk([TURN_1, TURN_2], tmp_path)
    assert result_of(report, "two")["passed"] is True
    assert result_of(report, "one")["passed"] is False


@pytest.mark.parametrize("turn", ["abc", 0, "1", True, -1], ids=["abc", "zero", "string-1", "true", "negative"])
def test_turn_must_be_a_positive_integer(tmp_path, turn):
    write_grader(tmp_path, "bad", turn=turn, **regex(IN_NEITHER, "not_contains"))
    with pytest.raises(ValueError, match="turn must be a positive integer"):
        grade_walk([TURN_1, TURN_2], tmp_path)


def test_duplicate_turn_numbers_are_refused(tmp_path):
    other = tmp_path / "other" / "turn-1.jsonl"
    other.parent.mkdir()
    other.write_text(TURN_2.read_text(encoding="utf-8"), encoding="utf-8")
    with pytest.raises(ValueError, match="turn 1"):
        grade_walk([TURN_1, other], tmp_path)


def test_unscoped_tool_used_counts_across_turns(tmp_path):
    turn_1 = TURN_1.read_text(encoding="utf-8")
    turn_2 = TURN_2.read_text(encoding="utf-8")
    bash = sum(1 for u in grader_eval.tool_uses(turn_1) + grader_eval.tool_uses(turn_2) if u.name == "Bash")
    write_grader(tmp_path, "exact", type="tool_used", tool="Bash", min=bash, max=bash)
    write_grader(tmp_path, "one-short", type="tool_used", tool="Bash", min=bash + 1)
    report = grade_walk([TURN_1, TURN_2], tmp_path)
    assert result_of(report, "exact")["passed"] is True
    assert result_of(report, "one-short")["passed"] is False


def test_turns_are_ordered_by_number_not_argument_order(tmp_path):
    """tool_order across turns reads turn 1 before turn 2 whatever order the files come in."""
    write_grader(tmp_path, "order", type="tool_order", before="Skill", after="Agent")
    report = grade_walk([TURN_2, TURN_1], tmp_path)
    assert result_of(report, "order")["passed"] is True


def test_non_grader_files_are_ignored(tmp_path):
    (tmp_path / "README.md").write_text("# notes\n", encoding="utf-8")
    write_grader(tmp_path, "real", **regex(IN_NEITHER, "not_contains"))
    report = grade_walk([TURN_1], tmp_path)
    assert [r["name"] for r in report["results"]] == ["real"]


def test_unparsable_turn_file_name_is_refused(tmp_path):
    odd = tmp_path / "trace.jsonl"
    odd.write_text(TURN_1.read_text(encoding="utf-8"), encoding="utf-8")
    with pytest.raises(ValueError, match="turn-<n>"):
        grade_walk([odd], tmp_path)


# --- F6-AC3: the subagent canary --------------------------------------------------


def test_canary_fails_without_any_subagent_event(tmp_path):
    report = grade_walk([TURN_1], tmp_path)
    assert report["canary"] is False


def test_canary_passes_on_the_spike_turn_2(tmp_path):
    assert grade_walk([TURN_2], tmp_path)["canary"] is True
    assert grade_walk([TURN_1, TURN_2], tmp_path)["canary"] is True


def test_canary_fails_when_turn_2_loses_its_subagent_events(tmp_path):
    """The same trace with parent_tool_use_id nulled everywhere: the canary must go red."""
    blind = tmp_path / "turns" / "turn-2.jsonl"
    blind.parent.mkdir()
    lines = []
    for line in TURN_2.read_text(encoding="utf-8").splitlines():
        event = json.loads(line)
        if "parent_tool_use_id" in event:
            event["parent_tool_use_id"] = None
        lines.append(json.dumps(event))
    blind.write_text("\n".join(lines) + "\n", encoding="utf-8")
    graders = tmp_path / "graders"
    graders.mkdir()
    assert grade_walk([blind], graders)["canary"] is False


# --- last_message is the last assistant text, not the result frame ---------------


def test_last_message_is_last_assistant_text_not_result():
    trace = TURN_2.read_text(encoding="utf-8")
    result_text = json.loads(trace.splitlines()[-1])["result"]
    assert last_message(trace) == "<redacted assistant text 2>"
    assert result_text == "<redacted result 1>"
    assert last_message(trace) != result_text


def test_last_message_grader_does_not_read_the_result_frame(tmp_path):
    write_grader(tmp_path, "result", turn=2, type="regex", target="last_message",
                 match="contains", pattern=r"redacted result")
    write_grader(tmp_path, "text", turn=2, type="regex", target="last_message",
                 match="contains", pattern=r"redacted assistant text 2")
    report = grade_walk([TURN_1, TURN_2], tmp_path)
    assert result_of(report, "result")["passed"] is False
    assert result_of(report, "text")["passed"] is True
