#!/usr/bin/env python3
# version: 0.2.2
"""test_052_release_notes.py — what docs/release-notes.md tells the user to do for the update (052 T4.3, PRD F7-AC5).

The steps were tried on a vault in test_052_rebuild_inbox.py, _documents.py and _review.py; here the page is held to
them. A step is known by its key terms, so a better sentence does not break the test. A mutation falsifies:

- two steps swapped, one left out or one too many, or the terms within a step in another order:
  `test_each_list_has_its_steps_in_order`; that it is found in every list: `test_a_list_in_another_order_is_found`;
- a step that needs a name after the file was deleted, without a note of it: `test_a_name_that_is_needed_later_*`;
- a sentence of `PINS` cut or doubled: `test_the_page_says_it_once`;
- an inner name of Hashi or Tomo: `test_the_release_notes_use_no_inner_name`.
"""
from __future__ import annotations

import re

import pytest

from test_052_wire_docs import NOTES, _flat, _name, _pin_can_fail, _problem, _section, _text

UPDATE, OLD_SETS, REBUILD = "How to update", "Instruction sets from before the update", "Rebuild a set that was refused"
NEW, READ_BEFORE = "What is new", "Inbox notes Tomo read before the update"

PINS = [
    (None, "What changed in Tomo for you, newest first. How to run an update: [Setup → Updating an Instance](setup.md#updating-an-instance)."),
    (None, "This version needs Tomo Hashi 0.36.0 or later. Read [How to update](#how-to-update) first: the order matters."),
    (NEW, "- **Your edits stay.** You can edit a note after Tomo read it and before you apply the instruction set."),
    (NEW, "When a change replaces text or deletes a note, Hashi compares first. If the text differs, it keeps yours and refuses that one change."),
    (NEW, "The others are applied, except those that need the refused one."),
    (NEW, "- **You decide a refused change in Hashi**, with **Apply anyway** or **Drop**. See [Hashi Refused a Change Because the Note Changed]("),
    (NEW, "- **Suggestions show the current value of a tracker**, for example `6` (currently `7`), so you see what a tick replaces."),
    (NEW, "is deleted only when Tomo is certain about its text.** Otherwise it stays, and the instruction set names it under \"Not deleted\"."),
    (NEW, "- **`Keep source files` also counts at a suggestion you do not approve.** Before, an accepted line for the daily note or another suggestion you approved still had the inbox note deleted."),
    (NEW, "gets no link in a MOC**, so no MOC links to the wrong note."),
    (NEW, "goes in as you approved it, and once.** Text of an earlier or a later run could take its place."),
    (NEW, "- **You can write your own lines into a suggestions document.** A heading such as `## Notes` or a task such as `- [x] Approved the budget` no longer takes a tick away, approves the document or stops `/inbox`."),
    (NEW, "- **The suggestions document says what an accepted entry for the daily note does:** it deletes the inbox note, also when you decline the suggestion made from it. `Keep source files` keeps the note."),
    (NEW, "- **`Delete [[…]]` below the daily entries now works.** Tick it to delete an outdated inbox note without accepting any of its entries."),
    (NEW, "The box exists only in the suggestions document: once you have saved the run in Hashi's Suggestions Editor, a tick there has no effect."),
    (NEW, "- **`/inbox` no longer stops without an instruction set** when Tomo made two notes from one inbox note and you tick `Keep source files` at only one of them, or when the place of the second one is taken."),
    (NEW, "It also stopped when two tagged notes in two folders of the inbox had the same name."),
    (NEW, "- **`/review` asks before it replaces a block you edited.**"),
    (NEW, "- **`/review` offers a review again** when its instruction set was refused or applied only in part. The new set holds what is missing, and `Discard` ends the review."),
    (NEW, "- **The port for the sign-in inside the container** (`--auth-port`) can be reached from your own machine only."),
    (NEW, "Audio files and attachments are not compared. What is protected and what is not: [Process inbox items → If you edit a note before you apply]("),
    (UPDATE, "Build no new instruction set between steps 2 and 3."),
    (UPDATE, "If you update Tomo first, your older Hashi applies nothing of a set that carries the new checks."),
    (OLD_SETS, "Hashi 0.36.0 refuses a set from before the update as a whole when it deletes an inbox note, replaces an `up::` or `related::` line or an earlier block of a `/review`, or sets a tracker value."),
    (OLD_SETS, "A tracker that is a checkbox does not count: it has no value to compare."),
    (OLD_SETS, "It says `This set predates the guard update — have Tomo rebuild it`. Nothing in your vault was changed."),
    (OLD_SETS, "- A set without such a change is applied as usual."),
    (OLD_SETS, "- A set that is older still, from a Tomo without `/amend`, is applied as before, without the new checks."),
    (OLD_SETS, "- A suggestions document from before the update stays valid."),
    (OLD_SETS, "The merged text for its [tagged notes](workflows/inbox.md#tagged-notes-from-miyo-tools) is inserted only until Tomo has written a newer suggestions document. After that Tomo names it there too, and `/inbox` suggests it again."),
    (OLD_SETS, "If the daily note holds a tracker value that the document does not show, Tomo leaves that tracker out and names it under \"Not changed\"."),
    (REBUILD, "Update Tomo first, then follow the steps for the command that built the set."),
    (REBUILD, "If a part of the set was applied before the update, do not rebuild it, unless it is from `/review`: carry out the rest by hand with the readable instructions."),
    (REBUILD, "Note the date and time at the start of the set's names, for example `2026-12-20_0900`: you need them in step 4."),
    (REBUILD, "Then delete both files of the set, the `_instructions.md` and the `_instructions.json`. Keep the suggestions document and the inbox notes."),
    (REBUILD, "Delete the other suggestions documents you are done with. `/inbox --pass2` builds a set for every approved suggestions document that has none."),
    (REBUILD, "Run `/inbox --pass2`. A plain `/inbox` does not build a second set from the same document."),
    (REBUILD, "Delete the note copies of the old set. They are still in your inbox, and their names start with the date and time you noted."),
    (REBUILD, "Tomo builds a set from such a document only once."),
    (REBUILD, "Note the date and time at the start of the set's names: you need them in step 2. For a proposal, note its **Trigger** line as well."),
    (REBUILD, "Then delete both files of the set, and the report or proposal with its `.json` file if it has one."),
    (REBUILD, "Delete the new MOC of the old set, if there is one. It still waits in your inbox, and its name starts with the date and time you noted."),
    (REBUILD, "Run `/garden-audit audit` again, or `/moc-propose` with the same words as before, for example `/moc-propose around:Health MOC`."),
    (REBUILD, "The **Trigger** line shows them: `scan` means that there were none, and `free-text:` is not one of them."),
    (REBUILD, "Tick what you want in the new document, `Approved` in a report or `Accept` in a proposal included, and run `/inbox`."),
    (REBUILD, "The new note is finished and waits in your inbox. Move it by hand to the place the readable instructions name, then delete the source note yourself."),
    (REBUILD, "Its property `tomo` stays when you move it yourself; you can remove it. Delete both files of the set afterwards."),
    (REBUILD, "Keep the review document: Tomo builds the new set from it, with your edits. What your note already holds unchanged is not sent again."),
    (REBUILD, "Delete both files of the set. Their names start with the period, for example `2026-W13_review_instructions.json`."),
    (REBUILD, "Run `/review`. Tomo offers this review again: choose `Continue`."),
    (REBUILD, "Tomo asks for each of its earlier blocks whether to keep or replace it, because it has no record of them yet."),
    (REBUILD, "Choose replace, unless you edited the block and want to keep it."),
    (REBUILD, "Choose `Deliver` and apply the new set in Hashi."),
    (REBUILD, "A set from `/amend` is not refused for its age."),
    (READ_BEFORE, "Tomo has no record of the text it read in them. It deletes such a note only when a filed note holds the whole text."),
    (READ_BEFORE, "It keeps the others and names them under \"Not deleted\". Check them, then delete them yourself."),
]
# Per list of steps, the key terms of each step in the order they must have. The first list is that of the update.
STEPS = {
    UPDATE: [["Apply the instruction sets", "the Hashi you have now"], ["Update Tomo Hashi to 0.36.0"], ["Update Tomo."]],
    "A set from an inbox suggestions document": [
        ["Note the date and time", "delete both files of the set", "Keep the suggestions document"],
        ["Delete the other suggestions documents you are done with"],
        ["Run `/inbox --pass2`"],
        ["Delete the note copies", "you noted"]],
    "A set from a `/garden-audit` report or a `/moc-propose` proposal": [
        ["Note the date and time", "**Trigger**", "delete both files of the set", "the report or proposal"],
        ["Delete the new MOC", "you noted"],
        ["Run `/garden-audit audit`", "`/moc-propose` with the same words as before"],
        ["`Approved`", "`Accept`", "run `/inbox`"]],
    "A delivered `/review`": [
        ["Delete both files of the set"],
        ["Run `/review`", "offers this review again", "`Continue`"],
        ["keep or replace", "Choose replace"],
        ["`Deliver`", "apply the new set"]],
}
# This one has no numbers: its sentences are the steps.
UNNUMBERED = ("A set from `/note`", ["Move it by hand", "the readable instructions name", "delete the source note",
                                    "Delete both files of the set afterwards"])
# No inner name of Hashi or Tomo, as in the user pages of T4.2.
INNER = re.compile(r"[a-z]+_(?!instructions)[a-z_]+|sha256|\bv[345]\b|schema|wire|\.py\b|state/|baseline|depends|handler|executor|triage")


@pytest.mark.parametrize("heading, sentence", PINS, ids=_name)
def test_the_page_says_it_once(heading, sentence):
    assert _problem(_text(NOTES), heading, sentence) is None, sentence


@pytest.mark.parametrize("heading, sentence", PINS, ids=_name)
def test_a_page_without_the_sentence_fails(heading, sentence):
    _pin_can_fail(NOTES, heading, sentence)


# ── The steps ────────────────────────────────────────────────────────────────


def _parts() -> dict[str, str]:
    """The text below each bold title of the rebuild section, and the section of the update."""
    pieces = re.split(r"^\*\*(.+)\*\*$", _section(_text(NOTES), REBUILD), flags=re.M)
    return {UPDATE: _section(_text(NOTES), UPDATE), **dict(zip(pieces[1::2], pieces[2::2]))}


def _steps(part: str) -> list[str]:
    """The numbered steps of a part. Numbers that do not count up from one are a fault of the page."""
    found = re.findall(r"^(\d+)\. (.*)$", part, re.M)
    assert [number for number, _ in found] == [str(n) for n in range(1, len(found) + 1)]
    return [step for _, step in found]


def _in_order(text: str, terms: list[str]) -> bool:
    places = [text.find(term) for term in terms]
    return -1 not in places and places == sorted(places)


def _fits(steps: list[str], wanted: list[list[str]]) -> bool:
    return len(steps) == len(wanted) and all(map(_in_order, steps, wanted))


def test_each_list_has_its_steps_in_order():
    lists = {title: steps for title, part in _parts().items() if (steps := _steps(part))}
    assert set(lists) == set(STEPS)
    assert [title for title, steps in lists.items() if not _fits(steps, STEPS[title])] == []


@pytest.mark.parametrize("title", STEPS)
def test_a_list_in_another_order_is_found(title):
    steps = _steps(_parts()[title])
    for one in range(len(steps)):
        assert not _fits(steps[:one] + steps[one + 1:], STEPS[title]), f"step {one + 1} left out"
        assert not _fits(steps[:one] + [steps[one]] + steps[one:], STEPS[title]), f"step {one + 1} twice"
        for other in range(one):
            swapped = list(steps)
            swapped[one], swapped[other] = steps[other], steps[one]
            assert not _fits(swapped, STEPS[title]), f"steps {other + 1} and {one + 1} swapped"


def test_a_name_that_is_needed_later_is_noted_before_its_file_goes():
    """The copies of an old set are known by the start of its name, and step 1 deletes the set."""
    needing = {title: [n for n, step in enumerate(_steps(part), 1) if "you noted" in step] for title, part in _parts().items()}
    assert {title: numbers for title, numbers in needing.items() if numbers} == {
        "A set from an inbox suggestions document": [4], "A set from a `/garden-audit` report or a `/moc-propose` proposal": [2]}
    for title, numbers in needing.items():
        for number in numbers:
            assert f"you need them in step {number}" in _steps(_parts()[title])[0], title


def test_a_note_is_moved_before_its_set_goes():
    title, terms = UNNUMBERED
    assert _in_order(_flat(_parts()[title]), terms)


def test_the_release_notes_use_no_inner_name():
    visible = re.sub(r"\]\([^)]*\)", "]", _text(NOTES))
    assert (hit := INNER.search(visible)) is None, hit
    assert INNER.search("carries expected_line") and INNER.search("the wire")
