#!/usr/bin/env python3
# version: 0.1.0
"""test_052_schemas_and_set_check.py — the released wire with its expectations, and the dry-run that refuses a
set without them (spec 052 T3.1, PRD/F7-AC1).

The instruction copy's hash is pinned in test_051_t3_2_wire_v5.py; the suggestions copy's hash here. Recompute:
  git -C ../Hashi show 0.36.0:src/schema/suggestions-wire.schema.json | shasum -a 256

Mechanisms each test falsifies:
- a vendored suggestions copy that is not the release: ``test_the_suggestions_copy_is_hashi_0_36_0``
- the producer schema differing from the contract in a condition or a new field:
  ``test_the_producer_states_the_contracts_rules``, ``test_the_producer_defines_the_new_fields_as_the_contract_does``
- a required expectation missing in one of the three checkers: ``test_a_v5_set_without_an_expectation_is_refused``
- a condition too wide or too narrow: ``test_what_needs_no_expectation_passes``,
  ``test_the_condition_decides_for_a_note_in_any_case``, ``test_older_sets_need_no_expectation``
- the dry-run's table drifting from the schema: ``test_the_table_is_the_schemas_if_then``
- another run order than Hashi's: ``test_the_order_is_hashis``; without a Hashi checkout
  ``test_the_order_names_every_kind_once`` holds it against the copy in test_052_action_dependencies.py
- a dependency that runs later, by kind or by number: ``test_a_dependency_that_runs_later_is_refused`` and the
  tests after it
- a note's text or a value in a message: ``test_no_expectation_is_printed``
"""
from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import io
import json
import re
import subprocess
import sys
from pathlib import Path

import jsonschema
import pytest

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = REPO / "tomo" / "scripts"
SCHEMAS = REPO / "tomo" / "schemas"
PRODUCER = SCHEMAS / "instructions.schema.json"
VENDORED = SCHEMAS / "hashi-instructions.schema.json"
SUGGESTIONS = SCHEMAS / "hashi-suggestions-wire.schema.json"
SUGGESTIONS_SHA256 = "12ac90bf6394231b09c60edee4ec9a2b254748f314b2adf3a8c2f07dfdc15b66"
HASHI = REPO.parent / "Hashi"
HASHI_TAG = "0.36.0"
BOTH = pytest.mark.parametrize("path", [PRODUCER, VENDORED], ids=["producer", "vendored"])

sys.path[:0] = [str(SCRIPTS), str(REPO / "tests")]
from test_052_action_dependencies import HASHI_KIND_ORDER  # noqa: E402
from lib import set_check  # noqa: E402

_spec = importlib.util.spec_from_file_location("instructions_dryrun_052", SCRIPTS / "instructions-dryrun.py")
dryrun = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(dryrun)

SHA = "0123456789abcdef" * 4
SECRET = "SENTINEL-old-value"
DAY = "2026-12-29"

GUARDED = {
    "replace_section": ("expected_section_sha256", {
        "target_path": "Atlas/Alpha.md", "anchor": {"type": "heading", "value": "Notes"}, "content": "New",
        "expected_section_sha256": SHA}),
    "add_relationship": ("expected_line", {
        "target_moc_path": "Atlas/Alpha.md", "marker": "up::", "line": "up:: [[New MOC]]",
        "expected_line": f"up:: [[{SECRET}]]"}),
    "update_tracker": ("expected_value", {
        "daily_note_path": f"Calendar/{DAY}.md", "date": DAY, "field": "Sleep", "value": "6",
        "syntax": "inline_field", "expected_value": SECRET}),
    "replace_between_markers": ("expected_block_sha256", {
        "target_path": "Calendar/2026-W53.md", "start_marker": "%% s %%", "end_marker": "%% e %%",
        "content": "New", "expected_block_sha256": SHA}),
    "delete_source": ("expected_body_sha256", {
        "source_path": "Inbox/alpha.md", "reason": "filed", "depends_on": [], "expected_body_sha256": SHA}),
}
KINDS = sorted(GUARDED)


def guarded(kind: str, number: int = 1, **over) -> dict:
    return {"id": f"I{number:02d}", "action": kind, **GUARDED[kind][1], **over}


def without(action: dict, *fields: str) -> dict:
    return {k: v for k, v in action.items() if k not in fields}


def move(number: int, **over) -> dict:
    return {"id": f"I{number:02d}", "action": "move_note", "source": "Inbox/a.md", "destination": "Atlas/A.md",
            "title": "A", **over}


def link(number: int, **over) -> dict:
    return {"id": f"I{number:02d}", "action": "link_to_moc", "target_moc": "Map", "placement": "before",
            "anchor": {"type": "callout", "value": "[!blocks] Key"}, "line_to_add": "- [[A]]", **over}


def insert(number: int, **over) -> dict:
    return {"id": f"I{number:02d}", "action": "insert_under_marker", "target_path": "Atlas/A.md",
            "anchor": {"type": "heading", "value": "Notes"}, "placement": "inside", "content": "New", **over}


def a_set(version: str, *actions: dict) -> dict:
    return {"schema_version": version, "type": "tomo-instructions", "generated": "2026-12-29T09:00:00Z",
            "profile": "miyo", "actions": list(actions)}


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def errors(doc: dict, path: Path) -> list[str]:
    return [e.message for e in jsonschema.Draft202012Validator(load(path)).iter_errors(doc)]


@pytest.fixture
def dry(tmp_path, monkeypatch):
    """(exit code, stdout, stderr) of a dry-run over a set of these actions."""
    def run(version: str, *actions: dict) -> tuple[int, str, str]:
        path = tmp_path / "instructions.json"
        path.write_text(json.dumps(a_set(version, *actions)), encoding="utf-8")
        monkeypatch.setattr(sys, "argv", ["instructions-dryrun.py", str(path)])
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = dryrun.main()
        return code, out.getvalue(), err.getvalue()
    return run


# ── The released schemas and the producer's copy ─────────────────────────────


def test_the_suggestions_copy_is_hashi_0_36_0():
    assert hashlib.sha256(SUGGESTIONS.read_bytes()).hexdigest() == SUGGESTIONS_SHA256


def test_the_suggestions_copy_matches_the_hashi_tag():
    if not (HASHI / ".git").exists():
        pytest.skip(f"the Hashi checkout is absent: {HASHI} not found")
    shown = subprocess.run(["git", "-C", str(HASHI), "show", f"{HASHI_TAG}:src/schema/suggestions-wire.schema.json"],
                           capture_output=True, check=True).stdout
    assert shown == SUGGESTIONS.read_bytes()


def test_the_producer_states_the_contracts_rules():
    producer, vendored = load(PRODUCER), load(VENDORED)
    assert (producer["if"], producer["then"]) == (vendored["if"], vendored["then"])
    ours, theirs = (s["properties"]["actions"]["items"] for s in (producer, vendored))
    assert ours["not"] == theirs["not"]


def test_the_producer_defines_the_new_fields_as_the_contract_does():
    producer, vendored = load(PRODUCER)["$defs"], load(VENDORED)["$defs"]
    assert {n: producer[n] for n in ("dropped_field", "depends_on_field")} == \
        {n: vendored[n] for n in ("dropped_field", "depends_on_field")}
    new = re.compile(r"expected_|depends_on|dropped|new_section|marker$")
    compared = 0
    for kind, definition in vendored.items():
        for name, field in (definition.get("properties") or {}).items():
            if new.match(name):
                assert producer[kind]["properties"][name] == field, (kind, name)
                compared += 1
    assert compared > len(KINDS) + 17  # every kind carries `dropped`


# ── The expectations ─────────────────────────────────────────────────────────


@pytest.mark.parametrize("kind", KINDS)
def test_a_v5_set_with_every_expectation_passes(dry, kind):
    doc = a_set("5", guarded(kind))
    assert errors(doc, PRODUCER) == errors(doc, VENDORED) == []
    code, _, err = dry("5", guarded(kind))
    assert code == 0, err


@pytest.mark.parametrize("kind", KINDS)
def test_a_v5_set_without_an_expectation_is_refused(dry, kind):
    field = GUARDED[kind][0]
    action = without(guarded(kind, 7), field)
    for path in (PRODUCER, VENDORED):
        assert errors(a_set("5", action), path) == [f"'{field}' is a required property"]
    code, _, err = dry("5", move(1), action)
    assert code == 1
    assert f"[FAIL] /actions/1 I07 ({kind}) missing: ['{field}']\n" in err


@pytest.mark.parametrize("version", ["3", "4"])
@pytest.mark.parametrize("kind", KINDS)
def test_older_sets_need_no_expectation(dry, kind, version):
    action = without(guarded(kind), GUARDED[kind][0])
    assert errors(a_set(version, action), VENDORED) == []
    code, _, err = dry(version, action)
    assert code == 0, err


@pytest.mark.parametrize("action", [
    without(guarded("update_tracker", syntax="checkbox", value=True), "expected_value"),
    without(guarded("delete_source", source_path="Inbox/memo.m4a"), "expected_body_sha256"),
    without(guarded("delete_source", source_path="Inbox/alpha.md.pdf"), "expected_body_sha256"),
    without(guarded("delete_source", source_path="Inbox/alphamd"), "expected_body_sha256"),
], ids=["checkbox", "audio", "md-inside", "no-dot"])
def test_what_needs_no_expectation_passes(dry, action):
    assert errors(a_set("5", action), PRODUCER) == errors(a_set("5", action), VENDORED) == []
    code, _, err = dry("5", action)
    assert code == 0, err


@pytest.mark.parametrize("name", ["alpha.MD", "alpha.Md", "alpha.mD"])
def test_the_condition_decides_for_a_note_in_any_case(dry, name):
    action = without(guarded("delete_source", source_path=f"Inbox/{name}"), "expected_body_sha256")
    assert errors(a_set("5", action), PRODUCER) != []
    assert dry("5", action)[0] == 1


@pytest.mark.parametrize("syntax", ["inline_field", "callout_body"])
def test_every_other_tracker_syntax_needs_the_value(dry, syntax):
    assert dry("5", without(guarded("update_tracker", syntax=syntax), "expected_value"))[0] == 1


def test_an_empty_tracker_value_is_an_expectation(dry):
    code, _, err = dry("5", guarded("update_tracker", expected_value=""))
    assert code == 0, err


def _rule(entry: dict) -> tuple:
    """One `if/then` of the schema as (kind, field, unless, only_when); fails on a form it does not know."""
    conditions, required = dict(entry["if"]["properties"]), set(entry["if"]["required"])
    kind = conditions.pop("action")["const"]
    unless = only_when = None
    for name, condition in conditions.items():
        if name in required:
            assert set(condition) == {"pattern"}
            only_when = (name, condition["pattern"])
        else:
            assert set(condition) == {"not"} and set(condition["not"]) == {"const"}
            unless = (name, condition["not"]["const"])
    (field,) = entry["then"]["required"]
    return kind, field, unless, only_when


@BOTH
def test_the_table_is_the_schemas_if_then(path):
    rules = load(path)["then"]["properties"]["actions"]["items"]["allOf"]
    assert sorted(map(_rule, rules), key=str) == sorted(map(tuple, set_check.V5_REQUIRED_FIELDS), key=str)


# ── What else makes Hashi refuse or fail ─────────────────────────────────────


@pytest.mark.parametrize("version", ["3", "4", "5"])
def test_dropped_and_applied_exclude_each_other(dry, version):
    code, _, err = dry(version, move(1, dropped=True, applied=True))
    assert code == 1
    assert "/actions/0 I01 (move_note) invalid: ['applied (with dropped)']" in err
    assert errors(a_set(version, move(1, dropped=True, applied=True)), VENDORED) != []


@pytest.mark.parametrize("marks", [{"dropped": True}, {"applied": True}, {"dropped": True, "applied": False}])
def test_a_set_hashi_worked_on_stays_valid(dry, marks):
    action = move(1, **marks)
    assert errors(a_set("5", action), PRODUCER) == errors(a_set("5", action), VENDORED) == []
    assert dry("5", action)[0] == 0


@pytest.mark.parametrize("version", ["3", "4", "5"])
@pytest.mark.parametrize("action, field", [
    (guarded("add_relationship", marker=""), "marker"),
    (insert(1, expected_absent_marker=""), "expected_absent_marker"),
], ids=["marker", "expected_absent_marker"])
def test_an_empty_marker_is_refused(dry, action, field, version):
    assert errors(a_set(version, action), VENDORED) != []
    code, _, err = dry(version, action)
    assert code == 1
    assert f"invalid: ['{field}']" in err


def test_a_filled_absent_marker_passes(dry):
    action = insert(1, expected_absent_marker="up::")
    assert errors(a_set("5", action), PRODUCER) == []
    assert dry("5", action)[0] == 0


def test_a_new_section_never_goes_inside(dry):
    code, _, err = dry("5", link(1, new_section=SECRET, placement="inside"))
    assert code == 1
    assert "I01 (link_to_moc) invalid: ['placement (inside with new_section)']" in err
    assert SECRET not in err
    assert dry("5", link(1, new_section="Ideas"))[0] == 0
    assert dry("5", link(1, placement="inside"))[0] == 0


# ── Dependencies ─────────────────────────────────────────────────────────────


@pytest.mark.parametrize("version", ["3", "4", "5"])
def test_a_dependency_that_runs_later_is_refused(dry, version):
    late = without(guarded("delete_source", 1), "expected_body_sha256") if version != "5" else guarded("delete_source")
    code, _, err = dry(version, late, link(2, depends_on=["I01"]))
    assert code == 1
    assert "/actions/1 I02 (link_to_moc) invalid: ['depends_on (I01 runs later)']" in err


def test_the_kind_counts_before_the_number(dry):
    """I09 moves before I02 links, although its number is higher."""
    code, _, err = dry("5", link(2, depends_on=["I09"]), move(9))
    assert code == 0, err


@pytest.mark.parametrize("own, named, code", [
    ("I02", "I01", 0), ("I01", "I02", 1), ("I10", "I09", 0), ("I09", "I10", 1), ("I100", "I99", 0),
    ("I99", "I100", 1), ("I01", "I01", 0),
])
def test_inside_one_kind_the_number_decides(dry, own, named, code):
    actions = [link(1, id=own, depends_on=[named])] + ([link(1, id=named)] if own != named else [])
    assert dry("5", *actions)[0] == code
    assert dry("5", *reversed(actions))[0] == code


def test_an_id_that_names_no_action_is_no_error(dry):
    assert dry("5", link(1, depends_on=["I77"]))[0] == 0


def test_every_later_dependency_is_named(dry):
    code, _, err = dry("5", link(1, depends_on=["I02", "I03", "I04"]), link(2), move(3), link(4))
    assert code == 1
    assert "invalid: ['depends_on (I02 runs later)', 'depends_on (I04 runs later)']" in err


def test_the_order_is_hashis():
    if not (HASHI / ".git").exists():
        pytest.skip(f"the Hashi checkout is absent: {HASHI} not found")
    source = subprocess.run(["git", "-C", str(HASHI), "show", f"{HASHI_TAG}:src/schema/kindOrder.ts"],
                            capture_output=True, check=True, text=True).stdout
    listed = re.search(r"KIND_ORDER: readonly ActionKind\[\] = \[(.*?)\]", source, re.S).group(1)
    assert tuple(re.findall(r'"(\w+)"', listed)) == set_check.KIND_ORDER


def test_the_order_names_every_kind_once():
    assert set_check.KIND_ORDER == tuple(HASHI_KIND_ORDER)
    refs = [r["$ref"].rsplit("/", 1)[1] for r in load(VENDORED)["properties"]["actions"]["items"]["oneOf"]]
    assert sorted(set_check.KIND_ORDER) == sorted(refs) == sorted(set_check.REQUIRED_FIELDS_BY_KIND)


# ── Privacy ──────────────────────────────────────────────────────────────────


def test_no_expectation_is_printed(dry):
    good = [guarded("add_relationship", 1), guarded("update_tracker", 2), guarded("replace_between_markers", 3),
            guarded("delete_source", 4), insert(5, expected_absent_marker=SECRET)]
    bad = [without(guarded("add_relationship", 1), "line"), without(guarded("update_tracker", 2), "date"),
           without(guarded("replace_between_markers", 3), "content"), without(guarded("delete_source", 4), "reason"),
           guarded("add_relationship", 5, marker="", dropped=True, applied=True)]
    code, out, err = dry("5", *good)
    assert code == 0, err
    bad_code, bad_out, bad_err = dry("5", *bad)
    assert bad_code == 1
    for text in (out, err, bad_out, bad_err):
        assert SECRET not in text and SHA[:12] not in text
