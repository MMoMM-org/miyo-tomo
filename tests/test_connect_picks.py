#!/usr/bin/env python3
# version: 0.1.2
"""tests/test_connect_picks.py — what is wrong in picks.json, whatever the model wrote (spec 053 T2.4)."""
from __future__ import annotations

import copy
import json
import sys
from dataclasses import replace
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from connect_items_kit import COOKING, DASHI, PICKS, PIZZA, PLAIN, RAMEN, UDON, checks, moc_pick, picks, run  # noqa: E402
from lib import connect_picks as cp  # noqa: E402
from lib.ctx_inventory import connect_context  # noqa: E402


def found(raw, **bench):
    """``{(check, item)}`` of the form check alone."""
    return {(f["check"], f["item"]) for f in cp.check(raw, run(picks=raw, **bench).offer())[1]}


def related(*rows):
    return picks(related=[{"path": path, "reason": reason, "by": by} for path, reason, by in rows])


def tag(name, by="tomo", **more):
    return picks(tags=[{"tag": name, "by": by, "reason": "r", **more}])


def test_good_picks_have_no_finding():
    read, findings = cp.check(PICKS, run().offer())
    assert findings == []
    assert (read.moc.path, read.reason, read.by_user) == (COOKING, "A recipe.", False)
    assert [(r.path, r.from_moc) for r in read.related] == [(RAMEN, COOKING), (DASHI, COOKING)]


def test_the_least_picks_are_enough():
    assert found({"moc": None}) == set()


# ── The form ─────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("raw", [None, [], "x", 3, True, {}, {"moc": []}, {"moc": {}}])
def test_whatever_stands_in_the_file_is_a_finding(raw):
    assert found(raw)


def _places(value, at=()):
    yield at
    children = value.items() if isinstance(value, dict) else enumerate(value) if isinstance(value, list) else ()
    for key, child in children:
        yield from _places(child, (*at, key))


def _with(at, change):
    doc = {"d": picks(place_heading={"parent": "Steps", "peer": "none"}, moc_by="user", replaces=1)}
    doc["d"]["tags"][0]["confirmed"] = False
    node = doc
    for key in ("d", *at)[:-1]:
        node = node[key]
    change(node, ("d", *at)[-1])
    return doc["d"]


_FULL = _with(("moc",), lambda node, key: None)
ODD = [None, 0, 2.5, float("nan"), True, "", "  ", "\ud800", "x\ny", [], [[]], [None], {}, {"a": 1}, 10 ** 30, -1]


@pytest.mark.parametrize("at", list(_places(_FULL)), ids=str)
def test_no_value_at_any_place_raises(at):
    """Every value of the file is replaced by every odd one; whole runs, and what is stored can be written."""
    for value in ODD:
        bench = run(picks=_with(at, lambda node, key: node.__setitem__(key, copy.deepcopy(value))))
        cp.user_paths(bench.picks)
        answer = bench.propose()
        assert answer.status in ("ok", "refused", "needs-place", "nothing")
        json.dumps(answer.doc, ensure_ascii=False).encode("utf-8")


@pytest.mark.parametrize("at", [at for at in _places(_FULL) if at and isinstance(at[-1], str)], ids=str)
def test_no_missing_key_raises(at):
    bench = run(picks=_with(at, lambda node, key: node.pop(key)))
    assert bench.propose().status in ("ok", "refused")


@pytest.mark.parametrize("raw, expected", [
    ({k: v for k, v in PICKS.items() if k != "moc"}, ("missing-key", "moc")),
    ({k: v for k, v in PICKS.items() if k != "moc_by"}, ("missing-key", "moc_by")),
    (picks(moc={"reason": "r"}), ("missing-key", "moc.name")),
    (picks(moc={"name": "Cooking (MOC)"}), ("reason-missing", "moc")),
    (picks(moc={"name": "Cooking (MOC)", "reason": " "}), ("wrong-type", "moc.reason")),
    (picks(more=1), ("unknown-key", "picks")),
    (picks(moc_by="me"), ("wrong-type", "moc_by")),
    (picks(current_parent_fits="no"), ("wrong-type", "current_parent_fits")),
    (picks(replaces=True), ("wrong-type", "replaces")),
    (picks(tags={}), ("wrong-type", "tags")),
    (picks(tags=["topic/a"]), ("wrong-type", "tags[0]")),
    (picks(tags=[{"tag": "topic/a", "reason": "r"}]), ("missing-key", "tags[0].by")),
    (picks(tags=[{"tag": "topic/a", "reason": "r", "by": "tomo", "confirmd": True}]), ("unknown-key", "tags[0]")),
    (picks(place_heading={"parents": "Steps"}), ("unknown-key", "place_heading")),
    (picks(related=[{"path": RAMEN, "by": "tomo"}]), ("reason-missing", "related[0]")),
    (picks(tags=[{"tag": "topic/a", "by": "tomo"}]), ("reason-missing", "tags[0]")),
])
def test_form(raw, expected):
    assert found(raw) == {expected}


def test_all_findings_come_at_once_and_say_what_to_do():
    raw = picks(moc={"name": "Nope", "reason": "r"}, tags=[{"tag": "a b", "reason": "r", "by": "tomo"}], more=1)
    findings = cp.check(raw, run(picks=raw).offer())[1]
    assert {f["check"] for f in findings} == {"moc-unknown", "tag-invalid", "unknown-key"}
    assert all(set(f) == {"check", "item", "detail"} and f["detail"] for f in findings)


def test_every_check_is_in_the_closed_list():
    named = {word.strip(" ,") for word in cp.__doc__.split()}
    assert set(cp.DETAILS) | {"wrong-type", "unknown-key"} <= named


# ── MOCs and sections ────────────────────────────────────────────────────────


def test_moc_that_look_refused_has_its_problem():
    assert found(moc_pick("Cooking (MOC)"), excluded={COOKING}) == {("moc-excluded", "moc")}
    assert found(moc_pick("Cooking")) == {("moc-unknown", "moc")}


def test_a_user_needs_no_reason():
    assert found(picks(moc={"name": "Cooking (MOC)"}, moc_by="user")) == set()


def test_runners_up_are_known_and_at_most_two():
    def of(*names):
        return found(picks(runners_up=[{"name": name} for name in names]))
    assert of("Japan (MOC)", "food (moc)") == set()
    assert of("Japan (MOC)", "Nope") == {("moc-unknown", "runners_up[1]")}
    assert of("Japan (MOC)", "Food (MOC)", "Cooking (MOC)") == {("runners-up-too-many", "runners_up")}


def test_runner_up_below_the_note_is_refused():
    offer = run().offer()
    offer.known.inventory["Maps/Japan (MOC).md"]["up_target"] = "Okonomiyaki"
    assert [(f["check"], f["item"]) for f in cp.check(PICKS, offer)[1]] == [("moc-below-note", "runners_up[0]")]


@pytest.mark.parametrize("row, expected", [
    ({"moc": "Cooking (MOC)"}, {("section-place", "sections[0]")}),
    ({"moc": "Cooking (MOC)", "heading": "Japan", "auto": True}, {("section-place", "sections[0]")}),
    ({"moc": "Nope", "auto": True}, {("moc-unknown", "sections[0]")}),
    ({"moc": "Japan (MOC)", "auto": True}, set()),                     # a MOC of the list that is not needed
    ({"moc": "Cooking (MOC)", "heading": None, "auto": True}, set()),
])
def test_section_rows(row, expected):
    assert found(picks(sections=[row])) == expected


def test_two_rows_for_one_moc():
    rows = [{"moc": "Cooking (MOC)", "heading": "Japan"}, {"moc": "cooking (moc)", "auto": True}]
    assert found(picks(sections=rows)) == {("duplicate", "sections[1]")}


# ── Related notes and tags ───────────────────────────────────────────────────


def test_tomo_proposes_at_most_three():
    three = [(path, "r", "tomo") for path in (RAMEN, DASHI, PIZZA)]
    assert found(related(*three)) == set()
    assert found(related(*three, (PLAIN, None, "user"))) == set()
    assert found(related(*three, (UDON, "r", "tomo"))) == {("related-too-many", "related")}


def test_tomo_takes_candidates_only_the_user_any_note():
    assert found(related((PLAIN, "r", "tomo"))) == {("related-not-candidate", "related[0]")}
    assert found(related((PLAIN, None, "user"))) == set()
    assert found(related(("Recipes/Nope.md", None, "user"))) == {("related-not-found", "related[0]")}


def test_a_candidate_the_user_names_has_to_be_there_still():
    assert found(related((RAMEN, None, "user")), missing={RAMEN}) == {("related-not-found", "related[0]")}


def test_tomo_paths_are_those_to_look_up_again():
    raw = related((PLAIN, None, "user"), (RAMEN, "r", "tomo"), (RAMEN, "r", "tomo"), ("../x.md", "r", "tomo"))
    assert cp.tomo_paths(raw) == [RAMEN]
    assert [cp.tomo_paths(odd) for odd in (None, [], {"related": 3}, {"related": [1, {"by": "tomo"}]})] == [[]] * 4


def test_a_candidate_that_is_gone():
    assert found(related((RAMEN.lower(), "r", "tomo")), missing={RAMEN}) == {("related-not-found", "related[0]")}
    assert found(related((RAMEN, "r", "tomo")), missing={RAMEN}) == {("related-not-found", "related[0]")}


def test_reason_is_one_line_without_control_characters():
    rows = [{"tag": "topic/a", "by": "tomo", "reason": "a\x1b[31m\nb\u202e c\x00"}]
    raw = picks(tags=rows, moc={"name": "Cooking (MOC)", "reason": "x\u2028y\x07"},
                runners_up=[{"name": "Japan (MOC)", "reason": "\x1bz"}])
    read, findings = cp.check(raw, run(picks=raw).offer())
    assert (findings, read.tags[0].reason, read.reason, read.runners_up[0]["reason"]) == ([], "a[31m b c", "x y", "z")
    assert found(picks(moc={"name": "Cooking (MOC)", "reason": "\x1b\x00"})) == {("reason-missing", "moc")}


def test_a_note_named_twice():
    assert found(related((RAMEN, "r", "tomo"), (RAMEN.upper(), None, "user"))) == {("duplicate", "related[1]")}


def test_path_gets_the_spelling_of_the_vault():
    read, _ = cp.check(related(("recipes/ramen.md", "r", "tomo")), run().offer())
    assert read.related[0].path == RAMEN


def test_user_paths_are_vault_paths_of_the_user():
    raw = related((PLAIN, None, "user"), (RAMEN, "r", "tomo"), ("../x.md", None, "user"), (PLAIN, None, "user"))
    assert cp.user_paths(raw) == [PLAIN]


@pytest.mark.parametrize("raw, expected", [
    (tag("topic/new"), None), (tag("status/open"), "tag-unknown"), (tag("private/x"), "tag-not-proposable"),
    (tag("private/x", "user"), None), (tag("status/open", "user"), "tag-unknown"),
    (tag("status/open", "user", confirmed=True), None), (tag("a b", "user"), "tag-invalid"),
])
def test_tags(raw, expected):
    assert found(raw) == ({(expected, "tags[0]")} if expected else set())


def test_tags_beside_a_prefix_whose_name_yaml_read_as_true():
    prefix = {"known_values": [], "wildcard": True, "proposable": True}
    settings = {"tags": {"prefixes": {True: prefix, "topic": prefix}}}                            # "on:" in the file
    raw = picks(tags=[{"tag": "on/a", "reason": "r", "by": "tomo"}, {"tag": "on/b", "by": "user"},
                      {"tag": "topic/c", "reason": "r", "by": "tomo"}])
    offer = replace(run(picks=raw).offer(), prefixes=connect_context({}, settings).inventory["tag_prefixes"])
    read, findings = cp.check(raw, offer)
    assert [(f["check"], f["item"]) for f in findings] == [("tag-not-proposable", "tags[0]")]
    assert [tag.tag for tag in read.tags] == ["on/b", "topic/c"]


def test_one_tag_in_two_spellings():
    rows = [{"tag": name, "reason": "r", "by": "tomo"} for name in ("topic/a", "#Topic/A")]
    assert found(picks(tags=rows)) == {("duplicate", "tags[1]")}


def test_findings_hold_nothing_from_the_file():
    raw = picks(moc={"name": "SECRET", "reason": "SECRET"}, SECRET=1, tags=[{"tag": "SECRET x", "reason": "SECRET", "by": "tomo"}],
                related=[{"path": "SECRET.md", "reason": "SECRET", "by": "tomo"}])
    answer = run(picks=raw).propose()
    assert checks(answer) and "SECRET" not in json.dumps(answer.findings)
