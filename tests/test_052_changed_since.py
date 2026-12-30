#!/usr/bin/env python3
# version: 0.1.0
"""test_052_changed_since.py — a user who works by hand stops where Hashi refuses (052 T4.5).

PRD F1-AC1, F2-AC6. An action that carries what Tomo read is refused when the note reads otherwise by now. The readable
file says so for every such kind, and only for an action that carries it. Trackers: `test_052_tracker_by_hand.py`.

All data is synthetic.
"""
from __future__ import annotations

import re

import pytest

from test_052_tracker_by_hand import spans

from lib.render_md import _render_action_md  # noqa: E402

FOUND = "- **Find the line:** the first one that begins with `up::`. A `>` or a list mark before it does not count, and stays."
NO_LINE = "- **If the note has no such line**, change nothing."
HASH = "0" * 64
EDITED = "since Tomo read it?** Then"


def md(kind, **fields):
    return _render_action_md({"id": "I01", "action": kind, **fields}, {})


def relationship_by_hand(text, note):
    """``note`` after a user did what the block says about its marker line."""
    steps, lines = text.split("\n"), note.split("\n")
    assert FOUND in steps and NO_LINE in steps
    (new,) = spans(next(s for s in steps if s.startswith("- **Replace marker line with:** ")))
    stop = [re.fullmatch(r"- \*\*If it does not read\*\* (`.*`), change nothing: it was changed after Tomo read the note\.", s) for s in steps]
    old = [spans(found.group(1))[0] for found in stop if found]
    for at, line in enumerate(lines):
        before, rest = re.fullmatch(r"((?:>\s*)?(?:(?:[-*+]|\d+\.)\s+)?)(.*)", line).groups()
        if rest.startswith("up::"):
            if not old or rest.rstrip() == old[0]:
                lines[at] = before + new
            break
    return "\n".join(lines)


@pytest.mark.parametrize("now,written", [
    ("a\nup:: [[Old]]\n", "a\nup:: [[New]]\n"), ("> - up:: [[Old]]  \n", "> - up:: [[New]]\n"), ("1. up:: [[Old]]\n", "1. up:: [[New]]\n"),
    ("up:: [[Old]], [[Mine]]\n", None), ("up::\n", None), ("up:: [[Mine]]\nup:: [[Old]]\n", None), ("text\n", None)])
def test_a_relationship_line_that_reads_otherwise_stays(now, written):
    text = md("add_relationship", target_moc_path="A.md", marker="up::", line="up:: [[New]]", expected_line="up:: [[Old]]")
    assert relationship_by_hand(text, now) == (written or now)


def test_an_empty_relationship_line_is_named_too():
    text = md("add_relationship", target_moc_path="A.md", marker="up::", line="up:: [[New]]", expected_line="up::")
    assert "- **If it does not read** `up::`, change nothing" in text


def test_the_user_reads_it_before_the_change():
    text = md("add_relationship", target_moc_path="A.md", marker="up::", line="up:: [[New]]", expected_line="up:: [[Old]]")
    assert text.index("Find the line") < text.index("If it does not read") < text.index("Replace marker line with")


SECTION = {"target_path": "A.md", "anchor": {"type": "heading", "value": "H"}, "content": "x"}
BLOCK = {"target_path": "A.md", "start_marker": "%% a %%", "end_marker": "%% b %%", "content": "x"}
ASKED = [
    ("replace_section", SECTION, "expected_section_sha256", f"- **Have you edited this section {EDITED} change nothing: your edits would be lost.", "- **Replace it with this block:**"),
    ("replace_between_markers", BLOCK, "expected_block_sha256", f"- **Have you edited the lines between the markers {EDITED} change nothing: your edits would be lost.".replace("read it", "read them"),
     "- **Put these lines between them:**"),
    ("replace_between_markers", {**BLOCK, "content": ""}, "expected_block_sha256", "- **Have you edited the lines between the markers since Tomo read them?** Then change nothing", "- **Put these lines between them:**"),
    ("delete_source", {"source_path": "100 Inbox/A.md", "reason": "r"}, "expected_body_sha256", f"- **Have you edited the text of this note {EDITED} keep the note: your edits would be lost.", "- **Action:** Delete"),
]


@pytest.mark.parametrize("kind,fields,name,words,change", ASKED, ids=["section", "block", "empty block", "delete"])
def test_a_fingerprint_is_a_question_to_the_user(kind, fields, name, words, change):
    text = md(kind, **fields, **{name: HASH})
    assert text.count(f"\n{words}") == 1 and text.index(words) < text.index(change)
    assert HASH not in text
    without = md(kind, **fields)
    assert "Have you edited" not in without
    assert [line for line in text.split("\n") if not line.startswith("- **Have you edited")] == without.split("\n")


def test_a_second_marker_line_is_never_added():
    text = md("insert_under_marker", **SECTION, expected_absent_marker="up::")
    words = ("- **If the note has a line that begins with `up::` by now**, change nothing. A `>` or a list mark before it does not count.")
    assert text.count(f"\n{words}\n") == 1 and text.index(words) < text.index("- **Insert this block:**")
    assert "by now" not in md("insert_under_marker", **SECTION)


@pytest.mark.parametrize("fields,guard", [
    ({"expected": ["[[Old]]"]}, '- **Guard:** current value must equal `["[[Old]]"]` — otherwise change nothing'),
    ({"expected_absent": True}, "- **Guard:** property must currently be absent — otherwise change nothing")])
def test_a_property_that_reads_otherwise_stays(fields, guard):
    assert guard in md("edit_frontmatter", path="A.md", property="up", operation="set", value="x", **fields).split("\n")
