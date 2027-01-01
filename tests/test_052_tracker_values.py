#!/usr/bin/env python3
# version: 0.1.0
"""test_052_tracker_values.py — lib/tracker_values.py finds a tracker's value where Hashi does (052 T1.2).

PRD F2-AC1, F2-AC4, F2-AC7; SDD Application Data Models (`expected_value`) and Implementation Gotchas.
The cases live in fixtures/052-guard-vectors/trackers.json, which Hashi's tests run too.

All data is synthetic.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TESTS_DIR.parent / "tomo" / "scripts"))

from lib import tracker_values as tv  # noqa: E402

VECTORS = TESTS_DIR / "fixtures" / "052-guard-vectors" / "trackers.json"
SCHEMA = TESTS_DIR.parent / "tomo" / "schemas" / "instructions.schema.json"
CASES = json.loads(VECTORS.read_text(encoding="utf-8"))["cases"]

each_case = pytest.mark.parametrize("case", CASES, ids=[c["name"] for c in CASES])


def read(case: dict, content: str):
    return tv.current_value(content, case["field"], case["syntax"], case["section"])


@each_case
def test_vector(case):
    assert read(case, case["content"]) == case["expected"]


@each_case
def test_crlf_and_lf_agree(case):
    lf = case["content"].replace("\r\n", "\n")
    assert read(case, lf) == case["expected"]
    assert read(case, lf.replace("\n", "\r\n")) == case["expected"]


def test_case_names_are_unique():
    names = [c["name"] for c in CASES]
    assert len(names) == len(set(names))


def test_every_wire_syntax_has_a_value_a_blank_and_an_absent_case():
    wire = json.loads(SCHEMA.read_text(encoding="utf-8"))
    syntaxes = wire["$defs"]["update_tracker"]["properties"]["syntax"]["enum"]
    for syntax in syntaxes:
        found = {"absent" if c["expected"] is None else "value" if c["expected"] else "blank"
                 for c in CASES if c["syntax"] == syntax}
        assert found == {"absent", "value", "blank"}, syntax
    assert {c["syntax"] for c in CASES} == set(syntaxes)


def test_unknown_syntax_is_refused_without_naming_the_note_text():
    with pytest.raises(ValueError) as error:
        tv.current_value("Sport:: secret", "Sport", "task_checkbox", None)
    assert "task_checkbox" in str(error.value)
    assert "secret" not in str(error.value)
