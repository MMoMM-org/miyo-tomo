#!/usr/bin/env python3
# version: 0.3.0
"""test_052_end_to_end.py — one whole `/inbox` with a user who goes on writing, up to the set Hashi applied (052 T5.1).

PRD F4 to F6, SDD "Runtime View" and "which state counts for a source". `inbox_run_kit` runs the scripts of both passes on six inbox
notes: three go under a new heading of a MOC, one has a picture and a log entry, one is the transcript of a recording, one sets a
tracker of each syntax, one is only to be deleted; a seventh goes to a tag handler. `inbox_run_checks` says when the user edits and
what must hold after every run. Here: no edit, the text of a source, and the set applied again. In files of their own stand the
trackers (`test_052_end_to_end_trackers.py`), the places the set writes to (`…_places.py`), which note a change belongs to
(`…_bindings.py`), a Kado that refuses (`…_refused.py`), and relationship lines and review blocks (`…_lines.py`).

All data is invented; every file goes to tmp_path.
"""
from __future__ import annotations

import json

import pytest

import hashi_stand_in as hashi
from inbox_run_checks import BODY, FAILED, IS, LINE, MOMENTS, NEEDS, SOURCES, WHOLE, drive, nothing_is_printed, settled, swap
from inbox_run_kit import (
    ASSETS, CAPTURE, DAILY, DAYLOG, DREAM, HELD, MEMO, MOC, NAP, NOTES, OLD, OTHER, REST, SLEEP, WANTED, InboxRun, Stopped, once)
from producer_sweep_kit import Bench
from test_052_sets_by_hand import stable


@pytest.fixture
def start(tmp_path, monkeypatch, capsys):
    bench = Bench(tmp_path, monkeypatch, capsys)
    return lambda **kw: InboxRun(bench, **kw)


# ── Nobody edits ─────────────────────────────────────────────────────────────


@pytest.mark.parametrize("relink", [False, True], ids=["links stay", "Obsidian rewrites links"])
def test_without_an_edit_everything_is_applied(start, relink):
    """PRD "0 needless refusals"; the picture is filed under another name, and its note is deleted all the same (F5-AC6)."""
    run = drive(start(), {}, "after")
    assert set(run.named) == WHOLE and run.relay == []
    if relink:
        doc = run.doc
        next(a for a in doc["actions"] if a["action"] == "move_asset")["destination"] = f"{ASSETS}bed 2.png"
        run.vault.files[run.set_path] = json.dumps(doc)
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


def test_decided_in_hashis_editor_the_set_is_the_same(start):
    """Pass 2 then builds everything from the JSON file: the values that were shown (ADR-5), the run of the record, each note's path."""
    in_the_document, in_hashi = (drive(start(), {}, "after", in_hashi=editor) for editor in (False, True))
    assert "edited wire is authoritative" in in_hashi.printed
    assert json.loads(stable(json.dumps(in_hashi.named))) == json.loads(stable(json.dumps(in_the_document.named)))
    assert in_hashi.relay == [] and settled(in_hashi) == {}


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
    run = drive(start(), {}, "after", refused={"setup": {"read_note": (DREAM, NAP)}, "synthesize": {"read_note": (REST, NAP, OLD)}})
    assert WHOLE - set(run.named) == {"delete Dream", "delete Rest", "delete Nap", "delete Nap.m4a", "delete Old"}
    told = dict(line.removeprefix("- ⚠️ **Not deleted:** ").split(" — ", 1) for line in run.relay)
    unread = "Tomo could not read it while writing the instructions, so"
    assert {name: reason.split(". ")[0] for name, reason in told.items()} == {
        "[[Dream]]": "Tomo could not reliably read it before the analysis",
        **dict.fromkeys(("[[Rest]]", "[[Nap]]"), f"{unread} the new note may lack its text"),
        "[[Old]]": f"{unread} it cannot tell whether you added text to it",
        "[[Nap.m4a]]": "it stays together with its transcript, which is not deleted"}
    assert settled(run) == {} and {DREAM, REST, NAP, MEMO, OLD} <= set(run.files) and SLEEP not in run.files


def test_a_source_read_only_in_pass_2_goes_when_that_text_is_filed_whole(start):
    """ADR-8, SDD "No usable entry, body filed whole": the null entry of Pass 1 does not count against it."""
    run = drive(start(), {}, "after", refused={"setup": {"read_note": REST}})
    assert '"body_sha256": null' in run.read("state/source-baselines.json")
    assert set(run.named) == WHOLE and run.relay == []
    assert run.named["delete Rest"][BODY] == hashi.seen(run.built[REST], {"action": "delete_source", "source_path": REST})[2]
    assert settled(run) == {} and REST not in run.files


@pytest.mark.parametrize("what", ["a note is unreadable", "the record is damaged", "the record cannot be saved"])
def test_no_warning_says_that_a_note_stays_which_is_deleted(start, what):
    """`Rest` is filed whole and goes (ADR-8), so before the analysis nobody can promise that it stays. A damaged record says so of
    the notes of earlier runs, for which ADR-8 holds just the same."""
    run, record = start(), "state/source-baselines.json"
    if what == "the record is damaged":
        run.write(record, "{")
    elif what == "the record cannot be saved":
        (run.root / record).mkdir(parents=True)
    drive(run, {}, "after", refused={"setup": {"read_note": REST}} if what == "a note is unreadable" else None)
    warned = [line for line in run.read("tomo-tmp/setup-warnings.txt").split("\n") if "has no description" not in line and line]
    assert warned and "delete Rest" in run.named
    assert not [line for line in warned if "will not delete" in line], warned


# ── Text where the properties stand ──────────────────────────────────────────

TEXT_AT_TOP = "the text between the two --- lines at its top counts as properties, which are not filed, so it would be lost"


def write_at_top(text: str) -> str:
    return f"---\nmine of today\n---\n{hashi.properties(text)[1]}"


@pytest.mark.parametrize("moment", ["during", "between"])
@pytest.mark.parametrize("path", EXTENDED, ids=EXTENDED.values())
def test_text_in_the_place_of_the_properties_keeps_its_source(start, path, moment):
    """The row "Text instead of properties": that text is neither filed nor part of the hash. Pass 2 looks at every source it is
    about to delete, also at those of which it makes no note."""
    run = drive(start(), {path: write_at_top}, moment)
    kept = [EXTENDED[path], *(["delete Nap.m4a"] if path == NAP else [])]
    assert WHOLE - set(run.named) == set(kept)
    assert run.relay[0].startswith(f"- ⚠️ **Not deleted:** [[{EXTENDED[path][7:]}]] — {TEXT_AT_TOP}") and len(run.relay) == len(kept)
    assert settled(run) == {} and "mine of today" in run.files[path]


@pytest.mark.parametrize("path", EXTENDED, ids=EXTENDED.values())
def test_known_gap_text_in_the_place_of_the_properties_goes_when_it_came_after_the_set(start, path):
    """SDD "Known Technical Issues", accepted: Hashi compares a fingerprint, and the one both repos share leaves that place out. So
    it holds for every source, whatever Pass 2 read. When the fingerprint covers that place, this test changes."""
    run = drive(start(), {path: write_at_top}, "after")
    assert set(run.named) == WHOLE and run.relay == []
    assert run.apply() == {} and path not in run.files
    assert "mine of today" not in "".join(run.files.values()), "the text is lost"


def test_when_a_note_cannot_be_made_no_set_is_delivered(start):
    """The template is gone since: the coverage check stops the run before the upload, so every source stays."""
    with pytest.raises(Stopped, match="instructions_diff"):
        drive(run := start(), {"T/gist.md": None}, "between")
    assert not [path for path in run.files if path.endswith("_instructions.json")] and set(SOURCES) <= set(run.files)
    nothing_is_printed(run)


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


# ── The kit ──────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("failed", [None, "/"], ids=["a note that was not rendered", "an inbox that was not read"])
def test_the_kit_keeps_no_answer_of_a_script_that_failed(tmp_path, failed):
    """Every later run in the same process would have it."""
    answers, file = iter([failed, "an answer"]), tmp_path / "read.md"
    file.write_text(f"what the script reads, {failed}", encoding="utf-8")
    asked = once(lambda _path: next(answers))
    assert [asked(file) for _ in range(3)] == [failed, "an answer", "an answer"]
