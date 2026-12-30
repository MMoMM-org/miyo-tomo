#!/usr/bin/env python3
# version: 0.1.2
"""test_052_new_section_mixed.py — all entries of one set find their places in one MOC together (052 T3.5).

SDD ADR-4, consumer contract 5. A set can write section entries, ordinary entries and the entries of an extended MOC
into one MOC. Hashi runs them by id, each in the note the earlier ones left. The sets come from the real
`instruction-render.py` (only Kado is a fake); `hashi_link.apply` then does what Hashi does.

All data is synthetic; every file goes to tmp_path.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from test_052_certain_deletions_pass2 import CFG, pass2  # noqa: F401
from test_052_new_section_place import DEFAULT, KEY, MIYO, homes
from test_052_one_entry_per_note import SECTION, build, entries, note  # noqa: F401
from test_052_relationship_producers import extension
from test_052_withdrawal_and_coverage import WALK, vault  # noqa: F401

from lib import hashi_link  # noqa: E402
from lib.kado_client import KadoError  # noqa: E402
from lib.render_helpers import code_span  # noqa: E402
from lib.render_moc_actions import _build_link_to_moc_actions  # noqa: E402
from lib.render_resolve import resolve_section_names  # noqa: E402

PROPERTIES = "---\ntags:\n  - type/others/moc\n---\n"
QUERY = "```dataview\nLIST FROM [[Nights]]\nSORT file.name\n```\n"


def after(moc, found):
    """The MOC after Hashi ran ``found`` by id. Every entry with a place must be written."""
    for action in sorted(found, key=lambda a: int(a["id"][1:])):
        done = hashi_link.apply(moc, action)
        assert done.kind == "applied" or action["anchor"]["value"] is None, (action["id"], done.kind)
        moc = done.text
    return moc


def place_of(action):
    return action["anchor"]["type"], action["anchor"]["value"], action["placement"]


# ── 1. The entries of an extended MOC run after the sections ─────────────────

LISTS = {"a list": "# Nights\n\n- [[Old]]\n", "an editable callout": f"# Nights\n\n> {KEY}\n> - [[Old]]\n",
         "a footer": "# Nights\n\n- [[Old]]\n\n> [!compass] Way\n", "headings": "# Nights\n\n## Notes\n\n- [[Old]]\n"}
MIXES = {"section, extension": ["s", "x"], "extension, section": ["x", "s"], "section, entry, extension": ["s", "e", "x"],
         "extension, entry, section": ["x", "e", "s"], "entry, extension, two sections": ["e", "x", "s", "s"]}


def mixed(kinds):
    names = iter(("Dreams", "Naps"))
    plain = {"s": lambda n: note(f"S0{n}", next(names)), "e": lambda n: note(f"S0{n}", "Runs", anchor=None), "x": lambda n: extension()}
    return [plain[kind](number) for number, kind in enumerate(kinds, 1)]


@pytest.mark.parametrize("editable", [DEFAULT, MIYO], ids=["default", "miyo"])
@pytest.mark.parametrize("kinds", MIXES.values(), ids=MIXES)
@pytest.mark.parametrize("moc", LISTS.values(), ids=LISTS)
def test_no_entry_of_the_set_stands_under_a_new_section(build, monkeypatch, moc, kinds, editable):  # noqa: F811
    monkeypatch.setitem(CFG, "callouts.editable", editable)
    result = build(mixed(kinds), moc=moc)
    found = entries(result)
    sections = [a for a in found if "new_section" in a]
    others = [a for a in found if "new_section" not in a]
    assert {a["source_note_title"] for a in others} == {"Walk"} | ({"Runs"} if "e" in kinds else set())
    assert max(int(a["id"][1:]) for a in sections) < min(int(a["id"][1:]) for a in others), "Hashi runs the sections first"
    assert all(a["anchor"]["value"] for a in found)
    done, alone = homes(after(moc, found)), homes(after(moc, others))
    assert {line: done.get(line) for line in alone} == alone, "what stood in the MOC, and every ordinary entry, stays where it is"
    for action in sections:
        ((*_above, home),) = done[action["line_to_add"]]
        assert home == "Sleep"
    for action in found:                                   # the set stays one Hashi accepts, and the document names every entry
        assert [dep for dep in action.get("depends_on") or [] if int(dep[1:]) >= int(action["id"][1:])] == []
        assert f"`{action['line_to_add']}`" in result.md
    assert result.md.count("### Section `Sleep`") == 1


def test_the_member_lines_of_an_extended_moc_keep_their_actions(build):  # noqa: F811
    result = build([note("S01", "Dreams"), extension()], moc=LISTS["a list"], notes={WALK: "up:: [[Old]]\nrelated::\n"})
    kinds = [a["action"] for a in result.doc["actions"]]
    assert kinds.count("add_relationship") == 2 and kinds.count("link_to_moc") == 2
    ids = [int(a["id"][1:]) for a in result.doc["actions"]]
    assert sorted(ids) == list(range(1, len(ids) + 1)), "no id is left out or used twice"
    (parent,) = [a for a in result.doc["actions"] if a["action"] == "add_relationship" and a.get("depends_on")]
    assert set(parent["depends_on"]) < {a["id"] for a in result.doc["actions"] if a["action"] == "add_relationship"}


def test_the_builder_numbers_sections_then_extended_mocs_then_the_others():
    def item(id_, title, anchor):
        return {"id": id_, "title": title, "parent_mocs": ["Nights"], "candidate_mocs": [{"path": "Atlas/200 Maps/Nights.md", "anchor": anchor}]}
    wanted = [{"target_moc": "Nights", "member": "Walk", "target_moc_path": "Atlas/200 Maps/Nights.md"}]
    found = _build_link_to_moc_actions(
        [item("S01", "Runs", None), item("S02", "Dreams", SECTION), item("S03", "Swims", None), item("S04", "Naps", SECTION)], [7], {}, wanted)
    assert [(a["id"], a["source_note_title"], a.get("new_section")) for a in found] == [
        ("I08", "Dreams", "Sleep"), ("I09", "Naps", "Sleep"), ("I10", "Walk", None), ("I11", "Runs", None), ("I12", "Swims", None)]
    walk = found[2]
    assert (walk["target_moc"], walk["target_moc_path"], walk["line_to_add"]) == ("Nights", "Atlas/200 Maps/Nights.md", "- [[Walk]]")
    assert "depends_on" not in walk, "its note is in the vault already"


# ── 2. An anchor still names its place after the section is written ──────────

def test_an_entry_is_not_found_in_the_section_that_was_just_written(build):  # noqa: F811
    moc = "# N\n\ntext\n\n# B\n\n- \n"
    found = entries(build([note("S01", "Dreams"), note("S02", "Walks", anchor=None)], moc=moc))
    done = homes(after(moc, found))
    assert (done["- [[Walks]]"], done["- [[Dreams]]"]) == ([["B"]], [["N", "Sleep"]])


def test_an_entry_of_the_section_is_no_anchor_for_another_entry(build):  # noqa: F811
    """The last line is the link the section entry writes too, further up."""
    moc = "# N\n\n- [[Dreams]] and more\n\n# B\n\n- [[Dreams]]\n"
    found = entries(build([note("S01", "Dreams"), note("S02", "Walks", anchor=None)], moc=moc))
    done = homes(after(moc, found))
    assert done["- [[Walks]]"] == [["B"]] and done["- [[Dreams]]"][-1][-1] == "Sleep"


# ── 3. An entry without a section has a safe place at the end of the note ────

ENDS = {
    "properties and title": (f"{PROPERTIES}\n# Nights\n", ("block", "# Nights", "after"), f"{PROPERTIES}\n# Nights\n- [[Walks]]\n"),
    "properties only": (PROPERTIES, ("block", "  - type/others/moc\n---", "after"), f"{PROPERTIES}- [[Walks]]\n"),
    "title only": ("# Nights\n", ("block", "# Nights", "after"), "# Nights\n- [[Walks]]\n"),
    "a query at the end": (f"# Nights\n\n{QUERY}", ("block", "SORT file.name\n```", "after"), f"# Nights\n\n{QUERY}- [[Walks]]\n"),
    "a comment at the end": ("# Nights\n\n- [[Old]]\n\n%%\nsettings: hidden\n%%\n", ("block", "settings: hidden\n%%", "after"),
                             "# Nights\n\n- [[Old]]\n\n%%\nsettings: hidden\n%%\n- [[Walks]]\n"),
    "an empty item at the end": ("# Nights\n\n- [[Old]]\n- \n", ("block", "- [[Old]]\n-", "after"), "# Nights\n\n- [[Old]]\n- \n- [[Walks]]\n"),
    "a list": ("# Nights\n\n- [[Old]]\n- [[Older]]\n", ("line", "- [[Older]]", "after"), "# Nights\n\n- [[Old]]\n- [[Older]]\n- [[Walks]]\n"),
}


@pytest.mark.parametrize("moc,place,text", ENDS.values(), ids=ENDS)
def test_an_ordinary_entry_goes_to_a_safe_end_of_the_note(build, moc, place, text):  # noqa: F811
    result = build([note("S01", "Walks", anchor=None)], moc=moc)
    (found,) = entries(result)
    assert place_of(found) == place
    assert after(moc, [found]) == text
    assert "unresolved=0" in result.stderr
    first, *rest = place[1].split("\n")
    words = {"line": f"`{place[1]}`", "block": f"the line{'s' if rest else ''} {' to '.join(map(code_span, [first, *rest[-1:]]))} that ended the MOC before the steps in this file added anything to it"}
    assert f"- **Anchor:** {words[place[0]]} ({place[0]}, placement: after)\n- **Open the MOC and " in result.md


@pytest.mark.parametrize("moc", ["# Nights\n\n- [[Old]]\n\n%%\nnote\n", "# Nights\n\n- [[Old]]\n\n<br>\n", "# Nights\n\n```\ncode\n", ""],
                         ids=["open comment", "html", "open code", "empty"])
def test_where_nobody_would_see_an_entry_hashi_reports_it(build, moc):  # noqa: F811
    result = build([note("S01", "Walks", anchor=None)], moc=moc)
    (found,) = entries(result)
    assert found["anchor"]["value"] is None
    assert "(unresolved callout, placement: after)" in result.md


HIDDEN_ANCHORS = {
    "a callout in a comment": (f"# N\n\n%%\n> {KEY}\n%%\n\n- [[Old]]\n", ("line", "- [[Old]]", "after")),
    "a callout in code, and one below": (f"```\n> {KEY}\n```\n\n> {KEY}\n> - [[Old]]\n\ntext\n", ("callout", KEY, "after")),
    "a callout only in code": (f"# N\n\n```\n> {KEY}\n```\n\n- [[Old]]\n", ("line", "- [[Old]]", "after")),
    "a heading in a comment": ("# N\n\n%%\n## Draft\n%%\n\n## Notes\n\n- [[Old]]\n", ("heading", "Notes", "after")),
    "a heading in code": ("# N\n\n```\n## Notes\n```\n\n- [[Old]]\n", ("line", "- [[Old]]", "after")),
    "a heading with the title's name": ("# Notes\n\n## Notes\n\n- [[Old]]\n\n## Other\n", ("heading", "Other", "after")),
    "a footer in a comment": ("# N\n\n- [[Old]]\n\n%%\n> [!compass] Way\n%%\n", ("block", "> [!compass] Way\n%%", "after")),
    "a callout that another one hides from Hashi": (f"> [!BLOCKS] key concepts\n\n> {KEY}\n> - [[Old]]\n\n## Notes\n", ("heading", "Notes", "after")),
}


@pytest.mark.parametrize("moc,place", HIDDEN_ANCHORS.values(), ids=HIDDEN_ANCHORS)
def test_an_anchor_is_one_that_hashi_finds_where_it_can_be_seen(build, monkeypatch, moc, place):  # noqa: F811
    monkeypatch.setitem(CFG, "callouts.editable", DEFAULT)
    (found,) = entries(build([note("S01", "Walks", anchor=None)], moc=moc))
    assert place_of(found) == place
    lines = after(moc, [found]).split("\n")
    at = lines.index("- [[Walks]]")
    above = "\n".join(lines[:at])
    assert above.count("%%") % 2 == 0 and above.count("```") % 2 == 0, "the entry stands in a comment or in code"


# ── 4. The shipped template ──────────────────────────────────────────────────

def test_in_a_moc_from_the_shipped_template_a_section_goes_before_the_footer(build, monkeypatch):  # noqa: F811
    from test_052_new_section_place import TEMPLATE
    for editable in (DEFAULT, MIYO):
        monkeypatch.setitem(CFG, "callouts.editable", editable)
        found = entries(build([note("S01", "Dreams"), note("S02", "Walks", anchor=None)], moc=TEMPLATE))
        assert place_of(found[0]) == ("callout", "[!video] Action Items", "before")
        text = after(TEMPLATE, found)
        assert "- [[Old]]\n\n> [!blocks] Key Concepts\n- [[Walks]]\n\n## Sleep\n\n- [[Dreams]]\n\n> [!video] Action Items\n" in text


@pytest.mark.parametrize("below,place", [
    ("", ("callout", "[!video] Do", "before")), ("> [!puzzle] Topics\n\n---\n", ("callout", "[!video] Do", "before")),
    ("# Appendix\n", ("callout", "[!video] Do", "before")), ("## Related\n\n## More\n> [!puzzle] Topics\n", ("callout", "[!video] Do", "before")),
    ("- [[Other]]\n", ("line", "- [[Other]]", "after")), ("### Related\n", ("line", "> [!video] Do", "after")),
    ("> [!puzzle] Topics\n\nSee also the atlas.\n", ("line", "See also the atlas.", "after"))])
def test_a_heading_with_nothing_below_it_may_follow_the_footer(build, below, place):  # noqa: F811
    moc = f"# N\n\n- [[Old]]\n\n> [!video] Do\n\n## Related\n{below}"
    (found,) = entries(build([note("S01", "Dreams")], moc=moc))
    assert place_of(found) == place
    before, done = homes(moc), homes(after(moc, [found]))
    assert {line: done.get(line) for line in before} == before


# ── 6. The template of a MOC the set creates ─────────────────────────────────

class NewMoc:
    def __init__(self, template):
        self.template = template

    def read_note(self, path):
        if path == "N.md":
            raise KadoError("not found")
        return {"content": self.template}


@pytest.mark.parametrize("template,section,entry", [
    ("# {{title}}\n\n## About {{title}}\n\n## Notes\n", ("heading", "Notes", "before"), ("heading", "Notes", "after")),
    ("# {{title}}\n\n## About {{title}}\n", None, None),
    ("# T\n\n## Notes\n\n> [!compass] {{title}}\n", ("heading", "Notes", "before"), ("heading", "Notes", "after")),
    ("# T\n\ntext\n\n> [!compass] {{title}}\n", None, None),
    ("# T\n\n> [!blocks] {{title}}\n\n## Notes\n", ("heading", "Notes", "before"), ("heading", "Notes", "after")),
    ("# T\n\n> [!blocks] Key\n\n## About <% tp.file.title %>\n", ("line", "> [!blocks] Key", "after"), ("callout", "[!blocks] Key", "after")),
], ids=["heading", "only heading", "footer", "footer at the end", "callout", "templater"])
def test_an_anchor_with_template_code_names_no_place(template, section, entry):
    def link(id_, **more):
        return {"id": id_, "action": "link_to_moc", "target_moc": "N", "target_moc_path": "N.md", "placement": "after",
                "anchor": {"type": "callout", "value": None}, "line_to_add": f"- [[{id_}]]", **more}
    actions = [{"id": "I1", "action": "create_moc", "destination": "N.md", "template": "X/t_moc"}, link("I2", new_section="Sleep"), link("I3")]
    resolve_section_names(actions, NewMoc(template), DEFAULT)
    assert [a["anchor"]["value"] and place_of(a) for a in actions[1:]] == [section, entry]


def test_the_entries_are_placed_in_the_order_hashi_runs_them():
    """By the number in the id, wherever an action stands in the list. `text` ends the note: the section is written first
    and the entry goes above it. Run the other way round, the section would take the entry in."""
    def link(id_, **more):
        return {"id": id_, "action": "link_to_moc", "target_moc_path": "N.md", "placement": "after", "line_to_add": f"- [[{id_}]]",
                "anchor": {"type": "callout", "value": None}, **more}
    client = SimpleNamespace(read_note=lambda _path: {"content": "### A\n\ntext\n"})
    late = [link("I10", anchor={"type": "line", "value": "text"}), link("I9", new_section="Sleep")]
    assert resolve_section_names(late, client, DEFAULT) == 1 and place_of(late[1]) == ("line", "text", "after")
    early = [link("I10", new_section="Sleep"), link("I9", anchor={"type": "line", "value": "text"})]
    assert resolve_section_names(early, client, DEFAULT) == 0 and early[0]["anchor"]["value"] is None


def test_a_moc_is_read_once_and_only_when_an_entry_needs_a_place():
    reads = []
    client = SimpleNamespace(read_note=lambda path: reads.append(path) or {"content": "# N\n\ntext\n"})
    placed = {"id": "I1", "action": "link_to_moc", "target_moc_path": "M.md", "placement": "after", "line_to_add": "- [[a]]",
              "anchor": {"type": "heading", "value": "A"}}
    open_ = [{"id": f"I{n}", "action": "link_to_moc", "target_moc_path": "N.md", "placement": "after", "line_to_add": f"- [[{n}]]",
              "anchor": {"type": "callout", "value": None}} for n in (2, 3)]
    assert resolve_section_names([placed, *open_], client, DEFAULT) == 2
    assert reads == ["N.md"]
