#!/usr/bin/env python3
# version: 0.1.0
"""test_052_files_of_another_run.py — the files another run left in tomo-tmp/ decide nothing (spec 052 T5.5).

Every run writes its files under the names of the last one. What a document is about, and what is delivered for it, may only come
from its own. The text of a tag-handler group has a file of its own, `test_052_approved_groups.py`.
"""
from __future__ import annotations

import json

import pytest

import producer_sweep_kit as kit
from inbox_run_checks import settled, swap
from inbox_run_kit import ASSETS, DOC, PICTURE, InboxRun, note
from producer_sweep_kit import INBOX, NOTES, Bench
from tagged_notes_kit import A, C, LOG, ONE, SWIM, TWO, WALK, Inbox

from lib.kado_client import KadoError  # noqa: E402


@pytest.fixture
def inbox(tmp_path, monkeypatch, capsys):
    return Inbox(Bench(tmp_path, monkeypatch, capsys))


# ── An attachment whose name is taken ────────────────────────────────────────

RENAME, FOLDER = f"- [x] Rename to `{ASSETS}bed (2).png`", f"  - Folder: `{ASSETS[:-1]}`"
PICKS = {
    "as offered": (None, "bed (2).png"),
    "another name": (swap(RENAME, f"- [x] Rename to `{ASSETS}mine.png`"), "mine.png"),
    "another folder": (swap(FOLDER, f"  - Folder: `{ASSETS}deep`"), "deep/bed (2).png"),
}


@pytest.mark.parametrize("later", [False, True], ids=["alone", "after a later run"])
@pytest.mark.parametrize("change, place", PICKS.values(), ids=PICKS)
def test_a_picture_goes_where_its_document_says(tmp_path, monkeypatch, capsys, change, place, later):
    """The free name stands in the structured document, and that belongs to the last run. The picture stayed in the inbox with its
    note, and the user read that the name was not available any more."""
    run = InboxRun(Bench(tmp_path, monkeypatch, capsys), files={f"{ASSETS}bed.png": "taken"})
    run.triage()
    run.setup()
    run.recorded = run.files
    run.suggest()
    if later:
        run.pass_1_again(f"{INBOX}Brook.md", "A brook.\n", [note("By the brook")])
    run.approve()
    if change:
        run.edit(DOC, change)
    run.synthesize()
    run.built = run.files
    assert run.attachment_relay == [] and run.named["file bed.png"]["destination"] == f"{ASSETS}{place}"
    assert settled(run) == {} and PICTURE not in run.files
    assert f"![[{place.rsplit('/', 1)[-1]}]]" in run.files[f"{NOTES}Bad night.md"]


# ── The set of the last document ─────────────────────────────────────────────

SET = ("instructions.json", "instructions.md", "manifest.json")


def after_a_delivered_document(run: Inbox, later: dict) -> str:
    """The first document inserted nothing and named the text it could not find, so its set and that line lie there."""
    run.approve(run.suggest(ONE, {A: "log/Tomo", WALK: ""}), keep=True)
    (run.root / "tomo-tmp/tag-handler-runs.json").unlink()
    run.write("tomo-tmp/suggestions-doc.json", json.dumps({**json.loads(run.read("tomo-tmp/suggestions-doc.json")), "tag_handler_updates": []}))
    assert run.synthesize().relay and all((run.root / "tomo-tmp/rendered" / name).exists() for name in SET)
    return run.suggest(TWO, later)


@pytest.mark.parametrize("hashi", [False, True], ids=["in the document", "in Hashi"])
def test_a_document_in_which_all_is_declined_gets_a_set_of_its_own(inbox, hashi):
    """It got none, so what lay there was delivered for it: a set that only inserted such a text passed the coverage check, which
    expected nothing, and the text went in a second time."""
    doc = after_a_delivered_document(inbox, {C: "log/Tomo"})
    if hashi:
        wire = json.loads(inbox.vault.text(f"{doc[:-3]}.json"))
        wire["tag_handler_groups"][0]["approved"] = False
        inbox.vault.files[f"{doc[:-3]}.json"] = json.dumps(wire).encode("utf-8")
    else:
        inbox.edit(doc, "- [x] Approve\n", "- [ ] Approve\n")
    inbox.approve(doc)
    built = inbox.synthesize()
    assert built.doc["actions"] == [] and built.relay == [] and "tomo" in built.doc
    assert "RESULT: OK — 0/0 actions reconciled." in built.said and inbox.vault.text(LOG).count("told by") == 0
    assert inbox.plan()["action"] == "suggest", "the document is finished, and the note is offered again"


def kado_is_down(run: Inbox) -> None:
    def no_client():
        raise KadoError("down")
    run.bench.monkeypatch.setattr(kit.render, "KadoClient", no_client)


def nothing_was_parsed(run: Inbox) -> None:
    run.write("tomo-tmp/parsed-suggestions.json", "")


def nothing_is_in_it(run: Inbox) -> None:
    run.write("tomo-tmp/parsed-suggestions.json", json.dumps({"confirmed_items": [], "daily_updates": [], "skipped": []}))


@pytest.mark.parametrize("happens, code", [(kado_is_down, 2), (nothing_was_parsed, None), (nothing_is_in_it, 0)],
                         ids=lambda value: getattr(value, "__name__", ""))
def test_a_run_that_ends_without_a_set_leaves_none_of_the_last_document(inbox, happens, code):
    """The folder is used for every document, and the lines about left-out changes are passed on whatever the run came to."""
    inbox.approve(after_a_delivered_document(inbox, {SWIM: ""}))
    entry = inbox.parse()
    inbox.write("tomo-tmp/withheld-attachments.md", "- a line about another document\n")
    inbox.write("tomo-tmp/withheld-attachments.run_id", "the run before\n")
    happens(inbox)
    if code is None:
        with pytest.raises(json.JSONDecodeError):
            inbox.render(entry)
    else:
        inbox.render(entry, code=code)
    assert not [name for name in SET if (inbox.root / "tomo-tmp/rendered" / name).exists()]
    assert not list((inbox.root / "tomo-tmp").glob("withheld-*"))
    before = dict(inbox.vault.files)
    inbox.upload(code=2)
    assert inbox.vault.files == before
