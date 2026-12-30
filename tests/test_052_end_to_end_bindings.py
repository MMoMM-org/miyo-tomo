#!/usr/bin/env python3
# version: 0.1.0
"""test_052_end_to_end_bindings.py — a whole `/inbox` in which a change has a neighbour or a namesake (052 T5.1).

A line of the suggestions document names its note by a number or by a name, and Pass 2 has to find that note again. By the wrong
count, or by the bare name, it finds another one: a note is entered under a heading the user was not shown, or one is deleted that
nobody filed. So every run here holds such another note, and what counts is the vault after the set was applied.

The run is that of `test_052_end_to_end.py`; `inbox_run_checks` says when the user edits and what must hold after every run. All data
is invented; every file goes to tmp_path.
"""
from __future__ import annotations

import re

import pytest

import hashi_stand_in as hashi
from inbox_run_checks import BODY, FAILED, IS, MOMENTS, NEEDS, WHOLE, drive, settled
from inbox_run_kit import (
    BLOCK, DAILY, DAYLOG, DOC, LATER_BLOCK, LOG, MOC, NOTES, OTHER, WANTED, WIRE, InboxRun, Stopped, note, of_day, tracker)
from producer_sweep_kit import INBOX, MOCS, Bench
from test_052_end_to_end_places import CLAIMED


@pytest.fixture
def start(tmp_path, monkeypatch, capsys):
    return lambda **kw: InboxRun(Bench(tmp_path, monkeypatch, capsys), **kw)


def deleted(run: InboxRun) -> set[str]:
    return {action["source_path"] for action in run.doc["actions"] if action["action"] == "delete_source"}


@pytest.mark.parametrize("without", [(), (DAYLOG,)], ids=["behind a note for the day only", "without one"])
def test_a_note_without_a_place_does_not_get_that_of_its_neighbour(start, without):
    """The document shows no placement for `Bad night`, so it may not end under the new heading of the others."""
    run = drive(start(without=without), {}, "after")
    assert "**Placement:**" not in run.vault.text(DOC).split("— Bad night\n")[1]
    assert {name for name, action in run.named.items() if action.get("new_section")} == {"enter Stairs", "enter Naps", "enter Resting"}
    assert settled(run) == {}
    section = run.files[MOC].split("## Short sleep\n")[1].split("> [!compass]")[0]
    assert "[[Resting]]" in section and "[[Bad night]]" not in section and "- [[Bad night]]" in run.files[MOC]


# ── A document that is not the last one ──────────────────────────────────────

BROOK, BROOK_TEXT = f"{INBOX}Brook.md", "A brook, private-water.\n"


def decided_after_a_later_run(run: InboxRun, *, json_file: bool = True) -> InboxRun:
    """The later run has replaced the files Pass 1 leaves on disk, and its one note is number S01 there as well."""
    run.triage()
    run.setup()
    run.recorded = run.files
    run.suggest()
    run.pass_1_again(BROOK, BROOK_TEXT, [note("By the brook")])
    run.approve()
    if not json_file:
        run.edit(WIRE, None)
    run.synthesize()
    run.built = run.files
    return run


@pytest.mark.parametrize("json_file, unclear, lacks", [
    (True, set(), set()),
    (False, {"Day", "Dream", "Nap", "Old", "Sleep"}, {  # and `Rest` lies in a subfolder, where Tomo does not look for a mere name
        *(f"delete {name}" for name in ("Day", "Dream", "Nap", "Nap.m4a", "Old", "Sleep", "Rest")), "file Resting", "enter Resting"}),
], ids=["with its JSON file", "without"])
def test_a_document_is_not_read_by_the_numbers_of_a_later_run(start, json_file, unclear, lacks):
    """The JSON file beside the document knows which notes it is about. Without that only their names are left, and no note is deleted
    by its name."""
    run = decided_after_a_later_run(start(), json_file=json_file)
    assert WHOLE - set(run.named) == lacks
    assert {line.split(" — ")[0] for line in run.relay if "Tomo cannot tell which note of this name the suggestion was made from" in line} == {
        f"- ⚠️ **Not deleted:** [[{name}]]" for name in unclear}
    assert settled(run) == {} and hashi.properties(run.files[BROOK])[1] == BROOK_TEXT


@pytest.mark.xfail(raises=AssertionError, strict=True, reason="open in T5.5: the text of a group is taken from the files of the last run")
def test_a_document_inserts_the_text_it_showed_and_not_that_of_a_later_run(start):
    run = decided_after_a_later_run(start())
    assert BLOCK in run.shown and LATER_BLOCK not in run.shown
    assert settled(run) == {} and BLOCK in run.files[LOG] and LATER_BLOCK not in run.files[LOG]


# ── Two notes with one name ──────────────────────────────────────────────────

GREEN, NIGHT = f"{INBOX}Tea.md", f"{INBOX}sub/Tea.md"
TEAS = {GREEN: "Green tea, from private-grocer.\n", NIGHT: "Slept long after a private-cup.\n"}
NIGHT_TAKEN = (("Source: [[100 Inbox/sub/Tea|Tea]]", "Accept"), ("", "Delete [[100 Inbox/sub/Tea|Tea]]"))


def two_teas(start, value: int) -> InboxRun:
    """`Day` and `sub/Tea` set the same tracker. So would the `Tea` in the inbox itself, but of that the user takes nothing, and it
    has to stay."""
    return start(files=TEAS, analysed={GREEN: [note("Green tea"), of_day(tracker("Sleep", OTHER, "inline_field"))],
                                       NIGHT: [of_day(tracker("Sleep", value, "inline_field"))]})


@pytest.mark.parametrize("edited, moment", [(None, "after"), *((path, moment) for path in TEAS for moment in MOMENTS)],
                         ids=lambda value: {None: "nobody edits", GREEN: "the other one edited", NIGHT: "its own note edited"}.get(value, value))
def test_a_tracker_deletes_its_own_note_and_not_the_other_of_that_name(start, edited, moment):
    """Bound by the name alone, the set deleted the `Tea` that nobody had filed. Of two notes that say the same about the day both go."""
    run = drive(two_teas(start, WANTED), {edited: lambda text: f"{text}mine\n"} if edited else {}, moment, skips=("Green tea",), ticks=NIGHT_TAKEN)
    assert set(run.named) == WHOLE | {"delete Tea"} and run.relay == []
    assert deleted(run) >= {DAYLOG, NIGHT} and GREEN not in deleted(run)
    assert settled(run) == ({"delete Tea": BODY} if edited == NIGHT else {})
    assert (NIGHT in run.files) == (edited == NIGHT) and DAYLOG not in run.files
    assert hashi.properties(run.files[GREEN])[1] == TEAS[GREEN] + ("mine\n" if edited == GREEN else "")
    assert f"Sleep:: {WANTED}\n" in run.files[DAILY]


def test_two_values_keep_the_note_of_each_and_the_other_of_that_name(start):
    """F2-AC8 with a namesake: neither value is taken, so both notes stay as well as the third."""
    run = drive(two_teas(start, OTHER), {}, "after", skips=("Green tea",), ticks=NIGHT_TAKEN)
    assert WHOLE - set(run.named) == {"set Sleep", "delete Day"} and not {GREEN, NIGHT, DAYLOG} & deleted(run)
    assert run.relay == [
        *(f"- ⚠️ **Not deleted:** [[{name}]] — a change that was to carry its content over is not in these instructions" for name in ("Day", "Tea")),
        *(f"- ⚠️ **Not changed:** `Sleep` in [[2026-12-27]] (from [[{name}]]) — another approved entry sets it to a different value"
          for name in ("Day", "Tea"))]
    assert settled(run) == {} and f"{IS}\n" in run.files[DAILY] and {GREEN, NIGHT, DAYLOG} <= set(run.files)


# ── Two notes from one source ────────────────────────────────────────────────

WALKS, TRIP, WALKING = f"{INBOX}Walks.md", f"{INBOX}Trip.md", f"{MOCS}Walking (MOC).md"
MEMBER = {"needs_new_moc": True, "proposed_moc_topic": "Walking", "candidate_mocs": []}
MADE = ("Morning walk", "Evening walk", "Long trip", "Hike")
NEW = {"create Walking (MOC)", "delete Walks", "delete Trip", *(f"{verb} {title}" for verb in ("file", "enter") for title in MADE)}


def two_notes_each(start) -> InboxRun:
    """Both notes of `Walks` belong to the MOC that is proposed, and of those of `Trip` the second only."""
    return start(files={WALKS: "Along the private-dike in the morning, home in the evening.\n", TRIP: "A long trip and a private-hike.\n"},
                 analysed={WALKS: [note("Morning walk", **MEMBER), note("Evening walk", **MEMBER)],
                           TRIP: [note("Long trip"), note("Hike", **MEMBER)]})


def taken(title: str) -> dict:
    return {f"{NOTES}{title}.md": "# mine\n"}


def not_filed(title: str) -> list[str]:
    return [f"- ⚠️ **Not deleted:** [[Walks]] — {CLAIMED}",
            f"- ⚠️ **Not filed:** [[{title}]] — there is already a note at its place. Its entry in [[Walking (MOC)]] is left out too"]


INTO_IT = {"enter Morning walk", "enter Evening walk", "enter Hike"}
OWN_MOC = {WALKING: "# mine\n\n> [!blocks] Key\n"}                    # with the place that the entries look for
NOT_CREATED = "- ⚠️ **Not created:** [[Walking (MOC)]] — there is already a note at its place. Its entries and the links to it are left out too"
BY_ITS_SOURCE = pytest.mark.xfail(raises=Stopped, strict=True, reason=(
    "found here, older than spec 052: the coverage check looks a note that was left out up by its source and takes the first one, so it misses the "
    "other and stops the run"))


@pytest.mark.parametrize("edits, moment, skips, lacks, lines, left", [
    pytest.param({}, "after", (), set(), [], {}, id="nobody edits"),
    pytest.param({}, "after", ("Evening walk",), {"file Evening walk", "enter Evening walk"}, [], {}, id="one is not approved"),
    pytest.param(taken("Morning walk"), "between", (), {"file Morning walk", "enter Morning walk", "delete Walks"}, not_filed("Morning walk"), {},
                 id="the place of the first is taken-between"),
    pytest.param(taken("Evening walk"), "between", (), {"file Evening walk", "enter Evening walk", "delete Walks"}, not_filed("Evening walk"), {},
                 id="the place of the second is taken-between", marks=BY_ITS_SOURCE),
    pytest.param(taken("Evening walk"), "after", (), set(), [], {"file Evening walk": FAILED, "enter Evening walk": NEEDS, "delete Walks": NEEDS},
                 id="the place of the second is taken-after"),
    pytest.param(OWN_MOC, "between", (), {"create Walking (MOC)", *INTO_IT}, [NOT_CREATED], {}, id="the user made the MOC-between"),
    pytest.param(OWN_MOC, "after", (), set(), [], {"create Walking (MOC)": FAILED, **dict.fromkeys(INTO_IT, NEEDS)},
                 id="the user made the MOC-after"),
])
def test_a_new_moc_gets_the_notes_it_was_proposed_for(start, edits, moment, skips, lacks, lines, left):
    """`Long trip` has the source of a member and is none. What is not filed is not entered, and its source stays."""
    run = drive(two_notes_each(start), edits, moment, skips=skips, ticks=(("Proposed MOC: Walking", "Approve"),))
    assert (WHOLE | NEW) - set(run.named) == lacks and set(run.named) <= WHOLE | NEW and run.relay == lines
    assert settled(run) == left
    missing = {name.removeprefix("enter ") for name in lacks | left.keys()}
    assert sorted(re.findall(r"^- \[\[(.*)\]\]$", run.files[WALKING], re.M)) == [
        title for title in ("Evening walk", "Hike", "Morning walk") if title not in missing]
    assert (WALKS in run.files) == ("delete Walks" in lacks | left.keys()) and TRIP not in run.files
    assert all(run.files[path] == text for path, text in edits.items())


@pytest.mark.parametrize("edits, left", [
    ({}, {"delete Walks again": "skipped-already"}),
    (taken("Morning walk"), {"file Morning walk": FAILED, **dict.fromkeys(("enter Morning walk", "delete Walks", "delete Walks again"), NEEDS)}),
], ids=["nobody edits", "the place of the other is taken"])
def test_a_source_marked_for_deletion_waits_for_the_other_note_made_of_it(start, edits, left):
    """The user marks `Walks` for deletion where `Evening walk` is proposed, and takes `Morning walk`."""
    def marked(text: str) -> str:
        head, block = text.split("— Evening walk\n")
        return f"{head}— Evening walk\n" + block.replace("- [x] Approve\n", "- [ ] Approve\n- [x] Delete source\n", 1)
    run = drive(two_notes_each(start), {DOC: marked}, "between", ticks=(("Proposed MOC: Walking", "Approve"),))
    assert set(run.named) == (WHOLE | NEW | {"delete Walks again"}) - {"file Evening walk", "enter Evening walk"} and run.relay == []
    for path, text in edits.items():
        run.edit(path, text)
    assert settled(run) == left and (WALKS in run.files) == bool(edits)
