#!/usr/bin/env python3
# version: 0.2.0
"""test_052_rebuild_review.py — how a delivered review whose set Hashi refuses is made again, as docs/release-notes.md
says it (052 T4.3).

A week was reviewed, applied, reviewed again and delivered by a Tomo from before the update: its set replaces Tomo's
earlier blocks without their fingerprint, and the instance has no record of the blocks it delivered. The scripts run
through `Walk`, called the way the periodic-review skill calls them. A mutation falsifies:

- the set is not refused: `test_hashi_refuses_the_set_from_before_the_update`;
- the review not offered again, the new set refused or not applied, the question about the earlier blocks not asked, the
  user's own line lost: `test_the_steps_build_the_set_again_from_the_edited_document`;
- the step that deletes the set left out: `test_the_set_from_before_the_update_waits_*`.

All data is synthetic; every file goes to tmp_path.
"""
from __future__ import annotations

import json

import jsonschema
import pytest

from e2e_052_block_walk import LOG, BlockWalk, K, stops
from producer_sweep_kit import SCRIPTS

HASHI = json.loads((SCRIPTS.parent / "schemas" / "hashi-instructions.schema.json").read_text(encoding="utf-8"))
READABLE = K.set_json.replace(".json", ".md")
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


def test_the_steps_build_the_set_again_from_the_edited_document(walk):
    walk.user_deletes(K.set_json, READABLE)
    [offered] = walk.start()["open_reviews"]
    assert (offered["stem"], offered["state"], offered["delivered_before"]) == (K.stem, "open", True)
    asked = stops(walk.preview(K.stem))
    assert asked == dict.fromkeys(["s1", "s2", "s3", "tomo-review"], ("block-edited", "unknown", ["keep", "replace"]))
    out = walk.deliver(K.stem, *(flag for key in asked for flag in ("--section-choice", f"{key}=replace")))
    assert out["status"] == "delivered"
    assert refused(walk.set_json(K.stem)) == []
    assert set(walk.hashi_apply(K.stem)) == {"applied"}
    assert walk.note.count("item v2") == 4 and "item v1" not in walk.note and OWN in walk.note
    assert walk.listing() == [(K.stem, "applied")]


def test_the_set_from_before_the_update_waits_until_the_user_deletes_it(walk, request):
    """Step 1 is needed: Tomo cannot know that Hashi refuses the set. One with an applied change is open already."""
    partly = "partly" in request.node.name
    assert walk.listing() == [(K.stem, "open" if partly else "delivered")]
