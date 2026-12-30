#!/usr/bin/env python3
# version: 0.2.0
"""test_052_approved_groups.py — an approved tag-handler group is what its document showed, or nothing (spec 052 T5.5).

The text of a group and its place in the note stood only in files that every Pass 1 writes again, under the same ids. So a document
approved after a newer run inserted what that run had composed: text nobody had approved, while the approved one was lost, and the
coverage check read the same files and said OK.

The runs are those of `tagged_notes_kit`; the record itself is tested in `test_052_approved_groups_record.py`.
"""
from __future__ import annotations

import copy
import json

import pytest

from tagged_notes_kit import A, B, C, FIRST, INBOX, LOG, ONE, ROWS, SWIM, TWO, WALK, Bench, Built, Inbox, handler, parser, reducer

STORE = "tomo-tmp/tag-handler-runs.json"
GONE = ("Tomo cannot find the text of this suggestion any more. As long as its notes are in the inbox, `/inbox` suggests "
        "it again")
NOT_CHANGED = f"- ⚠️ **Not changed:** the text for [[Log]] — {GONE}"
NOT_DELETED = "- ⚠️ **Not deleted:** [[Lamp]] — a change that was to carry its content over is not in these instructions"


BY = pytest.mark.parametrize("hashi", [False, True], ids=["in the document", "in Hashi"])


@pytest.fixture
def inbox(tmp_path, monkeypatch, capsys):
    bench = Bench(tmp_path, monkeypatch, capsys)
    return lambda: Inbox(bench)


# ── The text the document showed ─────────────────────────────────────────────

def a_newer_run(run: Inbox) -> None:
    run.suggest(TWO, {C: "log/Tomo"})


def a_newer_run_that_stopped(run: Inbox) -> None:
    run.suggest(TWO, {C: "log/Tomo"}, stops=True)


def another_place(run: Inbox) -> None:
    """The user changed the handler and the head of the table in between."""
    run.write("config/tag-handlers/log.json", json.dumps(handler("log", LOG, placement="after")))
    run.edit(ROWS, "| What |", "| Which |")
    run.suggest(TWO, {C: "log/Tomo"})


def another_file(run: Inbox) -> None:
    """The group of the first file is gone, so the other one takes its number."""
    run.edit(A, "MiYo/log/Tomo", "none")
    run.suggest(TWO, {C: "rows/Tomo"})


@BY
@pytest.mark.parametrize("later", [a_newer_run, a_newer_run_that_stopped, another_place, another_file], ids=lambda f: f.__name__)
def test_a_later_run_changes_nothing_in_the_set_of_an_older_document(inbox, later, hashi):
    built = []
    for happens in (None, later):
        one = inbox()
        doc = one.suggest(ONE, FIRST)
        assert "Lamp as told by aaaaaa" in one.vault.text(doc)
        if happens:
            happens(one)
        one.approve(doc, hashi=hashi)
        built.append(one.synthesize())
    assert built[1].inserted == {LOG: "### 2026-12-28\n\n- Lamp as told by aaaaaa", ROWS: "| 28 | Stove as told by aaaaaa |"}
    assert built[1].deleted == [WALK, A, B] if later is not another_file else [WALK, B]
    if later is another_file:         # the user has changed the note, so only what Hashi compares it with is the same
        built[0].doc["actions"], built[1].doc["actions"] = (
            [{**a, "expected_body_sha256": None} for a in b.doc["actions"]] for b in built)
    assert built[1].actions == built[0].actions and built[1].relay == built[0].relay == []


@BY
def test_each_document_inserts_its_own_text_once(inbox, hashi):
    run = inbox()
    first = run.suggest(ONE, FIRST)
    second = run.suggest(TWO, {C: "log/Tomo", SWIM: ""})
    texts = {}
    for doc in (first, second):
        run.approve(doc, hashi=hashi)
        texts[doc] = run.synthesize().inserted[LOG]
    assert texts[first].count("Lamp") == 1 and "Radio" not in texts[first]
    assert texts[second] == "### 2026-12-29\n\n- Lamp as told by bbbbbb\n- Radio as told by bbbbbb"


def test_a_text_that_went_in_with_an_earlier_document_does_not_go_in_again(inbox):
    """One document after the other. The second run has fewer groups, so a file of the first stays, with an id the second has too."""
    run = inbox()
    run.approve(run.suggest(ONE, FIRST))
    applied = run.synthesize()
    for path in applied.deleted:
        del run.vault.files[path]
    doc = run.suggest(TWO, {C: "rows/Tomo"})
    assert run.vault.text(doc).count("**Group:**") == 1
    run.approve(doc)
    assert run.synthesize().inserted == {ROWS: "| 29 | Radio as told by bbbbbb |"}


def test_the_document_of_the_last_run_before_the_update_still_works(inbox):
    """There is no record of it, but its structured document lies there."""
    run = inbox()
    doc = run.suggest(ONE, FIRST)
    without_record(run)
    run.approve(doc)
    assert set(run.synthesize().inserted) == {LOG, ROWS}


@BY
def test_a_merged_companion_leaves_the_groups_to_the_main_document(inbox, hashi):
    run = inbox()
    doc = run.suggest(ONE, FIRST)
    page, wire = run.vault.text(doc), json.loads(run.vault.text(f"{doc[:-3]}.json"))
    run.suggest(TWO, {C: "log/Tomo"})
    wire["suggestions"][0]["tags"] = ["mine"]
    for name, text in {"page.md": page, "fan.md": page.replace(ONE, TWO).replace("doc_type: suggestions", "doc_type: suggestions-fan"),
                       "page.json": json.dumps(wire), "fan.json": json.dumps({**wire, "run_id": TWO, "tag_handler_groups": []})}.items():
        run.write(name, text)
    found = json.loads(run.call(parser, "--file", "page.md", "--fan-resolve-file", "fan.md", "--suggestions-doc", "tomo-tmp/suggestions-doc.json",
                                *(["--suggestions-json", "page.json", "--fan-resolve-json", "fan.json"] if hashi else [])))
    assert found["source_run_ids"] == [ONE, TWO]
    assert ["aaaaaa" in group["composed_block"] for group in found["tag_handler_groups"]] == [True, True]


@BY
@pytest.mark.parametrize("heading", ["##", "## Suggestions of"])
def test_a_heading_in_a_text_does_not_end_the_section(inbox, heading, hashi):
    """The model writes the text freely. After such a heading no decision was read any more: this group and the next were left out
    without a word, and Hashi showed only one of them, not ticked."""
    run = inbox()
    run.heading = heading
    doc = run.suggest(ONE, {**FIRST, WALK: ""})
    wire = json.loads(run.vault.text(f"{doc[:-3]}.json"))["tag_handler_groups"]
    assert [(one["target_path"], one["approved"]) for one in wire] == [(LOG, True), (ROWS, True)]
    run.approve(doc, hashi=hashi)
    built = run.synthesize()
    assert set(built.inserted) == {LOG, ROWS} and built.inserted[LOG].startswith(f"{heading} 2026-") and built.relay == []


@BY
def test_what_follows_the_section_decides_nothing_about_it(inbox, hashi):
    """The ticks of the ordinary suggestions stand below the last group, which the user has declined."""
    run = inbox()
    run.heading = "##"
    doc = run.suggest(ONE, {A: "log/Tomo", WALK: ""})
    if hashi:
        wire = json.loads(run.vault.text(f"{doc[:-3]}.json"))
        wire["tag_handler_groups"][0]["approved"] = False
        run.vault.files[f"{doc[:-3]}.json"] = json.dumps(wire).encode("utf-8")
    else:
        run.edit(doc, "- [x] Approve\n", "- [ ] Approve\n")
    run.approve(doc, hashi=hashi)
    built = run.synthesize()
    assert built.inserted == {} and built.deleted == [WALK]


TWIN = LOG.replace("Efforts/", "Efforts-")


def two_with_one_id(run: Inbox) -> str:
    """Two names that differ in a dash only give one id."""
    run.write("config/tag-handlers/log.json", json.dumps({**handler("log", LOG), "target": {"by": "repo", "map": {
        "Tomo": LOG, "Kado": TWIN}}}))
    run.vault.files[TWIN] = run.vault.text(LOG)
    doc = run.suggest(ONE, {A: "log/Tomo", B: "log/Kado", WALK: ""})
    assert run.vault.text(doc).count("**Group:** `th-log-efforts-log-md`") == 2
    return doc


def test_of_two_blocks_with_one_id_only_the_approved_one_is_inserted(inbox):
    """Taken by the id, the text the user had refused went in as well."""
    run = inbox()
    doc = two_with_one_id(run)
    run.edit(doc, "- [x] Approve\n", "- [ ] Approve\n")
    run.approve(doc)
    built = run.synthesize()
    assert list(built.inserted) == [LOG] and sorted(built.deleted) == sorted([A, WALK])


def test_a_source_waits_for_the_text_it_went_into(inbox):
    """Both deletions waited for the second insert. With the first one refused by Hashi, its text was nowhere and its source gone."""
    run = inbox()
    run.approve(two_with_one_id(run))
    actions = run.synthesize().doc["actions"]
    inserts = {one["target_path"]: one["id"] for one in actions if one["action"] == "insert_under_marker"}
    waits = {one["source_path"]: one["depends_on"] for one in actions if one["action"] == "delete_source"}
    assert waits[A] == [inserts[LOG]] and waits[B] == [inserts[TWIN]] and inserts[LOG] != inserts[TWIN]


@pytest.mark.parametrize("gone, source", [(LOG, A), (TWIN, B)], ids=["the first", "the second"])
def test_of_two_groups_with_one_id_only_the_source_of_the_missing_text_stays(inbox, gone, source):
    run = inbox()
    doc = two_with_one_id(run)
    page = json.loads(run.read("tomo-tmp/suggestions-doc.json"))
    page["tag_handler_updates"] = [one for one in page["tag_handler_updates"] if one["target_path"] != gone]
    run.write("tomo-tmp/suggestions-doc.json", json.dumps(page))
    run.approve(doc)
    built = run.synthesize()
    assert set(built.inserted) == {LOG, TWIN} - {gone} and sorted(built.deleted) == sorted({A, B, WALK} - {source})
    assert len(built.relay) == 2 and f"[[{source.removeprefix(INBOX).removesuffix('.md')}]]" in built.relay[0]


def test_two_groups_with_one_id_stand_in_the_json_file_as_two(inbox):
    """It had the second of them twice, so Hashi never showed the first."""
    run = inbox()
    doc = two_with_one_id(run)
    page = json.loads(run.read("tomo-tmp/suggestions-doc.json"))["tag_handler_updates"]
    wire = json.loads(run.vault.text(f"{doc[:-3]}.json"))["tag_handler_groups"]
    assert [(one["target_path"], one["source_paths"], one["preview"]) for one in wire] == [
        (one["target_path"], one["source_paths"], one["composed_block"]) for one in page]
    assert {one["target_path"] for one in wire} == {LOG, TWIN}
    run.approve(doc, hashi=True)
    built = run.synthesize()
    assert set(built.inserted) == {LOG, TWIN} and sorted(built.deleted) == sorted([A, B, WALK]) and built.relay == []


# ── The text is not there any more ───────────────────────────────────────────

def without_record(run: Inbox) -> None:
    (run.root / STORE).unlink(missing_ok=True)


def assert_only_named(run: Inbox, built: Built, *lines: str) -> None:
    """Nothing of the group is in the set, each line stands in the relay and in the document, and the rest is done."""
    assert LOG not in built.inserted and A not in built.deleted
    assert built.relay == list(lines)
    for line in lines:
        assert built.md.split("\n").count(line) == 1, built.md
    assert [a["action"] for a in built.doc["actions"]].count("move_note") == 1


@BY
def test_a_text_that_is_not_there_any_more_is_left_out_and_said(inbox, hashi):
    run = inbox()
    doc = run.suggest(ONE, {A: "log/Tomo", WALK: ""})
    run.suggest(TWO, {C: "log/Tomo"})
    without_record(run)
    run.approve(doc, hashi=hashi)
    built = run.synthesize()
    assert_only_named(run, built, NOT_DELETED, NOT_CHANGED)
    assert built.deleted == [WALK]
    assert {one["path"] for one in run.plan()["handled"]} == {A, C}, "the line says that `/inbox` suggests it again"


def test_a_document_without_its_run_id_gets_no_text_of_another_run(inbox):
    run = inbox()
    doc = run.suggest(ONE, {A: "log/Tomo", WALK: ""})
    run.suggest(TWO, {C: "log/Tomo"})
    for _twice in range(2):
        run.edit(doc, f"run_id: {ONE}", "run_id: mine")
    run.approve(doc)
    built = run.synthesize()
    assert built.inserted == {} and built.deleted == [] and built.relay.count(NOT_CHANGED) == 1
    assert [line for line in built.relay if "[[Lamp]]" in line and line.startswith("- ⚠️ **Not deleted:** ")]


@BY
def test_a_source_that_was_to_stay_anyway_gets_no_line(inbox, hashi):
    run = inbox()
    doc = run.suggest(ONE, {A: "log/Tomo", WALK: ""})
    run.suggest(TWO, {C: "log/Tomo"})
    without_record(run)
    run.approve(doc, hashi=hashi, keep=True)
    assert_only_named(run, run.synthesize(), NOT_CHANGED)


def test_a_block_with_another_id_is_left_out_and_the_other_group_goes_in(inbox):
    run = inbox()
    doc = run.suggest(ONE, FIRST)
    run.edit(doc, "**Group:** `th-log-efforts-log-md`", "**Group:** `th-log-mine`")
    run.approve(doc)
    built = run.synthesize()
    assert_only_named(run, built, NOT_DELETED, NOT_CHANGED)
    assert list(built.inserted) == [ROWS] and built.deleted == [WALK, B]


@pytest.mark.parametrize("up_to", ["**Marker:**", "### 2026-12-28"], ids=["the note", "every field"])
def test_a_document_that_does_not_name_the_note_still_says_it(inbox, up_to):
    run = inbox()
    doc = run.suggest(ONE, {A: "log/Tomo", WALK: ""})
    without_record(run)
    doc_json = json.loads(run.read("tomo-tmp/suggestions-doc.json"))
    run.write("tomo-tmp/suggestions-doc.json", json.dumps({**doc_json, "tag_handler_updates": []}))
    text = run.vault.text(doc)
    run.edit(doc, text[text.index("**Target:**"):text.index(up_to)], "\n")
    run.approve(doc)
    built = run.synthesize()
    assert built.inserted == {} and built.relay == [f"- ⚠️ **Not changed:** the text of a tag handler — {GONE}"]
    assert built.deleted == [WALK]


# ── The coverage check ───────────────────────────────────────────────────────

def altered(run: Inbox, change, code: int) -> str:
    before = run.read("tomo-tmp/rendered/instructions.json")
    doc = json.loads(before)
    change(doc)
    run.write("tomo-tmp/rendered/instructions.json", json.dumps(doc))
    said = run.check(code=code)
    run.write("tomo-tmp/rendered/instructions.json", before)
    return said


INSERT = {"id": "I77", "action": "insert_under_marker", "target_path": LOG, "anchor": {"type": "heading", "value": "Captures"},
          "placement": "inside", "content": "### 2026-12-29\n\n- Lamp as told by bbbbbb", "applied": False}


def test_the_check_accepts_the_record_and_nothing_else(inbox):
    run = inbox()
    doc = run.suggest(ONE, {A: "log/Tomo", WALK: ""})
    run.suggest(TWO, {C: "log/Tomo"})
    without_record(run)
    run.approve(doc)
    [record] = run.synthesize().doc["tomo"]["left_out"]
    assert record == {"id": record["id"], "kind": "insert_under_marker", "note": LOG, "field": "Captures", "cause": "text-not-found"}
    altered(run, lambda doc: None, 0)
    for change in (lambda doc: doc["tomo"].pop("left_out"), lambda doc: doc["tomo"]["left_out"].append(copy.deepcopy(record)),
                   lambda doc: doc["tomo"]["left_out"][0].update(note=ROWS), lambda doc: doc["tomo"]["left_out"][0].update(field="x"),
                   lambda doc: doc["tomo"].pop("delete_withdrawals"), lambda doc: doc["actions"].append(INSERT),
                   lambda doc: doc["actions"].append(INSERT) or doc["tomo"].pop("left_out")):
        altered(run, change, 1)


def test_the_check_knows_the_text_that_was_approved(inbox):
    run = inbox()
    doc = run.suggest(ONE, FIRST)
    run.suggest(TWO, {C: "log/Tomo"})
    run.approve(doc)
    run.synthesize()

    def other_text(doc: dict) -> None:
        next(a for a in doc["actions"] if a.get("target_path") == LOG)["content"] = INSERT["content"]
    assert f"insert_under_marker {LOG} [MISSING]" in altered(run, other_text, 1)
    assert f"insert_under_marker {LOG} was never approved" in altered(run, lambda doc: doc["actions"].append(INSERT), 1)


# ── The record ───────────────────────────────────────────────────────────────

def test_the_companion_run_leaves_the_record_alone(inbox):
    run = inbox()
    run.suggest(ONE, FIRST)
    before = run.read(STORE)
    run.call(reducer, "--run-id", TWO, "--profile", "miyo", "--output", "tomo-tmp/suggestions-fan-doc.json", "--fan-resolve")
    assert run.read(STORE) == before


def test_the_text_stands_in_no_message_and_not_in_state(inbox):
    run = inbox()
    doc = run.suggest(ONE, FIRST)
    run.suggest(TWO, {C: "log/Tomo"})
    run.approve(doc)
    run.synthesize()
    for text in ("as told by", "private-"):
        assert text not in run.stderr and text in run.read(STORE) + "private-"
        assert all(text not in path.read_text(encoding="utf-8") for path in (run.root / "state").iterdir())
