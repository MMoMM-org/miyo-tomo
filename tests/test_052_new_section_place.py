#!/usr/bin/env python3
# version: 0.1.0
"""test_052_new_section_place.py — a new section never takes entries from an existing heading (052 T3.5).

SDD ADR-4, consumer contract 5. The sets come from the real `instruction-render.py` (only Kado is a fake) and pass
both schemas, the dry-run and `instructions-diff.py`. `applied` then does with the MOC what Hashi's `linkToMoc.ts`,
`anchorResolver.ts` and `sectionPlacement.ts` do (at bd029b2).

All data is synthetic; every file goes to tmp_path.
"""
from __future__ import annotations

import re
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from test_052_certain_deletions_pass2 import CFG, ir, pass2  # noqa: F401
from test_052_one_entry_per_note import FOOTER, SECTION, build, entries, note  # noqa: F401
from test_052_withdrawal_and_coverage import vault  # noqa: F401

from lib import hashi_anchor  # noqa: E402
from lib.new_section_place import placement_for, section_place  # noqa: E402
from lib.render_resolve import resolve_section_names  # noqa: E402

TOMO = Path(__file__).resolve().parents[1] / "tomo"
LINE = {**SECTION, "type": "line", "placement": "after"}
ENTRY = re.compile(r"\s*(?:[-*+]|\d+[.)])\s")
DEFAULT = ir.CONFIG_DEFAULTS["callouts.editable"]
MIYO = list(yaml.safe_load((TOMO / "profiles/miyo.yaml").read_text(encoding="utf-8"))["callout_defaults"]["editable"])
TEMPLATE = re.sub(r"{{\w+}}", "x", (TOMO / "config/templates/t_moc_tomo.md").read_text(encoding="utf-8")
                  .replace("{{body}}", "- [[Old]]"))
KEY, WAY = "[!blocks] Key Concepts", "[!connect] Your way around"


def applied(moc, actions):
    """The MOC after Hashi applied ``actions`` in id order; a missing anchor raises."""
    for action in actions:
        lines, anchor, section = moc.split("\n"), action["anchor"], action.get("new_section")
        found, masked = hashi_anchor.headings(moc), hashi_anchor.non_body_mask(lines)
        at = next((h for h in found if section and h[2].lower() == section.lower()), None)
        if at:
            end = next((h[0] for h in found if h[0] > at[0]), len(lines))
            items = [i for i in range(at[0] + 1, end) if ENTRY.match(lines[i])]
            lines.insert(items[-1] + 1 if items else at[0] + 1, action["line_to_add"])
        else:
            matches = {"line": lambda i: anchor["value"] in lines[i],
                       "heading": lambda i: any(h[0] == i and h[2] == anchor["value"] for h in found),
                       "callout": lambda i: not masked[i] and lines[i].rstrip().lower() == f"> {anchor['value']}".lower()
                       }[anchor["type"]]
            index = next(i for i in range(len(lines)) if matches(i))
            if action["placement"] != "before":
                index += 1
                while anchor["type"] == "callout" and lines[index].startswith(">"):
                    index += 1
            new = ["> " * (action["placement"] == "inside") + action["line_to_add"]]
            lines[index:index] = [f"## {section}", "", *new, ""] if section else new
        moc = "\n".join(lines)
    return moc


def homes(moc):
    """Per line with text outside the callouts: the headings above it, outermost first."""
    path, found, callout, heads = [], {}, False, {h[0]: h for h in hashi_anchor.headings(moc)}
    for index, line in enumerate(moc.split("\n")):
        callout = line.startswith(">") and (callout or line.startswith("> [!"))
        if index in heads:
            path = [h for h in path if h[1] < heads[index][1]] + [heads[index]]
        elif not callout and line.strip(" -"):
            found.setdefault(line, []).append([h[2] for h in path])
    return found


MOCS = {
    "headings only": ("# Nights\n\n## Key Concepts\n\n- [[Old]]\n\n## Other\n", ("line", "- [[Old]]", "after")),
    "headings without entries": ("# Nights\n\n## Key Concepts\n\n## Other\n", ("heading", "Other", "before")),
    "no heading, no callout": ("Some text.\n\n- [[Old]]\n", ("line", "- [[Old]]", "after")),
    "last line twice": ("# Nights\n\n## A\n\n- [[Old]]\n\n## B\n\n- [[Old]]\n", ("heading", "B", "before")),
    "last line inside another": ("# Nights\n\n## A\n\n- [[Old]] and more\n\n## B\n\n- [[Old]]\n", ("heading", "B", "before")),
    "table at the end": ("# Nights\n\n## A\n\n| Note | Day |\n|---|---|\n| [[Old]] | 1 |\n", ("line", "| [[Old]] | 1 |", "after")),
    "table without rows": ("# Nights\n\n## A\n\n| Note |\n|---|\n", ("heading", "A", "before")),
    "code at the end": ("# Nights\n\n## A\n\n- [[Old]]\n\n```\ncode\n```\n", ("heading", "A", "before")),
    "open code at the end": ("# Nights\n\n## A\n\n- [[Old]]\n\n```\n## no heading\ncode\n", ("heading", "A", "before")),
    "rule at the end": ("# Nights\n\n## A\n\n- [[Old]]\n\n---\n", ("heading", "A", "before")),
    "comment at the end": ("# Nights\n\n## A\n\n- [[Old]]\n\n%% note %%\n", ("heading", "A", "before")),
    "long comment at the end": ("# Nights\n\n## A\n\n- [[Old]]\n\n%%\n## B\nnote\n", ("heading", "A", "before")),
    "html comment at the end": ("# Nights\n\n## A\n\n- [[Old]]\n\n<!-- a\nb\n-->\n", ("heading", "A", "before")),
    "empty sub-heading at the end": ("# Nights\n\n## A\n\n- [[Old]]\n\n### B\n", ("heading", "A", "before")),
    "a name twice": ("# Nights\n\n## A\n\n- x\n\n## B\n\n- y\n\n## A\n\n- x\n", ("heading", "B", "before")),
    "footer": (f"# Nights\n\n## A\n\n- [[Old]]\n\n> {FOOTER}\n> [[Home]]\n", ("callout", FOOTER, "before")),
    "footer above the entries": (f"# Nights\n\n> {FOOTER}\n\n- [[Old]]\n", ("line", "- [[Old]]", "after")),
    "footer in code": (f"# Nights\n\n## A\n\n- [[Old]]\n\n```\n> {FOOTER}\n```\n\nText\n", ("line", "Text", "after")),
    "windows line ends": ("# Nights\r\n\r\n## A\r\n\r\n- [[Old]]\r\n", ("line", "- [[Old]]", "after")),

    # A callout is the footer when only callouts, blank lines and rules follow it.
    "footer, rule, callout": (f"## A\n\n- [[Old]]\n\n> {FOOTER}\n> [[Home]]\n\n---\n\n> [!puzzle] Topics\n", ("callout", FOOTER, "before")),
    "table after the footer": (f"## A\n\n> {FOOTER}\n\n| Note |\n|---|\n| [[Old]] |\n", ("line", "| [[Old]] |", "after")),
    "text after the footer": (f"## A\n\n> {FOOTER}\n\nText\n", ("line", "Text", "after")),
    "navigation of a footer type": (f"# N\n\n> {FOOTER}\n> up:: [[Home]]\n\n## Key\n\n- [[Old]]\n", ("line", "- [[Old]]", "after")),
    # It must be the one Hashi finds, and nobody sees a section in a comment.
    "footer twice": (f"> {FOOTER}\n\n- [[Old]]\n\n## B\n\n- [[New]]\n\n> {FOOTER}\n", ("heading", "B", "before")),
    "footer above in other letters": (f"> [!Compass] WAY\n\n- [[Old]]\n\n> {FOOTER}\n", ("line", f"> {FOOTER}", "after")),
    "footer also in code": (f"```\n> {FOOTER}\n```\n\n- [[Old]]\n\n> {FOOTER}\n", ("callout", FOOTER, "before")),
    "footer in open code": (f"## A\n\n- [[Old]]\n\n```\n> {FOOTER}\n", ("heading", "A", "before")),
    "footer in a comment": (f"## A\n\n- [[Old]]\n\n%%\n> {FOOTER}\n> [[Home]]\n%%\n", ("heading", "A", "before")),
    "footer in an open comment": (f"## A\n\n- [[Old]]\n\n%%\n> {FOOTER}\n> [[Home]]\n", ("heading", "A", "before")),
    # Marks that hide nothing below them.
    "mark in inline code": ("Use `%%` to comment.\n\n- [[Old]]\n", ("line", "- [[Old]]", "after")),
    "other marks in inline code": ("Use `<!--` to comment, `$$` to compute.\n\n- [[Old]]\n", ("line", "- [[Old]]", "after")),
    "marks in prose": ("100 %% sure, with $$ and <!-- too.\n\n- [[Old]]\n", ("line", "- [[Old]]", "after")),
    "arrow in prose": ("A --> B\n\n- [[Old]]\n", ("line", "- [[Old]]", "after")),
    "html comment above": ("<!-- a -->\n\n- [[Old]]\n", ("line", "- [[Old]]", "after")),
    "heading with a comment": ("## A %% fold %%\n\n- [[Old]]\n\n---\n", ("heading", "A %% fold %%", "before")),
    # Marks that hide all below them.
    "open html comment": ("## A\n\n- [[Old]]\n\n<!-- a\n\n- [[New]]\n", ("heading", "A", "before")),
    "open formula": ("## A\n\n- [[Old]]\n\n$$\nx = 1\n", ("heading", "A", "before")),
    "mark in prose, then an open comment": ("## A\n\nSure, 100 %%\n\n%%\n- [[Old]]\n", ("heading", "A", "before")),
    # Obsidian reads a heading right below an HTML line as part of the HTML.
    "html block at the end": ("## A\n\n<details>\n\n- [[Old]]\n\n</details>\n", ("heading", "A", "before")),
    "html line break at the end": ("## A\n\n- [[Old]]\n\n<br>\n", ("heading", "A", "before")),
    "html image at the end": ("## A\n\n- [[Old]]\n\n   <img src=\"a.png\">\n", ("heading", "A", "before")),
    "less-than at the end": ("## A\n\na < b\n", ("line", "a < b", "after")),
    # A callout for entries is no place for a section: the entries below it would be the section's.
    "entries below an editable callout": (f"# Nights\n\n> {KEY}\n\n- [[Old]]\n- [[Older]]\n\n> {FOOTER}\n", ("callout", FOOTER, "before")),
    "editable callout at the top": (f"> {WAY}\n> up:: [[Home]]\n\nText\n\n- [[Old]]\n", ("line", "- [[Old]]", "after")),
    "shipped template": (TEMPLATE, ("callout", "[!puzzle] Related Topics", "before")),
    # Nothing else is firm, and no text follows the callout.
    "callout with an empty last line": (f"# Nights\n\n> {WAY}\n> up:: [[Home]]\n\n> {KEY}\n> \n", ("callout", KEY, "after")),
    "rule below the last callout": (f"# Nights\n\n- [[Old]]\n\n> {KEY}\n> - [[Older]]\n\n---\n", ("callout", KEY, "after")),
}


@pytest.mark.parametrize("anchor,editable", [(SECTION, DEFAULT), (LINE, MIYO)], ids=["callout", "line"])
@pytest.mark.parametrize("moc,place", MOCS.values(), ids=MOCS)
def test_no_entry_changes_its_heading(build, monkeypatch, moc, place, anchor, editable):  # noqa: F811
    """Two notes: the first entry writes the section, the second one joins it. Which callouts are editable changes nothing."""
    monkeypatch.setitem(CFG, "callouts.editable", editable)
    result = build([note("S01", "Dreams", anchor=anchor), note("S02", "Naps", anchor=anchor)], moc=moc)
    found = entries(result)
    assert [(a["anchor"]["type"], a["anchor"]["value"], a["placement"]) for a in found] == [place] * 2
    before, after = homes(moc.replace("\r", "")), homes(applied(moc, found).replace("\r", ""))
    assert {line: after.get(line) for line in before} == before
    for title in ("Dreams", "Naps"):
        ((*_above, home),) = after[f"- [[{title}]]"]
        assert home == "Sleep"
    assert "moc-insertion resolution — heading=0 new_section=2 callout=0 line=0 unresolved=0" in result.stderr
    side = {"before": "before", "after": "after"}[place[2]]
    assert f"write `## Sleep` immediately {side} the {place[0]} `{place[1]}`" in result.md


@pytest.mark.parametrize("placement", ["after", "inside"])
def test_a_heading_from_the_document_keeps_its_entries(build, placement):  # noqa: F811
    moc = "# Nights\n\n## Key Concepts\n\n- [[Old]]\n\n## Other\n"
    anchor = {"type": "heading", "value": "Key Concepts", "placement": placement, "new_section": "Sleep"}
    result = build([note("S01", "Dreams", anchor=anchor)], moc=moc)
    (found,) = entries(result)
    assert (found["anchor"]["value"], found["placement"]) == ("Key Concepts", "before")
    after = homes(applied(moc, [found]))
    assert (after["- [[Old]]"], after["- [[Dreams]]"]) == ([["Nights", "Key Concepts"]], [["Nights", "Sleep"]])


@pytest.mark.parametrize("moc", ["# Nights\n\nText\n\n- a\n\nText\n", f"# Nights\n\n> {KEY}\n\n- [[Old]]\n\n---\n"],
                         ids=["last line twice", "entries below an editable callout"])
def test_without_a_safe_place_the_user_decides(build, monkeypatch, moc):  # noqa: F811
    """No heading and no firm last line: a guess could take entries over, also at the callout, so Hashi reports the entry."""
    monkeypatch.setitem(CFG, "callouts.editable", DEFAULT)
    result = build([note("S01", "Dreams")], moc=moc)
    (found,) = entries(result)
    assert found["anchor"]["value"] is None and "write `## Sleep` where it fits" in result.md


def test_an_entry_without_a_new_section_goes_where_it_went(build):  # noqa: F811
    plain = {"type": "callout", "value": None, "placement": "after", "new_section": None}
    result = build([note("S01", "Dreams", anchor=plain), note("S02", "Naps")], moc=MOCS["headings only"][0])
    assert [(a["anchor"]["type"], a["anchor"]["value"], a["placement"]) for a in entries(result)] == [
        ("heading", "Key Concepts", "after"), ("line", "- [[Old]]", "after")]


@pytest.mark.parametrize("moc", ["entries below an editable callout", "editable callout at the top", "shipped template"])
@pytest.mark.parametrize("position", [0, 2], ids=["entry first", "entry last"])
def test_an_entry_beside_a_new_section_goes_to_its_callout(build, monkeypatch, moc, position):  # noqa: F811
    monkeypatch.setitem(CFG, "callouts.editable", DEFAULT)
    moc, place = MOCS[moc]
    notes = [note("S01", "Dreams"), note("S02", "Naps")]
    notes.insert(position, note("S03", "Walks", anchor=None))
    (alone,), found = entries(build([note("S03", "Walks", anchor=None)], moc=moc)), entries(build(notes, moc=moc))
    entry = found.pop(position)
    assert (entry["anchor"], entry["placement"]) == (alone["anchor"], alone["placement"])
    assert entry["anchor"]["value"] in (KEY, WAY) and entry["placement"] == "after"
    assert [(a["anchor"]["type"], a["anchor"]["value"], a["placement"]) for a in found] == [place] * 2
    found.insert(position, entry)
    after = homes(applied(moc, found))
    assert after["- [[Walks]]"] == homes(applied(moc, [alone]))["- [[Walks]]"]
    assert after["- [[Dreams]]"] == after["- [[Naps]]"] and after["- [[Naps]]"][0][-1] == "Sleep"


ANCHORS = {"s": (None, "before"), "e": (None, "after"), "i": (KEY, "inside")}


def resolved(moc, editable, kinds):
    """One set for ``moc``, as the resolver leaves it. "s" is an entry for the section `Sleep`, "e" one without; "i" goes into
    the callout Key Concepts, as Pass 1 may say."""
    actions = [{"id": f"I0{number}", "action": "link_to_moc", "target_moc": "N", "target_moc_path": "N.md",
                "anchor": {"type": "callout", "value": ANCHORS[kind][0]}, "placement": ANCHORS[kind][1],
                "line_to_add": f"- [[{kind}{number}]]", **({"new_section": "Sleep"} if kind == "s" else {})}
               for number, kind in enumerate(kinds, 1)]
    resolve_section_names(actions, SimpleNamespace(read_note=lambda _path: {"content": moc}), editable)
    return actions


# Where the entries of the set go is where a section would take them in: at the footer, or at the end of the note.
BESIDE = {
    "their callout is the footer": (f"## A\n\n- [[Old]]\n\n> {FOOTER}\n", MIYO, "e", ("heading", "A", "before")),
    "their callout is one of two footers": (f"## A\n\n> [!video] Do\n\n> {FOOTER}\n", MIYO, "e", ("callout", FOOTER, "before")),
    "their callout ends the note": (f"## A\n\n> {KEY}\n> - [[Old]]\n", DEFAULT, "e", ("heading", "A", "before")),
    "their callout also stands in code": (f"```\n> {KEY}\n```\n\n## A\n\n> {KEY}\n> - [[Old]]\n", DEFAULT, "e", ("heading", "A", "before")),
    "they go into the last callout": (f"# N\n\n> {KEY}\n> - [[Old]]\n", DEFAULT, "i", ("callout", KEY, "after")),
    "one goes into the last callout, one below it": (f"# N\n\n> {KEY}\n> - [[Old]]\n", DEFAULT, "ei", None),
    "they go before the footer": (f"# N\n\nText\n\n> {FOOTER}\n> [[Home]]\n", DEFAULT, "e", ("line", "> [[Home]]", "after")),
    "they go to the end of the note": ("# N\n\nText\n", DEFAULT, "e", None),
    "they go below a heading": ("# N\n\n## A\n\n- [[Old]]\n", DEFAULT, "e", ("line", "- [[Old]]", "after")),
    "they go below the heading that ends the note": ("# N\n\nAbout naps\n\n## A\n", DEFAULT, "e", ("line", "About naps", "after")),
}


@pytest.mark.parametrize("order", ["{}ss", "s{}s", "ss{}"])
@pytest.mark.parametrize("moc,editable,kinds,place", BESIDE.values(), ids=BESIDE)
def test_a_new_section_takes_no_entry_of_its_own_set(moc, editable, kinds, place, order):
    found = resolved(moc, editable, order.format(kinds))
    beside = [a for a in found if "new_section" not in a]
    assert [(a["anchor"], a["placement"]) for a in beside] == [(a["anchor"], a["placement"]) for a in resolved(moc, editable, kinds)]
    places = {(a["anchor"]["type"], a["anchor"]["value"], a["placement"]) for a in found if "new_section" in a}
    if place is None:
        assert {value for _type, value, _placement in places} == {None}
        return
    assert places == {place}
    after, alone = applied(moc, found), applied(moc, beside)
    for line in (a["line_to_add"] for a in beside):
        assert homes(after).get(line) == homes(alone).get(line)
        assert (f"> - [[Old]]\n> {line}\n" in after) == (f"> - [[Old]]\n> {line}\n" in alone)      # the callout stays in one piece


def test_a_place_brings_its_own_placement():
    """`inside` can come from any other builder, and Hashi refuses it for a section."""
    action = {"id": "I1", "action": "link_to_moc", "target_moc": "N", "target_moc_path": "N.md", "placement": "inside",
              "anchor": {"type": "callout", "value": None}, "new_section": "Sleep"}
    client = SimpleNamespace(read_note=lambda _path: {"content": f"> {KEY}\n"})
    assert resolve_section_names([action], client, DEFAULT) == 1
    assert (action["anchor"], action["placement"]) == ({"type": "line", "value": f"> {KEY}"}, "after")


def test_the_lowest_heading_is_the_last_choice():
    assert section_place("# N\n\n### A\n\n### B\n\n---\n", set()) == {
        "type": "heading", "value": "B", "placement": "before"}


@pytest.mark.parametrize("kind,placement,expected", [
    ("heading", "after", "before"), ("heading", "inside", "before"), ("heading", "before", "before"),
    ("callout", "inside", "before"), ("callout", "after", "after"), ("line", "inside", "after"), ("line", "after", "after")])
def test_the_one_rule(kind, placement, expected):
    assert placement_for(kind, placement) == expected


@pytest.mark.parametrize("line", ["{{body}}", "<% tp.date.now() %>", "$$x$$", "- ", "* * *"])
def test_a_line_that_is_no_firm_text_is_no_place(line):
    assert section_place(f"## A\n\n- x\n\n{line}\n", set())["type"] == "heading"


@pytest.mark.parametrize("end,is_footer", [
    ("F\n> x", True), ("F\n---", True), ("F\n\n* * *", True), ("F\n\n> [!multi-column]\n>\n> x", True),
    ("F\nx", False), ("F\n\n> x", False), ("F\n\n> [![x](a.png)](b)", False), ("F\n\n- ", False), ("F\n\n## B", False),
    ("F\n\n%%\nx\n%%", False), ("F\n\n```\nx\n```", False), ("> x\nF", False), ("> [!note] x", False)])
def test_which_callout_is_the_footer(end, is_footer):
    """``end`` is the end of the note, F the callout."""
    place = section_place(f"## A\n\n- x\n\n{end}\n".replace("F", f"> {FOOTER}"), {"compass"})
    assert (place["type"] == "callout") is is_footer


def test_a_note_can_be_nothing_but_a_footer():
    assert section_place(f"> {FOOTER}\n> x\n", {"compass"}) == {"type": "callout", "value": FOOTER, "placement": "before"}


# Whether Obsidian 1.15.0 hides an entry below such lines, measured with its own parser.
HIDES = {
    "%%": True, "%% x": True, "  %% x": True, "x %%\n\n%%": True, "%%\nx\n%%\n\n%%": True, "<!-- x": True, "$$": True,
    "$$ x": True, "$$\nx $$ y": True, "$$\nx\n\n$$y$$": True,
    "%% x %%": False, "%%\nx %%": False, "%% 5 % x": False, "    %% x": False, "> %% x": False, "```\n%%\n```": False,
    "x\n<!-- y\nz --> x": False, "$$x$$": False, "$$\nx $$": False, "$$ 5$ x": False,
}


@pytest.mark.parametrize("above,hides", HIDES.items())
def test_a_mark_hides_what_it_hides_in_obsidian(above, hides):
    """A last entry that nobody sees is no place for a section."""
    place = section_place(f"## A\n\n{above}\n\n- [[Old]]\n", set())
    assert place["type"] == ("heading" if hides else "line")
