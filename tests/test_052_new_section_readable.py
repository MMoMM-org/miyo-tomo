#!/usr/bin/env python3
# version: 0.1.2
"""test_052_new_section_readable.py — a new section is described once in instructions.md (052 T3.5).

PRD F5-AC4; SDD ADR-4. Each entry keeps its `### <id>` heading and its checkbox, because Hashi's
`peerCheckboxSync.ts` finds the checkbox between that heading and the next one.

All data is synthetic; every file goes to tmp_path.
"""
from __future__ import annotations

import re

import pytest

from test_052_certain_deletions_pass2 import pass2  # noqa: F401
from test_052_one_entry_per_note import FOOTER, MOC, SECTION, build, entries, note  # noqa: F401
from test_052_withdrawal_and_coverage import vault  # noqa: F401

from lib.render_new_sections import with_section_headings  # noqa: E402


def tick(md, action_id):
    """What Hashi's peerCheckboxSync.ts does: the index of the checkbox under `### <id>`, or None."""
    lines, inside = md.split("\n"), False
    for index, line in enumerate(lines):
        if not inside:
            inside = re.match(rf"### {action_id}(\s|$)", line) is not None
        elif line.startswith("###"):
            return None
        elif line.strip() in ("- [ ] Applied", "- [x] Applied"):
            return index
    return None


def test_the_readable_file_shows_one_heading_with_its_entries(build):  # noqa: F811
    items = [note("S01", "Dreams"), note("S02", "Naps"), note("S03", "Walks", anchor=None),
             note("S04", "Yawns", anchor={**SECTION, "new_section": "sleep"})]
    result = build(items, moc=f"# Nights\n\n## Key\n\n> {FOOTER}\n")
    lines = result.md.split("\n")
    heads = [line for line in lines if line.startswith("### ")]
    group = "### Section `Sleep` in [[Nights]]"
    assert heads.count(group) == 1 and lines.count("## Sleep") == 0
    start = heads.index(group)
    dreams, naps, walks, yawns = [next(a["id"] for a in entries(result) if a["source_note_title"] == title)
                                  for title in ("Dreams", "Naps", "Walks", "Yawns")]
    assert [h.split(" ")[1] for h in heads[start + 1:start + 5]] == [dreams, naps, yawns, walks]
    intro = result.md[result.md.index(group):result.md.index(f"### {dreams} ")]
    assert "- [ ]" not in intro
    for words in ("`## Sleep`", f"`{MOC}`", f"`{FOOTER}`", "before", "after the last list item"):
        assert words in intro, words
    for action in result.doc["actions"]:
        assert tick(result.md, action["id"]) is not None, action["id"]
    assert len({tick(result.md, a["id"]) for a in result.doc["actions"]}) == len(result.doc["actions"])
    for title in ("Dreams", "Naps", "Yawns"):
        assert lines.count(f"- **Add this line:** `- [[{title}]]`") == 1


def test_sections_of_two_mocs_and_two_names_stay_apart():
    def link(id_, moc, section):
        return {"id": id_, "action": "link_to_moc", "target_moc": moc, "target_moc_path": f"Atlas/{moc}.md",
                "anchor": {"type": "callout", "value": None}, "placement": "before", "new_section": section}
    parts = with_section_headings([link("I1", "A", "Sleep"), link("I2", "B", "Sleep"), link("I3", "A", "Food"),
                                   {"id": "I4", "action": "add_relationship"}, link("I5", "A", "SLEEP ##")])
    assert [p["id"] if isinstance(p, dict) else p.split("\n")[0] for p in parts] == [
        "### Section `Sleep` in [[A]]", "I1", "I5", "### Section `Sleep` in [[B]]", "I2",
        "### Section `Food` in [[A]]", "I3", "I4"]


@pytest.mark.parametrize("anchor,placement,words", [
    ({"type": "callout", "value": FOOTER}, "before", f"`## Sleep` immediately before the callout `{FOOTER}`, then a blank line"),
    ({"type": "line", "value": "Last line."}, "after", "immediately after the line `Last line.`, above anything earlier steps have already added there, then a blank line"),
    ({"type": "block", "value": "# A"}, "after", "`## Sleep` immediately after the line `# A` that ended the MOC before the steps in this file added anything to it, above anything earlier steps have already added there, then a blank line"),
    ({"type": "block", "value": "- a\n\n- b"}, "after", "immediately after the lines `- a` to `- b` that ended the MOC before the steps in this file added anything to it, above"),
    ({"type": "block", "value": "LIST\n```"}, "after", "immediately after the lines `LIST` to ```` ``` ```` that ended the MOC before the steps in this file added anything to it, above"),
    ({"type": "block", "value": "- a\n- a"}, "after", "immediately after the lines `- a` to `- a` that ended the MOC before the steps in this file added anything to it, above"),
    ({"type": "callout", "value": None}, "before", "where it fits")])
def test_the_readable_file_says_where_a_new_heading_goes(anchor, placement, words):
    intro = with_section_headings([{"id": "I1", "action": "link_to_moc", "target_moc": "A", "target_moc_path": None,
                                    "anchor": anchor, "placement": placement, "new_section": "Sleep"}])[0]
    assert words in intro
