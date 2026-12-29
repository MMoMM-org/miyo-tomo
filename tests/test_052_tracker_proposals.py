#!/usr/bin/env python3
# version: 0.1.1
"""test_052_tracker_proposals.py — a tracker proposal shows the value it would replace (052 T4.1).

PRD F2-AC1, F2-AC3, F2-AC4, F2-AC7; SDD User Interface & UX, ADR-5. The library alone and the
Markdown round trip; test_052_tracker_proposals_e2e.py runs the scripts.

All data is synthetic.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TESTS_DIR))
sys.path.insert(0, str(TESTS_DIR.parent / "tomo" / "scripts"))

from lib import tracker_proposals as tp  # noqa: E402
from lib.daily_updates_doc import parse_daily_updates  # noqa: E402
from lib.kado_client import KadoNotFoundError, KadoToolError  # noqa: E402
from test_052_tracker_proposals_e2e import Run, tracker as proposal  # noqa: E402

DAY = "2026-04-15"
PATH = f"Journal/{DAY}.md"
FIELDS = {
    "Sleep": {"syntax": "inline_field", "section": "Habit"},
    "Sport": {"syntax": "checkbox", "section": "Habit"},
    "Walk": {"syntax": "task_checkbox", "section": "Habit"},
    "Mood": {"syntax": "callout_body", "section": "Evening"},
    "Plain": {"syntax": None, "section": None},
    "Odd": {"syntax": "frontmatter", "section": None},
    "Broken": {"syntax": ["inline_field"], "section": None},
}


class FakeKado:
    def __init__(self, notes=None, error=None):
        self.notes, self.error, self.calls = notes or {}, error, []

    def read_note(self, path):
        self.calls.append(path)
        if self.error:
            raise self.error
        if path not in self.notes:
            raise KadoNotFoundError(f"kado-read: Note not found: {path}")
        return {"content": self.notes[path], "created": 0, "modified": 0, "size": 1}


def tracker(field="Sleep", value="6", key="Inbox/a.md"):
    return {"field": field, "value": value, "reason": "r", "source_stem": "a",
            "source_item_key": key, "source_section": "S01"}


def group(*trackers, stem=DAY):
    return {"daily_note_stem": stem, "exists": True, "trackers": list(trackers),
            "log_entries": [], "log_links": []}


def annotate(content, *trackers, client=None):
    groups = {DAY: group(*trackers)}
    client = client or FakeKado({} if content is None else {PATH: content})
    result = tp.annotate_daily_notes(groups, {DAY: PATH}, client, FIELDS)
    return groups, result


def current_of(content, field="Sleep", value="6"):
    groups, _ = annotate(content, tracker(field, value))
    return groups[DAY]["trackers"][0]["current_value"]


# ── The current value ────────────────────────────────────────────────────────

@pytest.mark.parametrize("content, field, value, expected", [
    ("Sleep:: 7\n", "Sleep", "6", "7"),
    ("Sleep:: 0\n", "Sleep", "6", "0"),
    ("Sleep:: false\n", "Sleep", True, "false"),
    ("Sleep::\n", "Sleep", "6", ""),
    ("nothing here\n", "Sleep", "6", ""),
    ("- [ ] Sport\n", "Sport", True, ""),
    ("- [x] Sport\n", "Sport", False, "true"),
    ("- [x] Walk\n", "Walk", False, "true"),
    ("## Evening\n> Mood:: calm\n", "Mood", "tired", "calm"),
    ("## Morning\n> Mood:: calm\n", "Mood", "tired", ""),
    ("Plain:: 1\n", "Plain", "2", "1"),
])
def test_value_read_from_the_note(content, field, value, expected):
    assert current_of(content, field, value) == expected


@pytest.mark.parametrize("field", ["Odd", "Broken", "NotConfigured"])
def test_unusable_configuration_is_unknown(field):
    assert current_of(f"{field}:: 7\n", field) is None


def test_missing_daily_note_is_no_value_yet():
    groups, result = annotate(None, tracker(), tracker("Sport", False), tracker("NotConfigured"))
    assert result.missing == 1 and groups[DAY]["exists"] is False
    assert [t["current_value"] for t in groups[DAY]["trackers"]] == ["", "", ""]


@pytest.mark.parametrize("client", [
    FakeKado(error=KadoToolError("kado-read returned an error", code="FORBIDDEN")),
    FakeKado(error=RuntimeError("connection reset")),
])
def test_other_error_is_exists_and_unknown(client):
    groups, result = annotate("", tracker(), client=client)
    assert result.missing == 0 and groups[DAY]["exists"] is True
    assert groups[DAY]["trackers"][0]["current_value"] is None


def test_no_client_and_no_path_are_unknown():
    for client, paths in ((None, {DAY: PATH}), (FakeKado({PATH: "Sleep:: 7"}), {})):
        groups = {DAY: group(tracker())}
        assert tp.annotate_daily_notes(groups, paths, client, FIELDS).missing == 0
        assert groups[DAY]["exists"] is True
        assert groups[DAY]["trackers"][0]["current_value"] is None


def test_answer_without_content_is_unknown():
    class NoContent(FakeKado):
        def read_note(self, path):
            return {"path": path}
    groups, _ = annotate("", tracker(), client=NoContent())
    assert groups[DAY]["trackers"][0]["current_value"] is None


@pytest.mark.parametrize("breaker", ["\r", "\x0b", "\x85", "\u2028"])
def test_value_that_does_not_fit_one_line_is_unknown(breaker):
    assert current_of(f"note [Sleep:: 7{breaker}8] text\n") is None


def test_one_read_per_daily_note():
    client = FakeKado({PATH: "Sleep:: 7\n- [ ] Sport\n"})
    groups = {DAY: group(tracker(), tracker("Sport", True)), "alias": group(tracker(), stem="alias")}
    tp.annotate_daily_notes(groups, {DAY: PATH, "alias": PATH[:-3]}, client, FIELDS)
    assert client.calls == [PATH]
    assert groups["alias"]["trackers"][0]["current_value"] == "7"


# ── Equal to the proposal ────────────────────────────────────────────────────

@pytest.mark.parametrize("content, field, value, settled", [
    ("Sleep:: 6\n", "Sleep", "6", True),
    ("Sleep:: 6\n", "Sleep", 6, True),
    ("Sleep:: 6\n", "Sleep", " 6 ", True),
    ("Sleep:: 6\n", "Sleep", 6.5, False),
    ("Sleep:: true\n", "Sleep", True, True),
    ("Sleep:: false\n", "Sleep", False, True),
    ("Sleep::\n", "Sleep", False, False),
    ("- [ ] Sport\n", "Sport", False, True),
    ("- [ ] Sport\n", "Sport", "false", True),
    ("- [x] Walk\n", "Walk", True, True),
    ("- [x] Sport\n", "Sport", "true", True),
    ("- [x] Sport\n", "Sport", False, False),
    ("- [ ] Sport\n", "Sport", True, False),
    ("no such box\n", "Sport", False, False),
    (None, "Sport", False, False),
    ("Sleep:: 6\n", "NotConfigured", "6", False),
])
def test_equal_proposal_is_taken_out(content, field, value, settled):
    groups, result = annotate(content, tracker(field, value))
    assert (DAY not in groups) is settled
    assert [s["tracker"]["field"] for s in result.already_there] == ([field] if settled else [])


@pytest.mark.parametrize("position", [0, 1, 2])
def test_the_others_keep_their_order_and_source(position):
    kept = [tracker("Sport", True, "Inbox/b.md"), tracker("Mood", "tired", "Inbox/c.md")]
    trackers = kept[:position] + [tracker()] + kept[position:]
    groups, result = annotate("Sleep:: 6\n- [ ] Sport\n", *trackers)
    assert [t["source_item_key"] for t in groups[DAY]["trackers"]] == ["Inbox/b.md", "Inbox/c.md"]
    assert result.already_there[0]["tracker"]["source_item_key"] == "Inbox/a.md"


def test_a_day_with_a_log_entry_stays():
    groups = {DAY: group(tracker())}
    groups[DAY]["log_entries"].append({"content": "x"})
    tp.annotate_daily_notes(groups, {DAY: PATH}, FakeKado({PATH: "Sleep:: 6"}), FIELDS)
    assert groups[DAY]["trackers"] == [] and len(groups[DAY]["log_entries"]) == 1


# ── The suffix, written and read back ────────────────────────────────────────

def test_the_three_texts():
    assert tp.current_suffix({"current_value": "7"}) == " (currently `7`)"
    assert tp.current_suffix({"current_value": ""}) == " (no value yet)"
    assert tp.current_suffix({"current_value": None}) == " (current value unknown)"
    assert tp.current_suffix({}) == ""


def parse_line(line):
    text = f"## Daily Notes Updates\n\n### [[{DAY}]]\n\n**Possible Trackers:**\n{line}\n  - [ ] Accept\n"
    (entry,) = parse_daily_updates(text)[0]["trackers"]
    return entry


CURRENT = ["7", "", None, "a`b", "`a`", "``", "`", "a)", "(b) → `c`)", "x (no value yet)",
           "y (currently `z`)", "(current value unknown)", "→ 5", "ü " * 3000 + "end", "[[Note|n]]"]


@pytest.mark.parametrize("proposed", ["6", "true", "two words", "a) b", "→ 6", "x (no value yet)"])
@pytest.mark.parametrize("current", CURRENT, ids=range(len(CURRENT)))
def test_round_trip(proposed, current):
    line = f"- **Sleep** → `{proposed}`{tp.current_suffix({'current_value': current})}"
    entry = parse_line(line)
    assert entry["value"] == proposed
    assert entry["current_value"] == current
    assert entry["accepted"] is False


@pytest.mark.parametrize("line, value", [
    ("- **Sleep** → `6`", "6"),
    ("- **Sleep** → 6", "6"),
    ("- **Sleep** → `x (no value yet)`", "x (no value yet)"),
    ("- **Sleep** → `a`b`", "a"),
    ("- **Sleep** → ``", ""),
])
def test_a_line_from_before_parses_as_before(line, value):
    entry = parse_line(line)
    assert entry["value"] == value
    assert "current_value" not in entry
    for current in ("7", "", None):
        assert parse_line(line + tp.current_suffix({"current_value": current}))["value"] == value


@pytest.mark.parametrize("broken", [" (currently ``7`)", " (currently ``)", " (currently 7)"])
def test_a_suffix_broken_by_hand_gives_no_current_value(broken):
    entry = parse_line(f"- **Sleep** → `6`{broken}")
    assert entry["value"] == "6"
    assert "current_value" not in entry


# ── The tracker configuration ────────────────────────────────────────────────

@pytest.mark.parametrize("ctx", [
    [], {"daily_notes": "x"}, {"daily_notes": {"tracker_fields": 3}},
    {"daily_notes": {"tracker_fields": ["x", {"name": 5}, {"name": " "}]}},
])
def test_shapeless_configuration_is_empty(tmp_path, ctx):
    path = tmp_path / "shared-ctx.json"
    path.write_text(json.dumps(ctx), encoding="utf-8")
    assert tp.load_tracker_fields(path) == {}


CALLOUT_NOTE = "## Mood\n> Mood:: calm\n"


@pytest.mark.parametrize("field, entry, suffix", [
    # A number is the heading of that text, which this note does not have.
    ("Mood", {"name": "Mood", "syntax": "callout_body", "section": 2026}, " (no value yet)"),
    ("Mood", {"name": "Mood", "syntax": "callout_body", "section": True}, " (current value unknown)"),
    ("Mood", {"name": "Mood", "syntax": "callout_body", "section": ["Mood"]}, " (current value unknown)"),
    ("Mood", {"name": "Mood", "syntax": 5, "section": "Mood"}, " (current value unknown)"),
    ("Mood", {"name": "Mood", "syntax": ["callout_body"], "section": "Mood"}, " (current value unknown)"),
    ("Mood", "Mood", " (current value unknown)"),
    ("Mood", {"name": 2026, "syntax": "callout_body", "section": "Mood"}, " (current value unknown)"),
    (2026, {"name": "2026", "syntax": "callout_body", "section": "Mood"}, " (current value unknown)"),
    (["Mood"], {"name": "Mood", "syntax": "callout_body", "section": "Mood"}, " (current value unknown)"),
    # A section that is missing or empty: the one named like the field.
    ("Mood", {"name": "Mood", "syntax": "callout_body"}, " (currently `calm`)"),
    ("Mood", {"name": "Mood", "syntax": "callout_body", "section": ""}, " (currently `calm`)"),
    # An inline field is found without its section.
    ("Mood", {"name": "Mood", "syntax": "inline_field", "section": 2026}, " (currently `calm`)"),
])
def test_an_unusable_configuration_does_not_stop_the_reducer(
        tmp_path, monkeypatch, capsys, field, entry, suffix):
    r = Run(tmp_path, monkeypatch, capsys, {"a": [proposal(field, "tired")]}, CALLOUT_NOTE, fields=[entry])
    assert f"- **{field}** → `tired`{suffix}\n" in r.md
