#!/usr/bin/env python3
# version: 0.1.3
"""tests/test_connect_build.py — which items a list has, and what each can do (spec 053 T2.4)."""
from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from connect_items_kit import (  # noqa: E402
    COOKING, DASHI, FOOD, JAPAN, NOTE, PATH, PLAIN, RAMEN, checks, moc_pick, notes, picks, run,
)
from lib.connect_related import Candidate  # noqa: E402

NO_PARENT = NOTE.replace("> up:: [[Food (MOC)]]\n", "> x:: y\n")
TWO_PARENTS = NOTE.replace("[[Food (MOC)]]", "[[Plain]], [[Food (MOC)]]")
BARE = "# Okonomiyaki\n\n## Steps\n\nFry it.\n"
ONE = {"parent": False, "peer": True}


def user(*paths):
    return [{"path": path, "by": "user"} for path in paths]


def with_line(line, text=NOTE):
    return text.replace("A pancake.\n", f"A pancake.\n\n{line}\n")


# ── Parent ───────────────────────────────────────────────────────────────────


def test_no_parent_take_is_preset():
    bench = run(note=NO_PARENT)
    assert bench.propose().status == "ok"
    item = bench.item("parent")
    assert (item["choices"], item["choice"]) == (["take", "drop"], "take")
    assert (item["old"], item["new"], item["reason"]) == ("", "up:: [[Cooking (MOC)]]", "A recipe.")
    assert bench.doc["runners_up"] == [{"name": "Japan (MOC)", "reason": "From Osaka."}]


def test_several_allowed_add_is_preset():
    bench = run()
    bench.propose()
    item = bench.item("parent")
    assert (item["choices"], item["choice"]) == (["add", "replace:1", "keep"], "add")
    assert (item["old"], item["new"]) == ("up:: [[Food (MOC)]]", "up:: [[Food (MOC)]], [[Cooking (MOC)]]")
    assert item["parents"] == [{"n": 1, "link": "Food (MOC)", "path": FOOD, "is_moc": True}]


def test_parent_that_is_no_moc_or_does_not_exist_is_told():
    bench = run(note=NOTE.replace("[[Food (MOC)]]", "[[Plain]], [[Gone]], [[food (moc)|Essen]]"))
    bench.propose()
    assert [(p["link"], p["path"], p["is_moc"]) for p in bench.item("parent")["parents"]] == [
        ("Plain", PLAIN, False), ("Gone", None, False), ("food (moc)|Essen", FOOD, True)]


def test_one_allowed_keep_is_preset():
    bench = run(multi=ONE)
    bench.propose()
    item = bench.item("parent")
    assert (item["choices"], item["choice"]) == (["replace:1", "keep"], "keep")
    assert item["new"] == item["old"] == "up:: [[Food (MOC)]]"


def test_replace_takes_only_the_named_parent():
    bench = run(note=TWO_PARENTS)
    bench.propose()
    bench.choose("1=replace:2")
    assert bench.item("parent")["new"] == "up:: [[Plain]], [[Cooking (MOC)]]"


def test_moc_the_user_asked_for_replaces_where_one_is_allowed():
    bench = run(multi=ONE, picks=picks(moc_by="user"))
    bench.propose()
    assert bench.item("parent")["choice"] == "replace:1"


def test_which_of_several_parents_is_replaced_has_to_be_said():
    def of(**changes):
        return run(note=TWO_PARENTS, multi=ONE, picks=picks(moc_by="user", **changes))
    assert checks(of().propose()) == ["replaces-missing"]
    assert checks(of(replaces=3).propose()) == ["replaces-unknown"]
    bench = of(replaces=2)
    bench.propose()
    assert bench.item("parent")["choice"] == "replace:2"


def test_current_parent_fits():
    bench = run(picks=picks(moc=None, current_parent_fits=True))
    assert bench.propose().status == "ok"
    assert bench.items("parent") == [] and ("parent-fits", "") in notes(bench)
    assert bench.item("entry")["moc"] == FOOD


def test_fits_needs_a_parent_and_no_other_moc():
    assert checks(run(note=NO_PARENT, picks=picks(moc=None, current_parent_fits=True)).propose()) == ["no-parent-to-fit"]
    assert checks(run(picks=picks(current_parent_fits=True)).propose()) == ["parent-fits-with-moc"]
    assert run(picks=moc_pick("Food (MOC)", current_parent_fits=True)).propose().status == "ok"


def test_chosen_moc_that_is_a_parent_already():
    bench = run(note=TWO_PARENTS, picks=moc_pick("Food (MOC)"))
    bench.propose()
    assert bench.items("parent") == [] and ("parent-there", "Food (MOC)") in notes(bench)
    assert bench.item("entry")["moc"] == FOOD


def test_no_moc_fits():
    bench = run(note=NO_PARENT, picks=picks(moc=None), found_in=None)
    assert bench.propose().status == "ok"
    assert {item["kind"] for item in bench.items()} == {"related", "tag"}
    assert ("no-moc", "") in notes(bench)


def test_a_place_that_is_not_certain_blocks_the_parent_alone():
    bench = run(note=NOTE.replace("tags:", 'up: "[[Food (MOC)]]"\ntags:'))
    answer = bench.propose()
    item = bench.item("parent")
    assert (item["state"], item["cause"]) == ("blocked", "two-places") and answer.deliverable
    assert [i["state"] for i in bench.items() if i["kind"] != "parent"] == ["open"] * 4


TWICE = NOTE.replace("tags:", 'up: "[[Food (MOC)]]"\ntags:')
FITS = picks(moc=None, current_parent_fits=True)


@pytest.mark.parametrize("note, changes, expected", [
    (TWICE, FITS, ("two-places", "parent", ["Food (MOC)", "Food (MOC)"])),
    (NOTE.replace("[[Food (MOC)]]", "Food"), picks(moc=None), ("line-without-link", "parent", [])),
    (TWICE, moc_pick("Food (MOC)"), ("two-places", "parent", ["Food (MOC)", "Food (MOC)"])),
    (with_line("related:: Ramen"), picks(related=[]), ("line-without-link", "peer", [])),
    (with_line("related:: [[Ramen]]\n\nrelated:: [[Dashi]]"), picks(), ("two-lines", "peer", ["Ramen", "Dashi"])),
])
def test_blocked_place_without_an_item_is_reported(note, changes, expected):
    bench = run(note=note, picks=changes, found_in=None)
    assert bench.propose().doc is not None
    assert expected in [(row["note"], row["item"], row.get("links")) for row in bench.doc["notes"]]


def test_blocked_place_is_reported_when_there_is_nothing_else():
    answer = run(note=TWICE, graph={FOOD: [PATH]}, picks={**FITS, "related": [], "tags": []}).propose()
    assert answer.status == "nothing" and "two-places" in {row["note"] for row in answer.reasons}


def test_blocked_place_is_reported_once_and_only_when_it_matters():
    bench = run(note=TWICE)
    bench.propose()
    assert "two-places" not in {row["note"] for row in bench.doc["notes"]}            # the item says it
    bench = run(note=BARE, picks=picks(moc=None, related=[], place_heading={"parent": "none", "peer": "none"}))
    bench.propose()
    assert "no-place" not in {row["note"] for row in bench.doc["notes"]}              # nothing was to go there


def test_cause_of_one_choice_leaves_the_other():
    """A parent of the same name in another folder: only replace works."""
    bench = run(note=NOTE.replace("[[Food (MOC)]]", "[[Old/Cooking (MOC)|Cooking (MOC)]]"), counts={COOKING: 2})
    bench.propose()
    assert (bench.item("parent")["state"], bench.item("parent")["cause"]) == ("blocked", "same-name")
    bench.choose("1=replace:1")
    item = bench.item("parent")
    assert (item["state"], item["new"]) == ("open", "up:: [[Maps/Cooking (MOC)|Cooking (MOC)]]")


# ── A heading for a new line ─────────────────────────────────────────────────


def test_a_missing_place_asks_for_a_heading():
    bench = run(note=BARE)
    answer = bench.propose()
    assert (answer.status, answer.relationship, answer.headings) == ("needs-place", "parent", ("Okonomiyaki", "Steps"))
    assert answer.doc is None
    bench.picks["place_heading"] = {"parent": "Steps"}
    assert bench.propose().relationship == "peer"


def test_both_lines_below_one_heading_end_up_in_order():
    bench = run(note=BARE, picks=picks(place_heading={"parent": "Steps", "peer": "Steps"}))
    bench.propose()
    text = bench.apply(bench.deliver().actions)[PATH]
    assert text.index("## Steps\nup:: [[Cooking (MOC)]]") < text.index("related:: [[Ramen]], [[Dashi]]")


def test_no_heading_wanted_blocks_that_relationship():
    bench = run(note=BARE, picks=picks(place_heading={"parent": "none", "peer": "Steps"}))
    assert bench.propose().deliverable
    assert bench.item("parent")["cause"] == "no-place"
    assert [item["state"] for item in bench.items("related")] == ["open", "open"]


def test_heading_the_note_does_not_have():
    answer = run(note=BARE, picks=picks(place_heading={"parent": "Nope", "peer": "Steps"})).propose()
    assert [(f["check"], f["item"]) for f in answer.findings] == [("place-heading-unknown", "place_heading.parent")]


def test_no_heading_is_asked_for_what_is_dropped():
    bench = run(note=BARE, picks=picks(place_heading={"parent": "Steps", "peer": "Steps"}))
    bench.propose()
    bench.choose("1=drop", "3=drop", "4=drop")
    bench.picks["place_heading"] = {}
    assert bench.propose().status == "ok"
    assert bench.choose("3=take").relationship == "peer"


def test_no_heading_is_asked_for_what_is_not_there():
    assert run(note=BARE, picks=picks(moc=None, related=[])).propose().status == "ok"


# ── Entry ────────────────────────────────────────────────────────────────────


def test_entry_follows_the_parent_choice():
    bench = run()
    bench.propose()
    assert bench.item("entry")["moc"] == COOKING
    for choice, moc in (("keep", FOOD), ("replace:1", COOKING), ("keep", FOOD), ("add", COOKING)):
        bench.choose(f"1={choice}")
        assert (bench.item("entry")["moc"], bench.item("entry")["number"]) == (moc, 2)


def test_entry_shows_its_place():
    bench = run()
    bench.propose()
    item = bench.item("entry")
    assert [item[key] for key in ("new", "section", "is_new", "above", "below")] == [
        "- [[Okonomiyaki]]", "Japan", False, "- [[Ramen]]", "## Italy"]


def test_keep_with_a_parent_that_lists_the_note():
    bench = run(graph={FOOD: [PATH]})
    bench.propose()
    bench.choose("1=keep")
    assert bench.items("entry") == [] and ("already-listed", "Food (MOC)") in notes(bench)
    bench.choose("1=add")
    assert (bench.item("entry")["moc"], bench.item("entry")["number"]) == (COOKING, 2)


def test_keep_takes_the_first_parent_that_does_not_list_the_note():
    both = NOTE.replace("[[Food (MOC)]]", "[[Food (MOC)]], [[Japan (MOC)]]")
    sections = [*picks()["sections"], {"moc": "Japan (MOC)", "auto": True}]
    fits = picks(moc=None, current_parent_fits=True, sections=sections)
    for graph, unknown, moc in (({}, set(), FOOD), ({FOOD: [PATH]}, set(), JAPAN), ({}, {FOOD}, JAPAN)):
        bench = run(note=both, graph=graph, unknown=unknown, picks=fits)
        bench.propose()
        assert bench.item("entry")["moc"] == moc


def test_parent_that_is_no_moc_gets_no_entry():
    bench = run(note=NOTE.replace("Food (MOC)", "Plain"), picks=picks(moc=None, current_parent_fits=True))
    bench.propose()
    assert bench.items("entry") == []


def test_every_moc_the_entry_can_come_to_needs_a_section():
    def of(*rows, **changes):
        answer = run(picks=picks(sections=list(rows)), **changes).propose()
        return {(f["check"], f["item"]) for f in answer.findings}
    cooking, food = picks()["sections"]
    assert of(cooking) == {("section-missing", "Food (MOC)")}
    assert of(food) == {("section-missing", "Cooking (MOC)")}
    assert of(food, multi=ONE) == {("section-missing", "Cooking (MOC)")}         # keep is preset there
    assert of(cooking, graph={FOOD: [PATH]}) == set()                            # lists it already
    assert of(cooking, note=NO_PARENT) == set()
    assert of({**cooking, "heading": "Nope"}, food) == {("heading-unknown", "sections[0]")}


def test_listed_already_is_done():
    bench = run(graph={COOKING: [PATH]})
    bench.propose()
    item = bench.item("entry")
    assert (item["state"], item["cause"], item["choices"], item["choice"]) == ("done", "already-listed", [], None)


def test_unknown_listing_blocks_the_entry_alone():
    bench = run(unknown={COOKING})
    assert bench.propose().deliverable
    assert (bench.item("entry")["state"], bench.item("entry")["cause"]) == ("blocked", "listing-unknown")
    assert all(action["action"] != "link_to_moc" for action in bench.deliver().actions)


def test_parent_and_entry_are_dropped_apart():
    for note in (NOTE, NO_PARENT):
        bench = run(note=note)
        bench.propose()
        before = bench.item("parent")
        bench.choose("2=drop")
        assert bench.item("entry")["choice"] == "drop" and bench.item("parent") == before
    before = bench.choose("2=take") and bench.item("entry")
    bench.choose("1=drop")
    assert bench.item("parent")["choice"] == "drop" and bench.item("entry") == before


def test_dropped_parent_is_not_written():
    bench = run(note=NO_PARENT)
    bench.propose()
    bench.choose("1=drop")
    answer = bench.deliver()
    assert answer.status == "ready" and "up::" not in bench.apply(answer.actions)[PATH]


def test_other_parents_need_no_section_when_the_chosen_moc_is_one():
    bench = run(note=NOTE.replace("[[Food (MOC)]]", "[[Food (MOC)]], [[Cooking (MOC)]]"),
                picks=picks(sections=picks()["sections"][:1]))
    assert bench.propose().status == "ok" and bench.item("entry")["moc"] == COOKING


# ── Related notes ────────────────────────────────────────────────────────────


def test_section_picks_under_a_fitting_parent_are_items():
    bench = run(picks=picks(moc=None, current_parent_fits=True), found_in=FOOD)
    bench.propose()
    assert [item["new"] for item in bench.items("related")] == ["[[Ramen]]", "[[Dashi]]"]


@pytest.mark.parametrize("before", [False, True])
def test_users_related_note_that_is_the_new_parent_too(before):
    """Also when it was shown as related before the MOC was chosen."""
    bench = run(note=NO_PARENT, picks=picks(moc=None, related=user(COOKING)))
    if before:
        bench.propose()
        assert bench.item("related")["new"] == "[[Cooking (MOC)]]"
    bench.picks = picks(related=user(COOKING), moc_by="user")
    bench.propose()
    assert bench.items("related") == [] and ("related-is-chosen-moc", COOKING) in notes(bench)
    assert bench.item("parent")["moc"] == COOKING


@pytest.mark.parametrize("note, off, on", [(NOTE, "keep", "add"), (NO_PARENT, "drop", "take")], ids=["keep", "drop"])
def test_chosen_moc_is_not_related_while_it_is_no_parent(note, off, on):
    """A later choice can make it the parent, and then it would be both."""
    bench = run(note=note, picks=picks(related=user(COOKING)))
    bench.propose()
    for choice in (off, on):
        bench.choose(f"1={choice}")
        assert bench.item("parent")["choice"] == choice
        assert bench.items("related") == [] and ("related-is-chosen-moc", COOKING) in notes(bench)
    assert bench.apply(bench.deliver().actions)[PATH].count("[[Cooking (MOC)]]") == 1


def test_what_is_related_already_is_left_out():
    bench = run(note=with_line("related:: [[Ramen]]"), picks=picks(related=[*picks()["related"], *user(PATH, FOOD)]))
    bench.propose()
    assert [item["new"] for item in bench.items("related")] == ["[[Dashi]]"]
    assert {("related-there", RAMEN), ("related-is-note", PATH), ("related-is-parent", FOOD)} <= notes(bench)


def test_one_related_note_where_one_is_allowed():
    one = {"parent": True, "peer": False}
    bench = run(multi=one)
    bench.propose()
    assert [item["new"] for item in bench.items("related")] == ["[[Ramen]]"]
    assert ("related-one-only", DASHI) in notes(bench)
    bench = run(multi=one, picks=picks(related=[*picks()["related"], *user(PLAIN)]))
    bench.propose()
    assert [item["new"] for item in bench.items("related")] == ["[[Plain]]"]
    bench = run(multi=one, note=with_line("related:: [[Pizza]]"))
    bench.propose()
    assert bench.items("related") == []


def test_one_that_cannot_be_written_does_not_cost_the_others():
    bad = "Recipes/C# notes.md"
    bench = run(candidates=[Candidate(bad, "tag", "t", ""), Candidate(RAMEN, "tag", "t", "")], picks=picks(
        related=[{"path": path, "reason": "r", "by": "tomo"} for path in (bad, RAMEN)]))
    bench.propose()
    assert [(i["state"], i["cause"]) for i in bench.items("related")] == [("blocked", "name-not-linkable"), ("open", None)]
    assert "related:: [[Ramen]]\n" in bench.apply(bench.deliver().actions)[PATH]


def test_blocked_note_leaves_the_only_place_to_the_next():
    bad = "Recipes/C# notes.md"
    bench = run(multi={"parent": True, "peer": False}, candidates=[
        Candidate(path, "tag", "t", "") for path in (bad, RAMEN, DASHI)], picks=picks(
        related=[{"path": path, "reason": "r", "by": "tomo"} for path in (bad, RAMEN, DASHI)]))
    bench.propose()
    assert [(i["new"], i["state"]) for i in bench.items("related")] == [("[[C# notes]]", "blocked"), ("[[Ramen]]", "open")]
    assert ("related-one-only", DASHI) in notes(bench)
    bench.choose("4=drop")
    assert len(bench.items("related")) == 2                     # dropping one brings up no other


def test_blocked_place_shows_one_note_where_one_is_allowed():
    bench = run(multi={"parent": True, "peer": False}, note=with_line("related:: Ramen"))
    bench.propose()
    assert [(i["new"], i["cause"]) for i in bench.items("related")] == [("[[Ramen]]", "line-without-link")]


def test_link_names_the_right_one_of_two_notes():
    bench = run(counts={RAMEN: 2, DASHI: None})
    bench.propose()
    assert [i["new"] for i in bench.items("related")] == ["[[Recipes/Ramen|Ramen]]", "[[Recipes/Dashi|Dashi]]"]


# ── Tags ─────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("note", [NOTE.replace("[recipe]", "[Topic/Cooking/Japan]"),
                                  NOTE.replace("Fry it.", "Fry it. #topic/cooking/japan")])
def test_tag_the_note_has_is_left_out(note):
    bench = run(note=note)
    bench.propose()
    assert bench.items("tag") == [] and ("tag-there", "topic/cooking/japan") in notes(bench)


def test_tag_property_that_is_not_certain_blocks_the_tags():
    bench = run(note=NOTE.replace("tags: [recipe]", "tags: recipe, food"))
    bench.propose()
    item = bench.item("tag")
    assert (item["state"], item["cause"], item["old"]) == ("blocked", "several-tags-in-one", 'tags: "recipe, food"')


@pytest.mark.parametrize("line, cause", [
    ("tag: [topic/cooking/japan]", "old-tag-property"), ("tags: topic/cooking/japan, food", "several-tags-in-one"),
    ("tags: [topic/cooking/japan]\ntag: [x]", "two-tag-properties")])
def test_cause_of_the_tag_property_comes_before_what_is_in_it(line, cause):
    bench = run(note=NOTE.replace("tags: [recipe]", line))
    bench.propose()
    assert (bench.item("tag")["state"], bench.item("tag")["cause"]) == ("blocked", cause)
    bench = run(note=NOTE.replace("tags: [recipe]", line) + "\n#topic/cooking/japan\n")
    bench.propose()
    assert ("tag-there", "topic/cooking/japan") in notes(bench)


def test_all_tags_are_one_change():
    rows = [{"tag": name, "reason": "r", "by": "tomo"} for name in ("topic/a", "topic/b", "topic/c")]
    bench = run(picks=picks(moc=None, related=[], tags=rows, current_parent_fits=True))
    bench.propose()
    bench.choose(f"{bench.items('tag')[1]['number']}=drop")
    (tags,) = [a for a in bench.deliver().actions if a["action"] == "edit_frontmatter"]
    assert (tags["value"], tags["expected"]) == (["recipe", "topic/a", "topic/c"], ["recipe"])


def test_unreadable_frontmatter_blocks_what_needs_it():
    bench = run(note=NOTE.replace("tags: [recipe]", "tags: [recipe"))
    bench.now = lambda now=bench.now: _without_frontmatter(bench, now)
    assert bench.propose().deliverable
    assert bench.item("tag")["cause"] == "frontmatter-unreadable"
    assert [i["state"] for i in bench.items() if i["kind"] != "tag"] == ["open"] * 4


def _without_frontmatter(bench, now):
    broken, bench.note = bench.note, NOTE
    note = replace(now(), text=broken, frontmatter={})
    bench.note = broken
    return note


def test_blocked_place_is_reported_next_to_a_done_item():
    bench = run(picks=picks(related=picks()["related"][:1]))
    bench.propose()
    bench.note = with_line("related:: [[Ramen]]\n\nrelated:: [[Dashi]]")
    bench.deliver()
    assert bench.item("related")["state"] == "done" and ("two-lines", "peer") in notes(bench)
