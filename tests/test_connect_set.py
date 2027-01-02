#!/usr/bin/env python3
# version: 0.5.0
"""tests/test_connect_set.py — the set, the readable file and the approval list of one /connect run (spec 053 T3.1)."""
from __future__ import annotations

import ast
import copy
import json
import re
import subprocess
import sys
from dataclasses import replace
from itertools import product
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))

from connect_items_kit import COOKING, FOOD, NOTE, PATH, PICKS, PLAIN, RAMEN, ROOT, hashi, picks, run  # noqa: E402
from lib import (  # noqa: E402
    connect_build, connect_moc, connect_picks, connect_place, connect_set, connect_tags, property_edit, relationship_lines,
    set_check,
)
from lib.connect_meta import STEPS, ConnectMeta  # noqa: E402
from lib.relationship_producers import relationships_of  # noqa: E402

META = ConnectMeta(stem="2027-01-02_101500", run_id="run-1", created="2027-01-02T10:15:00Z",
                   generated="2027-01-02T10:15:00Z", inbox="100 Inbox/", target=PATH, profile="miyo")
DRY_RUN = ROOT / "tomo" / "scripts" / "instructions-dryrun.py"
SPAN = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)")
BARE = "---\ntags: [recipe]\n---\n# Okonomiyaki\n\nA pancake.\n\n## Steps\n\nFry it.\n"
COMMENT = NOTE.replace("tags: [recipe]", "tags: [recipe]  # mine")


def ready(bench, *words):
    """The actions of the list with these choices."""
    assert bench.propose().status == "ok"
    if words:
        assert bench.choose(*words).status == "ok"
    answer = bench.deliver()
    assert answer.status == "ready"
    return answer.actions


def view(bench, *words) -> str:
    assert bench.propose().status == "ok"
    if words:
        assert bench.choose(*words).status == "ok"
    return connect_set.render_view(PATH, bench.doc, bench.note)


def part(text: str, number: int) -> str:
    """The lines of one item."""
    found = [block for block in text.split("\n\n") if block.startswith(f"**{number}.** ")]
    assert len(found) == 1, text
    return found[0]


# ── The set ──────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("parent, entry, ramen, dashi, tag", product(
    ("add", "replace:1", "keep"), *[("take", "drop")] * 4))
def test_exactly_the_taken_items_become_actions(parent, entry, ramen, dashi, tag):
    if (parent, entry, ramen, dashi, tag) == ("keep", *["drop"] * 4):
        return                                                   # nothing to deliver, see test_connect_items
    actions = ready(run(), f"1={parent}", f"2={entry}", f"3={ramen}", f"4={dashi}", f"5={tag}")
    doc = connect_set.build_set(META, actions)
    assert set_check.schema_checked() and set_check.set_failures(doc) == []
    made = {(a["action"], a.get("marker") or a.get("expected_absent_marker") or a.get("property")): a for a in doc["actions"]}
    wanted = {("add_relationship", "up::"): parent != "keep", ("link_to_moc", None): entry == "take",
              ("insert_under_marker", "related::"): "take" in (ramen, dashi), ("edit_frontmatter", "tags"): tag == "take"}
    assert set(made) == {key for key, is_taken in wanted.items() if is_taken} and len(made) == len(doc["actions"])
    assert [a["id"] for a in doc["actions"]] == [f"I{n:02d}" for n in range(1, len(made) + 1)]
    related = made.get(("insert_under_marker", "related::"), {}).get("content", "")
    assert ("[[Ramen]]" in related, "[[Dashi]]" in related) == (ramen == "take", dashi == "take")
    if entry == "take":
        assert made["link_to_moc", None]["target_moc_path"] == (FOOD if parent == "keep" else COOKING)
    for (kind, _), action in made.items():
        expects = {"add_relationship": {"expected_line"}, "insert_under_marker": {"expected_absent_marker"},
                   "edit_frontmatter": {"expected"}, "link_to_moc": set()}[kind]
        assert expects <= action.keys() and "depends_on" not in action


def test_only_the_id_is_added():
    actions = ready(run())
    before = copy.deepcopy(actions)
    doc = connect_set.build_set(META, actions)
    assert [{**a, "id": ""} for a in doc["actions"]] == before == actions
    assert {k: v for k, v in doc.items() if k != "actions"} == {
        "schema_version": "5", "type": "tomo-instructions", "generated": META.generated, "profile": "miyo",
        "md_peer": "2027-01-02_101500_instructions"}


def test_an_action_with_an_id_is_refused():
    actions = ready(run())
    with pytest.raises(ValueError, match="has an id"):
        connect_set.build_set(META, [*actions, {**actions[0], "id": "I01"}])


def under_one_heading():
    return run(note=BARE, picks=picks(place_heading={"parent": "Steps", "peer": "Steps"}))


def test_the_related_line_has_the_smaller_id_under_one_heading():
    bench = under_one_heading()
    doc = connect_set.build_set(META, ready(bench))
    inserts = [(a["id"], a["expected_absent_marker"]) for a in doc["actions"] if a["action"] == "insert_under_marker"]
    assert inserts == [("I01", "related::"), ("I02", "up::")]
    after = hashi.apply({PATH: bench.note, **bench.mocs}, doc)
    assert set(after.outcomes.values()) == {"applied"}
    assert "## Steps\nup:: [[Cooking (MOC)]]\nrelated:: [[Ramen]], [[Dashi]]\n\nFry it." in after.files[PATH]


@pytest.mark.parametrize("make", [run, under_one_heading], ids=["callout", "heading"])
def test_the_dry_run_accepts_the_delivered_text(make, tmp_path):
    texts = connect_set.payloads(META, ready(make()))
    assert tuple(texts) == STEPS
    path = tmp_path / "set.json"
    path.write_text(texts["instructions_json"], encoding="utf-8")
    done = subprocess.run([sys.executable, str(DRY_RUN), str(path)], capture_output=True, text=True)
    assert (done.returncode, done.stderr) == (0, "") and "actions OK" in done.stdout


# ── The readable file ────────────────────────────────────────────────────────


def test_the_readable_file_names_no_source():
    actions = ready(run())
    texts = connect_set.payloads(META, actions)
    md = texts["instructions_md"]
    front = yaml.safe_load(md.split("---\n")[1])
    assert front["tomo"]["sources"] == [] and front["tomo"]["run_id"] == "run-1"
    assert front["action_count"] == len(actions) == md.count("- [ ] Applied")
    assert all(f"### {a['id']} — " in md for a in json.loads(texts["instructions_json"])["actions"])
    assert f"# Instructions\n\n{connect_set.VIEW_LINE}\n" in md and "amendment" not in md
    assert texts == connect_set.payloads(META, actions), "built again it is the same, byte by byte"


# ── The list ─────────────────────────────────────────────────────────────────


def test_the_list_of_the_walkthrough():
    assert view(run(), "4=drop") == """Note: `Recipes/Okonomiyaki.md` · MOC: `Maps/Cooking (MOC).md`

**1.** Parent `Cooking (MOC)` · add
- now: `up:: [[Food (MOC)]]`
- new: `up:: [[Food (MOC)]], [[Cooking (MOC)]]`
- why: `A recipe.`
- other choices: replace:1 (takes out `[[Food (MOC)]]`), keep
- also fitting: `Japan (MOC)` (`From Osaka.`)

**2.** Entry in `Cooking (MOC)` · take
- now: not listed
- new: `- [[Okonomiyaki]]`
- where: under `Japan`, after `- [[Ramen]]`, before `## Italy`
- other choices: drop

**3.** Related · take
- now: nothing
- new: `[[Ramen]]`
- where: a new line in the callout for links
- why: `Also from Japan.`
- other choices: drop

**4.** Related · dropped, nothing changes
- now: nothing
- proposed: `[[Dashi]]`
- where: a new line in the callout for links
- why: `Used in it.`
- other choices: take

**5.** Tag · take
- now: `tags: ["recipe"]`
- new: `topic/cooking/japan` (added, the rest stays)
- why: `The topic.`
- other choices: drop
"""


def test_replace_and_keep_say_what_happens():
    replaced = part(view(run(), "1=replace:1"), 1)
    assert replaced.startswith("**1.** Parent `Cooking (MOC)` · replace:1 (takes out `[[Food (MOC)]]`)\n")
    assert "\n- new: `up:: [[Cooking (MOC)]]`\n" in replaced and "\n- other choices: add, keep\n" in replaced
    text = view(run(), "1=keep")
    kept = part(text, 1)
    assert kept.startswith("**1.** Parent · keep, nothing changes: the current parent stays, `Cooking (MOC)` is not "
                           "taken as parent\n")
    assert "\n- why: `A recipe.` (for `Cooking (MOC)`)\n" in kept
    assert "\n- now: `up:: [[Food (MOC)]]`\n- new: unchanged\n" in kept
    assert text.startswith("Note: `Recipes/Okonomiyaki.md` · MOC: `Maps/Food (MOC).md`\n")
    assert part(text, 2).startswith("**2.** Entry in `Food (MOC)` · take\n")


def test_all_current_parents_stay():
    bench = run(note=NOTE.replace("[[Food (MOC)]]", f"[[Food (MOC)]], [[{PLAIN[8:-3]}]]"))
    assert "nothing changes: the current parents stay, `Cooking (MOC)` is not taken as parent\n" in part(view(bench, "1=keep"), 1)


def test_a_kept_parent_that_cannot_be_changed_names_what_stays():
    text = forged(1, state="blocked", cause="two-places", choice="keep", new=run_items()[0]["old"])
    assert text.startswith("**1.** Parent · keep · not possible, nothing changes: the current parent stays, "
                           "`Cooking (MOC)` is not taken as parent\n")


@pytest.mark.parametrize("note, words, named", [
    (NOTE, ("1=keep", "3=drop", "4=drop"), {1: False, 3: False, 4: False}),
    (BARE, ("1=drop", "4=drop"), {1: False, 3: True, 4: False}),
    (NOTE, ("1=replace:1",), {1: True, 3: True, 4: True}),
], ids=["kept", "no parent", "taken"])
def test_a_users_wish_is_no_reason_for_leaving_it(note, words, named):
    bench = run(note=note, picks=picks(
        moc_by="user", related=[{"path": RAMEN, "by": "user"}], tags=[{"tag": "own/tag", "by": "user"}],
        place_heading={"parent": "Steps", "peer": "Steps"} if note == BARE else {}))
    text = view(bench, *words)
    assert {number: "- why: you asked for it" in part(text, number) for number in named} == named
    assert all(("- why:" in part(text, number)) == is_named for number, is_named in named.items())


def test_each_of_several_parents_has_its_number():
    bench = run(note=NOTE.replace("[[Food (MOC)]]", f"[[Food (MOC)]], [[{PLAIN[8:-3]}]]"))
    assert "\n- other choices: replace:1 (takes out `[[Food (MOC)]]`), replace:2 (takes out `[[Plain]]`), keep\n" in part(
        view(bench), 1)


def test_numbers_with_a_gap_stay_as_they_are():
    """A Markdown list would count 1, 2, 3."""
    bench = run()
    bench.propose()
    bench.picks["related"] = []
    text = view(bench)
    assert re.findall(r"^\*\*(\d+)\.\*\* ", text, re.M) == ["1", "2", "5"]
    assert not re.search(r"^\s*\d+[.)]\s", text, re.M)


def test_a_new_section_is_marked():
    rows = [{"moc": "Cooking (MOC)", "new_section": "Korea"}, PICKS["sections"][1]]
    assert "\n- where: new section `Korea`, after " in part(view(run(picks=picks(sections=rows))), 2)
    assert "new section" not in view(run())


def test_an_entry_at_the_edges_of_the_moc():
    item = {**run_items()[1], "section": "", "above": "", "below": ""}
    text = connect_set.render_view(PATH, {"items": [item], "notes": [], "runners_up": []}, NOTE)
    assert "\n- where: under no heading, at the start of the MOC, at the end of the MOC\n" in text


def run_items():
    bench = run()
    bench.propose()
    return copy.deepcopy(bench.doc["items"])


def test_a_long_neighbour_is_cut_and_a_value_is_not():
    bench = run()
    bench.mocs[COOKING] = bench.mocs[COOKING].replace("- [[Ramen]]", "- [[Ramen]] " + "x" * 300)
    bench.note = NOTE.replace("[[Food (MOC)]]", "[[Food (MOC)]] " + "y" * 300)
    text = view(bench)
    assert "after `- [[Ramen]] " + "x" * 68 + "…`, before" in part(text, 2)
    assert "y" * 300 in part(text, 1)


def test_a_line_end_of_windows_is_no_odd_character():
    items = run_items()
    items[0].update(old="up:: [[A]]\r\nup:: [[B]]\r")
    text = connect_set.render_view(PATH, {"items": items, "notes": [], "runners_up": []}, NOTE)
    assert "\n- now: `up:: [[A]]` and `up:: [[B]]`\n" in text


def test_a_dropped_value_is_not_called_added():
    assert "\n- proposed: `topic/cooking/japan`\n" in part(view(run(), "5=drop"), 5)


def test_the_heading_of_a_new_line_is_named():
    bench = under_one_heading()
    text = view(bench)
    for number in (1, 3, 4):
        assert "\n- now: nothing\n" in part(text, number)
        assert "\n- where: a new line directly below `Steps`\n" in part(text, number)


def test_an_empty_property_and_an_empty_line_say_where():
    in_property = part(view(run(note=BARE.replace("tags:", "up:\nrelated:\ntags:"))), 1)
    assert "\n- where: in the frontmatter\n" in in_property
    on_line = part(view(run(note=NOTE.replace("up:: [[Food (MOC)]]", "up::"))), 1)
    assert "\n- where: on the line that is there and empty\n" in on_line


@pytest.mark.parametrize("reason", [{}, {"reason": "Words of the model."}])
def test_a_users_own_pick_says_so(reason):
    bench = run(picks=picks(
        moc={"name": "Cooking (MOC)", **reason}, moc_by="user",
        related=[{"path": RAMEN, **reason, "by": "user"}],
        tags=[{"tag": "own/tag", **reason, "by": "user"}]))
    text = view(bench)
    for number in (1, 3, 4):
        assert "\n- why: you asked for it\n" in part(text, number)
    assert "Words of the model." not in text


def test_a_blocked_item_says_why_in_words():
    bench = run(note=NOTE.replace("tags:", 'up: "[[Food (MOC)]]"\ntags:'))
    text = part(view(bench), 1)
    assert text.startswith("**1.** Parent `Cooking (MOC)` · add · not possible, nothing changes\n")
    assert f"\n- because: {connect_set.WORDS['two-places']}\n" in text
    assert "\n- now: `up:: [[Food (MOC)]]` and `up: \"[[Food (MOC)]]\"`\n" in text
    assert "\n- proposed: `[[Cooking (MOC)]]`\n" in text


def test_an_item_that_is_there_by_now_changes_nothing():
    bench = run()
    bench.propose()
    bench.note = NOTE.replace("[recipe]", "[recipe, topic/cooking/japan]").replace(
        "up:: [[Food (MOC)]]", "up:: [[Food (MOC)]], [[Cooking (MOC)]]")
    bench.graph = {COOKING: [PATH]}
    text = view(bench)
    assert part(text, 1).startswith("**1.** Parent `Cooking (MOC)` · already there, nothing changes\n")
    assert "\n- now: listed already\n" in part(text, 2) + "\n" and "where:" not in part(text, 2)
    assert part(text, 5).startswith("**5.** Tag · already there, nothing changes\n")
    assert all("choices" not in part(text, n) and "proposed" not in part(text, n) for n in (1, 2, 5))
    assert "\n- now: `tags: [\"recipe\", \"topic/cooking/japan\"]`\n" in part(text, 5) + "\n"
    assert part(text, 2) == "**2.** Entry in `Cooking (MOC)` · already there, nothing changes\n- now: listed already"


def _parent_written(bench):
    bench.edit("[[Food (MOC)]]", "[[Food (MOC)]], [[Cooking (MOC)]]")


@pytest.mark.parametrize("done, lose, cause", [
    ((1, 2), lambda bench: bench.mocs.pop(COOKING), "moc-unreadable"),
    ((2,), lambda bench: bench.excluded.add(COOKING), "moc-excluded"),
], ids=["both done, MOC deleted", "entry done, MOC excluded"])
def test_an_item_that_was_done_and_lost_its_moc_is_shown(done, lose, cause):
    """It had no choice any more, so there is none to name."""
    bench = run()
    bench.propose()
    if 1 in done:
        _parent_written(bench)
    bench.graph = {COOKING: [PATH]}
    bench.propose()
    assert tuple(item["number"] for item in bench.items() if item["state"] == "done") == done
    lose(bench)
    bench.deliver()
    text = connect_set.render_view(PATH, bench.doc, bench.note)
    for number in done:
        shown = part(text, number)
        assert shown.split("\n")[0].endswith("`Cooking (MOC)` · not possible, nothing changes")
        assert f"\n- because: {connect_set.WORDS[cause]}" in shown
        assert not re.search("^- (new|proposed|other choices):", shown, re.M)


def forged(number, **changes) -> str:
    """One item of the walkthrough with other values."""
    item = {**run_items()[number - 1], **changes}
    return part(connect_set.render_view(PATH, {"items": [item], "notes": [], "runners_up": []}, NOTE), number)


@pytest.mark.parametrize("cause", ["needs-heading", "same-name", "name-not-linkable", "related-not-found",
                                   "single-link-only", "single-value-only"])
def test_a_fault_of_the_new_value_leaves_the_place_empty(cause):
    text = forged(3, state="blocked", cause=cause)
    assert "\n- now: nothing\n" in text and "where:" not in text
    assert "\n- now: not known\n" in forged(3, state="blocked", cause=cause, basis={"place": "blocked", "sha256": ""})


def test_a_blocked_entry_says_neither_where_nor_what_is_there():
    """Whether the MOC lists the note is what is not known."""
    text = forged(2, state="blocked", cause="listing-unknown")
    assert not re.search("^- (now|where):", text, re.M) and "\n- proposed: `- [[Okonomiyaki]]`\n" in text


def test_a_related_note_is_added_to_the_line_that_is_there():
    bench = run(note=NOTE.replace("(MOC)]]\n", "(MOC)]]\n> related:: [[Udon]]\n"))
    for number, name in ((3, "Ramen"), (4, "Dashi")):
        assert (f"\n- now: `related:: [[Udon]]`\n- new: `[[{name}]]` (added, the rest stays)\n"
                in part(view(bench), number))


def test_what_has_no_number_is_said():
    bench = run(picks=picks(moc=None, current_parent_fits=True, sections=[PICKS["sections"][1]],
                            tags=[{"tag": "recipe", "reason": "r", "by": "user"}], related=[]))
    text = view(bench)
    assert text.endswith(f"\n\n**Without a number**\n- {connect_set.WORDS['parent-fits']}\n"
                         f"- `recipe`: {connect_set.WORDS['tag-there']}\n- also fitting: `Japan (MOC)` (`From Osaka.`)\n")


def test_a_place_nothing_can_be_done_with_is_said_with_its_links():
    bench = run(note=NOTE.replace("tags:", 'related: "[[Pizza]]"\ntags:').replace("A pancake.", "related:: [[Udon]]"),
                picks=picks(related=[]))
    assert f"\n- related notes: {connect_set.WORDS['two-places']}: `[[Udon]]`, `[[Pizza]]`\n" in view(bench)


NO_FRONTMATTER = BARE[BARE.index("# Oko"):]


class NotIndexed(type(run())):
    """Kado answers as if the note had no properties."""

    def now(self):
        note, self.note = self.note, BARE                    # the kit reads the YAML, which can be broken here
        now = super().now()
        self.note = note
        return replace(now, text=note, frontmatter={})


def blocked_by(cause, make=run, **changes):
    bench = make(**changes)
    text = view(bench)
    items = [item for item in bench.items() if item["state"] == "blocked" and item["cause"] == cause]
    assert items and all(item["old"] == "" for item in items)
    return [part(text, item["number"]) for item in items]


@pytest.mark.parametrize("cause, make, note, kinds", [
    ("not-indexed", NotIndexed, BARE.replace("tags:", "up: '[[Food (MOC)]]'\nrelated: '[[Pizza]]'\ntags:"), "PRRT"),
    ("frontmatter-unreadable", NotIndexed, BARE.replace("tags:", "up: '[[Food (MOC)]]'\nrelated: [[[\ntags:"), "PRRT"),
    ("two-keys", run, BARE.replace("tags:", "Tags: [a]\ntags:"), "T"),
], ids=["not indexed", "broken", "doubled key"])
def test_a_value_that_could_not_be_read_is_not_called_nothing(cause, make, note, kinds):
    parts = blocked_by(cause, make, note=note, position="frontmatter")
    assert "".join(re.match(r"\*\*\d+\.\*\* (.)", text)[1] for text in parts) == kinds
    assert all("\n- now: not known\n" in text and "nothing\n" not in text for text in parts)


def test_a_lost_note_does_not_hide_that_the_place_was_not_read():
    bench = NotIndexed(note=BARE.replace("tags:", "related: '[[Pizza]]'\ntags:"), position="frontmatter")
    bench.propose()
    bench.missing = {RAMEN}
    bench.deliver()
    text = part(connect_set.render_view(PATH, bench.doc, bench.note), 3)
    assert f"\n- because: {connect_set.WORDS['related-not-found']}\n" in text and "\n- now: not known\n" in text


def test_a_relationship_that_is_not_configured_is_not_called_nothing():
    class Unconfigured(type(run())):
        def now(self):
            same = {"marker": "up::", "position": "connect_callout", "multi": True, "separator": ", "}
            return replace(super().now(), relationships=relationships_of({"parent": same, "peer": same}))
    parts = blocked_by("relationship-not-configured", Unconfigured)
    assert len(parts) == 3 and all("\n- now: not known\n" in text for text in parts)


def test_an_earlier_value_of_a_lost_moc_is_not_called_nothing():
    """The item is the one of the last reading; what the note holds now was not compared."""
    item = {**run_items()[0], "old": "", "state": "blocked", "cause": "moc-unreadable", "basis": {"place": "moc", "sha256": ""}}
    text = connect_set.render_view(PATH, {"items": [item], "notes": [], "runners_up": []}, NOTE)
    assert "\n- now: not known\n" in text


def test_a_place_that_is_empty_is_called_nothing():
    """Also when something else blocks the item."""
    text = view(run(note=NO_FRONTMATTER, picks=picks(place_heading={"parent": "none", "peer": "none"})))
    for number in (1, 3, 4):
        assert f"\n- because: {connect_set.WORDS['no-place']}\n" in part(text, number)
    assert text.count("\n- now: nothing\n") == 4 and "not known" not in text
    bench = run()
    bench.propose()
    bench.missing = {RAMEN}
    bench.deliver()
    gone = part(connect_set.render_view(PATH, bench.doc, bench.note), 3)
    assert f"\n- because: {connect_set.WORDS['related-not-found']}\n" in gone and "\n- now: nothing\n" in gone


def test_a_current_parent_that_is_no_moc_is_named():
    note = NOTE.replace("[[Food (MOC)]]", "[[Food (MOC)]], [[Plain]], [[Lost `note`]]")
    for changes in ({}, {"moc_by": "user"}):
        text = view(run(note=note, picks=picks(**changes)))
        assert ("\n- current parents: `[[Plain]]` is no MOC Tomo knows, ``[[Lost `note`]]`` leads to no note Tomo can find\n"
                in part(text, 1))
    assert "current parents" not in view(run())


def test_parents_are_unknown_when_kado_gave_no_links():
    """Neither "no MOC" nor "no note": nobody knows."""
    bench = run()
    bench.resolve, bench.links_unknown = lambda target: None, True
    text = view(bench)
    assert "\n- current parents: `[[Food (MOC)]]` is unknown: Kado gave no answer\n" in part(text, 1)
    assert f"\n- {connect_set.WORDS['links-unknown']}\n" in text
    assert "no MOC Tomo knows" not in text and "no note Tomo can find" not in text
    assert connect_set.WORDS["links-unknown"] not in view(run())


def test_a_list_that_changes_nothing_says_so():
    line = "\n**Nothing in this list changes anything.**\n"
    assert line in view(run(), "1=keep", "2=drop", "3=drop", "4=drop", "5=drop")
    assert line not in view(run(), "1=keep", "2=drop", "3=drop", "4=drop")


@pytest.mark.parametrize("note, words, said", [
    (COMMENT, (), True), (COMMENT, ("5=drop",), False), (NOTE, (), False),
    (COMMENT.replace("tags:", "up:\ntags:").replace("> up:: [[Food (MOC)]]\n", ""), ("5=drop",), True),
    (COMMENT.replace("tags:", "up:\ntags:").replace("> up:: [[Food (MOC)]]\n", ""), ("1=drop", "5=drop"), False),
], ids=["tag taken", "tag dropped", "no comment", "parent in a property", "all dropped"])
def test_comments_are_announced_when_a_property_changes(note, words, said):
    text = view(run(note=note), *words)
    assert text.count(connect_set.COMMENT_NOTICE) == said


# ── Text that wants to be more than text ─────────────────────────────────────

HOSTILE = [
    "x\n\n**9.** Tag · take\n- new: y", "x\r\n# Heading\r\n- other choices: take", "`", "``", "a ``` b", "`x` · drop", "` `",
    "```\n**9.** Tag", " x ", "</code><br>**9.** Tag", "\x1b[2K\x1b[1G**9.** Tag", "a\x85b\u2028c\u2029d\x0be\x0cf", "\u202e9 gat", "\ud800",
    "\t- x", "~~~", "[x](y)", "",
]


def _with(doc, text):
    """Every text from a note or the model replaced, where there was one."""
    doc = copy.deepcopy(doc)
    for item in doc["items"]:
        for name in ("old", "new", "reason", "section", "above", "below", "moc", "moc_name", "heading"):
            if item.get(name):
                item[name] = text
        for parent in item.get("parents", ()):
            parent["link"] = text
    for row in doc["notes"]:
        row.update({"item": text} if row["item"] not in ("", "parent", "peer") else {})
        row.update({"links": [text]} if "links" in row else {})
    for row in doc["runners_up"]:
        row.update(name=text, reason=text)
    return doc


def _own_words(text: str) -> str:
    """The view without what stands in code spans; the two spans of a text with a line end count as one."""
    return re.sub(r"<>(?: and <>)+", "<>", SPAN.sub("<>", text))


@pytest.mark.parametrize("text", HOSTILE, ids=range(len(HOSTILE)))
def test_no_text_can_look_like_a_part_of_the_list(text):
    bench = run(note=NOTE.replace("tags:", 'related: "[[Pizza]]"\ntags:').replace("A pancake.", "related:: [[Udon]]"))
    bench.propose()
    bench.doc["notes"] += [{"note": "tag-there", "item": "a"}, {"note": "two-places", "item": "peer", "links": ["b"]}]
    for target in (PATH, text or PATH):
        harmless = connect_set.render_view("a.md", _with(bench.doc, "plain"), bench.note)
        shown = connect_set.render_view(target, _with(bench.doc, text or "plain"), bench.note)
        assert _own_words(shown) == _own_words(harmless)
        assert "`" not in _own_words(shown)
        assert not connect_set.has_unsafe_char(shown.replace("\n", "")) and shown.encode("utf-8")


def test_a_neighbour_is_cut_without_opening_a_span():
    items = run_items()
    items[1]["above"] = "x" * 79 + "`" + "`y" * 20
    assert "`" not in _own_words(connect_set.render_view(PATH, {"items": items, "notes": [], "runners_up": []}, NOTE))


# ── Words for every cause ────────────────────────────────────────────────────


# Findings about picks.json. They refuse the list and never stand in one.
FINDINGS_ONLY = {connect_tags.CAUSE_INVALID, connect_tags.CAUSE_NOT_PROPOSABLE, connect_tags.CAUSE_UNKNOWN}


def _identifiers() -> set[str]:
    """Every cause and every note an item or a list can carry, read from the libraries that make them."""
    tree = ast.parse(Path(connect_build.__file__).read_text(encoding="utf-8"))
    found = {node.value for node in ast.walk(tree) if isinstance(node, ast.Constant) and isinstance(node.value, str)
             and re.fullmatch(r"(?:parent|no|related|tag|already|links)(?:-[a-z]+)+", node.value)}
    found = found - connect_picks.DETAILS.keys() | {connect_picks.RELATED_NOT_FOUND}
    for module in (connect_build, connect_moc, connect_place, connect_tags, property_edit, relationship_lines):
        found |= {value for name, value in vars(module).items() if name.startswith(("CAUSE_", "MOC_"))}
    return found - FINDINGS_ONLY


def test_every_cause_has_words_and_no_word_is_left_over():
    assert {"related-is-note", "parent-fits", "two-places", "moc-unreadable"} <= _identifiers()
    assert set(connect_set.WORDS) == _identifiers()
    assert not any("`" in words or words.endswith(".") for words in connect_set.WORDS.values())


def test_an_unknown_cause_is_still_shown():
    items = run_items()
    items[0].update(state="blocked", cause="brand-new")
    assert "\n- because: `brand-new`\n" in connect_set.render_view(
        PATH, {"items": items, "notes": [], "runners_up": []}, NOTE)
