#!/usr/bin/env python3
# version: 0.3.0
"""tests/test_connect_privacy.py — where the text of notes may appear in a run of /connect (spec 053 T3.5, F8-AC9, CON-5).

connect_privacy_walk.py reaches every answer and every exit of every subcommand, with a marker of its own in each kind of text.
Here stand the lists that decide: ``USER_TEXT_FIELDS`` names every field of stdout that carries text of the user, with the kinds
and the reason, ``FILE_KINDS`` what each file of the stage may hold. Nothing else may hold a marker, stderr none at all, and no
entry of the lists may be out of date.
"""
from __future__ import annotations

import copy
import json

import pytest

import connect_privacy_walk as pw
from connect_privacy_walk import INBOX, KINDS, M, kinds
from lib import connect_meta as cm, connect_picks

# (subcommand, field): (the kinds it may carry, why). `[]` walks a list. ``choose`` answers as ``propose``, from one function.
USER_TEXT_FIELDS = {
    ("drafts", "drafts[].target"): ({"pth"}, "the user picks an unfinished run by its note (F9-AC1)"),
    ("find", "exact[]"): ({"pth"}, "the user picks the note among those of this name (F1-AC3)"),
    ("find", "contains[]"): ({"cpt"}, "the user picks the note among those with this part of the name (F1-AC4)"),
    ("new", "target"): ({"pth"}, "the note the run is about"),
    ("new", "parents[].link"): ({"lnk", "mnm"}, "the numbered parents, as they stand in the note, to choose what to replace"),
    ("new", "parents[].path"): ({"lnk", "mnm"}, "the note each parent leads to"),
    ("new", "notices[].path"): ({"wst"}, "the set in the inbox that could not be read"),
    ("new", "sets[]"): ({"wst"}, "the sets that wait for the user (F1-AC8)"),
    ("look", "mocs[].name"): ({"mnm"}, "picks.json names the MOC by it"),
    ("look", "mocs[].path"): ({"mnm"}, "tells two MOCs of one name apart"),
    ("look", "mocs[].sections[].text"): ({"mhd"}, "the model chooses the section for the entry (F3-AC1)"),
    ("look", "left_out[].name"): ({"mnm"}, "which MOC cannot be used, as it was asked for"),
    ("look", "left_out[].path"): ({"mnm"}, "the same for one asked for by path, or a parent"),
    ("look", "problems[].name"): ({"mnm"}, "the same when none can be used"),
    ("look", "problems[].path"): ({"mnm"}, "the same for one asked for by path"),
    ("candidates", "notices[].path"): ({"mnm"}, "the MOC whose links are not known"),
    ("propose", "notes[].item"): ({"mnm", "cpt", "lnk", "ntg", "pth"}, "what has no item in the list: a MOC, a note or a tag"),
    ("propose", "notes[].links[]"): ({"lnk", "mnm"}, "the links in a place nobody can use; the user has to correct it (F6-AC4)"),
    ("propose", "reasons[].item"): ({"mnm", "cpt", "ptg"}, "what is there already"),
    ("propose", "headings[]"): ({"nhd"}, "the user names one of them for the new line (F6-AC3)"),
    ("propose", "runners_up[].name"): ({"mnm"}, "the other MOCs that fit (F2-AC1)"),
    ("propose", "runners_up[].reason"): ({"rsn"}, "the model's own words about them"),
    ("propose", "findings[].item"): ({"mnm"}, "the MOC that needs a section in picks.json"),
    ("deliver", "target"): ({"pth"}, "the report names the note (F8-AC6)"),
    ("deliver", "moc"): ({"mnm"}, "and the MOC"),
    ("deliver", "changes[].value"): ({"mnm", "cpt", "ptg"}, "and each change in one line"),
    ("deliver", "changes[].replaces"): ({"lnk", "mnm"}, "the text inside the link that goes, with its display text"),
    ("deliver", "old_moc_lists"): ({"mnm"}, "the user has to clean up there (F2-AC5)"),
    ("deliver", "reasons[].item"): ({"mnm", "cpt", "ptg"}, "what is there by now"),
}
SAME_FIELDS = {"choose": "propose"}

# The list as the user approves it, and the set that is made from it.
_LIST = {"pth", "mnm", "mhd", "mnb", "cpt", "ptg", "ntg", "nhd", "lnk", "lin", "rsn"}
_SET = _LIST - {"rsn"}
# SDD "Data Storage Changes". A name that is not here may hold no marker. `dmg`: the walk damaged this file itself.
FILE_KINDS = {
    "meta.json": {"pth", "dmg"},
    "note.md": {"nte", "prp", "ntg", "nhd", "lnk", "lin", "mnm", "cpt"},
    "shared-ctx.json": {"mnm", "cch"},
    "inventory.json": {"mnm", "mhd", "cpt", "lnk", "ntg", "dmg"},
    "candidates.md": {"cpt", "ctx", "mhd", "ntg"},
    "picks.json": {"mnm", "mhd", "nhd", "cpt", "lnk", "pth", "ptg", "ntg", "rsn", "pck"},      # the walk writes it
    "items.json": _LIST | {"dmg"},
    "payloads.json": _SET,
    "view.md": _LIST,
}
MOC_PROBLEMS = ("moc-unknown", "moc-is-note", "moc-below-note", "moc-excluded", "moc-unreadable")
ANSWERS = {
    "drafts": {(0, "ok"), (2,)},
    "find": {(0, "ok"), (1,), (2,)},
    "new": {(0, "ok"), (0, "waiting"), *((0, "refused", problem) for problem in ("in-inbox", "no-moc-list", "unreadable", "review-note")),
            (1,), (2,)},
    "look": {(0, "ok"), *((0, "refused", problem) for problem in (*MOC_PROBLEMS, "several")), (1,), (2,)},
    "candidates": {(0, "ok"), *((0, "refused", problem) for problem in (*MOC_PROBLEMS, "heading-unknown")), (1,), (2,)},
    "propose": {(0, "ok"), (0, "nothing"), (0, "needs-place", "parent"), (0, "needs-place", "peer"), (0, "refused", "findings"),
                (0, "refused", "unreadable"), (1,), (2,)},
    "choose": {(0, "ok"), (0, "nothing"), (0, "needs-place", "parent"), (0, "refused", "findings"), (0, "refused", "unreadable"),
               (0, "refused", "picks-changed"), (1,), (2,)},
    "deliver": {(0, "delivered"), (0, "changed"), (0, "nothing"), (0, "set-gone"), (0, "refused", "findings"),
                (0, "refused", "unreadable"), (0, "refused", "picks-changed"),
                *((1, "failed", step, frozen, None) for step in cm.STEPS for frozen in (False, True)),
                (1, "failed", "instructions_json", False, "set-invalid"),
                *((3, "exists", step, frozen) for step in cm.STEPS for frozen in (False, True)), (1,), (2,)},
    "drop": {(0, "ok", removed, landed, unknown) for removed, landed, unknown in (
        (True, 0, False), (False, 0, False), (True, 1, False), (True, 2, False), (True, 0, True), (True, 1, True))} | {(2,)},
}


@pytest.fixture(scope="module")
def walk(tmp_path_factory):
    """One walk for all tests: it only reads afterwards."""
    root = tmp_path_factory.mktemp("connect-privacy")
    with pytest.MonkeyPatch.context() as patch:
        patch.chdir(root)
        yield pw.walk(root, patch)


def _answer(call: dict) -> dict:
    return json.loads(call["out"]) if call["out"] else {}


def _answers(walk, key: str) -> list:
    return [row for call in walk.calls for row in _answer(call).get(key, [])]


def _kind_of(call: dict) -> tuple:
    """What tells the answers of one subcommand apart."""
    out = _answer(call)
    if not out:
        return (call["code"],)
    more = {"refused": lambda: [out.get("problem") or ("findings" if "findings" in out else "several")],
            "needs-place": lambda: [out["relationship"]], "exists": lambda: [out["step"], out["frozen"]],
            "failed": lambda: [out["step"], out["frozen"], out.get("problem")]}
    found = more.get(out["status"], list)()
    if call["argv"][0] == "drop":
        found = [out["removed"], len(out["landed"]), "landed_unknown" in out]
    return (call["code"], out["status"], *found)


def _taken(node, parts: list) -> list:
    """The values at a field path; they are blanked in place."""
    key, many = parts[0].removesuffix("[]"), parts[0].endswith("[]")
    if not isinstance(node, dict) or key not in node:
        return []
    if len(parts) > 1:
        return [value for child in (node[key] if many else [node[key]]) for value in _taken(child, parts[1:])]
    value, node[key] = node[key], None
    return value if many else [value]


def _audit(call: dict) -> tuple:
    """``({field: kinds seen}, stdout without the named fields)``."""
    left, command = copy.deepcopy(_answer(call)), call["argv"][0] if call["argv"] else ""
    command = SAME_FIELDS.get(command, command)
    seen = {(sub, field): kinds(" ".join(map(str, _taken(left, field.split("."))))) for sub, field in USER_TEXT_FIELDS if sub == command}
    return seen, json.dumps(left, ensure_ascii=False)


# ── The walk is whole ────────────────────────────────────────────────────────


def test_the_walk_reaches_every_answer_and_every_exit(walk):
    seen: dict = {command: set() for command in ANSWERS}
    for call in walk.calls:
        if call["argv"] and call["argv"][0] in seen:
            seen[call["argv"][0]].add(_kind_of(call))
    assert seen == ANSWERS and set(ANSWERS) == set(walk.module.COMMANDS)
    assert [(answer["step"], answer["frozen"]) for answer in walk.resumed] == [(step, True) for step in cm.STEPS]


def test_the_walk_reaches_every_finding_note_and_notice(walk):
    checks = {row["check"] for row in _answers(walk, "findings")}
    assert checks == {*connect_picks.DETAILS, "wrong-type", "unknown-key"}
    assert {row["notice"] for row in _answers(walk, "notices")} == {"exclude-note", "set-unreadable", "links-unknown"}
    assert {_answer(call)["tags_left_out"] for call in walk.calls if "tags_left_out" in _answer(call)} == {
        "no-prefixes", "no-proposable-prefix"}
    said = {row["note"] for key in ("notes", "reasons") for row in _answers(walk, key)}
    assert said >= {"parent-fits", "parent-there", "no-moc", "already-listed", "related-there", "related-is-note", "related-is-parent",
                    "related-is-chosen-moc", "related-one-only", "related-from-other-moc", "tag-there", "links-unknown", "two-lines",
                    "moc-unreadable", "already-there"}
    delivered = [_answer(call) for call in walk.calls if _answer(call).get("status") == "delivered"]
    assert any("old_moc_lists" in answer for answer in delivered) and any("already_applied" in answer for answer in delivered)


def test_every_kind_of_text_was_there_to_leak(walk):
    """A marker nobody reads proves nothing."""
    files = {kind for call in walk.calls for found in call["files"].values() for kind in found}
    configured = kinds("".join(path.read_text(encoding="utf-8") for path in (walk.root / "config").iterdir()))
    assert files | {"mtx", "cfg", "wst", "wtx", "arg", "exc"} == set(KINDS)
    assert "cfg" in configured and all(("read_note", path) in walk.vault.events for path in (pw.COOKING, pw.FOOD))
    assert all("mtx" in kinds(pw.MOCS[path]) for path in (pw.COOKING, pw.FOOD))
    assert ("read_file", pw.WAITING) in walk.vault.events
    assert any(M["arg"] in argument for call in walk.calls for argument in call["argv"])
    assert sum(call["code"] == 1 for call in walk.calls) >= 8


# ── What the script says ─────────────────────────────────────────────────────


def test_stderr_never_carries_a_marker(walk):
    """F8-AC9."""
    assert [(call["argv"], call["err"]) for call in walk.calls if kinds(call["err"])] == []
    assert not any("Traceback" in call["err"] for call in walk.calls)


def test_every_failure_is_named_on_stderr_and_has_no_half_answer(walk):
    """A failing call says something there, and nothing that was typed. Exit 3 is an answer: it says all on stdout."""
    for call in walk.calls:
        assert call["err"].strip() or call["code"] not in (1, 2), call["argv"]
        typed = [word for word in call["argv"][1:] if not word.startswith("--") and len(word) > 2]
        assert [word for word in typed if word in call["err"]] == [], call["argv"]
        assert not (call["code"] == 2 and call["out"]), call["argv"]
        assert call["out"].count("\n") == bool(call["out"]), "one object in one line"


def test_stdout_carries_text_of_the_user_in_named_fields_only(walk):
    """CON-5."""
    assert [(call["argv"], _audit(call)[1]) for call in walk.calls if kinds(_audit(call)[1])] == []


def test_a_named_field_carries_its_own_kinds_only(walk):
    wrong = [(call["argv"], field, seen - USER_TEXT_FIELDS[field][0]) for call in walk.calls for field, seen in _audit(call)[0].items()
             if seen - USER_TEXT_FIELDS[field][0]]
    assert wrong == []


def test_no_entry_of_the_list_is_out_of_date(walk):
    seen: dict = {field: set() for field in USER_TEXT_FIELDS}
    for call in walk.calls:
        for field, found in _audit(call)[0].items():
            seen[field] |= found
    assert seen == {field: carried for field, (carried, _) in USER_TEXT_FIELDS.items()}
    assert all(why for _, why in USER_TEXT_FIELDS.values())


# ── What the script writes ───────────────────────────────────────────────────


def test_each_file_of_the_stage_holds_its_own_kinds_only(walk):
    wrong = [(call["argv"], name, found - FILE_KINDS.get(name, set())) for call in walk.calls for name, found in call["files"].items()
             if found - FILE_KINDS.get(name, set())]
    assert wrong == []
    seen: dict = {}
    for call in walk.calls:
        for name, found in call["files"].items():
            seen.setdefault(name, set()).update(found)
    assert {name: seen.get(name) for name in FILE_KINDS} == FILE_KINDS, "no entry is out of date"


def test_the_inbox_gets_the_set_and_nothing_else_of_the_notes(walk):
    """CON-4, and no reason, no other text of the note, the MOC or a candidate."""
    assert walk.written and all(path.startswith(INBOX) and "/" not in path.removeprefix(INBOX) for path in walk.written)
    assert {path: kinds(text) - _SET for path, text in walk.written.items() if kinds(text) - _SET} == {}
    assert {path.rsplit(".", 1)[1] for path in walk.written} == {"json", "md"}


def test_nothing_is_left_of_a_run_that_is_over(walk):
    """Quality "Privacy": no stage and no view after a delivery or a drop."""
    assert len(walk.gone) >= 25 and {"delivered", "under a new name", "aborted", "stale", "half delivered"} <= set(walk.gone)
    assert {label: left for label, left in walk.gone.items() if left} == {}
    assert [path.name for path in cm.stage_root(walk.root).iterdir()] == []
