#!/usr/bin/env python3
# version: 0.2.0
"""test_052_tracker_proposals_e2e.py — reducer and renderer show the current tracker value (052 T4.1).

Runs suggestions-reducer.py and suggestions-render.py through main() with their real argument
lists: the document, the accept box, the sources, the deletion offer, and the wire.

All data is synthetic.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent
SCRIPTS = TESTS_DIR.parent / "tomo" / "scripts"
SCHEMAS = TESTS_DIR.parent / "tomo" / "schemas"
sys.path.insert(0, str(SCRIPTS))

from lib.daily_updates_doc import parse_daily_updates  # noqa: E402
from lib.item_key import to_filename  # noqa: E402
from lib.kado_client import KadoNotFoundError, KadoToolError  # noqa: E402

DAY = "2026-04-15"
DAILY = f"Journal/{DAY}"
RUN = "run-1"
SECRET = "secret-current-value"


def _load(name):
    spec = importlib.util.spec_from_file_location(f"t052_{name.replace('-', '_')}", SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


reducer = _load("suggestions-reducer")
renderer = _load("suggestions-render")


class FakeKado:
    notes: dict = {}
    calls: list = []
    error = None

    def read_note(self, path):
        type(self).calls.append(path)
        if self.error:
            raise self.error
        if path not in self.notes:
            raise KadoNotFoundError(f"kado-read: Note not found: {path}")
        return {"content": self.notes[path], "created": 0, "modified": 0, "size": 1}

    def note_exists(self, path):
        type(self).calls.append(path)
        return path in self.notes

    def list_dir(self, path="/", *, depth=None, limit=500):
        return []


def tracker(field, value):
    return {"kind": "tracker", "field": field, "value": value, "syntax": "inline_field",
            "confidence": 0.9, "reason": f"about {field}"}


def log(content):
    return {"kind": "log_entry", "content": content, "reason": "r", "confidence": 0.9,
            "position": "after_last_line", "time": None}


class Run:
    def __init__(self, tmp, monkeypatch, capsys, items, note, *, extra=(), error=None, fields=None):
        FakeKado.notes = {} if note is None else {f"{DAILY}.md": note}
        FakeKado.calls, FakeKado.error = [], error
        monkeypatch.setattr(reducer, "KadoClient", FakeKado)
        (tmp / "items").mkdir()
        state = []
        for name, updates in items.items():
            key = f"Inbox/{name}.md"
            state.append({"item_key": key, "stem": name, "path": key, "status": "done", "run_id": RUN})
            (tmp / "items" / to_filename(key)).write_text(json.dumps({"stem": name, "actions": [
                {"kind": "update_daily", "date": DAY, "daily_note_path": DAILY, "updates": updates},
            ]}), encoding="utf-8")
        (tmp / "state.jsonl").write_text("".join(json.dumps(s) + "\n" for s in state), encoding="utf-8")
        if fields is None:
            fields = [{"name": n, "syntax": "inline_field", "section": "Habit"} for n in ("Sleep", "Mood", "Steps")]
        (tmp / "ctx.json").write_text(json.dumps({"daily_notes": {"tracker_fields": fields}}), encoding="utf-8")
        monkeypatch.setattr(sys, "argv", [
            "suggestions-reducer.py", "--state", str(tmp / "state.jsonl"), "--items-dir", str(tmp / "items"),
            "--run-id", RUN, "--profile", "miyo", "--output", str(tmp / "doc.json"),
            "--shared-ctx", str(tmp / "ctx.json"), "--cost-history", str(tmp / "cost.jsonl"),
            "--resolved-attachments", str(tmp / "none.json"),
            "--tag-handler-groups-dir", str(tmp / "none"), *extra])
        assert reducer.main() == 0
        monkeypatch.setattr(sys, "argv", [
            "suggestions-render.py", "--input", str(tmp / "doc.json"), "--output", str(tmp / "doc.md"),
            "--json-output", str(tmp / "wire.json")])
        assert renderer.main() == 0
        self.doc = json.loads((tmp / "doc.json").read_text(encoding="utf-8"))
        self.md = (tmp / "doc.md").read_text(encoding="utf-8")
        self.wire_text = (tmp / "wire.json").read_text(encoding="utf-8")
        self.wire = json.loads(self.wire_text)
        captured = capsys.readouterr()
        self.output = captured.out + captured.err


@pytest.fixture
def run(tmp_path, monkeypatch, capsys):
    return lambda items, note, **kw: Run(tmp_path, monkeypatch, capsys, items, note, **kw)


@pytest.mark.parametrize("note, suffix, current", [
    ("Sleep:: 7\n", " (currently `7`)", "7"),
    ("Sleep::\n", " (no value yet)", ""),
    (None, " (no value yet)", ""),
])
def test_the_line_shows_what_the_note_holds(run, note, suffix, current):
    r = run({"a": [tracker("Sleep", 6)]}, note)
    assert (f"- **Sleep** → `6`{suffix}\n  - Reason: about Sleep\n"
            "  - Source: [[a]] (S01)\n  - [ ] Accept\n") in r.md
    assert r.doc["daily_notes_updates"][0]["trackers"][0]["current_value"] == current
    (entry,) = parse_daily_updates(r.md)[0]["trackers"]
    assert (entry["value"], entry["current_value"], entry["accepted"]) == ("6", current, False)
    assert FakeKado.calls == [f"{DAILY}.md"]


@pytest.mark.parametrize("kw", [
    {"error": KadoToolError("kado-read returned an error", code="FORBIDDEN")},
    {"extra": ("--no-kado",)},
])
def test_an_unreadable_note_is_named_unknown(run, kw):
    r = run({"a": [tracker("Sleep", 6)]}, "Sleep:: 7\n", **kw)
    assert "- **Sleep** → `6` (current value unknown)\n" in r.md
    assert "daily note doesn't exist" not in r.md


@pytest.mark.parametrize("kw, current", [
    ({}, [SECRET, ""]),
    ({"error": KadoToolError("kado-read returned an error", code="FORBIDDEN")}, [None, None]),
])
def test_the_wire_has_the_current_value(run, kw, current):
    jsonschema = pytest.importorskip("jsonschema")
    r = run({"a": [tracker("Sleep", 6), tracker("Mood", "ok"), log("walked")]}, f"Sleep:: {SECRET}\n", **kw)
    assert [(t["value"], t["current_value"]) for t in r.wire["daily_updates"][0]["trackers"]] == list(
        zip(["6", "ok"], current))
    for name in ("suggestions-wire.schema.json", "hashi-suggestions-wire.schema.json"):
        jsonschema.validate(r.wire, json.loads((SCHEMAS / name).read_text(encoding="utf-8")))


def test_no_value_in_the_output(run):
    r = run({"a": [tracker("Sleep", 6), tracker("Mood", SECRET)]}, f"Sleep:: {SECRET}\nMood:: {SECRET}\n")
    assert SECRET in r.md
    assert SECRET not in r.output


def test_the_document_fits_its_schema(run):
    jsonschema = pytest.importorskip("jsonschema")
    schema = json.loads((SCHEMAS / "suggestions-doc.schema.json").read_text(encoding="utf-8"))
    r = run({"a": [tracker("Sleep", 6), tracker("Mood", "ok")]}, "Sleep:: 7\nMood:: ok\n")
    jsonschema.validate(r.doc, schema)


@pytest.mark.parametrize("there", ["Sleep", "Mood", "Steps"])
def test_a_dropped_tracker_leaves_every_other_with_its_source(run, there):
    """First, in the middle and last; two sources for one day."""
    r = run({"a": [tracker("Sleep", 1), tracker("Mood", 1)], "b": [tracker("Steps", 1), log("walked")]},
            f"{there}:: 1\n")
    source = {"Sleep": "Inbox/a.md", "Mood": "Inbox/a.md", "Steps": "Inbox/b.md"}
    (day,) = r.wire["daily_updates"]
    assert [(t["field"], t["source_item_key"], t["source_stem"]) for t in day["trackers"]] == [
        (f, k, k[6:7]) for f, k in source.items() if f != there]
    assert day["log_entries"][0]["source_item_key"] == "Inbox/b.md"
    assert f"- [[{DAY}]]: **{there}** is `1` (from [[{source[there][6:7]}]])\n" in r.md


def test_a_source_with_nothing_left_is_told_and_not_offered_for_deletion(run):
    r = run({"a": [tracker("Sleep", 6)], "b": [tracker("Mood", "ok")]}, "Sleep:: 6\n")
    assert f"**Already in the daily note (nothing to do):**\n- [[{DAY}]]: **Sleep** is `6` (from [[a]])\n" in r.md
    assert "- **Sleep** →" not in r.md
    assert "- [ ] Delete [[b]]" in r.md
    assert "- [ ] Delete [[a]]" not in r.md


def test_a_run_with_nothing_left_still_tells(run):
    r = run({"a": [tracker("Sleep", 6)]}, "Sleep:: 6\n")
    assert r.doc["daily_notes_updates"] == [] and r.wire["daily_updates"] == []
    assert "**Sleep** is `6` (from [[a]])" in r.md
    assert "Delete [[" not in r.md and "- [ ] Accept" not in r.md


def test_a_told_value_is_never_read_as_an_entry(run):
    """The told lines stand above the first day, where the parser reads nothing."""
    r = run({"a": [tracker("Sleep", "x — y")], "b": [log("walked")]}, "Sleep:: x — y\n")
    assert "**Sleep** is `x — y`" in r.md
    (day,) = r.wire["daily_updates"]
    assert day["trackers"] == [] and [e["content"] for e in day["log_entries"]] == ["walked"]
