#!/usr/bin/env python3
# version: 0.2.3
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
from lib.kado_client import KadoError  # noqa: E402
from lib.moc_entry_place import section_place  # noqa: E402
from lib.new_section_place import placement_for  # noqa: E402
from lib.render_moc_actions import _build_link_to_moc_actions  # noqa: E402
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
            block = [line.rstrip() for line in anchor["value"].split("\n")]
            matches = {"line": lambda i: anchor["value"] in lines[i],
                       "block": lambda i: [line.rstrip() for line in lines[i:i + len(block)]] == block,
                       "heading": lambda i: any(h[0] == i and h[2] == anchor["value"] for h in found),
                       "callout": lambda i: not masked[i] and lines[i].rstrip().lower() == f"> {anchor['value']}".lower()
                       }[anchor["type"]]
            index = next(i for i in range(len(lines)) if matches(i))
            if action["placement"] != "before":
                index += len(block) if anchor["type"] == "block" else 1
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
    "marks in prose": ("Sure, with $$ and <!-- too.\n\n- [[Old]]\n", ("line", "- [[Old]]", "after")),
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
    "shipped template": (TEMPLATE, ("callout", "[!video] Action Items", "before")),
    # No heading but the title, and no firm last line: the last lines name the end of the note together.
    "callout with an empty last line": (f"# Nights\n\n> {WAY}\n> up:: [[Home]]\n\n> {KEY}\n> \n", ("block", f"> {KEY}\n>", "after")),
    "rule below the last callout": (f"# Nights\n\n- [[Old]]\n\n> {KEY}\n> - [[Older]]\n\n---\n", ("block", "> - [[Older]]\n\n---", "after")),
    "last line twice, no heading": ("# Nights\n\nText\n\n- a\n\nText\n", ("block", "- a\n\nText", "after")),
    "windows line ends, last line twice": ("Text\r\n\r\n- [[Old]]\r\n\r\nText\r\n", ("block", "- [[Old]]\n\nText", "after")),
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
    words = "line" if place[0] == "block" else f"{place[0]} `{place[1]}`"
    assert f"write `## Sleep` immediately {place[2]} the {words}" in result.md
    assert (" that ended the MOC before the steps in this file added anything to it, above anything earlier steps have already added there, then" in result.md) is (place[0] == "block")


@pytest.mark.parametrize("placement", ["after", "inside"])
def test_a_heading_from_the_document_keeps_its_entries(build, placement):  # noqa: F811
    moc = "# Nights\n\n## Key Concepts\n\n- [[Old]]\n\n## Other\n"
    anchor = {"type": "heading", "value": "Key Concepts", "placement": placement, "new_section": "Sleep"}
    result = build([note("S01", "Dreams", anchor=anchor)], moc=moc)
    (found,) = entries(result)
    assert (found["anchor"]["value"], found["placement"]) == ("Key Concepts", "before")
    after = homes(applied(moc, [found]))
    assert (after["- [[Old]]"], after["- [[Dreams]]"]) == ([["Nights", "Key Concepts"]], [["Nights", "Sleep"]])


@pytest.mark.parametrize("moc", [f"# Nights\n\n> {KEY}\n\n- [[Old]]\n\n%%\nnote\n", f"# Nights\n\n> {KEY}\n\n- [[Old]]\n\n<br>\n"],
                         ids=["open comment at the end", "html at the end"])
def test_without_a_safe_place_the_user_decides(build, monkeypatch, moc):  # noqa: F811
    """No heading, and nobody would see a section at the end. At the callout it would take the entry over, so Hashi reports it."""
    monkeypatch.setitem(CFG, "callouts.editable", DEFAULT)
    result = build([note("S01", "Dreams")], moc=moc)
    (found,) = entries(result)
    assert found["anchor"]["value"] is None and "write `## Sleep` where it fits" in result.md


def test_an_entry_without_a_new_section_goes_where_it_went(build):  # noqa: F811
    plain = {"type": "callout", "value": None, "placement": "after", "new_section": None}
    result = build([note("S01", "Dreams", anchor=plain), note("S02", "Naps")], moc=MOCS["headings only"][0])
    assert [(a["anchor"]["type"], a["anchor"]["value"], a["placement"]) for a in entries(result)] == [
        ("line", "- [[Old]]", "after"), ("heading", "Key Concepts", "after")]


@pytest.mark.parametrize("moc", ["entries below an editable callout", "editable callout at the top", "shipped template"])
@pytest.mark.parametrize("position", [0, 2], ids=["entry first", "entry last"])
def test_an_entry_beside_a_new_section_goes_to_its_callout(build, monkeypatch, moc, position):  # noqa: F811
    monkeypatch.setitem(CFG, "callouts.editable", DEFAULT)
    moc, place = MOCS[moc]
    notes = [note("S01", "Dreams"), note("S02", "Naps")]
    notes.insert(position, note("S03", "Walks", anchor=None))
    (alone,), found = entries(build([note("S03", "Walks", anchor=None)], moc=moc)), entries(build(notes, moc=moc))
    *sections, entry = found
    assert (entry["anchor"], entry["placement"]) == (alone["anchor"], alone["placement"])
    assert entry["anchor"]["value"] in (KEY, WAY) and entry["placement"] == "after"
    assert [(a["anchor"]["type"], a["anchor"]["value"], a["placement"]) for a in sections] == [place] * 2
    after = homes(applied(moc, found))
    assert after["- [[Walks]]"] == homes(applied(moc, [alone]))["- [[Walks]]"]
    assert after["- [[Dreams]]"] == after["- [[Naps]]"] and after["- [[Naps]]"][0][-1] == "Sleep"


@pytest.mark.parametrize("titles", [("Walks", "Dreams", "Naps"), ("Dreams", "Walks", "Naps"), ("Dreams", "Naps", "Walks")])
def test_a_section_is_written_before_an_entry_goes_to_the_same_place(build, titles):  # noqa: F811
    """Hashi runs the entries by id. `Walks` and the section both go below the last line."""
    result = build([note(f"S0{n}", title, anchor=None if title == "Walks" else SECTION) for n, title in enumerate(titles, 1)],
                   moc="# Nights\n\nText\n")
    found = entries(result)
    assert [a["source_note_title"] for a in found] == ["Dreams", "Naps", "Walks"]
    assert [int(a["id"][1:]) for a in found] == sorted(int(a["id"][1:]) for a in found)
    assert {(a["anchor"]["type"], a["anchor"]["value"], a["placement"]) for a in found} == {("line", "Text", "after")}
    after = homes(applied("# Nights\n\nText\n", found))
    assert (after["- [[Walks]]"], after["- [[Dreams]]"]) == ([["Nights"]], [["Nights", "Sleep"]])
    shown = [result.md.index(words) for words in ("### Section `Sleep`", *(f"- [[{t}]]`" for t in ("Dreams", "Naps", "Walks")))]
    assert shown == sorted(shown), "a user who works through the file from the top does the same"


ANCHORS = {"s": SECTION, "e": None, "i": {"type": "callout", "value": KEY, "placement": "inside"},
           "t": {"type": "heading", "value": "N", "placement": "after"}, "f": {"type": "callout", "value": FOOTER, "placement": "inside"}}


def resolved(moc, editable, kinds):
    """The entries for ``moc`` as the builder numbers them and the resolver places them. "s" is for the section `Sleep`, "e"
    has no word on its place; Pass 1 sends "i" into the callout Key Concepts, "f" into the footer and "t" below the title."""
    actions = _build_link_to_moc_actions(
        [{"id": f"S0{number}", "title": f"{kind}{number}", "parent_mocs": ["N"],
          "candidate_mocs": [{"path": "N.md", "anchor": ANCHORS[kind]}]} for number, kind in enumerate(kinds, 1)], [0])
    for action in actions:
        action["target_moc_path"] = "N.md"
    resolve_section_names(actions, SimpleNamespace(read_note=lambda _path: {"content": moc}), editable)
    return actions


# A section above the entries of its set would take them in. At the end of the note it is written before them.
BESIDE = {
    "their callout is the footer": (f"## A\n\n- [[Old]]\n\n> {FOOTER}\n", MIYO, "e", ("line", f"> {FOOTER}", "after")),
    "their callout is one of two footers": (f"## A\n\n> [!video] Do\n\n> {FOOTER}\n", MIYO, "e", ("callout", FOOTER, "before")),
    "they go into the footer": (f"# N\n\n- [[Old]]\n\n> {FOOTER}\n> [[Home]]\n", MIYO, "f", ("callout", FOOTER, "before")),
    "their callout ends the note": (f"## A\n\n> {KEY}\n> - [[Old]]\n", DEFAULT, "e", ("line", "> - [[Old]]", "after")),
    "their callout also stands in code": (f"```\n> {KEY}\n```\n\n## A\n\n> {KEY}\n> - [[Old]]\n", DEFAULT, "e", ("line", "> - [[Old]]", "after")),
    "their callout ends the note and is empty": (f"# N\n\n> {KEY}\n> \n", DEFAULT, "e", ("block", f"> {KEY}\n>", "after")),
    "they go into the last callout": (f"# N\n\n> {KEY}\n> - [[Old]]\n", DEFAULT, "i", ("line", "> - [[Old]]", "after")),
    "one goes into the last callout, one below it": (f"# N\n\n> {KEY}\n> - [[Old]]\n", DEFAULT, "ei", ("line", "> - [[Old]]", "after")),
    "they go before the footer": (f"# N\n\nText\n\n> {FOOTER}\n> [[Home]]\n", DEFAULT, "e", ("line", "> [[Home]]", "after")),
    "they go to the end of the note": ("# N\n\nText\n", DEFAULT, "e", ("line", "Text", "after")),
    "they go below the title, the only line": ("# N\n", DEFAULT, "t", ("block", "# N", "after")),
    "they go below a heading": ("# N\n\n## A\n\n- [[Old]]\n", DEFAULT, "e", ("line", "- [[Old]]", "after")),
    "they go below the heading that ends the note": ("# N\n\nAbout naps\n\n## A\n", DEFAULT, "e", ("line", "About naps", "after")),
}


@pytest.mark.parametrize("order", ["{}ss", "s{}s", "ss{}"])
@pytest.mark.parametrize("moc,editable,kinds,place", BESIDE.values(), ids=BESIDE)
def test_a_new_section_takes_no_entry_of_its_own_set(moc, editable, kinds, place, order):
    found = resolved(moc, editable, order.format(kinds))
    beside = [a for a in found if "new_section" not in a]
    assert [(a["anchor"], a["placement"]) for a in beside] == [(a["anchor"], a["placement"]) for a in resolved(moc, editable, kinds)]
    assert {(a["anchor"]["type"], a["anchor"]["value"], a["placement"]) for a in found if "new_section" in a} == {place}
    after, alone = applied(moc, found), applied(moc, beside)
    assert {line: homes(after).get(line) for line in homes(alone)} == homes(alone)
    for line in (a["line_to_add"] for a in beside):
        assert (f"> - [[Old]]\n> {line}\n" in after) == (f"> - [[Old]]\n> {line}\n" in alone)      # the callout stays in one piece


def test_a_place_brings_its_own_placement():
    """`inside` can come from any other builder, and Hashi refuses it for a section."""
    action = {"id": "I1", "action": "link_to_moc", "target_moc": "N", "target_moc_path": "N.md", "placement": "inside",
              "anchor": {"type": "callout", "value": None}, "new_section": "Sleep"}
    client = SimpleNamespace(read_note=lambda _path: {"content": f"> {KEY}\n"})
    assert resolve_section_names([action], client, DEFAULT) == 1
    assert (action["anchor"], action["placement"]) == ({"type": "line", "value": f"> {KEY}"}, "after")


def test_a_smaller_heading_is_no_place():
    """It would go under the section with all it holds, so only the end of the note is left, if a section can be seen there."""
    assert section_place("# N\n\n### A\n\n### B\n\n---\n", set()) == {"type": "block", "value": "### B\n\n---", "placement": "after"}
    assert section_place("# N\n\n### A\n\n### B\n\n<br>\n", set()) is None


@pytest.mark.parametrize("kind,placement,expected", [
    ("heading", "after", "before"), ("heading", "inside", "before"), ("heading", "before", "before"),
    ("callout", "inside", "before"), ("callout", "after", "after"), ("line", "inside", "after"), ("line", "after", "after")])
def test_the_one_rule(kind, placement, expected):
    assert placement_for(kind, placement) == expected


@pytest.mark.parametrize("line", ["{{body}}", "<% tp.date.now() %>", "$$x$$", "- ", "* * *", "**…**", "- x\n%%\ny\n%%"])
def test_a_line_that_is_no_firm_text_is_no_place(line):
    assert section_place(f"## A\n\n- x\n\n{line}\n", set())["type"] == "heading"


@pytest.mark.parametrize("end,block", [
    ("- a\nText\n- b\n- a", "- b\n- a"),                               # as many lines as Hashi needs to find them there first
    ("- a\n- a", "- a\n- a"), ("Text  \n- b\nText", "- b\nText"),      # spaces at the end of a line do not count
    ("Text\n- a\n\n- a", "- a\n\n- a"),                              # they begin with a text, not with a blank line
    ("- a and b\n- a", "- a"),                                         # a whole line, not a part of one
    ("- a\n-", "- a\n-"), ("- a\n\n* * *", "- a\n\n* * *"),            # one of them says something
    ("| a |\n|---|", "| a |\n|---|"), ("```x\nLIST\n```", "LIST\n```"), ("%%\na\n%%", "a\n%%"), ("$$\na\n$$", "a\n$$"),
    ("%% a %%", "%% a %%"), ("<!-- a -->", "<!-- a -->"), ("### B", "### B"), ("", "# N")])
def test_the_last_lines_name_the_end_of_the_note(end, block):
    assert section_place(f"# N\n\n{end}\n\n", set()) == {"type": "block", "value": block, "placement": "after"}


@pytest.mark.parametrize("line", ["{{body}}", "Changed <% tp.date.now() %>"])
def test_a_token_is_a_text_only_in_a_note_that_exists(line):
    moc = f"# N\n\n- [[Old]]\n\n{line}\n"
    assert section_place(moc, set()) == {"type": "block", "value": line, "placement": "after"}
    assert section_place(moc, set(), template=True) is None


def test_the_template_of_a_new_moc_is_read_as_one():
    class Kado:
        def read_note(self, path):
            if path == "N.md":
                raise KadoError("not found")
            return {"content": "# {{title}}\n\n{{body}}\n"}
    create = {"id": "I1", "action": "create_moc", "destination": "N.md", "template": "X/t_moc"}
    entry = {"id": "I2", "action": "link_to_moc", "target_moc": "N", "target_moc_path": "N.md", "placement": "before",
             "anchor": {"type": "callout", "value": None}, "new_section": "Sleep"}
    assert resolve_section_names([create, entry], Kado(), DEFAULT) == 0
    assert entry["anchor"]["value"] is None


@pytest.mark.parametrize("kind,named", [("multi-column", False), ("note|right", False), ("compass", True), ("way_2", True)])
def test_a_callout_is_named_only_when_hashi_finds_its_type(kind, named):
    place = section_place(f"## A\n\n- x\n\n> [!{kind}] F\n> y\n", {kind})
    assert (place["type"] == "callout") is named


@pytest.mark.parametrize("end,is_footer", [
    ("F\n> x", True), ("F\n---", True), ("F\n\n* * *", True), ("F\n\n> [!multi-column]\n>\n> x", True),
    ("F\nx", False), ("F\n\n> x", False), ("F\n\n> [![x](a.png)](b)", False), ("F\n\n- ", False), ("F\n\n### B", False),
    ("F\n\n## B", True), ("F\n\n# B\n> [!note] x\n\n---", True), ("F\n\n## B\nx", False), ("F\n\n## B\n\n- [[y]]", False),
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
    # A tag right below a text is no HTML, so the mark below it counts; a formula right below a list item is none.
    "x\n<br>\n%%": True, "x\n<br>\n$$": True, "x\n<br>\n```": True, "- x\n$$\n\n$$": True, "- x\n$$\ny\n$$\n\n$$": True,
    "<b>x\n%%": True, "<div>\n---\n%%": True, "<pre>\n\nx": True,
    "<pre>\n\nx\n</pre>": False, "x\n$$\ny\n$$": False, "x\n<br>\n\ny": False, "<div>\nx": False,
    "%% x %%": False, "%%\nx %%": False, "    %% x": False, "```\n%%\n```": False,
    "x\n<!-- y\nz --> x": False, "$$x$$": False, "$$\nx $$": False, "$$ 5$ x": False, "```x```\n\n```y```": False,
}


@pytest.mark.parametrize("above,hides", HIDES.items())
def test_a_mark_hides_what_it_hides_in_obsidian(above, hides):
    """A last entry that nobody sees is no place for a section."""
    place = section_place(f"## A\n\n{above}\n\n- [[Old]]\n", set())
    assert place["type"] == ("heading" if hides else "line")


@pytest.mark.parametrize("above", ["%% 5 % x", "> %% x", "100 %% sure, with $$ and <!-- too."])
def test_a_section_goes_nowhere_that_hashi_takes_for_a_comment(above):
    """Obsidian shows everything below these lines, measured as above. Hashi 0.37.1 takes the `%%` for the start of a
    comment that never ends, and refuses a section below it. So Tomo names a place above, or none."""
    end = f"{above}\n\n- [[Old]]\n"
    assert section_place(f"## A\n\n{end}", set()) == {"type": "heading", "value": "A", "placement": "before"}
    assert section_place(end, set()) is None


# Whether Obsidian 1.15.0 shows a heading right below such an end of a note, measured in the same way.
SHOWS = {
    "```\nx\n```": True, "````md\n```\nx\n```\n````": True, "~~~ a ~ b\nx\n~~~": True, "```\nx\n`````": True, "- x\n  ```\n  y\n  ```": True,
    "%%\nx\n%%": True, "%% x %%": True, "$$\nx\n$$": True, "$$x$$": True, "<!-- x -->": True, "<!-- x\ny\n-->": True,
    "<https://example.com>": True, "< 5 x": True, "x <br>": True, "<div>\n\nx": True, "> <div>\n> x": True, "x\n---": True,
    "```\nx": False, "````\n```\nx": False, "```\n~~~\nx": False, "~~~\n```\nx": False, "%%\nx": False, "$$\nx": False, "<!-- x": False,
    "<div>\n\u00a0\nx": False, "<br>": False, "<div": False, "<div>\nx": False, "<div>\nx\n</div>": False, "</details>": False, "<img src=\"a.png\">": False, "<div\nclass=\"x\">": False,
}


@pytest.mark.parametrize("end,shows", SHOWS.items())
def test_a_section_goes_to_the_end_only_where_obsidian_shows_it(end, shows):
    place = section_place(f"# N\n\n- [[Old]]\n\n{end}\n", set())
    assert (place is not None) is shows and (place is None or place["placement"] == "after")


def test_a_section_goes_nowhere_that_hashi_takes_for_code():
    """Obsidian shows a section below these marks. Hashi counts them as the start of a code block, and the next entry of
    the section would not find its heading."""
    assert section_place("# N\n\n- [[Old]]\n\n```x```\n", set()) is None


def test_the_properties_hide_nothing():
    assert section_place("---\nnote: |\n  <!-- x\n---\n\n- [[Old]]\n", set()) == {"type": "line", "value": "- [[Old]]", "placement": "after"}
