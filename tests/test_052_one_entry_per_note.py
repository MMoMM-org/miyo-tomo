#!/usr/bin/env python3
# version: 0.1.0
"""test_052_one_entry_per_note.py — one MOC entry per note, each waiting for its own note (052 T3.5).

PRD F5-AC3 to F5-AC5; SDD ADR-4, consumer contract 5. The sets come from the real `instruction-render.py`, only Kado
is a fake. Each one is checked against both schemas, by the real dry-run and by the real `instructions-diff.py`.

All data is synthetic; every file goes to tmp_path.
"""
from __future__ import annotations

import re
import subprocess
import sys

import pytest
from jsonschema import validate

from baselines_kit import every_source_has_a_baseline
import test_052_certain_deletions_pass2 as kit
from test_052_certain_deletions_pass2 import INBOX, SCRIPTS_DIR, daily, ir, item, pass2  # noqa: F401
from test_052_relationship_producers import FILE, SCHEMAS, entry, extension, new_moc
from test_052_withdrawal_and_coverage import GROUP, MOC, MOC_ITEM, WALK, VaultKado, audit, vault  # noqa: F401

from lib import action_dependencies  # noqa: E402
from lib.relationship_producers import relationships_of  # noqa: E402
from lib.render_dependents import declare_dependencies, withdraw_dependents  # noqa: E402
from lib.render_member_lines import MemberLines  # noqa: E402
from lib.render_moc_actions import _link_to_moc_action  # noqa: E402

FOOTER = "[!compass] Way"
NIGHTS = f"# Nights\n\nSome text.\n\n> {FOOTER}\n> [[Home]]\n"
SECTION = {"type": "callout", "value": None, "placement": "before", "new_section": "Sleep"}
NAMES = ("Dreams", "Naps", "Yawns")


def note(id_, title, *, folder="Atlas/202 Notes/", source=None, mocs=("Nights",), anchor=SECTION, **extra):
    """An approved note with an entry in each of ``mocs``."""
    source = source or f"{title}.md"
    return item(id_, title, destination=folder, source_path=source.rsplit("/", 1)[-1][:-3], item_key=f"{INBOX}{source}",
                parent_moc=mocs[0], parent_mocs=list(mocs), keep_source=True,
                candidate_mocs=[{"path": f"Atlas/200 Maps/{m}.md", "anchor": anchor} for m in mocs], **extra)


@pytest.fixture
def build(pass2, monkeypatch, tmp_path):  # noqa: F811
    """Pass 2 over ``items``; ``taken`` are places in the vault that hold another note."""
    every_source_has_a_baseline(monkeypatch)

    def run(items, *, moc=NIGHTS, taken=(), notes=None, **kw):
        sources = {i["item_key"]: kit.BODY for i in items if i.get("item_key")}
        result = pass2(items, notes={MOC: moc, **sources, **dict.fromkeys(taken, "# another note\n"), **(notes or {})},
                       **kw)
        assert result.rc == 0
        for schema in SCHEMAS:
            validate(result.doc, schema)
        dry = subprocess.run([sys.executable, str(SCRIPTS_DIR / "instructions-dryrun.py"),
                              str(tmp_path / "tomo-tmp" / "rendered" / "instructions.json")],
                             capture_output=True, text=True)
        assert dry.returncode == 0, dry.stderr
        assert result.audit.returncode == 0, result.audit.stdout
        ids = {a["id"] for a in result.doc["actions"]}
        for action in result.doc["actions"]:
            assert set(action.get("depends_on") or []) <= ids
            assert action["action"] == "delete_source" or action.get("depends_on") != []
        return result
    return run


def entries(result):
    return [a for a in result.doc["actions"] if a["action"] == "link_to_moc"]


def move_of(result, folder, title):
    (found,) = [a["id"] for a in result.doc["actions"] if a.get("destination") == f"{folder}{title}.md"]
    return found


# ── One action per note ──────────────────────────────────────────────────────


def test_three_notes_for_one_new_section_are_three_actions(build):
    result = build([note(f"S0{n}", title) for n, title in enumerate(NAMES, 1)])
    found = entries(result)
    assert [a["line_to_add"] for a in found] == [f"- [[{title}]]" for title in NAMES]
    assert [a["new_section"] for a in found] == ["Sleep"] * 3
    assert {(a["anchor"]["type"], a["anchor"]["value"], a["placement"]) for a in found} == {("callout", FOOTER, "before")}
    assert [int(a["id"][1:]) for a in found] == sorted(int(a["id"][1:]) for a in found)
    assert [a["depends_on"] for a in found] == [[move_of(result, "Atlas/202 Notes/", title)] for title in NAMES]


def test_a_note_that_is_not_filed_costs_its_own_entry_only(build):
    result = build([note(f"S0{n}", title) for n, title in enumerate(NAMES, 1)], taken=["Atlas/202 Notes/Dreams.md"])
    assert [a["line_to_add"] for a in entries(result)] == ["- [[Naps]]", "- [[Yawns]]"]
    assert [a["new_section"] for a in entries(result)] == ["Sleep"] * 2


def test_an_existing_heading_is_left_to_hashi(build):
    """The readable file and the set name the section; the anchor stays the place for the case that it is gone."""
    (found,) = entries(build([note("S01", "Dreams")], moc=f"# Nights\n\n## SLEEP\n\n- [[Old]]\n\n> {FOOTER}\n"))
    assert found["new_section"] == "Sleep"
    assert found["line_to_add"] == "- [[Dreams]]"


def test_an_entry_without_a_new_section_has_no_such_field(build):
    (found,) = entries(build([note("S01", "Dreams", anchor={**SECTION, "new_section": None})]))
    assert "new_section" not in found


SPELLINGS = {
    "as is": ("Sleep", "Sleep"),
    "several lines": ("Sleep\nand a sentence about it", "Sleep"),
    "windows line end": ("Sleep\r\nmore", "Sleep"),
    "spaces around": ("  Sleep \t", "Sleep"),
    "heading marks": ("## Sleep", "Sleep"),
    "heading marks twice": ("# ## Sleep", "Sleep"),
    "marks at the end stay": ("Learning C #", "Learning C #"),
    "empty": ("", None),
    "blank": (" \n", None),
    "marks only": ("## ", None),
    "nothing before the line break": ("\nSleep", None),
    "no text": (2026, None),
}


@pytest.mark.parametrize("given,expected", SPELLINGS.values(), ids=SPELLINGS)
def test_a_section_is_one_line_of_text(given, expected):
    action = _link_to_moc_action([0], "Nights", "Dreams", {**SECTION, "new_section": given})
    assert action.get("new_section") == expected
    assert ("new_section" in action) == (expected is not None)


@pytest.mark.parametrize("value", [None, FOOTER])
@pytest.mark.parametrize("kind,section,expected", [
    ("callout", "Sleep", "before"), ("line", "Sleep", "after"), ("heading", "Sleep", "before"),
    ("callout", None, "inside"), ("callout", "## ", "inside")])
def test_a_new_section_is_never_placed_inside(value, kind, section, expected):
    anchor = {"type": kind, "value": value, "placement": "inside", "new_section": section}
    assert _link_to_moc_action([0], "Nights", "Dreams", anchor)["placement"] == expected


@pytest.mark.parametrize("value", [None, FOOTER])
def test_an_inside_pair_of_an_edited_document_reaches_the_set_as_before(build, value):
    """The way in: a suggestions wire edited by hand, read by the real parser."""
    parser = kit.importlib.util.spec_from_file_location("parser_t052_t35", SCRIPTS_DIR / "suggestion-parser.py")
    module = kit.importlib.util.module_from_spec(parser)
    parser.loader.exec_module(module)
    anchor = module._norm_anchor({**SECTION, "value": value, "placement": "inside", "alt_headings": []})
    assert anchor["placement"] == "inside"
    (found,) = entries(build([note("S01", "Dreams", anchor=anchor)]))
    assert (found["placement"], found["anchor"]["value"], found["new_section"]) == ("before", FOOTER, "Sleep")


@pytest.mark.parametrize("name", ["_merge_new_section_links", "_serialize_new_sections", "_rewrite_existing_section_anchors",
                                  "insert_links", "withdraw_linking_inserts"])
def test_what_hashi_does_now_is_gone_here(name):
    assert not hasattr(ir, name)


# ── Two notes with one name ──────────────────────────────────────────────────

LEFT, RIGHT = "Atlas/A/", "Atlas/B/"


def dresden(id_, folder, source, **kw):
    return note(id_, "Dresden", folder=folder, source=source, **kw)


def test_two_notes_with_one_title_are_two_entries(build):
    result = build([dresden("S01", LEFT, "x/Dresden.md"), dresden("S02", RIGHT, "y/Dresden.md")])
    assert [(a["line_to_add"], a["depends_on"]) for a in entries(result)] == [
        (f"- [[{folder}Dresden|Dresden]]", [move_of(result, folder, "Dresden")]) for folder in (LEFT, RIGHT)]


def test_two_titles_with_one_file_name_are_two_entries(build):
    result = build([note("S01", "Sleep: deep", folder=LEFT), note("S02", "Sleep- deep", folder=RIGHT)])
    assert [(a["line_to_add"], a["depends_on"]) for a in entries(result)] == [
        (f"- [[{LEFT}Sleep- deep|Sleep: deep]]", [move_of(result, LEFT, "Sleep- deep")]),
        (f"- [[{RIGHT}Sleep- deep|Sleep- deep]]", [move_of(result, RIGHT, "Sleep- deep")])]


@pytest.mark.parametrize("taken,stays", [(LEFT, RIGHT), (RIGHT, LEFT)])
@pytest.mark.parametrize("mocs", [("Nights", "Nights"), ("Nights", "Days")])
def test_the_namesake_that_is_not_filed_takes_its_own_entry(build, taken, stays, mocs):
    result = build([dresden("S01", LEFT, "x/Dresden.md", mocs=mocs[:1]), dresden("S02", RIGHT, "y/Dresden.md", mocs=mocs[1:])],
                   taken=[f"{taken}Dresden.md"], notes={"Atlas/200 Maps/Days.md": NIGHTS})
    (found,) = entries(result)
    assert found["line_to_add"] == f"- [[{stays}Dresden|Dresden]]"
    assert found["depends_on"] == [move_of(result, stays, "Dresden")]
    assert found["target_moc"] == mocs[stays == RIGHT]
    assert len([line for line in result.relay if "[[Dresden]]" in line]) == 1, result.relay


@pytest.mark.parametrize("mocs", [("Nights", "Nights"), ("Nights", "Days")])
@pytest.mark.parametrize("lost", [0, 1])
def test_the_check_finds_the_lost_entry_of_one_of_two_namesakes(build, tmp_path, lost, mocs):
    result = build([dresden("S01", LEFT, "x/Dresden.md", mocs=mocs[:1]), dresden("S02", RIGHT, "y/Dresden.md", mocs=mocs[1:])],
                   notes={"Atlas/200 Maps/Days.md": NIGHTS})
    doc = result.doc
    gone = entries(result)[lost]
    doc["actions"] = [a for a in doc["actions"] if a is not gone]
    code, out = audit(tmp_path, doc)
    assert code == 1
    rows = {line.split()[0]: line for line in out.split("\n") if re.match(r" +S0\d ", line)}
    assert ("links=[OK]" in rows["S01"], "links=[OK]" in rows["S02"]) == (lost == 1, lost == 0)


def test_the_check_finds_one_note_entered_twice_in_place_of_its_namesake(build, tmp_path):
    """The counts agree then. Only what each entry waits for shows the fault."""
    result = build([dresden("S01", LEFT, "x/Dresden.md"), dresden("S02", RIGHT, "y/Dresden.md")])
    first, second = entries(result)
    second.update(line_to_add=first["line_to_add"], depends_on=first["depends_on"])
    assert audit(tmp_path, result.doc)[0] == 1


def test_two_notes_with_one_title_in_a_new_moc_are_two_entries(build):
    """The new MOC names its notes by the id of the suggestion."""
    moc = {**MOC_ITEM, "supporting_items": "S01, S02"}
    result = build([moc, dresden("S01", LEFT, "x/Dresden.md"), dresden("S02", RIGHT, "y/Dresden.md")])
    into_new = [a for a in entries(result) if a["target_moc"] == "Rest"]
    place = move_of(result, "Atlas/200 Maps/", "Rest")
    assert [sorted(a["depends_on"]) for a in into_new] == [
        sorted([place, move_of(result, folder, "Dresden")]) for folder in (LEFT, RIGHT)]


def test_a_note_with_the_name_of_its_new_moc_is_told_apart_from_it(build):
    result = build([{**MOC_ITEM, "supporting_items": "S01", "parent_moc": "Nights", "parent_mocs": ["Nights"]},
                    note("S01", "Rest", mocs=("Rest",), anchor=None)])
    moc, filed = move_of(result, "Atlas/200 Maps/", "Rest"), move_of(result, "Atlas/202 Notes/", "Rest")
    assert [(a["target_moc"], a["line_to_add"], a["depends_on"]) for a in entries(result)] == [
        ("Nights", "- [[Atlas/200 Maps/Rest|Rest]]", [moc]), ("Rest", "- [[Atlas/202 Notes/Rest|Rest]]", [filed, moc])]


# ── The coverage check ───────────────────────────────────────────────────────


@pytest.mark.parametrize("lost", range(3))
def test_the_check_counts_three_and_finds_each_lost_one(build, tmp_path, lost):
    result = build([note(f"S0{n}", title) for n, title in enumerate(NAMES, 1)])
    assert re.search(r"link_to_moc +3 +3 +\[OK\]", result.audit.stdout)
    gone = entries(result)[lost]
    result.doc["actions"] = [a for a in result.doc["actions"] if a is not gone]
    code, out = audit(tmp_path, result.doc)
    assert code == 1 and re.search(r"link_to_moc +3 +2 +\[DIFF\]", out)


def test_a_joined_action_no_longer_counts_for_its_notes(build, tmp_path):
    result = build([note(f"S0{n}", title) for n, title in enumerate(NAMES[:2], 1)])
    first, second = entries(result)
    first.update(line_to_add=f"{first['line_to_add']}\n{second['line_to_add']}", source_note_title=None)
    result.doc["actions"].remove(second)
    assert audit(tmp_path, result.doc)[0] == 1


# ── What an action waits for ─────────────────────────────────────────────────


def test_the_dependencies_are_declared_before_anything_is_withdrawn(build, monkeypatch):
    """After the guards the move is gone, and nothing could name it any more."""
    seen = []
    real = ir.declare_dependencies

    def watch(actions, *args):
        real(actions, *args)
        seen.extend(a["action"] for a in actions)
    monkeypatch.setattr(ir, "declare_dependencies", watch)
    build([note("S01", "Dreams"), note("S02", "Naps")], taken=["Atlas/202 Notes/Dreams.md"])
    assert seen == ["move_note"] * 2 + ["link_to_moc"] * 2


def test_an_insert_waits_for_the_note_it_links_to(build):
    group = {**GROUP, "target_path": WALK, "composed_block": "- see [[Dreams]]"}
    result = build([note("S01", "Dreams")], groups=[group], notes={WALK: "## Log\n", f"{INBOX}Other.md": kit.BODY})
    (insert,) = [a for a in result.doc["actions"] if a["action"] == "insert_under_marker"]
    assert insert["depends_on"] == [move_of(result, "Atlas/202 Notes/", "Dreams")]


def test_a_line_waits_for_the_new_moc_it_names(build):
    result = build([new_moc()], notes={WALK: "up:: [[Old]]\nrelated::\n"}, upstream="moc-proposal")
    lines = {a["marker"]: a for a in result.doc["actions"] if a["action"] == "add_relationship"}
    place = move_of(result, "Atlas/200 Maps/", "Rest")
    assert lines["up::"]["depends_on"] == [lines["related::"]["id"], place]
    assert "depends_on" not in lines["related::"], "its link stood in the note before"


def test_an_old_parent_that_moves_waits_for_no_namesake_of_it(build):
    """`[[Rest]]` stands in the note; that a new MOC of this name is not created changes nothing for it."""
    result = build([new_moc(members=()), new_moc("Runs", id_="S08")], taken=["Atlas/200 Maps/Rest.md"],
                   notes={WALK: "up:: [[Rest]]\nrelated::\n"}, upstream="moc-proposal")
    lines = {a["marker"]: a["line"] for a in result.doc["actions"] if a["action"] == "add_relationship"}
    assert lines == {"up::": "up:: [[Runs]]", "related::": "related:: [[Rest]]"}


def test_a_name_that_stays_on_the_peer_line_does_not_excuse_the_parent_line(build):
    result = build([new_moc()], notes={WALK: "up:: [[Old]]\nrelated:: [[Rest]]\n"}, upstream="moc-proposal")
    lines = {a["marker"]: a for a in result.doc["actions"] if a["action"] == "add_relationship"}
    assert (lines["up::"]["line"], lines["related::"]["line"]) == ("up:: [[Rest]]", "related:: [[Rest]], [[Old]]")
    assert lines["up::"]["depends_on"] == [lines["related::"]["id"], move_of(result, "Atlas/200 Maps/", "Rest")]
    assert "depends_on" not in lines["related::"]


REST = {"id": "I01", "action": "create_moc", "destination": "Atlas/200 Maps/Rest.md", "title": "Rest"}
UP, PEER = {"action": "add_relationship", "marker": "up::"}, {"action": "add_relationship", "marker": "related::"}


def parent_line(before, after):
    return {**UP, "id": "I08", "target_moc_path": WALK, "expected_line": f"up:: {before}", "line": f"up:: {after}"}


def parent_property(before, after):
    return {"id": "I08", "action": "edit_frontmatter", "path": WALK, "property": "up", "operation": "set",
            "expected": [before], "value": after.split(", ")}


TAKES_REST = {
    "line": {**PEER, "target_moc_path": WALK, "expected_line": "related::", "line": "related:: [[Rest]]"},
    "insert": {"action": "insert_under_marker", "target_path": WALK, "content": "related:: [[Rest]]",
               "expected_absent_marker": "related::"},
    "property": {"action": "edit_frontmatter", "path": WALK, "property": "related", "operation": "set",
                 "value": "[[Rest]]", "expected_absent": True},
}


@pytest.mark.parametrize("taker", TAKES_REST.values(), ids=TAKES_REST)
@pytest.mark.parametrize("parent", [parent_line, parent_property])
@pytest.mark.parametrize("before,after,expected", [
    ("[[Rest]]", "[[Runs]]", None),                         # it moves: an old link
    ("[[Maps/Rest|r]]", "[[Runs]]", None),
    ("[[Rest]]", "[[Rest]], [[Runs]]", ["I01"]),            # it stays there, so here it is new
    ("[[Rest]]", "[[Maps/Rest|r]], [[Runs]]", ["I01"]),
    ("[[rest]]", "[[Runs]]", ["I01"]),                      # another name, as `relationship_lines` compares
    ("[[Old]]", "[[Rest]]", ["I01"])])
def test_only_a_link_that_leaves_one_line_is_an_old_one_on_another(parent, taker, before, after, expected):
    actions = [dict(REST), parent(before, after), {**taker, "id": "I09"}]
    action_dependencies.annotate(actions)
    assert actions[2].get("depends_on") == expected


def test_handler_text_and_other_notes_are_not_excused():
    handler = {"id": "I08", "action": "insert_under_marker", "target_path": WALK, "content": "[[Rest]]"}
    other = {**TAKES_REST["line"], "id": "I09", "target_moc_path": MOC}
    actions = [dict(REST), parent_line("[[Rest]]", "[[Runs]]"), handler, other]
    action_dependencies.annotate(actions)
    assert [a["depends_on"] for a in actions[2:]] == [["I01"], ["I01"]]


def test_an_entry_in_a_moc_does_not_wait_for_a_note_with_the_name_of_the_moc(build):
    result = build([note("S01", "Dreams"), note("S02", "Nights", mocs=("Days",))], taken=["Atlas/202 Notes/Nights.md"],
                   notes={"Atlas/200 Maps/Days.md": NIGHTS})
    (found,) = entries(result)
    assert (found["target_moc_path"], found["line_to_add"]) == (MOC, "- [[Dreams]]")
    assert found["depends_on"] == [move_of(result, "Atlas/202 Notes/", "Dreams")]


def test_a_place_that_is_taken_is_there_without_the_move():
    move = {"id": "I01", "action": "move_note", "source": "100 Inbox/a.md", "destination": WALK, "title": "Walk"}
    written = {"id": "I02", "action": "insert_under_marker", "target_path": WALK, "content": "x"}
    linking = {**written, "id": "I03", "content": "[[Walk]]", "target_path": MOC}
    for listing, expected in ((None, ["I01"]), (lambda _folder: {}, ["I01"]),
                              (lambda _folder: {WALK.casefold(): WALK}, None)):
        actions = [dict(move), dict(written), dict(linking)]
        declare_dependencies(actions, listing)
        assert actions[1].get("depends_on") == expected
        assert actions[2]["depends_on"] == ["I01"], "a link means the new note in any case"


def test_two_moves_of_one_name_are_both_needed_unless_the_builder_named_one():
    moves = [{"id": f"I0{n}", "action": "move_note", "source": f"{INBOX}{n}.md", "destination": f"{folder}Dresden.md",
              "title": "Dresden", "parent_mocs": ["Nights"]} for n, folder in ((1, LEFT), (2, RIGHT))]
    link = {"action": "link_to_moc", "target_moc": "Nights", "target_moc_path": MOC, "line_to_add": "- [[Dresden]]"}
    actions = [*moves, {**link, "id": "I03"}, {**link, "id": "I04", "depends_on": ["I02"]}]
    action_dependencies.annotate(actions)
    assert [a["depends_on"] for a in actions[2:]] == [["I01", "I02"], ["I02"]]


# ── A line whose other half was taken out ────────────────────────────────────


def line_of(id_, marker, text, **extra):
    return {"id": id_, "action": "add_relationship", "target_moc_path": WALK, "marker": marker, "line": text,
            "expected_line": marker, **extra}


@pytest.mark.parametrize("parent_waits,cause", [(["I03"], "parent-cannot-move"),
                                                (["I03", "I01"], "dependency-left-out")])
def test_a_parent_line_taken_out_with_its_peer_line_says_why(parent_waits, cause):
    records = []
    peer = line_of("I03", "related::", "related:: [[Old]], [[Rest]]", depends_on=["I01"])
    parent = line_of("I04", "up::", "up:: [[Runs]]", depends_on=parent_waits)
    kept, _, _ = withdraw_dependents([peer, parent], ["I01"], records)
    assert kept == []
    assert [(r["field"], r["cause"]) for r in records] == [("related::", "dependency-left-out"), ("up::", cause)]


def test_the_user_reads_the_right_reason_for_such_a_parent_line(build):
    """`[[Rest]]` on the peer line fits two new MOCs, and one of them is not created."""
    mocs = [new_moc(beside=True), {**new_moc(members=("Other",), id_="S07"), "destination": "Atlas/Old/"},
            new_moc("Runs", id_="S08")]
    result = build(mocs, taken=["Atlas/Old/Rest.md"], notes={WALK: "up:: [[Old]]\nrelated::\n"}, upstream="moc-proposal")
    assert not [a for a in result.doc["actions"] if a["action"] == "add_relationship"]
    assert "- ⚠️ **Not changed:** `up::` in [[Walk]] — its present link would be lost, because Tomo cannot move it to " \
           "another line" in result.relay
    assert any("`related::` in [[Walk]] — it needs a note" in line for line in result.relay)


def test_a_line_that_appears_only_when_it_is_built_again_waits_for_its_moc():
    """With both MOCs the peer line has no room for the old parent, so the parent line is not built at all."""
    class Kado:
        def read_note(self, _path):
            return {"content": "up:: [[Old]]\nrelated::\n"}
    lines = MemberLines(Kado(), relationships_of({"parent": entry("up::"), "peer": entry("related::", multi=False)}))
    mocs = [{"id": f"I0{n}", "action": "create_moc", "destination": f"Atlas/200 Maps/{t}.md", "title": t}
            for n, t in enumerate(("Rest", "Runs"), 1)]
    counter, records = [2], []
    stand_ins = [a for moc, beside in zip(mocs, (True, False))
                 for a in lines.ask(WALK, moc["title"], beside, counter, moc["destination"])]
    actions = lines.settle([*mocs, *stand_ins], records)
    declare_dependencies(actions)
    assert [a["marker"] for a in actions[2:]] == ["related::"]
    actions = lines.withdraw(actions[1:], records)
    peer, parent = sorted(actions[1:], key=lambda a: a["marker"])
    assert (peer["line"], parent["line"]) == ("related:: [[Old]]", "up:: [[Runs]]")
    assert parent["depends_on"] == [peer["id"], "I02"]
    assert "depends_on" not in peer


# ── The other producers of these kinds ───────────────────────────────────────


@pytest.mark.parametrize("items,upstream", [
    ([FILE], "garden-audit"), ([extension()], "moc-proposal"), ([new_moc(), new_moc("Runs", id_="S08")], "moc-proposal")])
def test_sets_of_notes_in_the_vault_pass_every_check(build, items, upstream):
    result = build(items, notes={WALK: "up::\nrelated::\n"}, upstream=upstream)
    created = {a["id"] for a in result.doc["actions"] if a["action"] == "create_moc"}
    for action in result.doc["actions"]:
        assert set(action.get("depends_on") or []) <= created


def test_a_set_with_handler_text_or_a_day_only_passes_every_check(build):
    log = {**GROUP, "target_path": WALK}
    found = build([], daily_updates=daily(), groups=[log], notes={WALK: "## Log\n", f"{INBOX}Other.md": kit.BODY})
    kinds = {a["action"]: a.get("depends_on") for a in found.doc["actions"] if a["action"] != "delete_source"}
    assert kinds == {"update_log_entry": None, "insert_under_marker": None}
