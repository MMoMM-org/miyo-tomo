#!/usr/bin/env python3
# version: 0.1.0
"""test_052_merged_and_replaced.py — a change made by another action counts only when that action makes it (052 T2.4).

PRD F1-AC5, F2-AC8; SDD "Coverage check", ADR-7. An insert covers the line whose marker it checks for, and one action
covers one change. What waits for a merged change waits for the action that makes it. The sets come from the real
renderer; `producer` stands in for the builders that merge and replace in phase 3.

All data is synthetic; every file goes to tmp_path.
"""
from __future__ import annotations

import copy

import pytest

from test_052_certain_deletions_pass2 import INBOX, BODY, NOTE, item, pass2  # noqa: F401
from test_052_withdrawal_and_coverage import (  # noqa: F401
    EXTENSION, GARDEN, GROUP, INSERT, VAULT, WALK, audit, kinds, leaves_out, producer, trackers, vault)

from lib import left_out  # noqa: E402
from lib.render_dependents import withdraw_dependents  # noqa: E402


# ── A replacement ────────────────────────────────────────────────────────────


def test_an_unrelated_insert_does_not_stand_for_a_missing_line(pass2, producer, tmp_path):  # noqa: F811
    """The handler writes into the same note. Its insert is one approved change, the missing line another."""
    producer(leaves_out("add_relationship", "line-missing", replacement=INSERT))
    result = pass2([EXTENSION], groups=[{**GROUP, "target_path": WALK}], notes={**VAULT, f"{INBOX}Other.md": BODY})
    assert result.audit.returncode == 0, result.audit.stdout
    doc = result.doc
    doc["actions"] = [a for a in doc["actions"] if a.get("expected_absent_marker") is None]
    doc["action_count"] = len(doc["actions"])
    assert [a["action"] for a in doc["actions"]].count("insert_under_marker") == 1
    rc, out = audit(tmp_path, doc)
    assert rc == 1 and "its replacement insert_under_marker is not in the set" in out


def test_a_replacement_for_another_marker_does_not_count(pass2, producer, tmp_path):  # noqa: F811
    producer(leaves_out("add_relationship", "line-missing", replacement=INSERT))
    result = pass2([EXTENSION], notes=VAULT)
    next(a for a in result.doc["actions"] if a["action"] == "insert_under_marker")["expected_absent_marker"] = "related::"
    assert audit(tmp_path, result.doc)[0] == 1


def test_one_insert_stands_for_one_garden_fix(pass2, producer, tmp_path):  # noqa: F811
    def once(actions, records):
        for gone in [a for a in actions if a["action"] == "add_relationship"]:
            actions.remove(gone)
            records.append(left_out.from_action(gone, "line-missing", "insert_under_marker"))
        actions.append({**INSERT, "id": "I90", "applied": False})
    producer(once, "build_garden_audit_actions")
    result = pass2([GARDEN[1], {**GARDEN[1], "id": "G9"}], notes=VAULT, upstream="garden-audit")
    assert result.audit.returncode == 1
    assert result.audit.stdout.count("its replacement insert_under_marker is not in the set") == 1


# ── A merged change ──────────────────────────────────────────────────────────


def merges(actions, records):
    """A producer that joins two trackers and leaves `depends_on` alone."""
    first, second = [a for a in actions if a["action"] == "update_tracker"]
    actions.remove(second)
    records.append(left_out.from_action(second, left_out.MERGED, merged_into=first["id"]))


def test_what_waits_for_a_merged_change_waits_for_the_one_that_makes_it(pass2, producer):  # noqa: F811
    producer(merges)
    result = pass2([], trackers(("Sleep", "6"), ("Sleep", "6")))
    assert kinds(result) == ["update_tracker", "delete_source"]
    tracker, deletion = result.doc["actions"]
    assert deletion["depends_on"] == [tracker["id"]]
    assert result.relay == [] and result.audit.returncode == 0, result.audit.stdout


def test_a_merged_change_goes_with_the_action_that_was_to_make_it(pass2, producer):  # noqa: F811
    producer(merges)
    result = pass2([item()], trackers(("Sleep", "6"), ("Sleep", "6"), date="2026-12-26"))
    assert kinds(result) == ["move_note"]
    assert result.audit.returncode == 0, result.audit.stdout
    assert "- ⚠️ **Not changed:** `Sleep` in [[2026-12-26]] — there is no daily note for this day" in result.relay


def test_a_merged_record_names_the_action_that_makes_the_change():
    with pytest.raises(ValueError, match="merged_into"):
        left_out.record("update_tracker", WALK, "Sleep", left_out.MERGED, "I02")
    with pytest.raises(ValueError, match="merged_into"):
        left_out.record("update_tracker", WALK, "Sleep", "two-values", "I02", merged_into="I01")


def test_a_chain_of_merges_ends_at_the_action_in_the_set():
    actions = [{"id": "I01", "action": "update_tracker"},
               {"id": "I04", "action": "delete_source", "source_path": NOTE, "depends_on": ["I03", "I01", "I02"]}]
    before = copy.deepcopy(actions)
    records = [left_out.record("update_tracker", WALK, "Sleep", left_out.MERGED, i, merged_into=to)
               for i, to in (("I03", "I02"), ("I02", "I01"))]
    kept, deletions, causes = withdraw_dependents(actions, [], records)
    assert kept[1]["depends_on"] == ["I01"] and deletions == [] and causes == {}
    assert actions == before and [r["merged_into"] for r in records] == ["I01", "I01"]


def test_a_merged_change_takes_the_cause_of_the_one_left_out():
    deletion = {"id": "I04", "action": "delete_source", "source_path": NOTE, "depends_on": ["I02"]}
    records = [left_out.record("update_tracker", WALK, "Sleep", left_out.MERGED, "I02", merged_into="I01"),
               left_out.record("update_tracker", WALK, "Sleep", "value-since-entered", "I01")]
    kept, deletions, _causes = withdraw_dependents([deletion], [], records)
    assert kept == [] and len(deletions) == 1
    assert [r["cause"] for r in records] == ["value-since-entered"] * 2 and "merged_into" not in records[0]
