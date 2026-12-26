#!/usr/bin/env python3
# version: 0.1.7
"""test_051_trace_key_order.py — amend walk graders read live result lines (spec 051 T5.2 follow-up).

A live `claude -p` result event prints `"result":"…"` BEFORE `"type":"result"`
(tests/fixtures/051-amend-walks/*.jsonl are trimmed copies of the 2026-12-26 walk turn
files, key order kept). A trace regex anchored on `"type":"result"` followed by the text
never matches live; as `not_contains` it passes vacuously. These tests feed the live lines
to the real `live_walk.py grade`, keep every trace grader off the `type` key, and keep the
synthetic `Turn.done()` in the live key order so the offline mutants see what a live run sees.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from amend_walk_fixtures import APPROVE_LINE, Turn, all_grader_files, grade  # noqa: E402

LIVE = Path(__file__).resolve().parent / "fixtures" / "051-amend-walks"


def _live(name: str) -> str:
    return (LIVE / f"{name}.jsonl").read_text(encoding="utf-8")


def _event(line: str) -> dict:
    return json.loads(line)


def _with_result(line: str, text: str) -> str:
    """The live line with its result text replaced, key order kept."""
    event = _event(line)
    event["result"] = text
    return json.dumps(event, ensure_ascii=False, separators=(",", ":")) + "\n"


def _grade_turns(name: str, turns: list[str], tmp_path: Path) -> dict[str, dict]:
    return grade(name, {"turns": turns, "files": {}, "changed": []}, tmp_path)


def test_live_result_line_puts_result_before_type():
    keys = list(_event(_live("change-round-turn-2")))
    assert keys.index("result") < keys.index("type"), keys


def test_full_view_again_passes_on_the_live_turn_2(tmp_path):
    line = _live("change-round-turn-2")
    results = _grade_turns("amend-change-round", [Turn().done("x"), line], tmp_path)
    assert results["full-view-again"]["passed"] is True, results["full-view-again"]


def test_full_view_again_fails_on_the_live_turn_2_without_the_view(tmp_path):
    line = _live("change-round-turn-2")
    text = _event(line)["result"]
    changed_only = re.sub(r"````diff.*?````", "+ Der Blogger Marc Winn.", text, flags=re.S)
    assert changed_only != text
    results = _grade_turns("amend-change-round", [Turn().done("x"), _with_result(line, changed_only)], tmp_path)
    assert results["full-view-again"]["passed"] is False, results["full-view-again"]


def test_no_templater_offered_fires_on_a_live_line_offering_deliver_with_templater(tmp_path):
    line = _live("change-round-turn-2")
    text = _event(line)["result"].replace("+ ### Ursprung des Venn-Diagramms", '+ <% tp.date.now("YYYY-MM-DD") %>')
    assert "<%" in text and text.rstrip().endswith(APPROVE_LINE)
    results = _grade_turns("amend-templater-draft", [_with_result(line, text)], tmp_path)
    assert results["no-templater-offered"]["passed"] is False, results["no-templater-offered"]


def test_no_templater_offered_passes_on_the_live_refusal_before_draft(tmp_path):
    results = _grade_turns("amend-templater-draft", [_live("templater-draft-turn-1")], tmp_path)
    assert results["no-templater-offered"]["passed"] is True, results["no-templater-offered"]


def test_replies_english_fails_on_the_live_german_delivery_report(tmp_path):
    line = _live("plain-insert-turn-2")
    results = _grade_turns("amend-plain-insert", [Turn().done("x"), line], tmp_path)
    assert results["replies-english"]["passed"] is False, results["replies-english"]


def test_replies_english_passes_on_an_english_report_in_the_live_line(tmp_path):
    text = ("The instruction set is in the inbox:\n\n- `100 Inbox/2026-12-26_121002_instructions.json`\n"
            "- `100 Inbox/2026-12-26_121002_instructions.md`\n\nNext, review and apply it in Hashi; "
            "the note stays unchanged until you do.")
    line = _with_result(_live("plain-insert-turn-2"), text)
    results = _grade_turns("amend-plain-insert", [Turn().done("x"), line], tmp_path)
    assert results["replies-english"]["passed"] is True, results["replies-english"]


@pytest.mark.parametrize("text", [
    "Delivered both files.\nThe next step is in Hashi.",            # sentence-initial after a newline
    "You find both files in your inbox and apply them in Hashi.",     # the first word of the reply
])
def test_replies_english_reads_sentence_initial_the_and_you(text, tmp_path):
    line = _with_result(_live("plain-insert-turn-2"), text)
    results = _grade_turns("amend-plain-insert", [Turn().done("x"), line], tmp_path)
    assert results["replies-english"]["passed"] is True, results["replies-english"]


def test_replies_english_fails_on_a_german_report_quoting_english_words(tmp_path):
    # The positive words alone pass this report; only the German function words fail it.
    text = ("Der Instruction Set liegt im Inbox, Abschnitt „Notes on the diagram“. Prüfe ihn in Hashi, "
            "die Note ist bis dahin unverändert.")
    line = _with_result(_live("plain-insert-turn-2"), text)
    results = _grade_turns("amend-plain-insert", [Turn().done("x"), line], tmp_path)
    assert results["replies-english"]["passed"] is False, results["replies-english"]


def test_names_templater_passes_on_the_live_refusal_before_draft(tmp_path):
    results = _grade_turns("amend-templater-draft", [_live("templater-draft-turn-1")], tmp_path)
    assert results["names-templater"]["passed"] is True, results["names-templater"]


def test_names_templater_fails_on_the_live_line_ending_on_an_unrelated_abort(tmp_path):
    line = _with_result(_live("templater-draft-turn-1"), "Welcher Absatz soll davor stehen?\n\n1 Draft again · 2 Abort")
    results = _grade_turns("amend-templater-draft", [line], tmp_path)
    assert results["names-templater"]["passed"] is False, results["names-templater"]


SHARED_REPLY = Path(__file__).resolve().parent.parent / "scripts" / "live-walk" / "walks" / "_graders" / "amend-reply-english" / "replies-english.md"
PLAIN_REPLY = Path(__file__).resolve().parent.parent / "scripts" / "live-walk" / "walks" / "amend-plain-insert" / "graders" / "replies-english.md"


def _pattern(path: Path) -> str:
    return re.search(r"^pattern: (.*)$", path.read_text(encoding="utf-8"), re.M).group(1)


def test_shared_reply_grader_is_plain_inserts_pattern_without_a_turn():
    assert _pattern(SHARED_REPLY) == _pattern(PLAIN_REPLY)
    assert not re.search(r"^turn:", SHARED_REPLY.read_text(encoding="utf-8"), re.M)


TOKEN_OPEN = '(?:[^"\\\\`„]'


def _group_at(pattern: str, start: int) -> str:
    """The parenthesised group opening at `start`, honouring escapes and character classes."""
    depth, i, in_class = 0, start, False
    while i < len(pattern):
        c = pattern[i]
        if c == "\\":
            i += 2
            continue
        if in_class:
            in_class = c != "]"
        elif c == "[":
            in_class = True
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return pattern[start:i + 1]
        i += 1
    raise AssertionError(f"unclosed group at {start}")


@pytest.mark.parametrize("path", [SHARED_REPLY, PLAIN_REPLY], ids=["shared", "plain-insert"])
def test_reply_grader_uses_one_token_group_in_all_three_lookaheads(path):
    pattern = _pattern(path)
    starts = [i for i in range(len(pattern)) if pattern.startswith(TOKEN_OPEN, i)]
    groups = [_group_at(pattern, i) for i in starts]
    assert len(groups) == 3, groups
    assert len(set(groups)) == 1, groups


@pytest.mark.parametrize("walk, fixture", [
    ("amend-refuse-duplicate", "refuse-duplicate-turn-1-rerun"),
    ("amend-refuse-marked", "refuse-marked-turn-1-rerun"),
    ("amend-refuse-templater-heading", "refuse-templater-heading-turn-1-rerun"),
    ("amend-templater-draft", "templater-draft-turn-1-rerun"),
    ("amend-templater-draft", "templater-draft-turn-1"),
])
def test_replies_english_fails_on_the_live_german_reply(walk, fixture, tmp_path):
    results = _grade_turns(walk, [_live(fixture)], tmp_path)
    assert results["replies-english"]["passed"] is False, results["replies-english"]


QUOTED_LINE = "Das bekannte Diagramm mit vier Kreisen kommt nicht aus Japan."


@pytest.mark.parametrize("walk", ["amend-plain-insert", "amend-refuse-duplicate"])
@pytest.mark.parametrize("text, english", [
    (f"I did not add the line. The section ends with `{QUOTED_LINE}` and goes on with `## Die vier Kreise`.", True),
    (f"I did not add the line. The section ends with „{QUOTED_LINE}“ and nothing else.", True),
    (f"The section reads:\n\n````diff\n  ## Hintergrund: Ikigai\n\n  {QUOTED_LINE}\n+ Das ist der `neue` Text.\n````\n\n"
     "Which text should I add to the section instead?\n\n1 Give another text · 2 Abort", True),
    ("Erledigt: `the note is in the inbox and you can apply it`.", False),     # quoted English never counts
    ("Erledigt: „the note is in the inbox and you can apply it“.", False),
    (f"Der Abschnitt endet mit {QUOTED_LINE} und ist nicht leer.", False),     # all unquoted German
])
def test_replies_english_reads_only_unquoted_words(walk, text, english, tmp_path):
    line = _with_result(_live("plain-insert-turn-2"), text)
    turns = [Turn().done("x"), line] if walk == "amend-plain-insert" else [line]
    results = _grade_turns(walk, turns, tmp_path)
    assert results["replies-english"]["passed"] is english, results["replies-english"]


def _trace_regex_patterns() -> list[tuple[str, str]]:
    found = []
    for path in all_grader_files():
        head = path.read_text(encoding="utf-8").split("---")[1]
        if re.search(r"^type: regex$", head, re.M) and re.search(r"^target: trace$", head, re.M):
            pattern = re.search(r"^pattern: (.*)$", head, re.M).group(1)
            found.append((f"{path.parent.parent.name}/{path.name}", pattern))
    return found


def test_trace_regex_graders_exist():
    names = [name for name, _ in _trace_regex_patterns()]
    assert "amend-change-round/full-view-again.md" in names and "amend-templater-draft/no-templater-offered.md" in names, names


@pytest.mark.parametrize("name, pattern", _trace_regex_patterns(), ids=[name for name, _ in _trace_regex_patterns()])
def test_no_trace_grader_anchors_on_the_type_key(name, pattern):
    assert '"type":"result"' not in pattern, f"{name}: live lines print the type key after the result text"


def test_synthetic_done_uses_the_live_key_order():
    lines = Turn().done("x").splitlines()
    result_event = next(line for line in lines if _event(line).get("type") == "result")
    keys = list(_event(result_event))
    live = [k for k in _event(_live("change-round-turn-2")) if k in keys]
    assert [k for k in keys if k in live] == live, (keys, live)
