#!/usr/bin/env python3
# version: 0.1.0
"""test_052_review_records.py — the edges of what Tomo knows about a delivered review: a record from before the
update, one made from the document, and a set rewritten by hand (052 T5.0).

Each test falsifies the guard its name says; without it the review would be taken for finished, the run would
crash, or a second set would be written. All data is synthetic; every file goes to tmp_path.
"""
from __future__ import annotations

import json
import shutil

import pytest

from e2e_052_block_walk import K
from review_e2e_walk import INBOX
from test_052_review_keeps_approval import READABLE, apply_only, before_the_update, delivered, walk

__all__ = ["walk"]                                      # the fixture, used by name
STAGED = f"{INBOX}{K.period}.md"


def change_plan(w, change) -> None:
    path = w.stage(K.stem) / "meta.json"
    meta = json.loads(path.read_text(encoding="utf-8"))
    change(meta["delivered_plan"])
    path.write_text(json.dumps(meta), encoding="utf-8")


def applied_before_the_update(w) -> None:
    delivered(w)
    w.hashi_apply(K.stem)
    w.user_deletes(K.set_json, READABLE)
    before_the_update(w)


@pytest.mark.parametrize("change", [lambda plan: plan["sections"].pop(0), lambda plan: plan["place"].update(level=None)],
                         ids=["a section not on record", "no level on record"])
def test_what_an_old_record_does_not_say_is_never_taken_for_landed(walk, change):
    applied_before_the_update(walk)
    assert walk.status(K.stem)["state"] is None, "with the whole record it is finished"
    change_plan(walk, change)
    assert walk.status(K.stem)["state"] == "open"


def test_a_tomo_review_the_user_kept_is_not_looked_for(walk):
    walk.landed("v1")
    walk.user_edits("Group item v1", "Group item v1, my edit")
    walk.review("v2")
    assert walk.deliver(K.stem, "--section-choice", "tomo-review=keep")["status"] == "delivered"
    walk.hashi_apply(K.stem)
    walk.user_deletes(K.set_json, READABLE)
    before_the_update(walk)
    assert walk.listing() == []


@pytest.mark.parametrize("broken", [{}, {"content": None}], ids=["no content", "content is null"])
def test_a_set_broken_by_hand_does_not_stop_the_next_delivery(walk, broken):
    delivered(walk)
    apply_only(walk, "I01")
    doc = walk.set_json(K.stem)
    del doc["actions"][0]["content"]
    doc["actions"][0].update(broken)
    walk.vault.files[K.set_json] = json.dumps(doc).encode("utf-8")
    assert walk.deliver(K.stem)["status"] == "delivered"
    assert len(walk.set_json(K.stem)["actions"]) == 3, "the note still tells that the first one landed"


def test_a_lost_record_knows_whether_the_note_existed(walk):
    delivered(walk)
    shutil.rmtree(walk.stage(K.stem))
    walk.user_deletes(K.set_json, READABLE)
    assert "target_appeared" not in walk.preview(K.stem, "--doc-path", K.doc)


def test_a_lost_record_says_that_the_note_appeared_since(walk):
    note = walk.vault.files.pop(K.target)
    walk.review("v1")
    assert walk.deliver(K.stem)["mode"] == "new-note"
    shutil.rmtree(walk.stage(K.stem))
    walk.user_deletes(K.set_json, READABLE, STAGED)
    walk.vault.files[K.target] = note
    walk.vault._bump(K.target)
    assert walk.preview(K.stem, "--doc-path", K.doc)["target_appeared"] is True


@pytest.mark.parametrize("gone", [False, True], ids=["set there", "set deleted"])
def test_a_review_reported_without_a_record_gets_no_second_set(walk, gone):
    """`start` left a record that only says "reported": what the document says is added to it."""
    delivered(walk)
    walk.hashi_apply(K.stem)
    shutil.rmtree(walk.stage(K.stem))
    assert walk.listing() == [(K.stem, "applied")]
    if gone:
        walk.user_deletes(K.set_json, READABLE)
    before = dict(walk.vault.files)
    assert "set-exists" in walk.deliver(K.stem, "--doc-path", K.doc)["problems"] and walk.vault.files == before


def test_a_document_no_longer_marked_as_delivered_gets_no_second_set(walk):
    """Somebody changed the mark by hand: Tomo does not judge the note then and leaves the delivery closed."""
    delivered(walk)
    walk.user_deletes(K.set_json, READABLE)
    text = walk.doc(K.doc)
    assert text.count("state: approved") == 1
    walk.edit_document(K.doc, text.replace("state: approved", "state: pending-approval"))
    assert "set-exists" in walk.deliver(K.stem)["problems"] and K.set_json not in walk.vault.files
