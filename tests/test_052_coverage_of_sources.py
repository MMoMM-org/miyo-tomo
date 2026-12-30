#!/usr/bin/env python3
# version: 0.2.0
"""test_052_coverage_of_sources.py — the coverage check knows a note and its source as the renderer does (spec 052 T5.5).

A source can yield several notes, and two sources in two folders can have one name. Looked up by the source alone, the check took one note
for the other and stopped a correct set; and it let one through in which a note was missing. The same with deletions, which it counted per
note and per bare name.
"""
from __future__ import annotations

import copy
import json

import pytest

from inbox_run_checks import drive, settled
from inbox_run_kit import NOTES, WIRE, InboxRun, note
from producer_sweep_kit import INBOX, Bench
from tagged_notes_kit import A, LOG, ONE, Inbox

from lib.instructions_diff_report import run_diff  # noqa: E402
from lib.render_source_actions import group_id  # noqa: E402

WALKS, TRIP = "100 Inbox/Walks.md", "100 Inbox/Trip.md"


def item(number: int, title: str, *mocs: str, source: str = WALKS, **more) -> dict:
    return {"id": f"S0{number}", "title": title, "source_path": source[10:-3], "item_key": source, "parent_mocs": list(mocs), **more}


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


# ── What goes ────────────────────────────────────────────────────────────────

def keep_evening(text: str) -> str:
    wire = json.loads(text)
    [one] = [one for one in wire["suggestions"] if one["title"] == "Evening walk"]
    one["keep_source"] = True
    return json.dumps(wire)


@pytest.mark.parametrize("edits, how", [
    ({}, {"ticks": (("Evening walk", "Keep source files"),)}), ({WIRE: keep_evening}, {"in_hashi": True}),
], ids=["in the document", "in Hashi"])
def test_a_source_that_one_of_its_notes_keeps_stays(tmp_path, monkeypatch, capsys, edits, how):
    """The box stands at every note. With one of two ticked the renderer keeps the file, but the check expected its deletion for the other
    note, and no set was delivered."""
    run = InboxRun(Bench(tmp_path, monkeypatch, capsys), files={WALKS: "Along the private-dike.\n"},
                   analysed={WALKS: [note("Morning walk"), note("Evening walk")]})
    drive(run, edits, "between", **how)
    assert settled(run) == {} and WALKS in run.files
    assert {f"{NOTES}Morning walk.md", f"{NOTES}Evening walk.md"} <= run.files.keys()


def test_two_captures_of_one_name_both_go(tmp_path, monkeypatch, capsys):
    """They lie in two folders of the inbox. The check counted the name once and stopped the run."""
    run = Inbox(Bench(tmp_path, monkeypatch, capsys))
    namesake = f"{INBOX}sub/{A.removeprefix(INBOX)}"
    run.approve(run.suggest(ONE, {A: "log/Tomo", namesake: "log/Tomo"}))
    built = run.synthesize()
    assert list(built.inserted) == [LOG] and sorted(built.deleted) == sorted([A, namesake])


TAPE = {"audio_peer": "100 Inbox/Walks.m4a"}
NAMESAKE = "100 Inbox/sub/Walks.md"
BOTH = [filed(1, "Morning"), filed(2, "Evening")]
GROUP = {"handler": "log", "target_path": "Log.md", "marker": "## Captures", "composed_block": "x", "source_paths": [WALKS, NAMESAKE]}
INSERT = {"id": "I07", "action": "insert_under_marker", "target_path": "Log.md", "anchor": {"type": "heading", "value": "Captures"}, "content": "x"}
CAPTURES = [INSERT, deleted(8), deleted(9, NAMESAKE)]


def marked(disposition: str) -> dict:
    return {"source_path": "Walks", "item_key": WALKS, "disposition": disposition}


@pytest.mark.parametrize("items, skipped, groups, actions, code", [
    ([item(1, "Morning"), item(2, "Evening", keep_source=True)], [], [], BOTH, 0),
    ([item(1, "Morning"), item(2, "Evening", keep_source=True)], [], [], [*BOTH, deleted(8)], 1),
    ([item(1, "Morning", keep_source=True, **TAPE), item(2, "Evening", **TAPE)], [], [], BOTH, 0),
    ([item(1, "Morning", keep_source=True, **TAPE), item(2, "Evening", **TAPE)], [], [], [*BOTH, deleted(8), deleted(9, TAPE["audio_peer"])], 1),
    ([item(1, "Morning"), item(2, "Evening", source=TRIP, keep_source=True)], [], [], [filed(1, "Morning"), filed(2, "Evening", TRIP), deleted(8)], 0),
    ([item(1, "Morning"), {**item(2, "Evening", keep_source=True), "item_key": None}], [], [], BOTH, 0),
    ([item(1, "Morning"), item(2, "Evening")], [], [], BOTH, 1),
    ([], [], [GROUP], CAPTURES, 0),
    ([], [], [GROUP], [INSERT, deleted(8)], 1),
    ([], [], [GROUP, {**GROUP, "target_path": "Other.md"}], [*CAPTURES, {**INSERT, "id": "I06", "target_path": "Other.md"}], 0),
    ([item(1, "Morning")], [], [GROUP], [filed(1, "Morning"), *CAPTURES], 0),
    ([], [marked("delete_source")], [GROUP], CAPTURES, 0),
    ([], [marked("skip")], [GROUP], [*CAPTURES, {"id": "I06", "action": "skip", "source_path": WALKS}], 0),
], ids=["one keeps it", "one keeps it, and it goes", "with a recording", "with a recording, and both go", "another source is kept", "one keeps it, by its name only",
        "none goes",
        "two captures", "one of the captures stays", "two handlers take them", "a capture is a note's source too",
        "a capture is marked to go too", "a capture is a skipped note too"])
def test_a_deletion_is_expected_once_per_file_that_nobody_keeps(items, skipped, groups, actions, code):
    parsed = {"confirmed_items": items, "skipped": skipped, "approved_tag_handler_group_ids": [group_id(group) for group in groups]}
    assert run_diff(copy.deepcopy(parsed), {"profile": "miyo", "actions": copy.deepcopy(actions), "tomo": {}}, copy.deepcopy(groups))[0] == code


def test_of_a_daily_entry_and_two_captures_of_one_name_each_file_goes_once():
    day = {"date": "2026-12-20", "log_entries": [{"accepted": True, "content": "x", "source_stem": "Walks", "source_item_key": WALKS}]}
    parsed = {"daily_updates": [day], "approved_tag_handler_group_ids": [group_id(GROUP)]}
    actions = [{"id": "I01", "action": "update_log_entry", "date": "2026-12-20"}, *CAPTURES]
    assert run_diff(parsed, {"profile": "miyo", "actions": actions, "tomo": {}}, [GROUP])[0] == 0
