#!/usr/bin/env python3
# version: 0.2.0
"""test_052_hashi_link.py — Tomo applies a link_to_moc action to a text as Hashi does (052 T3.5).

SDD ADR-4, consumer contract 5. The places of MOC entries are checked on what `hashi_link.apply` makes of the MOC, so
it must do what Hashi's `linkToMoc.ts` does. The expected texts in both fixtures come from that code, run on each case
(bd029b2; for hidden headings 06f29c0). `link-to-moc-hidden-heading.json` is Hashi's own file, copied byte for byte.

All data is synthetic.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tomo" / "scripts"))

from lib import hashi_hidden_text, hashi_link  # noqa: E402

FIXTURES = Path(__file__).parent / "fixtures/052-guard-vectors"
VECTORS = json.loads((FIXTURES / "link-to-moc-applied.json").read_text(encoding="utf-8"))
HIDDEN = json.loads((FIXTURES / "link-to-moc-hidden-heading.json").read_text(encoding="utf-8"))["cases"]
CASES = {case["name"]: case for case in VECTORS["cases"]}


def test_the_fixture_names_every_case_once_and_covers_every_outcome():
    assert len(CASES) == len(VECTORS["cases"]) >= 55 and VECTORS["about"]
    assert {kind for case in CASES.values() for kind in case["expected"]["kinds"]} == {"applied", "skipped-already", "failed"}
    assert {a["anchor"]["type"] for case in CASES.values() for a in case["actions"]} == {"callout", "heading", "line", "block"}


@pytest.mark.parametrize("case", [*CASES.values(), *HIDDEN], ids=lambda case: case["name"])
def test_the_mirror_writes_what_hashi_writes(case):
    text, kinds = case["moc"], []
    for action in case["actions"]:
        done = hashi_link.apply(text, action)
        kinds.append(done.kind)
        if done.kind == hashi_link.APPLIED:
            before, after = ([line.removesuffix("\r") for line in note.split("\n")] for note in (text, done.text))
            assert before[:done.at] + after[done.at:done.at + done.count] + before[done.at:] == after
        else:
            assert done.text == text
        text = done.text
    assert (text, kinds) == (case["expected"]["text"], case["expected"]["kinds"])


def test_the_anchor_line_is_the_one_in_the_note_before():
    """`fits` reads from it which line of the MOC an entry was written at."""
    section = {"anchor": {"type": "callout", "value": "[!compass] Way"}, "placement": "before", "line_to_add": "- [[a]]", "new_section": "Sleep"}
    first = hashi_link.apply("text\n\n> [!compass] Way\n", section)
    assert (first.at, first.count, first.anchor) == (2, 4, 2)
    joined = hashi_link.apply(first.text, {**section, "line_to_add": "- [[b]]"})
    assert (joined.at, joined.count, joined.anchor) == (5, 1, None)
    block = hashi_link.apply(first.text, {"anchor": {"type": "block", "value": "text\n\n## Sleep"}, "placement": "after", "line_to_add": "- [[c]]"})
    assert (block.at, block.anchor) == (3, 0)


@pytest.mark.parametrize("text,expected", [("Sleep", "sleep"), ("  Learning C #  ", "learning c"), ("C# ", "c#"), ("Straße ##", "straße"), ("\u00a0A\u2003#", "a"),
                                           ("%% a %%Topics %% b %% ##", "topics"), ("Topics %% open", "topics"), ("%% a", "")])
def test_headings_are_compared_as_hashi_compares_them(text, expected):
    assert hashi_link.comparable(text) == expected


@pytest.mark.parametrize("line,name", [
    ("> [!blocks] Key Concepts", ("blocks", "key concepts")), (">[!Blocks]-  Key  ", ("blocks", "-  key")), ("> [!note]\r", ("note", "")),
    ("> [!multi-column] x", None), (">> [!note] x", None), (" > [!note] x", None), ("> [!note", None), ("> text", None)])
def test_a_callout_is_named_by_type_and_title(line, name):
    assert hashi_link.callout_name(line) == name


@pytest.mark.parametrize("text,hidden", [
    # Hashi's own table, test/unit/actions/hiddenText.test.ts
    ("a\n%%\n## X\n- b\n%%\nc", [2, 3, 4]), ("text %% start\n## X\nend %% more\n## Y", [1, 2]), ("a %% note %% b\n## X", []),
    ("%%\n## X\n## Y", [1, 2]), ("---\nx: '%%'\n---\n```\n%%\n```\n## X", []), ("%%\r\n## X\r\n%%\r\n## Y", [1, 2]),
    ("<pre>\n\n## X\n</pre>\n## Y", [0, 1, 2, 3]), ("<!--\n\n## X\n-->\n## Y", [0, 1, 2, 3]), ("<!--\n--!>\n## X\n-->\n## Y", [0, 1, 2, 3]),
    ("<!-- ## X -->\n## Y", [0]), ("<?php\n## X\n?>\n## Y", [0, 1, 2]), ("<!DOCTYPE\n## X\n>\n## Y", [0, 1, 2]),
    ("<![CDATA[\n## X\n]]>\n## Y", [0, 1, 2]), ("<div>\n## X\n</div>\n\n## Y", [0, 1, 2]), ("para\n<div>\n## X\n\n## Y", [1, 2]),
    ('<span class="a">\n## X\n\n## Y', [0, 1]), ("para\n<span>\n## X", []), ("<span>a</span> text\n## X", []), ("    <div>\n## X", []),
    ("%%\n<div>\n%%\n## X", [1, 2]), ("Type `%%` to comment\n## X", []), ("``a ` %% b``\n## X", []), ("a ` b %%\n## X\n%%", [1, 2]),
    ("%%\n`x %%` y\n## X", [1]), ("text\n\n    %%\n\n## X", []), ("- item\n\n    %%\n## X\n%%", [3, 4]), ("text\n    %%\n## X\n%%", [2, 3]),
    ("# H\n<span>\n## X\n\n## Y", [1, 2]), ("- a\n<span>\n## X", []), ("> a\n<span>\n## X", []),
    ("<!--\n%%\n-->\n## X\n## Y", [0, 1, 2]), ("<div>\n%%\n</div>\n\n## X", [0, 1, 2]),
    # Where Python's patterns would read more than ECMAScript's
    ("<\u017fcript>x\n## X", []), ("<style\u00a0>\n\n## X", [0, 1, 2]),
    # Code ends a block that runs to a blank line, and a list ends at the first plain line after one
    ("<div>\n```\n```\n## X", [0]), ("text\n\n    a\n    %%\n## X", []), ("- a\n\ntext\n\n    %%\n## X", [])])
def test_lines_are_hidden_as_hashi_hides_them(text, hidden):
    assert [i for i, one in enumerate(hashi_hidden_text.hidden_mask(text.split("\n"))) if one] == hidden
