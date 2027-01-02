#!/usr/bin/env python3
# version: 0.2.0
"""tests/test_connect_items.py — the list, its numbers and choices, and the comparison at delivery (spec 053 T2.4)."""
from __future__ import annotations

import json
import re
import sys
from itertools import permutations
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from connect_items_kit import (  # noqa: E402
    COOKING, DASHI, FOOD, JAPAN, NOTE, PATH, PIZZA, PLAIN, RAMEN, UDON, checks, moc_pick, notes, picks, run,
)
from lib import connect_items  # noqa: E402
from lib.amend_meta import MetaError  # noqa: E402
from lib.connect_related import Candidate  # noqa: E402

JAPAN_ROWS = [{"moc": "Japan (MOC)", "heading": "Recipes"}, {"moc": "Food (MOC)", "heading": "Dishes"}]
ONE = {"parent": False, "peer": True}


def shown(**changes):
    bench = run(**changes)
    assert bench.propose().status == "ok"
    return bench


def rest(bench, *numbers):
    return [item for item in bench.items() if item["number"] not in numbers]


# ── Okonomiyaki (SDD, traced walkthrough) ────────────────────────────────────


def test_walkthrough():
    bench = run()
    answer = bench.propose()
    assert (answer.status, answer.deliverable) == ("ok", True)
    assert [(i["number"], i["kind"], i["choice"], i["new"]) for i in bench.items()] == [
        (1, "parent", "add", "up:: [[Food (MOC)]], [[Cooking (MOC)]]"), (2, "entry", "take", "- [[Okonomiyaki]]"),
        (3, "related", "take", "[[Ramen]]"), (4, "related", "take", "[[Dashi]]"), (5, "tag", "take", "topic/cooking/japan")]

    assert bench.choose("1=replace:1", "4=drop").status == "ok"
    assert bench.item("parent")["new"] == "up:: [[Cooking (MOC)]]"
    assert [(i["number"], i["choice"]) for i in bench.items()] == [
        (1, "replace:1"), (2, "take"), (3, "take"), (4, "drop"), (5, "take")]

    bench.edit("[recipe]", "[recipe, dinner]")
    before = rest(bench, 5)
    answer = bench.deliver()
    assert (answer.status, answer.numbers, answer.deliverable, answer.actions) == ("changed", [5], True, [])
    assert bench.item("tag")["old"] == 'tags: ["recipe", "dinner"]' and rest(bench, 5) == before

    answer = bench.deliver()
    assert answer.status == "ready"
    assert [action["action"] for action in answer.actions] == [
        "add_relationship", "insert_under_marker", "edit_frontmatter", "link_to_moc"]
    assert not any("depends_on" in action for action in answer.actions)
    files = bench.apply(answer.actions)
    assert "> up:: [[Cooking (MOC)]]\n> related:: [[Ramen]]\n" in files[PATH]
    assert "- recipe\n- dinner\n- topic/cooking/japan\n" in files[PATH]
    assert "- [[Ramen]]\n- [[Okonomiyaki]]\n\n## Italy" in files[COOKING]


# ── Choices ──────────────────────────────────────────────────────────────────


def test_only_the_named_item_changes():
    bench = shown()
    before = rest(bench, 4)
    bench.choose("4=drop")
    assert rest(bench, 4) == before
    assert bench.items()[3]["choice"] == "drop"


@pytest.mark.parametrize("words, expected", [
    (["9=drop"], "number-unknown"), (["4=keep"], "choice-unknown"), (["1=replace:2"], "choice-unknown"),
    (["4"], "choice-malformed"), (["x=drop"], "choice-malformed"), (["4=drop", "4=take"], "number-twice"),
])
def test_a_wrong_word_changes_nothing(words, expected):
    bench = shown()
    before = json.dumps(bench.doc)
    answer = bench.choose("3=drop", *words)
    assert checks(answer) == [expected] and answer.doc is None and json.dumps(bench.doc) == before


def test_an_item_without_choices_says_why():
    """Done is done. One that lost its MOC afterwards is not possible, as the list says."""
    bench = shown(graph={COOKING: [PATH]})
    (found,) = bench.choose("2=drop").findings
    assert (found["check"], found["detail"]) == ("choice-unknown", "this item is done; there is nothing to choose")
    del bench.mocs[COOKING]
    bench.deliver()
    assert (bench.item("entry")["state"], bench.item("entry")["choices"]) == ("blocked", [])
    (found,) = bench.choose("2=drop").findings
    assert (found["check"], found["detail"]) == ("choice-unknown", "this item is not possible; there is nothing to choose")


def test_nothing_taken_cannot_be_delivered():
    bench = shown()
    answer = bench.choose("1=keep", "2=drop", "3=drop", "4=drop", "5=drop")
    assert (answer.status, answer.deliverable) == ("ok", False)
    answer = bench.deliver()
    assert (answer.status, answer.deliverable, answer.actions) == ("changed", False, [])


def test_a_word_for_the_entry_holds_when_the_same_request_moves_it():
    bench = shown()
    bench.choose("1=keep", "2=drop")
    assert (bench.item("entry")["moc"], bench.item("entry")["choice"]) == (FOOD, "drop")
    assert all("named" not in item for item in bench.items())


def test_dropped_entry_is_not_written():
    bench = shown()
    bench.choose("2=drop")
    answer = bench.deliver()
    assert answer.status == "ready" and "link_to_moc" not in {action["action"] for action in answer.actions}
    assert bench.apply(answer.actions)[COOKING] == bench.mocs[COOKING]


# ── Words that wait for another answer ───────────────────────────────────────


def asks_for_a_heading():
    """Both related notes are dropped, then the heading is not known any more."""
    bench = shown(note="# A\n\n## Steps\n\nup:: [[Food (MOC)]]\n", picks=picks(place_heading={"peer": "A"}))
    bench.choose("3=drop", "4=drop")
    bench.picks["place_heading"] = {}
    return bench


def test_choices_wait_for_the_heading():
    bench = asks_for_a_heading()
    answer = bench.choose("3=take", "5=drop", "1=keep", "2=drop")
    assert (answer.status, answer.relationship) == ("needs-place", "peer")
    assert bench.propose().status == "needs-place"
    bench.picks["place_heading"] = {"peer": "Steps"}
    assert bench.propose().status == "ok"
    assert [(i["number"], i["choice"]) for i in bench.items()] == [
        (1, "keep"), (2, "drop"), (3, "take"), (4, "drop"), (5, "drop")]
    assert bench.item("entry")["moc"] == FOOD


def test_choices_wait_for_a_correction_of_the_picks():
    bench = shown()
    bench.picks["sections"] = bench.picks["sections"][:1]
    assert checks(bench.choose("1=keep", "5=drop")) == ["section-missing"]
    bench.picks = picks()
    bench.propose()
    assert (bench.item("parent")["choice"], bench.item("tag")["choice"]) == ("keep", "drop")


def test_waiting_choices_are_not_delivered_unseen():
    bench = asks_for_a_heading()
    bench.choose("3=take", "5=drop")
    bench.choose("3=drop")
    bench = asks_for_a_heading()
    bench.choose("3=take", "5=drop")
    bench.picks["place_heading"] = {"peer": "A"}
    answer = bench.deliver()
    assert (answer.status, answer.actions) == ("changed", [])
    assert bench.deliver().status == "ready"


# ── items.json ───────────────────────────────────────────────────────────────


def _broken(change):
    """Made when the test runs, so that a fault in a list does not stop the whole file from being collected."""
    def made():
        doc = json.loads(json.dumps(shown().doc))
        change(doc)
        return doc
    return made


BROKEN = [
    None, [], {}, {"items": None}, {"items": [3]}, {"items": [{}]}, {"items": [], "numbers": {"parent": "x"}},
    {"items": [], "numbers": {"parent": True}}, {"items": [], "numbers": []}, {"items": [], "from_moc": 1},
    {"items": [], "from_moc": {"related:x": 1}}, {"items": [], "numbers": {"parent": 1, "entry": 1}},
    *(_broken(lambda doc, name=name: doc["items"][0].pop(name)) for name in (
        "key", "kind", "number", "state", "cause", "choices", "choice", "new", "moc", "basis", "parents")),
    *(_broken(lambda doc, name=name, value=value: doc["items"][0].__setitem__(name, value)) for name, value in (
        ("key", []), ("number", 7), ("number", "1"), ("state", "SECRET"), ("choices", "add"), ("choices", [1]), ("choice", None),
        ("choice", "SECRET"), ("choice", 1), ("moc", 1), ("moc", None), ("parents", [1]),
        ("parents", [{"n": 1, "link": 2, "path": None}]), ("parents", [{"n": 1, "link": "x"}]))),
    _broken(lambda doc: doc["items"][1].update(moc=None)),
    _broken(lambda doc: doc["items"].append(doc["items"][0])),
    _broken(lambda doc: doc.pop("numbers")),
    _broken(lambda doc: doc["items"][1].update(choice="replace:1", choices=["replace:1"])),
]


@pytest.mark.parametrize("doc", BROKEN, ids=range(len(BROKEN)))
def test_damaged_list_is_one_clean_error(doc):
    doc, bench = doc() if callable(doc) else doc, run()
    for call in (lambda: bench.propose(), lambda: bench.choose("1=keep"), lambda: bench.deliver()):
        bench.offer = lambda of=run().offer: of()
        bench.doc = doc
        with pytest.raises(MetaError, match="^items.json unusable: ") as error:
            call()
        assert "SECRET" not in str(error.value)


def test_everything_there_is_nothing():
    note = NOTE.replace("[recipe]", "[topic/cooking/japan]").replace(
        "up:: [[Food (MOC)]]", "up:: [[Cooking (MOC)]]\n> related:: [[Ramen]], [[Dashi]]")
    answer = run(note=note, graph={COOKING: [PATH]}).propose()
    assert (answer.status, answer.deliverable) == ("nothing", False)
    assert notes(answer) == {("parent-there", "Cooking (MOC)"), ("already-listed", "Cooking (MOC)"),
                             ("related-there", RAMEN), ("related-there", DASHI), ("tag-there", "topic/cooking/japan")}


def test_a_list_with_only_blocked_items_is_shown():
    answer = run(unknown={COOKING}, note=NOTE.replace("[[Food (MOC)]]", "Food"),
                 picks=picks(related=[], tags=[])).propose()
    assert (answer.status, answer.deliverable) == ("ok", False)
    assert {item["cause"] for item in answer.doc["items"]} == {"line-without-link", "listing-unknown"}


# ── Another MOC ──────────────────────────────────────────────────────────────


def other_moc(bench, **changes):
    bench.picks = moc_pick("Japan (MOC)", sections=JAPAN_ROWS, **changes)
    bench.found_in = JAPAN
    bench.candidates = [Candidate(UDON, "section", "Recipes", ""), Candidate(PIZZA, "tag", "topic/food", "")]


def test_another_moc_keeps_numbers_and_starts_choices_again():
    bench = shown()
    bench.choose("1=keep", "5=drop")
    bench.choose("2=drop")
    other_moc(bench)
    assert bench.propose().status == "ok"
    assert [(i["number"], i["choice"], i["moc"]) for i in bench.items() if i["moc"]] == [
        (1, "add", JAPAN), (2, "take", JAPAN)]
    assert bench.item("tag")["choice"] == "drop"


# ── A choice belongs to the MOC it was given for, also when it had to wait ───

MINE = {"related": [{"path": PLAIN, "by": "user"}]}                          # comes from no section
NEXT = {
    "the same MOC": picks(**MINE), "another MOC": moc_pick("Japan (MOC)", sections=JAPAN_ROWS, **MINE),
    "no MOC": picks(moc=None, runners_up=[], **MINE),
    "the parent fits": picks(moc=None, runners_up=[], current_parent_fits=True, **MINE),
    "the kept parent itself": moc_pick("Food (MOC)", sections=JAPAN_ROWS[1:], runners_up=[], **MINE)}
REQUESTS = [
    [["2=drop"]], [["1=keep", "2=drop"]], [["1=add", "2=drop"]], [["1=replace:1", "2=drop"]], [["1=replace:1"]], [["1=keep"]],
    [["3=drop", "4=drop"]], [["1=replace:1", "2=drop"], ["1=keep"]],
    [["1=keep", "2=drop"], ["1=add", "2=drop"]], [["1=keep", "2=drop"], ["2=take", "4=drop"]]]


def asked(before, requests, then, waits):
    """The choices after these requests and a new MOC. ``waits``: a missing section held each request back."""
    bench = shown(picks=picks(**MINE))
    if before:
        bench.choose(*before)
    for words in requests:
        bench.picks["sections"] = picks()["sections"][:1] if waits else picks()["sections"]
        assert bench.choose(*words).status == ("refused" if waits else "ok")
    bench.picks = {**NEXT[then]}
    assert bench.propose().status == "ok"
    return {item["number"]: (item["choice"], item["moc"]) for item in bench.items()}


@pytest.mark.parametrize("then", NEXT)
@pytest.mark.parametrize("before", ["1=add", "1=keep"])
@pytest.mark.parametrize("requests", REQUESTS, ids=str)
def test_a_choice_that_waited_counts_as_if_it_had_not(before, requests, then):
    """F2-AC9: a correction of the picks in between moves no choice to another MOC, and loses none."""
    assert asked([before], requests, then, waits=True) == asked([before], requests, then, waits=False)


@pytest.mark.parametrize("then, entry", [
    ("the same MOC", ("take", COOKING)), ("another MOC", ("take", JAPAN)), ("no MOC", ("drop", FOOD)),
    ("the parent fits", ("drop", FOOD)), ("the kept parent itself", ("drop", FOOD))])
def test_a_later_request_moves_the_parent_but_not_the_drop(then, entry):
    """"1 keep, 2 drop", then "1 add": the drop was for the MOC of the kept parent, and counts there only."""
    assert asked([], [["1=keep", "2=drop"], ["1=add"]], then, waits=True)[2] == entry


def test_a_lost_moc_hands_its_choices_to_no_other():
    bench = shown()
    del bench.mocs[COOKING]
    assert checks(bench.choose("1=replace:1", "2=drop", "5=drop")) == ["moc-unreadable"]
    other_moc(bench)
    assert bench.propose().status == "ok"
    assert [bench.item(kind)["choice"] for kind in ("parent", "entry", "tag")] == ["add", "take", "drop"]


@pytest.mark.parametrize("seen, expected", [(False, ("replace:1", "drop")), (True, ("add", "take"))])
def test_away_and_back(seen, expected):
    """The choices wait as long as no list was made for another MOC."""
    bench = shown()
    bench.picks["sections"] = bench.picks["sections"][:1]
    assert bench.choose("1=replace:1", "2=drop").status == "refused"
    other_moc(bench)
    bench.picks["sections"] = bench.picks["sections"] if seen else []
    assert bench.propose().status == ("ok" if seen else "refused")
    bench.picks, bench.found_in = picks(related=[]), COOKING
    assert bench.propose().status == "ok"
    assert (bench.item("parent")["choice"], bench.item("entry")["choice"]) == expected


def test_without_a_moc_before_the_choice_stays_with_the_parents():
    nothing = picks(moc=None, runners_up=[], related=[])
    bench = shown(picks={**nothing})
    (entry,) = bench.items("entry")
    bench.picks["sections"] = []
    assert bench.choose(f"{entry['number']}=drop").status == "refused"
    waiting = json.loads(json.dumps(bench.doc))
    bench.picks = {**nothing}
    assert bench.propose().status == "ok" and bench.item("entry")["choice"] == "drop"
    bench.doc, bench.picks = waiting, picks(related=[])
    assert bench.propose().status == "ok"
    assert (bench.item("entry")["moc"], bench.item("entry")["choice"]) == (COOKING, "take")


def test_a_drop_for_a_kept_parent_is_not_for_the_next_one():
    """The entry did not move in the request, so its choice is for the MOC it shows."""
    bench = shown(picks=picks(related=[]))
    bench.choose("1=keep")
    bench.picks["sections"] = []
    assert bench.choose("2=drop").status == "refused"
    bench.edit("[[Food (MOC)]]", "[[Japan (MOC)]]")
    bench.picks["sections"] = [*picks()["sections"], JAPAN_ROWS[0]]
    assert bench.propose().status == "ok"
    assert (bench.item("entry")["moc"], bench.item("entry")["choice"]) == (JAPAN, "take")


@pytest.mark.parametrize("name, entry", [("Food (MOC)", ("drop", FOOD)), ("Japan (MOC)", ("take", JAPAN))])
@pytest.mark.parametrize("waits", [True, False])
def test_with_two_parents_the_drop_is_for_the_one_that_had_the_entry(name, entry, waits):
    """Both are kept, and the picks can name either of them next."""
    bench = shown(note=NOTE.replace("[[Food (MOC)]]", "[[Food (MOC)]], [[Japan (MOC)]]"), picks=picks(**MINE))
    bench.picks["sections"] = [] if waits else bench.picks["sections"]
    assert bench.choose("1=keep", "2=drop").status == ("refused" if waits else "ok")
    bench.picks = moc_pick(name, sections=JAPAN_ROWS, runners_up=[], **MINE)
    assert bench.propose().status == "ok"
    assert (bench.item("entry")["choice"], bench.item("entry")["moc"]) == entry


def test_a_moved_drop_is_not_for_a_parent_the_user_puts_there_later():
    bench = shown(picks=picks(related=[]))
    bench.picks["sections"] = []
    assert bench.choose("1=keep", "2=drop").status == "refused"
    bench.edit("[[Food (MOC)]]", "[[Japan (MOC)]]")
    bench.picks = picks(related=[], sections=[*picks()["sections"], JAPAN_ROWS[0]])
    assert bench.propose().status == "ok"
    assert (bench.item("parent")["choice"], bench.item("entry")["moc"], bench.item("entry")["choice"]) == ("keep", JAPAN, "take")


def test_a_drop_for_a_kept_parent_nobody_could_read_waits_for_it():
    """The list had no entry then, so no path was known. The drop still goes to no chosen MOC."""
    bench = shown(picks=picks(related=[]))
    food = bench.mocs.pop(FOOD)
    bench.picks["sections"] = []
    assert bench.choose("1=keep", "2=drop").status == "refused"
    waiting, bench.mocs[FOOD] = json.loads(json.dumps(bench.doc)), food
    for then, entry in ((picks(related=[]), ("drop", FOOD)), (moc_pick("Japan (MOC)", sections=JAPAN_ROWS, related=[]), ("take", JAPAN))):
        bench.doc, bench.picks = json.loads(json.dumps(waiting)), then
        assert bench.propose().status == "ok"
        assert (bench.item("entry")["choice"], bench.item("entry")["moc"]) == entry


@pytest.mark.parametrize("words, moc", [(["2=drop"], COOKING), (["1=keep", "2=drop"], FOOD)])
def test_the_path_of_a_moc_in_another_case_is_the_same_moc(words, moc):
    bench = shown()
    bench.item("entry")["moc"] = COOKING.upper()
    bench.picks["sections"] = bench.picks["sections"][:1]
    assert bench.choose(*words).status == "refused"
    bench.picks = picks()
    assert bench.propose().status == "ok"
    assert (bench.item("entry")["moc"], bench.item("entry")["choice"]) == (moc, "drop")


def test_a_parent_that_was_done_takes_no_choice_over():
    """It had none: the next MOC starts at the preset, and the choice for the entry stays with the old one."""
    bench = shown(picks=picks(related=[]))
    bench.edit("[[Food (MOC)]]", "[[Food (MOC)]], [[Cooking (MOC)]]")
    assert bench.propose().status == "ok" and bench.item("parent")["choice"] is None
    bench.picks["sections"] = []
    assert bench.choose("2=drop").status == "refused"
    other_moc(bench, related=[])
    bench.picks["sections"] = [*JAPAN_ROWS, picks()["sections"][0]]
    assert bench.propose().status == "ok"
    assert (bench.item("parent")["choice"], bench.item("entry")["choice"]) == ("add", "take")


@pytest.mark.parametrize("words, kept, entry", [
    (["1=replace:1", "2=drop"], "replace:1", ("drop", COOKING)), (["1=keep", "2=drop"], "keep", ("drop", FOOD))])
def test_deliver_hands_a_waiting_choice_to_no_other_moc(words, kept, entry):
    """``deliver`` shows the lost MOC with the choices that waited; the next MOC starts again."""
    bench = shown()
    del bench.mocs[COOKING]
    bench.choose(*words)
    assert bench.deliver().status == "changed"
    assert bench.item("parent")["choice"] == kept
    assert (bench.item("entry")["choice"], bench.item("entry")["moc"]) == entry
    other_moc(bench)
    assert bench.propose().status == "ok"
    assert (bench.item("parent")["choice"], bench.item("entry")["choice"]) == ("add", "take")


def test_deliver_keeps_what_a_choice_for_a_lost_moc_was_for():
    """The entry went from the kept parent to the lost MOC. It is shown blocked, and its drop was not for the parent."""
    bench = shown()
    bench.choose("1=keep")
    del bench.mocs[COOKING]
    bench.choose("1=add", "2=drop")
    assert bench.deliver().status == "changed"
    bench.picks = picks(moc=None, runners_up=[], related=[])
    assert bench.propose().status == "ok"
    assert (bench.item("entry")["moc"], bench.item("entry")["choice"]) == (FOOD, "take")


@pytest.mark.parametrize("value", [True, None, 1, []])
def test_a_damaged_moc_of_a_waiting_choice_is_an_error(value):
    bench = shown()
    bench.item("entry")["named"] = value
    with pytest.raises(MetaError):
        bench.propose()


def test_related_picks_of_the_old_section_are_gone():
    bench = shown(picks=picks(related=[
        {"path": RAMEN, "reason": "r", "by": "tomo"}, {"path": PIZZA, "reason": "r", "by": "tomo"},
        {"path": PLAIN, "by": "user"}]))
    rows = bench.picks["related"]
    for found_in, offered in ((JAPAN, True), (COOKING, False)):          # candidates asked again, or not yet
        again = run(picks=bench.picks, doc=bench.doc)
        kept = again.candidates
        other_moc(again, related=rows)
        again.found_in, again.candidates = found_in, again.candidates if offered else kept
        assert again.propose().status == "ok"
        assert {i["new"] for i in again.items("related")} == {"[[Pizza]]", "[[Plain]]"}
        assert ("related-from-other-moc", RAMEN) in notes(again)
        assert again.choose("1=keep").status == "ok"
        assert ("related-from-other-moc", RAMEN) in notes(again)


def test_pick_that_left_the_candidates_of_the_same_moc():
    """Another section of the MOC was looked at: the model has to choose again."""
    bench = shown()
    bench.candidates = [Candidate(DASHI, "section", "Italy", "")]
    answer = bench.propose()
    assert [(f["check"], f["item"]) for f in answer.findings] == [("related-not-candidate", "related[0]")]


def test_old_pick_that_comes_back_later_is_still_from_the_old_section():
    bench = shown()
    other_moc(bench, related=[])
    bench.propose()
    other_moc(bench, related=picks()["related"])
    assert bench.propose().status == "ok"
    assert {("related-from-other-moc", RAMEN), ("related-from-other-moc", DASHI)} <= notes(bench)


def test_list_is_in_the_order_of_the_numbers():
    bench = shown()
    bench.picks["related"].append({"path": PLAIN, "by": "user"})
    bench.propose()
    assert [(i["number"], i["new"]) for i in bench.items()][2:] == [
        (3, "[[Ramen]]"), (4, "[[Dashi]]"), (5, "topic/cooking/japan"), (6, "[[Plain]]")]


def test_a_new_related_note_gets_a_new_number():
    bench = shown()
    other_moc(bench, related=[{"path": UDON, "reason": "r", "by": "tomo"}])
    bench.propose()
    assert [(i["number"], i["new"]) for i in bench.items("related")] == [(6, "[[Udon]]")]
    bench.picks = picks()
    bench.found_in, bench.candidates = COOKING, run().candidates
    bench.propose()
    assert [(i["number"], i["new"]) for i in bench.items("related")] == [(3, "[[Ramen]]"), (4, "[[Dashi]]")]


def test_moc_the_user_asked_for_starts_at_replace_where_one_is_allowed():
    bench = shown(multi=ONE)
    assert bench.item("parent")["choice"] == "keep"
    other_moc(bench, moc_by="user", related=[])
    bench.propose()
    assert (bench.item("parent")["choice"], bench.item("parent")["number"]) == ("replace:1", 1)
    assert bench.item("parent")["new"] == "up:: [[Japan (MOC)]]"


def test_choices_stay_when_the_same_list_is_proposed_again():
    bench = shown()
    bench.choose("1=replace:1", "4=drop")
    before = bench.items()
    bench.edit("A pancake.", "A savoury pancake.")
    answer = bench.propose()
    assert (answer.numbers, bench.items()) == ([], before)


# ── The basis ────────────────────────────────────────────────────────────────


EDITS = {
    "parent": lambda b: b.edit("[[Food (MOC)]]", "[[Food (MOC)]], [[Plain]]"),
    "related": lambda b: b.edit("related:: [[Pizza]]", "related:: [[Pizza]], [[Udon]]"),
    "tag": lambda b: b.edit("[recipe]", "[recipe, dinner]"),
    "entry": lambda b: b.edit("## Japan", "## Nippon", COOKING),
}
RELATED = NOTE.replace("A pancake.", "A pancake.\n\nrelated:: [[Pizza]]")


@pytest.mark.parametrize("changed, other", list(permutations(EDITS, 2)))
def test_a_change_at_one_place_reopens_that_item_alone(changed, other):
    bench = shown(note=RELATED)
    before = bench.items(other)
    EDITS[changed](bench)
    answer = bench.deliver()
    assert answer.status == "changed"
    assert answer.numbers == [item["number"] for item in bench.items(changed)] and answer.actions == []
    assert bench.items(other) == before
    answer = bench.deliver()
    assert answer.status == "ready"


def test_text_elsewhere_reopens_nothing():
    bench = shown(note=RELATED)
    bench.edit("A pancake.", "Other words. #dinner\n\n- up in the air")
    bench.edit("## Steps", "## How")
    bench.edit("- [[Dashi]]\n", "- [[Dashi]]\n- [[Udon]]\n", COOKING)
    bench.edit("## Italy\n- [[Pizza]]\n", "## Italy\n- [[Pizza]]\n\nThe end.\n", COOKING)
    answer = bench.deliver()
    assert (answer.status, answer.numbers) == ("ready", [])
    assert "- [[Ramen]]\n- [[Okonomiyaki]]\n" in bench.apply(answer.actions)[COOKING]


@pytest.mark.parametrize("old, new", [
    ("- [[Ramen]]\n", "- [[Ramen]]\n- [[Udon]]\n"), ("\n## Italy", "\nSome words.\n\n## Italy")])
def test_new_neighbour_of_the_entry_reopens_nothing(old, new):
    bench = shown()
    around = [bench.item("entry")[side] for side in ("above", "below")]
    bench.edit(old, new, COOKING)
    answer = bench.deliver()
    assert (answer.status, answer.numbers) == ("ready", [])
    assert [bench.item("entry")[side] for side in ("above", "below")] != around


def test_one_place_only_holds_when_the_place_is_gone():
    """A second related note does not come up when the heading of the first one is gone."""
    bench = shown(note="# A\n\n## Steps\n\nx\n", multi={"parent": True, "peer": False},
                  picks=picks(place_heading={"parent": "A", "peer": "Steps"}))
    bench.edit("## Steps", "## How")
    assert bench.deliver().numbers == [3] and len(bench.items("related")) == 1


def test_shared_bases():
    bench = shown(picks=picks(tags=[{"tag": name, "reason": "r", "by": "tomo"} for name in ("topic/a", "topic/b")]))
    for kind in ("related", "tag"):
        assert len({item["basis"]["sha256"] for item in bench.items(kind)}) == 1
    assert len({item["basis"]["sha256"] for item in bench.items()}) == 4


def test_basis_holds_no_text():
    for item in shown(note=RELATED).items():
        assert set(item["basis"]) == {"place", "sha256"}
        assert item["basis"]["place"] in ("line", "property", "callout", "heading", "ask", "blocked", "moc")
        assert re.fullmatch("[0-9a-f]{64}", item["basis"]["sha256"])


def test_dropped_items_are_not_asked_about_again():
    bench = shown()
    bench.choose("5=drop")
    EDITS["tag"](bench)
    assert bench.deliver().status == "ready"


@pytest.mark.parametrize("number, edit", [
    (1, lambda b: b.edit("[[Food (MOC)]]", "[[Food (MOC)]], [[Cooking (MOC)]]")),
    (2, lambda b: b.graph.update({COOKING: [PATH]})),
    (5, lambda b: b.edit("[recipe]", "[recipe, topic/cooking/japan]")),
    (5, lambda b: b.edit("Fry it.", "Fry it. #topic/cooking/japan")),
])
def test_what_the_user_did_by_hand_is_done(number, edit):
    bench = shown()
    edit(bench)
    answer = bench.deliver()
    item = next(i for i in bench.items() if i["number"] == number)
    assert (answer.status, answer.numbers, item["state"]) == ("changed", [number], "done")
    assert bench.deliver().status == "ready"


def test_nothing_is_left_at_delivery():
    bench = shown(picks=picks(moc=None, current_parent_fits=True, related=[]), graph={FOOD: [PATH]})
    bench.edit("[recipe]", "[recipe, topic/cooking/japan]")
    answer = bench.deliver()
    assert (answer.status, answer.actions) == ("nothing", [])


def test_replace_follows_its_link():
    """The user sorts the line: number 1 is another parent now."""
    bench = shown(note=NOTE.replace("[[Food (MOC)]]", "[[Food (MOC)]], [[Plain]]"))
    bench.choose("1=replace:1")
    bench.edit("[[Food (MOC)]], [[Plain]]", "[[Plain]], [[Food (MOC)]]")
    assert bench.deliver().numbers == [1]
    item = bench.item("parent")
    assert (item["choice"], item["new"]) == ("replace:2", "up:: [[Plain]], [[Cooking (MOC)]]")


@pytest.mark.parametrize("multi, choice", [(True, "add"), (False, "keep")])
def test_replaced_link_that_is_gone_takes_no_other_with_it(multi, choice):
    bench = shown(multi={"parent": multi, "peer": True}, picks=picks(moc_by="user"))
    bench.choose("1=replace:1")
    bench.edit("[[Food (MOC)]]", "[[Plain]]")
    bench.deliver()
    assert bench.item("parent")["choice"] == choice and "[[Plain]]" in bench.item("parent")["new"]


def test_a_first_parent_by_hand_turns_take_into_add():
    bench = shown(note=NOTE.replace("> up:: [[Food (MOC)]]\n", "> x:: y\n"))
    bench.edit("> x:: y\n", "> up:: [[Plain]]\n")
    bench.deliver()
    assert (bench.item("parent")["choice"], bench.item("parent")["new"]) == ("add", "up:: [[Plain]], [[Cooking (MOC)]]")


def test_a_dropped_parent_stays_dropped_when_another_one_appears():
    bench = shown(note=NOTE.replace("> up:: [[Food (MOC)]]\n", "> x:: y\n"))
    bench.choose("1=drop")
    bench.edit("> x:: y\n", "> up:: [[Plain]]\n")
    bench.deliver()
    assert bench.item("parent")["choice"] == "keep"


def test_entry_stays_with_the_parent_it_was_approved_for():
    fits = picks(moc=None, current_parent_fits=True)
    bench = shown(picks=fits)
    bench.edit("[[Food (MOC)]]", "[[Japan (MOC)]], [[Food (MOC)]]")
    assert bench.deliver().status == "ready" and bench.item("entry")["moc"] == FOOD
    bench.graph[FOOD] = [PATH]
    assert bench.deliver().numbers == [1]
    assert (bench.item("entry")["moc"], bench.item("entry")["state"]) == (FOOD, "done")


def test_new_namesake_reopens_the_link():
    bench = shown()
    bench.counts[RAMEN] = 2
    assert bench.deliver().numbers == [3]
    assert bench.items()[2]["new"] == "[[Recipes/Ramen|Ramen]]"


def test_moc_that_cannot_be_read_any_more_blocks_parent_and_entry():
    bench = shown()
    del bench.mocs[COOKING]
    answer = bench.deliver()
    assert (answer.status, answer.numbers) == ("changed", [1, 2])
    assert [(i["state"], i["cause"]) for i in bench.items()[:2]] == [("blocked", "moc-unreadable")] * 2
    answer = bench.deliver()
    assert answer.status == "ready"
    assert {action["action"] for action in answer.actions} == {"insert_under_marker", "edit_frontmatter"}


def test_parent_moc_that_cannot_be_read_any_more_blocks_the_entry():
    bench = shown(picks=picks(moc=None, current_parent_fits=True))
    del bench.mocs[FOOD]
    assert bench.deliver().numbers == [1]
    assert (bench.item("entry")["state"], bench.item("entry")["cause"]) == ("blocked", "moc-unreadable")


def test_users_note_that_is_gone():
    bench = shown(picks=picks(related=[{"path": PLAIN, "by": "user"}]))
    bench.missing.add(PLAIN)
    assert bench.deliver().numbers == [3]
    assert bench.item("related")["cause"] == "related-not-found"


def test_candidate_that_is_gone_is_not_linked():
    bench = shown()
    bench.missing.add(RAMEN)
    answer = bench.deliver()
    assert (answer.status, answer.numbers, answer.findings) == ("changed", [3], [])
    assert [(i["state"], i["cause"]) for i in bench.items("related")] == [("blocked", "related-not-found"), ("open", None)]
    assert "Ramen" not in bench.apply(bench.deliver().actions)[PATH]
    assert checks(bench.propose()) == ["related-not-found"]                      # the model can correct it there


def test_gone_note_of_the_user_leaves_the_only_place():
    bench = shown(multi={"parent": True, "peer": False},
                  picks=picks(related=[{"path": PLAIN, "by": "user"}, *picks()["related"]]))
    assert [i["new"] for i in bench.items("related")] == ["[[Plain]]"]
    bench.missing.add(PLAIN)
    assert bench.deliver().status == "changed"
    assert [(i["new"], i["state"]) for i in bench.items("related")] == [("[[Plain]]", "blocked"), ("[[Ramen]]", "open")]


def test_heading_for_a_new_line_that_is_gone():
    bench = shown(note="# A\n\n## Steps\n\nx\n", picks=picks(place_heading={"parent": "Steps", "peer": "A"}))
    bench.edit("## Steps", "## How")
    assert bench.deliver().numbers == [1]
    assert bench.item("parent")["cause"] == "needs-heading"


def test_file_that_is_wrong_is_not_delivered():
    bench = shown()
    bench.picks["tags"] = 3
    answer = bench.deliver()
    assert checks(answer) == ["wrong-type"] and answer.actions == []


@pytest.mark.parametrize("name", ["state", "cause", "choice", "new", "moc", "basis"])
def test_each_shown_value_counts_alone(name):
    item = {"key": "entry", "number": 2, "state": "open", "cause": None, "choice": "take", "new": "n", "moc": "m", "basis": {}}
    other = {"state": "blocked", "choice": "drop"}.get(name, "other")
    assert connect_items._changed({"items": [item]}, {"items": [{**item, name: other}]}) == [2]
    assert connect_items._changed({"items": [item]}, {"items": [dict(item, above="x")]}) == []


def test_document_can_be_stored_and_read_again():
    bench = shown()
    bench.choose("1=replace:1", "4=drop")
    bench.doc = json.loads(json.dumps(bench.doc))
    assert bench.deliver().status == "ready"
