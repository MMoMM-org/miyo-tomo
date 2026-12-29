#!/usr/bin/env python3
# version: 0.1.0
"""test_052_note_source_hash.py — the source hash of /note, and finishing a draft whose set Hashi worked on (052 T3.4).

PRD F4-AC1 to AC4. The scripts run through `main(argv)` against tests/note_fake_vault. A mutation falsifies:

- the hash taken at `deliver` instead of `new`: `test_an_edit_after_new_is_not_what_hashi_expects`;
- a deletion without a hash: `test_a_draft_from_before_the_update_deletes_nothing_and_says_so`;
- a landed set compared as text only: `test_a_set_hashi_worked_on_does_not_block_the_draft` and the /amend one;
- any set taken for the draft's own: `test_another_set_at_the_path_still_stops`.

All data is synthetic; every file goes to tmp_path.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import jsonschema
import pytest

TESTS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TESTS_DIR.parent / "tomo" / "scripts"))
sys.path.insert(0, str(TESTS_DIR))

import note_fake_vault as nfv  # noqa: E402
import test_amend_instructions as amend  # noqa: E402
import test_note_instructions as note  # noqa: E402
from lib import landed_set, note_meta  # noqa: E402
from lib.kado_client import KadoError  # noqa: E402

inst, vault = note.inst, note.vault                    # fixtures
SOURCE = note.SOURCE
BODY = f"raw meeting text {note.MARKER}"
TOP_TEXT = f"---\n# Just a thought\n---\n{BODY}\n"


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def set_of(vault, js) -> dict:
    return json.loads(vault.text(js))


def older_draft(inst, stem) -> None:
    """meta.json as a Tomo before the update wrote it."""
    path = note_meta.stage_dir(inst, stem) / "meta.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    del raw["source_body_sha256"]
    path.write_text(json.dumps(raw), encoding="utf-8")


def killed_after_the_set(vault, monkeypatch, module, stem) -> None:
    """The set lands and the process dies before the step is recorded."""
    real = vault.write_file

    def write_then_die(path, data, expected_modified=None):
        real(path, data, expected_modified)
        raise nfv.Killed()

    monkeypatch.setattr(vault, "write_file", write_then_die)
    with pytest.raises(nfv.Killed):
        module.main(["deliver", "--stem", stem])
    monkeypatch.setattr(vault, "write_file", real)


def hashi_writes(vault, js, **marks) -> bytes:
    """Hashi's rewrite of the set: other bytes than Tomo's, marks on every action."""
    doc = set_of(vault, js)
    for action in doc["actions"]:
        action.update(marks)
        if "expected_body_sha256" in action:
            action["expected_body_sha256"] = "b" * 64
    vault.files[js] = json.dumps(doc, indent=4).encode("utf-8")
    return vault.files[js]


# ── the hash ─────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("content, body", [
    (f"{BODY}\n", BODY), (f"---\ntags: x\n---\n\r\n{BODY}  \r\n\r\nmore\r\n\r\n", f"{BODY}\n\nmore"), ("", "")])
def test_the_set_expects_the_body_new_read(inst, capsys, vault, content, body):
    vault.files[SOURCE] = content
    stem = note._ready(inst, capsys, vault)
    _, _, js, md = note._paths(inst, stem)
    rc, _, out, _, _ = note._deliver(capsys, stem)
    assert rc == 0 and "source_stays" not in out
    doc = set_of(vault, js)
    assert doc["actions"][1]["expected_body_sha256"] == sha(body)
    jsonschema.validate(doc, json.loads(note.HASHI_SCHEMA.read_text(encoding="utf-8")))
    assert sha(body) not in vault.text(md)


def test_an_edit_after_new_is_not_what_hashi_expects(inst, capsys, vault):
    stem = note._ready(inst, capsys, vault)
    vault.files[SOURCE] += "added while the draft was open\n"
    _, _, js, _ = note._paths(inst, stem)
    assert note._deliver(capsys, stem)[0] == 0
    assert set_of(vault, js)["actions"][1]["expected_body_sha256"] == sha(BODY)


def test_a_resumed_delivery_uses_the_hash_of_new(inst, capsys, vault):
    stem = note._ready(inst, capsys, vault)
    _, _, js, _ = note._paths(inst, stem)
    vault.fail[("write_file", js)] = KadoError("503")
    assert note._deliver(capsys, stem)[0] == 1
    vault.fail.clear()
    vault.files[SOURCE] += "added before the resume\n"
    assert note._deliver(capsys, stem)[0] == 0
    assert set_of(vault, js)["actions"][1]["expected_body_sha256"] == sha(BODY)


# ── no hash, no deletion ─────────────────────────────────────────────────────


def _assert_kept_and_said(inst, capsys, vault, stem):
    view = (note_meta.stage_root(inst) / note_meta.VIEW_FILE).read_text(encoding="utf-8")
    assert "is deleted when you apply" not in view and f"Source {SOURCE} stays in the inbox" in view
    _, _, js, _ = note._paths(inst, stem)
    rc, _, out, raw, err = note._deliver(capsys, stem)
    assert rc == 0 and out["source_stays"] is True
    assert [a["action"] for a in set_of(vault, js)["actions"]] == ["move_note"]
    assert note.MARKER not in raw + err


def test_a_draft_from_before_the_update_deletes_nothing_and_says_so(inst, capsys, vault):
    stem = note._ready(inst, capsys, vault)
    older_draft(inst, stem)
    staged = json.loads(note._stage(capsys, stem)[1])
    assert staged["source_stays"] is True and staged["frozen"] is False
    _assert_kept_and_said(inst, capsys, vault, stem)


def test_text_no_hash_covers_keeps_the_source(inst, capsys, vault):
    vault.files[SOURCE] = TOP_TEXT
    _assert_kept_and_said(inst, capsys, vault, note._ready(inst, capsys, vault))


def test_an_empty_answer_of_kado_is_no_empty_note(inst, capsys, vault, monkeypatch):
    monkeypatch.setattr(vault, "read_note", lambda path: {})
    stem = json.loads(note._run(["new", "--template", note.TEMPLATE, "--source", SOURCE], capsys)[1])["stem"]
    assert note._meta(inst, stem).source_body_sha256 == ""


@pytest.mark.parametrize("extra, source", [(("--keep-source", "true"), True), ((), False)])
def test_nothing_is_said_when_no_deletion_was_wanted(inst, capsys, vault, extra, source):
    stem = note._ready(inst, capsys, vault, note.GOOD_DRAFT, *extra, source=source)
    older_draft(inst, stem)
    assert "source_stays" not in json.loads(note._stage(capsys, stem)[1])
    assert "source_stays" not in note._deliver(capsys, stem)[2]


@pytest.mark.parametrize("value", ["abc", None, 7, "A" * 64])
def test_a_damaged_hash_makes_the_draft_unusable(inst, capsys, vault, value):
    stem = note._ready(inst, capsys, vault)
    path = note_meta.stage_dir(inst, stem) / "meta.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps({**raw, "source_body_sha256": value}), encoding="utf-8")
    assert note._deliver(capsys, stem)[0] == 2


def test_the_skill_tells_the_user():
    line = 'When either reports `source_stays: true`, the source is not deleted: write "Source <source path> stays in'
    skill = TESTS_DIR.parent / "tomo" / "dot_claude" / "skills" / "note-from-template" / "SKILL.md"
    assert skill.read_text(encoding="utf-8").count(line) == 1


# ── a landed set Hashi worked on ─────────────────────────────────────────────


@pytest.mark.parametrize("marks", [{}, {"dropped": True}, {"applied": True}])
def test_a_set_hashi_worked_on_does_not_block_the_draft(inst, capsys, vault, monkeypatch, marks):
    stem = note._ready(inst, capsys, vault)
    meta, inbox_note, js, md = note._paths(inst, stem)
    killed_after_the_set(vault, monkeypatch, note.ni, stem)
    capsys.readouterr()
    held = hashi_writes(vault, js, **marks)
    if marks.get("applied"):
        vault.files[meta.destination_file()] = vault.files.pop(inbox_note)
        del vault.files[SOURCE]
    rc, _, out, _, err = note._deliver(capsys, stem)
    assert rc == 0 and out["status"] == "delivered", (out, err)
    assert vault.files[js] == held and md in vault.files and not note_meta.stage_dir(inst, stem).exists()
    assert (inbox_note in vault.files) is not bool(marks.get("applied")), "no second copy of the note"


def test_a_recorded_set_applied_and_cleaned_up_does_not_block_the_draft(inst, capsys, vault):
    stem = note._ready(inst, capsys, vault)
    meta, inbox_note, js, md = note._paths(inst, stem)
    vault.fail[("write_note", md)] = KadoError("503")
    assert note._deliver(capsys, stem)[0] == 1
    vault.fail.clear()
    vault.files[meta.destination_file()] = vault.files.pop(inbox_note)
    del vault.files[js], vault.files[SOURCE]
    rc, _, out, _, _ = note._deliver(capsys, stem)
    assert rc == 0 and js not in vault.files and inbox_note not in vault.files, out


def test_a_waiting_set_still_meets_the_destination_check(inst, capsys, vault, monkeypatch):
    stem = note._ready(inst, capsys, vault)
    meta, _, js, _ = note._paths(inst, stem)
    killed_after_the_set(vault, monkeypatch, note.ni, stem)
    capsys.readouterr()
    vault.files[meta.destination_file()] = "somebody else's note"
    rc, _, out, _, _ = note._deliver(capsys, stem)
    assert rc == 3 and out["exists_path"] == meta.destination_file()


@pytest.mark.parametrize("change", ["title", "generated", "one action less", "no hash", "unreadable"])
def test_another_set_at_the_path_still_stops(inst, capsys, vault, monkeypatch, change):
    stem = note._ready(inst, capsys, vault)
    _, _, js, md = note._paths(inst, stem)
    killed_after_the_set(vault, monkeypatch, note.ni, stem)
    capsys.readouterr()
    doc = set_of(vault, js)
    if change == "title":
        doc["actions"][0]["title"] = "Other"
    elif change == "generated":
        doc["generated"] = "2020-01-01T00:00:00Z"
    elif change == "one action less":
        doc["actions"].pop()
    elif change == "no hash":
        del doc["actions"][1]["expected_body_sha256"]
    text = "not json" if change == "unreadable" else json.dumps(doc)
    vault.files[js] = text.encode("utf-8")
    rc, _, out, _, _ = note._deliver(capsys, stem)
    assert rc == 3 and out["exists_path"] == js and md not in vault.files
    assert vault.text(js) == text


@pytest.mark.parametrize("marks", [{"applied": True}, {"dropped": True}])
def test_an_amendment_hashi_worked_on_can_be_finished(tmp_path, capsys, monkeypatch, marks):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "vault-config.yaml").write_text(amend.CONFIG, encoding="utf-8")
    vault = nfv.NoteFakeVault({amend.TARGET: amend.NOTE})
    monkeypatch.setattr(amend.ai, "KadoClient", vault)
    stem, stage = amend._drafted(tmp_path, capsys)
    js, md = amend._paths(stem)
    killed_after_the_set(vault, monkeypatch, amend.ai, stem)
    capsys.readouterr()
    held = hashi_writes(vault, js, **marks)
    if marks.get("applied"):
        vault.files[amend.TARGET] = amend.NOTE + "\nThe amendment.\n"
    rc, out, _ = amend._deliver(capsys, stem)
    assert rc == 0 and out["status"] == "delivered", out
    assert vault.files[js] == held and md in vault.files and not stage.exists()


def test_an_amendment_that_waits_still_meets_the_changed_note(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "vault-config.yaml").write_text(amend.CONFIG, encoding="utf-8")
    vault = nfv.NoteFakeVault({amend.TARGET: amend.NOTE})
    monkeypatch.setattr(amend.ai, "KadoClient", vault)
    stem, _ = amend._drafted(tmp_path, capsys)
    killed_after_the_set(vault, monkeypatch, amend.ai, stem)
    capsys.readouterr()
    vault.files[amend.TARGET] = amend.NOTE + "\nMy own edit.\n"
    rc, out, _ = amend._deliver(capsys, stem)
    assert out["status"] == "changed" and amend._paths(stem)[1] not in vault.files


@pytest.mark.parametrize("landed, built", [("[]", "[]"), ("{}", "{}"), ("x", "x"), ('{"actions": [1]}', '{"actions": [1]}')])
def test_what_is_no_set_is_never_the_same_set(landed, built):
    assert landed_set.same_set(landed, built) is None
