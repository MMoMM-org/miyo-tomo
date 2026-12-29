#!/usr/bin/env python3
# version: 0.2.0
"""test_052_already_applied.py — a resumed delivery whose set is finished in Hashi asks for nothing more (052 T3.4).

The scripts run through `main(argv)` against tests/note_fake_vault. A mutation falsifies:

- `already_applied` missing, or a path named beside it: `test_a_finished_note_set_*`, `test_a_finished_amendment_*`; for a
  set that is gone, `test_052_set_gone_or_outdated.test_a_set_applied_and_cleaned_up_gets_no_readable_file`;
- one finished action taken for all, or for the move, and `note_path` named although Hashi moved the note:
  `test_a_partly_applied_note_set_*`;
- a set that waits, or was written again, called applied: `test_a_note_set_that_waits_*`, `test_an_amendment_that_waits_*`;
- another set at the path taken for this one: `test_worked_through_*`.

All data is synthetic; every file goes to tmp_path.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TESTS_DIR.parent / "tomo" / "scripts"))
sys.path.insert(0, str(TESTS_DIR))

import test_052_set_gone_or_outdated as gone  # noqa: E402
import test_amend_instructions as amend  # noqa: E402
import test_note_instructions as note  # noqa: E402
from lib import landed_set, note_meta  # noqa: E402

inst, vault, amendment = note.inst, note.vault, gone.amendment      # fixtures
APPLIED, DROPPED, OPEN = {"applied": True}, {"dropped": True}, {}
FILES = ("note_path", "instructions_json", "instructions_md")


def mark(vault, js, *marks) -> None:
    """Hashi's marks on the actions of the set, in their order."""
    doc = json.loads(vault.text(js))
    for action, changes in zip(doc["actions"], marks, strict=True):
        action.update(changes)
    vault.files[js] = json.dumps(doc, indent=4).encode("utf-8")


# ── /note ────────────────────────────────────────────────────────────────────


def worked_on_draft(inst, capsys, vault, move, deletion) -> tuple:
    """A draft whose delivery failed at the readable file; then Hashi carried out what the marks say."""
    stem, meta, inbox_note, js, md = gone.stopped(inst, capsys, vault)
    mark(vault, js, move, deletion)
    if move == APPLIED:
        vault.files[meta.destination_file()] = vault.files.pop(inbox_note)
    if deletion == APPLIED:
        del vault.files[note.SOURCE]
    return stem, inbox_note, js, md


@pytest.mark.parametrize("move, deletion", [(APPLIED, APPLIED), (APPLIED, DROPPED), (DROPPED, DROPPED)],
                         ids=["both applied", "deletion dropped", "both dropped"])
def test_a_finished_note_set_asks_for_nothing(inst, capsys, vault, move, deletion):
    stem, _, _, md = worked_on_draft(inst, capsys, vault, move, deletion)
    rc, _, out, _, err = note._deliver(capsys, stem)
    assert rc == 0 and out["status"] == "delivered" and out["already_applied"] is True, err
    assert [key for key in FILES if key in out] == []
    assert out["source_marked"] is (deletion != APPLIED) and "source_mark" in out["steps_done"]
    assert md in vault.files and not note_meta.stage_dir(inst, stem).exists()


@pytest.mark.parametrize("move, deletion", [(APPLIED, OPEN), (OPEN, DROPPED)], ids=["deletion open", "move open"])
def test_a_partly_applied_note_set_is_still_to_be_applied(inst, capsys, vault, move, deletion):
    stem, inbox_note, js, md = worked_on_draft(inst, capsys, vault, move, deletion)
    rc, _, out, _, err = note._deliver(capsys, stem)
    assert rc == 0 and out["status"] == "delivered" and "already_applied" not in out, err
    left = {} if move == APPLIED else {"note_path": inbox_note}
    assert {key: out[key] for key in FILES if key in out} == {**left, "instructions_json": js, "instructions_md": md}


@pytest.mark.parametrize("run", ["the first", "a resume", "a resume after the set was deleted"])
def test_a_note_set_that_waits_is_not_called_applied(inst, capsys, vault, run):
    if run == "the first":
        stem = note._ready(inst, capsys, vault)
    else:
        stem = gone.stopped(inst, capsys, vault)[0]
    _, inbox_note, js, md = note._paths(inst, stem)
    if run == "a resume after the set was deleted":
        del vault.files[js]
    rc, _, out, _, err = note._deliver(capsys, stem)
    assert rc == 0 and out["status"] == "delivered" and "already_applied" not in out, err
    assert [out[key] for key in FILES] == [inbox_note, js, md] and js in vault.files


# ── /amend ───────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("marks, note_changed", [(APPLIED, True), (DROPPED, True), (DROPPED, False)],
                         ids=["applied", "dropped", "dropped, note unchanged"])
def test_a_finished_amendment_asks_for_nothing(amendment, capsys, marks, note_changed):
    fake, stem, stage, js, md = amendment
    mark(fake, js, marks)
    if note_changed:
        fake.files[amend.TARGET] = amend.NOTE + "\nThe amendment.\n"
    rc, out, err = amend._deliver(capsys, stem)
    assert rc == 0 and out == {"status": "delivered", "already_applied": True, "target": amend.TARGET,
                               "anchor": amend.ANCHOR}, err
    assert md in fake.files and not stage.exists()


@pytest.mark.parametrize("deleted", [False, True], ids=["set waits", "set deleted"])
def test_an_amendment_that_waits_is_not_called_applied(amendment, capsys, deleted):
    fake, stem, _, js, md = amendment
    if deleted:
        del fake.files[js]
    rc, out, err = amend._deliver(capsys, stem)
    assert rc == 0 and out == {"status": "delivered", "instructions_json": js, "instructions_md": md,
                               "target": amend.TARGET, "anchor": amend.ANCHOR}, err


# ── the comparison ───────────────────────────────────────────────────────────


BUILT = json.dumps({"generated": "2026-12-29T10:00:00Z", "actions": [{"id": "I01"}, {"id": "I02"}]})


def landed(*marks, generated="2026-12-29T10:00:00Z") -> str:
    return json.dumps({"generated": generated,
                       "actions": [{"id": f"I0{i}", **changes} for i, changes in enumerate(marks, 1)]})


@pytest.mark.parametrize("text, built, expected", [
    (landed(APPLIED, DROPPED), BUILT, True),
    (landed(APPLIED, OPEN), BUILT, False),
    (landed(OPEN, OPEN), BUILT, False),
    (landed(APPLIED, APPLIED, generated="2020-01-01T00:00:00Z"), BUILT, False),
    ('{"actions": []}', '{"actions": []}', False),
    ("not json", BUILT, False),
    (None, BUILT, False),
], ids=["all finished", "one open", "untouched", "another set", "no action", "unreadable", "no set found"])
def test_worked_through_means_every_action_of_this_set(text, built, expected):
    assert landed_set.worked_through(text, built) is expected
