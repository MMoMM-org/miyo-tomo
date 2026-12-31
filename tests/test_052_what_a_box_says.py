#!/usr/bin/env python3
# version: 0.2.1
"""test_052_what_a_box_says.py — a box of the suggestions document says the same to every reader of it (spec 052 T5.5).

A box decides by its label. The user can write it in another way or go on behind it, or write a task of their own, and triage and the parser
both read it. In doubt no note and no approval of theirs is lost. All data is invented; every file goes to tmp_path.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

import inbox_run_kit as k
from producer_sweep_kit import INBOX
from tagged_notes_kit import LOG, ONE, WALK, A, Inbox, parser, triage
from test_052_text_is_no_structure import bench, decided_page  # noqa: F401 — fixtures

from lib.suggestion_md import decided  # noqa: E402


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
    ("Force Atomic Note please", True), ("Force Atomic Note, as it is long", True), ("Force Atomic Note [[Anna]]", True),
    ("Forced", False), ("[[Force Atomic Note]]", False),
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


# ── The label alone, and with words behind it ────────────────────────────────

ALONE = {
    "approve": ["Approve", "approve", "Approve ✅ 2026-12-30", "Approve (create this MOC with the Name above) ✅ 2026-12-30", "Approve — yes", "Accept",
                "Accept (add link from daily log)", "Approved", "accepted", "Approved ✅ 2026-12-30", "**Approve**", "==Accepted== (yes)"],
    "keep source": ["Keep source files", "Keep source", "Keep  source\tfiles", "Keep source files (leave the captured inbox notes in place)"],
    "delete source": ["Delete source", "Delete source files", "Delete", "delete source ✅ 2026-12-30", "**Delete source**"],
    "force atomic": ["Force Atomic Note", "Force Atomic Note (create a standalone note for this item)", "force atomic"],
}


@pytest.mark.parametrize("decision, label", [(decision, label) for decision, labels in ALONE.items() for label in labels])
def test_a_box_decides_by_its_whole_label(decision, label):
    """The Tasks plugin puts `✅` and a day behind the label of a box the user ticks."""
    assert decided([f"- [x] {label}"]) == decided((), above=[f"- [x] {label}"]) == {decision: True}
    assert decided([f"  - [ ] {label}"]) == {decision: False}


OF_THE_USER = ["Approved the budget", "Approve the budget", "*Approve* the budget", "Approved [[Naps]]", "Approve files", "Accepted offers", "Accept 3 offers"]
NOTHING = ["I approve", "Approves", "Acceptance test", "~~Approve~~", "Keep", "Keep going", "[[Keep source files]]", "Delete old photos", "Delete [[Day]]", "Deleted",
           "Delete source after the talk", "Delete source (after the talk)", "Delete source files, please", "Delete source?! Ask Anna", "Delete source → [[Day]]",
           "[[Force Atomic Note]]", "Skip (keep in inbox)", "Buy milk", ""]


@pytest.mark.parametrize("label", OF_THE_USER + NOTHING)
def test_a_task_of_the_user_decides_nothing_beside_the_box_of_the_document(label):
    own = ["- [ ] Approve", "- [ ] Keep source files"]
    for lines in ([f"- [x] {label}", *own], [*own, f"- [x] {label}"]):
        assert decided(lines) == {"approve": False, "keep source": False}
    assert decided(own, above=[f"- [x] {label}"]) == {"approve": False, "keep source": False} and decided((), above=[f"- [x] {label}"]) == {}
    assert decided(["- [x] Approve", f"- [ ] {label}"]) == {"approve": True}


@pytest.mark.parametrize("label", OF_THE_USER)
def test_the_box_of_the_document_still_decides_when_the_user_wrote_behind_its_label(label):
    """`Approve but check the title` was read as a note: nothing was filed, and the set said that the user had skipped it."""
    assert decided([f"- [x] {label}"]) == {"approve": True} and decided([f"- [ ] {label}"]) == {"approve": False}
    assert decided([f"- [ ] {label}", "- [x] Approve the budget"]) == {"approve": False}, "the first one is the box"


@pytest.mark.parametrize("label", NOTHING)
def test_no_other_text_is_an_answer(label):
    assert decided([f"- [x] {label}"]) == decided([f"- [ ] {label}"]) == {}


def test_a_mark_that_is_no_x_approves_and_deletes_nothing():
    assert decided(["- [/] Approve", "- [-] Delete source"]) == {"approve": False, "delete source": False}


def test_a_tick_above_the_first_source_names_no_note(capsys):
    assert triage._extract_fan_items("- [x] Force Atomic Note\n", "doc.md", {}) == [] and capsys.readouterr().err == ""


def test_a_suggestion_without_a_decision_offers_no_approval():
    """The block of a weak one has the box Force Atomic Note only. A task of the user's in it would file the note."""
    weak = ["**Source:** [[Nap]]", "- [x] Approve the budget", "- [ ] Force Atomic Note (create a standalone note for this item)"]
    assert parser.parse_section("S01", weak)["approved"] is False
    assert parser.parse_section("S01", [*weak, "**Decision (atomic note):**", "- [x] Approve but shorter"])["approved"] is True


@pytest.mark.parametrize("decision, label", [
    ("keep source", "Keep source files for now"), ("keep source", "Keep source until Friday"), ("keep source", "Keep source files, please"),
    ("keep source", "Keep sources"), ("keep source", "**Keep source files** for now"), ("keep source", "~~Keep source files~~"),
    ("keep source", "Keep source [[Anna]]"), ("keep source", "[[Anna]]: keep source files"), ("keep source", "Please keep source files"),
    ("force atomic", "Force Atomic Note please"), ("force atomic", "Force Atomic Note [[Anna]]"), ("force atomic", "~~Force Atomic Note~~"),
])
def test_a_ticked_box_that_saves_a_note_counts_with_any_words(decision, label):
    """Without it the source was deleted without a word. Obsidian shows a box with any mark as ticked."""
    alone = {"keep source": "Keep source files", "force atomic": "Force Atomic Note"}[decision]
    for mark in "xX/-":
        assert decided([f"- [{mark}] {label}"]) == decided([f"- [ ] {alone}"], above=[f"- [{mark}] {label}"]) == {decision: True}
        assert decided([f"- [{mark}] {label}", f"- [ ] {alone}"]) == decided([f"- [ ] {alone}", f"- [{mark}] {label}"]) == {decision: True}
    assert not decided([f"- [ ] {label}"]).get(decision) and decided([f"- [x] {alone}", f"- [ ] {label}"]) == {decision: True}


def test_one_box_can_say_two_things():
    assert decided(["- [x] Approve, but keep source files"]) == {"approve": True, "keep source": True}
    assert decided(["- [x] Accept, and force atomic note"]) == {"approve": True, "force atomic": True}
    assert decided(["- [ ] Approve, but keep source files"]) == {"approve": False, "keep source": False}


@pytest.mark.parametrize("saving", [" ", "x"], ids=["nothing kept", "all kept"])
@pytest.mark.parametrize("words", [" for now", " [[Anna]]", ", but ask Anna first"])
def test_words_behind_the_labels_change_no_decision(decided_page, words, saving):  # noqa: F811
    """In a whole document: suggestions, new MOCs, a group and the entries of a day."""
    read, top, below = decided_page
    page = re.sub(r"\[ \] (?=Keep source|Force Atomic)", f"[{saving}] ", "\n".join(below))
    label = re.compile(r"(?<=\] )(Approve|Accept|Keep source files|Force Atomic Note)\b")
    assert set(label.findall(page)) == {"Approve", "Accept", "Keep source files", "Force Atomic Note"}
    assert read(top + label.sub(lambda found: found[0] + words, page)) == read(top + page)


# ── What happens to the notes then ───────────────────────────────────────────

def outcome(bench, analysed: dict, change, *without: str) -> list[str]:  # noqa: F811
    """What the set does after the user has approved the document and made ``change`` to it."""
    run = k.InboxRun(bench, analysed=analysed, without=(k.SLEEP, k.DREAM, k.REST, k.OLD, k.CAPTURE, *without))
    run.triage()
    run.setup()
    run.suggest()
    run.edit(k.DOC, lambda text: change(text.replace("- [ ] Approved", "- [x] Approved", 1)))
    run.synthesize()
    return [k.called(one) for one in run.doc["actions"] if one["action"] != "link_to_moc"]


APPROVE, KEEP, HEAD = "- [x] Approve\n", "- [ ] Keep source files\n", "**Decision (atomic note):**\n"
FILED, KEPT, DELETED, SKIPPED = ["file Naps", "delete Nap"], ["file Naps"], ["delete Nap"], ["skip"]


@pytest.mark.parametrize("own, change, done", [
    (KEEP, "- [x] Keep source files for now\n", KEPT), (KEEP, "- [x] Keep source files until Friday\n", KEPT), (KEEP, "- [x] Keep source files, please\n", KEPT),
    (KEEP, f"{KEEP}- [x] Keep source until Friday\n", KEPT), (KEEP, "- [/] Keep source files\n", KEPT), (HEAD, f"- [x] Keep source files, please\n{HEAD}", KEPT),
    (KEEP, "- [x] Keep source files\n- [ ] Keep source files of Anna\n", KEPT), (KEEP, "- [ ] Keep source files or not\n", FILED),
    (APPROVE, "- [x] Approve but check the title\n", FILED), (APPROVE, "- [x] Approve but keep source files\n", KEPT),
    (APPROVE, "- [ ] Approve not yet\n- [x] Approve the budget\n", SKIPPED), (HEAD, f"- [x] Approve the budget\n{HEAD}", FILED),
    (APPROVE, "- [ ] Approve\n- [x] Delete source\n", DELETED), (APPROVE, "- [ ] Approve\n- [x] Delete source after the talk\n", SKIPPED),
    (APPROVE, "- [ ] Approve\n- [x] Delete source (after the talk)\n", SKIPPED),
    (KEEP, "- [x] Keep source files, please\n- [x] Approve\n- [ ] Approve\n- [x] Delete source\n", SKIPPED),
])
def test_what_happens_to_a_note_when_the_user_writes_behind_a_label(bench, own, change, done):  # noqa: F811
    """`Keep source files for now` had the source deleted without a word."""
    def edit(text: str) -> str:
        assert text.count(own) == 1
        return text.replace(own, change)
    assert outcome(bench, {k.NAP: [k.note("Naps")]}, edit, k.DAYLOG, k.MEMO) == done


@pytest.mark.parametrize("change, done", [
    ("  - [x] Accept but shorter\n", ["log the entry", "log the entry", "delete Day"]), ("  - [ ] Accept not yet\n- [x] Accepted offers\n", ["log the entry", "delete Day"]),
])
def test_an_accepted_entry_is_written_with_words_behind_accept(bench, change, done):  # noqa: F811
    """It was not, and the other entry had the note deleted. What the user had accepted was in no note then."""
    entry = {"kind": "log_entry", "position": "after_last_line", "time": None}

    def edit(text: str) -> str:
        first, second = text.split("— Second words\n")
        return first.replace("  - [ ] Accept\n", "  - [x] Accept\n") + "— Second words\n" + second.replace("  - [ ] Accept\n", change, 1)
    assert outcome(bench, {k.DAYLOG: [k.of_day({**entry, "content": "First words"}, {**entry, "content": "Second words"})]}, edit, k.NAP, k.MEMO) == done


def answer(run: k.InboxRun, answers: dict[str, str], hashi: bool) -> None:
    """The user's decision for each suggestion by its title, in the document or in Hashi's editor. The link for the day is accepted."""
    wire = json.loads(run.vault.text(k.WIRE))
    for one in wire["suggestions"]:
        said = answers[one["title"]]
        one.update(decision="approve" if said == "approve" else "skip", keep_source=said == "keep", delete_source=said == "delete")
    [link] = wire["daily_updates"][0]["log_links"]
    link["accepted"] = True

    def decide(text: str) -> str:
        head, *sections = re.split(r"(?m)^(?=### S\d+ — )", text.replace("- [ ] Approved", "- [x] Approved", 1).replace("  - [ ] Accept\n", "  - [x] Accept\n", 1))
        for at, section in enumerate(sections):
            said = answers[re.match(r"### S\d+ — (.*)", section)[1]]
            section = section if said == "approve" else section.replace("- [x] Approve\n", "- [ ] Approve\n" + "- [x] Delete source\n" * (said == "delete"))
            sections[at] = section.replace("- [ ] Keep source files\n", "- [x] Keep source files\n") if said == "keep" else section
        return head + "".join(sections)
    if hashi:
        run.edit(k.WIRE, json.dumps(wire))
        run.edit(k.DOC, lambda text: text[:text.index("\n---\n", 4)] + "\n---\n\n- [x] Approved\n")
    else:
        run.edit(k.DOC, decide)


@pytest.mark.parametrize("hashi", [False, True], ids=["in the document", "in Hashi"])
@pytest.mark.parametrize("naps, sofas, done", [
    ("skip", "keep", ["log Naps"]), ("approve", "keep", ["file Naps", "log Naps"]), ("delete", "keep", ["log Naps"]),
    ("approve", "skip", ["file Naps", "log Naps", "delete Nap"]),
], ids=["the other is declined too", "the other is approved", "the other says Delete source", "the other is approved, and no Keep"])
def test_keep_source_files_counts_at_a_declined_suggestion(bench, naps, sofas, done, hashi):  # noqa: F811
    """The accepted link for the day, or the other suggestion of the note, had the note deleted although the box was ticked."""
    entry = {"kind": "log_entry", "position": "after_last_line", "time": None, "content": "Short sleep"}
    run = k.InboxRun(bench, analysed={k.NAP: [k.note("Naps"), k.note("Sofas"), k.of_day(entry)]},
                     without=(k.SLEEP, k.DREAM, k.REST, k.OLD, k.CAPTURE, k.DAYLOG, k.MEMO))
    run.triage()
    run.setup()
    run.suggest()
    answer(run, {"Naps": naps, "Sofas": sofas}, hashi)
    run.synthesize()
    assert [k.called(one) for one in run.doc["actions"] if one["action"] not in ("link_to_moc", "skip")] == done
    assert run.relay == (['- ⚠️ **Not deleted:** [[Nap]] — you ticked "Keep source files" for it'] if sofas == "keep" else [])


@pytest.mark.parametrize("above, change, deleted", [
    ("", "- [x] Keep source files for now", []), ("", "- [x] Keep source until Friday", []), ("", "- [ ] Keep source files\n- [x] Keep source files, please", []),
    ("", "- [x] Keep source files\n- [ ] Keep source files of Anna", []), ("", "- [ ] Keep source files or not", [A]),
    ("- [x] Keep source files\n- [ ] Approve\n\n", "- [ ] Keep source files or not", [A]),
    ("**Decision (tag-handler update):**\n- [x] Keep source files\n\n", "- [ ] Keep source files or not", [A]),
])
def test_the_source_of_a_tagged_note_stays_with_words_behind_keep_source(bench, above, change, deleted):  # noqa: F811
    """What the text of the group says about it is no answer: that comes from the note."""
    run = Inbox(bench)
    run.above = above
    doc = run.suggest(ONE, {A: "log/Tomo", WALK: ""})
    run.edit(doc, "- [ ] Keep source files (leave the captured inbox notes in place after consolidating)", change)
    run.approve(doc)
    built = run.synthesize()
    assert list(built.inserted) == [LOG] and sorted(built.deleted) == sorted([WALK, *deleted])


@pytest.mark.parametrize("box, approved", [
    ("- [x] Approve (create this MOC with the Name above)", True), ("- [x] Approve, but rename it later", True), ("- [x] Approve under another name", True),
    ("- [ ] Approve not yet\n- [x] Approve the budget", False), ("- [ ] Approve\n- [x] Approve the budget", False),
])
def test_a_new_moc_with_words_behind_approve(box, approved):
    page = f"## Proposed MOCs\n\n### Proposed MOC: Rest\n- **Name:** Rest (MOC)\n- **Decision:**\n  {box}\n"
    assert [one["title"] for one in parser.parse_proposed_mocs(page)] == (["Rest (MOC)"] if approved else [])
