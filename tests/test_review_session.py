#!/usr/bin/env python3
# version: 0.3.9
"""test_review_session.py — Behavioural tests for review-session.py (spec 045 T2.2, T2.3, T4.3).

Covers the session start, the setup preview and the confirmed-input step, on
tests/review_fake_vault:
- start: no argument is the last finished week under the configured rule,
  `month` the last finished month; every argument form yields the request
  (with its first and last day) or an error with kind, expectation and one
  example; `@` notes resolve under the configured names or give
  not-periodic-note; week 53 and year-spanning weeks resolve under the rule
- start: a bare argument while any review is listed carries no runnable
  request (`request` null, `request_withheld: open-reviews`); a named period,
  a kind word (`month`), `setup` and an argument error are never withheld
- start: `setup` returns the current values (null without a setup, pointers
  when broken); the missing setup is reported per kind
- start: open review documents are found by tomo.doc_type=review in the inbox
  with one read_frontmatter per hit, also when renamed, listed by period with
  the state from lib/review_state, ordered under the configured week format
  and rule (not the ISO default); an unreadable document is skipped, not
  hidden; no inbox lists nothing and says so; an argument error spends no call
- start: Kado unreachable / auth give status stopped; stdout carries no note text
- match: the week rule inferred from journal-start-date / day-heading links,
  ambiguous on contradicting starts, partial headings or no dates at all,
  default when there is nothing to compare with; a configured rule wins over
  the inference; two notes with the same stem are both checked and listed
- match: ISO names give GGGG-[W]WW + Monday; Sunday-dated names give the
  Sunday rule and gggg-[W]ww; a Sunday rule given by flags re-lists the ISO
  notes it no longer matches and reports week_rule `given` (the user's answer
  stands, so the skill's `ambiguous` question is asked once); --first-day and
  --min-days only together
- match: a found listing without a parsing name says "no notes to compare";
  an empty listing is folder_listing kado-none, never "no notes"
- match: template kinds plain|templater|missing|unreadable (no-access hint),
  place and daily sections proposed from the templates, configured values win
- match: unsafe-format stops before any Kado call; Kado unreachable / auth
  stop the preview; format problems are listed
- match: the daily-path fix only when the folder lookup finds the other spelling
- match never requests the Obsidian plugin config (.obsidian) from Kado
- setup-input: a confirmed proposal becomes a schema-valid writer input;
  invalid input returns pointers; nothing is written then
- exit codes: 0 for every outcome, 2 for a bad invocation, 1 + class name only
  on an unexpected exception; stdout never carries note text
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest
import yaml

TESTS_DIR = Path(__file__).resolve().parent
SCRIPTS_DIR = TESTS_DIR.parent / "tomo" / "scripts"
SCRIPT_PATH = SCRIPTS_DIR / "review-session.py"
sys.path.insert(0, str(SCRIPTS_DIR))
sys.path.insert(0, str(TESTS_DIR))

from review_fake_vault import ReviewFakeVault  # noqa: E402
from lib.kado_client import KadoAuthError, KadoConnectionError, KadoToolError  # noqa: E402
from lib import review_config as rc  # noqa: E402

TODAY = "2026-11-11"
WEEKLY = "Calendar/302 Weekly/"
MONTHLY = "Calendar/303 Monthly/"
DAILY = "Calendar/301 Daily/"
TEMPLATES = "X/Templates/"
BODY_MARKER = "BODY-MARKER-9c1e private journal line"
FM_MARKER = "FM-MARKER-4b7d frontmatter value start never echoes"

WEEK_TEMPLATE = (
    "---\nweek: <% tw %>\n---\n"
    "# Weekly Review: <%\"[\"%>[<% tw %>]]\n\n## Theme of the week\n\n## Overview\n\n"
    "### Habits\n\n```dataview\n# not a heading\n```\n\n## In my own words\n"
)
MONTH_TEMPLATE = "# Monthly Review\n\n## Theme of the Month\n\n## Reflections\n"
DAY_TEMPLATE = (
    "## Habit\n\n## [[DP-<% tp.date.now(\"YYYY-MM-DD\") %>|Dayplanner]]\n\n"
    "## Daily Log\n\n## End of the Day\n"
)


def _weekly(name: str, start: str | None = None, headings=(), locale="de") -> str:
    front = ["---", f"locale: {locale}", f"week: {name}"]
    if start is not None:
        front.append(f"journal-start-date: {start}")
    front.append("---")
    body = [f"# Weekly Review: [[{name}]]", "", BODY_MARKER, ""]
    for day in headings:
        body += [f"### [[{day}|{day} Day]]", "", f"{BODY_MARKER} {day}", ""]
    return "\n".join(front + body) + "\n"


def _iso_files() -> dict:
    files = {
        WEEKLY + "2026-W13.md": _weekly("2026-W13", "2026-03-23"),
        WEEKLY + "2026-W12.md": _weekly("2026-W12", "2026-03-16"),
        WEEKLY + "2026-W11.md": _weekly("2026-W11", "2026-03-09"),
        WEEKLY + "2026-W10.md": _weekly("2026-W10", "2026-03-02"),
        WEEKLY + "2026-W09.md": _weekly("2026-W09", "2026-02-23"),
        WEEKLY + "2026-W14.md": _weekly("2026-W14"),
        WEEKLY + "2025/2025-W50.md": _weekly("2025-W50", "2025-12-08"),
        WEEKLY + "Weekly Index.md": "# Index\n\n" + BODY_MARKER + "\n",
    }
    return files


def _templates() -> dict:
    return {
        TEMPLATES + "t_week.md": WEEK_TEMPLATE,
        TEMPLATES + "t_month.md": MONTH_TEMPLATE,
        TEMPLATES + "t_day.md": DAY_TEMPLATE,
    }


@pytest.fixture
def mod():
    spec = importlib.util.spec_from_file_location("review_session", SCRIPT_PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module      # the script's dataclasses resolve their module here
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def instance(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "config").mkdir()
    (tmp_path / "profiles").mkdir()
    profile = {"concept_defaults": {
        "inbox": "100 Inbox/",
        "calendar": {"granularities": {
            "daily": {"enabled": True, "path": DAILY},
            "weekly": {"enabled": True, "path": WEEKLY},
            "monthly": {"enabled": True, "path": MONTHLY},
        }},
    }}
    (tmp_path / "profiles" / "miyo.yaml").write_text(yaml.safe_dump(profile), encoding="utf-8")
    return tmp_path


def _config(instance: Path, *, templates=None, daily_path=None, naming=None, review=None) -> None:
    cfg: dict = {"concepts": {"inbox": "100 Inbox/"}}
    if daily_path is not None:
        cfg["concepts"]["calendar"] = {"granularities": {"daily": {"enabled": True, "path": daily_path}}}
    if templates is not None:
        cfg["templates"] = templates
    if naming is not None:
        cfg["naming"] = {"calendar_patterns": naming}
    if review is not None:
        cfg["review"] = review
    (instance / "config" / "vault-config.yaml").write_text(yaml.safe_dump(cfg), encoding="utf-8")


def _templates_config(**mapping) -> dict:
    return {"base_path": TEMPLATES, "mapping": mapping}


def _run(mod, monkeypatch, capsys, argv, fake: ReviewFakeVault):
    monkeypatch.setattr(mod, "KadoClient", fake)
    code = mod.main(["--profiles-dir", "profiles"] + argv)
    out, err = capsys.readouterr()
    assert not any(".obsidian" in p for p in fake.paths_seen), "plugin config requested (ADR-7)"
    assert BODY_MARKER not in out and BODY_MARKER not in err
    return code, (json.loads(out) if out else None), out, err


def _match(mod, monkeypatch, capsys, fake, *extra, kind="week"):
    return _run(mod, monkeypatch, capsys, ["match", "--kind", kind, "--today", TODAY, *extra], fake)


# ---------------------------------------------------------------- match: week rule

def test_match_infers_iso_from_journal_start_dates(mod, instance, monkeypatch, capsys):
    _config(instance, templates=_templates_config(weekly="t_week.md"))
    fake = ReviewFakeVault({**_iso_files(), **_templates()})
    code, out, *_ = _match(mod, monkeypatch, capsys, fake)
    assert code == 0 and out["status"] == "ok" and out["kind"] == "week"
    p, ev = out["proposal"], out["evidence"]
    assert p["folder"] == WEEKLY
    assert p["format"] == "GGGG-[W]WW"
    assert (p["first_day"], p["min_days"]) == ("monday", 4)
    assert ev["week_rule"] == "inferred"
    assert ev["folder_listing"] == "found"
    assert ev["notes_checked"] == 7
    assert sorted(ev["matched"]) == ["2025-W50", "2026-W09", "2026-W10", "2026-W11", "2026-W12", "2026-W13", "2026-W14"]
    assert ev["unmatched"] == ["Weekly Index"]
    assert p["language"] == "de"
    assert ev["format_problems"] == []
    assert "error" not in out


def test_match_infers_the_rule_from_day_heading_links(mod, instance, monkeypatch, capsys):
    _config(instance)
    days = [f"2026-03-{d:02d}" for d in range(16, 23)]
    fake = ReviewFakeVault({WEEKLY + "2026-W12.md": _weekly("2026-W12", headings=days)})
    code, out, *_ = _match(mod, monkeypatch, capsys, fake)
    assert out["evidence"]["week_rule"] == "inferred"
    assert (out["proposal"]["first_day"], out["proposal"]["min_days"]) == ("monday", 4)
    assert ("read_note", WEEKLY + "2026-W12.md") in fake.events


def test_match_partial_day_headings_do_not_count_as_dates(mod, instance, monkeypatch, capsys):
    _config(instance)
    fake = ReviewFakeVault({WEEKLY + "2026-W12.md": _weekly("2026-W12", headings=["2026-03-18", "2026-03-19", "2026-03-20"])})
    code, out, *_ = _match(mod, monkeypatch, capsys, fake)
    assert out["evidence"]["week_rule"] == "ambiguous"
    assert out["evidence"]["notes_checked"] == 1


def test_match_contradicting_starts_are_ambiguous(mod, instance, monkeypatch, capsys):
    _config(instance)
    fake = ReviewFakeVault({
        WEEKLY + "2026-W13.md": _weekly("2026-W13", "2026-03-23"),   # Monday
        WEEKLY + "2026-W12.md": _weekly("2026-W12", "2026-03-15"),   # Sunday
    })
    code, out, *_ = _match(mod, monkeypatch, capsys, fake)
    assert out["evidence"]["week_rule"] == "ambiguous"
    assert (out["proposal"]["first_day"], out["proposal"]["min_days"]) == ("monday", 4)
    assert out["proposal"]["format"] == "GGGG-[W]WW"


def test_match_notes_without_dates_are_ambiguous(mod, instance, monkeypatch, capsys):
    _config(instance)
    fake = ReviewFakeVault({WEEKLY + "2026-W13.md": _weekly("2026-W13"), WEEKLY + "2026-W12.md": _weekly("2026-W12")})
    code, out, *_ = _match(mod, monkeypatch, capsys, fake)
    assert out["evidence"]["week_rule"] == "ambiguous"
    assert sorted(out["evidence"]["matched"]) == ["2026-W12", "2026-W13"]


def test_match_infers_a_sunday_rule_from_sunday_starts(mod, instance, monkeypatch, capsys):
    _config(instance)
    fake = ReviewFakeVault({
        WEEKLY + "2026-W10.md": _weekly("2026-W10", "2026-03-01"),   # SDD walkthrough: (Sun, 1) -> 2026-W10
        WEEKLY + "2026-W09.md": _weekly("2026-W09", "2026-02-22"),
    })
    code, out, *_ = _match(mod, monkeypatch, capsys, fake)
    p, ev = out["proposal"], out["evidence"]
    assert ev["week_rule"] == "inferred"
    assert (p["first_day"], p["min_days"]) == ("sunday", 1)
    assert p["format"] == "gggg-[W]ww"
    assert sorted(ev["matched"]) == ["2026-W09", "2026-W10"] and ev["unmatched"] == []
    assert ev["format_problems"] == []


def test_match_week_1_note_pins_min_days(mod, instance, monkeypatch, capsys):
    _config(instance)
    # 2027-01-01 is a Friday: Monday-first week 1 starts 2026-12-28 only when min_days <= 3.
    fake = ReviewFakeVault({WEEKLY + "2027-W01.md": _weekly("2027-W01", "2026-12-28")})
    code, out, *_ = _match(mod, monkeypatch, capsys, fake, "--today", "2027-03-01")
    assert out["evidence"]["week_rule"] == "inferred"
    assert (out["proposal"]["first_day"], out["proposal"]["min_days"]) == ("monday", 1)
    assert out["proposal"]["format"] == "gggg-[W]ww"
    assert out["evidence"]["matched"] == ["2027-W01"]


def test_match_sunday_flags_relist_the_iso_notes_as_unmatched(mod, instance, monkeypatch, capsys):
    _config(instance)
    fake = ReviewFakeVault(_iso_files())
    code, out, *_ = _match(mod, monkeypatch, capsys, fake, "--first-day", "sunday", "--min-days", "1")
    p, ev = out["proposal"], out["evidence"]
    assert (p["first_day"], p["min_days"]) == ("sunday", 1)
    assert p["format"] == "gggg-[W]ww"
    assert ev["week_rule"] == "given"             # the flags are the user's answer; the notes' verdict is replaced
    assert sorted(ev["unmatched"]) == ["2025-W50", "2026-W09", "2026-W10", "2026-W11", "2026-W12", "2026-W13", "Weekly Index"]
    assert ev["matched"] == ["2026-W14"]           # undated: matched by name alone


def test_match_with_the_week_flags_reports_given_so_the_question_is_asked_once(mod, instance, monkeypatch, capsys):
    """Phase 6 final fix round: the skill asks the week question on `ambiguous` only. The rerun after the
    answer carries `--first-day`/`--min-days`; the notes still disagree, so reporting their verdict made a
    literal model ask a second time, and after every Correct rerun. With the flags `week_rule` is `given`."""
    _config(instance)
    contradicting = {
        WEEKLY + "2026-W13.md": _weekly("2026-W13", "2026-03-23"),   # Monday
        WEEKLY + "2026-W12.md": _weekly("2026-W12", "2026-03-15"),   # Sunday
    }
    _, first, *_ = _match(mod, monkeypatch, capsys, ReviewFakeVault(contradicting))
    assert first["evidence"]["week_rule"] == "ambiguous", "without the flags: what the notes showed, as before"

    _, rerun, *_ = _match(mod, monkeypatch, capsys, ReviewFakeVault(contradicting),
                          "--first-day", "monday", "--min-days", "4")
    ev = rerun["evidence"]
    assert ev["week_rule"] == "given"
    assert (rerun["proposal"]["first_day"], rerun["proposal"]["min_days"]) == ("monday", 4)
    assert ev["matched"] == ["2026-W13"] and ev["unmatched"] == ["2026-W12"], \
        "the notes the answer does not fit are still listed; that is the evidence the skill shows"
    assert ev["notes_checked"] == 2

    # a Correct rerun carrying the answer, and the flags over undated notes: still given, never ambiguous
    _, corrected, *_ = _match(mod, monkeypatch, capsys, ReviewFakeVault(contradicting),
                              "--folder", WEEKLY, "--format", "GGGG-[W]WW", "--first-day", "monday", "--min-days", "4")
    assert corrected["evidence"]["week_rule"] == "given"
    undated = {WEEKLY + "2026-W13.md": _weekly("2026-W13"), WEEKLY + "2026-W12.md": _weekly("2026-W12")}
    _, out, *_ = _match(mod, monkeypatch, capsys, ReviewFakeVault(undated), "--first-day", "sunday", "--min-days", "1")
    assert out["evidence"]["week_rule"] == "given"

    # a configured rule without the flags keeps reporting the notes (the config is not the user's answer here)
    _config(instance, review={"week": {"first_day": "sunday", "min_days_in_first_week": 1}})
    _, out, *_ = _match(mod, monkeypatch, capsys, ReviewFakeVault(contradicting))
    assert out["evidence"]["week_rule"] == "ambiguous"


def test_match_configured_rule_wins_over_the_inference(mod, instance, monkeypatch, capsys):
    # flags > config > inference > defaults: a confirmed Sunday/1 setup is never
    # overridden by what the ISO-dated notes show; the evidence still reports them.
    _config(instance, review={"week": {"first_day": "sunday", "min_days_in_first_week": 1}})
    fake = ReviewFakeVault(_iso_files())
    code, out, *_ = _match(mod, monkeypatch, capsys, fake)
    p, ev = out["proposal"], out["evidence"]
    assert code == 0 and out["status"] == "ok"
    assert (p["first_day"], p["min_days"]) == ("sunday", 1)
    assert p["format"] == "gggg-[W]ww"
    assert ev["week_rule"] == "inferred"          # what the notes showed, not the config
    assert sorted(ev["unmatched"]) == ["2025-W50", "2026-W09", "2026-W10", "2026-W11", "2026-W12", "2026-W13", "Weekly Index"]
    assert ev["matched"] == ["2026-W14"]
    assert not any("no notes" in h.lower() for h in out["hints"])


def test_match_keeps_two_notes_with_the_same_stem(mod, instance, monkeypatch, capsys):
    # the same name in the folder and in a year subfolder: both are checked and both are listed
    _config(instance)
    fake = ReviewFakeVault({
        WEEKLY + "2026-W12.md": _weekly("2026-W12", "2026-03-16"),          # Monday
        WEEKLY + "2025/2026-W12.md": _weekly("2026-W12", "2026-03-15"),     # Sunday: the hidden copy contradicts
    })
    _, out, *_ = _match(mod, monkeypatch, capsys, fake)
    ev = out["evidence"]
    assert ev["notes_checked"] == 2
    assert ev["week_rule"] == "ambiguous"
    assert ev["matched"] == ["2026-W12"] and ev["unmatched"] == ["2026-W12"]
    assert ("read_frontmatter", WEEKLY + "2025/2026-W12.md") in fake.events
    assert ("read_frontmatter", WEEKLY + "2026-W12.md") in fake.events

    fake = ReviewFakeVault({
        WEEKLY + "2026-W12.md": _weekly("2026-W12", "2026-03-16"),
        WEEKLY + "2025/2026-W12.md": _weekly("2026-W12", "2026-03-16"),
    })
    _, out, *_ = _match(mod, monkeypatch, capsys, fake)
    ev = out["evidence"]
    assert ev["notes_checked"] == 2 and ev["week_rule"] == "inferred"
    assert ev["matched"] == ["2026-W12", "2026-W12"] and ev["unmatched"] == []


def test_match_given_format_wins_and_its_problems_are_listed(mod, instance, monkeypatch, capsys):
    _config(instance)
    fake = ReviewFakeVault(_iso_files())
    code, out, *_ = _match(mod, monkeypatch, capsys, fake, "--format", "YYYY-[W]WW")
    assert out["status"] == "ok" and out["proposal"]["format"] == "YYYY-[W]WW"
    kinds = [fp["kind"] for fp in out["evidence"]["format_problems"]]
    assert kinds == ["calendar-year-with-week"]
    assert out["evidence"]["format_problems"][0]["example"]


# ---------------------------------------------------------------- match: listing

def test_match_folder_without_notes_is_default_iso_and_found(mod, instance, monkeypatch, capsys):
    _config(instance)
    fake = ReviewFakeVault({WEEKLY + "attachments/banner.png": b"\x89PNG", MONTHLY + "attachments/banner.png": b"\x89PNG"})
    code, out, *_ = _match(mod, monkeypatch, capsys, fake)
    ev = out["evidence"]
    assert ev["folder_listing"] == "found"
    assert ev["week_rule"] == "default" and ev["notes_checked"] == 0
    assert ev["matched"] == [] and ev["unmatched"] == []
    assert out["proposal"]["format"] == "GGGG-[W]WW"
    assert (out["proposal"]["first_day"], out["proposal"]["min_days"]) == ("monday", 4)
    assert any("no notes to compare" in h and WEEKLY in h for h in out["hints"])
    assert not any("Kado key" in h for h in out["hints"])
    code, out, *_ = _match(mod, monkeypatch, capsys, fake, kind="month")
    assert out["proposal"]["format"] == "YYYY-MM" and out["evidence"]["week_rule"] == "default"
    assert out["evidence"]["folder_listing"] == "found"
    assert any("no notes to compare" in h and MONTHLY in h for h in out["hints"])


def test_match_parsing_names_are_notes_to_compare_even_when_unmatched(mod, instance, monkeypatch, capsys):
    _config(instance)
    fake = ReviewFakeVault(_iso_files())
    _, out, *_ = _match(mod, monkeypatch, capsys, fake, "--first-day", "sunday", "--min-days", "1")
    assert out["evidence"]["unmatched"]
    assert not any("no notes" in h.lower() for h in out["hints"])
    fake = ReviewFakeVault({WEEKLY + "Weekly Index.md": "# Index\n"})
    _, out, *_ = _match(mod, monkeypatch, capsys, fake)
    assert out["evidence"]["unmatched"] == ["Weekly Index"] and out["evidence"]["week_rule"] == "default"
    assert any("no notes to compare" in h for h in out["hints"])


@pytest.mark.parametrize("fake", [ReviewFakeVault({}, folders=[WEEKLY]), ReviewFakeVault({})],
                         ids=["empty-listing", "path-not-found"])
def test_match_empty_listing_is_kado_none_never_no_notes(mod, instance, monkeypatch, capsys, fake):
    _config(instance)
    code, out, raw, _ = _match(mod, monkeypatch, capsys, fake)
    assert code == 0 and out["status"] == "ok"
    assert out["evidence"]["folder_listing"] == "kado-none"
    assert out["evidence"]["week_rule"] == "default"
    assert out["evidence"]["matched"] == [] and out["evidence"]["unmatched"] == []
    assert "no notes" not in raw.lower()
    assert any("Kado key" in h and WEEKLY in h for h in out["hints"])


def test_match_lists_the_folder_once_two_levels_deep(mod, instance, monkeypatch, capsys):
    _config(instance)
    fake = ReviewFakeVault(_iso_files())
    _match(mod, monkeypatch, capsys, fake)
    listings = [e for e in fake.events if e[0] == "list_dir"]
    assert listings == [("list_dir", WEEKLY)]
    assert fake.list_dir_depths == [(WEEKLY, 2)], "the folder and its direct subfolders: two levels, not one"


# ---------------------------------------------------------------- match: template, place, sections

def test_match_template_kinds(mod, instance, monkeypatch, capsys):
    fake = ReviewFakeVault({**_iso_files(), **_templates()})
    _config(instance, templates=_templates_config(weekly="t_week.md", monthly="t_month.md"))
    _, out, *_ = _match(mod, monkeypatch, capsys, fake)
    assert out["proposal"]["template"] == "t_week.md" and out["proposal"]["template_kind"] == "templater"
    _, out, *_ = _match(mod, monkeypatch, capsys, fake, kind="month")
    assert out["proposal"]["template"] == "t_month.md" and out["proposal"]["template_kind"] == "plain"

    _config(instance)
    _, out, *_ = _match(mod, monkeypatch, capsys, fake)
    assert out["proposal"]["template"] is None and out["proposal"]["template_kind"] == "missing"

    _config(instance, templates=_templates_config(weekly="t_gone.md"))
    _, out, *_ = _match(mod, monkeypatch, capsys, fake)
    # spec 046 ADR-13: a configured template Kado does not find is reported, not proposed
    assert out["proposal"]["template"] is None and out["proposal"]["template_kind"] == "missing"
    assert out["template_not_found"] == {"name": "t_gone.md", "source": "configured"}
    assert not any("no access" in h for h in out["hints"])

    _config(instance, templates=_templates_config(weekly="t_week.md"))
    fake.fail[("read_note", TEMPLATES + "t_week.md")] = KadoToolError("kado-read returned an error: PERMISSION_DENIED")
    _, out, *_ = _match(mod, monkeypatch, capsys, fake)
    assert out["proposal"]["template"] == "t_week.md" and out["proposal"]["template_kind"] == "unreadable"
    assert any("no access" in h for h in out["hints"])


def test_match_proposes_place_and_daily_sections_from_the_templates(mod, instance, monkeypatch, capsys):
    _config(instance, templates=_templates_config(weekly="t_week.md", monthly="t_month.md", daily="t_day.md"))
    fake = ReviewFakeVault({**_iso_files(), **_templates()})
    _, out, *_ = _match(mod, monkeypatch, capsys, fake)
    p = out["proposal"]
    assert p["heading"] == "Tomo Review"
    assert p["place"] == {"anchor": "In my own words", "placement": "before"}
    assert p["own_sections"] == []
    assert p["daily_sections"] == ["Habit", "Daily Log", "End of the Day"]
    assert [h["text"] for h in out["evidence"]["template_headings"]] == [
        "Theme of the week", "Overview", "Habits", "In my own words"]
    _, out, *_ = _match(mod, monkeypatch, capsys, fake, kind="month")
    assert out["proposal"]["place"] == {"anchor": "Reflections", "placement": "before"}
    assert out["proposal"]["daily_sections"] == ["Habit", "Daily Log", "End of the Day"]


def test_match_without_a_template_leaves_the_anchor_open(mod, instance, monkeypatch, capsys):
    _config(instance)
    fake = ReviewFakeVault(_iso_files())
    _, out, *_ = _match(mod, monkeypatch, capsys, fake)
    assert out["proposal"]["place"] == {"anchor": None, "placement": "before"}
    assert out["proposal"]["daily_sections"] == []
    assert out["evidence"]["template_headings"] == []


def test_match_configured_values_win_over_the_guess(mod, instance, monkeypatch, capsys):
    _config(instance, templates=_templates_config(weekly="t_week.md", daily="t_day.md"),
            naming={"weekly": "gggg-[W]ww"},
            review={"language": "en",
                    "week": {"first_day": "monday", "min_days_in_first_week": 4},
                    "daily": {"sections": ["Daily Log"]},
                    "weekly": {"heading": "Review by Tomo",
                               "place": {"anchor": "Overview", "placement": "inside"},
                               "own_sections": ["In my own words"]}})
    fake = ReviewFakeVault({**_iso_files(), **_templates()})
    _, out, *_ = _match(mod, monkeypatch, capsys, fake)
    p = out["proposal"]
    assert p["format"] == "gggg-[W]ww"
    assert p["heading"] == "Review by Tomo"
    assert p["place"] == {"anchor": "Overview", "placement": "inside"}
    assert p["own_sections"] == ["In my own words"]
    assert p["daily_sections"] == ["Daily Log"]
    assert p["language"] == "en"
    assert out["evidence"]["week_rule"] == "inferred"
    assert "2026-W13" in out["evidence"]["matched"]


def test_match_month_lists_names_and_needs_no_week_rule(mod, instance, monkeypatch, capsys):
    _config(instance)
    fake = ReviewFakeVault({
        MONTHLY + "2026-03.md": "---\nlocale: de\n---\n# March\n" + BODY_MARKER + "\n",
        MONTHLY + "2026-02.md": "# Feb\n",
        MONTHLY + "2025/2025-12.md": "# Dec\n",
        MONTHLY + "Monthly Index.md": "# Index\n",
    })
    _, out, *_ = _match(mod, monkeypatch, capsys, fake, kind="month")
    p, ev = out["proposal"], out["evidence"]
    assert p["folder"] == MONTHLY and p["format"] == "YYYY-MM"
    assert p["first_day"] is None and p["min_days"] is None
    assert ev["week_rule"] == "default" and ev["notes_checked"] == 0
    assert sorted(ev["matched"]) == ["2025-12", "2026-02", "2026-03"]
    assert ev["unmatched"] == ["Monthly Index"]
    assert p["language"] == "en"
    assert not any(e[0] == "read_frontmatter" for e in fake.events), "a month infers no week rule"
    # no template and no configured anchor: the two most recent monthly notes are read for anchor candidates
    assert sorted(e[1] for e in fake.events if e[0] == "read_note") == [MONTHLY + "2026-02.md", MONTHLY + "2026-03.md"]
    assert out["needs_anchor"] is True


# ---------------------------------------------------------------- match: stops and fixes

def test_match_unsafe_format_stops_before_any_kado_call(mod, instance, monkeypatch, capsys):
    _config(instance)
    fake = ReviewFakeVault(_iso_files())
    code, out, *_ = _match(mod, monkeypatch, capsys, fake, "--format", "GGGG/[W]WW")
    assert code == 0 and out["status"] == "stopped"
    assert out["error"]["kind"] == "unsafe-format"
    assert "proposal" not in out
    assert fake.events == []


def test_match_kado_unreachable_stops(mod, instance, monkeypatch, capsys):
    _config(instance)
    fake = ReviewFakeVault(_iso_files())
    fake.connection_error = KadoConnectionError("Kado unreachable at 127.0.0.1:23026 (ConnectionRefusedError)")
    code, out, *_ = _match(mod, monkeypatch, capsys, fake)
    assert code == 0 and out["status"] == "stopped"
    assert out["error"]["kind"] == "kado-unreachable"
    assert "127.0.0.1:23026" in out["error"]["detail"]
    assert "proposal" not in out


def test_match_kado_auth_refused_stops(mod, instance, monkeypatch, capsys):
    _config(instance)
    fake = ReviewFakeVault(_iso_files())
    fake.auth_error = KadoAuthError("401")
    code, out, *_ = _match(mod, monkeypatch, capsys, fake)
    assert out["status"] == "stopped" and out["error"]["kind"] == "kado-auth"


def test_match_connection_lost_during_the_template_read_stops(mod, instance, monkeypatch, capsys):
    _config(instance, templates=_templates_config(weekly="t_week.md"))
    fake = ReviewFakeVault({**_iso_files(), **_templates()})
    fake.fail[("read_note", TEMPLATES + "t_week.md")] = KadoConnectionError("lost")
    code, out, *_ = _match(mod, monkeypatch, capsys, fake)
    assert out["status"] == "stopped" and out["error"]["kind"] == "kado-unreachable"


def test_match_client_construction_failure_is_unreachable(mod, instance, monkeypatch, capsys):
    _config(instance)
    from lib.kado_client import KadoError

    def no_client(*a, **k):
        raise KadoError("Kado base URL not found")
    monkeypatch.setattr(mod, "KadoClient", no_client)
    code = mod.main(["--profiles-dir", "profiles", "match", "--kind", "week", "--today", TODAY])
    out = json.loads(capsys.readouterr()[0])
    assert code == 0 and out["status"] == "stopped" and out["error"]["kind"] == "kado-unreachable"


def test_match_daily_path_fix_only_when_the_other_spelling_exists(mod, instance, monkeypatch, capsys):
    _config(instance, daily_path="Calendar/301 Daily/ ")
    fake = ReviewFakeVault({**_iso_files(), DAILY + "2026-03-23.md": "# day\n"})
    _, out, *_ = _match(mod, monkeypatch, capsys, fake)
    assert out["daily_path_fix"] == {"configured": "Calendar/301 Daily/ ", "found": "Calendar/301 Daily/"}

    fake = ReviewFakeVault(_iso_files())
    _, out, *_ = _match(mod, monkeypatch, capsys, fake)
    assert "daily_path_fix" not in out
    assert ("list_dir", DAILY) in fake.events

    _config(instance, daily_path=DAILY)
    fake = ReviewFakeVault({**_iso_files(), DAILY + "2026-03-23.md": "# day\n"})
    _, out, *_ = _match(mod, monkeypatch, capsys, fake)
    assert "daily_path_fix" not in out
    assert not any(e == ("list_dir", DAILY) for e in fake.events)


def test_match_never_requests_the_plugin_config(mod, instance, monkeypatch, capsys):
    _config(instance, templates=_templates_config(weekly="t_week.md", daily="t_day.md"), daily_path="Calendar/301 Daily/ ")
    fake = ReviewFakeVault({**_iso_files(), **_templates(),
                            ".obsidian/plugins/periodic-notes/data.json": '{"weekly": {"format": "gggg-[W]ww"}}'})
    _match(mod, monkeypatch, capsys, fake)          # _run asserts no .obsidian path was seen
    assert fake.events


# ---------------------------------------------------------------- setup-input

def _proposal(**overrides) -> dict:
    data = {
        "folder": WEEKLY, "format": "GGGG-[W]WW", "first_day": "monday", "min_days": 4,
        "template": "t_week.md", "template_kind": "templater",
        "heading": "Tomo Review", "place": {"anchor": "In my own words", "placement": "before"},
        "own_sections": ["In my own words"], "daily_sections": ["Habit", "Daily Log"], "language": "de",
    }
    data.update(overrides)
    return data


def _setup_input(mod, monkeypatch, capsys, instance, data, kind="week", *extra):
    path = instance / "confirmed.json"
    path.write_text(json.dumps(data) if not isinstance(data, str) else data, encoding="utf-8")
    fake = ReviewFakeVault({})
    return _run(mod, monkeypatch, capsys,
                ["setup-input", "--kind", kind, "--confirmed", str(path), "--today", TODAY, *extra], fake)


def test_setup_input_writes_a_schema_valid_writer_input(mod, instance, monkeypatch, capsys):
    data = _proposal(daily_path_fix={"configured": "Calendar/301 Daily/ ", "found": DAILY})
    code, out, *_ = _setup_input(mod, monkeypatch, capsys, instance, data)
    assert code == 0 and out["status"] == "ok"
    assert out["input_path"] == "tomo-tmp/review/setup-week.json"
    written = json.loads((instance / out["input_path"]).read_text(encoding="utf-8"))
    assert rc.input_problems(written, today=None) == []
    assert "template_kind" not in written
    assert written["kind"] == "week" and written["daily_path_fix"] == DAILY
    assert written["template"] == "t_week.md" and written["place"]["anchor"] == "In my own words"


def test_setup_input_month_drops_the_null_week_rule(mod, instance, monkeypatch, capsys):
    data = _proposal(folder=MONTHLY, format="YYYY-MM", first_day=None, min_days=None,
                     template=None, template_kind="missing")
    code, out, *_ = _setup_input(mod, monkeypatch, capsys, instance, data, "month")
    assert out["status"] == "ok" and out["input_path"] == "tomo-tmp/review/setup-month.json"
    written = json.loads((instance / out["input_path"]).read_text(encoding="utf-8"))
    assert "first_day" not in written and "min_days" not in written
    assert written["template"] is None and written["kind"] == "month"
    assert rc.input_problems(written, today=None) == []


def test_setup_input_invalid_returns_pointers_and_writes_nothing(mod, instance, monkeypatch, capsys):
    data = _proposal(place={"anchor": None, "placement": "before"}, format="YYYY-[W]WW")
    code, out, *_ = _setup_input(mod, monkeypatch, capsys, instance, data)
    assert code == 0 and out["status"] == "invalid"
    assert out["errors"] == ["/place/anchor"]
    assert not (instance / "tomo-tmp").exists()

    data = _proposal(format="YYYY-[W]WW")
    code, out, *_ = _setup_input(mod, monkeypatch, capsys, instance, data)
    assert out["status"] == "invalid" and out["errors"] == ["/format"]
    assert out["problems"][0]["kind"] == "calendar-year-with-week"


def test_setup_input_refuses_a_kind_mismatch_and_non_json(mod, instance, monkeypatch, capsys):
    code, out, *_ = _setup_input(mod, monkeypatch, capsys, instance, _proposal(kind="month"))
    assert out["status"] == "invalid" and out["errors"] == ["/kind"]
    code, out, *_ = _setup_input(mod, monkeypatch, capsys, instance, "{not json")
    assert code == 0 and out["status"] == "invalid" and out["errors"] == ["/"]
    code, out, *_ = _setup_input(mod, monkeypatch, capsys, instance, "[1, 2]")
    assert out["status"] == "invalid" and out["errors"] == ["/"]


def test_setup_input_missing_file_is_a_usage_error(mod, instance, monkeypatch, capsys):
    code = mod.main(["setup-input", "--kind", "week", "--confirmed", "nope.json"])
    out, err = capsys.readouterr()
    assert code == 2 and out == "" and "nope.json" not in err and "FileNotFoundError" in err


def test_setup_input_output_override(mod, instance, monkeypatch, capsys):
    code, out, *_ = _setup_input(mod, monkeypatch, capsys, instance, _proposal(), "week", "--output", "x/in.json")
    assert out["status"] == "ok" and out["input_path"] == "x/in.json" and (instance / "x" / "in.json").exists()


# ---------------------------------------------------------------- exit codes

def test_unexpected_exception_exits_1_with_the_class_name_only(mod, instance, monkeypatch, capsys):
    _config(instance)

    def boom(*a, **k):
        raise RuntimeError("secret detail " + BODY_MARKER)
    monkeypatch.setattr(mod, "match", boom)
    code = mod.main(["match", "--kind", "week"])
    out, err = capsys.readouterr()
    assert code == 1 and out == "" and err == "RuntimeError\n"


@pytest.mark.parametrize("argv", [["nope"], ["match"], ["match", "--kind", "year"],
                                  ["match", "--kind", "week", "--min-days", "9"],
                                  ["match", "--kind", "week", "--first-day", "someday"],
                                  ["match", "--kind", "week", "--first-day", "sunday"],
                                  ["match", "--kind", "week", "--min-days", "1"],
                                  ["setup-input", "--kind", "week"]])
def test_usage_errors_exit_2(mod, instance, capsys, argv):
    with pytest.raises(SystemExit) as info:
        mod.main(argv)
    assert info.value.code == 2


def test_stdout_is_ascii_escaped(mod, instance, monkeypatch, capsys):
    _config(instance, review={"language": "de", "weekly": {"heading": "Überblick"}})
    fake = ReviewFakeVault(_iso_files())
    _, out, raw, _ = _match(mod, monkeypatch, capsys, fake)
    assert raw.isascii() and out["proposal"]["heading"] == "Überblick"


# ---------------------------------------------------------------- start

WEEK_SETUP = {
    "language": "de",
    "week": {"first_day": "sunday", "min_days_in_first_week": 1},
    "daily": {"sections": ["Habit", "Daily Log"], "skip_sections": ["On This Day"],
              "task_notes": ["Efforts/Next Todos.md"], "max_chars_per_day": 9000},
    "weekly": {"heading": "Tomo Review", "place": {"anchor": "In my own words", "placement": "before"},
               "own_sections": ["In my own words"], "template_variant": None},
}
INBOX = "100 Inbox/"


def _review_doc(period: str, kind: str, state: str = "pending-approval", stem: str | None = None,
                doc_type: str = "review") -> str:
    fm = {"tomo": {"doc_type": doc_type, "state": state, "run_id": "r1", "updated_at": "2026-11-11T10:00:00"},
          "review_period": period, "review_kind": kind, "review_target": f"{WEEKLY}{period}.md",
          "review_target_exists": True, "review_language": "de"}
    if stem is not None:
        fm["review_stem"] = stem
    return "---\n" + yaml.safe_dump(fm) + "---\n# " + period + " Review\n\n" + BODY_MARKER + "\n\n- [ ] Approved\n"


def _start(mod, monkeypatch, capsys, fake, text: str, *extra, today: str = TODAY):
    return _run(mod, monkeypatch, capsys, ["start", f"--args={text}", "--today", today, *extra], fake)


def test_start_no_argument_is_the_last_finished_week_under_the_configured_rule(mod, instance, monkeypatch, capsys):
    # 2027-01-05 is a Tuesday. ISO: week 1 of 2027 starts 2027-01-04, so the last finished week
    # is 2026-W53. (Sunday, 1): week 1 holds 1 January and starts 2026-12-27; the week of
    # 2027-01-05 starts 2027-01-03, so the last finished week is 2027-W01.
    _config(instance)
    code, out, *_ = _start(mod, monkeypatch, capsys, ReviewFakeVault(), "", today="2027-01-05")
    assert code == 0 and out["status"] == "ok" and "error" not in out
    assert out["request"] == {"kind": "week", "period": "2026-W53", "year_inferred": False, "source": "default",
                              "start": "2026-12-28", "end": "2027-01-03"}

    _config(instance, review={"week": {"first_day": "sunday", "min_days_in_first_week": 1}})
    code, out, *_ = _start(mod, monkeypatch, capsys, ReviewFakeVault(), "", today="2027-01-05")
    assert out["request"] == {"kind": "week", "period": "2027-W01", "year_inferred": False, "source": "default",
                              "start": "2026-12-27", "end": "2027-01-02"}


def test_start_month_is_the_last_finished_month(mod, instance, monkeypatch, capsys):
    _config(instance)
    code, out, *_ = _start(mod, monkeypatch, capsys, ReviewFakeVault(), "month")
    assert out["request"] == {"kind": "month", "period": "2026-10", "year_inferred": False, "source": "default",
                              "start": "2026-10-01", "end": "2026-10-31"}


# ── a bare /review while a review is listed (Phase 6 live walk, container session 68459faa) ──


def test_start_bare_with_a_listed_review_withholds_the_request(mod, instance, monkeypatch, capsys):
    """Live: `start --args=''` listed open 2026-W13 and request 2026-W45 (default); after delivering W13 the skill
    read W45. A bare `/review` names no period: while any review is listed the output carries no runnable request
    (`request` null, `request_withheld: open-reviews`), so the run ends after the listed reviews."""
    _config(instance)
    fake = ReviewFakeVault({INBOX + "2026-W13 Review.md": _review_doc("2026-W13", "week", stem="2026-W13_review")})
    code, out, *_ = _start(mod, monkeypatch, capsys, fake, "")
    assert code == 0 and out["status"] == "ok" and "error" not in out
    assert [(r["period"], r["state"]) for r in out["open_reviews"]] == [("2026-W13", "open")]
    assert out["request"] is None and out["request_withheld"] == "open-reviews"
    _, out, *_ = _start(mod, monkeypatch, capsys, fake, "   ")
    assert out["request"] is None and out["request_withheld"] == "open-reviews"


def test_start_bare_withholds_the_request_for_every_listed_state(mod, instance, monkeypatch, capsys):
    """A one-line state (`delivered`, `applied`) is a listed review too: the owner's rule is "at least one open
    review", and the listing is what the skill handles before any request."""
    _config(instance)
    fake = ReviewFakeVault({
        INBOX + "2026-W12 Review.md": _review_doc("2026-W12", "week", "approved", stem="2026-W12_review"),
        INBOX + "2026-W12_review_instructions.json": _set_json(_insert_action(False, WEEKLY + "2026-W12.md")),
        WEEKLY + "2026-W12.md": _weekly("2026-W12", "2026-03-16"),
    })
    _complete_meta(instance, "2026-W12_review")
    _, out, *_ = _start(mod, monkeypatch, capsys, fake, "")
    assert [(r["stem"], r["state"]) for r in out["open_reviews"]] == [("2026-W12_review", "delivered")]
    assert out["request"] is None and out["request_withheld"] == "open-reviews"


def test_start_bare_without_a_listed_review_is_the_default_week(mod, instance, monkeypatch, capsys):
    _config(instance)
    fake = ReviewFakeVault({INBOX + "Suggestions.md": _review_doc("2026-W11", "week", doc_type="suggestions")})
    code, out, *_ = _start(mod, monkeypatch, capsys, fake, "")
    assert code == 0 and out["open_reviews"] == []
    assert out["request"]["period"] == "2026-W45" and out["request"]["source"] == "default"
    assert "request_withheld" not in out


@pytest.mark.parametrize("text, period", [
    ("2026-W13", "2026-W13"),          # the same period as the listed review: the skill's same-period rule applies
    ("2026-W10", "2026-W10"),
    ("W10", "2026-W10"),
    (f"@{WEEKLY}2026-W10.md", "2026-W10"),
    ("2026-03", "2026-03"),
])
def test_start_a_named_period_with_a_listed_review_keeps_the_request(mod, instance, monkeypatch, capsys, text, period):
    _config(instance)
    fake = ReviewFakeVault({INBOX + "2026-W13 Review.md": _review_doc("2026-W13", "week", stem="2026-W13_review")})
    _, out, *_ = _start(mod, monkeypatch, capsys, fake, text)
    assert [r["period"] for r in out["open_reviews"]] == ["2026-W13"]
    assert out["request"]["period"] == period and "request_withheld" not in out


@pytest.mark.parametrize("text, kind, period", [("month", "month", "2026-10"), ("week", "week", "2026-W45"),
                                                (" Month ", "month", "2026-10")])
def test_start_a_kind_word_with_a_listed_review_keeps_the_request(mod, instance, monkeypatch, capsys, text, kind, period):
    """`/review month` names the kind: an argument, not a bare call — the request stays (source still `default`)."""
    _config(instance)
    fake = ReviewFakeVault({INBOX + "2026-W13 Review.md": _review_doc("2026-W13", "week", stem="2026-W13_review")})
    _, out, *_ = _start(mod, monkeypatch, capsys, fake, text)
    assert [r["period"] for r in out["open_reviews"]] == ["2026-W13"]
    assert (out["request"]["kind"], out["request"]["period"], out["request"]["source"]) == (kind, period, "default")
    assert "request_withheld" not in out


def test_start_bare_setup_and_errors_are_not_withheld(mod, instance, monkeypatch, capsys):
    """`setup` is a request of its own kind; an argument error has no request to withhold and spends no call."""
    _config(instance)
    fake = ReviewFakeVault({INBOX + "2026-W13 Review.md": _review_doc("2026-W13", "week", stem="2026-W13_review")})
    _, out, *_ = _start(mod, monkeypatch, capsys, fake, "setup")
    assert out["request"] == {"kind": "setup"} and "request_withheld" not in out
    _, out, *_ = _start(mod, monkeypatch, capsys, fake, "foo")
    assert "request" not in out and "request_withheld" not in out and out["error"]["kind"] == "unknown-argument"


@pytest.mark.parametrize("text, kind, period, inferred", [
    ("week", "week", "2026-W45", False),
    ("2026-W13", "week", "2026-W13", False),
    ("W13", "week", "2026-W13", True),
    ("week 2026-W13", "week", "2026-W13", False),
    ("2026-03", "month", "2026-03", False),
    ("M03", "month", "2026-03", True),
    ("month 2026-03", "month", "2026-03", False),
    ("  Month   M3 ", "month", "2026-03", True),
])
def test_start_every_argument_form_yields_the_request(mod, instance, monkeypatch, capsys, text, kind, period, inferred):
    _config(instance)
    code, out, *_ = _start(mod, monkeypatch, capsys, ReviewFakeVault(), text)
    assert code == 0 and "error" not in out
    assert (out["request"]["kind"], out["request"]["period"], out["request"]["year_inferred"]) == (kind, period, inferred)
    assert out["request"]["source"] == ("default" if text.strip() == "week" else "arg")


@pytest.mark.parametrize("text, kind, example, extra", [
    ("week 2026-03", "invalid-period", "2026-W45", {}),
    ("month W13", "invalid-period", "2026-10", {}),
    ("2026-W60", "invalid-period", "2026-W53", {}),
    ("2026-13", "invalid-period", "2026-12", {}),
    ("2026-W46", "unfinished-period", "2026-W45", {"last_finished": "2026-W45"}),
    ("2026-12", "unfinished-period", "2026-10", {"last_finished": "2026-10"}),
    ("foo", "unknown-argument", "2026-W45", {}),
    ("week 2026-W13 extra", "unknown-argument", "2026-W45", {}),
])
def test_start_every_bad_argument_yields_kind_expectation_and_example(mod, instance, monkeypatch, capsys,
                                                                       text, kind, example, extra):
    _config(instance)
    fake = ReviewFakeVault({INBOX + "2026-W13 Review.md": _review_doc("2026-W13", "week")})
    code, out, *_ = _start(mod, monkeypatch, capsys, fake, text)
    assert code == 0 and out["status"] == "ok" and "request" not in out
    assert out["error"]["kind"] == kind and out["error"]["example"] == example
    assert out["error"]["expected"]
    for key, value in extra.items():
        assert out["error"][key] == value
    assert out["open_reviews"] == [] and fake.call_count == 0      # nothing spent on a typo
    assert out["setup"] == {"week": "missing", "month": "missing", "quarter": "missing"}


def test_start_at_note_resolves_under_the_configured_names(mod, instance, monkeypatch, capsys):
    _config(instance)
    _, out, *_ = _start(mod, monkeypatch, capsys, ReviewFakeVault(), f"@{WEEKLY}2026-W13.md")
    assert out["request"] == {"kind": "week", "period": "2026-W13", "year_inferred": False, "source": "at",
                              "start": "2026-03-23", "end": "2026-03-29"}
    _, out, *_ = _start(mod, monkeypatch, capsys, ReviewFakeVault(), "@[[2026-03]]")
    assert (out["request"]["kind"], out["request"]["period"], out["request"]["source"]) == ("month", "2026-03", "at")

    _config(instance, naming={"weekly": "gggg-[W]ww", "monthly": "YYYY-MM"},
            review={"week": {"first_day": "sunday", "min_days_in_first_week": 1}})
    _, out, *_ = _start(mod, monkeypatch, capsys, ReviewFakeVault(), "@2026-W10")
    assert out["request"]["period"] == "2026-W10" and out["request"]["start"] == "2026-03-01"


def test_start_at_note_that_fits_no_name_format_is_not_periodic_note(mod, instance, monkeypatch, capsys):
    _config(instance, naming={"weekly": "[KW]WW-GGGG", "monthly": "YYYY-MM"})
    _, out, *_ = _start(mod, monkeypatch, capsys, ReviewFakeVault(), "@Weekly Index")
    assert out["error"]["kind"] == "not-periodic-note"
    assert "[KW]WW-GGGG" in out["error"]["expected"] and "YYYY-MM" in out["error"]["expected"]
    assert out["error"]["example"] == "2026-W45"


def test_start_week_53_and_year_spanning_weeks_resolve_under_the_rule(mod, instance, monkeypatch, capsys):
    _config(instance)
    _, out, *_ = _start(mod, monkeypatch, capsys, ReviewFakeVault(), "2026-W53", today="2027-01-10")
    assert "error" not in out
    assert (out["request"]["period"], out["request"]["start"], out["request"]["end"]) == ("2026-W53", "2026-12-28", "2027-01-03")
    _, out, *_ = _start(mod, monkeypatch, capsys, ReviewFakeVault(), "2027-W01", today="2027-01-20")
    assert (out["request"]["start"], out["request"]["end"]) == ("2027-01-04", "2027-01-10")
    _, out, *_ = _start(mod, monkeypatch, capsys, ReviewFakeVault(), "W53", today="2027-01-10")
    assert out["request"]["period"] == "2026-W53" and out["request"]["year_inferred"] is True

    _config(instance, review={"week": {"first_day": "sunday", "min_days_in_first_week": 1}})
    _, out, *_ = _start(mod, monkeypatch, capsys, ReviewFakeVault(), "2027-W01", today="2027-01-20")
    assert (out["request"]["start"], out["request"]["end"]) == ("2026-12-27", "2027-01-02")
    _, out, *_ = _start(mod, monkeypatch, capsys, ReviewFakeVault(), "2027-W53", today="2027-01-20")
    assert out["error"]["kind"] == "invalid-period" and out["error"]["example"] == "2027-W52"


def test_start_setup_returns_the_current_values(mod, instance, monkeypatch, capsys):
    _config(instance, naming={"weekly": "gggg-[W]ww"}, templates=_templates_config(weekly="t_week.md"),
            review=WEEK_SETUP)
    code, out, *_ = _start(mod, monkeypatch, capsys, ReviewFakeVault(), "setup")
    assert code == 0 and out["request"] == {"kind": "setup"}
    assert out["setup"] == {"week": "present", "month": "missing", "quarter": "missing"}
    assert out["current"]["month"] is None and out["current"]["quarter"] is None
    assert out["current"]["week"] == {
        "folder": WEEKLY, "format": "gggg-[W]ww", "first_day": "sunday", "min_days": 1,
        "template": "t_week.md", "template_variant": None, "heading": "Tomo Review",
        "place": {"anchor": "In my own words", "placement": "before"},
        "own_sections": ["In my own words"], "daily_sections": ["Habit", "Daily Log"],
        "skip_sections": ["On This Day"], "task_notes": ["Efforts/Next Todos.md"],
        "max_chars_per_day": 9000, "language": "de",
    }

    broken = dict(WEEK_SETUP, weekly={"heading": "Tomo Review", "place": {"anchor": "X", "placement": "after"}})
    _config(instance, naming={"weekly": "gggg-[W]ww"}, review=broken)
    _, out, *_ = _start(mod, monkeypatch, capsys, ReviewFakeVault(), "setup")
    assert out["current"]["week"] == {"invalid": ["/review/weekly/place/placement"]}
    assert out["setup"]["week"] == "present"


def test_start_reports_the_missing_setup_per_kind(mod, instance, monkeypatch, capsys):
    _config(instance, naming={"monthly": "YYYY-MM"}, review={"monthly": {"heading": "Tomo Review"}})
    _, out, *_ = _start(mod, monkeypatch, capsys, ReviewFakeVault(), "")
    assert out["setup"] == {"week": "missing", "month": "present", "quarter": "missing"}
    assert "current" not in out
    _config(instance, naming={"weekly": "GGGG-[W]WW"})          # a format without a review section
    _, out, *_ = _start(mod, monkeypatch, capsys, ReviewFakeVault(), "")
    assert out["setup"] == {"week": "missing", "month": "missing", "quarter": "missing"}


def test_start_lists_the_open_reviews_by_period_with_their_state(mod, instance, monkeypatch, capsys):
    _config(instance)
    fake = ReviewFakeVault({
        INBOX + "2026-W13 Review.md": _review_doc("2026-W13", "week", stem="2026-W13_review"),
        INBOX + "Renamed by the user.md": _review_doc("2026-W12", "week", "approved", stem="2026-W12_review"),
        INBOX + "2026-03 Review.md": _review_doc("2026-03", "month", stem="2026-03_review"),
        INBOX + "2026-W09 Review.md": _review_doc("2026-W09", "week"),                  # no review_stem
        INBOX + "Suggestions.md": _review_doc("2026-W11", "week", doc_type="suggestions"),
        "Other/2026-W10 Review.md": _review_doc("2026-W10", "week"),                    # outside the inbox
        WEEKLY + "2026-W13.md": _weekly("2026-W13", "2026-03-23"),
    })
    stage = instance / "tomo-tmp" / "review" / "2026-03_review"
    stage.mkdir(parents=True)
    (stage / "meta.json").write_text(json.dumps({"stem": "2026-03_review", "failed_step": "set_md"}), encoding="utf-8")

    code, out, *_ = _start(mod, monkeypatch, capsys, fake, "")
    assert code == 0 and out["status"] == "ok"
    assert out["open_reviews"] == [
        {"period": "2026-W09", "kind": "week", "doc_path": INBOX + "2026-W09 Review.md",
         "stem": "2026-W09_review", "state": "open", "new_read": False, "read_staged": False},
        {"period": "2026-03", "kind": "month", "doc_path": INBOX + "2026-03 Review.md",
         "stem": "2026-03_review", "state": "failed-delivery", "new_read": False, "read_staged": False},
        {"period": "2026-W12", "kind": "week", "doc_path": INBOX + "Renamed by the user.md",
         "stem": "2026-W12_review", "state": "failed-delivery", "new_read": False, "read_staged": False},
        {"period": "2026-W13", "kind": "week", "doc_path": INBOX + "2026-W13 Review.md",
         "stem": "2026-W13_review", "state": "open", "new_read": False, "read_staged": False},
    ]
    assert out["skipped_review_docs"] == []
    searches = [p for m, p in fake.events if m == "search_by_frontmatter"]
    assert searches == ["tomo.doc_type=review"]
    reads = sorted(p for m, p in fake.events if m == "read_frontmatter")
    assert reads == sorted([INBOX + "2026-W13 Review.md", INBOX + "Renamed by the user.md",
                            INBOX + "2026-03 Review.md", INBOX + "2026-W09 Review.md"])
    assert not any(m == "read_note" for m, _ in fake.events)


def test_start_marks_an_open_review_whose_stage_holds_a_new_read(mod, instance, monkeypatch, capsys):
    """Spec 047 walk F-R3b-3: a quarter Pass 1 whose `write` stopped leaves proposals.json in the stage beside
    the older open document; `start` says so per entry (new_read), and only for that stage."""
    _config(instance)
    fake = ReviewFakeVault({
        INBOX + "2026-W13 Review.md": _review_doc("2026-W13", "week", stem="2026-W13_review"),
        INBOX + "2026-W12 Review.md": _review_doc("2026-W12", "week", stem="2026-W12_review"),
    })
    root = instance / "tomo-tmp" / "review"
    (root / "2026-W13_review").mkdir(parents=True)
    (root / "2026-W13_review" / "proposals.json").write_text("{}", encoding="utf-8")
    (root / "2026-W12_review").mkdir(parents=True)
    (root / "2026-W12_review" / "meta.json").write_text(json.dumps({"stem": "2026-W12_review"}), encoding="utf-8")

    code, out, *_ = _start(mod, monkeypatch, capsys, fake, "2026-W13")
    assert code == 0 and out["status"] == "ok"
    assert [(r["stem"], r["state"], r["new_read"]) for r in out["open_reviews"]] == [
        ("2026-W12_review", "open", False), ("2026-W13_review", "open", True)]


def test_start_marks_an_open_review_whose_stage_holds_an_interrupted_read(mod, instance, monkeypatch, capsys):
    """Spec 047 v1.14: a read after the document was written, interrupted before its proposals, leaves
    manifest.json without proposals.json; `start` says so per entry (read_staged), and only for that stage."""
    _config(instance)
    fake = ReviewFakeVault({
        INBOX + "2026-W13 Review.md": _review_doc("2026-W13", "week", stem="2026-W13_review"),
        INBOX + "2026-W12 Review.md": _review_doc("2026-W12", "week", stem="2026-W12_review"),
    })
    root = instance / "tomo-tmp" / "review"
    (root / "2026-W13_review").mkdir(parents=True)
    (root / "2026-W13_review" / "manifest.json").write_text("{}", encoding="utf-8")
    (root / "2026-W12_review").mkdir(parents=True)
    (root / "2026-W12_review" / "meta.json").write_text(json.dumps({"stem": "2026-W12_review"}), encoding="utf-8")

    code, out, *_ = _start(mod, monkeypatch, capsys, fake, "2026-W13")
    assert code == 0 and out["status"] == "ok"
    assert [(r["stem"], r["new_read"], r["read_staged"]) for r in out["open_reviews"]] == [
        ("2026-W12_review", False, False), ("2026-W13_review", False, True)]


def test_start_orders_the_open_reviews_under_the_configured_week_format_and_rule(mod, instance, monkeypatch, capsys):
    # Sunday/1 with gggg-[W]ww: 2027-W01 starts 2026-12-27 and comes before the month 2027-01;
    # ordered under the default ISO format it would start 2027-01-04 and come after it.
    _config(instance, naming={"weekly": "gggg-[W]ww", "monthly": "YYYY-MM"},
            review={"week": {"first_day": "sunday", "min_days_in_first_week": 1}})
    fake = ReviewFakeVault({
        INBOX + "2027-01 Review.md": _review_doc("2027-01", "month"),
        INBOX + "2027-W01 Review.md": _review_doc("2027-W01", "week"),
        INBOX + "2026-12 Review.md": _review_doc("2026-12", "month"),
    })
    code, out, *_ = _start(mod, monkeypatch, capsys, fake, "week", today="2027-02-10")   # the kind word: kept
    assert code == 0 and out["status"] == "ok"
    assert [r["period"] for r in out["open_reviews"]] == ["2026-12", "2027-W01", "2027-01"]
    assert out["request"]["period"] == "2027-W06" and out["request"]["start"] == "2027-01-31"

    _config(instance)                                                   # ISO defaults
    code, out, *_ = _start(mod, monkeypatch, capsys, fake, "week", today="2027-02-10")
    assert [r["period"] for r in out["open_reviews"]] == ["2026-12", "2027-01", "2027-W01"]


def _set_json(*actions) -> bytes:
    doc = {"schema_version": "3.0.0", "type": "tomo-instructions", "generated": "2026-11-11T10:00:00Z",
           "profile": "miyo", "md_peer": "x_instructions", "actions": list(actions)}
    return (json.dumps(doc) + "\n").encode("utf-8")


def _insert_action(applied: bool, target: str) -> dict:
    return {"id": "I01", "action": "insert_under_marker", "target_path": target,
            "anchor": {"type": "heading", "value": "X"}, "placement": "before", "content": "x\n", "applied": applied}


def _complete_meta(instance: Path, stem: str, **extra) -> Path:
    stage = instance / "tomo-tmp" / "review" / stem
    stage.mkdir(parents=True, exist_ok=True)
    meta = {"stem": stem, "doc_path": INBOX + stem.replace("_review", " Review.md"),
            "steps_done": ["set_json", "set_md", "doc_mark"], "failed_step": "", "withdrawn": False, **extra}
    (stage / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
    return stage / "meta.json"


def test_start_probes_the_set_json_of_approved_documents_and_lists_a_delivered_review_as_delivered(
        mod, instance, monkeypatch, capsys):
    """Falsifies a listing that classifies without the probe (T2.3's interim): the approved, delivered
    review would read failed-delivery and the fake would record no read of its set (ADR-6)."""
    _config(instance)
    set_w12 = INBOX + "2026-W12_review_instructions.json"
    fake = ReviewFakeVault({
        INBOX + "2026-W13 Review.md": _review_doc("2026-W13", "week", stem="2026-W13_review"),
        INBOX + "2026-W12 Review.md": _review_doc("2026-W12", "week", "approved", stem="2026-W12_review"),
        INBOX + "2026-W11 Review.md": _review_doc("2026-W11", "week", "approved", stem="2026-W11_review"),
        set_w12: _set_json(_insert_action(False, WEEKLY + "2026-W12.md")),
        WEEKLY + "2026-W12.md": _weekly("2026-W12", "2026-03-16"),
    })
    _complete_meta(instance, "2026-W12_review")
    code, out, *_ = _start(mod, monkeypatch, capsys, fake, "")
    assert code == 0 and out["status"] == "ok"
    assert [(r["stem"], r["state"]) for r in out["open_reviews"]] == [
        ("2026-W11_review", "failed-delivery"),          # approved, no set anywhere
        ("2026-W12_review", "delivered"),                # approved, the set waits for Hashi
        ("2026-W13_review", "open"),
    ]
    set_reads = [p for m, p in fake.events if m == "read_file"]
    assert sorted(set_reads) == [INBOX + "2026-W11_review_instructions.json", set_w12]
    assert INBOX + "2026-W13_review_instructions.json" not in fake.paths_seen       # pending: no probe
    assert WEEKLY + "2026-W12.md" in fake.paths_seen                                 # the waiting insert's target


def test_start_reports_applied_once_and_the_second_start_does_not_list_it(mod, instance, monkeypatch, capsys):
    _config(instance)
    fake = ReviewFakeVault({
        INBOX + "2026-W12 Review.md": _review_doc("2026-W12", "week", "approved", stem="2026-W12_review"),
        INBOX + "2026-W12_review_instructions.json": _set_json(_insert_action(True, WEEKLY + "2026-W12.md")),
        INBOX + "2026-W13 Review.md": _review_doc("2026-W13", "week", stem="2026-W13_review"),
    })
    meta_path = _complete_meta(instance, "2026-W12_review")
    _, out, *_ = _start(mod, monkeypatch, capsys, fake, "")
    assert [(r["stem"], r["state"]) for r in out["open_reviews"]] == [("2026-W12_review", "applied"),
                                                                      ("2026-W13_review", "open")]
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    assert meta["applied_reported"] is True and meta["steps_done"] == ["set_json", "set_md", "doc_mark"]
    assert meta["doc_path"] == INBOX + "2026-W12 Review.md"                     # the record is kept, not replaced
    _, out, *_ = _start(mod, monkeypatch, capsys, fake, "")
    assert [(r["stem"], r["state"]) for r in out["open_reviews"]] == [("2026-W13_review", "open")]
    assert fake.writes == []                                                     # nothing of the vault is written
    assert "notices" not in out                                                  # the flag was written


def test_start_keeps_the_listing_when_the_applied_flag_cannot_be_written(mod, instance, monkeypatch, capsys):
    """Falsifies an unguarded ``_record_applied``: an OSError from the flag write would reach main()'s
    handler — the class name on stderr, exit 1, the whole listing lost. The listing is the answer; the
    flag is bookkeeping, and its failure only means the applied review is offered again next time."""
    _config(instance)
    fake = ReviewFakeVault({
        INBOX + "2026-W12 Review.md": _review_doc("2026-W12", "week", "approved", stem="2026-W12_review"),
        INBOX + "2026-W12_review_instructions.json": _set_json(_insert_action(True, WEEKLY + "2026-W12.md")),
        INBOX + "2026-W13 Review.md": _review_doc("2026-W13", "week", stem="2026-W13_review"),
    })
    meta_path = _complete_meta(instance, "2026-W12_review")
    real_save_meta = mod.rdl.save_meta

    def no_space(stage, meta):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(mod.rdl, "save_meta", no_space)
    code, out, _, err = _start(mod, monkeypatch, capsys, fake, "")
    assert code == 0 and out["status"] == "ok" and err == ""
    assert [(r["stem"], r["state"]) for r in out["open_reviews"]] == [("2026-W12_review", "applied"),
                                                                      ("2026-W13_review", "open")]
    assert out["notices"] == ["applied-not-recorded"]
    assert "applied_reported" not in json.loads(meta_path.read_text(encoding="utf-8"))

    monkeypatch.setattr(mod.rdl, "save_meta", real_save_meta)                   # the stage is writable again
    code, out, _, err = _start(mod, monkeypatch, capsys, fake, "")
    assert code == 0 and "notices" not in out
    assert [(r["stem"], r["state"]) for r in out["open_reviews"]] == [("2026-W12_review", "applied"),
                                                                      ("2026-W13_review", "open")]
    assert json.loads(meta_path.read_text(encoding="utf-8"))["applied_reported"] is True


def test_start_keeps_the_listing_when_the_stage_folder_cannot_be_created(mod, instance, monkeypatch, capsys):
    """The ``mkdir`` of a missing stage is guarded like the write: a file where the stage folder
    should be raises OSError (FileExistsError / NotADirectoryError), not exit 1."""
    _config(instance)
    fake = ReviewFakeVault({
        INBOX + "2026-W12 Review.md": _review_doc("2026-W12", "week", "approved", stem="2026-W12_review"),
        INBOX + "2026-W12_review_instructions.json": _set_json(_insert_action(True, WEEKLY + "2026-W12.md")),
    })
    review_root = instance / "tomo-tmp" / "review"
    review_root.mkdir(parents=True)
    (review_root / "2026-W12_review").write_text("not a folder\n", encoding="utf-8")
    code, out, _, err = _start(mod, monkeypatch, capsys, fake, "")
    assert code == 0 and out["status"] == "ok" and err == ""
    assert [(r["stem"], r["state"]) for r in out["open_reviews"]] == [("2026-W12_review", "applied")]
    assert out["notices"] == ["applied-not-recorded"]


def test_start_reports_applied_once_also_when_the_meta_is_gone(mod, instance, monkeypatch, capsys):
    _config(instance)
    fake = ReviewFakeVault({
        INBOX + "2026-W12 Review.md": _review_doc("2026-W12", "week", "approved", stem="2026-W12_review"),
        INBOX + "2026-W12_review_instructions.json": _set_json(_insert_action(True, WEEKLY + "2026-W12.md")),
    })
    _, out, *_ = _start(mod, monkeypatch, capsys, fake, "")
    assert [(r["stem"], r["state"]) for r in out["open_reviews"]] == [("2026-W12_review", "applied")]
    meta_path = instance / "tomo-tmp" / "review" / "2026-W12_review" / "meta.json"
    assert json.loads(meta_path.read_text(encoding="utf-8"))["applied_reported"] is True
    _, out, *_ = _start(mod, monkeypatch, capsys, fake, "")
    assert out["open_reviews"] == []


def test_start_skips_a_document_whose_stem_is_unsafe_with_its_reason(mod, instance, monkeypatch, capsys):
    _config(instance)
    fake = ReviewFakeVault({
        INBOX + "2026-W13 Review.md": _review_doc("2026-W13", "week", stem="../2026-W13_review"),
        INBOX + "2026-W12 Review.md": _review_doc("2026-W12", "week", "approved", stem=".."),
        INBOX + "2026-W11 Review.md": _review_doc("2026-W11", "week", stem="2026-W11_review"),
    })
    _, out, *_ = _start(mod, monkeypatch, capsys, fake, "")
    assert [(r["stem"], r["state"]) for r in out["open_reviews"]] == [("2026-W11_review", "open")]
    assert out["skipped_review_docs"] == [{"doc_path": INBOX + "2026-W12 Review.md", "reason": "stem-unsafe"},
                                          {"doc_path": INBOX + "2026-W13 Review.md", "reason": "stem-unsafe"}]
    assert not any(p.endswith("_instructions.json") for p in fake.paths_seen)


def test_start_a_refused_set_probe_stops_and_is_never_read_as_absent(mod, instance, monkeypatch, capsys):
    _config(instance)
    fake = ReviewFakeVault({
        INBOX + "2026-W12 Review.md": _review_doc("2026-W12", "week", "approved", stem="2026-W12_review"),
    })
    fake.fail[("read_file", INBOX + "2026-W12_review_instructions.json")] = KadoAuthError("401 key refused")
    code, out, *_ = _start(mod, monkeypatch, capsys, fake, "")
    assert code == 0 and out["status"] == "stopped" and out["error"]["kind"] == "kado-auth"
    assert out["open_reviews"] == []
    fake.fail[("read_file", INBOX + "2026-W12_review_instructions.json")] = KadoToolError("kado-read: FORBIDDEN")
    _, out, *_ = _start(mod, monkeypatch, capsys, fake, "")
    assert out["status"] == "stopped" and out["error"]["kind"] == "kado-unreachable"


def test_start_skips_an_unreadable_review_document_and_lists_the_rest(mod, instance, monkeypatch, capsys):
    _config(instance)
    fake = ReviewFakeVault({
        INBOX + "2026-W13 Review.md": _review_doc("2026-W13", "week"),
        INBOX + "2026-W12 Review.md": _review_doc("2026-W12", "week"),
    })
    fake.fail[("read_frontmatter", INBOX + "2026-W12 Review.md")] = KadoToolError("kado-read returned an error")
    _, out, *_ = _start(mod, monkeypatch, capsys, fake, "")
    assert [r["period"] for r in out["open_reviews"]] == ["2026-W13"]
    assert out["skipped_review_docs"] == [{"doc_path": INBOX + "2026-W12 Review.md", "reason": "frontmatter-unreadable"}]


def test_start_without_an_inbox_lists_nothing_and_says_so(mod, instance, monkeypatch, capsys):
    (instance / "config" / "vault-config.yaml").write_text("profile: miyo\n", encoding="utf-8")
    (instance / "empty").mkdir()
    fake = ReviewFakeVault({INBOX + "2026-W13 Review.md": _review_doc("2026-W13", "week")})
    monkeypatch.setattr(mod, "KadoClient", fake)
    code = mod.main(["--profiles-dir", "empty", "start", "--args=", "--today", TODAY])
    out = json.loads(capsys.readouterr()[0])
    assert code == 0 and out["status"] == "ok" and out["request"]["period"] == "2026-W45"
    assert out["open_reviews"] == [] and out["problems"] == ["inbox-not-configured"]
    assert fake.call_count == 0


def test_start_kado_unreachable_stops(mod, instance, monkeypatch, capsys):
    _config(instance)
    fake = ReviewFakeVault({INBOX + "2026-W13 Review.md": _review_doc("2026-W13", "week")})
    fake.connection_error = KadoConnectionError("Kado unreachable at 127.0.0.1:23026 (ConnectionRefusedError)")
    code, out, *_ = _start(mod, monkeypatch, capsys, fake, "")
    assert code == 0 and out["status"] == "stopped"
    assert out["error"]["kind"] == "kado-unreachable" and "127.0.0.1:23026" in out["error"]["detail"]
    assert out["open_reviews"] == [] and out["request"]["period"] == "2026-W45"

    fake = ReviewFakeVault({INBOX + "2026-W13 Review.md": _review_doc("2026-W13", "week")})
    fake.auth_error = KadoAuthError("401")
    _, out, *_ = _start(mod, monkeypatch, capsys, fake, "")
    assert out["status"] == "stopped" and out["error"]["kind"] == "kado-auth"


def test_start_stdout_carries_no_note_text(mod, instance, monkeypatch, capsys):
    """`start` reads the review document's frontmatter, never its text. The body marker cannot reach it either
    way (and _run would catch it), so the check that can fail is on what start does read: a frontmatter value
    it has no use for must not be echoed, and no note is read (read_note) - the body is never fetched."""
    _config(instance)
    doc = _review_doc("2026-W13", "week").replace("review_language: de\n", f"review_language: de\nreview_note: {FM_MARKER}\n")
    assert FM_MARKER in doc
    fake = ReviewFakeVault({INBOX + "2026-W13 Review.md": doc})
    _, out, raw, err = _start(mod, monkeypatch, capsys, fake, "")
    assert [r["stem"] for r in out["open_reviews"]] == ["2026-W13_review"]
    assert FM_MARKER not in raw and FM_MARKER not in err and BODY_MARKER not in raw and "Approved" not in raw
    assert raw.isascii()
    assert ("read_frontmatter", INBOX + "2026-W13 Review.md") in fake.events
    assert [e for e in fake.events if e[0] == "read_note"] == [], "start fetches no note text"


def test_start_without_args_exits_2(mod, instance, capsys):
    with pytest.raises(SystemExit) as info:
        mod.main(["start"])
    assert info.value.code == 2


# ---------------------------------------------------------------- the quarter (spec 046 T1.4)

def test_writer_input_for_a_quarter_drops_the_null_week_rule(mod):
    confirmed = {"kind": "quarter", "folder": "Calendar/304 Quarterly", "format": "YYYY-[Q]Q",
                 "first_day": None, "min_days": None, "template": None}
    data = mod.writer_input(confirmed, "quarter")
    assert "first_day" not in data and "min_days" not in data
    assert data == {"kind": "quarter", "folder": "Calendar/304 Quarterly", "format": "YYYY-[Q]Q", "template": None}


def test_writer_input_for_a_week_keeps_its_week_rule(mod):
    data = mod.writer_input({"kind": "week", "first_day": None, "min_days": None}, "week")
    assert data == {"kind": "week", "first_day": None, "min_days": None}
