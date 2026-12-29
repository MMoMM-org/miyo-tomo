#!/usr/bin/env python3
# version: 0.4.0
"""test_052_set_gone_or_outdated.py — resuming a draft whose set is from before the update, or gone (052 T3.4).

The scripts run through `main(argv)` against tests/note_fake_vault. A mutation falsifies:

- an older set taken for a foreign one (`exists`), or `source_stays` reported beside it: `test_an_older_set_*`;
- an older set stopped although nothing in it is left to apply, or anything written for it, the source mark included:
  `test_an_older_set_with_nothing_left_*`; one with an open action called finished: `test_an_older_set_stops_*`;
- another draft's older set taken for this one's: `test_an_older_set_with_another_generated_*`;
- a recorded set that is gone never written again: `test_a_deleted_*`;
- "gone" taken for "applied": `test_a_deleted_set_still_meets_the_destination_check`, `test_a_set_gone_with_its_note_*`
  and `test_an_edited_note_*`;
- a readable file for a set that is gone after it was applied, or a report without `already_applied`:
  `test_a_set_applied_and_cleaned_up_*`;
- a Kado error taken for an answer: `test_a_kado_error_*`.

All data is synthetic; every file goes to tmp_path.
"""
from __future__ import annotations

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
from lib import note_meta  # noqa: E402
from lib.kado_client import KadoError  # noqa: E402

inst, vault = note.inst, note.vault                    # fixtures
SOURCE = note.SOURCE
SKILL = TESTS_DIR.parent / "tomo" / "dot_claude" / "skills" / "note-from-template" / "SKILL.md"


def stopped(inst, capsys, vault, at="instructions_md") -> tuple:
    """A draft whose note and set landed and whose delivery then failed at ``at``."""
    stem = note._ready(inst, capsys, vault)
    meta, inbox_note, js, md = note._paths(inst, stem)
    failing = ("write_note", md) if at == "instructions_md" else ("write_frontmatter", SOURCE)
    vault.fail[failing] = KadoError("503")
    assert note._deliver(capsys, stem)[0] == 1
    vault.fail.clear()
    vault.writes.clear()
    return stem, meta, inbox_note, js, md


def from_before_the_update(inst, vault, stem, js, recorded=True, move=None, deletion=None) -> bytes:
    """Draft and set as a Tomo before the update left them: no hash in either. ``move`` and ``deletion``: the mark on
    that action."""
    path = note_meta.stage_dir(inst, stem) / "meta.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    del raw["source_body_sha256"]
    if not recorded:
        raw.update(steps_done=["note"], failed_step="instructions_json")
    else:
        raw.update(steps_done=["note", "instructions_json"], failed_step="")
    path.write_text(json.dumps(raw), encoding="utf-8")
    doc = json.loads(vault.text(js))
    del doc["actions"][1]["expected_body_sha256"]
    for action, mark in zip(doc["actions"], (move, deletion), strict=True):
        action.update({mark: True} if mark else {})
    vault.files[js] = json.dumps(doc, indent=4).encode("utf-8")
    return vault.files[js]


def hashi_files(vault, meta, inbox_note) -> None:
    vault.files[meta.destination_file()] = vault.files.pop(inbox_note)
    vault.files.pop(SOURCE, None)


# ── a set from before the update ─────────────────────────────────────────────


@pytest.mark.parametrize("recorded", [True, False])
@pytest.mark.parametrize("move", [None, "applied"], ids=["untouched", "partly applied"])
def test_an_older_set_stops_with_a_reason_of_its_own(inst, capsys, vault, recorded, move):
    stem, meta, inbox_note, js, md = stopped(inst, capsys, vault)
    held = from_before_the_update(inst, vault, stem, js, recorded, move)
    if move:
        vault.files[meta.destination_file()] = vault.files.pop(inbox_note)
    rc, exists, out, raw, err = note._deliver(capsys, stem)
    assert rc == 1 and exists is None
    assert out["status"] == "set-outdated" and out["step"] == "instructions_json" and out["instructions_json"] == js
    assert "source_stays" not in out and out["exists_path"] == ""
    assert "built before the update" in err and note.MARKER not in raw + err and js not in err
    assert vault.files[js] == held and vault.writes == [] and vault.merges == []
    assert note_meta.stage_dir(inst, stem).is_dir()


@pytest.mark.parametrize("recorded", [True, False])
@pytest.mark.parametrize("deletion, at_source", [
    ("applied", None), ("applied", "a new note under the old name\n"), ("dropped", "the source, kept\n")],
    ids=["applied", "applied, the name is taken again", "deletion dropped"])
def test_an_older_set_with_nothing_left_to_apply_is_finished(inst, capsys, vault, recorded, deletion, at_source):
    stem, meta, inbox_note, js, _ = stopped(inst, capsys, vault)
    from_before_the_update(inst, vault, stem, js, recorded, "applied", deletion)
    hashi_files(vault, meta, inbox_note)
    if at_source:
        vault.files[SOURCE] = at_source
    held, recorded_steps = dict(vault.files), note._meta(inst, stem).steps_done
    rc, exists, out, _, err = note._deliver(capsys, stem)
    assert rc == 0 and exists is None and err == ""
    assert out == {"status": "delivered", "step": "", "already_applied": True, "source_marked": False,
                   "steps_done": recorded_steps, "frozen": True, "exists_path": ""}
    assert vault.files == held and not note_meta.stage_dir(inst, stem).exists()


@pytest.mark.parametrize("mark", [None, "applied"], ids=["open", "finished"])
def test_an_older_set_with_another_generated_stays_a_taken_name(inst, capsys, vault, mark):
    """The same path and source, but not this draft's set: it neither outdates nor finishes the draft."""
    stem, _, _, js, _ = stopped(inst, capsys, vault)
    doc = json.loads(from_before_the_update(inst, vault, stem, js, True, mark, mark))
    vault.files[js] = json.dumps({**doc, "generated": "2020-01-01T00:00:00Z"}).encode("utf-8")
    held = dict(vault.files)
    rc, _, out, _, _ = note._deliver(capsys, stem)
    assert rc == 3 and (out["status"], out["exists_path"]) == ("exists", js)
    assert vault.files == held and note_meta.stage_dir(inst, stem).is_dir()


def test_an_older_set_deleted_by_hand_is_delivered_again_without_the_deletion(inst, capsys, vault):
    stem, _, inbox_note, js, md = stopped(inst, capsys, vault)
    from_before_the_update(inst, vault, stem, js)
    assert note._deliver(capsys, stem)[2]["status"] == "set-outdated"
    del vault.files[js]
    rc, _, out, _, err = note._deliver(capsys, stem)
    assert rc == 0 and out["status"] == "delivered" and out["source_stays"] is True, err
    doc = json.loads(vault.text(js))
    assert [a["action"] for a in doc["actions"]] == ["move_note"]
    jsonschema.validate(doc, json.loads(note.HASHI_SCHEMA.read_text(encoding="utf-8")))
    assert vault.writes == [js, md] and inbox_note in vault.files and SOURCE in vault.files
    assert not note_meta.stage_dir(inst, stem).exists()


def test_an_older_readable_file_left_behind_stops_and_can_be_finished(inst, capsys, vault):
    stem, _, _, js, md = stopped(inst, capsys, vault, "source_mark")
    from_before_the_update(inst, vault, stem, js)
    del vault.files[js]
    rc, _, out, _, _ = note._deliver(capsys, stem)
    assert rc == 3 and out["exists_path"] == md and "source_stays" not in out
    del vault.files[md]
    assert note._deliver(capsys, stem)[0] == 0 and "delete_source" not in vault.text(js)


def test_an_older_set_without_a_deletion_is_finished(inst, capsys, vault):
    stem = note._ready(inst, capsys, vault, note.GOOD_DRAFT, "--keep-source", "true")
    _, _, js, md = note._paths(inst, stem)
    vault.fail[("write_note", md)] = KadoError("503")
    assert note._deliver(capsys, stem)[0] == 1
    vault.fail.clear()
    path = note_meta.stage_dir(inst, stem) / "meta.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    del raw["source_body_sha256"]
    path.write_text(json.dumps(raw), encoding="utf-8")
    assert note._deliver(capsys, stem)[0] == 0 and md in vault.files


# ── a recorded set that is gone ──────────────────────────────────────────────


@pytest.mark.parametrize("at", ["instructions_md", "source_mark"])
def test_a_deleted_set_whose_note_waits_is_written_again(inst, capsys, vault, at):
    stem, _, _, js, md = stopped(inst, capsys, vault, at)
    vault.files.pop(js), vault.files.pop(md, None)
    rc, _, out, _, err = note._deliver(capsys, stem)
    assert rc == 0 and out["status"] == "delivered", err
    assert vault.writes == [js, md] and js in vault.files and md in vault.files


def test_a_deleted_set_still_meets_the_destination_check(inst, capsys, vault):
    stem, meta, _, js, md = stopped(inst, capsys, vault)
    del vault.files[js]
    vault.files[meta.destination_file()] = "somebody else's note"
    rc, _, out, _, _ = note._deliver(capsys, stem)
    assert rc == 3 and out["exists_path"] == meta.destination_file() and vault.writes == []


def test_a_set_applied_and_cleaned_up_gets_no_readable_file(inst, capsys, vault):
    stem, meta, inbox_note, js, md = stopped(inst, capsys, vault)
    hashi_files(vault, meta, inbox_note)
    del vault.files[js]
    rc, _, out, _, err = note._deliver(capsys, stem)
    assert rc == 0 and out["status"] == "delivered" and "source_stays" not in out, err
    assert out["already_applied"] is True and not {"note_path", "instructions_json", "instructions_md"} & set(out)
    assert vault.writes == [] and md not in vault.files and not note_meta.stage_dir(inst, stem).exists()


def test_an_older_set_applied_and_cleaned_up_says_nothing_of_the_source(inst, capsys, vault):
    stem, meta, inbox_note, js, _ = stopped(inst, capsys, vault)
    from_before_the_update(inst, vault, stem, js)
    hashi_files(vault, meta, inbox_note)
    del vault.files[js]
    rc, _, out, _, _ = note._deliver(capsys, stem)
    assert rc == 0 and "source_stays" not in out


def test_a_set_gone_with_its_note_stops(inst, capsys, vault):
    stem, _, inbox_note, js, _ = stopped(inst, capsys, vault)
    del vault.files[js], vault.files[inbox_note]
    rc, exists, out, raw, err = note._deliver(capsys, stem)
    assert rc == 1 and exists is None and out["status"] == "set-gone"
    assert vault.writes == [] and vault.merges == [] and note_meta.stage_dir(inst, stem).is_dir()
    assert err.startswith("note-instructions: ") and note.MARKER not in raw + err


def test_a_set_that_may_never_have_landed_is_not_taken_for_applied(inst, capsys, vault):
    stem, meta, inbox_note, js, _ = stopped(inst, capsys, vault)
    from_before_the_update(inst, vault, stem, js, recorded=False)
    hashi_files(vault, meta, inbox_note)
    del vault.files[js]
    rc, _, out, _, _ = note._deliver(capsys, stem)
    assert rc == 3 and out["exists_path"] == meta.destination_file() and vault.writes == []


@pytest.mark.parametrize("gone", [False, True])
def test_a_kado_error_at_the_set_fails_the_step(inst, capsys, vault, monkeypatch, gone):
    """One failed read, then Kado answers again: the run must not go on with a guessed state."""
    stem, _, _, js, _ = stopped(inst, capsys, vault)
    from_before_the_update(inst, vault, stem, js)
    if gone:
        del vault.files[js]
    real, errors = vault.path_exists, [KadoError("503")]

    def fails_once(path):
        if path == js and errors:
            raise errors.pop()
        return real(path)

    monkeypatch.setattr(vault, "path_exists", fails_once)
    rc, _, out, _, _ = note._deliver(capsys, stem)
    assert rc == 1 and (out["status"], out["step"]) == ("failed", "instructions_json")
    assert "source_stays" not in out and vault.writes == []


# ── /amend ───────────────────────────────────────────────────────────────────


@pytest.fixture
def amendment(tmp_path, capsys, monkeypatch):
    """An amendment whose set landed and whose delivery then failed at the readable file."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "vault-config.yaml").write_text(amend.CONFIG, encoding="utf-8")
    fake = nfv.NoteFakeVault({amend.TARGET: amend.NOTE})
    monkeypatch.setattr(amend.ai, "KadoClient", fake)
    stem, stage = amend._drafted(tmp_path, capsys)
    js, md = amend._paths(stem)
    fake.fail[("write_note", md)] = KadoError("503")
    assert amend._deliver(capsys, stem)[0] == 1
    fake.fail.clear()
    fake.writes.clear()
    return fake, stem, stage, js, md


def test_an_edited_note_whose_set_is_gone_answers_changed(amendment, capsys):
    fake, stem, stage, js, md = amendment
    del fake.files[js]
    fake.files[amend.TARGET] = amend.NOTE + "\nMy own edit.\n"
    rc, out, _ = amend._deliver(capsys, stem)
    assert rc == 0 and out == {"status": "changed", "frozen": True, "stem": stem}
    assert fake.writes == [] and md not in fake.files and stage.is_dir()


def test_a_deleted_amendment_set_is_written_again_when_the_note_is_unchanged(amendment, capsys):
    fake, stem, stage, js, md = amendment
    before = fake.files.pop(js)
    rc, out, _ = amend._deliver(capsys, stem)
    assert rc == 0 and out["status"] == "delivered"
    assert fake.writes == [js, md] and fake.files[js] == before and not stage.exists()


def test_a_kado_error_at_the_amendment_set_is_no_changed_note(amendment, capsys):
    fake, stem, stage, js, _ = amendment
    fake.files[amend.TARGET] = amend.NOTE + "\nThe amendment.\n"
    fake.fail[("path_exists", js)] = KadoError("503")
    rc, out, _ = amend._deliver(capsys, stem)
    assert rc == 1 and out is None and stage.is_dir()


# ── the skill ────────────────────────────────────────────────────────────────

STEP_10 = "## 10. A set from an earlier delivery"
TO_STEP_10 = ("When the `deliver` output carries `already_applied: true`, or its `status` is `set-outdated` or `set-gone`, "
              "answer it as step 10 says instead of the list below.")
GIVEN_PATHS = "Otherwise name only the paths the output carries."


def test_step_7_sends_the_outputs_of_an_earlier_set_to_step_10():
    """In place of the blank line under the heading: the eval case's patches hold the line numbers below it."""
    text = SKILL.read_text(encoding="utf-8")
    assert text.count(TO_STEP_10) == text.count(GIVEN_PATHS) == 1
    assert f"\n## 7. Deliver\n{TO_STEP_10} {GIVEN_PATHS}\n```bash\npython3 scripts/note-instructions.py deliver" in text


@pytest.mark.parametrize("sentence", [
    "Only for the `deliver` outputs step 7 sends here.",
    "On exit 0 with `already_applied` true, say that every change in the instruction set was already applied or dropped in "
    "Hashi and that the draft is finished.",
    "List no files and do not ask the user to apply anything.",
    "When `source_marked` is true, say in one line that the source was marked.",
    "When it is false and `steps_done` holds `source_mark`, say in one line that the source was not marked and may have "
    "been moved or deleted.",
    "On exit 1 with `status` `set-outdated`, say that the instruction set at `instructions_json` was built before the "
    "update, that nothing was written and that the draft stays.",
    "Then say both ways on. Not applied in Hashi yet: the user deletes `instructions_json` and, when it is there, "
    "`instructions_md` in Obsidian, leaves the note where it is, and the draft is delivered again.",
    "Already applied with the older Hashi: the draft is dropped. Ask `1 Deliver again · 2 Drop · 3 Keep`.",
    "Deliver again: once the user says the set is deleted, rerun `deliver` and answer it as step 7 says.",
    "Drop: name `instructions_json` and, when they are there, `instructions_md` and `note_path` so the user can delete them "
    "in Obsidian, then run `drop`. Keep: leave the draft for a later `/note`.",
    "On exit 1 with `status` `set-gone`, say that neither the instruction set nor the note is where the delivery left it, "
    "that Tomo cannot tell whether the set was applied and that nothing was written; then ask `1 Drop · 2 Keep`.",
    "Drop: name `instructions_md` so the user can delete it in Obsidian when it is there, then run `drop`. Keep: leave the "
    "draft for a later `/note`.",
])
def test_the_skill_says_what_to_do(sentence):
    text = SKILL.read_text(encoding="utf-8")
    assert text.count(sentence) == 1
    assert sentence in text.split(f"\n{STEP_10}\n", 1)[1].split("\n## ", 1)[0]
