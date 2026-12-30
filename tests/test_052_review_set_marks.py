#!/usr/bin/env python3
# version: 0.1.1
"""test_052_review_set_marks.py — a delivered review set that Hashi worked on (spec 052 T3.4, brought forward).

Hashi writes three things into a delivered set: `applied: true`, `dropped: true` (the user dropped the change) and a
new value in one of the five compared `expected_*` fields. No producer writes `dropped`, and only some of the fields
exist today, so the sets are built by hand. Mechanisms a mutation falsifies:

- `landed_set.is_finished` counting `dropped: true`: the state, `may_be_overwritten` and the probe tests;
- `landed_set` naming each of the five fields, and no other `expected*` key: the comparison and the
  two resume tests;
- the rerun asking `may_be_overwritten` and `drop` asking `any_applied`: the rerun and drop tests;
- `stem_state` probing the first action that is not finished: the probe tests;
- `write_steps` recognising the landed set before it chooses between `_overwrite_step` and
  `StagedDelivery.deliver_step`, whose own comparison refuses a set with no action applied: the resume tests;
- `generated` staying in the comparison: `test_an_earlier_runs_equal_set_is_still_written_over`.

All data is synthetic.
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent
if str(TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(TESTS_DIR))

from review_deliver_helpers import (  # noqa: E402,F401 — doc_mod, ins, instance are fixtures
    DOC, LANDED, SET_JSON, SET_MD, STEM, meta_of, ready, set_json_of, vault, writes,
    doc_mod, ins, instance,
)
from note_fake_vault import Killed  # noqa: E402
from review_state_helpers import (  # noqa: E402
    APPROVED, COPY, INBOX, SET, TARGET, _doc, _insert, _move, _probes, _set, _set_bytes, _vault,
)
from lib import landed_set as ls  # noqa: E402
from lib import review_state as rs  # noqa: E402
from lib import set_check  # noqa: E402

__all__ = ["doc_mod", "ins", "instance"]            # fixtures, used by name

REVIEW = _doc("2026-W13", "week", APPROVED)
COMPLETE = {"steps_done": ["set_json", "set_md", "doc_mark"], "failed_step": ""}
FRESH = {"steps_done": [], "failed_step": "", "withdrawn": False}
READ, REPLACED = "a" * 64, "b" * 64
REPLACED_BY_HASHI = ("expected_line", "expected_value", "expected_block_sha256", "expected_body_sha256",
                     "expected_section_sha256")
NEVER_REPLACED = ("expected", "expected_absent", "expected_absent_marker", "content", "target_path", "id")


def _dropped(action: dict) -> dict:
    return {**{k: v for k, v in action.items() if k != "applied"}, "dropped": True}


WAITS, DONE, DROPPED = _insert(), _insert(True), _dropped(_insert())


# ---------------------------------------------------------------- the state

@pytest.mark.parametrize("actions, state", [
    ((DROPPED,), "applied"),
    ((DROPPED, DROPPED), "applied"),
    ((DONE, DROPPED), "applied"),
    ((DONE, DROPPED, WAITS), "open"),
    ((DONE, WAITS), "open"),
    ((DROPPED, WAITS), "delivered"),
    ((WAITS,), "delivered"),
])
def test_a_set_reads_by_its_finished_actions(actions, state):
    assert rs.review_state(REVIEW, COMPLETE, _set(*actions), target_exists=True) == state
    assert len(rs.STATES) == 6


@pytest.mark.parametrize("value", [False, "true", "yes", 1, None])
def test_only_true_marks_an_action_dropped(value):
    unmarked = {**_insert(), "dropped": value}
    assert rs.all_finished(_set(unmarked)) is False
    assert rs.review_state(REVIEW, COMPLETE, _set(unmarked), target_exists=True) == "delivered"


@pytest.mark.parametrize("actions", [(DROPPED,), (DONE, DROPPED)])
def test_a_finished_set_beside_a_fresh_record_is_an_earlier_runs(actions):
    assert rs.review_state(REVIEW, FRESH, _set(*actions)) == "open"


@pytest.mark.parametrize("actions, finished, overwritable", [
    ((DROPPED,), True, True), ((DONE,), True, True), ((DONE, DROPPED), True, True),
    ((DONE, WAITS), False, True), ((DROPPED, WAITS), False, False), ((WAITS,), False, False), ((), False, False),
])
def test_the_predicates_of_a_rerun(actions, finished, overwritable):
    held = _set(*actions)
    assert rs.all_finished(held) is finished and rs.may_be_overwritten(held) is overwritable


def test_an_unreadable_or_absent_set_is_never_finished():
    for held in (None, {}, {"actions": ["nope"]}):
        assert rs.all_finished(held) is False and rs.may_be_overwritten(held) is False


# ---------------------------------------------------------------- the probes

def test_a_dropped_move_is_neither_probed_nor_refused():
    vault_, fake = _vault({SET: _set_bytes(_dropped(_move()), _insert()), TARGET: "# t\n", COPY: "# t\n"})
    assert rs.stem_state(vault_, REVIEW, COMPLETE, STEM, INBOX) == "delivered"
    assert _probes(fake) == [("read_file", SET), ("read_frontmatter", TARGET)], "the waiting insert's target only"
    assert rs.review_state(REVIEW, COMPLETE, _set(_dropped(_move()), _insert()), target_exists=True,
                           inbox_copy_exists=True) == "delivered"


def test_a_dropped_section_action_is_neither_probed_nor_missing():
    gone = _dropped(_insert(target="Calendar/gone.md"))
    vault_, fake = _vault({SET: _set_bytes(gone, _insert()), TARGET: "# t\n"})
    assert rs.stem_state(vault_, REVIEW, COMPLETE, STEM, INBOX) == "delivered"
    assert ("read_frontmatter", "Calendar/gone.md") not in _probes(fake)
    other = {"id": "I02", "action": "edit_frontmatter", "applied": False}
    assert rs.review_state(REVIEW, COMPLETE, _set(gone, other), target_exists=False) == "delivered"


def test_the_waiting_action_behind_a_dropped_one_still_decides():
    vault_, _ = _vault({SET: _set_bytes(_dropped(_insert()), _move()), TARGET: "# t\n", COPY: "# t\n"})
    assert rs.stem_state(vault_, REVIEW, COMPLETE, STEM, INBOX) == "move-refused"
    vault_, _ = _vault({SET: _set_bytes(_dropped(_move()), _insert())})
    assert rs.stem_state(vault_, REVIEW, COMPLETE, STEM, INBOX) == "target-missing"


def test_a_fully_dropped_set_costs_no_probe():
    vault_, fake = _vault({SET: _set_bytes(_dropped(_move()))})
    assert rs.stem_state(vault_, REVIEW, COMPLETE, STEM, INBOX) == "applied"
    assert _probes(fake) == [("read_file", SET)]


# ---------------------------------------------------------------- the comparison

@pytest.mark.parametrize("field", REPLACED_BY_HASHI)
def test_the_comparison_ignores_what_hashi_replaces(field):
    landed, held = _set({**_insert(), field: READ}), _set({**_insert(), field: REPLACED, "dropped": True})
    before = copy.deepcopy(held)
    assert ls.without_hashi_marks(held) == ls.without_hashi_marks(landed)
    assert held == before, "the set itself is not changed"


@pytest.mark.parametrize("field", NEVER_REPLACED)
def test_the_comparison_sees_every_other_difference(field):
    assert ls.without_hashi_marks(_set({**_insert(), field: "x"})) != ls.without_hashi_marks(
        _set({**_insert(), field: "y"}))


def test_the_comparison_sees_another_run_and_refuses_an_unreadable_set():
    other = {**_set(_insert()), "generated": "2026-01-01T00:00:00Z"}
    assert ls.without_hashi_marks(other) != ls.without_hashi_marks(_set(_insert()))
    assert ls.without_hashi_marks(None) is None and ls.without_hashi_marks({}) is None


# ---------------------------------------------------------------- the resumed delivery

def _put(fake, doc: dict) -> bytes:
    """Hashi's rewrite of the set: other bytes than Tomo's (indent 4), a new `modified`."""
    fake.files[SET_JSON] = (json.dumps(doc, indent=4) + "\n").encode("utf-8")
    fake._bump(SET_JSON)
    return fake.files[SET_JSON]


def _payloads(instance) -> Path:
    return instance / "tomo-tmp" / "review" / STEM / "payloads.json"


def _killed_at_set_json(doc_mod, ins, instance, monkeypatch, capsys, extra: dict | None = None):
    """A delivery of two actions killed after the set JSON landed and before the step was recorded. The second
    action and ``extra``, the fields a later producer adds, stand in the stored payload and in the landed set."""
    cli, fake = ready(doc_mod, ins, instance, monkeypatch, capsys, vault(LANDED))

    def die():
        raise Killed()
    fake.after_write[SET_JSON] = die
    with pytest.raises(Killed):
        cli("deliver", "--stem", STEM)
    capsys.readouterr()
    assert meta_of(instance)["failed_step"] == "set_json" and meta_of(instance)["steps_done"] == []
    doc = set_json_of(fake)
    doc["actions"][0].update(extra or {})
    doc["actions"].append({**doc["actions"][0], "id": "I02"})
    text = json.dumps(doc, indent=2, ensure_ascii=False) + "\n"
    stored = json.loads(_payloads(instance).read_text(encoding="utf-8"))
    stored["payloads"]["set_json"] = text
    _payloads(instance).write_text(json.dumps(stored), encoding="utf-8")
    fake.files[SET_JSON] = text.encode("utf-8")
    fake.events.clear()
    return cli, fake


MARKS = {
    "applied": ({"applied": True}, {"applied": True}),
    "partly-applied": ({"applied": True}, {}),
    "dropped": ({"dropped": True}, {"dropped": True}),
    "partly-dropped": ({"dropped": True}, {}),
    "applied-and-dropped": ({"applied": True}, {"dropped": True}),
    "replaced": ({"expected_section_sha256": REPLACED}, {}),
    "dropped-and-replaced": ({"dropped": True}, {"expected_section_sha256": REPLACED}),
    "applied-and-replaced": ({"applied": True}, {"expected_section_sha256": REPLACED}),
}


@pytest.mark.parametrize("marks", MARKS.values(), ids=list(MARKS))
def test_a_resume_keeps_the_landed_set_hashi_worked_on(doc_mod, ins, instance, monkeypatch, capsys, marks):
    cli, fake = _killed_at_set_json(doc_mod, ins, instance, monkeypatch, capsys)
    doc = set_json_of(fake)
    for action, mark in zip(doc["actions"], marks):
        action.update(mark)
    held = _put(fake, doc)
    _, out, err = cli("deliver", "--stem", STEM)
    assert out["status"] == "resumed" and err == "", out
    assert fake.files[SET_JSON] == held, "byte for byte what Hashi wrote"
    assert writes(fake) == [("write_note", SET_MD), ("write_note", DOC)]
    assert meta_of(instance)["steps_done"] == ["set_json", "set_md", "doc_mark"]


@pytest.mark.parametrize("applied", [False, True], ids=["none-applied", "one-applied"])
@pytest.mark.parametrize("field", REPLACED_BY_HASHI)
def test_a_resume_keeps_the_landed_set_with_a_replaced_expectation(doc_mod, ins, instance, monkeypatch, capsys,
                                                                   field, applied):
    """Both ways to the write: `deliver_step` with no action applied, `_overwrite_step` with one."""
    cli, fake = _killed_at_set_json(doc_mod, ins, instance, monkeypatch, capsys, {field: READ})
    doc = set_json_of(fake)
    doc["actions"][0]["applied"] = applied
    doc["actions"][1][field] = REPLACED
    held = _put(fake, doc)
    _, out, _ = cli("deliver", "--stem", STEM)
    assert out["status"] == "resumed" and fake.files[SET_JSON] == held, out


@pytest.mark.parametrize("field", NEVER_REPLACED)
def test_a_resume_over_a_set_that_differs_elsewhere_is_name_taken(doc_mod, ins, instance, monkeypatch, capsys, field):
    monkeypatch.setattr(set_check, "require_deliverable", lambda *_: None)   # "x" stands for any value
    cli, fake = _killed_at_set_json(doc_mod, ins, instance, monkeypatch, capsys, {field: "x"})
    doc = set_json_of(fake)
    doc["actions"][0].update({field: "y", "dropped": True})
    held = _put(fake, doc)
    _, out, _ = cli("deliver", "--stem", STEM)
    assert out["status"] == "refused" and out["problems"] == ["name-taken"] and out["step"] == "set_json", out
    assert fake.files[SET_JSON] == held and writes(fake) == []


@pytest.mark.parametrize("marks, status", [
    (({"dropped": True}, {"dropped": True}), "resumed"), (({"applied": True}, {}), "resumed"),
    (({"dropped": True}, {}), "refused"),
])
def test_a_resume_meets_the_set_of_an_earlier_run_by_the_same_rule(doc_mod, ins, instance, monkeypatch, capsys, marks,
                                                                   status):
    """`_resume_stored` asks `may_be_overwritten` as the rerun does: a waiting earlier set stays `name-taken`."""
    cli, fake = _killed_at_set_json(doc_mod, ins, instance, monkeypatch, capsys)
    own = set_json_of(fake)
    earlier = {**copy.deepcopy(own), "generated": "2026-01-01T00:00:00Z"}
    for action, mark in zip(earlier["actions"], marks):
        action.update(mark)
    held = _put(fake, earlier)
    _, out, _ = cli("deliver", "--stem", STEM)
    assert out["status"] == status, out
    if status == "resumed":
        assert set_json_of(fake) == own
    else:
        assert out["problems"] == ["name-taken"] and fake.files[SET_JSON] == held


# ---------------------------------------------------------------- the rerun and drop

def _rerun_over(doc_mod, ins, instance, monkeypatch, capsys, *marks: dict, **changes):
    """A fresh record beside the set an earlier run delivered: the very actions this run builds, marked as given;
    ``changes`` go into the envelope."""
    cli, fake = ready(doc_mod, ins, instance, monkeypatch, capsys, vault(LANDED))
    meta_path = _payloads(instance).with_name("meta.json")
    meta, doc_text = meta_path.read_text(encoding="utf-8"), fake.files[DOC]
    assert cli("deliver", "--stem", STEM)[1]["status"] == "delivered"
    built = set_json_of(fake)
    meta_path.write_text(meta, encoding="utf-8")                # the record and the document before the delivery
    fake.files[DOC] = doc_text
    earlier = {**copy.deepcopy(built), **changes}
    earlier["actions"] = [{**earlier["actions"][0], "id": f"I{n:02d}", **mark} for n, mark in enumerate(marks, start=1)]
    held = _put(fake, earlier)
    fake.events.clear()
    return cli, fake, built, held


@pytest.mark.parametrize("marks", [({"dropped": True},), ({"dropped": True}, {"dropped": True}),
                                   ({"applied": True}, {"dropped": True}), ({"applied": True}, {})])
def test_a_rerun_writes_over_a_finished_or_partly_applied_set(doc_mod, ins, instance, monkeypatch, capsys, marks):
    cli, fake, built, _ = _rerun_over(doc_mod, ins, instance, monkeypatch, capsys, *marks,
                                      generated="2026-01-01T00:00:00Z")
    _, out, _ = cli("preview", "--stem", STEM)
    assert out["problems"] == [] and out["set_finished"] is ({} not in marks), out
    _, out, err = cli("deliver", "--stem", STEM)
    assert out["status"] == "delivered" and err == "", out
    assert set_json_of(fake) == built and meta_of(instance)["set_replaced"] is True


def test_a_rerun_beside_dropped_and_waiting_actions_is_set_exists(doc_mod, ins, instance, monkeypatch, capsys):
    cli, fake, _, held = _rerun_over(doc_mod, ins, instance, monkeypatch, capsys, {"dropped": True}, {},
                                     generated="2026-01-01T00:00:00Z")
    _, out, _ = cli("preview", "--stem", STEM)
    assert out["problems"] == ["set-exists"] and out["set_finished"] is False, out
    _, out, _ = cli("deliver", "--stem", STEM)
    assert out["status"] == "refused" and out["problems"] == ["set-exists"], out
    assert fake.files[SET_JSON] == held and writes(fake) == []


@pytest.mark.parametrize("mark", [{"applied": True}, {"dropped": True}], ids=["applied", "dropped"])
def test_an_earlier_runs_equal_set_is_still_written_over(doc_mod, ins, instance, monkeypatch, capsys, mark):
    """The earlier set holds the same actions with another hash, which the comparison ignores: only `generated`,
    the time of the run's Pass 1, tells it from this run's own set."""
    cli, fake, built, _ = _rerun_over(doc_mod, ins, instance, monkeypatch, capsys,
                                      {**mark, "expected_section_sha256": REPLACED}, generated="2026-01-01T00:00:00Z")
    same_time = {**set_json_of(fake), "generated": built["generated"]}
    assert ls.without_hashi_marks(same_time) == ls.without_hashi_marks(built), "nothing but `generated` differs"
    _, out, _ = cli("deliver", "--stem", STEM)
    assert out["status"] == "delivered", out
    assert set_json_of(fake) == built, "this run's set: its hash, no mark"


@pytest.mark.parametrize("marks, status", [
    (({"dropped": True}, {"dropped": True}), "withdrawn"), (({"dropped": True}, {}), "withdrawn"),
    (({"applied": True}, {"dropped": True}), "refused"),
])
def test_drop_refuses_only_an_applied_action(doc_mod, ins, instance, monkeypatch, capsys, marks, status):
    cli, fake = _killed_at_set_json(doc_mod, ins, instance, monkeypatch, capsys)
    doc = set_json_of(fake)
    for action, mark in zip(doc["actions"], marks):
        action.update(mark)
    held = _put(fake, doc)
    _, out, _ = cli("drop", "--stem", STEM)
    assert out["status"] == status, out
    if status == "refused":
        assert out["problems"] == ["already-applied"] and fake.files[SET_JSON] == held
    else:
        assert set_json_of(fake)["actions"] == []
