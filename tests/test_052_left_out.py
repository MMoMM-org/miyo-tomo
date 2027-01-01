"""test_052_left_out.py — the record of an action that was left out or replaced (052 T1.4).

SDD "Coverage check", CON-3; PRD F1-AC4. The record names the action, never what it would have
written: `cause` is a fixed token, and a rejected cause is not echoed. All data is synthetic.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tomo" / "scripts"))

from lib import left_out  # noqa: E402

NOTE = "Atlas/202 Notes/Filed.md"


def test_record_names_id_kind_note_field_and_cause():
    assert left_out.record("add_relationship", NOTE, "up::", "no-certain-place", "I07") == {
        "id": "I07", "kind": "add_relationship", "note": NOTE, "field": "up::", "cause": "no-certain-place"}


def test_record_keeps_the_keys_when_there_is_no_id_or_field():
    assert left_out.record("delete_source", NOTE, None, "no_baseline", None) == {
        "id": None, "kind": "delete_source", "note": NOTE, "field": None, "cause": "no_baseline"}


def test_record_names_the_kind_that_took_its_place():
    entry = left_out.record("add_relationship", NOTE, "up::", "line-missing", "I07", replaced_by="insert_under_marker")
    assert entry["replaced_by"] == "insert_under_marker"
    assert json.loads(json.dumps(entry)) == entry


@pytest.mark.parametrize("cause", ["", "the line is gone", "up:: [[Secret]]", "gone\n", "Gone", None])
def test_a_cause_that_is_no_token_is_refused_without_repeating_it(cause):
    with pytest.raises(ValueError) as error:
        left_out.record("add_relationship", NOTE, "up::", cause, "I07")
    if cause:
        assert cause.strip() not in str(error.value)
