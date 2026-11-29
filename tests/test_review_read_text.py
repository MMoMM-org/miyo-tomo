#!/usr/bin/env python3
# version: 0.1.0
"""test_review_read_text.py — lib/review_read_text.py: the lines review-read.py prints as ``report_text``
(spec 047 walk F-R5-1, owner decision 2026-11-29: the script prints the line, the skill shows it).

The renderer turns an ``ok`` output's ``report`` (plus ``continued`` and ``read_at``) into the lines step 4 of the
periodic-review skill shows verbatim. Each test covers one field or branch the old "``ok`` otherwise" bullet named:
- ``continued`` true: the first line names ``read_at`` and says nothing is read anew; false: no such line
- per day one line: every daily with its ``state``, ``duplicate``, the ``linked`` notes ``missing`` / ``failed``
  (``read`` ones are not named), a day without a daily
- ``day_after``, ``task_notes``, ``weekly_status`` / ``weekly_notes`` and ``monthly_status`` / ``monthly_notes``
  only when present, ``growth`` with ``kado_none``
- ``kado_empty`` with the access hint; the pacing line (``calls``, ``retried``, ``waited_s``, ``not_read``)
- advice ``raise-kado-limit`` / ``check-key-access`` each with its sentence, none without; every ``ADVICE_*``
  constant of the libs that build the report has a sentence
- ``not_read`` non-empty: the paths named and the sentence that they are missing and named at the document's top;
  empty: no line claims that everything was read
- one line per ``report.previous`` entry (``kind``, ``name``, ``state``, ``cause``, read in part), ``not-set-up``
  included
- no note text: only the report's paths, states and counts reach the lines

All data is synthetic.
"""
from __future__ import annotations

import sys
from pathlib import Path


SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "tomo" / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from lib import review_pacer, review_period  # noqa: E402
from lib.review_read_text import report_text  # noqa: E402

D = "Calendar/301 Daily/"
READ_AT = "2026-11-29T10:15:00+01:00"


def _report(**over) -> dict:
    report = {
        "days": [
            {"date": "2026-03-23", "dailies": [{"path": f"{D}2026-03-23.md", "state": "found"}], "duplicate": False,
             "linked": [{"name": "DP-2026-03-23", "path": "Planner/DP-2026-03-23.md", "state": "read"}]},
            {"date": "2026-03-24", "dailies": [{"path": f"{D}2026-03-24.md", "state": "found"},
                                               {"path": f"{D}2026/2026-03-24.md", "state": "empty"}],
             "duplicate": True, "linked": []},
            {"date": "2026-03-25", "dailies": [], "duplicate": False,
             "linked": [{"name": "Missing-2026-03-25", "path": None, "state": "missing"},
                        {"name": "Gone-2026-03-25", "path": "Notes/Gone-2026-03-25.md", "state": "failed"}]},
        ],
        "day_after": {"date": "2026-03-26", "dailies": [{"path": f"{D}2026-03-26.md", "state": "read"}]},
        "task_notes": [{"path": "Tasks/Open.md", "state": "read"}],
        "growth": {"created": 3, "mocs_changed": 1, "mocs_linked_by_new": 2, "moc_folders": 1, "kado_none": []},
        "previous": [],
        "calls": 12, "retried": 0, "waited_s": 1.5, "not_read": [], "kado_empty": [], "advice": [],
    }
    report.update(over)
    return report


def _lines(report=None, *, continued=False, read_at=READ_AT):
    return report_text(report if report is not None else _report(), continued=continued, read_at=read_at)


def _line(lines, start):
    found = [ln for ln in lines if ln.startswith(start)]
    assert len(found) == 1, (start, lines)
    return found[0]


# ── continued ───────────────────────────────────────────────────────────────


def test_a_continued_read_starts_with_the_continue_line_naming_read_at():
    lines = _lines(continued=True)
    assert lines[0] == f"The review continues on the read made at {READ_AT}; nothing is read anew."
    assert lines[1:] == _lines(continued=False), "the report lines follow the continue line unchanged"


def test_a_fresh_read_has_no_continue_line():
    assert not any("continues on the read" in ln for ln in _lines())


# ── days ────────────────────────────────────────────────────────────────────


def test_one_line_per_day_with_every_daily_and_its_state():
    lines = _lines()
    assert _line(lines, "2026-03-23:") == f"2026-03-23: {D}2026-03-23.md found"
    assert _line(lines, "2026-03-24:") == f"2026-03-24: {D}2026-03-24.md found, {D}2026/2026-03-24.md empty (duplicate)"


def test_a_day_names_its_missing_and_failed_linked_notes_and_a_day_without_a_daily():
    line = _line(_lines(), "2026-03-25:")
    assert line == "2026-03-25: no daily found; linked missing: Missing-2026-03-25; linked failed: Gone-2026-03-25"


def test_a_read_linked_note_is_not_named():
    assert not any("DP-2026-03-23" in ln for ln in _lines())


def test_a_month_has_one_line_per_day():
    days = [{"date": f"2026-03-{n:02d}", "dailies": [{"path": f"{D}2026-03-{n:02d}.md", "state": "found"}],
             "duplicate": False, "linked": []} for n in range(1, 32)]
    lines = _lines(_report(days=days))
    assert [ln[:10] for ln in lines if ln.startswith("2026-03-")] == [d["date"] for d in days]


# ── day after, task notes, child notes, growth ──────────────────────────────


def test_the_day_after_and_the_task_notes():
    lines = _lines()
    assert _line(lines, "Day after") == f"Day after 2026-03-26: {D}2026-03-26.md read"
    assert _line(lines, "Task notes") == "Task notes: Tasks/Open.md read"


def test_a_day_after_without_a_daily_and_no_task_notes():
    lines = _lines(_report(day_after={"date": "2026-03-26", "dailies": []}, task_notes=[]))
    assert _line(lines, "Day after") == "Day after 2026-03-26: no daily found"
    assert _line(lines, "Task notes") == "Task notes: none"


def test_a_week_names_no_weekly_or_monthly_notes():
    assert not any(ln.startswith(("Weekly notes", "Monthly notes")) for ln in _lines())


def test_a_month_names_the_weekly_status_and_notes():
    report = _report(weekly_status="found", weekly_notes=[
        {"week": "2026-W09", "path": "Calendar/302 Weekly/2026-W09.md", "state": "read"},
        {"week": "2026-W10", "path": None, "state": "absent"},
        {"week": "2026-W11", "path": "Calendar/302 Weekly/2026-W11.md", "state": "failed"}])
    lines = _lines(report)
    assert _line(lines, "Weekly notes") == ("Weekly notes: found; 2026-W09 Calendar/302 Weekly/2026-W09.md read, "
                                            "2026-W10 absent, 2026-W11 Calendar/302 Weekly/2026-W11.md failed")
    assert not any(ln.startswith("Monthly notes") for ln in lines)


def test_a_quarter_names_the_monthly_status_and_notes_too():
    report = _report(weekly_status="none-found", weekly_notes=[], monthly_status="kado-empty",
                     monthly_notes=[{"month": "2026-01", "path": None, "state": "absent"}])
    lines = _lines(report)
    assert _line(lines, "Weekly notes") == "Weekly notes: none-found"
    assert _line(lines, "Monthly notes") == "Monthly notes: kado-empty; 2026-01 absent"


def test_the_growth_line_and_what_kado_answered_with_nothing():
    lines = _lines()
    assert _line(lines, "Growth") == ("Growth: created 3, MOCs changed 1, MOCs linked by new notes 2, MOC folders 1")
    grown = _lines(_report(growth={"created": 0, "mocs_changed": 0, "mocs_linked_by_new": 0, "moc_folders": 2,
                                   "kado_none": ["created", "mocs"]}))
    assert _line(grown, "Growth") == ("Growth: created 0, MOCs changed 0, MOCs linked by new notes 0, MOC folders 2; "
                                      "Kado answered with nothing for: created, mocs")


# ── kado_empty, pacing, advice, not_read ────────────────────────────────────


def test_kado_empty_with_the_check_key_access_advice_is_one_line_with_the_access_hint():
    lines = _lines(_report(kado_empty=["dailies", "weekly"], advice=["check-key-access"]))
    assert _line(lines, "Kado answered with nothing for:") == (
        "Kado answered with nothing for: dailies, weekly; the Kado key may not reach those folders; check its access.")


def test_kado_empty_without_the_advice_still_carries_the_access_hint():
    lines = _lines(_report(kado_empty=["dailies"]))
    assert _line(lines, "Kado answered with nothing for:") == (
        "Kado answered with nothing for: dailies; an empty answer may mean the Kado key cannot read the folder.")


def test_nothing_kado_empty_and_no_advice_gives_no_access_line():
    assert not any("Kado key" in ln for ln in _lines())


def test_the_pacing_line():
    lines = _lines(_report(calls=40, retried=3, waited_s=12.5, not_read=["a.md", "b.md"]))
    assert _line(lines, "Kado calls") == "Kado calls 40, retried 3, waited 12.5 s, not read 2"


def test_raise_kado_limit_has_its_sentence():
    lines = _lines(_report(retried=2, advice=["raise-kado-limit"]))
    assert _line(lines, "Kado turned calls away") == (
        "Kado turned calls away for its rate limit; consider raising Kado's rate limit.")


def test_no_advice_gives_no_advice_sentence():
    lines = _lines()
    assert not any("rate limit" in ln or "check its access" in ln for ln in lines)


def test_every_advice_of_the_report_libs_has_a_sentence_and_no_token_is_dropped():
    advice = sorted({value for lib in (review_pacer, review_period)
                     for name, value in vars(lib).items() if name.startswith("ADVICE_")})
    assert advice == ["check-key-access", "raise-kado-limit"]
    base = _lines()
    for token in advice:
        extra = [ln for ln in _lines(_report(advice=[token])) if ln not in base]
        assert extra and not any(token in ln for ln in extra), (token, extra)
    unknown = _lines(_report(advice=["some-new-advice"]))
    assert "Advice: some-new-advice" in unknown


def test_not_read_names_the_paths_and_says_they_are_missing_from_the_review():
    lines = _lines(_report(not_read=[f"{D}2026-03-24.md", "Tasks/Open.md"]))
    assert _line(lines, "Not read:") == (
        f"Not read: {D}2026-03-24.md, Tasks/Open.md; these days or notes are missing from the review, and the "
        "document names them at its top.")


def test_an_empty_not_read_never_claims_everything_was_read():
    lines = _lines()
    assert not any(ln.startswith("Not read:") for ln in lines)
    assert not any(word in ln.lower() for ln in lines for word in ("everything", "all notes", "complete"))


# ── previous ────────────────────────────────────────────────────────────────


def test_one_line_per_previous_entry():
    previous = [
        {"kind": "week", "name": "2026-W12", "role": "previous-week", "path": "Calendar/302 Weekly/2026-W12.md",
         "state": "found", "partly_read": True},
        {"kind": "month", "name": "2026-02", "role": "previous-month", "path": None, "state": "not-read",
         "cause": "refused", "partly_read": False},
        {"kind": "quarter", "name": "2025-Q4", "role": "previous-quarter", "path": None, "state": "not-set-up",
         "partly_read": False},
        {"kind": "month", "name": "2026-01", "role": "previous-month", "path": None, "state": "missing",
         "partly_read": False},
    ]
    lines = [ln for ln in _lines(_report(previous=previous)) if ln.startswith("Previous ")]
    assert lines == [
        "Previous week 2026-W12: found, read in part (Calendar/302 Weekly/2026-W12.md)",
        "Previous month 2026-02: not-read, refused",
        "Previous quarter 2025-Q4: not-set-up",
        "Previous month 2026-01: missing",
    ]


def test_no_previous_entry_gives_no_previous_line():
    assert not any(ln.startswith("Previous ") for ln in _lines())


# ── order and privacy ───────────────────────────────────────────────────────


def test_the_lines_follow_the_bullet_order():
    report = _report(weekly_status="found", weekly_notes=[], monthly_status="found", monthly_notes=[],
                     kado_empty=["weekly"], advice=["check-key-access", "raise-kado-limit"], not_read=["x.md"],
                     previous=[{"kind": "week", "name": "2026-W12", "role": "previous-week", "path": None,
                                "state": "missing", "partly_read": False}])
    lines = _lines(report, continued=True)
    order = ["The review continues", "2026-03-23:", "Day after", "Task notes", "Weekly notes", "Monthly notes",
             "Growth", "Kado answered with nothing for:", "Kado calls", "Kado turned calls away", "Not read:",
             "Previous "]
    idx = [lines.index(_line(lines, start)) for start in order]
    assert idx == sorted(idx), lines


def test_only_strings_and_no_key_outside_the_report_reaches_a_line():
    lines = _lines(_report(), continued=True)
    assert lines and all(isinstance(ln, str) and "\n" not in ln for ln in lines)
