"""test_052_delete_box.py — the "Delete [[…]]" box of a note that only feeds the daily note (spec 052 T5.6).

No script read the box. It is there for a note that is outdated: ticked, and with none of its entries accepted, the note is deleted,
under the checks every deletion passes. The runs go from the reducer to the set, the ones at the end to the vault Hashi leaves.
All data is invented.
"""
from __future__ import annotations

import json

import pytest

import hashi_stand_in as hashi
import test_052_no_guessed_deletion as g
from inbox_run_checks import BODY, drive, settled
from inbox_run_kit import ANALYSED, CAPTURE, DAILY, DOC, MEMO, PICTURE, WIRE, InboxRun, of_day, tracker
from lib.guard_text import body_sha256
from lib.render_helpers import _KEPT_SOURCE_REASONS
from producer_sweep_kit import Bench
from test_052_certain_deletions_pass2 import pass2  # noqa: F401 — a fixture
from test_052_force_atomic_by_source import plain, untick_all, with_companion
from test_052_no_guessed_deletion import DAY, INBOX, UNKNOWN, made, run  # noqa: F401 — fixtures

OLD_WALK, REST, OTHER_REST = f"{INBOX}Old walk.md", f"{INBOX}Rest.md", f"{INBOX}sub/Rest.md"
ODD = {name: f"{INBOX}{name}.md" for name in ("Plan [draft]", "Walk — evening", "C# and F#", "To | fro")}
TEXTS = {OLD_WALK: "Walked in May.\n", REST: "At the top.\n", OTHER_REST: "In the folder.\n",
         **{path: f"About {name}.\n" for name, path in ODD.items()}}
TICKED, CAPTURED = "User marked source for deletion (no atomic note created).", "Content fully captured in daily note."
HEADING = "**Delete an outdated note without using its entries (an accepted entry deletes its note anyway):**"
BOX = "- [ ] Delete [[Old walk]]"


@pytest.fixture(autouse=True)
def texts(monkeypatch):
    monkeypatch.setattr(g, "TEXTS", TEXTS)


def logs(*contents: str, day: str = DAY) -> dict:
    return {"kind": "update_daily", "date": day, "daily_note_path": f"Calendar/{day}", "updates": [
        {"kind": "log_entry", "content": one, "position": "after_last_line", "confidence": 0.9, "reason": "said"} for one in contents]}


def sets(field: str) -> dict:
    return {**logs(), "updates": [{"kind": "tracker", "field": field, "value": 1, "syntax": "inline_field", "confidence": 0.9, "reason": "said"}]}


@pytest.fixture
def walk(made):  # noqa: F811
    return made({OLD_WALK: [logs("Walked", "Rained")]})


def tick(page, box: str = BOX) -> None:
    page.edit(box, box.replace("- [ ]", "- [x]"))


def deletions(result) -> list[tuple]:
    assert result.audit.returncode == 0, result.audit.stdout
    return [(a["source_path"], a["reason"], len(a["depends_on"])) for a in result.doc["actions"] if a["action"] == "delete_source"]


def assert_gone(result, path: str = OLD_WALK) -> None:
    assert deletions(result) == [(path, TICKED, 0)] and result.relay == []
    assert [a["expected_body_sha256"] for a in result.doc["actions"] if a["action"] == "delete_source"] == [body_sha256(TEXTS[path])]


def assert_kept(result, *lines: str) -> None:
    assert deletions(result) == [] and result.relay == [f"- ⚠️ **Not deleted:** {line}" for line in lines]
    assert all(result.md.count(line) == 1 for line in result.relay)


# ── The tick and the entries ─────────────────────────────────────────────────

def test_the_heading_says_what_the_box_is_for(walk):
    assert f"{HEADING}\n{BOX}\n" in walk.page.read_text(encoding="utf-8")


def test_a_ticked_note_goes_without_its_entries(walk):
    tick(walk)
    result = walk.built()
    assert_gone(result)
    assert TICKED in result.md


def test_without_the_tick_it_stays_and_nothing_is_said(walk):
    assert_kept(walk.built())


@pytest.mark.parametrize("ticked", [True, False], ids=["ticked", "not ticked"])
@pytest.mark.parametrize("accepted", [("Walked",), ("Walked", "Rained")], ids=["one entry", "both"])
def test_an_accepted_entry_deletes_the_note_as_before(walk, ticked, accepted):
    for one in accepted:
        walk.accept(f"— {one}")
    if ticked:
        tick(walk)
    assert deletions(walk.built()) == [(OLD_WALK, CAPTURED, len(accepted))]


@pytest.mark.parametrize("nth", [0, 1])
def test_one_tick_is_enough_wherever_the_box_stands_twice(made, nth):  # noqa: F811
    page = made({OLD_WALK: [logs("Walked"), logs("Rained", day="2026-12-28")]})
    assert page.page.read_text(encoding="utf-8").count(BOX) == 1
    page.edit(BOX, "\n".join(BOX.replace("[ ]", "[x]") if at == nth else BOX for at in (0, 1)))
    assert_gone(page.built())
    page.accept("— Walked")
    assert deletions(page.built()) == [(OLD_WALK, CAPTURED, 1)]


def test_two_ticks_for_one_note_are_one_deletion(walk):
    walk.edit(BOX, "- [x] Delete [[Old walk]]\n- [x] Delete [[100 Inbox/Old walk]]")
    assert_gone(walk.built())


def test_a_document_from_before_the_change_means_the_same(walk):
    walk.edit(HEADING, "**Delete source notes (content fully captured above):**")
    tick(walk)
    assert_gone(walk.built())


# ── Which note the box means ─────────────────────────────────────────────────

@pytest.mark.parametrize("box", [
    "- [X] Delete [[Old walk]]", "  - [x] delete [[Old walk]]", "- [x] Delete [[Old walk|the walk]]", "- [x] Delete [[Old walk.md]]",
    "- [x] Delete [[100 Inbox/Old walk|Old walk]]", "- [x] Delete [[Old walk#May]]", "- [x] Delete [[Old walk]] ✅ 2026-12-31",
    "- [x] Delete [[Old walk]] 📅 2026-12-31 ✅ 2026-12-31", "- [x] Delete [[Old walk]].", "- [x] **Delete** [[Old walk]]", "- [x] **Delete [[Old walk]]**"])
def test_the_user_can_change_how_the_box_looks(walk, box):
    walk.edit(BOX, box)
    assert_gone(walk.built())


@pytest.mark.parametrize("box", [
    "- [x] Delete [[Old walks]]", "- [x] Delete [[Archive/Old walk]]", "- [x] Delete links to [[Old walk]]", "- [x] [[Old walk]]", "- [x] Delete Old walk", "Delete [[Old walk]]",
    "- [x] ~~Delete [[Old walk]]~~"])
def test_a_task_of_the_user_deletes_nothing(walk, box):
    walk.edit(BOX, f"{BOX}\n{box}")
    assert_kept(walk.built())


BEHIND = f"[[Old walk]] — {_KEPT_SOURCE_REASONS['text-behind']}"


@pytest.mark.parametrize("behind", [
    "'s pictures", " photos", " outdated", " (outdated)", " [[Rest]]", " ([[Rest]])", "** please", ", but not yet", " — later", " - later",
    " (after the talk)", ": no", " ✅ 2026-12-31 not yet", "#May]] after I moved [[Trip]]", "|the walk]] once I finished [[Trip]]"])
def test_with_words_behind_the_link_the_note_stays_and_is_named(walk, behind):
    """It can be a task of the user's, or the box with a word added to it."""
    link = "" if behind[0] in "#|" else "]]"
    walk.edit(BOX, f"- [x] Delete [[Old walk{link}{behind}")
    assert_kept(walk.built(), BEHIND)


def test_with_words_behind_the_link_an_accepted_entry_deletes_the_note_without_a_line(walk):
    walk.edit(BOX, "- [x] Delete [[Old walk]] outdated")
    walk.accept("— Walked")
    result = walk.built()
    assert deletions(result) == [(OLD_WALK, CAPTURED, 1)] and result.relay == []


def test_words_between_the_path_of_a_namesake_and_another_link_count(rests):
    rests.edit(f"- [ ] Delete [[{OTHER_REST[:-3]}|Rest]]", f"- [x] Delete [[{OTHER_REST[:-3]}|Rest]] once I finished [[Trip]]")
    assert_kept(rests.built(), BEHIND.replace("Old walk", "Rest"))


@pytest.mark.parametrize("first", [True, False])
def test_the_box_as_tomo_wrote_it_decides_beside_such_a_line(walk, first):
    lines = [BOX.replace("[ ]", "[x]"), "- [x] Delete [[Old walk]]'s pictures"]
    walk.edit(BOX, "\n".join(lines if first else lines[::-1]))
    assert_gone(walk.built())


def test_with_words_behind_the_link_a_filed_note_still_takes_its_source(walk):
    walk.edit("  - [ ] Force Atomic Note", "  - [x] Force Atomic Note")
    walk.edit(BOX, "- [x] Delete [[Old walk]] outdated")
    result = walk.built(*with_companion(walk, {OLD_WALK: [plain("My walk")]}, "My walk"))
    assert deletions(result) == [(OLD_WALK, "Origin consumed by 1 atomic.", 1)] and result.relay == []


@pytest.mark.parametrize("name", ODD)
def test_a_name_with_signs_of_a_link_is_found(made, name):  # noqa: F811
    page = made({ODD[name]: [logs("Something")], OLD_WALK: [logs("Walked")]})
    tick(page, f"- [ ] Delete [[{name}]]")
    assert_gone(page.built(), ODD[name])


@pytest.mark.parametrize("where", ["# ", "### [[2026-12-29]]", "— Walked", "  - Reason: said", "## Suggestions"])
def test_a_box_the_user_moved_still_counts(made, where):  # noqa: F811
    page = made({OLD_WALK: [logs("Walked")], REST: [plain("Resting")]})
    untick_all(page.page)
    page.edit(f"{BOX}\n", "")
    text = page.page.read_text(encoding="utf-8")
    end = text.index("\n", text.index(where)) + 1
    page.page.write_text(f"{text[:end]}{BOX.replace('[ ]', '[x]')}\n{text[end:]}", encoding="utf-8")
    assert_gone(page.built())


def test_a_box_between_an_entry_and_its_own_takes_no_tick_from_it(made):  # noqa: F811
    """`- [x] Delete [[Walk — evening]]` has the dash of a log entry, and was read as one."""
    path = ODD["Walk — evening"]
    page = made({path: [logs("Walked")]})
    page.edit("  - Reason: said\n", "  - [x] Delete [[Walk — evening]]\n  - Reason: said\n")
    page.accept("— Walked")
    result = page.built()
    assert deletions(result) == [(path, CAPTURED, 1)]
    assert [a["content"] for a in result.doc["actions"] if a["action"] == "update_log_entry"] == ["Walked"]


# ── Two notes of one name ────────────────────────────────────────────────────

@pytest.fixture
def rests(made):  # noqa: F811
    return made({REST: [logs("Dozed")], OTHER_REST: [logs("Slept")]})


@pytest.mark.parametrize("path", [REST, OTHER_REST])
def test_of_two_notes_with_one_name_the_ticked_one_goes(rests, path):
    tick(rests, f"- [ ] Delete [[{path[:-3]}|Rest]]")
    assert_gone(rests.built(), path)


def test_of_two_notes_with_one_name_both_can_go(rests):
    for path in (REST, OTHER_REST):
        tick(rests, f"- [ ] Delete [[{path[:-3]}|Rest]]")
    assert sorted(deletions(rests.built())) == [(REST, TICKED, 0), (OTHER_REST, TICKED, 0)]


def test_an_accepted_link_beside_the_ticked_box_is_one_deletion(made):  # noqa: F811
    link = {"kind": "log_link", "target_stem": "Trip", "position": "after_last_line", "confidence": 0.9, "reason": "said"}
    page = made({OLD_WALK: [{**logs("Walked"), "updates": [*logs("Walked")["updates"], link]}]})
    page.accept("- [[Trip]]")
    tick(page)
    assert deletions(page.built()) == [(OLD_WALK, CAPTURED, 1)]


def test_of_two_notes_with_one_name_each_has_its_own_decision(rests):
    tick(rests, f"- [ ] Delete [[{REST[:-3]}|Rest]]")
    rests.accept("— Slept")
    assert sorted(deletions(rests.built())) == [(REST, TICKED, 0), (OTHER_REST, CAPTURED, 1)]


def test_a_bare_name_of_two_notes_deletes_neither(rests):
    rests.edit(f"- [ ] Delete [[{REST[:-3]}|Rest]]", "- [x] Delete [[Rest]]")
    assert_kept(rests.built(), f"[[Rest]] — {UNKNOWN}")


def test_the_note_of_a_section_is_not_deleted_by_the_box_of_its_namesake(made):  # noqa: F811
    page = made({REST: [plain("Resting")], OTHER_REST: [logs("Slept")]})
    untick_all(page.page)
    tick(page, f"- [ ] Delete [[{OTHER_REST[:-3]}|Rest]]")
    assert_gone(page.built(), OTHER_REST)


def test_a_note_with_a_section_has_its_own_box_there(made):  # noqa: F811
    page = made({REST: [plain("Resting"), sets("Sleep")], OLD_WALK: [logs("Walked")]})
    untick_all(page.page)
    page.edit(BOX, "- [x] Delete [[Rest]]")
    assert_kept(page.built())


def test_an_accepted_entry_of_an_unknown_note_keeps_both(rests):
    """The user made the link of the entry bare: it can be of the note the box names."""
    rests.edit(f"  - Source: [[{OTHER_REST[:-3]}|Rest]]", "  - Source: [[Rest]]")
    rests.edit("— Slept", "— Slept well")
    rests.accept("— Slept well")
    tick(rests, f"- [ ] Delete [[{REST[:-3]}|Rest]]")
    assert_kept(rests.built(), f"[[Rest]] — {UNKNOWN}")


def test_an_accepted_entry_with_the_name_of_another_note_keeps_the_note(walk):
    walk.edit("  - Source: [[Old walk]]", "  - Source: [[Somewhere]]")
    walk.accept("— Walked")
    tick(walk)
    result = walk.built()
    assert deletions(result) == [] and f"- ⚠️ **Not deleted:** [[Old walk]] — {UNKNOWN}" in result.relay


def test_an_accepted_entry_two_notes_can_have_said_keeps_the_note(made):  # noqa: F811
    page = made({OLD_WALK: [logs("Rained")], REST: [logs("Rained")]})
    page.edit("  - Source: [[Old walk]]\n", "")
    page.accept("— Rained")
    tick(page)
    assert_kept(page.built(), f"[[Old walk]] — {UNKNOWN}")


def test_an_entry_the_user_added_keeps_no_note(walk):
    walk.edit("**Possible Log Entries (inline text):**\n", "**Possible Log Entries (inline text):**\n- 10:00 — My lunch\n  - [x] Accept\n")
    tick(walk)
    assert deletions(walk.built()) == [(OLD_WALK, TICKED, 0)]


@pytest.mark.parametrize("edited", [False, True])
def test_a_note_with_a_bracket_in_its_name_does_not_go_before_its_entry(made, edited):  # noqa: F811
    """Its Source line is not read to the end, so the accepted entry has no note."""
    page = made({ODD["Plan [draft]"]: [logs("Something")]})
    page.edit("— Something", "— Some thing" if edited else "— Something")
    page.accept("— Some")
    tick(page, "- [ ] Delete [[Plan [draft]]]")
    assert deletions(page.built()) == []


@pytest.mark.parametrize("gone", ["missing", "of another run"])
def test_without_the_structured_document_the_name_deletes_nothing(walk, gone):
    tick(walk)
    walk.doc.unlink() if gone == "missing" else walk.another_run()
    assert_kept(walk.built(), f"[[Old walk]] — {UNKNOWN}")


@pytest.mark.parametrize("entry", [logs("Slept"), sets("Sleep")], ids=["log entry", "tracker"])
def test_the_path_the_box_shows_is_not_enough_without_the_document(made, entry):  # noqa: F811
    page = made({REST: [logs("Dozed")], OTHER_REST: [entry]})
    tick(page, f"- [ ] Delete [[{OTHER_REST[:-3]}|Rest]]")
    page.doc.unlink()
    assert_kept(page.built(), f"[[Rest]] — {UNKNOWN}")


def test_a_note_that_offers_only_a_link_has_no_box(made):  # noqa: F811
    link = {"kind": "log_link", "target_stem": "Old walk", "position": "after_last_line", "confidence": 0.9, "reason": "said"}
    page = made({OLD_WALK: [{**logs(), "updates": [link]}]})
    assert "Delete [[" not in page.page.read_text(encoding="utf-8")
    page.edit("  - [ ] Accept\n", "  - [ ] Accept\n- [x] Delete [[Old walk]]\n")
    assert_kept(page.built())


# ── A note of its own ────────────────────────────────────────────────────────

ASKED = "[[Old walk]] — you ticked \"Force Atomic Note\" for it as well, and that note is not in these instructions"


@pytest.mark.parametrize("approved", [True, False], ids=["approved", "declined"])
def test_with_force_atomic_note_it_goes_only_with_the_note(walk, approved):
    walk.edit("  - [ ] Force Atomic Note", "  - [x] Force Atomic Note")
    tick(walk)
    result = walk.built(*with_companion(walk, {OLD_WALK: [plain("My walk")]}, *(["My walk"] if approved else [])))
    if approved:
        assert deletions(result) == [(OLD_WALK, "Origin consumed by 1 atomic.", 1)] and result.relay == []
    else:
        assert_kept(result, ASKED)


@pytest.mark.parametrize("name", ODD)
@pytest.mark.parametrize("approved", [None, True, False], ids=["no companion", "approved", "declined"])
def test_force_atomic_note_holds_back_a_name_with_signs_of_a_link(made, name, approved):  # noqa: F811
    """The link of its entry ends at the sign, so Tomo does not know which note the entry is of."""
    page = made({ODD[name]: [logs("Something")]})
    page.edit("  - [ ] Force Atomic Note", "  - [x] Force Atomic Note")
    tick(page, f"- [ ] Delete [[{name}]]")
    more = with_companion(page, {ODD[name]: [plain("My note")]}, *(["My note"] if approved else [])) if approved is not None else ()
    result = page.built(*more)
    filed = [a for a in result.doc["actions"] if a["action"] == "move_note"]
    assert result.audit.returncode == 0 and [a for a in result.doc["actions"] if a["action"] == "delete_source" and not filed] == []
    if not filed:
        assert [line for line in result.relay if "**Not deleted:**" in line and "Force Atomic Note" in line], result.relay


# ── A whole /inbox ───────────────────────────────────────────────────────────

WALK_TEXT = "---\nmood: calm\n---\nWalked in May, private-dike.\n"


@pytest.fixture
def start(tmp_path, monkeypatch, capsys):
    return lambda **kw: InboxRun(Bench(tmp_path, monkeypatch, capsys), without=(*ANALYSED, MEMO, PICTURE), files={OLD_WALK: WALK_TEXT},
                                 analysed={OLD_WALK: [of_day(tracker("Sleep", 6060606, "inline_field"))]}, **kw)


def test_hashi_deletes_it_and_leaves_the_day_alone(start):
    inbox = drive(start(), {}, "after", ticks=(("", "Delete [[Old walk]]"),))
    before = inbox.files[DAILY]
    assert set(inbox.named) == {"delete Old walk"} and inbox.relay == [] and settled(inbox) == {}
    assert OLD_WALK not in inbox.files and inbox.files[DAILY] == before


@pytest.mark.parametrize("moment", ["during", "between", "after"])
def test_a_note_edited_since_the_analysis_is_kept(start, moment):
    inbox = drive(start(), {OLD_WALK: lambda text: f"{text}mine\n"}, moment, ticks=(("", "Delete [[Old walk]]"),))
    assert settled(inbox) == {"delete Old walk": BODY} and inbox.files[OLD_WALK].endswith("mine\n")


@pytest.mark.parametrize("edits, refused, reason", [
    ({OLD_WALK: f"---\nTyped here.\n---\n{hashi.properties(WALK_TEXT)[1]}"}, None, "the text between the two --- lines at its top"),
    ({}, {"synthesize": {"read_note": OLD_WALK}}, "Tomo could not read it while writing the instructions"),
    ({}, {"setup": {"read_note": OLD_WALK}}, "Tomo could not reliably read it before the analysis"),
], ids=["text at the top", "unreadable now", "unreadable before"])
def test_a_note_tomo_is_not_certain_of_is_kept_and_named(start, edits, refused, reason):
    inbox = drive(start(), edits, "between", ticks=(("", "Delete [[Old walk]]"),), refused=refused)
    assert inbox.named == {} and settled(inbox, by_hand=False) == {} and OLD_WALK in inbox.files
    [line] = inbox.relay
    assert line.startswith(f"- ⚠️ **Not deleted:** [[Old walk]] — {reason}")


def test_hashis_editor_has_no_such_box(start):
    """The JSON file has no field for it. Saved in the editor, it alone decides, and nothing is made up from the page."""
    inbox = start()
    inbox.triage(), inbox.setup(), inbox.suggest()
    assert "Delete" not in inbox.vault.text(WIRE)
    wire = json.loads(inbox.vault.text(WIRE))
    wire["daily_updates"][0]["trackers"][0]["value"] = "5"
    inbox.edit(WIRE, json.dumps(wire))
    inbox.tick(("", "Approved"), ("", "Delete [[Old walk]]"))
    inbox.synthesize()
    assert "edited wire is authoritative" in inbox.printed and inbox.named == {} and inbox.relay == [] and DOC in inbox.files


def test_the_text_of_a_tag_handler_ticks_no_box(tmp_path, monkeypatch, capsys):
    inbox = InboxRun(Bench(tmp_path, monkeypatch, capsys), without=tuple(p for p in (*ANALYSED, MEMO, PICTURE) if p != CAPTURE), files={OLD_WALK: WALK_TEXT},
                     analysed={OLD_WALK: [of_day(tracker("Sleep", 6060606, "inline_field"))]}, block="- the lamp\n- [x] Delete [[Old walk]]")
    drive(inbox, {}, "after")
    assert "- [x] Delete [[Old walk]]" in inbox.shown and set(inbox.named) == {"insert into Log", "delete Capture"} and OLD_WALK in inbox.files
