#!/usr/bin/env python3
# version: 0.2.1
"""test_052_certain_deletions_pass2.py — certain deletions through the whole of Pass 2 (052 T2.3).

PRD F4-AC5 to AC7, F5-AC2. instruction-render.py runs from a folder that looks like an instance, with a real
registry and the real token renderer; only Kado is a fake. The written set then goes through the real
instructions-diff.py, because a run that deletes less on purpose must still end with exit 0.

All data is synthetic; every file goes to tmp_path.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest
from jsonschema import validate

TESTS_DIR = Path(__file__).resolve().parent
SCRIPTS_DIR = TESTS_DIR.parent / "tomo" / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from lib import source_baselines  # noqa: E402
from lib.guard_text import body_sha256  # noqa: E402
from lib.kado_client import KadoConnectionError, KadoNotFoundError  # noqa: E402
from lib.pass1_baselines import REGISTRY  # noqa: E402

_spec = importlib.util.spec_from_file_location("instruction_render_t052_t23", SCRIPTS_DIR / "instruction-render.py")
ir = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = ir
_spec.loader.exec_module(ir)

INBOX = "100 Inbox/"
NOTE, AUDIO = f"{INBOX}Sleep.md", f"{INBOX}Sleep.m4a"
DAILY = "Calendar/301 Daily/2026-12-27.md"
RUN = "2026-12-27-120000-ab12"
BODY = "Slept well.\n\nWoke at six.\n"
WHOLE, SUMMARY = "# {{title}}\n\n{{body}}\n", "# {{title}}\n\nA short night.\n"
CFG = {
    "concepts.inbox": INBOX, "concepts.asset": "Atlas/290 Assets/", "daily_log.heading": "Daily Log",
    "concepts.calendar.granularities.daily.path": "Calendar/301 Daily/", "daily_log.heading_level": 2,
    "profile": "miyo", "callouts.editable": ["NOTE"],
}


class FakeKado:
    """The calls Pass 2 makes, with KadoClient's return shapes and exceptions."""

    def __init__(self, notes):
        self.notes = notes

    def read_note(self, path):
        value = self.notes.get(path, KadoNotFoundError(f"Path not found: {path}"))
        if isinstance(value, Exception):
            raise value
        return {"content": value, "created": 1, "modified": 2, "size": len(value)}

    def note_exists(self, path):
        return path in self.notes

    def list_dir(self, folder, depth=1):
        raise KadoNotFoundError(f"Path not found: {folder}")

    def search_by_name(self, name):
        return []

    def resolve_stem_to_path(self, stem):
        return None

    def _call_tool(self, tool, args):
        return {"items": []}


def item(id_="S01", title="Sleep log", template="T/note.md", **extra):
    return {
        "id": id_, "action": None, "title": title, "template": template, "source_path": "Sleep", "item_key": NOTE,
        "tags": [], "parent_moc": None, "parent_mocs": [], "candidate_mocs": [], "destination": "Atlas/202 Notes/",
        "summary": None, "attachments": [], "audio_peer": None, "keep_source": False, **extra,
    }


def daily(accepted=True):
    entry = {"accepted": accepted, "content": "Slept", "source_stem": "Sleep", "source_item_key": NOTE}
    return [{"date": "2026-12-27", "log_entries": [entry]}]


TICKED = {"id": "S02", "source_path": "Sleep", "item_key": NOTE, "disposition": "delete_source"}


class Result:
    def __init__(self, tmp_path, rc, capsys):
        out = tmp_path / "tomo-tmp" / "rendered"
        self.rc = rc
        self.stderr = capsys.readouterr().err
        self.doc = json.loads((out / "instructions.json").read_text(encoding="utf-8"))
        self.md = (out / "instructions.md").read_text(encoding="utf-8")
        relay = tmp_path / "tomo-tmp" / "withheld-deletes.md"
        self.relay = relay.read_text(encoding="utf-8").split("\n")[:-1] if relay.exists() else []
        self.audit = subprocess.run(
            [sys.executable, str(SCRIPTS_DIR / "instructions-diff.py"),
             "--suggestions", str(tmp_path / "parsed.json"), "--instructions", str(out / "instructions.json"),
             "--groups-dir", str(tmp_path / "groups")],
            capture_output=True, text=True, cwd=tmp_path,
        )

    @property
    def deleted(self):
        return [a["source_path"] for a in self.doc["actions"] if a["action"] == "delete_source"]


@pytest.fixture
def pass2(tmp_path, monkeypatch, capsys):
    def run(confirmed=(), daily_updates=(), skipped=(), *, note=BODY, template=WHOLE, baseline=BODY, notes=None,
            groups=(), remedies=(), upstream="suggestions", unclear=()):
        if baseline is not None:
            (tmp_path / REGISTRY.parent).mkdir(exist_ok=True)
            entry = {RUN: {"body_sha256": body_sha256(baseline), "read_at": "2026-12-27T12:00:03Z"}}
            (tmp_path / REGISTRY).write_text(json.dumps({"version": 1, "sources": {NOTE: entry}}), encoding="utf-8")
        (tmp_path / "groups").mkdir(exist_ok=True)
        for index, group in enumerate(groups):
            (tmp_path / "groups" / f"{index}.json").write_text(json.dumps(group), encoding="utf-8")
        (tmp_path / "config.yaml").write_text("", encoding="utf-8")
        (tmp_path / "parsed.json").write_text(json.dumps({
            "confirmed_items": list(confirmed), "daily_updates": list(daily_updates), "skipped": list(skipped),
            "attachment_conflict_remedies": list(remedies), "unclear_members": list(unclear),
            "source_run_ids": [RUN], "approved_tag_handler_group_ids": [ir.group_id(g) for g in groups],
        }), encoding="utf-8")
        vault = {NOTE: note, "T/note.md": template, DAILY: "# Daily Log\n", **(notes or {})}
        monkeypatch.chdir(tmp_path)
        monkeypatch.setattr(ir, "load_config", lambda _path: dict(CFG))
        monkeypatch.setattr(ir, "KadoClient", lambda: FakeKado({k: v for k, v in vault.items() if v is not None}))
        monkeypatch.setattr(sys, "argv", [
            "instruction-render.py", "--suggestions", "parsed.json", "--output-dir", "tomo-tmp/rendered",
            "--config", "config.yaml", "--upstream-type", upstream, "--run-id", "2026-12-28-090000-ef56",
            "--tag-handler-groups-dir", "groups", "--shared-ctx", "none.json",
        ])
        return Result(tmp_path, ir.main(), capsys)
    return run


def assert_reported(result, *lines, also=()):
    """The same line in the relay and in the document, and an audit that lets the run go on.

    `also` are the relay lines of the guards: the document has a section of its own for each guard.
    """
    assert result.rc == 0
    assert result.relay[len(lines):] == list(also)
    result.relay = result.relay[:len(lines)]
    assert len(result.relay) == len(lines), result.relay
    for shown, (name, words) in zip(result.relay, lines):
        assert shown.startswith(f"- ⚠️ **Not deleted:** [[{name}]] — "), shown
        assert words in shown
        assert result.md.split("\n").count(shown) == 1, shown
        assert not any(word in shown for word in ("hash", "baseline", "registry", "run id", "sha", "not-", "unread-"))
    assert result.md.count("**Not deleted:**") == len(lines)
    assert result.audit.returncode == 0, result.audit.stdout
    assert BODY.split("\n")[0] not in result.stderr


# ── The source stays or goes ─────────────────────────────────────────────────


@pytest.mark.parametrize("template", [WHOLE, SUMMARY])
def test_an_unchanged_source_goes(pass2, template):
    result = pass2([item()], template=template)
    assert result.deleted == [NOTE]
    assert_reported(result)


def test_the_written_deletions_carry_the_hash_of_a_note_and_nothing_else_new(pass2):
    result = pass2([item(audio_peer="Sleep.m4a")], daily())
    schema = json.loads((SCRIPTS_DIR.parent / "schemas" / "instructions.schema.json").read_text(encoding="utf-8"))
    validate(result.doc, schema)
    deletions = [a for a in result.doc["actions"] if a["action"] == "delete_source"]
    fields = {"id", "action", "source_path", "reason", "depends_on", "applied"}
    assert {a["source_path"]: set(a) for a in deletions} == {NOTE: fields | {"expected_body_sha256"}, AUDIO: fields}
    assert json.dumps(result.doc).count(body_sha256(BODY)) == 1
    assert body_sha256(BODY) not in result.md + result.stderr + "\n".join(result.relay)


def test_a_source_without_a_record_stays(pass2):
    result = pass2([item()], template=SUMMARY, baseline=None)
    assert result.deleted == []
    assert_reported(result, ("Sleep", "Tomo has no record of the text it analysed"))


def test_a_source_without_a_record_goes_when_the_new_note_holds_it_whole(pass2):
    result = pass2([item()], baseline=None)
    assert result.deleted == [NOTE]
    assert_reported(result)


def test_a_failed_read_keeps_the_source_although_the_run_goes_on(pass2):
    result = pass2([item()], note=KadoConnectionError("down"))
    assert [a["action"] for a in result.doc["actions"]] == ["move_note"]
    assert_reported(result, ("Sleep", "could not read it while writing the instructions"))


def test_the_recording_stays_with_its_transcript(pass2):
    result = pass2([item(audio_peer="Sleep.m4a")], template=SUMMARY, baseline=None)
    assert result.deleted == []
    assert_reported(result, ("Sleep", "no record"), ("Sleep.m4a", "together with its transcript"))


def test_a_ticked_delete_is_protected_the_same(pass2):
    assert pass2([], skipped=[TICKED]).deleted == [NOTE]


def test_a_ticked_delete_without_a_record_stays(pass2):
    result = pass2([], skipped=[TICKED], baseline=None)
    assert result.deleted == []
    assert_reported(result, ("Sleep", "no record"))


def test_a_source_with_two_deletions_is_reported_once(pass2):
    result = pass2([], daily(), [TICKED], baseline=None)
    assert len(result.doc["tomo"]["delete_withdrawals"]) == 2
    assert_reported(result, ("Sleep", "no record"))


def test_two_sources_kept_for_one_reason_are_both_reported(pass2):
    other = {"id": "S03", "source_path": "Walk", "item_key": f"{INBOX}Walk.md", "disposition": "delete_source"}
    result = pass2([], skipped=[TICKED, other], baseline=None, notes={f"{INBOX}Walk.md": BODY})
    assert result.deleted == []
    assert_reported(result, ("Sleep", "no record"), ("Walk", "no record"))


@pytest.mark.parametrize("top", ["---\n", "---\nt: x\n--- \n", "---\nt: x\n----\n"])
def test_text_between_two_rules_at_the_top_keeps_the_source(pass2, top):
    source = f"{top}Dreamt of rain.\n---\n{BODY}"
    result = pass2([item()], note=source, baseline=source)
    assert result.deleted == []
    assert_reported(result, ("Sleep", "the text between the two --- lines at its top"))
    assert "Dreamt" not in result.stderr + result.md + json.dumps(result.doc)


def test_text_at_the_top_keeps_a_source_pass_2_does_not_read(pass2, tmp_path):
    source = f"---\nDreamt of rain.\n---\n{BODY}"
    (tmp_path / REGISTRY.parent).mkdir()
    source_baselines.record(FakeKado({NOTE: source}), RUN, [NOTE], tmp_path / REGISTRY)
    result = pass2([], daily(), note=source, baseline=None)
    assert result.deleted == []
    assert_reported(result, ("Sleep", "the text between the two --- lines at its top"))


def test_a_renamed_attachment_means_the_new_note_does_not_hold_the_source_whole(pass2, tmp_path):
    picture = f"{INBOX}map.png"
    renamed = [{"source": picture, "remedy": "rename", "proposed_name": "map 2.png"}]
    result = pass2([item(attachments=[picture])], note=f"{BODY}![[map.png]]\n", baseline=None, remedies=renamed)
    (filed,) = [p for p in (tmp_path / "tomo-tmp" / "rendered").glob("*.md") if p.name != "instructions.md"]
    assert "![[map 2.png]]" in filed.read_text(encoding="utf-8"), "the embed was rewritten"
    assert result.deleted == []
    assert_reported(result, ("Sleep", "no record"))


def test_a_source_a_tag_handler_used_is_protected_the_same(pass2):
    group = {"handler": "log", "target_path": "Efforts/Log.md", "marker": "## Log", "composed_block": "- x",
             "source_paths": [NOTE], "placement": "inside"}
    assert pass2(groups=[group]).deleted == [NOTE]
    result = pass2(groups=[{**group, "source_paths": [f"{INBOX}Other.md"]}])
    assert result.deleted == []
    assert_reported(result, ("Other", "no record"))


# ── A part of the content was not filed ──────────────────────────────────────


def test_a_missing_daily_note_keeps_the_source_of_note_and_entry(pass2):
    result = pass2([item()], daily(), notes={DAILY: None})
    assert result.deleted == []
    assert_reported(
        result, ("Sleep", "its daily note does not exist"),
        also=["- ⚠️ **Not changed:** the log entry in [[2026-12-27]] — there is no daily note for this day"])


def test_a_clash_and_no_record_together_do_not_stop_the_run(pass2):
    twins = [item(), item("S03", audio_peer="Sleep.m4a")]
    result = pass2(twins, template=SUMMARY, baseline=None)
    assert result.deleted == []
    assert_reported(
        result, ("Sleep", "no record"), ("Sleep.m4a", "together with its transcript"),
        also=["- ⚠️ **Not filed:** [[Sleep log]] — another approved note claims the same place"])


def test_a_note_that_could_not_be_made_keeps_the_source_of_a_ticked_delete(pass2):
    result = pass2([item(template="T/gone.md")], daily(), [TICKED])
    assert result.rc == 1, "a note that was not rendered is an error as before"
    assert result.deleted == []
    assert "a note you approved from it could not be created" in result.relay[0]


def test_a_note_of_an_older_document_without_its_path_keeps_the_source_too(pass2):
    result = pass2([item(template="T/gone.md", item_key=None)], daily(), [TICKED])
    assert result.deleted == []
    assert "a note you approved from it could not be created" in result.relay[0]


def test_an_unconfirmed_source_keeps_its_daily_entry_from_deleting_it(pass2):
    result = pass2([item()], daily(), notes={NOTE: None})
    assert result.deleted == []
    assert "a note you approved from it could not be created" in result.relay[0]
