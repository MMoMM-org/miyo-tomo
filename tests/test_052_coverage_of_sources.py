#!/usr/bin/env python3
# version: 0.1.0
"""test_052_coverage_of_sources.py — the coverage check knows a note and its source as the renderer does (spec 052 T5.5).

A source can yield several notes, and two sources in two folders can have one name. Looked up by the source alone, the check took one note
for the other and stopped a correct set; and it let one through in which a note was missing.
"""
from __future__ import annotations

import copy

import pytest

import producer_sweep_kit  # noqa: F401  puts the scripts on the path

from lib.instructions_diff_report import run_diff  # noqa: E402

WALKS, TRIP = "100 Inbox/Walks.md", "100 Inbox/Trip.md"


def item(number: int, title: str, *mocs: str, source: str = WALKS) -> dict:
    return {"id": f"S0{number}", "title": title, "source_path": source[10:-3], "item_key": source, "parent_mocs": list(mocs)}


def filed(number: int, title: str | None, source: str = WALKS) -> dict:
    return {"id": f"I0{number}", "action": "move_note", "source_inbox_item": source, **({"title": title} if title else {})}


def deleted(number: int, source: str = WALKS) -> dict:
    return {"id": f"I0{number}", "action": "delete_source", "source_path": source}


def entry(number: int, title: str, moc: str) -> dict:
    return {"id": f"I0{number}", "action": "link_to_moc", "target_moc": moc, "source_note_title": title, "depends_on": ["I01"]}


def left_out(*titles: str | None, source: str = WALKS) -> dict:
    """What the renderer records when the places of these notes are taken; their source stays then."""
    return {"destination_clashes": [{"dropped": [{"id": "I09", "action": "move_note", "title": title, "source_inbox_item": source}
                                                 for title in titles], "withdrawn_deletes": [source]}],
            "delete_withdrawals": [{"source_path": source}]}


def checked(items: list[dict], actions: list[dict], tomo: dict) -> int:
    return run_diff(copy.deepcopy({"confirmed_items": items}), copy.deepcopy({"profile": "miyo", "actions": actions, "tomo": tomo}))[0]


TWO = [item(1, "Morning", "Dikes"), item(2, "Evening")]
MORNING, EVENING, LINK, DELETE = filed(1, "Morning"), filed(2, "Evening"), entry(3, "Morning", "Dikes"), deleted(8)


@pytest.mark.parametrize("actions, tomo, code", [
    ([MORNING, EVENING, LINK, DELETE], {}, 0),
    ([EVENING], left_out("Morning"), 0),
    ([MORNING, LINK], left_out("Evening"), 0),
    ([], left_out("Morning", "Evening"), 0),
    ([], left_out("Evening", "Morning"), 0),
    ([MORNING, LINK], left_out(None), 1),
    ([MORNING], left_out("Evening"), 1),
    ([EVENING], left_out("Evening"), 1),
    ([MORNING, filed(2, "Morning"), LINK, DELETE], {}, 1),
    ([EVENING, filed(2, "Evening"), LINK, DELETE], {}, 1),
    ([filed(1, None), filed(2, None), LINK, DELETE], {}, 0),
], ids=["both filed", "the first left out", "the second left out", "both left out", "both, the second first", "a record without a title",
        "its entry missing", "the record names the other", "the first twice", "the second twice", "a set that names no titles"])
def test_two_notes_of_one_source_are_told_apart_by_their_title(actions, tomo, code):
    assert checked(TWO, actions, tomo) == code


@pytest.mark.parametrize("items, actions, tomo, code", [
    ([item(1, "Walk"), item(2, "Walk", source=TRIP)], [filed(1, "Walk"), deleted(8)], left_out("Walk", source=TRIP), 0),
    ([item(1, "Walk"), item(2, "Walk", source=TRIP)], [filed(2, "Walk", TRIP), deleted(8, TRIP)], left_out("Walk"), 0),
    ([item(1, "Walk"), item(2, "Walk", source=TRIP)], [filed(1, "Walk"), filed(2, "Walk"), deleted(7), deleted(8, TRIP)], {}, 1),
    ([item(1, "Walk")], [], left_out(None), 0),
], ids=["the second left out", "the first left out", "one filed twice", "one note, and a record without a title"])
def test_two_notes_with_one_title_are_told_apart_by_their_source(items, actions, tomo, code):
    assert checked(items, actions, tomo) == code


def test_the_line_of_the_missing_note_says_so(capsys):
    """Both lines said OK, because the source had been filed once."""
    assert checked(TWO, [MORNING, LINK, DELETE], {}) == 1
    lines = [line for line in capsys.readouterr().out.split("\n") if "file=[" in line]
    assert [("Morning" in line, "file=[OK]" in line) for line in lines] == [(True, True), (False, False)]
