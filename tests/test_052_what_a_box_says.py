#!/usr/bin/env python3
# version: 0.1.0
"""test_052_what_a_box_says.py — a box of the suggestions document says the same to every reader of it (spec 052 T5.5).

A box decides by its whole label (`test_052_text_is_no_structure.py`). The user can write that label in another way, and triage and the
parser both read it. All data is invented; every file goes to tmp_path.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

import inbox_run_kit as k
from producer_sweep_kit import INBOX
from tagged_notes_kit import parser
from test_052_text_is_no_structure import bench, decided_page  # noqa: F401 — fixtures


def test_a_box_labelled_approved_or_accepted_is_the_same_box(decided_page):  # noqa: F811
    """A suggestion, a new MOC, a group and an entry for the day: the word the user writes there, or the skill for the format once showed."""
    read, top, below = decided_page
    page, words = "\n".join(below), {"Approve": "Approved", "Accept": "Accepted"}
    other = re.sub(r"(?<=\] )(Approve|Accept)\b", lambda found: words[found[1]], page)
    assert {kind for kind in words.values() if f"] {kind}" in other} == {"Approved", "Accepted"} and other.count("] Approved") >= 7
    assert read(top + other) == read(top + page)


FORCED = {"in the day": "  - [ ] Force Atomic Note (create/keep a standalone note for this item)",
          "below a weak suggestion": "- [ ] Force Atomic Note (create a standalone note for this item)"}


@pytest.mark.parametrize("label, asked", [
    ("Force Atomic Note", True), ("Force Atomic Note (create/keep a standalone note for this item)", True), ("Force Atomic Note ✅ 2026-12-30", True),
    ("Force Atomic Note (create a standalone note for this item) ✅ 2026-12-30", True), ("force atomic", True), ("**Force Atomic Note**", True),
    ("Force Atomic Note please", False), ("Force Atomic Note works again", False), ("Force Atomic Note [[Anna]]", False), ("Forced", False),
])
@pytest.mark.parametrize("place", FORCED)
def test_triage_and_the_parser_agree_on_force_atomic_note(bench, place, label, asked):  # noqa: F811
    """Asked for in triage only, Tomo made a second document and then dropped the note; in the parser only, the note was missing without a word."""
    run = k.InboxRun(bench, without=(k.SLEEP, k.NAP, k.DREAM, k.REST, k.CAPTURE), analysed={k.OLD: [k.note("Shoes", atomic_note_worthiness=0.3)]})
    run.triage()
    run.setup()
    run.suggest()
    line = FORCED[place]
    run.edit(k.DOC, lambda text: text.replace("- [ ] Approved", "- [x] Approved", 1).replace(f"{line}\n", f"{line[:line.index('[')]}[x] {label}\n", 1))
    plan = run.triage()
    [entry] = plan["approved_suggestions"]
    parsed = json.loads(run.call(parser, "--file", entry["cache_path"], "--suggestions-doc", "tomo-tmp/suggestions-doc.json"))
    source = {"in the day": k.DAYLOG, "below a weak suggestion": k.OLD}[place]
    assert [one["item_key"] for one in plan.get("force_atomic_items") or []] == ([source] if asked else [])
    assert [one["stem"] for one in parsed["pending_fan_resolutions"]] == ([source.removeprefix(INBOX)[:-3]] if asked else [])


@pytest.mark.parametrize("box, moc", [
    ("**[[Nights]]**", "Nights"), ("*[[Nights]]*", "Nights"), ("__[[Nights]]__", "Nights"), ("==[[Nights]]== ✅ 2026-12-30", "Nights"),
    ("**[[Maps/C# nights]]**", "Maps/C# nights"), ("**Ask** [[Anna]]", None), ("~~[[Nights]]~~", None),
])
def test_a_moc_in_emphasis_marks_is_the_moc(box, moc):
    """The user adds one by hand and makes it bold. One that is crossed out is not wanted."""
    section = parser.parse_section("S01", ["**Link to MOC:**", f"- [x] {box}", "**Decision (atomic note):**", "- [x] Approve"], mocs=["Maps/C# nights"])
    assert section["parent_mocs"] == ([moc] if moc else [])


SKILL = Path(__file__).resolve().parent.parent / "tomo/dot_claude/skills/suggestions-doc-format/SKILL.md"


def test_the_format_skill_shows_an_item_the_parser_reads():
    """It showed the box of the whole document in the item, and called both approval boxes case-sensitive and bound to the start of the line."""
    [item] = re.findall(r"^```\n(### S<NN> — .*?)^```$", SKILL.read_text(encoding="utf-8"), re.S | re.M)
    page = item.replace("<NN>", "01").replace("<title>", "Naps").replace("<stem>", "Nap").replace("- [ ] ", "  - [X] ")
    [(number, lines)] = parser.split_into_sections(page)
    read = parser.parse_section(number, lines)
    assert (number, read["source_path"], read["approved"], read["force_atomic"]) == ("S01", "Nap", True, True)
    assert "- [ ] Approved" not in item and "case-sensitive" not in SKILL.read_text(encoding="utf-8")
