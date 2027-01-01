#!/usr/bin/env python3
# version: 0.1.0
"""test_052_end_to_end_lines.py — the changes `/inbox` does not make, applied to notes the user has edited (052 T5.1).

PRD F1 and F3, F5-AC3, F5-AC6; the partner of `test_052_end_to_end.py`. Relationship lines and properties come from `/moc-propose`
and `/garden-audit`, blocks and the "Tomo Review" section from `/review`. The sets are built by the scripts the runtime calls
(`test_052_sets_by_hand`, whose recorded results of Hashi's executor cover the same shapes), and `hashi_stand_in` applies them.

Both producers of lines read the note in Pass 2, so there are two moments: `between` proposal and set, and `after` the set. What
`/review` asks about a block that was edited before its set is built stands in `test_052_review_block_edited.py`.

All data is synthetic; every file goes to tmp_path.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

import hashi_stand_in as hashi
from producer_sweep_kit import CALLOUT, CASES, KINDS, PROPERTY, Bench, pass_2
from test_052_hashi_stand_in import as_set
from test_052_sets_by_hand import (  # noqa: F401
    EXTENDED, FILE, MOC, NIGHTS, PROPERTY_GONE, REPOINT, REST, UNLINK, WALK, by_hand, as_compared, delivered, garden, propose)

PLAIN = "# Walk\nup:: [[Old]]\nrelated:: [[Friend]]\n"
NO_PEER = "# Walk\nup:: [[Old]]\n\n> [!connect] Way\n"
NOTHING = "# Walk\n\n> [!connect] Way\n"
AS_PROPERTY = {**PROPERTY, "parent": CALLOUT["parent"]}
BROKEN, PARENTS = "up:: [[Gone]], [[Old]]\n\nsee [[Lost]]\n", "---\nup:\n  - \"[[Gone]]\"\n  - \"[[Old]]\"\n---\n# Walk\n"
UP, PEER, NEEDS = "up::", "related::", "skipped-dependency"
LINE, ABSENT = "expected_line", "expected_absent_marker"

# What drives the set, the note before, what the user makes of it; then what Hashi does not apply when that happened after the
# set. Links the user approved to remove are not missed.
LINES = {
    "a link more in up": (propose, MOC, PLAIN, ("[[Old]]", "[[Old]], [[Mine]]"), CALLOUT, {UP: LINE}),
    "a link more in related": (propose, MOC, PLAIN, ("[[Friend]]", "[[Friend]], [[Mine]]"), CALLOUT, {PEER: LINE, UP: NEEDS}),
    "a link more in up, an existing MOC": (propose, EXTENDED, PLAIN, ("[[Old]]", "[[Old]], [[Mine]]"), CALLOUT, {UP: LINE}),
    "words behind the link": (propose, MOC, PLAIN, ("[[Friend]]", "[[Friend]] (mine)"), CALLOUT, {PEER: LINE, UP: NEEDS}),
    "a related line that was not there": (propose, MOC, NO_PEER, ("\n\n>", "\nrelated:: [[Mine]]\n\n>"), CALLOUT, {PEER: ABSENT, UP: NEEDS}),
    "an up line that was not there": (propose, MOC, NOTHING, ("Way\n", "Way\n> up:: [[Mine]]\n"), CALLOUT, {UP: ABSENT}),
    "a property that was not there": (propose, MOC, "up:: [[Old]]\n", ("up::", "---\nrelated: \"[[Mine]]\"\n---\nup::"), AS_PROPERTY,
                                      {"related": "expected_absent", UP: NEEDS}),
    "a link more beside a broken one": (garden, REPOINT, BROKEN, ("[[Old]]", "[[Old]], [[Mine]]"), CALLOUT, {UP: LINE}),
    "a link more for an orphan": (garden, FILE, "up::\n", ("up::", "up:: [[Mine]]"), CALLOUT, {UP: LINE}),
    "a parent more in the property": (garden, {**PROPERTY_GONE, "up_value": ["[[Gone]]", "[[Old]]"]}, PARENTS, ("[[Old]]\"", "[[Old]]\"\n  - \"[[Mine]]\""), CALLOUT, {"up": "expected"}),
}


def edited(text: str, change: tuple[str, str]) -> str:
    assert text.count(change[0]) == 1, change
    return text.replace(*change)


def where(action: dict) -> str:
    return action.get("marker") or action.get("expected_absent_marker") or action.get("property") or action["action"]


def applied(actions: list[dict], files: dict) -> tuple[dict, dict]:
    """The notes afterwards, and what was not applied by the line it is about."""
    run, names = hashi.apply(files, as_set(actions)), {a["id"]: where(a) for a in actions}
    assert not re.search(r"\[\[|Mine|mine", "".join(run.log))
    return run.files, {names[i]: run.refused.get(i, kind) for i, kind in run.outcomes.items() if kind != hashi.APPLIED}


@pytest.mark.parametrize("name", LINES)
def test_a_line_the_user_changed_after_the_set_stays_and_the_rest_is_applied(delivered, name):  # noqa: F811
    """F1-AC2, F1-AC3, F5-AC1; and no old parent is lost when its new place is refused (SDD 2026-12-29)."""
    drive, one, note, change, place, left = LINES[name]
    actions, md, read, files = delivered((drive(one, walk=note, place=place), {WALK: edited(note, change)}))
    assert applied(actions, read)[1] == {}, "without an edit nothing is refused"
    after, not_applied = applied(actions, files)
    assert not_applied == left
    assert set(re.findall(r"\[\[\w+\]\]|mine", files[WALK])) <= set(re.findall(r"\[\[\w+\]\]|mine", after[WALK]))
    assert by_hand(actions, md, read, files)[0] == as_compared(actions, after)


@pytest.mark.parametrize("name", [name for name in LINES if "property" not in name] + ["a parent more in the property"])
def test_a_line_the_user_changed_before_the_set_goes_on_from_there(delivered, name):  # noqa: F811
    """SDD "Relationship lines are read in Pass 2". Only the value of a property is the one the report showed."""
    drive, one, note, change, place, _left = LINES[name]
    actions, _md, read, _files = delivered((drive(one, walk=edited(note, change), place=place), {}))
    after, not_applied = applied(actions, read)
    assert not_applied == ({"up": "expected"} if name == "a parent more in the property" else {})
    gone = {"[[Gone]]"} if drive is garden else set()
    assert set(re.findall(r"\[\[\w+\]\]|mine", read[WALK])) - gone <= set(re.findall(r"\[\[\w+\]\]|mine", after[WALK]))


def test_a_property_the_user_added_before_the_set_is_left_out_with_the_line_that_needs_it(tmp_path, monkeypatch, capsys):
    """ADR-7: Tomo adds a property only where there is none, and the old parent stays in `up::` when it has no other place."""
    _drive, one, note, change, place, _left = LINES["a property that was not there"]
    notes = {WALK: edited(note, change), NIGHTS: "# Nights\n\n> [!blocks] Key\n"}
    [made] = pass_2(Bench(tmp_path, monkeypatch, capsys), "moc-proposal", {"confirmed_items": [{**one, "supporting_items": ["Walk"]}]},
                    notes, relationships=place)
    assert [action["action"] for action in made["actions"]] == ["create_moc", "link_to_moc"]
    assert {entry["field"]: entry["cause"] for entry in made["tomo"]["left_out"]} == {PEER: "property-exists", UP: "parent-cannot-move"}
    relay = (Path("tomo-tmp") / "withheld-deletes.md").read_text(encoding="utf-8")
    assert "**Not changed:** `related::` in [[Walk]] — the note already has this property" in relay
    assert "**Not changed:** `up::` in [[Walk]] — its present link would be lost" in relay and "Mine" not in relay


@pytest.mark.parametrize("walk, place, kind", [
    (PLAIN, CALLOUT, "add_relationship"), (NOTHING, CALLOUT, "insert_under_marker"), ("# Walk\n", PROPERTY, "edit_frontmatter")],
    ids=["a line is there", "a line is made", "a property is made"])
def test_nothing_is_written_for_a_moc_that_could_not_be_created(delivered, walk, place, kind):  # noqa: F811
    """F5-AC3: the old parent moved to `related::` already, and stays in `up::` too."""
    mine = "# Mine\n\n> [!blocks] Key\n"
    actions, md, read, files = delivered((propose({**MOC, "supporting_items": ["Walk", "Nights"]}, walk=walk,
                                                  nights="# Nights\nup:: [[Old]]\nrelated::\n", place=place), {REST: mine}))
    assert kind in {a["action"] for a in actions if WALK in (a.get("target_moc_path"), a.get("target_path"), a.get("path"))}
    after, not_applied = applied(actions, files)
    assert not_applied.pop("create_moc") == "failed" and set(not_applied.values()) == {NEEDS}
    assert after[REST] == mine and not any("[[Rest]]" in text for path, text in after.items() if path in (WALK, NIGHTS))
    assert re.findall("^up::.*", after[WALK], re.M) == re.findall("^up::.*", walk, re.M)
    assert by_hand(actions, md, read, files)[0] == as_compared(actions, after)


def test_nothing_is_sent_for_a_moc_whose_place_was_taken_before_the_set(tmp_path, monkeypatch, capsys):
    """F5-AC3, SDD "Any action is withdrawn": what needed the new MOC goes with it, and each change is named."""
    notes = {WALK: PLAIN, NIGHTS: "# Nights\nup:: [[Old]]\nrelated::\n", REST: "# Mine\n\n> [!blocks] Key\n"}
    [one] = pass_2(Bench(tmp_path, monkeypatch, capsys), "moc-proposal", {"confirmed_items": [
        {**MOC, "supporting_items": ["Walk", "Nights"]}]}, notes, relationships=CALLOUT)
    assert one["actions"] == []
    assert {(entry["note"], entry["field"]) for entry in one["tomo"]["left_out"]} == {(path, line) for path in (WALK, NIGHTS) for line in (UP, PEER)}


def test_a_line_the_set_changed_itself_is_no_edit_and_one_of_the_user_still_is(delivered):  # noqa: F811
    """F5-AC6: the dead link stands in the line that gets the parent too."""
    note = "up:: [[Old]], [[Lost]]\n\nsee [[Lost]]\n"
    actions, _md, read, files = delivered((garden(UNLINK, FILE, walk=note), {WALK: note.replace("[[Old]]", "[[Old]], [[Mine]]")}))
    assert applied(actions, read)[1] == {}
    after, not_applied = applied(actions, files)
    assert not_applied == {UP: LINE} and after[WALK] == "up:: [[Old]], [[Mine]], Lost\n\nsee Lost\n"


# ── /review ──────────────────────────────────────────────────────────────────

WEEK = KINDS["week"].target
AGAIN = CASES["/review and again"][0]
PARTS = {  # what the user writes, and the action whose text it changes
    "the first block": (("- Wins item", "- mine\n- Wins item"), 0), "the second block": (("- Lessons item", "- mine\n- Lessons item"), 1),
    "the third block": (("- Next item", "- mine\n- Next item"), 2), "the section": (("### Done\n", "### Done\n- mine\n"), 3),
    "beside them": (("my own wins text", "my own wins text, mine"), None),
}


@pytest.mark.parametrize("name", PARTS)
def test_a_block_the_user_edited_stays_and_the_others_are_replaced(delivered, name):  # noqa: F811
    """F3-AC1, F3-AC2."""
    change, at = PARTS[name]
    actions, md, read, files = delivered((AGAIN, {WEEK: lambda text: edited(text, change)}, 1))
    assert applied(actions, read)[1] == {}
    run = hashi.apply(files, as_set(actions))
    assert run.refused == ({} if at is None else {actions[at]["id"]: ("expected_block_sha256", "expected_section_sha256")[at == 3]})
    assert "mine" in run.files[WEEK] and run.files[WEEK].count(" v2 ") == 4 - (at is not None)
    assert all(line in run.files[WEEK] for line in files[WEEK].split("\n") if "my own" in line)
    assert by_hand(actions, md, read, files)[0] == as_compared(actions, run.files)
