#!/usr/bin/env python3
# version: 0.1.0
"""test_052_tracker_expectations.py — a tracker change carries the value it replaces (052 T3.3).

PRD F2-AC2, F2-AC5 to F2-AC8; SDD "a tracker (traced)" and "Error Handling". The sets are written by the real
`instruction-render.py` and checked by the real `instructions-diff.py` and `instructions-dryrun.py`; only Kado is
a fake. The documents of the round trip come from the real reducer, renderer and parser.

All data is synthetic; every file goes to tmp_path.
"""
from __future__ import annotations

import json

import pytest
from jsonschema import validate

import test_052_certain_deletions_pass2 as kit
from test_052_certain_deletions_pass2 import DAILY, INBOX, NOTE, SCRIPTS_DIR, ir, item, pass2  # noqa: F401
from test_052_checkbox_values import script
from test_052_tracker_proposals_e2e import DAY, run, tracker  # noqa: F401
from test_052_withdrawal_and_coverage import assert_only_the_record_lets_it_pass, assert_told

from lib import left_out  # noqa: E402
from lib.kado_client import KadoConnectionError, KadoError  # noqa: E402
from lib.render_md import compute_payload_digest  # noqa: E402
from lib.tracker_proposals import load_tracker_fields  # noqa: E402

OTHER = f"{INBOX}Nap.md"
LATER = "a later entry"
NOT_DELETED = "- ⚠️ **Not deleted:** [[{}]] — a change that was to carry its content over is not in these instructions"
UNSEEN = ("- ⚠️ **Not deleted:** [[Sleep]] — Tomo could not read it while writing the instructions, so it cannot tell whether "
          "you added text to it. Check it, then delete it yourself")
NOT_CHANGED = "- ⚠️ **Not changed:** `{}` in [[2026-12-27]] (from [[{}]]) — {}"
HAS_VALUE = "the daily note has a value there that the suggestions did not show"
TWO_VALUES = "another approved entry sets it to a different value"
UNREADABLE = "Tomo could not read the note"
UNUSABLE = "the approved value is not a text, a number or a yes or no"
NO_DAILY_NOTE = "- ⚠️ **Not changed:** {} [[2026-12-27]] — there is no daily note for this day"
NOT_CONFIGURED = "your vault configuration does not say how this tracker is written"
ABSENT = object()


def entry(field="Sleep", value="6", current=ABSENT, source=NOTE, accepted=True):
    shown = {} if current is ABSENT else {"current_value": current}
    return {"accepted": accepted, "field": field, "value": value, "source_item_key": source,
            "source_stem": source.rsplit("/", 1)[-1][:-3], **shown}


def day(*entries, date="2026-12-27"):
    return {"date": date, "trackers": list(entries)}


@pytest.fixture(autouse=True)
def reads(monkeypatch):
    """The paths Pass 2 reads whole."""
    seen = []
    real = kit.FakeKado.read_note
    monkeypatch.setattr(kit.FakeKado, "read_note", lambda self, path: seen.append(path) or real(self, path))
    return seen


@pytest.fixture
def configured(tmp_path):
    def write(**fields):
        (tmp_path / "none.json").write_text(json.dumps({"daily_notes": {"tracker_fields": [
            {"name": name, "syntax": syntax, "section": section} for name, (syntax, section) in fields.items()]}}),
            encoding="utf-8")
    return write


@pytest.fixture
def two_sources(tmp_path, monkeypatch):
    """A baseline for the second source too, so that only its tracker can keep it."""
    monkeypatch.setattr(kit.source_baselines, "lookup", lambda *_args: "0" * 64)


def set_trackers(result):
    return [a for a in result.doc["actions"] if a["action"] == "update_tracker"]


def expected(result):
    return {a["field"]: a.get("expected_value", ABSENT) for a in set_trackers(result)}


def causes(result):
    return [(r["field"], r["cause"]) for r in result.doc.get("tomo", {}).get("left_out", [])]


def assert_trackers_fit_both_schemas(result):
    """The trackers alone: the hash of a deletion is T3.4's."""
    doc = {**result.doc, "actions": set_trackers(result)}
    doc["action_count"] = len(doc["actions"])
    for name in ("instructions.schema.json", "hashi-instructions.schema.json"):
        validate(doc, json.loads((SCRIPTS_DIR.parent / "schemas" / name).read_text(encoding="utf-8")))


# ── The value the document showed ────────────────────────────────────────────


@pytest.mark.parametrize("confirmed", [[], [item()]])
@pytest.mark.parametrize("shown, now", [("7", "7"), ("7", LATER), ("7", ""), ("", ""), ("", LATER), ("", "0")])
def test_the_shown_value_is_expected_whatever_the_note_holds_now(pass2, reads, confirmed, shown, now):  # noqa: F811
    result = pass2(confirmed, [day(entry(current=shown))], notes={DAILY: f"Sleep:: {now}\n"})
    assert expected(result) == {"Sleep": shown}
    assert DAILY not in reads
    assert result.relay == [] and result.audit.returncode == 0
    assert LATER not in result.stderr + result.md + json.dumps(result.doc)
    assert_trackers_fit_both_schemas(result)


def test_what_is_not_ticked_gives_no_change(pass2, reads):  # noqa: F811
    result = pass2([], [day(entry(current="7", accepted=False), entry("Steps", "1", accepted=False))])
    assert result.doc["actions"] == [] and causes(result) == []
    assert DAILY not in reads


# ── A document without the value ─────────────────────────────────────────────


@pytest.mark.parametrize("confirmed", [[], [item()]])
@pytest.mark.parametrize("current", [ABSENT, None])
@pytest.mark.parametrize("note", ["Sleep::\n", "Sleep::  \t\r\n", "# Daily Log\n"])
def test_a_blank_tracker_goes_on(pass2, confirmed, current, note):  # noqa: F811
    result = pass2(confirmed, [day(entry(current=current))], notes={DAILY: note})
    assert expected(result) == {"Sleep": ""}
    assert result.relay == [] and result.audit.returncode == 0


@pytest.mark.parametrize("current", [ABSENT, None])
@pytest.mark.parametrize("value", ["7", "0", "false", "6"])
def test_a_filled_tracker_is_left_out_and_named(pass2, tmp_path, current, value):  # noqa: F811
    result = pass2([], [day(entry(current=current))], notes={DAILY: f"Sleep:: {value} secret\n"})
    assert result.doc["actions"] == []
    assert causes(result) == [("Sleep", "tracker-has-value")]
    assert_told(result, NOT_CHANGED.format("Sleep", "Sleep", HAS_VALUE), NOT_DELETED.format("Sleep"))
    assert "secret" not in result.stderr + result.md + json.dumps(result.doc)
    assert_only_the_record_lets_it_pass(tmp_path, result)


def test_the_value_is_sought_where_hashi_writes(pass2, configured):  # noqa: F811
    configured(Calm=("callout_body", "Evening"), Mood=("callout_body", None), Walk=("inline_field", "Habit"))
    note = "Calm:: elsewhere\n> [!note] Evening\n> Calm::\n\n> [!note] Mood\n> Mood:: fine\n\n[Walk:: far]\n"
    result = pass2([], [day(*(entry(f, "x") for f in ("Calm", "Mood", "Walk")))], notes={DAILY: note})
    assert expected(result) == {"Calm": ""}
    assert causes(result) == [("Mood", "tracker-has-value"), ("Walk", "tracker-has-value")]


def test_one_read_per_daily_note(pass2, reads):  # noqa: F811
    second = "Calendar/301 Daily/2026-12-26.md"
    result = pass2([], [day(entry("Sleep"), entry("Steps")), day(entry("Mood"), entry("Walk"), date="2026-12-26")],
                   notes={second: ""})
    assert len(expected(result)) == 4
    assert sorted(p for p in reads if "Daily" in p) == [second, DAILY]


@pytest.mark.parametrize("broken", ["read", "client"])
def test_a_value_tomo_could_not_read_is_not_blank(pass2, monkeypatch, broken):  # noqa: F811
    if broken == "client":
        class NoKado(kit.FakeKado):
            def __init__(self, _notes):
                raise KadoError("no token")
        monkeypatch.setattr(kit, "FakeKado", NoKado)
    result = pass2([], [day(entry(), entry("Steps", current="1"))], notes={DAILY: KadoConnectionError("down")})
    assert result.rc == 0
    assert expected(result) == {"Steps": "1"}
    assert causes(result) == [("Sleep", "note-unreadable")]
    assert_told(result, NOT_CHANGED.format("Sleep", "Sleep", UNREADABLE), NOT_DELETED.format("Sleep") if broken == "read" else UNSEEN)
    assert result.audit.returncode == 0


# ── No daily note ────────────────────────────────────────────────────────────


@pytest.mark.parametrize("confirmed", [[], [item()]])
@pytest.mark.parametrize("current", ["", "7", None, ABSENT])
def test_a_day_that_still_has_no_note_is_told(pass2, confirmed, current):  # noqa: F811
    result = pass2(confirmed, [day(entry(current=current))], notes={DAILY: None})
    assert set_trackers(result) == [] and causes(result) == []
    assert NO_DAILY_NOTE.format("`Sleep` in") in result.relay
    assert result.audit.returncode == 0


@pytest.mark.parametrize("bucket, words", [
    ("log_entries", "the log entry in"), ("log_links", "the link to [[Walk]] in the log of")])
def test_a_document_with_log_changes_only_asks_for_the_note_too(pass2, bucket, words):  # noqa: F811
    """Without a client nobody asks, and Hashi can only fail what goes out."""
    one = {"accepted": True, "content": "Slept", "target_stem": "Walk", "source_stem": "Sleep", "source_item_key": NOTE}
    result = pass2([], [{"date": "2026-12-27", bucket: [one]}], notes={DAILY: None})
    assert result.doc["actions"] == []
    assert NO_DAILY_NOTE.format(words) in result.relay
    assert result.audit.returncode == 0, result.audit.stdout


def test_nothing_ticked_asks_kado_nothing(pass2, monkeypatch):  # noqa: F811
    made = []
    monkeypatch.setattr(kit.FakeKado, "__init__", lambda self, notes: made.append(self))
    assert pass2([], [day(entry(accepted=False))]).rc == 0
    assert made == []


@pytest.mark.parametrize("current", ["", ABSENT])
def test_two_sources_of_one_change_on_a_day_without_a_note(pass2, two_sources, current):  # noqa: F811
    """The second line only said "it needs a note that these instructions do not file or create"."""
    result = pass2([], [day(entry(current=current), entry(current=current, source=OTHER))], notes={DAILY: None})
    assert causes(result) == [("Sleep", left_out.DAILY_NOTE_MISSING)]
    assert sorted(result.relay) == sorted([
        NO_DAILY_NOTE.format("`Sleep` in"),
        *(f"- ⚠️ **Not deleted:** [[{name}]] — its daily note does not exist" for name in ("Sleep", "Nap"))])
    assert result.md.count("**Not changed:**") == 0 and result.md.count("**Not deleted:**") == 2
    assert result.audit.returncode == 0, result.audit.stdout


def test_a_day_whose_note_was_made_since_expects_no_value(pass2):  # noqa: F811
    result = pass2([item()], [day(entry(current=""))], notes={DAILY: "Sleep:: 0\n"})
    assert expected(result) == {"Sleep": ""}


# ── Two proposals for one field and day ──────────────────────────────────────


@pytest.mark.parametrize("days", [
    lambda a, b: [day(a, b)], lambda a, b: [day(a), day(b)]])
@pytest.mark.parametrize("current", ["7", ABSENT])
def test_two_values_leave_both_out_and_keep_both_sources(pass2, two_sources, tmp_path, days, current):  # noqa: F811
    result = pass2([], days(entry(current=current), entry(value="8", current=current, source=OTHER)))
    assert result.doc["actions"] == []
    assert causes(result) == [("Sleep", "tracker-two-values")] * 2
    assert_told(result, NOT_CHANGED.format("Sleep", "Sleep", TWO_VALUES), NOT_CHANGED.format("Sleep", "Nap", TWO_VALUES),
                NOT_DELETED.format("Sleep"), NOT_DELETED.format("Nap"))
    assert_only_the_record_lets_it_pass(tmp_path, result)


@pytest.mark.parametrize("first, second", [("6", "6"), ("0", 0), ("true", True), (" 6", "6")])
def test_equal_values_become_one_action_both_sources_wait_for(pass2, two_sources, first, second):  # noqa: F811
    result = pass2([], [day(entry(value=first, current="7"), entry(value=second, current="7", source=OTHER))])
    (change,) = set_trackers(result)
    assert (change["value"], change["expected_value"]) == (first, "7")
    deletions = {a["source_path"]: a["depends_on"] for a in result.doc["actions"] if a["action"] == "delete_source"}
    assert deletions == {NOTE: [change["id"]], OTHER: [change["id"]]}
    assert causes(result) == [("Sleep", left_out.MERGED)] and result.relay == []
    assert result.audit.returncode == 0, result.audit.stdout


def test_equal_values_that_cannot_be_written_are_both_left_out(pass2, two_sources):  # noqa: F811
    result = pass2([], [day(entry(), entry(source=OTHER))], notes={DAILY: "Sleep:: 7\n"})
    assert result.doc["actions"] == []
    assert causes(result) == [("Sleep", "tracker-has-value")] * 2
    assert result.audit.returncode == 0, result.audit.stdout


def test_one_field_on_two_days_is_two_changes(pass2):  # noqa: F811
    result = pass2([], [day(entry(current="")), day(entry(value="8", current="7"), date="2026-12-26")],
                   notes={"Calendar/301 Daily/2026-12-26.md": ""})
    assert [(a["date"], a["expected_value"]) for a in set_trackers(result)] == [("2026-12-27", ""), ("2026-12-26", "7")]


def test_two_states_of_a_checkbox_are_two_values(pass2, configured):  # noqa: F811
    configured(Walk=("checkbox", None))
    result = pass2([], [day(entry("Walk", "true"), entry("Walk", "false"))])
    assert set_trackers(result) == [] and causes(result) == [("Walk", "tracker-two-values")] * 2


# ── Syntax and section ───────────────────────────────────────────────────────


@pytest.mark.parametrize("syntax", ["checkbox", "task_checkbox"])
@pytest.mark.parametrize("current", [ABSENT, None, "", "true"])
def test_a_checkbox_carries_no_expectation_and_needs_no_read(pass2, reads, configured, syntax, current):  # noqa: F811
    configured(Walk=(syntax, "Habit"))
    result = pass2([], [day(entry("Walk", "true", current=current))], notes={DAILY: "- [x] Walk\n"})
    (change,) = set_trackers(result)
    assert (change["syntax"], change["value"]) == ("checkbox", True) and "expected_value" not in change
    assert DAILY not in reads
    assert_trackers_fit_both_schemas(result)


@pytest.mark.parametrize("section, heading", [(2026, "2026"), (0, "0"), (1.5, "1.5")])
def test_a_section_yaml_reads_as_a_number_is_the_heading(pass2, configured, section, heading):  # noqa: F811
    configured(Calm=("callout_body", section))
    note = f"## {heading}\n> Calm::\n\n## Calm\n> Calm:: other\n"
    result = pass2([], [day(entry("Calm", "x"))], notes={DAILY: note})
    (change,) = set_trackers(result)
    assert (change["section"], change["expected_value"]) == (heading, "")
    assert_trackers_fit_both_schemas(result)


@pytest.mark.parametrize("syntax, section", [
    ("callout_body", True), ("callout_body", ["Habit"]), ("frontmatter", None), (["checkbox"], None), (7, None)])
@pytest.mark.parametrize("current", ["", ABSENT])
def test_a_tracker_that_is_not_usably_configured_is_left_out(pass2, configured, syntax, section, current):  # noqa: F811
    configured(Calm=(syntax, section))
    result = pass2([], [day(entry("Calm", "x", current=current), entry("Sleep", current=""))])
    assert expected(result) == {"Sleep": ""}
    assert causes(result) == [("Calm", "tracker-not-configured")]
    assert NOT_CHANGED.format("Calm", "Sleep", NOT_CONFIGURED) in result.relay
    assert_trackers_fit_both_schemas(result)


def test_a_section_an_inline_field_does_not_need_is_dropped(pass2, configured):  # noqa: F811
    configured(Calm=("inline_field", True))
    result = pass2([], [day(entry("Calm", "x", current=""))])
    (change,) = set_trackers(result)
    assert change["section"] is None
    assert_trackers_fit_both_schemas(result)


def test_only_numbers_become_text(tmp_path):
    sections = [2026, 1.5, "Habit", None, True, ["x"]]
    path = tmp_path / "ctx.json"
    path.write_text(json.dumps({"daily_notes": {"tracker_fields": [
        {"name": f"f{i}", "syntax": "callout_body", "section": s} for i, s in enumerate(sections)]}}), encoding="utf-8")
    assert [f["section"] for f in load_tracker_fields(path).values()] == ["2026", "1.5", "Habit", None, True, ["x"]]


# ── A value the wire does not know ───────────────────────────────────────────


@pytest.mark.parametrize("value", [None, ["6"], {"a": 6}, float("nan"), float("inf")],
                         ids=["null", "list", "object", "nan", "infinity"])
@pytest.mark.parametrize("syntax", ["inline_field", "checkbox"])
def test_a_value_hashi_would_refuse_costs_that_change_only(pass2, configured, two_sources, tmp_path,  # noqa: F811
                                                           value, syntax):
    """Only an edited wire file can hold one. Hashi would refuse the whole set."""
    configured(Calm=(syntax, None))
    result = pass2([], [day(entry("Calm", value, current="", source=OTHER), entry(current="7"))])
    assert expected(result) == {"Sleep": "7"}
    assert causes(result) == [("Calm", "tracker-value-unusable")]
    assert_told(result, NOT_CHANGED.format("Calm", "Nap", UNUSABLE), NOT_DELETED.format("Nap"))
    assert_only_the_record_lets_it_pass(tmp_path, result)


@pytest.mark.parametrize("value", ["6", "", 0, 6, 1.5, True, False])
def test_every_value_the_wire_knows_goes_on(pass2, value):  # noqa: F811
    (change,) = set_trackers(pass2([], [day(entry(value=value, current=""))]))
    assert change["value"] == value and type(change["value"]) is type(value)


def test_an_unusable_value_does_not_take_the_other_approval_with_it(pass2, two_sources):  # noqa: F811
    result = pass2([], [day(entry(value=["6"], current="7"), entry(value="6", current="7", source=OTHER))])
    (change,) = set_trackers(result)
    assert (change["value"], change["expected_value"]) == ("6", "7")
    assert causes(result) == [("Sleep", "tracker-value-unusable")]
    assert result.deleted == [OTHER]


# ── From the suggestions to the set ──────────────────────────────────────────

VALUES = {"Sleep": "7", "Mood": "", "Steps": "0", "Calm": "a `b` \"c\"", "Walk": "(currently `1`)"}


@pytest.fixture
def approved(run, tmp_path):  # noqa: F811
    """`approved(edited_in)`: the parsed document after the user accepted every tracker there."""
    def approve(edited_in, change=lambda wire: None):
        fields = [{"name": f, "syntax": "inline_field", "section": None} for f in VALUES]
        note = "".join(f"{f}:: {v}\n" for f, v in VALUES.items())
        made = run({"a": [tracker(f, "new") for f in VALUES]}, note, fields=fields)
        md, wire = tmp_path / "doc.md", tmp_path / "wire.json"
        if edited_in == "markdown":
            md.write_text(made.md.replace("- [ ] Accept", "- [x] Accept"), encoding="utf-8")
        else:
            for one in made.wire["daily_updates"][0]["trackers"]:
                one["accepted"] = True
            change(made.wire)
            wire.write_text(json.dumps(made.wire), encoding="utf-8")
        parsed = script("suggestion-parser.py", "--file", md, "--suggestions-doc", tmp_path / "doc.json",
                        "--suggestions-json", wire)
        assert parsed.returncode == 0, parsed.stderr
        assert ("markdown is authoritative" in parsed.stderr) == (edited_in == "markdown")
        return json.loads(parsed.stdout)["daily_updates"]
    return approve


@pytest.mark.parametrize("edited_in", ["markdown", "hashi"])
def test_the_value_of_the_document_reaches_the_action(approved, pass2, edited_in):  # noqa: F811
    result = pass2([], approved(edited_in), notes={f"Calendar/301 Daily/{DAY}.md": f"Sleep:: {LATER}\n"})
    assert expected(result) == VALUES
    assert_trackers_fit_both_schemas(result)


def test_a_wire_from_before_still_counts_and_its_values_are_read(approved, pass2):  # noqa: F811
    def older(wire):
        for one in wire["daily_updates"][0]["trackers"]:
            del one["current_value"]
    result = pass2([], approved("hashi", older), notes={f"Calendar/301 Daily/{DAY}.md": "Sleep:: 7\nMood::\n"})
    assert causes(result) == [("Sleep", "tracker-has-value")]
    assert expected(result) == {"Mood": "", "Steps": "", "Calm": "", "Walk": ""}


def test_an_untouched_wire_does_not_count_as_edited(run, tmp_path):  # noqa: F811
    made = run({"a": [tracker("Sleep", 6)]}, "Sleep:: 7\n")
    assert made.wire["daily_updates"][0]["trackers"][0]["current_value"] == "7"
    assert compute_payload_digest(made.wire) == made.wire["emit_digest"]
    parsed = script("suggestion-parser.py", "--file", tmp_path / "doc.md", "--suggestions-doc", tmp_path / "doc.json",
                    "--suggestions-json", tmp_path / "wire.json")
    assert parsed.returncode == 0 and "markdown is authoritative" in parsed.stderr
