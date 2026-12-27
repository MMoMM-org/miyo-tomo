#!/usr/bin/env python3
# version: 0.1.0
"""test_052_guard_text.py — lib/guard_text.py, the canonical texts behind the stale-write guards (052 T1.1).

PRD F3-AC1, F4-AC3, F4-AC4; SDD Application Data Models, "Canonical texts". The vectors in
tests/fixtures/052-guard-vectors/texts.json are shared with Hashi. Their canonical texts were written by
hand and hashed with `shasum`, and tests/guard_vectors/texts.test.mjs runs the same file in JavaScript.

All data is synthetic.
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TESTS_DIR.parent / "tomo" / "scripts"))
sys.path.insert(0, str(TESTS_DIR))

from lib import guard_text as gt  # noqa: E402
from lib import hashi_anchor as ha  # noqa: E402
from test_live_walk import run_node_tests  # noqa: E402

VECTORS_FILE = TESTS_DIR / "fixtures" / "052-guard-vectors" / "texts.json"
VECTORS = json.loads(VECTORS_FILE.read_text(encoding="utf-8"))
BLOCKS, BODIES = VECTORS["blocks"], VECTORS["bodies"]
SECTIONS = [case for case in BLOCKS if "section_of" in case]
EMPTY_SHA256 = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"

UNCHANGED = [
    "no newline at the end", "CRLF", "mixed CRLF and LF", "frontmatter added", "frontmatter changed",
    "empty frontmatter", "CRLF with frontmatter", "one leading U+FEFF",
    "one leading U+FEFF before the frontmatter", "trailing spaces and tabs on lines",
    "several CR at a line end", "blank lines at both ends", "blank lines after the frontmatter",
]
CHANGED = ["a word added", "a blank line added inside", "leading spaces of a line count"]


def by_name(cases):
    return [pytest.param(case, id=case["name"]) for case in cases]


def body_hash(name: str) -> str:
    return gt.body_sha256(next(case["content"] for case in BODIES if case["name"] == name))


@pytest.mark.parametrize("case", by_name(BLOCKS))
def test_block_vectors(case):
    assert gt.block_sha256(case["lines"]) == case["sha256"], f"expected the hash of {case['canonical']!r}"


@pytest.mark.parametrize("case", by_name(SECTIONS))
def test_block_hash_is_the_section_fingerprint(case):
    """The block text is the expected_section_sha256 text of spec 051, on the note's own raw lines."""
    note = case["section_of"]["note"]
    heading = ha.locate(note, case["section_of"]["heading"]).heading
    start, end = ha.section_span(note, heading)
    assert note.split("\n")[start:end] == case["lines"]
    assert gt.block_sha256(case["lines"]) == ha.section_fingerprint(note, heading) == case["sha256"]


@pytest.mark.parametrize("case", by_name(BODIES))
def test_body_vectors(case):
    assert gt.body_sha256(case["content"]) == case["sha256"], f"expected the hash of {case['canonical']!r}"


@pytest.mark.parametrize("name", UNCHANGED)
def test_what_does_not_count_as_an_edit(name):
    assert body_hash(name) == body_hash("base: LF without frontmatter")


@pytest.mark.parametrize("name", CHANGED)
def test_what_counts_as_an_edit(name):
    assert body_hash(name) != body_hash("base: LF without frontmatter")


def test_an_empty_body_has_a_hash():
    assert body_hash("empty text") == body_hash("frontmatter only") == EMPTY_SHA256


def test_the_vectors_file_is_ascii_with_unique_names():
    """Both repos read the file: an invisible character must be visible as an escape in either."""
    assert VECTORS_FILE.read_bytes().isascii()
    for cases in (BLOCKS, BODIES):
        names = [case["name"] for case in cases]
        assert len(names) == len(set(names))


def test_the_vectors_hold_in_javascript():
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed, so the vectors cannot run in JavaScript here")
    status, detail = run_node_tests(TESTS_DIR / "guard_vectors", node)
    assert status == "passed", detail
