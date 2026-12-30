#!/usr/bin/env python3
# version: 0.1.0
"""test_052_end_to_end.py — one whole `/inbox` with a user who goes on writing, up to the set Hashi applied (052 T5.1).

PRD F1 to F6, SDD "Runtime View" and its traced examples. `inbox_run_kit` runs the scripts of both passes on six inbox notes:
three go under a new heading of a MOC, one has a picture and a log entry, one is the transcript of a recording, one sets a tracker of each syntax, one is only to be
deleted; a seventh goes to a tag handler. The user edits at one of three moments: `during` the analysis (the texts are recorded,
the document is not written), `between` the passes, `after` the set was built. `hashi_stand_in` then applies the set.

Every scenario names what the set lacks compared with a run without an edit, what Tomo tells the user, and what Hashi does not
apply; everything else must be applied. `settled` checks what holds for all of them:

- no line the user has written is gone, except a value the suggestions document showed and the user approved to replace;
- a source is deleted only when it is as the analysts read it, or a filed note holds all of its text;
- followed by hand, the readable file leaves the same notes (`by_hand_kit`);
- no note text and no value in what the scripts print, in the lines for the user, in `state/` and in Hashi's log.

All data is invented; every file goes to tmp_path.
"""
from __future__ import annotations

import re

import pytest

import hashi_stand_in as hashi
from by_hand_kit import User
from inbox_run_kit import (
    ASSETS, CAPTURE, DAILY, DAYLOG, DOC, DREAM, LOG, MEMO, MOC, NAP, NOTES, OLD, PICTURE, REST, SLEEP, VAULT, InboxRun, of_day, tracker)
from producer_sweep_kit import Bench
from test_052_sets_by_hand import as_compared

SOURCES = (SLEEP, NAP, DREAM, REST, DAYLOG, CAPTURE, OLD)
WHOLE = {"file Bad night", "file Naps", "file Stairs", "file Resting", "file bed.png", "enter Bad night", "enter Naps", "enter Stairs",
         "enter Resting", "set Sleep", "set Calm", "set Walk", "log the entry", "log Bad night", "insert into Log", "delete Sleep",
         "delete Nap", "delete Nap.m4a", "delete Dream", "delete Rest", "delete Day", "delete Capture", "delete Old"}
MOMENTS = ("during", "between", "after")
BODY, LINE, NEEDS = "expected_body_sha256", "expected_value", "skipped-dependency"


@pytest.fixture
def start(tmp_path, monkeypatch, capsys):
    return lambda **kw: InboxRun(Bench(tmp_path, monkeypatch, capsys), **kw)


def drive(run: InboxRun, edits: dict, moment: str, *, trackers=("Sleep", "Calm", "Walk")) -> InboxRun:
    """The run up to the set that stands in the inbox, with the user's edits at their moment."""
    def user(now: str) -> None:
        for path, change in edits.items() if now == moment else ():
            run.edit(path, change)
    run.triage()
    run.setup()
    run.recorded = run.files
    user("during")
    run.suggest()
    run.approve(trackers=trackers)
    user("between")
    run.synthesize()
    run.built = run.files
    user("after")
    return run


def settled(run: InboxRun, *, relink: bool = False) -> dict[str, str]:
    """Hashi applies the set. Returns what it did not simply apply, after the checks that hold for every scenario."""
    before, actions, md, relay = run.files, run.doc["actions"], run.readable, run.relay
    left = run.apply(relink=relink)
    _nothing_is_lost(run, before, relink)
    if not relink:
        _by_hand(run, before, actions, md)
    assert {line for line in md.split("\n") if "**Not deleted:**" in line} == {line for line in relay if "**Not deleted:**" in line}
    assert [source["path"] for source in run.doc["tomo"]["sources"]] == [DOC], "Hashi's clean-up takes every note that is named here"
    _nothing_is_told(run, relay)
    return left


def _nothing_is_lost(run: InboxRun, before: dict, relink: bool) -> None:
    filed = ["\n".join(hashi.body(text)) for path, text in run.files.items() if path not in before]
    for path in (p for p in SOURCES if p in before and p not in run.files):
        text = "\n".join(hashi.body(before[path]))
        assert text == "\n".join(hashi.body(run.recorded[path])) or any(f"\n{text}\n" in f"\n{note}\n" for note in filed), path
    moved = {a["source"] for a in run.doc["actions"] if "destination" in a and a.get("applied")}
    shown = {f"{field}:: {value}" for field, value in re.findall(r"^- \*\*(\w+)\*\* → .* \(currently `(.*)`\)$", before[DOC], re.M)}
    for path in (p for p in before.keys() - moved - {*SOURCES, MEMO} if p != run.set_path and not (relink and _of_tomo(p))):
        gone = set(before[path].split("\n")) - set(run.files[path].split("\n"))
        assert all(line.removeprefix("> ") in shown or line == "- [ ] Walk" or line.rstrip().endswith("::") for line in gone), (path, gone)


def _of_tomo(path: str) -> bool:
    """A template, or a document of Tomo's that is no note of the user."""
    return path.startswith("T/") or re.search(r"_(suggestions|instructions)\.\w+$", path) is not None


def _by_hand(run: InboxRun, before: dict, actions: list[dict], md: str) -> None:
    """The user knows a source as Tomo read it: in Pass 1, or in Pass 2 when the new note holds that text. Blanks and line ends
    are nothing the user wrote. The lines that only tell what is not in the file ask for nothing."""
    expected = {a["source_path"]: a[BODY] for a in actions if BODY in a}
    read = {path: next((texts[path] for texts in (before, run.recorded, run.built)
                        if path in texts and hashi.seen(texts[path], {"action": "delete_source", "source_path": path})[2] == wanted), None)
            for path, wanted in expected.items()}
    assert None not in read.values(), "a deletion rests on a text that Tomo never read"
    user = User(before, {**before, **read}).follow(re.sub(r"^- ⚠️ .*\n", "", md, flags=re.M))
    by_hand, by_hashi = (as_compared(actions, {p: t for p, t in files.items() if not _of_tomo(p)}) for files in (user.files(), run.files))
    assert by_hand == by_hashi
    assert sorted(user.ticked) == sorted(i for i, kind in run.done.outcomes.items() if kind in (hashi.APPLIED, hashi.DONE))


def _nothing_is_told(run: InboxRun, relay: list[str]) -> None:
    state = "".join(path.read_text(encoding="utf-8") for path in (run.root / "state").glob("*"))
    assert "body_sha256" in state
    for where, text in {"printed": run.printed, "relay": "".join(relay), "state": state, "log": "".join(run.done.log),
                        "report": str(run.doc["tomo"])}.items():
        assert not re.search(r"private|mine|:: ", text), where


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
    assert "Sleep:: 6\n" in daily and "> Calm:: private-very\n" in daily and "- [x] Walk\n" in daily


def test_each_change_names_what_it_needs_and_what_was_read(start):
    """SDD "Application Data Models", F5-AC2, F5-AC3."""
    run = drive(start(), {}, "after")
    named, ids = run.named, {action["id"]: name for name, action in run.named.items()}
    needs = {name: sorted(ids[i] for i in a["depends_on"]) for name, a in named.items() if a.get("depends_on")}
    assert needs == {
        "enter Bad night": ["file Bad night"], "enter Naps": ["file Naps"], "enter Stairs": ["file Stairs"], "enter Resting": ["file Resting"],
        "delete Sleep": ["file Bad night", "file bed.png", "log Bad night"], "delete Nap": ["file Naps"], "delete Nap.m4a": ["delete Nap", "file Naps"], "delete Dream": ["file Stairs"],
        "delete Rest": ["file Resting"], "delete Day": ["log the entry", "set Calm", "set Sleep", "set Walk"],
        "delete Capture": ["insert into Log"]}
    assert [named[f"set {field}"].get("expected_value") for field in ("Sleep", "Calm", "Walk")] == ["7", "private-calm", None]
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


def test_when_a_note_cannot_be_made_no_set_is_delivered(start):
    """The template is gone since: the coverage check stops the run before the upload, so every source stays."""
    with pytest.raises(AssertionError, match="instructions_diff"):
        drive(run := start(), {"T/gist.md": None}, "between")
    assert not [path for path in run.files if path.endswith("_instructions.json")] and set(SOURCES) <= set(run.files)


# ── A tracker ────────────────────────────────────────────────────────────────


def swap(old: str, new: str):
    def change(text: str) -> str:
        assert text.count(old) == 1, old
        return text.replace(old, new)
    return change


TRACKERS = {  # field, what the user writes: value shown and expected when written during the analysis; what Hashi says when later
    "another number": ("Sleep", swap("Sleep:: 7", "Sleep:: 8"), "8", LINE),
    "a zero": ("Sleep", swap("Sleep:: 7", "Sleep:: 0"), "0", LINE),
    "nothing": ("Sleep", swap("Sleep:: 7", "Sleep::"), "", LINE),
    "the proposed number": ("Sleep", swap("Sleep:: 7", "Sleep:: 6"), None, "skipped-already"),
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
    assert "Sleep:: 7\n" in run.files[DAILY]


def test_two_values_for_one_tracker_are_both_left_out_and_both_sources_kept(start):
    """F2-AC8."""
    run = start()
    run.analysed = {**run.analysed, NAP: [*run.analysed[NAP], of_day(tracker("Sleep", 5, "inline_field"))]}
    run.triage()
    run.setup()
    run.recorded = run.files
    run.suggest()
    run.approve()
    run.tick(("→ `5`", "Accept"))
    run.synthesize()
    run.built = run.files
    assert WHOLE - set(run.named) == {"set Sleep", "delete Day", "delete Nap", "delete Nap.m4a"}
    assert [line.split(" — ")[0] for line in run.relay] == [
        "- ⚠️ **Not deleted:** [[Day]]", "- ⚠️ **Not deleted:** [[Nap]]", "- ⚠️ **Not deleted:** [[Nap.m4a]]",
        *(f"- ⚠️ **Not changed:** `Sleep` in [[2026-12-27]] (from [[{stem}]])" for stem in ("Day", "Nap"))]
    assert settled(run) == {} and "Sleep:: 7\n" in run.files[DAILY]


@pytest.mark.parametrize("now, left", [("Sleep::", {}), ("Sleep:: ", {}), ("Sleep:: 0", {"set Sleep": LINE, "delete Day": NEEDS}),
                                       ("Sleep:: false", {"set Sleep": LINE, "delete Day": NEEDS})])
@pytest.mark.parametrize("was", ["no note", "no value"])
def test_a_tracker_that_had_no_value(start, was, now, left):
    """F2-AC7: the user begins the daily note between the passes."""
    day = VAULT[DAILY].replace("Sleep:: 7", now).replace("private-calm", "")
    run = start(**({"without": (DAILY,)} if was == "no note" else {"files": {DAILY: day.replace(now, "Sleep:: ")}}))
    drive(run, {DAILY: day} if run.files.get(DAILY) != day else {}, "between")
    assert {run.named[f"set {field}"][LINE] for field in ("Sleep", "Calm")} == {""}
    assert settled(run) == left


# ── The places a set writes to ───────────────────────────────────────────────

FOOTER, HEADING = "> [!compass] Way", "## Captures"
ENTRIES = {"enter Stairs", "enter Naps", "enter Resting"}
DAY = {"set Sleep", "set Calm", "set Walk", "log the entry", "log Bad night"}
NAP_LINE = "- ⚠️ **Not filed:** [[Naps]] — there is already a note at its place. Its entry in [[Nights]] is left out too"
PICTURE_LINE = "- ⚠️ **Not filed:** [[Bad night]] — a file it embeds could not be filed. Its entry in [[Nights]] is left out too"
NO_DAY = "there is no daily note for this day"
FAILED = "failed"
NAP_LEFT = {"file Naps", "enter Naps", "delete Nap", "delete Nap.m4a"}

# name: the edit; per moment what the set lacks, beginnings of the lines the user gets, and what Hashi does not apply.
PLACES = {
    "text in the MOC": ({MOC: swap("# Nights\n", "# Nights\n\nmine\n")}, {m: (set(), [], {}) for m in MOMENTS}),
    "text in every daily section": ({DAILY: swap("- start\n", "- start\n- mine\n")}, {m: (set(), [], {}) for m in MOMENTS}),
    "text where the group goes": ({LOG: swap("- earlier\n", "- earlier\n- mine\n")}, {m: (set(), [], {}) for m in MOMENTS}),
    "the new heading, with an entry": ({MOC: swap(FOOTER, f"### short sleep\n\n- mine\n\n{FOOTER}")}, {m: (set(), [], {}) for m in MOMENTS}),
    "the place of the new heading": ({MOC: swap(FOOTER, "> [!compass] Mine")}, {
        "during": (set(), [], {}), "between": (set(), [], {}), "after": (set(), [], dict.fromkeys(ENTRIES, FAILED))}),
    "the MOC is gone": ({MOC: None}, {
        **{m: (ENTRIES | {"enter Bad night"}, [f"- ⚠️ **Not changed:** the entry for [[{title}]] in [[Nights]] — there is no note of that name"
                                               for title in ("Stairs", "Naps", "Resting", "Bad night")], {}) for m in ("during", "between")},
        "after": (set(), [], dict.fromkeys(ENTRIES | {"enter Bad night"}, FAILED))}),
    "a note at the place of a new one": ({f"{NOTES}Naps.md": "# mine\n"}, {
        "between": (NAP_LEFT, ["- ⚠️ **Not deleted:** [[Nap]] — ", "- ⚠️ **Not deleted:** [[Nap.m4a]] — ", NAP_LINE], {}),
        "after": (set(), [], {"file Naps": FAILED, "enter Naps": NEEDS, "delete Nap": NEEDS, "delete Nap.m4a": NEEDS})}),
    "notes at the places of all three": ({f"{NOTES}{name}.md": f"# mine {name}\n" for name in ("Stairs", "Naps", "Resting")}, {
        "after": (set(), [], {**{f"file {name}": FAILED for name in ("Stairs", "Naps", "Resting")}, **dict.fromkeys(ENTRIES, NEEDS),
                              "delete Dream": NEEDS, "delete Nap": NEEDS, "delete Nap.m4a": NEEDS, "delete Rest": NEEDS})}),
    "a file at the place of the picture": ({f"{ASSETS}bed.png": "mine"}, {
        "between": ({"file bed.png", "file Bad night", "enter Bad night", "delete Sleep"}, ["- ⚠️ **Not deleted:** [[Sleep]] — ", PICTURE_LINE], {}),
        "after": (set(), [], {"file bed.png": FAILED, "delete Sleep": NEEDS})}),
    "the picture is gone": ({PICTURE: None}, {m: (set(), [], {"file bed.png": FAILED, "delete Sleep": NEEDS}) for m in MOMENTS}),
    "the heading of the group": ({LOG: swap(HEADING, "## Mine")}, {
        "during": ({"insert into Log", "delete Capture"}, [], {}),
        **{m: (set(), [], {"insert into Log": FAILED, "delete Capture": NEEDS}) for m in ("between", "after")}}),
    "the daily note is gone": ({DAILY: None}, {
        "between": (DAY | {"delete Day", "delete Sleep"}, [
            "- ⚠️ **Not deleted:** [[Day]] — ", "- ⚠️ **Not deleted:** [[Sleep]] — ",
            *(f"- ⚠️ **Not changed:** {what} [[2026-12-27]] — {NO_DAY}" for what in (
                "`Sleep` in", "`Calm` in", "`Walk` in", "the log entry in", "the link to [[Bad night]] in the log of"))], {}),
        "after": (set(), [], {**dict.fromkeys(DAY, FAILED), "delete Day": NEEDS, "delete Sleep": NEEDS})}),
    "a source is gone": ({REST: None}, {
        "between": ({"file Resting", "enter Resting", "delete Rest"}, ["- ⚠️ **Not filed:** [[Rest]] — there is no note at its place"], {}),
        "after": (set(), [], {"delete Rest": "skipped-already"})}),
}


@pytest.mark.parametrize("name, moment", [(name, moment) for name, (_edits, at) in PLACES.items() for moment in at])
def test_an_edit_at_a_place_costs_only_what_is_written_there(start, name, moment):
    """F5-AC1 to F5-AC5."""
    edits, at = PLACES[name]
    lacks, lines, left = at[moment]
    run = drive(start(), edits, moment)
    assert WHOLE - set(run.named) == lacks and set(run.named) <= WHOLE
    assert len(run.relay) == len(lines) and all(told.startswith(line) for told, line in zip(run.relay, lines)), run.relay
    assert settled(run) == left
    assert run.files.get(MOC, "").lower().count("# short sleep") == (0 if MOC not in run.files or left.keys() >= ENTRIES else 1)


def test_during_the_analysis_a_note_whose_name_is_taken_gets_another(start):
    run = drive(start(), {f"{NOTES}Naps.md": "# mine\n", f"{ASSETS}bed.png": "mine"}, "during")
    assert WHOLE - set(run.named) == {"file Naps", "enter Naps"}
    assert set(run.named) - WHOLE == {"file Naps (2)", "enter Naps (2)"}
    assert settled(run) == {} and run.files[f"{NOTES}Naps.md"] == "# mine\n" and run.files[f"{ASSETS}bed.png"] == "mine"


# ── Again ────────────────────────────────────────────────────────────────────


def test_applied_again_nothing_is_made_twice_and_what_was_refused_is_checked_anew(start):
    """F6-AC6; the PRD's edge case of an edit that is taken back."""
    run = drive(start(), {DAILY: swap("Sleep:: 7", "Sleep:: 8"), DREAM: lambda text: f"{text}mine\n", f"{NOTES}Naps.md": "# mine\n"}, "after")
    first = {"set Sleep": LINE, "delete Day": NEEDS, "delete Dream": BODY, "file Naps": FAILED, "enter Naps": NEEDS, "delete Nap": NEEDS,
             "delete Nap.m4a": NEEDS}
    assert settled(run) == first
    before = run.files
    assert run.apply() == first and {p: t for p, t in run.files.items() if p != run.set_path} == {
        p: t for p, t in before.items() if p != run.set_path}
    run.edit(DAILY, swap("Sleep:: 8", "Sleep:: 7"))
    run.edit(f"{NOTES}Naps.md", None)
    assert run.apply() == {"delete Dream": BODY}
    assert run.files[MOC].count("- [[Naps]]") == run.files[MOC].count("## Short sleep") == 1
    assert DAYLOG not in run.files and NAP not in run.files and run.files[DREAM].endswith("mine\n")
