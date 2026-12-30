#!/usr/bin/env python3
# version: 0.2.0
"""test_052_approved_groups_record.py — the groups kept per run, and which of them a document is given (spec 052 T5.5).

`approved_groups` alone; whole runs are in `test_052_approved_groups.py`. All data is invented; every file goes to tmp_path.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from tagged_notes_kit import A, INBOX, LOG, ONE, ROWS, TWO, reducer

from lib import approved_groups, guard_state  # noqa: E402
from lib.tag_handler_doc import shown_groups  # noqa: E402

GROUP = {"handler": "log", "target_path": LOG, "marker": "## Captures", "composed_block": "- x", "source_paths": [A]}


def stored(tmp_path: Path) -> dict:
    return json.loads((tmp_path / "tag-handler-runs.json").read_text(encoding="utf-8"))["runs"]


def test_a_run_goes_after_180_days(tmp_path, monkeypatch):
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    for days, run_id in ((0, ONE), (180, TWO), (181, "three")):
        monkeypatch.setattr(approved_groups, "_utc_now", lambda now=start + timedelta(days=days): now)
        approved_groups.remember(tmp_path, run_id, [GROUP])
    assert list(stored(tmp_path)) == [TWO, "three"] and stored(tmp_path)[TWO]["groups"] == [GROUP]


def test_a_run_without_groups_writes_nothing_and_takes_its_own_back(tmp_path):
    approved_groups.remember(tmp_path, ONE, [])
    assert not (tmp_path / "tag-handler-runs.json").exists()
    approved_groups.remember(tmp_path, ONE, [GROUP])
    approved_groups.remember(tmp_path, TWO, [GROUP])
    approved_groups.remember(tmp_path, ONE, [])
    assert list(stored(tmp_path)) == [TWO]


SHOWN = {"group_id": "th-log-efforts-log-md", "approved": True, "keep_source": False, "handler": "log", "target_path": LOG,
         "marker": "## Captures", "source_paths": [A]}
UNKNOWN = {"handler": "log", "target_path": LOG, "marker": "## Captures", "source_paths": [A]}


@pytest.mark.parametrize("text", ['{"private-Lamp', "[]", '{"version": 1, "runs": []}', '{"version": 2, "runs": {}}', None,
                                  json.dumps({"version": 1, "runs": {ONE: {"groups": "x"}}}),
                                  json.dumps({"version": 1, "runs": {ONE: {"groups": [5, None]}}})])
def test_a_damaged_record_is_no_text(tmp_path, text, capsys):
    if text is not None:
        (tmp_path / "tag-handler-runs.json").write_text(text, encoding="utf-8")
    found = approved_groups.of_document([SHOWN], [ONE], tmp_path / "suggestions-doc.json")
    assert found["tag_handler_groups"] == [UNKNOWN]
    approved_groups.remember(tmp_path, TWO, [GROUP])
    assert stored(tmp_path)[TWO]["groups"] == [GROUP]
    assert "private-" not in capsys.readouterr().err


def test_of_a_text_that_is_gone_a_source_the_user_keeps_is_not_named(tmp_path):
    """Also when the user renamed the note since: then the id is another one, and the choice cannot be found by it."""
    found = approved_groups.of_document([{**SHOWN, "target_path": "New.md", "keep_source": True}], [ONE], tmp_path / "x.json")
    assert found == {"approved_tag_handler_group_ids": ["th-log-new-md"],
                     "tag_handler_groups": [{**UNKNOWN, "target_path": "New.md", "source_paths": []}]}


def test_a_record_that_cannot_be_read_is_left_as_it_is(tmp_path, monkeypatch):
    approved_groups.remember(tmp_path, ONE, [GROUP])
    before = stored(tmp_path)
    monkeypatch.setattr(guard_state, "load", lambda *_args: None)
    approved_groups.remember(tmp_path, TWO, [GROUP])
    assert stored(tmp_path) == before
    assert approved_groups.of_document([SHOWN], [ONE], tmp_path / "x.json")["tag_handler_groups"] == [UNKNOWN]


TWIN = "Efforts-Log.md"                # gives the same id as LOG


@pytest.mark.parametrize("shown, texts", [
    ([(LOG, True), (TWIN, True)], ["log", "twin"]), ([(LOG, False), (TWIN, True)], ["twin"]),
    ([(TWIN, True), (LOG, False)], ["twin"]), ([(TWIN, True)], ["twin"]), ([(LOG, True)], ["log"]),
    ([("Moved.md", True), (TWIN, False)], ["log"]), ([("Moved.md", True)], [None]), ([(LOG, True), (TWIN, False), (LOG, True)], ["log"]),
], ids=["both", "the second", "the second, moved up", "the first deleted", "the second deleted", "the note renamed", "cannot be told",
        "a block copied"])
def test_two_groups_with_one_id_go_by_their_note_and_then_by_their_order(tmp_path, shown, texts):
    approved_groups.remember(tmp_path, ONE, [{**GROUP, "composed_block": "log"}, {**GROUP, "target_path": TWIN, "composed_block": "twin"}])
    page = [{**SHOWN, "target_path": target, "approved": approved} for target, approved in shown]
    found = approved_groups.of_document(page, [ONE], tmp_path / "suggestions-doc.json")
    assert [group.get("composed_block") for group in found["tag_handler_groups"]] == texts
    assert len(found["approved_tag_handler_group_ids"]) == len(texts)


def test_a_document_without_groups_adds_nothing_and_one_with_all_declined_says_so(tmp_path):
    assert approved_groups.of_document([], [ONE], tmp_path / "x.json") == {}
    assert approved_groups.of_document([{**SHOWN, "approved": False}], [ONE], tmp_path / "x.json") == {
        "approved_tag_handler_group_ids": [], "tag_handler_groups": []}


@pytest.mark.parametrize("name", ["Lamp", "Größe", "a, b", "x (y)"])
def test_the_document_tells_the_same_about_a_group_as_the_json_file(name):
    """So that both ways lead to the same lines. The text of the group can hold lines like those of the renderer."""
    text = "**Target:** [[Elsewhere]]\n**Handler:** `x`\n**Marker:** `y`\n**Sources (1):** [[z]]\n\n## Suggestions\n\n- [ ] Approve\n"
    group = {**GROUP, "source_paths": [f"{INBOX}{name}.md", f"{INBOX}sub/{name}.md"], "composed_block": text}
    page = reducer.render_tag_handler_updates_block([group, {**GROUP, "handler": "rows", "target_path": ROWS, "composed_block": text}])
    wire = [{**SHOWN, "source_paths": group["source_paths"]}, {
        **SHOWN, "group_id": "th-rows-efforts-rows-md", "handler": "rows", "target_path": ROWS}]
    assert shown_groups(page) == wire
