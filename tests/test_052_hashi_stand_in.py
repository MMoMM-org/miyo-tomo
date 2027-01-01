#!/usr/bin/env python3
# version: 0.1.0
"""test_052_hashi_stand_in.py — the stand-in for Hashi's apply does what Hashi does (052 T5.1).

SDD "Consumer contract (Hashi)". The end-to-end tests are worth what `hashi_stand_in` is worth. So it runs the vectors both
repos share, and the 65 whole sets of `fixtures/052-by-hand` with what Hashi's `InstructionExecutor` (0.36.0) left of each.
The rules those sets do not reach (the ledger, dropped and applied actions) are tested one by one below.

All data is synthetic.
"""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

import pytest

import hashi_stand_in as hashi
import hashi_stand_in_text as text_rules

FIXTURES = Path(__file__).parent / "fixtures"


def vectors(name: str, key: str) -> list:
    cases = json.loads((FIXTURES / "052-guard-vectors" / f"{name}.json").read_text(encoding="utf-8"))[key]
    return [pytest.param(case, id=case["name"]) for case in cases]


RECORDED = json.loads((FIXTURES / "052-by-hand" / "sets.json").read_text(encoding="utf-8"))["cases"]


def as_set(actions: list[dict]) -> dict:
    return {"schema_version": "5", "type": "tomo-instructions", "generated": "2026-12-30T00:00:00Z", "profile": None, "actions": actions}


# ── The shared vectors ───────────────────────────────────────────────────────


@pytest.mark.parametrize("case", vectors("texts", "bodies"))
def test_a_body(case):
    action = {"action": "delete_source", "source_path": "x.md"}
    assert hashi.seen(case["content"], action) == ("expected_body_sha256", case["canonical"], case["sha256"])


@pytest.mark.parametrize("case", vectors("texts", "blocks"))
def test_a_block(case):
    lines = [line.removesuffix("\r") for line in case["lines"]]
    assert "\n".join(lines) == case["canonical"]
    content = "\n".join(["%% a %%", *case["lines"], "%% b %%"])
    seen = hashi.seen(content, {"action": "replace_between_markers", "start_marker": "%% a %%", "end_marker": "%% b %%"})
    # A fence that is opened and not closed hides the end marker, in Hashi too.
    odd = sum(text_rules.FENCE.match(line) is not None for line in case["lines"]) % 2
    assert seen == (None if odd else ("expected_block_sha256", case["canonical"], case["sha256"]))
    if section := case.get("section_of"):
        found = hashi.seen(hashi.lf(section["note"]), {"action": "replace_section", "anchor": {"type": "heading", "value": section["heading"]}})
        assert found == ("expected_section_sha256", case["canonical"], case["sha256"])


@pytest.mark.parametrize("case", vectors("trackers", "cases"))
def test_a_tracker(case):
    if case["syntax"] == "checkbox":
        lines = hashi.lf(case["content"]).split("\n")
        found = {f"- [{mark}] {case['field']}" for mark in "x "} & {line.removesuffix("\r") for line in lines}
        assert (None if not found else "true" if f"- [x] {case['field']}" in found else "") == case["expected"]
        return
    seen = hashi.seen(hashi.lf(case["content"]), {"action": "update_tracker", **case})
    assert (seen and seen[2]) == case["expected"]


@pytest.mark.parametrize("case", vectors("lines", "find_line"))
def test_a_relationship_line(case):
    seen = hashi.seen(case["content"], {"action": "add_relationship", "marker": case["marker"]})
    assert (seen and seen[2]) == case["expected_line"]


@pytest.mark.parametrize("case", vectors("link-to-moc-applied", "cases"))
def test_an_entry_of_a_moc(case):
    path = case["actions"][0]["target_moc_path"]
    actions = [{"source_note_title": None, **a} for a in case["actions"]]
    run = hashi.apply({path: case["moc"]}, as_set(actions))
    assert (run.files[path], list(run.outcomes.values())) == (case["expected"]["text"], case["expected"]["kinds"])


# ── Whole sets, recorded from Hashi's executor ───────────────────────────────


def comparable(files: dict) -> dict:
    """The properties parsed: Hashi and the stand-in write YAML with other libraries."""
    return {path: hashi.properties(text) for path, text in files.items()}


@pytest.mark.parametrize("case", [pytest.param(case, id=case["name"]) for case in RECORDED])
def test_a_recorded_set(case):
    run = hashi.apply(case["files"], as_set(case["actions"]))
    assert comparable(run.files) == comparable(case["after"])
    assert sorted(i for i, kind in run.outcomes.items() if kind in (hashi.APPLIED, hashi.DONE)) == sorted(case["applied"])


# ── What those sets do not reach ─────────────────────────────────────────────

NOTE, PICTURE = "In/a.md", "In/a.png"


def deletion(text: str, **more) -> dict:
    _field, _text, value = hashi.seen(text, {"action": "delete_source", "source_path": NOTE})
    return {"id": "I02", "action": "delete_source", "source_path": NOTE, "reason": "x", "depends_on": [], "expected_body_sha256": value, **more}


PICTURE_MOVE = {"id": "I01", "action": "move_asset", "source": PICTURE, "destination": "Files/b.png"}


def test_a_link_rewritten_by_the_set_is_no_edit():
    """SDD "Example: the set's own change"."""
    text = "See ![[a.png]].\n"
    run = hashi.apply({NOTE: text, PICTURE: ""}, as_set([PICTURE_MOVE, deletion(text)]), relink=True)
    assert run.outcomes == {"I01": "applied", "I02": "applied"} and set(run.files) == {"Files/b.png"}


def test_an_edit_stays_an_edit_when_the_set_rewrites_the_link_too():
    text = "See ![[a.png]].\n"
    run = hashi.apply({NOTE: f"{text}Mine.\n", PICTURE: ""}, as_set([PICTURE_MOVE, deletion(text)]), relink=True)
    assert run.refused == {"I02": "expected_body_sha256"} and run.files[NOTE] == "See ![[b.png]].\nMine.\n"


def test_an_action_that_is_dropped_or_applied_is_not_tried_again_and_only_the_applied_one_counts():
    text = "Text.\n"
    for mark, kind, there in (("dropped", "skipped-dependency", {NOTE, PICTURE}), ("applied", "applied", {PICTURE})):
        run = hashi.apply({NOTE: text, PICTURE: ""}, as_set([{**PICTURE_MOVE, mark: True}, deletion(text, depends_on=["I01"])]))
        assert run.outcomes == {"I02": kind} and set(run.files) == there


def test_a_second_run_makes_nothing_twice_and_checks_a_refusal_anew():
    text = "Text.\n"
    first = hashi.apply({NOTE: "Mine.\n", PICTURE: ""}, as_set([PICTURE_MOVE, deletion(text)]))
    assert first.refused == {"I02": "expected_body_sha256"}
    second = hashi.apply({**first.files, NOTE: text}, first.doc)
    assert second.outcomes == {"I02": "applied"} and set(second.files) == {"Files/b.png"}


@pytest.mark.parametrize("change, why", [
    (lambda a: a[1].pop("expected_body_sha256"), "'expected_body_sha256' is a required property"),
    (lambda a: a[1].update(expected_body_sha256="x"), "is not valid under any of the given schemas"),
    # A move takes no `depends_on` at all, so this one needs two deletions.
    (lambda a: a.__setitem__(0, {**a[1], "id": "I01", "depends_on": ["I02"]}), "names an action that runs later"),
    (lambda a: a[1].update(note="x"), "is not valid under any of the given schemas")],
    ids=["a field is missing", "no hash", "needs a later action", "a field it does not know"])
def test_a_set_hashi_does_not_accept_applies_nothing(change, why):
    actions = [{**PICTURE_MOVE, "action": "move_note", "source": "In/n.md", "destination": "Out/n.md", "title": "n"}, deletion("x")]
    hashi.apply({}, as_set(copy.deepcopy(actions)))
    change(actions)
    with pytest.raises(hashi.SetRefused, match=why):
        hashi.apply({}, as_set(actions))


def test_a_skip_is_applied_and_changes_nothing():
    run = hashi.apply({NOTE: "Text.\n"}, as_set([{"id": "I01", "action": "skip", "source_path": NOTE, "reason": "x"}]))
    assert run.outcomes == {"I01": "applied"} and run.files == {NOTE: "Text.\n"}


def test_a_need_that_is_not_in_the_set_withholds():
    run = hashi.apply({NOTE: "Text.\n"}, as_set([deletion("Text.\n", depends_on=["I09"])]))
    assert run.outcomes == {"I02": "skipped-dependency"} and NOTE in run.files


def test_the_log_holds_no_text():
    run = hashi.apply({NOTE: "Secret text.\n"}, as_set([deletion("Other secret.\n")]))
    assert run.log == [f"I02 delete_source failed delete_source refused: expected_body_sha256 in {NOTE} changed since Tomo read it"]
    assert hashlib.sha256(b"Secret text.").hexdigest() not in run.log[0]
