#!/usr/bin/env python3
# version: 0.1.0
"""test_052_review_third_delivery.py — what an earlier set finished is not forgotten when the next one is written over
it, and a review whose record is lost is delivered again from its document (052 T5.0, second round).

A mutation falsifies:

- the finished blocks of a set not carried over, or lost when the delivery breaks off: `test_a_third_delivery_*`;
- an older finished text counting besides the last one: `test_a_text_changed_back_*`;
- the note's own evidence not carried over: `test_a_block_found_in_the_note_*`;
- a new Pass 1 that keeps the old decisions: `test_a_new_pass_1_*`;
- the record not made from the document, or made from another one: `test_a_lost_record_*`, `test_a_foreign_*`.

All data is synthetic; every file goes to tmp_path.
"""
from __future__ import annotations

import json
import shutil

import pytest

from e2e_052_block_walk import K, modes, stops
from lib.kado_client import KadoError
from review_e2e_walk import INBOX
from test_052_review_keeps_approval import READABLE, apply_only, contents, delivered, walk

__all__ = ["walk"]                                      # the fixture, used by name
MOVED = f"{INBOX}My week.md"


def again(w, *flags: str) -> None:
    out = w.deliver(K.stem, *flags)
    assert out["status"] in ("delivered", "resumed"), out


def remove_block(w, key: str) -> None:
    start, end = w.note.index(f"%% tomo:{key} "), w.note.index(f"%% /tomo:{key} ")
    w.edit_document(K.target, w.note[:start] + w.note[w.note.index("\n", end) + 1:])


def sent(w) -> set[str]:
    return {name for name in ("Wins", "Lessons", "Next", "Group") if any(f"{name} item v2" in c for c in contents(w))}


@pytest.fixture(params=[None, ("write_file", K.set_json), ("write_note", READABLE)],
                ids=["straight", "stopped at the set", "stopped at the readable"])
def second(walk, request):
    """v2: Wins applied, Lessons dropped, Next and "Tomo Review" waiting; delivered again, perhaps with a stop."""
    delivered(walk)
    apply_only(walk, "I01", dropped=("I02",))
    if request.param:
        walk.vault.fail[request.param] = KadoError("503")
        assert walk.deliver(K.stem)["status"] == "stopped"
        del walk.vault.fail[request.param]
    again(walk)
    assert sent(walk) == {"Next", "Group"}
    apply_only(walk, "I01")                             # Next lands, "Tomo Review" still waits
    return walk


def test_a_third_delivery_leaves_out_what_was_dropped(second):
    again(second)
    assert sent(second) == {"Group"}


def test_a_third_delivery_leaves_out_an_applied_block_the_user_removed(second):
    remove_block(second, "s1")
    again(second)
    assert sent(second) == {"Group"}


def test_a_third_delivery_asks_nothing_about_an_applied_block_edited_since(second):
    second.user_edits("Wins item v2", "Wins item v2, my edit")
    assert stops(second.preview(K.stem)) == {}
    again(second)
    assert sent(second) == {"Group"} and "my edit" in second.note


def test_a_third_delivery_sends_a_dropped_text_the_user_changed(second):
    second.edit(K, ("Lessons item v2", "Lessons item v2, better"))
    again(second)
    assert sent(second) == {"Lessons", "Group"} and "Lessons item v2, better" in contents(second)[0]


def test_a_text_changed_back_to_one_applied_earlier_lands(second):
    second.edit(K, ("Wins item v2", "Wins item v2, better"))
    again(second)
    apply_only(second, "I01")
    assert "Wins item v2, better" in second.note
    second.edit(K, ("Wins item v2, better", "Wins item v2"))
    assert modes(second.preview(K.stem))["s1"] == "replace"


def test_a_block_found_in_the_note_is_finished_for_good(walk):
    """The set that applied it is gone, so only the note told; the next set takes that over."""
    delivered(walk)
    apply_only(walk, "I01")
    walk.user_deletes(K.set_json, READABLE)
    again(walk)
    apply_only(walk, "I01")
    remove_block(walk, "s1")
    again(walk)
    assert "Wins" not in sent(walk)


def test_a_new_pass_1_starts_without_the_old_decisions(second):
    assert set(second.meta(K.stem)["finished_blocks"]) == {"s1", "s2"}
    second.review("v2")
    assert "finished_blocks" not in second.meta(K.stem)
    assert modes(second.preview(K.stem))["s2"] == "replace"


# ── meta.json is lost ────────────────────────────────────────────────────────


def lost(w, *gone: str) -> str:
    """The stage was cleaned, the document renamed; returns the path the listing gives."""
    shutil.rmtree(w.stage(K.stem))
    w.user_deletes(*gone)
    w.vault.files[MOVED] = w.vault.files.pop(K.doc)
    w.vault._bump(MOVED)
    [found] = w.start()["open_reviews"]
    assert found["doc_path"] == MOVED
    return found["state"]


@pytest.mark.parametrize("left", [(), (READABLE,)], ids=["both deleted", "readable left"])
def test_a_lost_record_is_made_again_from_the_document(walk, left):
    delivered(walk)
    assert lost(walk, *{K.set_json, READABLE} - set(left)) == "failed-delivery"
    assert walk.deliver(K.stem)["status"] == "not-found"
    again(walk, "--doc-path", MOVED)
    assert sent(walk) == {"Wins", "Lessons", "Next", "Group"} and walk.meta(K.stem)["doc_path"] == MOVED
    assert set(walk.hashi_apply(K.stem)) == {"applied"} and walk.listing() == [(K.stem, "applied")]


def test_a_lost_record_beside_a_partly_applied_set_is_continued(walk):
    delivered(walk)
    apply_only(walk, "I01", dropped=("I02",))
    assert lost(walk) == "open"
    parsed = walk.run("review-doc", "parse", "--stem", K.stem, "--doc-path", MOVED)
    assert (parsed["status"], parsed["approved"], parsed["warnings"]) == ("ok", True, [])
    assert set(parsed["section_counts"]) == {"s1", "s2", "s3"}
    assert walk.preview(K.stem, "--doc-path", MOVED)["problems"] == []
    assert not walk.stage(K.stem).exists(), "a preview writes nothing"
    again(walk, "--doc-path", MOVED)
    assert sent(walk) == {"Next", "Group"}


def test_a_lost_record_of_an_applied_review_writes_nothing_twice(walk):
    delivered(walk)
    walk.hashi_apply(K.stem)
    lost(walk, K.set_json, READABLE)
    assert walk.deliver(K.stem, "--doc-path", MOVED)["problems"] == ["nothing-left"]


def test_a_lost_record_beside_a_waiting_set_leaves_it_alone(walk):
    delivered(walk)
    before = walk.vault.files[K.set_json]
    assert lost(walk) == "delivered"
    assert walk.deliver(K.stem, "--doc-path", MOVED)["problems"] == ["set-exists"]
    assert walk.vault.files[K.set_json] == before


def test_a_lost_record_reported_as_applied_stays_finished_when_the_set_goes(walk):
    delivered(walk)
    walk.hashi_apply(K.stem)
    assert lost(walk) == "applied"
    walk.user_deletes(K.set_json, READABLE)
    assert walk.start()["open_reviews"] == []


def test_a_renamed_document_is_found_through_the_listing(walk):
    delivered(walk)
    walk.user_deletes(K.set_json, READABLE)
    walk.vault.files[MOVED] = walk.vault.files.pop(K.doc)
    walk.vault._bump(MOVED)
    again(walk, "--doc-path", MOVED)
    assert walk.meta(K.stem)["doc_path"] == MOVED


@pytest.mark.parametrize("change", [("2026-W13_review", "2026-W12_review"), ("doc_type: review", "doc_type: source")],
                         ids=["another review", "no review"])
@pytest.mark.parametrize("record", ["kept", "lost"])
def test_a_foreign_document_is_not_taken(walk, change, record):
    delivered(walk)
    walk.user_deletes(K.set_json, READABLE)
    if record == "lost":
        shutil.rmtree(walk.stage(K.stem))
    text = walk.doc(K.doc)
    assert change[0] in text
    walk.vault.files[MOVED] = text.replace(*change)
    walk.vault._bump(MOVED)
    before = dict(walk.vault.files)
    out = walk.deliver(K.stem, "--doc-path", MOVED)
    assert out == {"status": "not-found", "stem": K.stem, "doc_path": MOVED} and walk.vault.files == before


def test_the_finished_blocks_are_recorded_as_hashes(second):
    values = json.loads((second.stage(K.stem) / "meta.json").read_text(encoding="utf-8"))["finished_blocks"].values()
    assert all(len(v) == 64 for v in values)


def test_a_drop_without_a_record_ends_with_discard(walk):
    """Step 9 for a `failed-delivery` entry: `drop` finds nothing to withdraw, `discard` ends the offer."""
    delivered(walk)
    assert lost(walk, K.set_json, READABLE) == "failed-delivery"
    assert walk.drop(K.stem)["status"] == "dropped"
    assert walk.listing() == [(K.stem, "failed-delivery")]
    assert walk.run("review-doc", "discard", "--stem", K.stem, "--doc-path", MOVED)["status"] == "discarded"
    assert walk.listing() == []
