#!/usr/bin/env python3
# version: 0.1.0
"""test_052_hashes_on_the_wire.py — the block hash of /review and the source hash of /inbox in the set (052 T3.4).

PRD F3-AC1, F3-AC2, F4-AC1 to AC4. The hashes are computed here with hashlib from lines written out by hand, so a
wrong text fails even when producer and library agree. /note is in test_052_note_source_hash.py. A mutation falsifies:

- the block hashed again at a resume: `test_a_resumed_delivery_keeps_the_hash_of_the_first_read`;
- a stored set without a hash uploaded after all: `test_a_set_stored_before_the_update_is_built_again`;
- a landed set built again: `test_a_set_that_landed_before_the_update_is_only_finished`;
- the hash missing on one kind of source: `test_no_deletion_of_a_note_reaches_the_set_without_a_hash`;
- the text Pass 2 read taken for one that was not filed whole: `test_the_hash_is_the_text_the_deletion_rests_on`.

All data is synthetic; every file goes to tmp_path.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TESTS_DIR.parent / "tomo" / "scripts"))
sys.path.insert(0, str(TESTS_DIR))

from review_deliver_helpers import SCHEMAS, ins, schema_errors  # noqa: E402,F401 — ins is a fixture
from test_046_t4_2_doc_sections import inst, script  # noqa: E402,F401 — fixtures
from test_046_t5_5_delivery_choices import (  # noqa: E402
    NOTE, S4_BLOCK, SET_JSON, SET_MD, STEM, TARGET, approved, cli, meta, set_json, writes,
)
from test_052_certain_deletions_pass2 import (  # noqa: E402,F401 — pass2 is a fixture
    AUDIO, BODY, INBOX, NOTE as SOURCE, SUMMARY, TICKED, WHOLE, daily, item, pass2,
)
from lib import review_section_plan as rsp  # noqa: E402
from lib.certain_deletions import SourceStates, withhold_uncertain_deletes  # noqa: E402
from lib.kado_client import KadoError  # noqa: E402

__all__ = ["ins", "inst", "script", "pass2"]            # fixtures, used by name


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ── /review: the lines between the markers ───────────────────────────────────

ROW = {"id": "s1", "heading": "A", "level": 2, "parent": None, "occurrence": 1, "placement": "under"}
START, END = rsp.start_marker("s1", "W"), rsp.end_marker("s1", "W")
RERUN = NOTE.replace("## Notes\nnote text\n", f"## Notes\n{S4_BLOCK}note text\n")


def replace_action(note: str, *, row=ROW, **kw) -> dict:
    plan = rsp.plan_section(row, note, "W", [{"text": "new"}], **{"edited": lambda marker, lines: False, **kw})
    assert plan.mode == rsp.REPLACE, plan
    return plan.action("I01", "n.md")


@pytest.mark.parametrize("lines, text", [
    (["- old"], "- old"), (["- old", "", "- b  "], "- old\n\n- b  "), ([], ""), ([""], ""),
    (["- a\u0085b\u2028c"], "- a\u0085b\u2028c")])
@pytest.mark.parametrize("line_end", ["\n", "\r\n"])
def test_the_block_hash_covers_the_lines_between_the_markers(lines, text, line_end):
    note = "## A\n" + "".join(line + line_end for line in [START, *lines, END, "below"])
    assert replace_action(note)["expected_block_sha256"] == sha(text)


@pytest.mark.parametrize("name, note, row, kw, scope", [
    ("unscoped", f"{START}\n- old\n{END}\n## A\n", {**ROW, "placement": "before"}, {}, None),
    ("moved and confirmed", f"## A\n\n## B\n{START}\n- old\n{END}\n", ROW, {"choice": "confirm-moved"},
     {"heading": "B", "level": 2}),
    ("edited, replace chosen", f"## A\n{START}\n- old\n{END}\n", ROW,
     {"choice": "replace", "edited": lambda marker, lines: True}, {"heading": "A", "level": 2}),
])
def test_every_kind_of_replace_carries_the_hash(name, note, row, kw, scope):
    action = replace_action(note, row=row, **kw)
    assert action["expected_block_sha256"] == sha("- old") and action.get("scope") == scope


def test_an_insert_carries_no_block_hash():
    plan = rsp.plan_section(ROW, "## A\n", "W", [{"text": "new"}])
    assert plan.mode == rsp.INSERT and "expected_block_sha256" not in plan.action("I01", "n.md")


def block_action(fake) -> dict:
    [action] = [a for a in set_json(fake)["actions"] if a["action"] == "replace_between_markers"]
    return action


def stopped_at_set_json(script, inst, ins, monkeypatch, capsys):
    fake = approved(script, inst, monkeypatch, capsys, note=RERUN)
    fake.fail[("write_file", SET_JSON)] = KadoError("503")
    _, out, _ = cli(ins, monkeypatch, capsys, fake, "deliver", "--stem", STEM)
    assert out["status"] == "stopped" and out["failed_step"] == "set_json", out
    del fake.fail[("write_file", SET_JSON)]
    fake.events.clear()
    return fake


def user_edits_the_block(fake) -> None:
    fake.files[TARGET] = fake.text(TARGET).replace("- alt\n", "- alt\n- my own line\n")
    fake.modified[TARGET] = fake.modified.get(TARGET, 0) + 1


def test_a_resumed_delivery_keeps_the_hash_of_the_first_read(script, inst, ins, monkeypatch, capsys):
    fake = stopped_at_set_json(script, inst, ins, monkeypatch, capsys)
    user_edits_the_block(fake)
    _, out, _ = cli(ins, monkeypatch, capsys, fake, "deliver", "--stem", STEM)
    assert out["status"] == "resumed", out
    assert block_action(fake)["expected_block_sha256"] == sha("- alt"), "Hashi has to refuse the edited block"
    for schema in SCHEMAS:
        assert schema_errors(set_json(fake), schema) == []
    assert "sha256" not in fake.text(SET_MD).replace("sha256:", ""), "the readable file shows no hash"


def payloads_from_before_the_update(inst) -> Path:
    path = inst / "tomo-tmp" / "review" / STEM / "payloads.json"
    stored = json.loads(path.read_text(encoding="utf-8"))
    doc = json.loads(stored["payloads"]["set_json"])
    for action in doc["actions"]:
        action.pop("expected_block_sha256", None)
    stored["payloads"]["set_json"] = json.dumps(doc, indent=2, ensure_ascii=False) + "\n"
    path.write_text(json.dumps(stored), encoding="utf-8")
    return path


def test_a_set_stored_before_the_update_is_built_again(script, inst, ins, monkeypatch, capsys):
    fake = stopped_at_set_json(script, inst, ins, monkeypatch, capsys)
    path = payloads_from_before_the_update(inst)
    fake.fail[("write_file", SET_JSON)] = KadoError("503")
    assert cli(ins, monkeypatch, capsys, fake, "deliver", "--stem", STEM)[1]["status"] == "stopped"
    del fake.fail[("write_file", SET_JSON)]
    assert sha("- alt") in path.read_text(encoding="utf-8"), "what was built again is what a later resume uploads"
    user_edits_the_block(fake)
    _, out, _ = cli(ins, monkeypatch, capsys, fake, "deliver", "--stem", STEM)
    assert out["status"] == "resumed" and block_action(fake)["expected_block_sha256"] == sha("- alt"), out


def test_a_set_stored_before_the_update_asks_when_the_block_was_edited(script, inst, ins, monkeypatch, capsys):
    fake = stopped_at_set_json(script, inst, ins, monkeypatch, capsys)
    payloads_from_before_the_update(inst)
    user_edits_the_block(fake)
    _, out, _ = cli(ins, monkeypatch, capsys, fake, "deliver", "--stem", STEM)
    assert out["status"] == "refused" and writes(fake) == [], out


def test_a_set_that_landed_before_the_update_is_only_finished(script, inst, ins, monkeypatch, capsys):
    fake = approved(script, inst, monkeypatch, capsys, note=RERUN)
    fake.fail[("write_note", SET_MD)] = KadoError("503")
    cli(ins, monkeypatch, capsys, fake, "deliver", "--stem", STEM)
    assert meta(inst)["steps_done"] == ["set_json"]
    path = payloads_from_before_the_update(inst)
    landed = json.loads(path.read_text(encoding="utf-8"))["payloads"]["set_json"].encode("utf-8")
    fake.files[SET_JSON] = landed
    user_edits_the_block(fake)                           # built again, this would stop with a question
    fake.fail.clear()
    _, out, _ = cli(ins, monkeypatch, capsys, fake, "deliver", "--stem", STEM)
    assert out["status"] == "resumed" and fake.files[SET_JSON] == landed, out


# ── /inbox: the text a deletion rests on ─────────────────────────────────────


def deletions(result) -> dict:
    return {a["source_path"]: a for a in result.doc["actions"] if a["action"] == "delete_source"}


@pytest.mark.parametrize("template, baseline, expected", [
    (WHOLE, BODY, "Slept well.\n\nWoke at six."), (SUMMARY, BODY, "Slept well.\n\nWoke at six."),
    (WHOLE, "Slept.\n", "Slept well.\n\nWoke at six."),   # edited between the passes, filed whole
    (SUMMARY, "Slept.\n", "Slept."),                      # edited between the passes, a summary: Hashi refuses
    (WHOLE, None, "Slept well.\n\nWoke at six."),
])
def test_the_hash_is_the_text_the_deletion_rests_on(pass2, template, baseline, expected):
    result = pass2([item()], template=template, baseline=baseline)
    assert deletions(result)[SOURCE]["expected_body_sha256"] == sha(expected)


GROUP = {"handler": "log", "target_path": "Efforts/Log.md", "marker": "## Log", "composed_block": "- x",
         "source_paths": [SOURCE], "placement": "inside"}
SITES = {"ticked": {"skipped": [TICKED]}, "daily": {"daily_updates": daily()}, "filed": {"confirmed": [item()]},
         "tag handler": {"groups": [GROUP]}}


@pytest.mark.parametrize("site", SITES)
def test_no_deletion_of_a_note_reaches_the_set_without_a_hash(pass2, site):
    assert deletions(pass2(**SITES[site]))[SOURCE]["expected_body_sha256"] == sha("Slept well.\n\nWoke at six.")
    assert deletions(pass2(**SITES[site], baseline="Slept.\n", template=SUMMARY))[SOURCE][
        "expected_body_sha256"] == sha("Slept.")


def test_the_recording_has_no_hash_and_depends_on_its_transcript(pass2):
    found = deletions(pass2([item(audio_peer="Sleep.m4a")]))
    assert "expected_body_sha256" not in found[AUDIO]
    assert found[SOURCE]["id"] in found[AUDIO]["depends_on"]


@pytest.mark.parametrize("name", ["a.md", "a.MD", "a.Md", "a.b.mD", "a.m4a", "a.pdf", "a.md.png", "amd"])
def test_a_deletion_is_kept_with_a_hash_or_needs_none(tmp_path, name):
    """The schema's own pattern decides what a note is; without a record it stays."""
    path, is_note = INBOX + name, re.search(r"\.[mM][dD]$", name) is not None
    registry = tmp_path / "registry.json"

    def kept():
        action = {"id": "I01", "action": "delete_source", "source_path": path, "reason": "r", "depends_on": []}
        return withhold_uncertain_deletes([action], SourceStates(["r1"], registry))[0]

    assert [a.get("expected_body_sha256") for a in kept()] == ([] if is_note else [None])
    registry.write_text(json.dumps({"version": 1, "sources": {path: {
        "r1": {"body_sha256": sha("x"), "read_at": "2026-12-27T12:00:03Z"}}}}), encoding="utf-8")
    assert [a.get("expected_body_sha256") for a in kept()] == ([sha("x")] if is_note else [None])


def test_deletions_are_built_in_two_places_only():
    """A third builder would bypass both hashes."""
    scripts = TESTS_DIR.parent / "tomo" / "scripts"
    built = {p.name for p in scripts.rglob("*.py")
             if '"action": "delete_source"' in p.read_text(encoding="utf-8")}
    assert built == {"render_source_actions.py", "note_actions.py", "render_helpers.py"}, "render_helpers: a report"
