#!/usr/bin/env python3
# version: 0.2.0
"""test_052_end_to_end_trackers.py — a whole `/inbox` whose user sets the trackers too (052 T5.1).

PRD F2, SDD "a tracker (traced)". The run is that of `test_052_end_to_end.py`; `inbox_run_checks` says when the user edits and what
must hold after every run.

All data is invented; every file goes to tmp_path.
"""
from __future__ import annotations

import pytest

from inbox_run_checks import IS, LINE, MOMENTS, NEEDS, WHOLE, drive, settled, swap
from inbox_run_kit import DAILY, DOC, NAP, OTHER, VAULT, WANTED, InboxRun, of_day, tracker
from producer_sweep_kit import Bench


@pytest.fixture
def start(tmp_path, monkeypatch, capsys):
    return lambda **kw: InboxRun(Bench(tmp_path, monkeypatch, capsys), **kw)


TRACKERS = {  # field, what the user writes: value shown and expected when written during the analysis; what Hashi says when later
    "another number": ("Sleep", swap(IS, f"Sleep:: {OTHER}"), str(OTHER), LINE),
    "a zero": ("Sleep", swap(IS, "Sleep:: 0"), "0", LINE),
    "nothing": ("Sleep", swap(IS, "Sleep::"), "", LINE),
    "the proposed number": ("Sleep", swap(IS, f"Sleep:: {WANTED}"), None, "skipped-already"),
    "another text": ("Calm", swap("private-calm", "mine"), "mine", LINE),
    "a tick": ("Walk", swap("[ ]", "[x]"), None, "skipped-already"),
}


@pytest.mark.parametrize("moment", MOMENTS)
@pytest.mark.parametrize("name", TRACKERS)
def test_a_tracker_the_user_set_is_shown_or_kept(start, name, moment):
    """SDD "a tracker (traced)": F2-AC1, F2-AC3, F2-AC6."""
    field, change, shown, outcome = TRACKERS[name]
    there_before = moment == "during" and shown is None
    run = drive(start(), {DAILY: change}, moment, trackers=[f for f in ("Sleep", "Calm", "Walk") if f != field or not there_before])
    mine, document = run.files[DAILY], run.files[DOC]
    assert WHOLE - set(run.named) == ({f"set {field}"} if there_before else set())
    assert (f"- **{field}** → " in document) != there_before == (f"- [[2026-12-27]]: **{field}** is " in document)
    if moment == "during" and not there_before:
        assert run.named[f"set {field}"][LINE] == shown
    left = settled(run)
    if moment == "during":
        assert left == {}
    else:
        assert left == {f"set {field}": outcome, **({"delete Day": NEEDS} if outcome == LINE else {})}
        user_line = next(line for line in mine.split("\n") if line.lstrip("> ").startswith(f"{field}:")) if field != "Walk" else "- [x] Walk"
        assert user_line in run.files[DAILY].split("\n")


def test_what_is_not_ticked_is_not_in_the_set_and_its_source_stays_until_it_is_asked_for(start):
    """F2-AC2."""
    run = drive(start(), {}, "after", trackers=("Calm", "Walk"))
    assert WHOLE - set(run.named) == {"set Sleep"} and settled(run) == {}
    assert f"{IS}\n" in run.files[DAILY]


def test_two_values_for_one_tracker_are_both_left_out_and_both_sources_kept(start):
    """F2-AC8."""
    run = start()
    run.analysed[NAP] = [*run.analysed[NAP], of_day(tracker("Sleep", OTHER, "inline_field"))]
    drive(run, {}, "after", ticks=((f"→ `{OTHER}`", "Accept"),))
    assert WHOLE - set(run.named) == {"set Sleep", "delete Day", "delete Nap", "delete Nap.m4a"}
    left_out = "a change that was to carry its content over is not in these instructions"
    assert run.relay == [
        *(f"- ⚠️ **Not deleted:** [[{name}]] — {left_out}" for name in ("Day", "Nap", "Nap.m4a")),
        *(f"- ⚠️ **Not changed:** `Sleep` in [[2026-12-27]] (from [[{stem}]]) — another approved entry sets it to a different value"
          for stem in ("Day", "Nap"))]
    assert settled(run) == {} and f"{IS}\n" in run.files[DAILY]


@pytest.mark.parametrize("now, left", [("Sleep::", {}), ("Sleep:: ", {}), ("Sleep:: 0", {"set Sleep": LINE, "delete Day": NEEDS}),
                                       ("Sleep:: false", {"set Sleep": LINE, "delete Day": NEEDS})])
@pytest.mark.parametrize("was", ["no note", "no value"])
def test_a_tracker_that_had_no_value(start, was, now, left):
    """F2-AC7: the user begins the daily note between the passes."""
    day = VAULT[DAILY].replace(IS, now).replace("private-calm", "")
    run = start(**({"without": (DAILY,)} if was == "no note" else {"files": {DAILY: day.replace(now, "Sleep:: ")}}))
    drive(run, {DAILY: day} if run.files.get(DAILY) != day else {}, "between")
    assert {run.named[f"set {field}"][LINE] for field in ("Sleep", "Calm")} == {""}
    assert settled(run) == left


@pytest.mark.parametrize("unread, reason", [
    (("suggest",), "the daily note has a value there that the suggestions did not show"),
    (("suggest", "synthesize"), "Tomo could not read the note")], ids=["then read", "never read"])
def test_a_value_the_document_could_not_show_is_not_replaced(start, unread, reason):
    """SDD "Current tracker value unknown": the user never saw what would be replaced, so the change is left out."""
    run = drive(start(), {}, "after", refused={step: {"read_note": DAILY} for step in unread})
    assert run.vault.text(DOC).count("(current value unknown)") == 3
    assert WHOLE - set(run.named) == {"set Sleep", "set Calm", "delete Day"}
    assert run.relay == ["- ⚠️ **Not deleted:** [[Day]] — a change that was to carry its content over is not in these instructions", *(
        f"- ⚠️ **Not changed:** `{field}` in [[2026-12-27]] (from [[Day]]) — {reason}" for field in ("Sleep", "Calm"))]
    assert settled(run) == {} and f"{IS}\n" in run.files[DAILY]


def test_a_value_the_document_could_not_show_is_set_where_there_is_none(start):
    """The same row: a tracker without a value has nothing to lose."""
    blank = VAULT[DAILY].replace(IS, "Sleep::").replace("private-calm", "")
    run = drive(start(files={DAILY: blank}), {}, "after", refused={"suggest": {"read_note": DAILY}})
    assert set(run.named) == WHOLE and {run.named[f"set {field}"][LINE] for field in ("Sleep", "Calm")} == {""}
    assert settled(run) == {} and f"Sleep:: {WANTED}\n" in run.files[DAILY]
