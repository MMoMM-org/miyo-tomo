#!/usr/bin/env python3
# version: 0.2.0
"""test_052_end_to_end.py — one whole `/inbox` with a user who goes on writing, up to the set Hashi applied (052 T5.1).

PRD F4 to F6, SDD "Runtime View" and "which state counts for a source". `inbox_run_kit` runs the scripts of both passes on six inbox
notes: three go under a new heading of a MOC, one has a picture and a log entry, one is the transcript of a recording, one sets a
tracker of each syntax, one is only to be deleted; a seventh goes to a tag handler. `inbox_run_checks` says when the user edits and
what must hold after every run. Here: no edit, the text of a source, and the set applied again. The trackers and the places the set
writes to stand in `test_052_end_to_end_trackers.py` and `test_052_end_to_end_places.py`, relationship lines and review blocks in
`test_052_end_to_end_lines.py`.

All data is invented; every file goes to tmp_path.
"""
from __future__ import annotations

import pytest

import hashi_stand_in as hashi
from inbox_run_checks import BODY, FAILED, IS, LINE, MOMENTS, NEEDS, SOURCES, WHOLE, drive, settled, swap
from inbox_run_kit import (
    ASSETS, CAPTURE, DAILY, DAYLOG, DREAM, HELD, KADO_SAYS, MEMO, MOC, NAP, NOTES, OLD, OTHER, REST, SLEEP, WANTED, InboxRun)
from producer_sweep_kit import Bench


@pytest.fixture
def start(tmp_path, monkeypatch, capsys):
    return lambda **kw: InboxRun(Bench(tmp_path, monkeypatch, capsys), **kw)


# ── Nobody edits ─────────────────────────────────────────────────────────────


@pytest.mark.parametrize("relink", [False, True], ids=["links stay", "Obsidian rewrites links"])
def test_without_an_edit_everything_is_applied(start, relink):
    """PRD "0 needless refusals"; the picture is filed under another name, and its note is deleted all the same (F5-AC6)."""
    run = drive(start(), {}, "after")
    assert set(run.named) == WHOLE and run.relay == []
    if relink:
        doc = run.doc
        next(a for a in doc["actions"] if a["action"] == "move_asset")["destination"] = f"{ASSETS}bed 2.png"
        run.vault.files[run.set_path] = hashi.json.dumps(doc)
    assert settled(run, relink=relink) == {}
    assert not set(SOURCES) & set(run.files)
    assert run.files[MOC].split("\n")[7:13] == ["", "## Short sleep", "", "- [[Stairs]]", "- [[Naps]]", "- [[Resting]]"]
    assert ("![[bed 2.png]]" in run.files[f"{NOTES}Bad night.md"]) == relink
    daily = run.files[DAILY]
    assert f"Sleep:: {WANTED}\n" in daily and "> Calm:: private-very\n" in daily and "- [x] Walk\n" in daily


def test_each_change_names_what_it_needs_and_what_was_read(start):
    """SDD "Application Data Models", F5-AC2, F5-AC3."""
    run = drive(start(), {}, "after")
    named, ids = run.named, {action["id"]: name for name, action in run.named.items()}
    needs = {name: sorted(ids[i] for i in a["depends_on"]) for name, a in named.items() if a.get("depends_on")}
    assert needs == {
        "enter Bad night": ["file Bad night"], "enter Naps": ["file Naps"], "enter Stairs": ["file Stairs"], "enter Resting": ["file Resting"],
        "delete Sleep": ["file Bad night", "file bed.png", "log Bad night"], "delete Nap": ["file Naps"], "delete Nap.m4a": ["delete Nap", "file Naps"],
        "delete Dream": ["file Stairs"], "delete Rest": ["file Resting"], "delete Day": ["log the entry", "set Calm", "set Sleep", "set Walk"],
        "delete Capture": ["insert into Log"]}
    assert [named[f"set {field}"].get("expected_value") for field in ("Sleep", "Calm", "Walk")] == [str(HELD), "private-calm", None]
    assert {n for n, a in named.items() if BODY in a} == {n for n in WHOLE if n.startswith("delete") and n != "delete Nap.m4a"}


# ── The text of a source ─────────────────────────────────────────────────────

EXTENDED = {SLEEP: "delete Sleep", NAP: "delete Nap", REST: "delete Rest", DREAM: "delete Dream", DAYLOG: "delete Day",
            CAPTURE: "delete Capture", OLD: "delete Old"}
FILED_WHOLE = (SLEEP, NAP, REST)


@pytest.mark.parametrize("moment", MOMENTS)
@pytest.mark.parametrize("path", EXTENDED, ids=EXTENDED.values())
def test_a_source_the_user_extended_is_kept_unless_its_new_text_is_filed(start, path, moment):
    """SDD "which state counts for a source": F4-AC2, F4-AC5, F4-AC6."""
    run = drive(start(), {path: lambda text: f"{text}\nmine\n"}, moment)
    carried = path in FILED_WHOLE and moment != "after"
    assert set(run.named) == WHOLE and run.relay == []
    rests_on = run.built if carried else run.recorded
    assert run.named[EXTENDED[path]][BODY] == hashi.seen(rests_on[path], {"action": "delete_source", "source_path": path})[2]
    assert settled(run) == ({} if carried else {EXTENDED[path]: BODY, **({"delete Nap.m4a": NEEDS} if path == NAP else {})})
    assert sum("\nmine\n" in text for text in run.files.values()) == 1


@pytest.mark.parametrize("moment", MOMENTS)
@pytest.mark.parametrize("change", [
    lambda text: f"---\nmood: mine\n---\n{hashi.properties(text)[1]}", lambda text: text.replace(".\n", ".  \n") + "\n \t\n",
    lambda text: text.replace("\n", "\r\n")], ids=["properties", "spaces and blank lines", "windows line ends"])
def test_what_is_no_text_keeps_no_source(start, change, moment):
    """F4-AC3, F4-AC4: by the summary only, so the recorded text counts."""
    run = drive(start(), {DREAM: change}, moment)
    assert set(run.named) == WHOLE and settled(run) == {} and DREAM not in run.files


@pytest.mark.parametrize("what", ["gone", "damaged", "of another run"])
def test_without_a_record_only_what_is_filed_whole_is_deleted(start, what):
    """F4-AC7, SDD "Registry missing or damaged"."""
    run = start()
    run.triage()
    run.setup()
    run.recorded = run.files
    run.suggest()
    run.approve()
    path = run.root / "state" / "source-baselines.json"
    text = path.read_text(encoding="utf-8")
    path.write_text({"gone": '{"version": 1, "sources": {}}', "damaged": text[:-9], "of another run": text.replace("ab12cd", "ab12ce")}[what],
                    encoding="utf-8")
    run.synthesize()
    run.built = run.files
    assert WHOLE - set(run.named) == {"delete Dream", "delete Day", "delete Capture", "delete Old"}
    told, reasons = zip(*(line.split(" — ") for line in run.relay))
    assert sorted(told) == [f"- ⚠️ **Not deleted:** [[{stem}]]" for stem in ("Capture", "Day", "Dream", "Old")]
    assert all(reason.startswith("Tomo has no record of the text it analysed") for reason in reasons)
    path.write_text(text, encoding="utf-8")
    assert settled(run) == {} and {DREAM, DAYLOG, CAPTURE, OLD} <= set(run.files)


def test_a_source_kado_does_not_give_out_is_deleted_only_when_its_text_is_filed(start):
    """F4-AC7: unreadable before the analysis, then unreadable while the set is built."""
    run = start()
    run.triage()
    run.unreadable(DREAM, NAP)
    run.setup()
    run.unreadable()
    run.recorded = run.files
    run.suggest()
    run.approve()
    run.unreadable(REST, NAP)
    run.synthesize()
    run.unreadable()
    run.built = run.files
    assert WHOLE - set(run.named) == {"delete Dream", "delete Rest", "delete Nap", "delete Nap.m4a"}
    told = dict(line.split(" — ", 1) for line in run.relay)
    assert {name[len("- ⚠️ **Not deleted:** "):]: reason.split(",")[0].split(".")[0] for name, reason in told.items()} == {
        "[[Dream]]": "Tomo could not reliably read it before the analysis",
        **dict.fromkeys(("[[Rest]]", "[[Nap]]"), "Tomo could not read it while writing the instructions"),
        "[[Nap.m4a]]": "it stays together with its transcript"}
    assert settled(run) == {} and {DREAM, REST, NAP, MEMO} <= set(run.files) and SLEEP not in run.files


def test_a_source_read_only_in_pass_2_goes_when_that_text_is_filed_whole(start):
    """ADR-8, SDD "No usable entry, body filed whole": the null entry of Pass 1 does not count against it."""
    run = _with_pass_1_reading_all_but(start(), REST)
    assert '"body_sha256": null' in run.read("state/source-baselines.json")
    assert set(run.named) == WHOLE and run.relay == []
    assert run.named["delete Rest"][BODY] == hashi.seen(run.built[REST], {"action": "delete_source", "source_path": REST})[2]
    assert settled(run) == {} and REST not in run.files


def _with_pass_1_reading_all_but(run: InboxRun, *paths: str) -> InboxRun:
    run.triage()
    run.unreadable(*paths)
    run.setup()
    run.unreadable()
    run.recorded = run.files
    run.suggest()
    run.approve()
    run.synthesize()
    run.built = run.files
    return run


@pytest.mark.parametrize("what", ["a note is unreadable", "the record is damaged", "the record cannot be saved"])
def test_no_warning_says_that_a_note_stays_which_is_deleted(start, what):
    """T5.5, fault 3: `Rest` is filed whole and goes (ADR-8), so before the analysis nobody can promise that it stays. A damaged
    record says so of the notes of earlier runs, for which ADR-8 holds just the same."""
    run, record = start(), "state/source-baselines.json"
    if what == "the record is damaged":
        run.write(record, "{")
    elif what == "the record cannot be saved":
        (run.root / record).mkdir(parents=True)
    _with_pass_1_reading_all_but(run, *([REST] if what == "a note is unreadable" else []))
    warned = [line for line in run.read("tomo-tmp/setup-warnings.txt").split("\n") if "has no description" not in line and line]
    assert warned and "delete Rest" in run.named
    assert not [line for line in warned if "will not delete" in line], warned


@pytest.mark.parametrize("when, call, path", [
    ("setup", "read_note", REST), ("suggest", "read_note", DAILY), ("suggest", "write_frontmatter", REST), ("synthesize", "read_note", REST),
    ("synthesize", "read_note", MOC), ("synthesize", "read_note", DAILY), ("synthesize", "read_note", "T/gist.md")])
def test_what_kado_answers_is_not_printed(start, when, call, path):
    """T5.5, fault 4: what Kado says about an error can name anything of the vault."""
    run = start()
    for step in ("triage", "setup", "suggest", "approve", "synthesize"):
        run.unreadable(*([path] if step == when else []), call=call)
        try:
            getattr(run, step)()
        except AssertionError:                                    # without the template the coverage check stops the run
            assert path == "T/gist.md"
    assert KADO_SAYS not in run.printed + "".join(run.relay + run.attachment_relay)


# ── Text where the properties stand ──────────────────────────────────────────

TEXT_AT_TOP = "the text between the two --- lines at its top counts as properties, which are not filed, so it would be lost"
READ_AGAIN = (SLEEP, NAP, DREAM, REST)                             # Pass 2 reads these to make a note of them


def write_at_top(text: str) -> str:
    return f"---\nmine of today\n---\n{hashi.properties(text)[1]}"


@pytest.mark.parametrize("moment", ["during", "between"])
@pytest.mark.parametrize("path", READ_AGAIN, ids=[EXTENDED[path] for path in READ_AGAIN])
def test_text_in_the_place_of_the_properties_keeps_its_source(start, path, moment):
    """The row "Text instead of properties": that text is neither filed nor part of the hash."""
    run = drive(start(), {path: write_at_top}, moment)
    kept = [EXTENDED[path], *(["delete Nap.m4a"] if path == NAP else [])]
    assert WHOLE - set(run.named) == set(kept)
    assert run.relay[0].startswith(f"- ⚠️ **Not deleted:** [[{EXTENDED[path][7:]}]] — {TEXT_AT_TOP}") and len(run.relay) == len(kept)
    assert settled(run) == {} and "mine of today" in run.files[path]


@pytest.mark.xfail(strict=True, reason="found by this test, not decided: the text is deleted with the source")
@pytest.mark.parametrize("path, moment", [*((path, moment) for path in (DAYLOG, CAPTURE, OLD) for moment in ("during", "between")), (DREAM, "after")])
def test_text_in_the_place_of_the_properties_keeps_a_source_that_is_not_read_again(start, path, moment):
    """Pass 2 reads no source of which it makes no note, and the hash Hashi compares leaves that place out at every moment."""
    run = drive(start(), {path: write_at_top}, moment)
    run.apply()
    assert "mine of today" in "".join(run.files.values())


def test_when_a_note_cannot_be_made_no_set_is_delivered(start):
    """The template is gone since: the coverage check stops the run before the upload, so every source stays."""
    with pytest.raises(AssertionError, match="instructions_diff"):
        drive(run := start(), {"T/gist.md": None}, "between")
    assert not [path for path in run.files if path.endswith("_instructions.json")] and set(SOURCES) <= set(run.files)


# ── Again ────────────────────────────────────────────────────────────────────


def test_applied_again_nothing_is_made_twice_and_what_was_refused_is_checked_anew(start):
    """F6-AC6; the PRD's edge case of an edit that is taken back."""
    run = drive(start(), {DAILY: swap(IS, f"Sleep:: {OTHER}"), DREAM: lambda text: f"{text}mine\n", f"{NOTES}Naps.md": "# mine\n"}, "after")
    first = {"set Sleep": LINE, "delete Day": NEEDS, "delete Dream": BODY, "file Naps": FAILED, "enter Naps": NEEDS, "delete Nap": NEEDS,
             "delete Nap.m4a": NEEDS}
    assert settled(run) == first
    before = run.files
    assert run.apply() == first and {p: t for p, t in run.files.items() if p != run.set_path} == {
        p: t for p, t in before.items() if p != run.set_path}
    run.edit(DAILY, swap(f"Sleep:: {OTHER}", IS))
    run.edit(f"{NOTES}Naps.md", None)
    assert run.apply() == {"delete Dream": BODY}
    assert run.files[MOC].count("- [[Naps]]") == run.files[MOC].count("## Short sleep") == 1
    assert DAYLOG not in run.files and NAP not in run.files and run.files[DREAM].endswith("mine\n")
