#!/usr/bin/env python3
# version: 0.1.0
"""test_052_rebuild_review.py — how a delivered review whose set Hashi refuses is made again, as docs/release-notes.md
says it (052 T4.3).

A week was reviewed, applied, reviewed again and delivered by a Tomo from before the update: its set replaces Tomo's
earlier blocks without their fingerprint, and the instance has no record of the blocks it delivered. The scripts run
through `Walk`, called the way the periodic-review skill calls them. A mutation falsifies:

- the set is not refused: `test_hashi_refuses_the_set_from_before_the_update`;
- a review that is offered again by itself, so that the steps are not needed: `test_the_review_is_not_offered_again_*`;
- the new set refused or not applied, the question about the earlier blocks not asked, the old document lost:
  `test_the_steps_make_the_review_again`;
- the document replaced without a question when it stays in the inbox: `test_a_document_left_in_the_inbox_*`.

All data is synthetic; every file goes to tmp_path.
"""
from __future__ import annotations

import json

import jsonschema
import pytest

from e2e_046_sections_walk import proposals
from e2e_052_block_walk import LOG, BlockWalk, K, stops
from producer_sweep_kit import SCRIPTS

HASHI = json.loads((SCRIPTS.parent / "schemas" / "hashi-instructions.schema.json").read_text(encoding="utf-8"))
READABLE = K.set_json.replace(".json", ".md")
KEPT = "Archive/2026-W13 Review.md"
OWN = "A line of my own"


@pytest.fixture(params=[0, 1], ids=["nothing applied", "partly applied"])
def walk(tmp_path, monkeypatch, capsys, request):
    w = BlockWalk(tmp_path, monkeypatch, capsys, request.node.nodeid)
    w.setup_mapped(K)
    w.landed("v1")
    w.review("v2")
    w.edit(K, ("## Done\n", f"## Done\n- [x] {OWN}\n"))
    assert w.deliver(K.stem)["status"] == "delivered"
    doc = w.set_json(K.stem)
    for number, action in enumerate(doc["actions"]):
        action.pop("expected_block_sha256", None)
        if number < request.param:
            action["applied"] = True
    w.vault.files[K.set_json] = json.dumps(doc).encode("utf-8")
    LOG.unlink()
    return w


def refused(doc: dict) -> list[str]:
    return [e.message for e in jsonschema.Draft202012Validator(HASHI).iter_errors(doc)]


def test_hashi_refuses_the_set_from_before_the_update(walk):
    assert refused(walk.set_json(K.stem)) == ["'expected_block_sha256' is a required property"] * 3


def test_the_review_is_not_offered_again_once_its_set_is_deleted(walk):
    walk.user_deletes(K.set_json, READABLE)
    assert walk.listing() == []


def test_the_steps_make_the_review_again(walk):
    walk.user_deletes(K.set_json, READABLE)
    walk.vault.files[KEPT] = walk.vault.files.pop(K.doc)
    out = walk.start(K.period)
    assert out["open_reviews"] == [] and out["request"]["period"] == K.period
    assert walk.pass1(K.period, K.kind, proposals(K, "v3"))["status"] == "written"
    assert OWN in walk.doc(KEPT) and OWN not in walk.doc(K.doc), "the user copies their own lines over"
    walk.edit(K, ("## Done\n", f"## Done\n- [x] {OWN}\n"))
    walk.approve(K.doc)
    asked = stops(walk.preview(K.stem))
    assert asked == dict.fromkeys(["s1", "s2", "s3", "tomo-review"], ("block-edited", "unknown", ["keep", "replace"]))
    out = walk.deliver(K.stem, *(flag for key in asked for flag in ("--section-choice", f"{key}=replace")))
    assert out["status"] == "delivered"
    assert refused(walk.set_json(K.stem)) == []
    assert set(walk.hashi_apply(K.stem)) == {"applied"}
    assert walk.note.count("item v3") == 4 and "item v2" not in walk.note and OWN in walk.note
    assert walk.listing() == [(K.stem, "applied")]


def test_a_document_left_in_the_inbox_is_replaced_only_after_a_question(walk):
    walk.user_deletes(K.set_json, READABLE)
    out = walk.pass1(K.period, K.kind, proposals(K, "v3"))
    assert out["status"] == "refused" and out["problems"] == ["review-exists"] and OWN in walk.doc(K.doc)
    assert walk.replace(K.stem, "--confirm")["status"] == "replaced" and OWN not in walk.doc(K.doc)
