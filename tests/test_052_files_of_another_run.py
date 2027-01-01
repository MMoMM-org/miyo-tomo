#!/usr/bin/env python3
# version: 0.3.0
"""test_052_files_of_another_run.py — the files another run left in tomo-tmp/ decide nothing (spec 052 T5.5).

Every run writes its files under the names of the last one. What a document is about, and what is delivered for it, may only come
from its own. The text of a tag-handler group has a file of its own, `test_052_approved_groups.py`.
"""
from __future__ import annotations

import json
import os

import pytest

import producer_sweep_kit as kit
from inbox_run_checks import settled, swap
from inbox_run_kit import ASSETS, DOC, NAP, PICTURE, VAULT, WIRE, InboxRun, called, note
from producer_sweep_kit import INBOX, NOTES, Bench
from tagged_notes_kit import A, B, C, FIRST, LOG, ONE, ROWS, SWIM, TWO, WALK, Inbox, reducer, triage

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


# ── The groups of an earlier run ─────────────────────────────────────────────

@pytest.mark.parametrize("still_tagged, shown", [((B,), 1), ((), 0)], ids=["fewer groups", "none"])
def test_a_document_shows_no_group_of_an_earlier_run(inbox, still_tagged, shown):
    """The files are numbered from 0, so a run with fewer groups leaves some of the last one. With their notes kept by the user the
    old text stood in the new document, ticked, beside the new one with the same id. In Hashi the two have one switch."""
    first = inbox.suggest(ONE, FIRST)
    inbox.approve(first, keep=True)
    assert set(inbox.synthesize().inserted) == {LOG, ROWS}
    for path in {A, B} - set(still_tagged):
        inbox.edit(path, "MiYo/", "done/")
    text = inbox.vault.text(inbox.suggest(TWO, {SWIM: ""}))
    assert text.count("**Group:** ") == shown and "told by aaaaaa" not in text
    assert len(list((inbox.root / "tomo-tmp/tag-handler-groups").glob("*.json"))) == 2, "the file of the first run is still there"


PLAN = [{"handler": "h", "target_path": "Log.md", "path": "a.md"}, {"handler": "h", "target_path": "Log.md", "path": "b.md"},
        {"handler": "h", "target_path": None, "path": "c.md"}]
BEFORE, NOW = 1_000, 2_000


def group(target="Log.md", sources=("a.md", "b.md"), handler="h") -> dict:
    return {"handler": handler, "target_path": target, "source_paths": list(sources)}


FILES = {
    "written since the plan": ([(NOW, group("Other.md", ["x.md"]))], [0]),
    "older, and just what this run has": ([(BEFORE, group())], [0]),
    "its notes in another order": ([(BEFORE, group(sources=["b.md", "a.md"]))], [0]),
    "without a target": ([(BEFORE, group(None, ["c.md"]))], [0]),
    "older than a new one for the target": ([(BEFORE, group()), (NOW, group())], [1]),
    "the older of two": ([(BEFORE, group()), (BEFORE - 1, group())], [0]),
    "a note fewer": ([(BEFORE, group(sources=["a.md"]))], []),
    "a note more": ([(BEFORE, group(sources=["a.md", "b.md", "x.md"]))], []),
    "another target": ([(BEFORE, group("Other.md"))], []),
    "another handler": ([(BEFORE, group(handler="i"))], []),
    "no notes at all": ([(BEFORE, group("Other.md", []))], []),
    "damaged": ([(BEFORE, {"handler": "h", "target_path": "Log.md", "source_paths": 7}), (BEFORE, []), (BEFORE, {"handler": ["h"]}),
                 (NOW, {"handler": "h", "target_path": {}})], [3]),
}


@pytest.mark.parametrize("files, count", FILES.values(), ids=FILES)
def test_an_older_file_counts_only_for_what_this_run_has(tmp_path, capsys, files, count):
    """A model that finds its text there already may leave the file as it is, so its age alone does not decide."""
    plan = tmp_path / "plan.json"
    plan.write_text(json.dumps({"handled": PLAN}), encoding="utf-8")
    os.utime(plan, ns=(NOW, NOW))
    folder = tmp_path / "groups"
    folder.mkdir()
    for at, (written, content) in enumerate(files):
        (folder / f"{at}.json").write_text(json.dumps(content), encoding="utf-8")
        os.utime(folder / f"{at}.json", ns=(written, written))
    assert reducer.collect_tag_handler_groups(folder, plan) == [files[at][1] for at in count]
    left = len(files) - len(count)
    assert capsys.readouterr().err == (f"[reducer] {left} tag-handler group file(s) of an earlier run left out\n" if left else "")


@pytest.mark.parametrize("plan", [None, "", "[]", '{"handled": 7}'], ids=["none", "empty", "a list", "damaged"])
def test_without_a_plan_every_file_counts(tmp_path, plan):
    """The reducer by hand, as before."""
    if plan is not None:
        (tmp_path / "plan.json").write_text(plan, encoding="utf-8")
    folder = tmp_path / "groups"
    folder.mkdir()
    (folder / "0.json").write_text(json.dumps(group()), encoding="utf-8")
    os.utime(folder / "0.json", ns=(1, 1))
    assert reducer.collect_tag_handler_groups(folder, tmp_path / "plan.json") == [group()] == reducer.collect_tag_handler_groups(folder)


# ── A JSON file whose writer was stopped ─────────────────────────────────────

@pytest.mark.parametrize("more", [0, 1], ids=["between two letters", "inside a letter"])
@pytest.mark.parametrize("file", ["tomo-tmp/suggestions-doc.json", WIRE])
def test_with_a_cut_json_file_the_page_decides(tmp_path, monkeypatch, capsys, file, more):
    """Cut inside a letter the file is no text any more. `/inbox` ended with an error then, in every later run too."""
    others = tuple(path for path in VAULT if path.startswith(INBOX) and path != NAP)
    run = InboxRun(Bench(tmp_path, monkeypatch, capsys), analysed={NAP: [note("Näps", anchor=None)]}, without=others)
    run.triage()
    run.setup()
    run.suggest()
    run.edit(DOC, lambda text: text.replace("- [ ] Approved", "- [x] Approved", 1))
    whole = run.vault.text(file).encode("utf-8") if file == WIRE else (run.root / file).read_bytes()
    cut = whole[:whole.index("ä".encode("utf-8")) + more]
    if file == WIRE:
        run.vault.files[file] = cut
        run.vault._bump(file)
    else:
        (run.root / file).write_bytes(cut)
    run.synthesize()
    assert [called(one) for one in run.doc["actions"]] == ["file Näps", "enter Näps", "delete Nap"]


@pytest.mark.parametrize("read", [triage._wire_approved, lambda path: triage._garden_suggest_pending("", path)], ids=["approved", "suggestions asked for"])
def test_a_cut_json_file_of_a_garden_audit_says_nothing(tmp_path, read):
    (tmp_path / "audit.json").write_bytes('{"approved": true, "suggest_pending": true, "x": "ä'.encode("utf-8")[:-1])
    assert read(str(tmp_path / "audit.json")) is False
