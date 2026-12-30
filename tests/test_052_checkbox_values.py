#!/usr/bin/env python3
# version: 0.1.1
"""test_052_checkbox_values.py — an accepted "false" for a checkbox tracker unticks the box (052).

Hashi ticks the box for every truthy value, and the text "false" is one. So the action of a checkbox
tracker carries a JSON boolean. The other syntaxes write the value into the note and keep the text.

The documents come from the real reducer and renderer; suggestion-parser.py, instructions-diff.py and
instructions-dryrun.py run as processes, instruction-render.py through main() with its real arguments.

All data is synthetic; every file goes to tmp_path.
"""
from __future__ import annotations

import json
import subprocess
import sys

import pytest
from jsonschema import validate

from test_052_certain_deletions_pass2 import SCRIPTS_DIR, item, pass2  # noqa: F401
from test_052_tracker_proposals_e2e import DAY, run, tracker  # noqa: F401
from test_052_withdrawal_and_coverage import (  # noqa: F401
    assert_only_the_record_lets_it_pass, leaves_out, producer, trackers)

from lib.render_inbox_actions import _build_daily_update_actions  # noqa: E402
from lib.tracker_proposals import wire_value  # noqa: E402

CONFIGURED = {"Walk": "checkbox", "Read": "checkbox", "Rest": "task_checkbox", "Sport": "inline_field",
              "Calm": "callout_body"}
FIELDS = [{"name": name, "syntax": syntax, "section": "Habit"} for name, syntax in CONFIGURED.items()]
PROPOSED = {"Walk": False, "Read": "True", "Sport": False, "Calm": "false"}
ON_THE_WIRE = {"Walk": False, "Read": True, "Sport": "false", "Calm": "false"}


def script(name, *args):
    return subprocess.run([sys.executable, str(SCRIPTS_DIR / name), *map(str, args)], capture_output=True, text=True)


def values(doc):
    return {a["field"]: a["value"] for a in doc["actions"] if a["action"] == "update_tracker"}


def assert_same_json(found, expected):
    """Python says True == 1; JSON does not."""
    assert json.dumps(found, sort_keys=True) == json.dumps(expected, sort_keys=True)


@pytest.fixture
def configured(tmp_path):
    """The shared context instruction-render.py gets from the kit's argument list."""
    (tmp_path / "none.json").write_text(json.dumps({"daily_notes": {"tracker_fields": FIELDS}}), encoding="utf-8")


def assert_every_reader_copes(tmp_path, result):
    assert result.rc == 0
    assert result.audit.returncode == 0, result.audit.stdout
    for name in ("instructions.schema.json", "hashi-instructions.schema.json"):
        validate(result.doc, json.loads((SCRIPTS_DIR.parent / "schemas" / name).read_text(encoding="utf-8")))
    dry = script("instructions-dryrun.py", tmp_path / "tomo-tmp" / "rendered" / "instructions.json")
    assert dry.returncode == 0, dry.stdout + dry.stderr
    for field, value in values(result.doc).items():
        shown = value if isinstance(value, str) else json.dumps(value)
        syntax = CONFIGURED.get(field)
        box = "**Tick the box:**" if value is True else "**Untick the box:**"
        said = f"- {box} " if isinstance(value, bool) else f"  `{'> ' if syntax == 'callout_body' else ''}{field}:: {shown}`\n"
        assert said in result.md and f"{field}:: true" not in result.md
        assert f"{field}={shown} (" in dry.stdout


# ── From the suggestions document to the instructions ────────────────────────


@pytest.mark.parametrize("edited_in", ["markdown", "hashi"])
def test_an_accepted_checkbox_value_is_a_boolean(run, pass2, configured, tmp_path, edited_in):  # noqa: F811
    r = run({"a": [tracker(f, v) for f, v in PROPOSED.items()]}, None, fields=FIELDS)
    md, wire = tmp_path / "doc.md", tmp_path / "wire.json"
    if edited_in == "markdown":
        md.write_text(r.md.replace("- [ ] Accept", "- [x] Accept"), encoding="utf-8")
    else:
        for entry in r.wire["daily_updates"][0]["trackers"]:
            entry["accepted"] = True
        wire.write_text(json.dumps(r.wire), encoding="utf-8")
    parsed = script("suggestion-parser.py", "--file", md, "--suggestions-doc", tmp_path / "doc.json",
                    "--suggestions-json", wire)
    assert parsed.returncode == 0, parsed.stderr
    assert ("markdown is authoritative" in parsed.stderr) == (edited_in == "markdown")
    result = pass2([], json.loads(parsed.stdout)["daily_updates"], notes={f"Calendar/301 Daily/{DAY}.md": ""})
    assert_same_json(values(result.doc), ON_THE_WIRE)
    assert_every_reader_copes(tmp_path, result)


def test_it_stays_a_boolean_beside_a_filed_note(pass2, configured, tmp_path):  # noqa: F811
    """With a confirmed item Pass 2 asks Kado and runs the guards over every action."""
    result = pass2([item()], trackers(("Walk", "false"), ("Read", "true"), ("Sport", "false")))
    assert_same_json(values(result.doc), {"Walk": False, "Read": True, "Sport": "false"})
    assert_every_reader_copes(tmp_path, result)


def test_a_left_out_checkbox_is_matched(pass2, producer, configured, tmp_path):  # noqa: F811
    producer(leaves_out("update_tracker", "no-change", field="Walk"))
    result = pass2([item()], trackers(("Walk", "false"), ("Read", "false")))
    assert_same_json(values(result.doc), {"Read": False})
    assert_only_the_record_lets_it_pass(tmp_path, result)


# ── The action ───────────────────────────────────────────────────────────────


@pytest.mark.parametrize("field, accepted, sent", [
    ("Walk", "true", True), ("Walk", "false", False), ("Walk", "FALSE", False), ("Walk", " true ", True),
    ("Walk", True, True), ("Walk", False, False),
    ("Rest", "true", True), ("Rest", "false", False),
    ("Sport", "true", "true"), ("Sport", "false", "false"), ("Sport", "False", "False"),
    ("Calm", "true", "true"), ("Calm", "false", "false"),
    ("Not configured", "false", "false"),
])
def test_the_value_of_the_action(field, accepted, sent):
    cfg = {"concepts.calendar.granularities.daily.path": "Calendar/", "daily_log.heading": "Log",
           "daily_log.heading_level": 2, "daily_notes.tracker_fields": {f["name"]: f for f in FIELDS}}
    days = trackers((field, accepted))
    days[0]["trackers"][0]["current_value"] = ""
    actions, _ = _build_daily_update_actions(days, cfg, [0], "Inbox/")
    assert_same_json(values({"actions": actions}), {field: sent})


@pytest.mark.parametrize("other", ["yes", "no", "0", "", 1, 0])
def test_another_value_for_a_checkbox_is_not_guessed(other):
    assert_same_json(wire_value(other, "checkbox"), other)


@pytest.mark.parametrize("syntax", [None, "frontmatter", 7, ["checkbox"]])
def test_an_unusable_syntax_keeps_the_text(syntax):
    assert wire_value("false", syntax) == "false"
