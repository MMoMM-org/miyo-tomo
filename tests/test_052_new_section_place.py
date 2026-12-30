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
from types import SimpleNamespace

import pytest

from test_052_certain_deletions_pass2 import pass2  # noqa: F401
from test_052_one_entry_per_note import FOOTER, SECTION, build, entries, note  # noqa: F401
from test_052_withdrawal_and_coverage import vault  # noqa: F401

from lib import hashi_anchor  # noqa: E402
from lib.new_section_place import placement_for, section_place  # noqa: E402
from lib.render_resolve import resolve_section_names  # noqa: E402

LINE = {**SECTION, "type": "line", "placement": "after"}
ENTRY = re.compile(r"\s*(?:[-*+]|\d+[.)])\s")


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
            if action["placement"] == "after":
                index += 1
                while anchor["type"] == "callout" and lines[index].startswith(">"):
                    index += 1
            new = [action["line_to_add"]]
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
}


@pytest.mark.parametrize("anchor", [SECTION, LINE], ids=["callout", "line"])
@pytest.mark.parametrize("moc,place", MOCS.values(), ids=MOCS)
def test_no_entry_changes_its_heading(build, moc, place, anchor):  # noqa: F811
    """Two notes: the first entry writes the section, the second one joins it."""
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


def test_without_a_safe_place_the_user_decides(build):  # noqa: F811
    """No heading, and the last line stands twice: a guess could part the text, so Hashi reports the entry."""
    result = build([note("S01", "Dreams")], moc="# Nights\n\nText\n\n- a\n\nText\n")
    (found,) = entries(result)
    assert found["anchor"]["value"] is None and "write `## Sleep` where it fits" in result.md


def test_an_entry_without_a_new_section_goes_where_it_went(build):  # noqa: F811
    plain = {"type": "callout", "value": None, "placement": "after", "new_section": None}
    result = build([note("S01", "Dreams", anchor=plain), note("S02", "Naps")], moc=MOCS["headings only"][0])
    assert [(a["anchor"]["type"], a["anchor"]["value"], a["placement"]) for a in entries(result)] == [
        ("heading", "Key Concepts", "after"), ("line", "- [[Old]]", "after")]


def test_the_rule_holds_for_what_the_resolver_leaves_in_place():
    """An editable callout brings no placement of its own; `inside` can come from any other builder."""
    client = SimpleNamespace(read_note=lambda _path: {"content": "> [!blocks] Key Concepts\n"})
    action = {"id": "I1", "action": "link_to_moc", "target_moc": "N", "target_moc_path": "N.md", "placement": "inside",
              "anchor": {"type": "callout", "value": None}, "new_section": "Sleep"}
    assert resolve_section_names([action], client, ["blocks"]) == 1
    assert (action["anchor"]["value"], action["placement"]) == ("[!blocks] Key Concepts", "before")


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
