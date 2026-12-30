#!/usr/bin/env python3
# version: 0.1.0
"""test_052_new_section_realistic.py — an ordinary MOC has a place for a new section (052 T3.5).

SDD ADR-4, consumer contract 5. Without a place Hashi cannot write the user's entry, so each MOC of this table names the
place it gets: with a section alone, and with an entry beside it that has none, before or after it in the document. The
sets come from the real `instruction-render.py` and pass both schemas, the dry-run and `instructions-diff.py`; `applied`
does with the MOC what Hashi does.

All data is synthetic; every file goes to tmp_path.
"""
from __future__ import annotations

import pytest

from test_052_certain_deletions_pass2 import CFG, pass2  # noqa: F401
from test_052_new_section_place import DEFAULT, MIYO, applied, homes, resolved
from test_052_one_entry_per_note import SECTION, build, entries, note  # noqa: F401
from test_052_withdrawal_and_coverage import vault  # noqa: F401

from lib.new_section_place import section_place  # noqa: E402
from lib.render_resolve import FOOTER_CALLOUTS  # noqa: E402

PROPERTIES = "---\ntags:\n  - type/others/moc\n---\n\n"
HEAD = f"{PROPERTIES}> [!connect] Your way around\n> up:: [[Home]]\n> related:: [[Rest]]\n\n# [[Nights]]\n\n---\n> [!anchor] Overview\n\n"
FOOT = ("> [!video] Action Items\n\n> [!calendar]- Recent Updates\n\n## Related\n> [!connect] Categories\n\n"
        "> [!puzzle] Related Topics\n\n> [!compass] Something you should look at perhaps..\n")
DATAVIEW = "```dataview\nLIST FROM [[Nights]]\nSORT file.name\n```\n"
QUERY_END = ("block", "SORT file.name\n```", "after")
SETTINGS = '%% kanban:settings\n```\n{"kanban-plugin":"board"}\n```\n%%\n'

MOCS = {
    "from the shipped template": (f"{HEAD}- [[E1]]\n\n> [!blocks] Key Concepts\n- [[E2]]\n\n{FOOT}", ("callout", "[!puzzle] Related Topics", "before")),
    "footer without a heading": (f"{HEAD}> [!blocks] Key Concepts\n- [[E1]]\n\n> [!video] Action Items\n\n> [!calendar]- Recent Updates\n",
                                 ("callout", "[!video] Action Items", "before")),
    "a list below the footer": (f"{HEAD}> [!blocks] Key Concepts\n\n{FOOT}- [[E9]]\n", ("line", "- [[E9]]", "after")),
    "headings and lists": ("# Nights\n\n## Key Concepts\n- [[E1]]\n- [[E2]]\n\n## Notes\n- [[E3]]\n", ("line", "- [[E3]]", "after")),
    "blank lines at the end": ("# Nights\n\n## Key\n- [[E1]]\n\n\n\n\n", ("line", "- [[E1]]", "after")),
    "heading and table": ("# Nights\n\n## Index\n\n| Note | Why |\n|---|---|\n| [[E1]] | x |\n", ("line", "| [[E1]] | x |", "after")),
    "title and table": ("# Nights\n\n| Note | Why |\n|---|---|\n| [[E1]] | x |\n| [[E2]] | y |\n", ("line", "| [[E2]] | y |", "after")),
    "title and list": ("# Nights\n\n- [[E1]]\n- [[E2]]\n", ("line", "- [[E2]]", "after")),
    "only a list": ("- [[E1]]\n- [[E2]]\n- [[E3]]\n", ("line", "- [[E3]]", "after")),
    "picture at the end": ("# Nights\n\n- [[E1]]\n\n![[map.png]]\n\nsee ![[map.png]]\n", ("line", "see ![[map.png]]", "after")),
    "web address at the end": ("# Nights\n\n- [[E1]]\n\n<https://example.com>\n", ("line", "<https://example.com>", "after")),
    "callouts with lists below": ("# Nights\n\n> [!blocks] Key Concepts\n- [[E1]]\n- [[E2]]\n", ("line", "- [[E2]]", "after")),
    "callouts with lists inside": ("# Nights\n\n> [!blocks] Key Concepts\n> - [[E1]]\n\n> [!note] Sources\n> - [[E2]]\n", ("line", "> - [[E2]]", "after")),
    "columns": ("# Nights\n\n> [!multi-column]\n>\n>> [!blank]\n>> - [[E1]]\n", ("line", ">> - [[E1]]", "after")),
    "columns at the end": ("> [!blocks] Key Concepts\n> - [[E1]]\n\n> [!multi-column]\n>\n>> [!blank]\n>> - [[E2]]\n", ("line", ">> - [[E2]]", "after")),
    # The last line is not firm, and a heading is.
    "headings and a query": (f"# Nights\n\n## Key Concepts\n- [[E1]]\n\n## All notes\n{DATAVIEW}", ("heading", "All notes", "before")),
    "a query below the only heading": (f"## Notes\n{DATAVIEW}", ("heading", "Notes", "before")),
    "one entry in two sections": ("# Nights\n\n## Today\n- [[E1]]\n\n## Later\n- [[E1]]\n", ("heading", "Later", "before")),
    # Kanban reads its settings from the end of the file only.
    "kanban board": (f"---\nkanban-plugin: board\n---\n\n## Todo\n\n- [ ] [[E1]]\n\n## Done\n\n**Complete**\n- [x] [[E2]]\n\n\n{SETTINGS}", ("heading", "Done", "before")),
    # No heading but the title.
    "title only": ("# Nights\n", ("block", "# Nights", "after")),
    "properties and title": (f"{PROPERTIES}# Nights\n", ("block", "# Nights", "after")),
    "properties only": (PROPERTIES, ("block", "  - type/others/moc\n---", "after")),
    "title, text and a query": (f"{PROPERTIES}# Nights\n\nAll about nights.\n\n{DATAVIEW}", QUERY_END),
    "only a query": (DATAVIEW, QUERY_END),
    "small headings and a query": (f"# Nights\n\n### A\n- [[E1]]\n\n### B\n{DATAVIEW}", QUERY_END),
    "callout and a query": (f"# Nights\n\n> [!blocks] Key Concepts\n- [[E1]]\n\n{DATAVIEW}", QUERY_END),
    "callout and a comment": ("# Nights\n\n> [!blocks] Key Concepts\n- [[E1]]\n\n%%\nnote\n%%\n", ("block", "note\n%%", "after")),
    "list and hidden settings": ("# Nights\n\n- [[E1]]\n- [[E2]]\n\n%%\nsettings: hidden\n%%\n", ("block", "settings: hidden\n%%", "after")),
    "new MOC with an empty callout": ("# Nights\n\n> [!blocks] Key Concepts\n> \n", ("block", "> [!blocks] Key Concepts\n>", "after")),
    "last line twice": ("- [[E1]]\nsee also\n- [[E2]]\n- [[E1]]\n", ("block", "- [[E2]]\n- [[E1]]", "after")),
    "empty item at the end": ("# Nights\n\n- [[E1]]\n- \n", ("block", "- [[E1]]\n-", "after")),
    "rule at the end": ("# Nights\n\n- [[E1]]\n\n---\n", ("block", "- [[E1]]\n\n---", "after")),
    "templater code at the end": ("# Nights\n\n- [[E1]]\n\n`<% tp.date.now() %>`\n", ("block", "`<% tp.date.now() %>`", "after")),
    # Nothing Hashi could find, or a heading that nobody would see.
    "empty": ("", None),
    "html at the end": ("# Nights\n\n- [[E1]]\n\n<br>\n", None),
}


def place_of(action):
    value = action["anchor"]["value"]
    return value and (action["anchor"]["type"], value, action["placement"])


@pytest.mark.parametrize("moc,place", MOCS.values(), ids=MOCS)
def test_a_section_alone(moc, place):
    found = section_place(moc, FOOTER_CALLOUTS)
    assert (found and (found["type"], found["value"], found["placement"])) == place


@pytest.mark.parametrize("order,editable", [(1, DEFAULT), (-1, MIYO)], ids=["section first", "entry first"])
@pytest.mark.parametrize("moc,place", MOCS.values(), ids=MOCS)
def test_a_section_and_an_entry_without_one(build, monkeypatch, moc, place, order, editable):  # noqa: F811
    monkeypatch.setitem(CFG, "callouts.editable", editable)
    notes = [("Dreams", SECTION), ("Walks", None)][::order]
    result = build([note(f"S0{n}", title, anchor=anchor) for n, (title, anchor) in enumerate(notes, 1)], moc=moc)
    section, entry = entries(result)
    (alone,) = resolved(moc, editable, "e")
    assert (entry["anchor"], entry["placement"]) == (alone["anchor"], alone["placement"])
    assert (section["source_note_title"], place_of(section)) == ("Dreams", place)
    if place is None:
        assert "write `## Sleep` where it fits" in result.md
        return
    placed = [entry] if place_of(entry) else []          # in some of these MOCs Hashi reports the other entry
    before, after = homes(applied(moc, placed)), homes(applied(moc, [section, *placed]))
    assert {line: after.get(line) for line in before} == before
    ((*_above, home),) = after["- [[Dreams]]"]
    assert home == "Sleep"
