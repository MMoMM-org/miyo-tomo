#!/usr/bin/env python3
# version: 0.1.0
"""test_052_source_run_ids.py: Pass 2 learns which Pass 1 runs its documents come from (spec 052 T2.2).

The id has to be the one `shared-ctx-builder.py` got, because the source baselines are stored under
it. The flow tests therefore take every command from the skill and conductor files that a run
follows, execute the real scripts, and compare the parser's output with the run id in the shared
context. If one file ever passed another id, these tests fail.
"""
from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

import pass2_harness as h

REPO = Path(__file__).resolve().parent.parent
TOMO = REPO / "tomo"
DOT_CLAUDE = TOMO / "dot_claude"

# pass2_harness put tomo/scripts on the path
from lib import source_run_ids  # noqa: E402
from lib.item_key import to_filename  # noqa: E402

INBOX = "100 Inbox/"
NOTE = INBOX + "Lamp.md"


# --- a run as the skills describe it -------------------------------------------------------------

def _commands(prose: str, script: str) -> list[str]:
    """Every documented call of `script`, backslash continuations joined, output redirect dropped."""
    text = (DOT_CLAUDE / prose).read_text(encoding="utf-8").replace("\\\n", " ")
    lines = [line.split(" > ")[0] for line in text.split("\n")]
    found = [line.removeprefix("python3 ") for line in lines if line.startswith(f"python3 scripts/{script}")]
    assert found, f"{prose} no longer calls {script}"
    return found


class Instance:
    """A throw-away instance directory the scripts run in, cwd-relative as in the container."""

    def __init__(self, root: Path):
        self.root = root
        for name in ("scripts", "profiles", "schemas"):
            (root / name).symlink_to(TOMO / name)
        for name in ("config", "tomo-tmp/items", "state", "cache"):
            (root / name).mkdir(parents=True)
        (root / "config/vault-config.yaml").write_text(
            "profile: miyo\ntags:\n  prefixes: {}\n", encoding="utf-8")
        (root / "config/discovery-cache.yaml").write_text(
            "map_notes: []\nplaceholder_links: []\n", encoding="utf-8")

    def run(self, command: str, *extra: str, **values: str) -> str:
        for name, value in values.items():
            command = command.replace(f"<{name}>", value)
        env = {k: v for k, v in os.environ.items() if not k.startswith("KADO")}
        done = subprocess.run([sys.executable, *shlex.split(command), *extra], cwd=self.root,
                              env=env, capture_output=True, text=True)
        assert done.returncode == 0, f"{command}\n{done.stderr}"
        return done.stdout

    def json(self, relative: str) -> dict:
        return json.loads((self.root / relative).read_text(encoding="utf-8"))

    def write(self, relative: str, text: str) -> str:
        (self.root / relative).write_text(text, encoding="utf-8")
        return relative


SUGGEST = "skills/suggest-handling/SKILL.md"
FAN = "skills/force-atomic-handling/SKILL.md"


def _pass1(inst: Instance, skill: str, name: str) -> dict:
    """Pass 1 by the commands of `skill`; the published pair and the id the baselines are stored under."""
    fan = skill == FAN
    run_id = inst.run(_commands(skill, "run-id.py")[0]).strip()
    inst.run(_commands(skill, "shared-ctx-builder.py")[0], "--skip-reconcile", RUN_ID=run_id)
    baseline_id = inst.json("tomo-tmp/shared-ctx.json")["run_id"]
    for status in ("pending", "running", "done"):
        inst.run("scripts/state-update.py --state tomo-tmp/inbox-state.jsonl", "--item-key", NOTE,
                 "--stem", "Lamp", "--path", NOTE, "--status", status, "--run-id", run_id)
    inst.write(f"tomo-tmp/items/{to_filename(NOTE)}", json.dumps({
        "schema_version": "1", "stem": "Lamp", "item_key": NOTE, "path": NOTE,
        "type": "fleeting_note", "type_confidence": 0.9, "date_relevance": None, "issues": [],
        "duration_ms": 1, "force_atomic": fan,
        "actions": [{"kind": "create_atomic_note", "source_stem": "Lamp", "suggested_title": "Lamp",
                     "template": "t.md", "location": "Atlas/202 Notes/", "candidate_mocs": [],
                     "tags_to_add": [], "atomic_note_worthiness": 0.9, "classification": None}],
    }))
    inst.run(_commands(skill, "suggestions-reducer.py")[0], "--no-kado", RUN_ID=run_id, PROFILE="miyo")
    inst.run(_commands(skill, "suggestions-render.py")[0])
    rendered, wire = (("suggestions-fan-rendered.md", "suggestions-fan-wire.json") if fan
                      else ("suggestions-rendered.md", "suggestions-wire.json"))
    md = (inst.root / "tomo-tmp" / rendered).read_text(encoding="utf-8")
    edited = inst.json(f"tomo-tmp/{wire}")
    edited["suggestions"][0]["title"] = "Lamp, renamed"
    return {
        "id": baseline_id,
        "md": inst.write(f"cache/{name}.md", md.replace("- [ ] Approve", "- [x] Approve")),
        "wire": inst.write(f"cache/{name}.json", (inst.root / "tomo-tmp" / wire).read_text("utf-8")),
        "edited": inst.write(f"cache/{name}-edited.json", json.dumps(edited)),
    }


@pytest.fixture(scope="module")
def flow(tmp_path_factory):
    inst = Instance(tmp_path_factory.mktemp("instance"))
    primary = _pass1(inst, SUGGEST, "primary")
    fan = _pass1(inst, FAN, "fan")
    assert primary["id"] != fan["id"]
    return inst, primary, fan


def _pass2(inst: Instance, which: int, primary: dict, *extra: str, fan: dict | None = None) -> dict:
    """The conductor's `which`-th parser call: 0 plain, 1 with a fan companion, 2 the fan alone."""
    commands = [c for c in _commands("agents/synthesis-conductor.md", "suggestion-parser.py")
                if "<CACHE_PATH>" in c]
    assert len(commands) == 3
    command = commands[which].replace("<approved_fan[0].cache_path>", fan["md"] if fan else "")
    assert ("--fan-resolve-file" in command) == (which == 1)
    return json.loads(inst.run(command, *extra, CACHE_PATH=primary["md"]))


def test_suggestions_from_markdown(flow):
    inst, primary, _ = flow
    assert _pass2(inst, 0, primary)["source_run_ids"] == [primary["id"]]


def test_suggestions_with_an_unedited_wire(flow):
    inst, primary, _ = flow
    out = _pass2(inst, 0, primary, "--suggestions-json", primary["wire"])
    assert out["source_run_ids"] == [primary["id"]]


def test_suggestions_from_an_edited_wire(flow):
    inst, primary, _ = flow
    out = _pass2(inst, 0, primary, "--suggestions-json", primary["edited"])
    assert out["confirmed_items"][0]["title"] == "Lamp, renamed"
    assert out["source_run_ids"] == [primary["id"]]


def test_a_merged_fan_adds_its_id_after_the_primary(flow):
    inst, primary, fan = flow
    assert _pass2(inst, 1, primary, fan=fan)["source_run_ids"] == [primary["id"], fan["id"]]


@pytest.mark.parametrize("primary_wire, fan_wire", [("edited", "edited"), ("edited", "wire")])
def test_a_merged_fan_with_wires(flow, primary_wire, fan_wire):
    """Both edited: JSON only. One edited: the Markdown merge. The ids are the same."""
    inst, primary, fan = flow
    out = _pass2(inst, 1, primary, "--suggestions-json", primary[primary_wire],
                 "--fan-resolve-json", fan[fan_wire], fan=fan)
    assert out["source_run_ids"] == [primary["id"], fan["id"]]


@pytest.mark.parametrize("extra", [(), ("--suggestions-json", "edited")])
def test_the_fan_alone(flow, extra):
    inst, _, fan = flow
    assert _pass2(inst, 2, fan, *[fan.get(e, e) for e in extra])["source_run_ids"] == [fan["id"]]


def test_a_fan_document_that_cannot_be_read_adds_nothing(flow):
    inst, primary, _ = flow
    out = _pass2(inst, 1, primary, fan={"md": "cache/gone.md"})
    assert out["source_run_ids"] == [primary["id"]]


def test_a_document_without_frontmatter_still_parses(flow):
    inst, primary, _ = flow
    body = (inst.root / primary["md"]).read_text(encoding="utf-8").split("\n---\n", 1)[1]
    out = _pass2(inst, 0, {"md": inst.write("cache/bare.md", body)})
    assert out["confirmed_items"] and out["source_run_ids"] == []


def test_an_edited_wire_with_a_damaged_id_does_not_borrow_the_markdown_one(flow):
    inst, primary, _ = flow
    wire = inst.json(primary["edited"])
    wire["run_id"] = ["r1"]
    path = inst.write("cache/damaged.json", json.dumps(wire))
    assert _pass2(inst, 0, primary, "--suggestions-json", path)["source_run_ids"] == []


# --- the ids of single documents -----------------------------------------------------------------

def _doc(*lines: str) -> str:
    return "\n".join(["---", *lines, "---", "", "# Body", "run_id: from-the-body", ""])


@pytest.mark.parametrize("text, expected", [
    (_doc("run_id: r1", "tomo:", "  run_id: r1"), ["r1"]),
    (_doc("run_id: r1", "tomo: x"), ["r1"]),  # a `tomo:` the user turned into text
    (_doc("run_id: r1"), ["r1"]),
    (_doc("tomo:", "  run_id: r1"), ["r1"]),
    (_doc('run_id: "r1"'), ["r1"]),
    (_doc("run_id: 0123"), ["0123"]),
    (_doc("run_id: 2026-01-02"), ["2026-01-02"]),
    (_doc("run_id: r1", "tomo:", "  run_id: r2"), []),
    (_doc("run_id:"), []),
    (_doc('run_id: "  "'), []),
    (_doc("run_id: [r1]"), []),
    (_doc('run_id: "a\\nb"'), []),
    (_doc('run_id: "\\ud800"'), []),
    (_doc("run_id: r1", "tags: [open"), []),
    (_doc("- run_id"), []),
    (_doc('run_id: "\\UFFFFFFFF"'), []),
    (_doc("x: " + "[" * 5000), []),
    (_doc("title: x"), []),
    ("---\nrun_id: r1\nno closing fence\n", []),
    ("# Body\nrun_id: r1\n", []),
    ("", []),
])
def test_from_markdown(text, expected):
    assert source_run_ids.from_markdown(text) == expected


@pytest.mark.parametrize("value", [None, "", " ", 7, ["r1"], {"r1": 1}, "a\nb", "\ud800"])
def test_a_damaged_id_on_the_wire_is_no_id(value):
    assert source_run_ids.from_wires({"run_id": value}) == []


def test_several_documents_keep_their_order_and_no_duplicates():
    assert source_run_ids.from_wires({"run_id": "b"}, {}, {"run_id": "a"}, {"run_id": "b"}) == ["b", "a"]
    assert source_run_ids.from_markdown(_doc("run_id: b"), "", _doc("run_id: a"), _doc("run_id: b")) == ["b", "a"]


# --- the hand-over in instruction-render.py ------------------------------------------------------

@pytest.mark.parametrize("field, expected", [
    ({"source_run_ids": ["r1", "r2"]}, ["r1", "r2"]), ({}, []), ({"source_run_ids": None}, []),
])
def test_the_renderer_hands_the_ids_to_the_action_builder(monkeypatch, tmp_path, field, expected):
    seen = []
    build = h.ir.build_actions

    def spy(manifest, confirmed, daily_updates, skipped, cfg, **kwargs):
        seen.append(cfg["source_run_ids"])
        return build(manifest, confirmed, daily_updates, skipped, cfg, **kwargs)

    monkeypatch.setattr(h.ir, "build_actions", spy)
    parsed = {**h._suggestions([h._item("S01", "Lamp")]), **field}
    rc, out_dir = h._run_main(monkeypatch, tmp_path, parsed, h.CountingKado([NOTE]))
    assert (rc, seen) == (0, [expected])
    assert "source_run_ids" not in (out_dir / "instructions.json").read_text(encoding="utf-8")
