#!/usr/bin/env python3
# version: 0.2.0
"""test_052_producer_sweep.py — every set Tomo delivers carries the checks, whoever builds it (052 T3.6, PRD F7-AC1).

`producer_sweep_kit.CASES` drives each producer through the scripts the runtime calls. A mutation falsifies:

- an expectation missing in one producer: `test_every_delivered_set_is_one_hashi_accepts`;
- a new line that builds an action and that no case runs, or a case that no longer reaches one:
  `test_every_place_that_builds_an_action_is_in_the_sweep`;
- a place that stays in `NO_SCRIPT_YET` although its script delivers: `test_no_place_waits_for_a_script_that_exists`;
- a new script that wraps actions in a set of its own: `test_a_set_is_built_in_five_places_only`;
- a time Hashi refuses: `test_a_time_is_one_hashi_accepts`.

All data is synthetic; every file goes to tmp_path.
"""
from __future__ import annotations

import ast
import importlib
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

import jsonschema
import pytest

from producer_sweep_kit import BODY, CASES, DAILY, DAILY_NOTE, DAY, INBOX, SCRIPTS, Bench, of_sleep, pass_2

from lib import set_check  # noqa: E402
from review_e2e_walk import WRITES  # noqa: E402

SCHEMAS = [json.loads((SCRIPTS.parent / "schemas" / f"{name}instructions.schema.json").read_text(encoding="utf-8"))
           for name in ("", "hashi-")]


@pytest.fixture
def bench(tmp_path, monkeypatch, capsys):
    return Bench(tmp_path, monkeypatch, capsys)


@pytest.mark.parametrize("name", CASES)
def test_every_delivered_set_is_one_hashi_accepts(bench, tmp_path, name):
    drive, count, kinds = CASES[name]
    recorded = list(WRITES)
    sets = drive(bench)
    assert WRITES == recorded, "the list belongs to the /review e2e tests, which check every entry in it"
    assert len(sets) == count
    for number, doc in enumerate(sets):
        assert doc["schema_version"] == "5" and doc["actions"]
        for schema in SCHEMAS:
            assert [e.message for e in jsonschema.Draft202012Validator(schema).iter_errors(doc)] == []
        path = tmp_path / f"set-{number}.json"
        path.write_text(json.dumps(doc), encoding="utf-8")
        dry = subprocess.run([sys.executable, str(SCRIPTS / "instructions-dryrun.py"), str(path)],
                             capture_output=True, text=True)
        assert dry.returncode == 0, dry.stderr
    assert {a["action"] for doc in sets for a in doc["actions"]} == kinds


# ── Nothing builds an action outside the sweep ───────────────────────────────

# Dicts with an "action" that are no action of a set: file, function, how many, and what they are.
NO_ACTION_OF_A_SET = {
    ("garden-audit-render.py", "build_wire_payload"): (1, "the decision in the /garden-audit wire"),
    ("garden-audit.py", "_finding"): (1, "the decision of a finding"),
    ("inbox-triage.py", "resolve_handlers"): (1, "a handled source in the routing plan"),
    ("inbox-triage.py", "build_routing_plan"): (1, "what /inbox does next"),
    ("instruction-render.py", "main"): (2, "the manifest, and the report of skipped daily changes"),
    ("lib/cost_history.py", "build_entry"): (1, "a line of the cost history"),
    ("lib/new_moc_parents.py", "mocs_not_created"): (1, "a question to the destination guard"),
    ("lib/proposed_moc_block.py", "parse_proposed_mocs"): (1, "an approved item"),
    ("lib/render_helpers.py", "build_delete_withdrawal_reports"): (1, "the report of a deletion that was taken out"),
    ("lib/render_withhold.py", "validate_destinations"): (1, "the report of a move that was taken out"),
    ("moc-proposal-parser.py", "_parse_moc_block"): (1, "an approved item"),
    ("moc-proposal-parser.py", "_extension_result"): (1, "an approved item"),
    ("suggestion-parser.py", "build_from_wire"): (2, "an approved item"),
    ("suggestion-parser.py", "parse_section"): (1, "an approved item"),
    ("suggestion-parser.py", "main"): (1, "an approved item"),
    ("suggestion-parser.py", "main._promote_entry"): (1, "an approved item"),
    ("tag-handler-resolve.py", "resolve_item"): (1, "the rule that matches a tag"),
}

# Places that do build an action of a set, but that no script runs yet: file, function, how many. They wait for `deliver` of
# `/connect`: only that subcommand writes a set.
CONNECT = SCRIPTS / "connect-instructions.py"
NO_SCRIPT_YET = {
    ("lib/connect_moc.py", "_action"): 1,
    ("lib/connect_place.py", "_under_heading"): 1,
    ("lib/property_edit.py", "build"): 1,
}


def _named(node, constants: dict, module: Path):
    """The text ``node`` stands for: a constant, or a name with one, also when it is imported. None when unknown."""
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name) and node.id in constants:
        return constants[node.id]
    if isinstance(node, ast.Name) and module.parent.name == "lib":
        return getattr(importlib.import_module(f"lib.{module.stem}"), node.id, None)
    return None


def places(source: str, module: Path) -> list[tuple[str, object, range]]:
    """(function, kind or None, lines) of every dict that gets an "action": written out, by `update` or `dict`, or set
    as a key."""
    tree = ast.parse(source)
    constants = {t.id: n.value.value for n in tree.body if isinstance(n, ast.Assign) and isinstance(n.value, ast.Constant)
                 for t in n.targets if isinstance(t, ast.Name)}
    found = []

    def visit(node, function):
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            function = f"{function}.{node.name}" if function else node.name
        values = []
        if isinstance(node, ast.Dict):
            values = [v for k, v in zip(node.keys, node.values) if isinstance(k, ast.Constant) and k.value == "action"]
        elif isinstance(node, ast.Call) and getattr(node.func, "attr", getattr(node.func, "id", "")) in ("update", "dict"):
            values = [k.value for k in node.keywords if k.arg == "action"]
        elif isinstance(node, ast.Assign):
            values = [node.value for t in node.targets if isinstance(t, ast.Subscript)
                      and isinstance(t.slice, ast.Constant) and t.slice.value == "action"]
        found.extend((function, _named(v, constants, module), range(node.lineno, node.end_lineno + 1)) for v in values)
        for child in ast.iter_child_nodes(node):
            visit(child, function)
    visit(tree, "")
    return found


@pytest.mark.parametrize("source, kinds", [
    ('def f():\n    return {"id": 1, "action": "move_note"}', ["move_note"]),
    ('KIND = "skip"\ndef f(a):\n    a["action"] = KIND', ["skip"]),
    ('def f(a):\n    a.update(action="skip")\n    return dict(action="move_note")', ["skip", "move_note"]),
    ('def f(kind):\n    return {**x, "action": kind}', [None]),
    ('def f(p):\n    p.add_argument("--x", action="store_true")', []),
])
def test_the_scan_sees_every_way_to_write_an_action(source, kinds):
    assert [(function, kind) for function, kind, _ in places(source, Path("x.py"))] == [("f", kind) for kind in kinds]


def test_every_place_that_builds_an_action_is_in_the_sweep(bench):
    """The sweep runs under a line trace, so a case cannot claim a place that it does not reach."""
    ran: set[tuple[str, int]] = set()

    def trace(frame, event, _arg):
        if not frame.f_code.co_filename.startswith(str(SCRIPTS)):
            return None
        if event == "line":
            ran.add((frame.f_code.co_filename, frame.f_lineno))
        return trace

    before = sys.gettrace()
    sys.settrace(trace)
    try:
        for drive, _, _ in CASES.values():
            drive(bench)
    finally:
        sys.settrace(before)

    missed, exempt, kinds = [], Counter(), set()
    waiting, reached = Counter(), []
    for module in sorted(SCRIPTS.rglob("*.py")):
        name = str(module.relative_to(SCRIPTS))
        for function, kind, lines in places(module.read_text(encoding="utf-8"), module):
            if (name, function) in NO_ACTION_OF_A_SET:
                exempt[name, function] += 1
                continue
            runs = any((str(module), line) in ran for line in lines)
            if (name, function) in NO_SCRIPT_YET:
                waiting[name, function] += 1
                reached += [f"{name}:{lines[0]} {function}"] if runs else []
                continue
            kinds.add(kind)
            if not runs:
                missed.append(f"{name}:{lines[0]} {function} ({kind or 'unknown kind'})")
    assert missed == [], "add a case to producer_sweep_kit.CASES, or say in NO_ACTION_OF_A_SET what the dict is"
    assert exempt == {place: count for place, (count, _) in NO_ACTION_OF_A_SET.items()}, "another number than listed"
    assert reached == [], "a case runs this place now: take it out of NO_SCRIPT_YET"
    assert waiting == NO_SCRIPT_YET, "another number than listed in NO_SCRIPT_YET"
    assert kinds == set(set_check.KIND_ORDER), "every kind of the wire has a producer in the sweep"


def test_no_place_waits_for_a_script_that_exists():
    asked = subprocess.run([sys.executable, str(CONNECT), "deliver", "--help"], capture_output=True, text=True)
    assert asked.returncode in (0, 2) and "Traceback" not in asked.stderr
    assert asked.returncode == 2 or not NO_SCRIPT_YET, (
        f"{CONNECT.name} delivers: add its cases to producer_sweep_kit.CASES and empty NO_SCRIPT_YET")


def test_a_set_is_built_in_five_places_only():
    """Each of them has its gate in test_052_set_gate.py. ``set_document`` is the envelope of amend_set; its users count too."""
    found = {str(m.relative_to(SCRIPTS)) for m in SCRIPTS.rglob("*.py")
             for node in ast.walk(ast.parse(m.read_text(encoding="utf-8")))
             if isinstance(node, ast.Constant) and node.value == "tomo-instructions"
             or getattr(node, "attr", getattr(node, "name", None)) == "set_document"}
    assert found == {"instruction-render.py", "lib/note_actions.py", "lib/amend_set.py", "lib/review_actions.py",
                     "lib/connect_set.py"}, (
        "a new file builds an instruction set: ask lib/set_check.require_deliverable before its first write, test that "
        "in test_052_set_gate.py, add a case to producer_sweep_kit.CASES, then name the file here")


# ── What the sweep found ─────────────────────────────────────────────────────


@pytest.mark.parametrize("given, time, position", [
    ("06:00", "06:00", "at_time"), ("6:00", "06:00", "at_time"), (" 6:00 ", "06:00", "at_time"),
    ("in the morning", None, "after_last_line"), ("6", None, "after_last_line"), (600, None, "after_last_line"),
])
@pytest.mark.parametrize("bucket", ["log_entries", "log_links"])
def test_a_time_is_one_hashi_accepts(bench, bucket, given, time, position):
    """The user types it, in the document or in Hashi's editor. A word goes to the end, as the document's parser does."""
    entry = of_sleep(content="Slept", target_stem="Sleep log", time=given, position="at_time")
    (doc,) = pass_2(bench, "suggestions", {"daily_updates": [{"date": DAY, bucket: [entry]}]},
                    {f"{INBOX}Sleep.md": BODY, DAILY: DAILY_NOTE})
    assert (doc["actions"][0]["time"], doc["actions"][0]["position"]) == (time, position)
