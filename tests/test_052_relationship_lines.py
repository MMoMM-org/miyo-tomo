#!/usr/bin/env python3
# version: 0.1.1
"""test_052_relationship_lines.py — lib/relationship_lines.py, one action per note and marker (052 T1.3).

PRD F1-AC4, F1-AC5; SDD Complex Logic (operation table), ADR-7. The cases live in
``fixtures/052-guard-vectors/lines.json``, which Hashi's tests run too; here stand only the checks a JSON
case cannot express. All data is invented.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import jsonschema
import pytest

TESTS_DIR = Path(__file__).resolve().parent
REPO = TESTS_DIR.parent
sys.path.insert(0, str(REPO / "tomo" / "scripts"))

from lib import relationship_lines as rl  # noqa: E402

VECTORS = json.loads((TESTS_DIR / "fixtures" / "052-guard-vectors" / "lines.json").read_text(encoding="utf-8"))
SCHEMA = json.loads((REPO / "tomo" / "schemas" / "instructions.schema.json").read_text(encoding="utf-8"))
RELATIONSHIPS = json.loads(
    (REPO / "tomo" / "schemas" / "vault-config-relationships.schema.json").read_text(encoding="utf-8"))
NEW_FIELDS = ("expected_line", "expected_absent_marker")


class Ids:
    """Counts how many ids were taken."""

    def __init__(self) -> None:
        self.taken = 0

    def __call__(self) -> str:
        self.taken += 1
        return f"I{self.taken:02d}"


def run(case: dict, next_id=None):
    return rl.build(case["content"], case["path"], case["marker"], add=case["add"], remove=case["remove"],
                    replace_all=case["replace_all"], config=case["config"], next_id=next_id or Ids())


def names(cases: list[dict]) -> list[str]:
    return [case["name"] for case in cases]


@pytest.mark.parametrize("case", VECTORS["find_line"], ids=names(VECTORS["find_line"]))
def test_find_line(case):
    assert rl.find_line(case["content"], case["marker"]) == case["expected_line"]


@pytest.mark.parametrize("case", VECTORS["build"], ids=names(VECTORS["build"]))
def test_build(case):
    assert run(case) == (case["expected"]["action"], case["expected"]["cause"])


@pytest.mark.parametrize("group", ["find_line", "build"])
def test_vector_names_are_unique(group):
    found = names(VECTORS[group])
    assert found and len(found) == len(set(found))


@pytest.mark.parametrize("case", VECTORS["build"], ids=names(VECTORS["build"]))
def test_vector_configurations_are_valid(case):
    if case["expected"]["cause"] != rl.CAUSE_NOT_CONFIGURED:
        jsonschema.validate(case["config"], RELATIONSHIPS)


@pytest.mark.parametrize("case", VECTORS["build"], ids=names(VECTORS["build"]))
def test_action_has_todays_shape_plus_the_new_field(case):
    action, _cause = run(case)
    if action is None:
        return
    definition = SCHEMA["$defs"][action["action"]]
    known = {k: v for k, v in action.items() if k not in NEW_FIELDS or k in definition["properties"]}
    jsonschema.validate({**known, "applied": False}, {**definition, "$defs": SCHEMA["$defs"]})


@pytest.mark.parametrize("case", VECTORS["build"], ids=names(VECTORS["build"]))
def test_an_id_is_taken_only_for_an_action(case):
    ids = Ids()
    action, _cause = run(case, ids)
    assert ids.taken == (0 if action is None else 1)


@pytest.mark.parametrize("case", VECTORS["build"], ids=names(VECTORS["build"]))
def test_expected_line_is_what_find_line_returns(case):
    action, _cause = run(case)
    if action is not None and action["action"] == "add_relationship":
        assert action["expected_line"] == rl.find_line(case["content"], case["marker"])


@pytest.mark.parametrize("case", VECTORS["build"], ids=names(VECTORS["build"]))
def test_the_next_run_does_not_add_again(case):
    action, cause = run(case)
    if action is None or cause or action["action"] != "add_relationship":
        return                                      # `single-link-only`: a second run may bring the next link
    after = case["content"].replace(action["expected_line"], action["line"])
    assert run({**case, "content": after, "remove": []})[0] is None


def test_every_cause_is_a_fixed_identifier_and_has_a_vector():
    declared = {value for name, value in vars(rl).items() if name.startswith("CAUSE_")}
    assert declared == {case["expected"]["cause"] for case in VECTORS["build"]} - {None}
