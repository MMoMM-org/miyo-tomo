#!/usr/bin/env python3
# version: 0.1.0
"""test_052_text_at_top.py — lib/text_at_top.py, text a source would lose with its frontmatter (052 T2.3).

A source `---`, prose, `---` has frontmatter by the canonical rule: the prose is not filed, and the hash Hashi
compares does not cover it. Such a source stays. Properties, also the slightly broken ones of real notes, do not
keep a source. The last list pins the known limits, so that a change of them is a decision.

All data is synthetic.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TESTS_DIR.parent / "tomo" / "scripts"))

from lib.text_at_top import has_text_at_top  # noqa: E402

BOM = "\ufeff"

PROPERTIES = [
    ("a mapping", "title: Sleep\ntags: [a, b]\nup: \"[[Health]]\""),
    ("a name of several words", "date created: 2026-12-27"),
    ("a name in quotes", '"my title": Sleep'),
    ("an empty value", "aliases:"),
    ("a list", "tags:\n- a\n- b"),
    ("a list of maps", "people:\n- name: A\n  role: B\n- name: C"),
    ("an indented list", "tags:\n  - a\n  - b\ntitle: x"),
    ("an empty list item", "tags:\n-\ntitle: x"),
    ("a list behind a comment", "tags: # mine\n# more\n- a"),
    ("a nested mapping", "tomo:\n  state: done\n  list:\n    - a"),
    ("a long text value", "summary: |\n  Slept well.\n\n  - Woke at six.\ntitle: x"),
    ("a value over two lines", "summary: Slept well\n  and woke at six"),
    ("a list in brackets over lines", "tags: [\n  a,\n  b\n]\ntitle: x"),
    ("a comment beside properties", "# mine\ntitle: x"),
    ("JSON", '{\n"title": "Sleep",\n"tags": ["a"]\n}'),
    # slightly broken
    ("the same name twice", "title: a\ntitle: b"),
    ("a tab before the name", "\ttitle: a"),
    ("a tab behind the colon", "title:\ta"),
    ("a tab before a list item", "tags:\n\t- a"),
    ("a quote never closed", 'title: "a'),
    ("a colon in the value", "title: Sleep: part 2"),
    ("a Templater line", "<% tp.file.title %>\ntitle: x"),
    ("a Templater line alone", "<% tp.file.title %>"),
    ("a Templater script over lines", "<%*\nconst day = 1\ntR += day\n%>\ntitle: x"),
    ("a Templater value and name", "title: <% tp.file.title %>\n<% name %>: x"),
    ("a placeholder right behind the colon", "tags:{{tags}}\naliases:{{aliases}}"),
    ("a template placeholder", "{{frontmatter}}\ntitle: {{title}}"),
]
TEXT = [
    ("one word", "Alpha"),
    ("a paragraph", "Slept well.\n\nWoke at six."),
    ("a list", "- Milk\n- Eggs"),
    ("a list with colons", "- Milk: two\n- Eggs: ten"),
    ("tasks", "- [ ] Call: the bank"),
    ("a numbered list", "1. Milk: two\n2) Eggs: ten"),
    ("another kind of list", "* Milk: two"),
    ("a quote", "> Said: nothing"),
    ("a callout", "> [!note] Mind: this"),
    ("a table", "| a: | b |"),
    ("a link", "[[Sleep]]: see there"),
    ("an embed", "![[map.png]]"),
    ("bold", "**Time**: ten"),
    ("a heading alone", "# Sleep"),
    ("a time", "10:30 Meeting"),
    ("a web address", "https://example.com/a"),
    ("a line indented under nothing", "  Slept well."),
    ("text behind properties", "title: x\nSlept well."),
    ("text before properties", "Slept well.\ntitle: x"),
    ("a list behind a property with a value", "title: x\n- Milk"),
    ("a closing fence with a space behind it, a rule further down", "t: x\n--- \nAlpha"),
    ("a closing fence of four dashes, a rule further down", "t: x\n----\nAlpha"),
    ("a mistyped closing fence before text like a property", "tags:\n--- \nTime: ten"),
    ("text behind a list", "tags:\n- a\nSlept well."),
    ("text behind a Templater command", "<% tp.date.now() %> Slept well."),
    ("a Templater command never closed", "<% tp.date.now()\nSlept well."),
    ("a JSON list", '["Milk", "Eggs"]'),
    ("text in brackets", "{Slept well}"),
]
LIMITS = [
    ("lost: a sentence that reads like a property", "Remember: call the bank", False),
    ("lost: a list under a line with a colon", "Shopping:\n- Milk", False),
    ("lost: a heading above something like a property", "# Meeting\nTime: ten", False),
    ("lost: indented text under a property", "title: x\n  Slept well.", False),
    ("kept without need: no blank behind the colon", "title:Sleep", True),
    ("kept without need: a value going on at the line start", 'summary: "Slept well\nand long"', True),
]


def named(cases):
    return [pytest.param(*case[1:], id=case[0]) for case in cases]


def between(block, end="\n"):
    return f"---\n{block}\n---\nBeta\n".replace("\n", end)


@pytest.mark.parametrize("end", ["\n", "\r\n"], ids=["LF", "CRLF"])
@pytest.mark.parametrize("block", named(PROPERTIES))
def test_properties_are_no_text(block, end):
    assert has_text_at_top(between(block, end)) is False


@pytest.mark.parametrize("end", ["\n", "\r\n"], ids=["LF", "CRLF"])
@pytest.mark.parametrize("block", named(TEXT))
def test_everything_else_is_text(block, end):
    assert has_text_at_top(between(block, end)) is True


@pytest.mark.parametrize("block,expected", named(LIMITS))
def test_the_known_limits(block, expected):
    assert has_text_at_top(between(block)) is expected


@pytest.mark.parametrize("content,expected", named([
    ("empty note", "", False),
    ("no fence", "Alpha\nBeta", False),
    ("the first fence never closed", "---\nAlpha", False),
    ("longer dashes are text of the body", "----\nAlpha\n---\nBeta", False),
    ("a rule further down", "Alpha\n---\nBeta\n---\n", False),
    ("nothing between", "---\n---\nBeta", False),
    ("blank lines between", "---\n\n \t\n---\nBeta", False),
    ("a rule in the body", "---\ntitle: x\n---\nAlpha\n---\nBeta", False),
    ("properties and no body", "---\ntitle: x\n---", False),
    ("text and no body", "---\nAlpha\n---", True),
    ("text and an empty line behind", "---\nAlpha\n---\n", True),
    ("U+FEFF before the note", f"{BOM}---\nAlpha\n---\nBeta", True),
    ("U+FEFF before properties", f"{BOM}---\ntitle: x\n---\nBeta", False),
    ("U+FEFF in the body", f"---\ntitle: x\n---\n{BOM}Beta", False),
]))
def test_only_what_counts_as_frontmatter_is_judged(content, expected):
    assert has_text_at_top(content) is expected


def test_the_vectors_shared_with_hashi_say_the_same():
    path = TESTS_DIR / "fixtures" / "052-guard-vectors" / "text-at-top.json"
    cases = json.loads(path.read_text(encoding="utf-8"))["cases"]
    assert {case["name"]: has_text_at_top(case["content"]) for case in cases} == {
        case["name"]: case["text_at_top"] for case in cases}
    shared = {case["content"] for case in cases}
    own = [between(block, end) for _, block in PROPERTIES + TEXT for end in ("\n", "\r\n")]
    assert shared.issuperset(own + [between(block) for _, block, _ in LIMITS])
