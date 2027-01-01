"""test_052_force_atomic_by_source.py — Force Atomic Note makes a note of the source it was ticked for (spec 052 T5.5).

Two inbox notes can share a name. The tick for `a/Rest` was joined by the name, so `b/Rest` was filed as well and its
source deleted, although nobody had approved it. The runs go from the reducer to the set.
"""
from __future__ import annotations

import json
import re

import pytest

import test_052_no_guessed_deletion as g
import test_052_section_numbering as k
from test_052_certain_deletions_pass2 import pass2  # noqa: F401 — a fixture
from test_052_no_guessed_deletion import INBOX, logs, made, run  # noqa: F401 — fixtures
from test_052_section_numbering import note

A, B, NAP = f"{INBOX}a/Rest.md", f"{INBOX}b/Rest.md", f"{INBOX}Nap.md"
UNCLEAR = ("- ⚠️ **Not changed:** no note of its own was made from [[Rest]] — several notes in the inbox have that name, and Tomo cannot "
           "tell for which one you ticked it")
UNKNOWN = f"- ⚠️ **Not deleted:** [[Rest]] — {g.UNKNOWN}"


@pytest.fixture(autouse=True)
def texts(monkeypatch):
    monkeypatch.setattr(g, "TEXTS", {A: "Rest in a.\n", B: "Rest in b.\n", NAP: "Napped.\n"})


def plain(title: str, **more) -> dict:
    return {**note(title, False), "candidate_mocs": [], **more}


def linked() -> dict:
    """An entry beside a full proposal: the reducer turns it into a link to the note."""
    return logs("In a")


def tick(page, near: str, box: str = "Force Atomic Note") -> None:
    text = page.page.read_text(encoding="utf-8")
    at = text.index(f"- [ ] {box}", text.index(near))
    page.page.write_text(f"{text[:at]}- [x]{text[at + 5:]}", encoding="utf-8")


def untick_all(path) -> None:
    path.write_text(path.read_text(encoding="utf-8").replace("- [x] Approve\n", "- [ ] Approve\n"), encoding="utf-8")


def filed(result) -> dict:
    assert result.audit.returncode == 0, result.audit.stdout
    return {a["title"]: a["source_inbox_item"] for a in result.doc["actions"] if a["action"] == "move_note"}


def with_companion(page, sources: dict, *approved: str) -> tuple:
    """The Force Atomic document of ``sources``; of its notes the user approves ``approved``."""
    items = page.run.root / "tomo-tmp" / "items"
    state = []
    for key, actions in sources.items():
        stem = key.rsplit("/", 1)[-1][:-3]
        state.append({"item_key": key, "stem": stem, "path": key, "status": "done", "run_id": k.RUN})
        (items / k.to_filename(key)).write_text(json.dumps({"stem": stem, "path": key, "actions": actions, "force_atomic": True}), encoding="utf-8")
    (items.parent / "inbox-state.jsonl").write_text("".join(json.dumps(one) + "\n" for one in state), encoding="utf-8")
    page.run.suggest("suggestions-fan", "--fan-resolve")
    fan = items.parent / "suggestions-fan-rendered.md"
    untick_all(fan)
    for title in approved:
        fan.write_text(re.sub(rf"(— {title}\n.*?)- \[ \] Approve\n", r"\1- [x] Approve\n", fan.read_text(encoding="utf-8"),
                              count=1, flags=re.DOTALL), encoding="utf-8")
    return "--fan-resolve-file", "tomo-tmp/suggestions-fan-rendered.md"


def test_the_tick_does_not_file_the_note_of_the_other_source(made):  # noqa: F811
    page = made({A: [logs("In a")], B: [plain("Note b")]})
    untick_all(page.page)
    tick(page, "— In a")
    result = page.built()
    assert filed(result) == {} and result.deleted == [] and result.relay == []
    [pending] = json.loads((page.run.root / "parsed.json").read_text(encoding="utf-8"))["pending_fan_resolutions"]
    assert pending["stem"] == "Rest"


def test_the_companion_note_is_made_although_the_other_was_approved(made):  # noqa: F811
    """By the name the tick looked done, and the entry then deleted the source without the note that was asked for."""
    page = made({A: [logs("In a")], B: [plain("Note b")]})
    tick(page, "— In a")
    page.accept("— In a")
    result = page.built(*with_companion(page, {A: [plain("Made a")]}, "Made a"))
    assert filed(result) == {"Note b": B, "Made a": A} and sorted(result.deleted) == [A, B]


def test_what_was_decided_for_the_other_note_stays(made):  # noqa: F811
    page = made({A: [logs("In a")], B: [plain("Note b")]})
    page.edit("- [x] Approve\n", "- [ ] Approve\n- [x] Delete source\n")
    tick(page, "— In a")
    result = page.built(*with_companion(page, {A: [plain("Made a")]}, "Made a"))
    assert filed(result) == {"Made a": A} and sorted(result.deleted) == [A, B]


@pytest.mark.parametrize("asked", ["a", "b"])
def test_the_companion_gives_each_tick_its_own_note(made, asked):  # noqa: F811
    page = made({A: [logs("In a")], B: [logs("In b")]})
    tick(page, f"— In {asked}")
    argv = with_companion(page, {A: [plain("Made a")], B: [plain("Made b")]}, "Made a", "Made b")
    result = page.built(*argv)
    source = {"a": A, "b": B}[asked]
    assert filed(result) == {f"Made {asked}": source} and result.deleted == [source]


def test_a_note_too_small_for_a_proposal_is_told_apart_too(made):  # noqa: F811
    small = {"suppressed": True, "atomic_note_worthiness": 0.2}
    page = made({A: [plain("Small a", **small)], B: [plain("Small b", **small)]})
    tick(page, "— Small a")
    argv = with_companion(page, {A: [plain("Made a")], B: [plain("Made b")]}, "Made a", "Made b")
    result = page.built(*argv)
    assert filed(result) == {"Made a": A} and result.deleted == [A]


def test_without_any_structured_document_the_links_tell_them_apart(made):  # noqa: F811
    page = made({A: [logs("In a")], B: [plain("Note b")]})
    untick_all(page.page)
    tick(page, "— In a")
    page.doc.unlink()
    parsed = page.run.parse()
    assert parsed["confirmed_items"] == [] and len(parsed["pending_fan_resolutions"]) == 1 and "unclear_sources" not in parsed


def test_a_note_that_was_approved_is_not_made_twice(made):  # noqa: F811
    small = {"suppressed": True, "atomic_note_worthiness": 0.2}
    page = made({A: [plain("Note a")], B: [plain("Small b", **small)]})
    page.edit("- [x] Approve\n", "- [x] Approve\n- [ ] Force Atomic Note\n")
    tick(page, "— Note a")
    assert [i["title"] for i in page.run.parse(*with_companion(page, {A: [plain("Made a")]}, "Made a"))["confirmed_items"]] == ["Note a"]


def test_two_ticks_for_one_source_ask_once_and_for_two_twice(made):  # noqa: F811
    page = made({A: [logs("In a"), logs("Again a")], B: [logs("In b")]})
    for near in ("— In a", "— Again a", "— In b"):
        tick(page, near)
    assert len(page.run.parse()["pending_fan_resolutions"]) == 2


# ── It cannot be told ────────────────────────────────────────────────────────

def test_a_name_two_notes_share_promotes_nothing_and_says_so(made):  # noqa: F811
    page = made({A: [logs("In a")], B: [logs("In b")]})
    page.edit("[[100 Inbox/a/Rest|Rest]]", "[[Rest]]")
    page.edit("— In a", "— In a now")
    tick(page, "— In a now")
    page.accept("— In a now")
    result = page.built()
    assert filed(result) == {} and result.deleted == [] and sorted(result.relay) == sorted([UNCLEAR, UNKNOWN])
    assert result.md.count(UNCLEAR) == 1


def test_a_proposal_of_which_the_source_is_unclear_is_not_taken(made):  # noqa: F811
    page = made({A: [logs("In a")], B: [logs("In b")]})
    tick(page, "— In a")
    argv = with_companion(page, {A: [plain("Made a")]}, "Made a")
    fan = page.run.root / "tomo-tmp" / "suggestions-fan-rendered.md"
    fan.write_text(fan.read_text(encoding="utf-8").replace("### S01", "### S07"), encoding="utf-8")     # nothing has that number
    result = page.built(*argv)
    assert filed(result) == {} and result.deleted == [] and result.relay == [UNCLEAR]


def test_a_small_note_of_an_unclear_source_is_told(made):  # noqa: F811
    small = {"suppressed": True, "atomic_note_worthiness": 0.2}
    page = made({A: [plain("Small a", **small)], B: [plain("Small b", **small)]})
    tick(page, "— Small a")
    page.edit("### S01", "### S07")
    page.edit("[[100 Inbox/a/Rest|Rest]]", "[[Rest]]")
    parsed = page.run.parse()
    assert parsed["unclear_sources"] == ["Rest"] and parsed["confirmed_items"] == [] == parsed["pending_fan_resolutions"]


def test_a_name_only_one_note_has_is_enough(made):  # noqa: F811
    page = made({NAP: [logs("Napped")]})
    tick(page, "— Napped")
    argv = with_companion(page, {NAP: [plain("Made nap")]}, "Made nap")
    for name in ("suggestions", "suggestions-fan"):
        (page.run.root / "tomo-tmp" / f"{name}-doc.json").unlink()
    assert [item["title"] for item in page.run.parse(*argv)["confirmed_items"]] == ["Made nap"]


def test_the_check_notices_a_tick_without_its_line(pass2):  # noqa: F811
    from lib.instructions_diff_expected import derive_expected
    from lib.instructions_diff_left_out import LeftOutRecords, subtract_left_out
    records = LeftOutRecords({"actions": [], "tomo": {}})
    subtract_left_out(derive_expected({"unclear_sources": ["Rest"]}), records)
    assert len(records.close()) == 1


# ── Two edited wires ─────────────────────────────────────────────────────────

def wires(made, main: dict, companion: dict, *decided: tuple) -> tuple:  # noqa: F811
    """The page and the arguments of a run with both wires edited; ``decided`` are ``(title, decision)``."""
    page = made(main)
    for day in ("In a", "In b"):
        if day in page.page.read_text(encoding="utf-8"):
            page.accept(f"— {day}")
    argv = with_companion(page, companion)
    for name in ("suggestions", "suggestions-fan"):
        path = page.run.root / "tomo-tmp" / f"{name}-wire.json"
        wire = json.loads(path.read_text(encoding="utf-8"))
        for one in wire["suggestions"]:
            one.update(tags=["edited"], decision=dict(decided).get(one["title"], "skip"))
        for day in wire["daily_updates"]:
            for entry in [*day["log_entries"], *day["log_links"]]:
                entry["accepted"] = True
        wire["source_items"] += 1
        path.write_text(json.dumps(wire), encoding="utf-8")
    return page, (*argv, "--fan-resolve-json", "tomo-tmp/suggestions-fan-wire.json")


def test_an_approved_namesake_is_not_dropped_for_the_companions_note(made):  # noqa: F811
    """Dropped, its entry in the daily note counted as all there was, and the source went without its note."""
    page, argv = wires(made, {A: [linked(), plain("Note a")], B: [logs("In b")]}, {B: [plain("Made b")]},
                       ("Note a", "approve"), ("Made b", "approve"))
    result = page.built(*argv, wire=True)
    assert filed(result) == {"Note a": A, "Made b": B} and sorted(result.deleted) == [A, B]


@pytest.mark.parametrize("companion, title", [("skip", "Note a"), ("approve", "Made a")])
def test_an_approved_note_stays_unless_the_companion_has_one(made, companion, title):  # noqa: F811
    page, argv = wires(made, {A: [linked(), plain("Note a")]}, {A: [plain("Made a")]}, ("Note a", "approve"), ("Made a", companion))
    result = page.built(*argv, wire=True)
    assert filed(result) == {title: A} and result.deleted == [A]


def test_a_small_note_the_companion_answered_is_not_asked_for_again(made):  # noqa: F811
    small = {"suppressed": True, "atomic_note_worthiness": 0.2}
    page, argv = wires(made, {A: [plain("Small a", **small)]}, {A: [plain("Made a")]}, ("Made a", "skip"))
    path = page.run.root / "tomo-tmp" / "suggestions-wire.json"
    wire = json.loads(path.read_text(encoding="utf-8"))
    wire["suggestions"][0]["force_atomic"] = True
    path.write_text(json.dumps(wire), encoding="utf-8")
    parsed = page.run.parse("--suggestions-json", "tomo-tmp/suggestions-wire.json", *argv)
    assert parsed["pending_fan_resolutions"] == [] == parsed["confirmed_items"]


def test_the_user_can_change_the_heading_of_a_companion_note(made):  # noqa: F811
    """Without its dash it is not as Tomo wrote it. The number still says which note it is, also in a folder of the inbox."""
    page = made({NAP: [logs("Napped")], A: [logs("In a")]})
    tick(page, "— Napped")
    tick(page, "— In a")
    argv = with_companion(page, {NAP: [plain("Made nap")], A: [plain("Made a")]}, "Made nap", "Made a")
    fan = page.run.root / "tomo-tmp" / "suggestions-fan-rendered.md"
    text = fan.read_text(encoding="utf-8")
    assert "### S02 — Made a\n" in text
    fan.write_text(text.replace("### S02 — Made a\n", "### S02 Made a\n"), encoding="utf-8")
    assert filed(page.built(*argv)) == {"Made nap": NAP, "Made a": A}


def test_a_moc_of_a_companion_note_counts_as_it_stands_there(made):  # noqa: F811
    page = made({A: [logs("In a")]})
    tick(page, "— In a")
    moc = "Atlas/200 Maps/C# [draft]"
    page.built(*with_companion(page, {A: [plain("Made a", candidate_mocs=[{"path": f"{moc}.md", "score": 0.9, "pre_check": True}])]}, "Made a"))
    [item] = json.loads((page.run.root / "parsed.json").read_text(encoding="utf-8"))["confirmed_items"]
    assert item["parent_mocs"] == [moc]
