#!/usr/bin/env python3
# version: 0.1.0
"""test_052_set_check_hostile_input.py — the dry-run reports a broken set, whatever its shape, and never crashes
(spec 052 T3.1, PRD/F7-AC1).

It will stand before delivery: a traceback there names no cause and quotes the set. So every case runs the script as
a process and looks for the ``[FAIL]`` line, exit 1, no traceback and no text of the set.

Mechanisms each test falsifies:
- a wrong shape that raises: ``test_a_set_of_the_wrong_shape_is_reported``, ``test_an_entry_that_is_no_action_is_reported``,
  ``test_a_field_of_the_wrong_type_never_crashes``, ``test_a_file_that_cannot_be_parsed_never_crashes``
- a path that exists but cannot be read, raising: ``test_a_directory_instead_of_a_file_is_reported``
- a guard of the dependency check gone: ``test_a_broken_dependency_field_is_reported``
- a check of presence only: ``test_a_value_both_schemas_refuse_is_reported``, ``test_an_unknown_version_is_reported``
- a check stricter than the schema: ``test_an_empty_text_stays_an_expectation``
- the three details of Hashi's semanticChecks.ts that no test held: ``test_a_deletion_without_a_path_needs_no_hash``,
  ``test_the_first_of_two_equal_ids_counts``, ``test_an_unknown_kind_is_named_with_its_position``
- the zeros of an id counted as digits: ``test_zeros_before_the_number_do_not_change_the_order``
"""
from __future__ import annotations

import json
import subprocess
import sys

import pytest

from test_052_schemas_and_set_check import (
    GUARDED, PRODUCER, SCRIPTS, SECRET, SHA, VENDORED, a_set, errors, guarded, link, move, without)

HASHES = sorted((kind, field) for kind, (field, _) in GUARDED.items() if field.endswith("sha256"))
TEXTS = sorted((kind, field) for kind, (field, _) in GUARDED.items() if not field.endswith("sha256"))


def dry_run(path) -> tuple[int, str, str]:
    """(exit code, stdout, stderr) of the script over this path; it never shows a traceback or the sentinel."""
    done = subprocess.run([sys.executable, str(SCRIPTS / "instructions-dryrun.py"), str(path)],
                          capture_output=True, text=True, encoding="utf-8")
    assert "Traceback" not in done.stderr, done.stderr
    assert SECRET not in done.stdout + done.stderr
    return done.returncode, done.stdout, done.stderr


@pytest.fixture
def check(tmp_path):
    """``dry_run`` over a file with this document."""
    def run(doc, *, raw: bytes | None = None) -> tuple[int, str, str]:
        path = tmp_path / "instructions.json"
        path.write_bytes(json.dumps(doc).encode() if raw is None else raw)
        return dry_run(path)
    return run


def refused_by_both(doc) -> bool:
    return all(errors(doc, path) for path in (PRODUCER, VENDORED))


# ── The shape of the set ─────────────────────────────────────────────────────


@pytest.mark.parametrize("doc, message", [
    ([guarded("add_relationship")], "[FAIL] not an object\n"),
    (SECRET, "[FAIL] not an object\n"),
    (None, "[FAIL] not an object\n"),
    ({**a_set("5"), "actions": 5}, "[FAIL] /actions not a list\n"),
    ({**a_set("5"), "actions": 0}, "[FAIL] /actions not a list\n"),
    ({**a_set("5"), "actions": {"a": SECRET}}, "[FAIL] /actions not a list\n"),
    ({**a_set("5"), "actions": None}, "[FAIL] /actions not a list\n"),
    (without(a_set("5"), "actions"), "[FAIL] /actions not a list\n"),
], ids=["list", "string", "null", "actions-int", "actions-zero", "actions-object", "actions-null", "no-actions"])
def test_a_set_of_the_wrong_shape_is_reported(check, doc, message):
    assert refused_by_both(doc)
    code, _, err = check(doc)
    assert code == 1
    assert message in err


@pytest.mark.parametrize("entry", [SECRET, None, [SECRET], 5], ids=["string", "null", "list", "int"])
def test_an_entry_that_is_no_action_is_reported(check, entry):
    """The entries around it are still checked."""
    code, out, err = check(a_set("5", move(1), entry, without(move(3), "title")))
    assert code == 1
    assert "[FAIL] /actions/1 not an object\n" in err
    assert "/actions/2 I03 (move_note) missing: ['title']" in err
    assert "[OK]   I01" in out


@pytest.mark.parametrize("kind", [[SECRET], {"a": SECRET}, None, 5], ids=["list", "object", "null", "int"])
def test_a_kind_that_is_no_string_is_unknown(check, kind):
    code, _, err = check(a_set("5", move(1), {**move(2), "action": kind, "content": SECRET}))
    assert code == 1
    assert "[FAIL] /actions/1 I02 unknown kind: not a string\n" in err


@pytest.mark.parametrize("anchor", [SECRET, [SECRET], None], ids=["string", "list", "null"])
def test_a_link_whose_anchor_is_no_object_is_reported(check, anchor):
    code, _, err = check(a_set("5", link(1, anchor=anchor)))
    assert code == 1
    assert "I01 (link_to_moc) missing: ['anchor.type', 'anchor.value']" in err


@pytest.mark.parametrize("action", [
    move(1, source="Inbox/\ud800.md"),
    link(1, new_section={"a": 1}, placement=["before"]),
    {**link(2, id="I" + "9" * 5000), "depends_on": ["I01"]},
], ids=["lone-surrogate", "objects-in-text-fields", "very-long-number"])
def test_a_field_of_the_wrong_type_never_crashes(check, action):
    check(a_set("5", link(1), action))


@pytest.mark.parametrize("raw", [b"{", b"\xff\xfe", b"[" * 200_000, b'{"a": ' + b"9" * 5000 + b"}"],
                         ids=["cut-off", "not-utf-8", "too-deep", "too-long-number"])
def test_a_file_that_cannot_be_parsed_never_crashes(check, raw):
    """Newer Pythons parse some of these; then the shape check refuses them."""
    code, _, err = check(None, raw=raw)
    assert code in (1, 2)
    assert "error: invalid JSON" in err or "[FAIL]" in err


def test_a_directory_instead_of_a_file_is_reported(tmp_path):
    """It exists, so only reading it fails."""
    code, _, err = dry_run(tmp_path)
    assert code == 2
    assert f"error: cannot read file: {tmp_path}\n" in err


# ── Values both schemas refuse ───────────────────────────────────────────────


@pytest.mark.parametrize("version", ["3", "5"])
@pytest.mark.parametrize("value", [None, 5, [SECRET], "", SHA[:-1], SHA + "0", SHA.upper(), SHA + "\n", "g" * 64],
                         ids=["null", "int", "list", "empty", "short", "long", "upper", "newline", "no-hex"])
@pytest.mark.parametrize("kind, field", HASHES)
def test_a_value_both_schemas_refuse_is_reported(check, kind, field, value, version):
    doc = a_set(version, guarded(kind, **{field: value}))
    # Python's `$` also matches before a final newline; JavaScript's, which Hashi uses, does not.
    assert refused_by_both(doc) or value == SHA + "\n"
    code, out, err = check(doc)
    assert code == 1
    assert f"[FAIL] /actions/0 I01 ({kind}) invalid: ['{field}']\n" in err
    assert SHA[:12] not in (out + err).lower()


@pytest.mark.parametrize("value", [None, 5, True, [SECRET], {"a": SECRET}], ids=["null", "int", "bool", "list", "object"])
@pytest.mark.parametrize("kind, field", TEXTS)
def test_a_text_expectation_that_is_no_string_is_reported(check, kind, field, value):
    doc = a_set("5", guarded(kind, **{field: value}))
    assert refused_by_both(doc)
    code, _, err = check(doc)
    assert code == 1
    assert f"[FAIL] /actions/0 I01 ({kind}) invalid: ['{field}']\n" in err


@pytest.mark.parametrize("kind, field", TEXTS)
def test_an_empty_text_stays_an_expectation(check, kind, field):
    doc = a_set("5", guarded(kind, **{field: ""}))
    assert not errors(doc, PRODUCER) and not errors(doc, VENDORED)
    code, _, err = check(doc)
    assert code == 0, err


@pytest.mark.parametrize("ident", [None, 5, [SECRET], {"a": SECRET}], ids=["null", "int", "list", "object"])
def test_an_id_that_is_no_string_is_reported(check, ident):
    """Also as the action another one names, and with a dependency of its own."""
    doc = a_set("5", link(1, id=ident, depends_on=["I02"], line_to_add=SECRET), link(2))
    assert refused_by_both(doc)
    code, _, err = check(without(doc) | {"actions": [doc["actions"][0], link(2, line_to_add="- [[B]]")]})
    assert code == 1
    assert "[FAIL] /actions/0 ? (link_to_moc) invalid: ['id']\n" in err


@pytest.mark.parametrize("declared", [3, "I02", None, {"I02": SECRET}, ["I01", 3], [None], [[SECRET]]],
                         ids=["int", "string", "null", "object", "int-inside", "null-inside", "list-inside"])
@pytest.mark.parametrize("kind", ["link_to_moc", "delete_source"])
def test_a_broken_dependency_field_is_reported(check, kind, declared):
    action = link(1, depends_on=declared, line_to_add=SECRET) if kind == "link_to_moc" else \
        guarded(kind, depends_on=declared)
    doc = a_set("5", action, move(2))
    assert refused_by_both(doc)
    code, _, err = check(doc)
    assert code == 1
    assert f"[FAIL] /actions/0 I01 ({kind}) invalid: ['depends_on']\n" in err


@pytest.mark.parametrize("version", [None, 5, "", "2", "6", "05", [SECRET], {"a": SECRET}, SECRET],
                         ids=["null", "int", "empty", "2", "6", "05", "list", "object", "text"])
def test_an_unknown_version_is_reported(check, version):
    doc = a_set(version, move(1))
    assert refused_by_both(doc)
    code, out, err = check(doc)
    assert code == 1
    assert "[FAIL] /schema_version not one of \"3\", \"4\", \"5\"\n" in err
    assert "schema_version: ?" in out


def test_a_missing_version_is_reported_and_the_actions_are_still_checked(check):
    code, _, err = check(without(a_set("5", without(move(1), "title")), "schema_version"))
    assert code == 1
    assert "[FAIL] /schema_version not one of" in err
    assert "/actions/0 I01 (move_note) missing: ['title']" in err


# ── Hashi's semanticChecks.ts, detail by detail ──────────────────────────────


def test_a_deletion_without_a_path_needs_no_hash(check):
    """An absent property never makes `onlyWhen` hold: only the path itself is missing."""
    code, _, err = check(a_set("5", without(guarded("delete_source"), "source_path", "expected_body_sha256")))
    assert code == 1
    assert "(delete_source) missing: ['source_path']\n" in err


@pytest.mark.parametrize("first, second, refused", [
    (move(1), guarded("delete_source", 1), False),
    (guarded("delete_source", 1), move(1), True),
], ids=["first-runs-earlier", "first-runs-later"])
def test_the_first_of_two_equal_ids_counts(check, first, second, refused):
    _, _, err = check(a_set("5", first, second, link(2, depends_on=["I01"])))
    assert ("/actions/2 I02 (link_to_moc) invalid: ['depends_on (I01 runs later)']" in err) is refused


@pytest.mark.parametrize("own, named, refused", [("I10", "I009", False), ("I009", "I10", True)],
                         ids=["named-runs-earlier", "named-runs-later"])
def test_zeros_before_the_number_do_not_change_the_order(check, own, named, refused):
    """Hashi compares the numbers: I009 runs before I10, although it has more digits."""
    doc = a_set("5", guarded("delete_source", id=own, depends_on=[named]),
                guarded("delete_source", id=named, source_path="Inbox/beta.md"))
    assert not errors(doc, PRODUCER) and not errors(doc, VENDORED)
    code, _, err = check(doc)
    assert code == (1 if refused else 0), err
    assert (f"[FAIL] /actions/0 {own} (delete_source) invalid: ['depends_on ({named} runs later)']\n" in err) is refused


def test_an_unknown_kind_is_named_with_its_position(check):
    code, _, err = check(a_set("5", move(1), {"id": "I02", "action": "fold_note"}))
    assert code == 1
    assert "[FAIL] /actions/1 I02 unknown kind: 'fold_note'\n" in err
