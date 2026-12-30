#!/usr/bin/env python3
# version: 0.2.0
"""test_052_review_keeps_approval.py — a delivered review whose set is gone or partly applied is delivered again from
the document as the user edited it (052 T5.0, PRD F7-AC5).

The scripts run through `BlockWalk`, called the way the periodic-review skill calls them. A mutation falsifies:

- a deleted set taken for an applied one: `test_a_set_deleted_before_it_was_applied_*`;
- the note not compared, or compared again on every start: `test_an_applied_set_that_was_deleted_*`;
- a complete delivery refused `set-exists` over its own partly applied set, or a finished change written again:
  `test_a_partly_applied_*`, `test_a_dropped_change_*`, `test_a_removed_block_*`;
- a set that still waits written over: `test_a_set_that_waits_*`;
- the staged new note never, or always, replaced: `test_a_new_note_*`;
- a question left open that another answer settled: `test_an_answer_that_finishes_*`;
- the new delivery not resumable: `test_a_new_delivery_that_stops_*`.

All data is synthetic; every file goes to tmp_path.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from e2e_052_block_walk import LOG, BlockWalk, K, modes, stops
from lib.kado_client import KadoError
from review_e2e_walk import INBOX

READABLE = K.set_json.replace(".json", ".md")
STAGED = f"{INBOX}{K.period}.md"
OWN = "A line of my own"
ALL = {"s1": "replace", "s2": "replace", "s3": "replace"}
RECORDED = ("delivered_blocks", "delivered_notes")


@pytest.fixture
def walk(tmp_path, monkeypatch, capsys, request):
    w = BlockWalk(tmp_path, monkeypatch, capsys, request.node.nodeid)
    w.setup_mapped(K)
    return w


def delivered(w: BlockWalk) -> BlockWalk:
    """v1 is in the note; v2 is approved with a line of the user's and delivered."""
    w.landed("v1")
    w.review("v2")
    w.edit(K, ("## Done\n", f"## Done\n- [x] {OWN}\n"))
    assert w.deliver(K.stem)["status"] == "delivered"
    return w


def before_the_update(w: BlockWalk) -> None:
    """What a Tomo from before this version left: no record of the blocks."""
    path = w.stage(K.stem) / "meta.json"
    meta = {k: v for k, v in w.meta(K.stem).items() if k not in RECORDED}
    path.write_text(json.dumps(meta), encoding="utf-8")
    LOG.unlink(missing_ok=True)


def apply_only(w: BlockWalk, *ids: str, dropped: tuple = ()) -> None:
    """Hashi applies `ids` and drops `dropped`; the others stay as Hashi leaves a refused action."""
    whole = w.set_json(K.stem)
    w.vault.files[K.set_json] = json.dumps(
        {**whole, "actions": [a for a in whole["actions"] if a["id"] in ids]}).encode("utf-8")
    assert set(w.hashi_apply(K.stem)) == {"applied"}
    marks = {**dict.fromkeys(ids, "applied"), **dict.fromkeys(dropped, "dropped")}
    for action in whole["actions"]:
        if action["id"] in marks:
            action[marks[action["id"]]] = True
    w.vault.files[K.set_json] = json.dumps(whole).encode("utf-8")
    w.vault._bump(K.set_json)


def entry(w: BlockWalk) -> dict:
    [found] = w.start()["open_reviews"]
    return found


def contents(w: BlockWalk) -> list[str]:
    return [a["content"] for a in w.set_json(K.stem)["actions"]]


# ── (a) the set is gone ──────────────────────────────────────────────────────


@pytest.mark.parametrize("old", [False, True], ids=["recorded", "before the update"])
@pytest.mark.parametrize("left", [(), (READABLE,)], ids=["both deleted", "readable left"])
def test_a_set_deleted_before_it_was_applied_is_built_again_from_the_document(walk, old, left):
    delivered(walk)
    if old:
        before_the_update(walk)
    walk.user_deletes(*{K.set_json, READABLE} - set(left))
    assert (entry(walk)["state"], entry(walk)["delivered_before"]) == ("open", True)
    assert walk.status(K.stem)["state"] == "open"
    walk.edit(K, (OWN, f"{OWN}, changed"))
    flags = [f for key in stops(walk.preview(K.stem)) for f in ("--section-choice", f"{key}=replace")]
    assert bool(flags) is old, "only without a record are the earlier blocks asked about"
    assert walk.deliver(K.stem, *flags)["status"] == "delivered"
    assert walk.listing() == [(K.stem, "delivered")]
    assert "item v2" not in walk.note and set(walk.hashi_apply(K.stem)) == {"applied"}
    assert walk.note.count("item v2") == 4 and f"{OWN}, changed" in walk.note and "item v1" not in walk.note
    assert walk.listing() == [(K.stem, "applied")] and walk.listing() == []


@pytest.mark.parametrize("old", [False, True], ids=["recorded", "before the update"])
def test_an_applied_set_that_was_deleted_stays_finished(walk, old):
    delivered(walk)
    if old:
        before_the_update(walk)
    walk.hashi_apply(K.stem)
    walk.user_deletes(K.set_json, READABLE)
    assert walk.status(K.stem)["state"] is None and walk.listing() == []
    walk.user_edits("Group item v2", "Group item v2, done since")
    assert walk.listing() == [], "known as finished, so a later edit in the note asks nothing"
    assert "set-exists" in walk.deliver(K.stem)["problems"]


def test_a_set_reported_as_applied_stays_finished_whatever_the_note_holds(walk):
    delivered(walk)
    walk.hashi_apply(K.stem)
    assert walk.listing() == [(K.stem, "applied")]
    walk.user_deletes(K.set_json, READABLE)
    walk.user_edits("Group item v2", "something else")
    assert walk.listing() == []


def test_a_block_edited_before_the_applied_set_was_deleted_asks_once_and_loses_nothing(walk):
    delivered(walk)
    walk.hashi_apply(K.stem)
    walk.user_edits("Wins item v2", "Wins item v2, my edit")
    walk.user_deletes(K.set_json, READABLE)
    assert entry(walk)["delivered_before"] is True
    out = walk.preview(K.stem)
    assert stops(out) == {"s1": ("block-edited", "edited", ["keep", "replace"])}
    assert modes(out) == {**dict.fromkeys(ALL, "done"), "s1": "edited", "tomo-review": "done"}
    kept = walk.preview(K.stem, "--section-choice", "s1=keep")
    assert kept["problems"] == ["nothing-left"]
    assert walk.run("review-doc", "discard", "--stem", K.stem, "--doc-path", K.doc)["status"] == "discarded"
    assert walk.listing() == [] and "my edit" in walk.note


def test_what_was_applied_before_the_set_was_deleted_is_not_written_again(walk):
    delivered(walk)
    apply_only(walk, "I01", "I04")
    walk.user_deletes(K.set_json, READABLE)
    assert walk.preview(K.stem)["problems"] == []
    assert walk.deliver(K.stem)["status"] == "delivered"
    assert ["Lessons item v2" in c or "Next item v2" in c for c in contents(walk)] == [True, True]


# ── (b) the set is partly applied ────────────────────────────────────────────


def test_a_partly_applied_set_is_continued_with_what_is_missing(walk):
    delivered(walk)
    apply_only(walk, "I01", "I04")
    walk.user_edits("Wins item v2", "Wins item v2, my edit")
    assert (entry(walk)["state"], entry(walk)["delivered_before"]) == ("open", True)
    out = walk.preview(K.stem)
    assert out["problems"] == [] and out["resume"] is False
    assert modes(out) == {**ALL, "s1": "done", "tomo-review": "done"}
    assert walk.deliver(K.stem)["status"] == "delivered"
    new = walk.set_json(K.stem)
    assert [a["id"] for a in new["actions"]] == ["I01", "I02"]
    assert not any(a.get("applied") for a in new["actions"])
    assert set(walk.hashi_apply(K.stem)) == {"applied"}
    assert walk.note.count("item v2") == 4 and "item v1" not in walk.note and "my edit" in walk.note
    assert walk.note.count(OWN) == 1
    assert walk.listing() == [(K.stem, "applied")]


def test_a_block_edited_after_delivery_is_asked_about(walk):
    delivered(walk)
    walk.user_edits("Wins item v1", "Wins item v1, my edit")
    apply_only(walk, "I02", "I03", "I04")
    asked = stops(walk.preview(K.stem))
    assert asked == {"s1": ("block-edited", "edited", ["keep", "replace"])}
    assert walk.deliver(K.stem)["problems"] == ["block-edited"]
    assert walk.deliver(K.stem, "--section-choice", "s1=replace")["status"] == "delivered"
    assert len(contents(walk)) == 1 and "Wins item v2" in contents(walk)[0]


def test_an_applied_section_whose_text_the_user_changed_in_the_document_lands_again(walk):
    delivered(walk)
    apply_only(walk, "I01", "I02")
    walk.edit(K, ("Wins item v2", "Wins item v2, better"))
    assert modes(walk.preview(K.stem)) == {**ALL, "s2": "done"}


def test_a_dropped_change_stays_dropped(walk):
    delivered(walk)
    apply_only(walk, "I01", dropped=("I02",))
    assert walk.deliver(K.stem)["status"] == "delivered"
    assert not any("Lessons" in c for c in contents(walk)) and len(contents(walk)) == 2


def test_a_removed_block_that_was_applied_stays_removed(walk):
    walk.review("v1")
    assert walk.deliver(K.stem)["status"] == "delivered"
    apply_only(walk, "I01")
    start = walk.note.index("%% tomo:s1 ")
    end = walk.note.index("%% /tomo:s1 ")
    walk.edit_document(K.target, walk.note[:start] + walk.note[walk.note.index("\n", end) + 1:])
    assert walk.deliver(K.stem)["status"] == "delivered"
    assert not any("Wins" in c for c in contents(walk)) and len(contents(walk)) == 3


def test_the_rest_carried_out_by_hand_leaves_nothing_to_deliver(walk):
    delivered(walk)
    whole = walk.vault.files[K.set_json]
    walk.hashi_apply(K.stem)
    half = json.loads(whole)
    half["actions"][0]["applied"] = True
    walk.vault.files[K.set_json] = json.dumps(half).encode("utf-8")
    before = dict(walk.vault.files)
    out = walk.deliver(K.stem)
    assert (out["status"], out["problems"]) == ("refused", ["nothing-left"]) and walk.vault.files == before


def test_an_answer_that_finishes_the_tomo_review_settles_its_own_question(walk):
    """The Lessons went into "Tomo Review", which was applied and then edited: once they go there again, it is finished."""
    walk.edit_document(K.target, walk.note.replace("## Lessons\n", "## Other\n"))
    walk.review("v1")
    assert walk.deliver(K.stem, "--section-choice", "s2=review")["status"] == "delivered"
    apply_only(walk, "I01", "I03")
    walk.user_edits("Group item v1", "Group item v1, my edit")
    assert set(stops(walk.preview(K.stem))) == {"s2", "tomo-review"}
    flags = ("--section-choice", "s2=review", "--section-choice", "tomo-review=keep")
    out = walk.preview(K.stem, *flags)
    assert out["problems"] == [] and modes(out)["tomo-review"] == "done"
    assert walk.deliver(K.stem, *flags)["status"] == "delivered"
    assert len(contents(walk)) == 1 and "Next item v1" in contents(walk)[0]


# ── what may not be written over, and a stop on the way ──────────────────────


def test_a_set_that_waits_is_never_written_over(walk):
    delivered(walk)
    before = dict(walk.vault.files)
    assert walk.listing() == [(K.stem, "delivered")]
    assert walk.deliver(K.stem)["problems"] == ["set-exists"] and walk.vault.files == before


@pytest.mark.parametrize("gone", [False, True], ids=["partly applied", "set deleted"])
@pytest.mark.parametrize("step", [("write_file", K.set_json), ("write_note", READABLE)], ids=["set", "readable"])
def test_a_new_delivery_that_stops_is_resumed(walk, gone, step):
    delivered(walk)
    apply_only(walk, "I01")
    if gone:
        walk.user_deletes(K.set_json, READABLE)
    walk.vault.fail[step] = KadoError("503")
    assert walk.deliver(K.stem)["status"] == "stopped"
    del walk.vault.fail[step]
    assert walk.listing() == [(K.stem, "failed-delivery")]
    assert walk.deliver(K.stem)["status"] == "resumed"
    assert len(contents(walk)) == 3 and walk.listing() == [(K.stem, "delivered")]


# ── a periodic note that does not exist yet ──────────────────────────────────


@pytest.fixture
def new_note(walk):
    del walk.vault.files[K.target]
    walk.review("v1")
    out = walk.deliver(K.stem)
    assert out["mode"] == "new-note" and STAGED in walk.vault.files
    walk.user_deletes(K.set_json, READABLE)
    return walk


def test_a_new_note_still_in_the_inbox_is_built_again_from_the_document(new_note):
    assert entry(new_note)["state"] == "open"
    for text in ("better", "best"):                      # and once more after the second set is gone, too
        new_note.edit(K, ("Wins item v1", f"Wins item v1, {text}"))
        assert new_note.deliver(K.stem)["status"] == "delivered"
        assert f"Wins item v1, {text}" in new_note.doc(STAGED)
        new_note.user_deletes(K.set_json, READABLE)


def test_a_new_note_the_user_changed_is_not_replaced(new_note):
    new_note.edit_document(STAGED, new_note.doc(STAGED) + "my own text\n")
    new_note.edit(K, ("Wins item v1", "Wins item v1, better"))
    out = new_note.deliver(K.stem)
    assert (out["problems"], out["exists_path"]) == (["name-taken"], STAGED)
    assert "my own text" in new_note.doc(STAGED) and K.set_json not in new_note.vault.files
    assert entry(new_note)["state"] == "open", "the refusal leaves the review where it was"


@pytest.mark.parametrize("old", [False, True], ids=["recorded", "before the update"])
def test_a_new_note_that_was_moved_into_place_is_finished(new_note, old):
    if old:
        before_the_update(new_note)
    new_note.vault.files[K.target] = new_note.vault.files.pop(STAGED)
    new_note.vault._bump(K.target)
    assert new_note.listing() == []


def test_the_record_holds_hashes_and_no_text(new_note):
    meta = new_note.meta(K.stem)
    values = [*meta["delivered_blocks"].values(), *meta["delivered_notes"]]
    assert len(values) == 5 and all(len(v) == 64 and set(v) <= set("0123456789abcdef") for v in values)


# ── what the skill and the pages say about it ────────────────────────────────

ROOT = Path(__file__).resolve().parent.parent
SKILL = "tomo/dot_claude/skills/periodic-review/SKILL.md"
PASS2 = "tomo/dot_claude/skills/periodic-review/reference/pass2.md"
SAID = [
    (SKILL, "- `open` with `delivered_before` → first say in one line that this review was delivered before, that its "
            "instruction set is partly applied or gone and Tomo does not find all of it in the target note, that Continue "
            "builds a new set from the document as it is now with only what is missing, and that Discard ends a review the "
            "user is done with; then the `open` line below that fits the entry."),
    (PASS2, "so nothing is delivered. Ask `1 Discard · 2 Abort`; Discard → the Discard line of step 1 with the entry's "
            "`stem` and `doc_path`, Abort → stop, the document stays open."),
    (PASS2, "For `mode` `done`, say that an earlier set of this review applied or dropped these lines and that they are "
            "not sent again."),
    (PASS2, 'Add `--doc-path "<doc_path>"`, with the entry\'s `doc_path`, to every `parse`, `preview` and `deliver` call of '
            "steps 6 to 8."),
    (PASS2, "nothing was in the inbox. For a `failed-delivery` entry then run the `discard` call of step 1 with the entry's "
            "`stem` and `doc_path`, and branch on its `status` as there."),
    (PASS2, "Leave it out for `mode` `done` in that entry as well."),
    (PASS2, "for an entry with `delivered_before` → say instead that the new note at `exists_path` may hold changes of "
            "the user's, that nothing was overwritten, and that the user moves or deletes it in Obsidian and runs `/review` "
            "again; stop."),
    ("docs/troubleshooting.md", "- For a delivered review, delete both files of the set, keep the review document and run "
                                "`/review`. Tomo offers the review again: choose `Continue`. Your edits in the document stay."),
    ("docs/workflows/review.md", "If Hashi refuses the whole instruction set, delete its two files, keep the review document "
                                 "and run `/review` again: nothing you approved or edited is lost."),
    ("docs/workflows/review.md", "| Delivered before, but its instruction set is partly applied or gone | The same choices. "
                                 "`Continue` builds a new set from your edited document with only what is missing in the note |"),
]


@pytest.mark.parametrize("page, sentence", SAID, ids=[f"{Path(p).name}-{s[:30]}" for p, s in SAID])
def test_it_is_said_once(page, sentence):
    assert (ROOT / page).read_text(encoding="utf-8").count(sentence) == 1


def test_the_reason_for_the_offer_comes_before_the_offers():
    text = (ROOT / SKILL).read_text(encoding="utf-8")
    assert text.index("- `open` with `delivered_before` →") < text.index("- `open` without `new_read` and without")
