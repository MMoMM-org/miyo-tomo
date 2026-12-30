"""test_052_note_looks_at_its_source.py — `/note` deletes no source that holds text no hash covers (spec 052 T5.5).

`new` reads the source, `deliver` writes the set, and hours can lie between them. What the user types between two `---`
lines at the top of the source meanwhile is in no hash, so Hashi would delete it with the note. The runs go through
note-instructions.py as the skill calls it.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

import test_052_note_source_hash as base
from lib.kado_client import KadoConnectionError, KadoToolError
from test_052_note_source_hash import BODY, SOURCE, TOP_TEXT, inst, note, set_of, sha, vault  # noqa: F401 — fixtures

STOPS = "the text between the two --- lines at its top"


def kinds(vault, js) -> list[str]:  # noqa: F811
    return [a["action"] for a in set_of(vault, js)["actions"]]


def test_text_typed_at_the_top_while_the_draft_was_open_keeps_the_source(inst, capsys, vault):  # noqa: F811
    stem = note._ready(inst, capsys, vault)
    vault.files[SOURCE] = TOP_TEXT
    _, _, js, md = note._paths(inst, stem)
    rc, _, out, raw, err = note._deliver(capsys, stem)
    assert rc == 0 and (out["source_stays"], out["source_stays_reason"]) == (True, "text-at-top")
    assert kinds(vault, js) == ["move_note"] and "Delete" not in vault.text(md).split("## ")[-1]
    assert note.MARKER not in raw + err


@pytest.mark.parametrize("error", [KadoConnectionError("down"), KadoToolError("private words", code="FORBIDDEN")])
def test_a_source_that_cannot_be_read_stays(inst, capsys, vault, monkeypatch, error):  # noqa: F811
    stem = note._ready(inst, capsys, vault)
    real = vault.read_note
    monkeypatch.setattr(vault, "read_note", lambda path: (_ for _ in ()).throw(error) if path == SOURCE else real(path))
    _, _, js, _ = note._paths(inst, stem)
    rc, _, out, raw, err = note._deliver(capsys, stem)
    assert rc == 0 and out["source_stays"] is True and "source_stays_reason" not in out
    assert kinds(vault, js) == ["move_note"] and "private words" not in raw + err


def test_an_unchanged_source_and_new_properties_are_deleted_as_before(inst, capsys, vault):  # noqa: F811
    stem = note._ready(inst, capsys, vault)
    vault.files[SOURCE] = f"---\nmood: calm\n---\n{BODY}"
    _, _, js, _ = note._paths(inst, stem)
    assert "source_stays" not in note._deliver(capsys, stem)[2]
    assert set_of(vault, js)["actions"][1]["expected_body_sha256"] == sha(BODY)


def test_a_source_that_is_gone_keeps_its_deletion(inst, capsys, vault):  # noqa: F811
    stem = note._ready(inst, capsys, vault)
    del vault.files[SOURCE]
    _, _, js, _ = note._paths(inst, stem)
    assert note._deliver(capsys, stem)[0] == 0 and kinds(vault, js) == ["move_note", "delete_source"]


@pytest.mark.parametrize("step", ["json", "md"])
def test_a_resumed_delivery_builds_the_set_that_landed(inst, capsys, vault, monkeypatch, step):  # noqa: F811
    """The text came after the set was in the inbox: judged again, the set would be another one than the landed."""
    stem = note._ready(inst, capsys, vault)
    _, _, js, md = note._paths(inst, stem)
    if step == "json":
        base.killed_after_the_set(vault, monkeypatch, note.ni, stem)
    else:
        vault.fail[("write_note", md)] = KadoToolError("x")
        assert note._deliver(capsys, stem)[0] == 1
        vault.fail.clear()
    landed = vault.files[js]
    vault.files[SOURCE] = TOP_TEXT
    rc, _, out, _, err = note._deliver(capsys, stem)
    assert rc == 0 and out["status"] == "delivered" and "source_stays" not in out, err
    assert vault.files[js] == landed and md in vault.files


def test_a_resume_after_the_text_was_found_says_the_same(inst, capsys, vault):  # noqa: F811
    stem = note._ready(inst, capsys, vault)
    vault.files[SOURCE] = TOP_TEXT
    _, _, js, md = note._paths(inst, stem)
    vault.fail[("write_note", md)] = KadoToolError("x")
    assert note._deliver(capsys, stem)[0] == 1
    vault.fail.clear()
    vault.files[SOURCE] = f"{BODY}\n"
    rc, _, out, _, err = note._deliver(capsys, stem)
    assert rc == 0 and out["source_stays_reason"] == "text-at-top" and kinds(vault, js) == ["move_note"], err


def test_a_set_that_was_never_written_is_judged_at_the_resume(inst, capsys, vault):  # noqa: F811
    stem = note._ready(inst, capsys, vault)
    _, _, js, _ = note._paths(inst, stem)
    vault.fail[("write_file", js)] = KadoToolError("x")
    assert note._deliver(capsys, stem)[0] == 1
    vault.fail.clear()
    vault.files[SOURCE] = TOP_TEXT
    assert note._deliver(capsys, stem)[2]["source_stays"] is True and kinds(vault, js) == ["move_note"]


def test_a_set_written_again_is_judged_again(inst, capsys, vault):  # noqa: F811
    """The user deleted the undelivered set; the note still waits in the inbox."""
    stem = note._ready(inst, capsys, vault)
    _, _, js, md = note._paths(inst, stem)
    vault.fail[("write_note", md)] = KadoToolError("x")
    assert note._deliver(capsys, stem)[0] == 1
    vault.fail.clear()
    del vault.files[js]
    vault.files[SOURCE] = TOP_TEXT
    assert note._deliver(capsys, stem)[2]["source_stays"] is True and kinds(vault, js) == ["move_note"]


def test_the_view_and_the_skill_give_the_reason(inst, capsys, vault):  # noqa: F811
    vault.files[SOURCE] = TOP_TEXT
    stem = note._ready(inst, capsys, vault)
    view = (base.note_meta.stage_root(inst) / base.note_meta.VIEW_FILE).read_text(encoding="utf-8")
    assert STOPS in view and "is deleted when you apply" not in view
    assert json.loads(note._stage(capsys, stem)[1])["source_stays_reason"] == "text-at-top"
    skill = Path(base.TESTS_DIR.parent / "tomo/dot_claude/skills/note-from-template/SKILL.md").read_text(encoding="utf-8")
    assert skill.count('With `source_stays_reason: "text-at-top"`, end that line instead with') == 1 and skill.count(STOPS) == 1
