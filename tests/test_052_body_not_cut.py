#!/usr/bin/env python3
# version: 0.1.0
"""test_052_body_not_cut.py — a filed note holds the whole text of its source (052, regression).

``{{body}}`` used to end the frontmatter at the first ``---`` anywhere, even inside a line. The text before
it was missing in the filed note, and the source was deleted as unchanged.

All data is synthetic; every file goes to tmp_path.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TESTS_DIR.parent / "tomo" / "scripts"))
sys.path.insert(0, str(TESTS_DIR))

from lib.guard_text import body_lines  # noqa: E402
from lib.render_io import note_body  # noqa: E402
from test_052_certain_deletions_pass2 import NOTE, item, pass2  # noqa: E402,F401

BOM = "\ufeff"

# (name, source, what {{body}} gives)
NOT_CUT = [
    ("four dashes in the first line", "----\nAlpha\n---\nBeta\n", "----\nAlpha\n---\nBeta"),
    ("text behind the dashes of the first line", "---Alpha\n---\nBeta", "---Alpha\n---\nBeta"),
    ("a space behind the first fence", "--- \nAlpha\n---\nBeta", "--- \nAlpha\n---\nBeta"),
    ("a fence never closed, dashes in a line", "---\nAlpha --- Beta\nGamma", "---\nAlpha --- Beta\nGamma"),
    ("a fence never closed, only longer rules", "---\nAlpha\n----\nBeta", "---\nAlpha\n----\nBeta"),
    ("a fence never closed, a space behind the second", "---\nAlpha\n--- \nBeta", "---\nAlpha\n--- \nBeta"),
    ("a fence never closed, a line separator is no line end", "---\nAlpha\u2028---\nBeta", "---\nAlpha\u2028---\nBeta"),
]
FRONTMATTER_ONLY_REMOVED = [
    ("dashes in a frontmatter value", "---\ntitle: a---b\ntags: [x]\n---\nText", "Text"),
    ("CRLF", "---\r\ntitle: a\r\n---\r\n\r\nOne\r\nTwo\r\n", "One\r\nTwo"),
    ("U+FEFF before the frontmatter", f"{BOM}---\ntitle: a\n---\nText", "Text"),
    ("U+FEFF before the text", f"{BOM}Text", "Text"),
    ("empty frontmatter", "---\n---\nText", "Text"),
    ("frontmatter and nothing else", "---\ntitle: a\n---", ""),
    ("a rule in the text", "---\ntitle: a\n---\nOne\n\n---\n\nTwo", "One\n\n---\n\nTwo"),
]


def named(cases):
    return [pytest.param(*case, id=case[0]) for case in cases]


@pytest.mark.parametrize("name,source,body", named(NOT_CUT + FRONTMATTER_ONLY_REMOVED))
def test_the_body_is_everything_but_the_frontmatter(name, source, body):
    assert note_body(source) == body, name


@pytest.mark.parametrize("name,source,body", named(NOT_CUT + FRONTMATTER_ONLY_REMOVED))
def test_the_body_starts_where_the_deletion_check_says_it_starts(name, source, body):
    shown = note_body(source)
    assert [line.rstrip(" \t\r") for line in shown.split("\n")] == (body_lines(source) or [""]), name


@pytest.mark.parametrize("name,source,body", named(NOT_CUT))
def test_the_filed_note_holds_the_whole_source_before_it_goes(pass2, tmp_path, name, source, body):  # noqa: F811
    result = pass2([item()], note=source, baseline=source)
    (filed,) = [p for p in (tmp_path / "tomo-tmp" / "rendered").glob("*.md") if p.name != "instructions.md"]
    assert filed.read_text(encoding="utf-8").split("# Sleep log\n\n", 1)[1] == body + "\n", name
    assert result.deleted == [NOTE], name
