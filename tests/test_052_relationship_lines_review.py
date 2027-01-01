#!/usr/bin/env python3
# version: 0.1.0
"""test_052_relationship_lines_review.py — what the review of the relationship producers found (052 T3.2).

PRD F1-AC1, F1-AC4, F1-AC5, F5-AC3; SDD "Coverage check", ADR-4, ADR-7. The sets come from the real
`instruction-render.py` (only Kado is a fake), and the real `instructions-diff.py` and `instructions-dryrun.py`
check them.

All data is synthetic; every file goes to tmp_path.
"""
from __future__ import annotations

import json
import subprocess
import sys
import unicodedata

import pytest

from test_052_certain_deletions_pass2 import SCRIPTS_DIR, pass2  # noqa: F401
from test_052_relationship_producers import (  # noqa: F401
    CONNECT, FILE, REMOVE, REPLACE, REPOINT, REST_TAKEN, UNLINK, WALK, causes, changes, configured, entry, extension,
    line, new_moc, run,
)
from test_052_withdrawal_and_coverage import MOC, VaultKado, audit, producer, vault  # noqa: F401

from lib import left_out  # noqa: E402
from lib import relationship_lines as rl  # noqa: E402
from lib.kado_client import KadoClient  # noqa: E402
from lib.relationship_producers import CAUSE_PARENT_CANNOT_MOVE, relationships_of  # noqa: E402
from lib.render_member_lines import MemberLines  # noqa: E402
from lib.vault_paths import path_key  # noqa: E402

RUNS = new_moc("Runs", beside=True, id_="S08")
SPELLINGS = ["[[Rest|r]]", "[[Maps/Rest]]", "[[Rest#x]]", "[[Rest.md]]"]
NIGHTS = [link.replace("Rest", "Nights") for link in SPELLINGS]
DAYS = {"Atlas/200 Maps/Days.md": "# Days\n"}


def on_walk(result):
    """The actions that write into Walk, by the marker or property they change."""
    return {a.get("marker") or a.get("expected_absent_marker") or a["property"]: a for a in result.doc["actions"]
            if WALK in (a.get("target_moc_path"), a.get("target_path"), a.get("path"))}


def dryrun(tmp_path, doc):
    path = tmp_path / "set.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    return subprocess.run([sys.executable, str(SCRIPTS_DIR / "instructions-dryrun.py"), str(path)],
                          capture_output=True, text=True)


# ── The coverage check compares links as `build` does ────────────────────────


@pytest.mark.parametrize("link", SPELLINGS)
def test_a_new_parent_in_the_users_spelling_is_found(run, link):  # noqa: F811
    result = run([new_moc()], f"up:: [[Old]], {link}\nrelated::\n")
    assert [c["line"] for c in changes(result)] == ["related:: [[Old]]", f"up:: {link}"]


@pytest.mark.parametrize("link", SPELLINGS)
def test_a_new_peer_in_the_users_spelling_is_found(run, link):  # noqa: F811
    result = run([new_moc(beside=True), RUNS], f"up:: [[Old]]\nrelated:: {link}\n")
    assert [c["line"] for c in changes(result)] == [f"related:: {link}, [[Runs]]"]


@pytest.mark.parametrize("beside,marker,text", [
    (False, "up::", "up:: [[Old]], [[Rest|r]]\nrelated::\n"),
    (True, "related::", "up:: [[Old]]\nrelated:: [[Rest|x]]\n"),
])
@pytest.mark.parametrize("instead", ["[[Other]]", "[[Restful]]", "%% [[Rest]] %% [[Other]]", "Rest"])
def test_a_moc_that_is_really_missing_is_reported(run, tmp_path, beside, marker, text, instead):  # noqa: F811
    doc = run([new_moc(beside=beside), RUNS], text).doc
    changed = next(a for a in doc["actions"] if a.get("marker") == marker)
    changed["line"] = f"{marker} {instead}"
    rc, out = audit(tmp_path, doc)
    assert rc == 1 and "add_relationship Walk for [[Rest]]" in out and "[MISSING]" in out


def test_a_moc_on_the_other_line_is_missing_too(run, tmp_path):  # noqa: F811
    doc = run([new_moc()], "up:: [[Old]]\nrelated::\n").doc
    for action in doc["actions"]:
        if action["action"] == "add_relationship":
            action["line"] = f"{action['marker']} [[{'Old' if action['marker'] == 'up::' else 'Rest'}]]"
    rc, out = audit(tmp_path, doc)
    assert rc == 1 and "add_relationship Walk for [[Rest]] [MISSING]" in out


# ── It does the same for a MOC that is extended ──────────────────────────────


@pytest.mark.parametrize("link", NIGHTS)
def test_an_extended_parent_in_the_users_spelling_is_found(run, link):  # noqa: F811
    result = run([extension()], f"up:: [[Old]], {link}\nrelated::\n")
    assert [c["line"] for c in changes(result)] == ["related:: [[Old]]", f"up:: {link}"] and causes(result) == []


@pytest.mark.parametrize("link", NIGHTS)
def test_an_extended_peer_in_the_users_spelling_is_found(run, link):  # noqa: F811
    """Not found, it would use up the record that says why Rest has no line."""
    result = run([new_moc(), RUNS, extension(True)], f"related:: {link}\n")
    assert [c["line"] for c in changes(result)] == [f"related:: {link}, [[Runs]]"]
    assert causes(result)[0] == ("add_relationship", "up::", rl.CAUSE_NO_CERTAIN_PLACE)


@pytest.mark.parametrize("beside,role,marker,text", [
    (False, "parent", "belongs to::", "belongs to:: [[Old]], [[Nights|n]]\nrelated::\n"),
    (True, "peer", "next to::", "up:: [[Old]]\nnext to:: [[Kept]]\n"),
])
def test_an_extended_moc_is_found_under_the_markers_of_the_set(run, configured, beside, role, marker, text):  # noqa: F811
    configured(**{role: entry(marker)})
    assert "Nights" in next(c["line"] for c in changes(run([extension(beside)], text)) if c["marker"] == marker)


@pytest.mark.parametrize("beside,marker,text", [
    (False, "up::", "up:: [[Old]], [[Nights|n]]\nrelated::\n"),
    (True, "related::", "up:: [[Old]]\nrelated:: [[Kept]]\n"),
])
@pytest.mark.parametrize("instead", ["[[Other]]", "[[Nightshift]]", "%% [[Nights]] %% [[Other]]", "Nights"])
def test_an_extended_moc_that_is_really_missing_is_reported(run, tmp_path, beside, marker, text, instead):  # noqa: F811
    doc = run([extension(beside)], text).doc
    next(a for a in doc["actions"] if a.get("marker") == marker)["line"] = f"{marker} {instead}"
    rc, out = audit(tmp_path, doc)
    assert rc == 1 and "rel=[DIFF]" in out


@pytest.mark.parametrize("beside,other", [(False, "related::"), (True, "up::")])
def test_an_extended_moc_on_the_other_line_is_missing_too(run, tmp_path, beside, other):  # noqa: F811
    doc = run([new_moc(), extension(beside)], "up:: [[Old]]\nrelated::\n").doc
    for action in doc["actions"]:
        if action["action"] == "add_relationship":
            action["line"] = f"{action['marker']} [[Rest]]" + (", [[Nights]]" if action["marker"] == other else "")
    rc, out = audit(tmp_path, doc)
    assert rc == 1 and "rel=[DIFF]" in out


# ── A record excuses it only when it says why it is not on that line ─────────


@pytest.mark.parametrize("beside,marker", [(True, "related::"), (False, "up::")])
def test_the_record_of_a_shared_line_is_no_excuse(run, tmp_path, beside, marker):  # noqa: F811
    result = run([new_moc("Runs", beside=beside, id_="S08"), extension(beside)], "up:: [[Old]]\nrelated:: [[Kept]]\n")
    changed = on_walk(result)[marker]
    assert ("add_relationship", marker, left_out.MERGED) in causes(result) and changed["line"].endswith(", [[Nights]]")
    changed["line"] = changed["line"].removesuffix(", [[Nights]]")
    rc, out = audit(tmp_path, result.doc)
    assert rc == 1 and "rel=[DIFF]" in out


def test_the_record_of_the_other_line_is_no_excuse(run, tmp_path):  # noqa: F811
    result = run([extension()], "up:: [[Old]]\nrelated:: [[Old]]\n")
    assert causes(result) == [("add_relationship", "related::", rl.CAUSE_NO_CHANGE)]
    on_walk(result)["up::"]["line"] = "up:: [[Other]]"
    rc, out = audit(tmp_path, result.doc)
    assert rc == 1 and "rel=[DIFF]" in out


@pytest.mark.parametrize("beside,marker", [(True, "related::"), (False, "up::")])
def test_the_record_of_an_extended_parent_is_no_excuse_for_a_new_moc(run, tmp_path, beside, marker):  # noqa: F811
    """Nights is the parent already: it owes nothing and has a record all the same."""
    result = run([new_moc(beside=beside), extension()], "up:: [[Nights]]\nrelated:: [[Kept]]\n")
    assert causes(result) == [("add_relationship", "up::", rl.CAUSE_NO_CHANGE)]
    changed = on_walk(result)[marker]
    changed["line"] = changed["line"].removesuffix(", [[Rest]]")
    rc, out = audit(tmp_path, result.doc)
    assert rc == 1 and "add_relationship Walk for [[Rest]] [MISSING]" in out


def test_an_extended_parent_uses_up_only_its_own_record(run):  # noqa: F811
    days = {**extension(True), "id": "S06", "target_moc": "Days"}
    assert causes(run([extension(True), days], "up:: [[Nights]]\n", **DAYS)) == [
        ("add_relationship", "up::", rl.CAUSE_NO_CHANGE), ("add_relationship", "related::", rl.CAUSE_NO_CERTAIN_PLACE)]


def test_a_change_shared_by_two_in_an_insert_is_excused(run, configured):  # noqa: F811
    """The insert is no relationship line, so for the second one only the record says where it went."""
    configured()
    days = {**extension(), "id": "S06", "target_moc": "Days"}
    result = run([days, extension()], CONNECT, **DAYS)
    assert on_walk(result)["up::"]["content"] == "up:: [[Days]], [[Nights]]"
    assert [c for _k, _f, c in causes(result)] == ["line-missing", left_out.MERGED]


def test_its_own_reason_behind_the_record_of_a_shared_line_counts(run, configured):  # noqa: F811
    configured(peer=entry("related::", multi=False))
    result = run([new_moc(beside=True), RUNS, extension(True)], "up:: [[Old]]\nrelated:: [[Runs|r]]\n")
    assert [c["line"] for c in changes(result)] == ["related:: [[Runs|r]], [[Rest]]"]
    assert [c for _k, _f, c in causes(result)] == [left_out.MERGED, rl.CAUSE_SINGLE_LINK_ONLY]


@pytest.mark.parametrize("second,told", [
    (extension(), "rel=[DIFF]"), (new_moc("Runs", id_="S08"), "add_relationship Walk for [[Runs]] [MISSING]"),
])
def test_a_part_that_was_left_out_is_no_excuse_for_the_rest_of_the_line(run, tmp_path, second, told):  # noqa: F811
    """Rest is not created, so the line was built again without it."""
    result = run([new_moc(), second], "up:: [[Old]]\nrelated::\n", **REST_TAKEN)
    assert causes(result) == [("add_relationship", "up::", left_out.PART_LEFT_OUT)]
    on_walk(result)["up::"]["line"] = "up:: [[Other]]"
    rc, out = audit(tmp_path, result.doc)
    assert rc == 1 and told in out


def test_beside_a_part_that_was_left_out_a_mocs_own_reason_counts(run, configured):  # noqa: F811
    configured(parent=entry("up::", multi=False))
    days = {**extension(), "id": "S06", "target_moc": "Days"}
    result = run([new_moc(), days, extension()], "up::\n", **REST_TAKEN, **DAYS)
    assert on_walk(result)["up::"]["line"] == "up:: [[Days]]"
    assert [c for _k, _f, c in causes(result)] == [rl.CAUSE_SINGLE_LINK_ONLY, left_out.PART_LEFT_OUT]


# ── A member's name in another case or Unicode form is the same note ─────────

NAMES = [("Walk", "walk"), ("U\u0308bung", "\u00dcbung")]           # as the file is called, as the MOC lists it


@pytest.fixture
def any_spelling(monkeypatch):
    """Kado finds a name in any case, here in any Unicode form too; which hit counts is the real client's choice."""
    monkeypatch.setattr(VaultKado, "resolve_stem_to_path", KadoClient.resolve_stem_to_path)
    monkeypatch.setattr(VaultKado, "search_by_name", lambda self, name, limit=None: [
        {"path": p} for p in self.notes if path_key(name) in path_key(p.rsplit("/", 1)[-1])])


@pytest.mark.parametrize("file,member", NAMES)
@pytest.mark.parametrize("merged", [False, True])
def test_a_member_spelled_unlike_its_file_is_found(run, any_spelling, file, member, merged):  # noqa: F811
    path, nights = f"Atlas/202 Notes/{file}.md", {**extension(), "supporting_items": [member]}
    result = run([new_moc(members=(file,)), nights] if merged else [nights], "", **{path: "up::\n"})
    assert [a["line"] for a in result.doc["actions"] if a["action"] == "add_relationship"] == [
        "up:: [[Rest]], [[Nights]]" if merged else "up:: [[Nights]]"]


@pytest.mark.parametrize("file,member", NAMES)
@pytest.mark.parametrize("second", [extension(), new_moc("Runs", id_="S08")])
def test_two_mocs_that_spell_a_member_differently_each_have_a_record(run, any_spelling, file, member, second):  # noqa: F811
    items = [new_moc(members=(file,)), {**second, "supporting_items": [member]}]
    result = run(items, "", **{f"Atlas/202 Notes/{file}.md": "# No line\n"})
    assert causes(result) == [("add_relationship", "up::", rl.CAUSE_NO_CERTAIN_PLACE)] * 2


def test_a_moc_that_spells_a_member_differently_is_still_missed(run, any_spelling, tmp_path):  # noqa: F811
    result = run([new_moc(), new_moc("Runs", members=("walk",), id_="S08")], "up::\n")
    on_walk(result)["up::"]["line"] = "up:: [[Rest]]"
    rc, out = audit(tmp_path, result.doc)
    assert rc == 1 and "for [[Runs]] [MISSING]" in out


# ── And for a new MOC that is not created ────────────────────────────────────


@pytest.mark.parametrize("link", ["[[Rest]]", *SPELLINGS])
def test_a_parent_line_into_a_moc_that_is_not_created_is_refused(pass2, monkeypatch, link):  # noqa: F811
    """What stops the run should the renderer ever forget to take such a line out."""
    monkeypatch.setattr(MemberLines, "withdraw", lambda _self, actions, _records: actions)
    result = pass2([new_moc()], upstream="moc-proposal",
                   notes={MOC: "# Nights\n", WALK: f"up:: [[Old]], {link}\nrelated::\n", **REST_TAKEN})
    assert next(a["line"] for a in result.doc["actions"] if a.get("marker") == "up::") == f"up:: {link}"
    assert result.audit.returncode == 1 and "leads to a MOC that is not created" in result.audit.stdout


@pytest.mark.parametrize("there", ["Rest", "Re\u0301st"])
def test_a_line_to_the_extended_moc_that_holds_the_place_is_not_refused(run, monkeypatch, there):  # noqa: F811
    monkeypatch.setattr(VaultKado, "graph", lambda *_a, **_k: [{"path": WALK}])      # it lists Walk already
    title = unicodedata.normalize("NFC", there)
    result = run([new_moc(title), {**extension(), "target_moc": there}], "up:: [[Old]]\nrelated::\n",
                 **{f"Atlas/200 Maps/{there}.md": "# there before\n"})
    assert [c["line"] for c in changes(result)] == ["related:: [[Old]]", f"up:: [[{there}]]"]
    assert "create_moc" not in [a["action"] for a in result.doc["actions"]]


# ── An incomplete `relationships` entry ──────────────────────────────────────


@pytest.mark.parametrize("parent", [
    {"marker": "up::", "format": "up:: {{link}}"}, {"multi": True}, {}, {"separator": None, "multi": None},
])
def test_what_an_entry_leaves_out_is_filled_up(run, configured, parent):  # noqa: F811
    configured(parent=parent)
    assert changes(run([FILE], "up:: [[Old]]\n")) == [line("up::", "up:: [[Old]]", "up:: [[Old]], [[Nights]]")]


def test_what_an_entry_says_is_kept(run, configured):  # noqa: F811
    configured(parent={"multi": False}, peer={"separator": " | "})
    result = run([new_moc(), extension()], "up:: [[Old]], [[Older]]\nrelated:: [[Kept]]\n")
    assert [c["line"] for c in changes(result)] == ["related:: [[Kept]] | [[Old]] | [[Older]]", "up:: [[Rest]]"]
    assert ("add_relationship", "up::", rl.CAUSE_SINGLE_LINK_ONLY) in causes(result)


def test_a_missing_position_is_not_filled_up(run, configured):  # noqa: F811
    configured(parent={"marker": "up::"})
    result = run([FILE], CONNECT)
    assert changes(result) == [] and causes(result) == [("add_relationship", "up::", rl.CAUSE_NO_CERTAIN_PLACE)]


@pytest.mark.parametrize("marker", ["", " ", None, 5, ["up::"]])
def test_a_marker_that_is_there_but_unusable_is_not_filled_up(run, configured, marker):  # noqa: F811
    configured(parent={"marker": marker})
    result = run([FILE], "up:: [[Old]]\n")
    assert changes(result) == [] and causes(result) == [("add_relationship", "up::", rl.CAUSE_NOT_CONFIGURED)]


@pytest.mark.parametrize("value,several", [
    ("no", False), ("false", False), ("maybe", False), ("", False), (0, False), (1, False), ([], False),
    ("yes", True), ("True", True), (" on ", True),
])
def test_a_multi_of_another_type_allows_one_link_unless_it_clearly_says_yes(value, several):
    assert relationships_of({"parent": {"multi": value}}).config["parent"]["multi"] is several


@pytest.mark.parametrize("separator", [5, 1.5, True, ["|"], {}])
def test_a_separator_that_is_no_text_is_the_usual_one(run, configured, separator):  # noqa: F811
    configured(parent=entry("up::", separator=separator))
    assert changes(run([FILE], "up:: [[Old]]\n"))[0]["line"] == "up:: [[Old]], [[Nights]]"


# ── The parent line waits for the line that takes the old parent ─────────────


def lines_needed(result, action):
    """What ``action`` waits for besides the new MOCs it names (`test_052_one_entry_per_note.py`)."""
    created = {a["id"] for a in result.doc["actions"] if a["action"] == "create_moc"}
    return [i for i in action.get("depends_on") or [] if i not in created]


def assert_waits(result, tmp_path, kind="add_relationship", peer="related::"):
    """`up::` depends on the peer action, which runs before it."""
    found = on_walk(result)
    assert found[peer]["action"] == kind and lines_needed(result, found["up::"]) == [found[peer]["id"]]
    assert lines_needed(result, found[peer]) == []
    checked = dryrun(tmp_path, result.doc)
    assert checked.returncode == 0, checked.stdout + checked.stderr
    return found


@pytest.mark.parametrize("items", [
    [new_moc()], [extension()], [new_moc(), extension()], [RUNS, new_moc()], [new_moc(), RUNS],
])
def test_a_displaced_parent_is_on_the_peer_line_first(run, tmp_path, items):  # noqa: F811
    found = assert_waits(run(items, "up:: [[Old]]\nrelated::\n"), tmp_path)
    assert int(found["related::"]["id"][1:]) < int(found["up::"]["id"][1:])


def test_the_dry_run_refuses_the_ids_the_other_way_round(run, tmp_path):  # noqa: F811
    doc = run([new_moc()], "up:: [[Old]]\nrelated::\n").doc
    parent, peer = (next(a for a in doc["actions"] if a.get("marker") == m) for m in ("up::", "related::"))
    parent["id"], peer["id"] = peer["id"], parent["id"]
    parent["depends_on"] = [peer["id"]]
    assert dryrun(tmp_path, doc).returncode == 1


@pytest.mark.parametrize("position,kind,peer", [
    ("connect_callout", "insert_under_marker", "related::"), ("frontmatter", "edit_frontmatter", "related"),
])
def test_a_peer_line_that_is_not_there_yet_comes_first_too(run, configured, tmp_path, position, kind, peer):  # noqa: F811
    configured(peer=entry("related::", position=position))
    assert_waits(run([new_moc()], "up:: [[Old]]\n" + CONNECT), tmp_path, kind, peer)


@pytest.mark.parametrize("items,text", [
    ([new_moc()], "up::\nrelated::\n"),
    ([new_moc()], "up:: [[Old]]\nrelated:: [[Old]]\n"),
    ([new_moc(), RUNS], "up::\nrelated::\n"),
    ([new_moc(), RUNS], "up:: [[Old]]\nrelated:: [[Old|o]]\n"),       # the peer line changes, but not for Old
    ([FILE, REPOINT, REMOVE], "up:: [[Gone]], [[Old]]\nrelated::\n"),
])
def test_without_a_displaced_parent_nothing_waits(run, items, text):  # noqa: F811
    result = run(items, text)
    found = on_walk(result)
    assert "up::" in found and not any(lines_needed(result, a) for a in found.values())


@pytest.mark.parametrize("first", [True, False])
@pytest.mark.parametrize("beside", [True, False])
def test_the_dependency_follows_when_a_moc_is_withheld(run, tmp_path, first, beside):  # noqa: F811
    """The missing MOC's ids are gone; the lines built again without it name each other."""
    items = [new_moc(beside=beside), new_moc("Runs", id_="S08")]
    result = run(items if first else items[::-1], "up:: [[Old]]\nrelated::\n", **REST_TAKEN)
    found = assert_waits(result, tmp_path)
    assert (found["up::"]["line"], found["related::"]["line"]) == ("up:: [[Runs]]", "related:: [[Old]]")


def test_nothing_waits_any_more_when_no_parent_is_displaced_after_all(run):  # noqa: F811
    result = run([new_moc(), RUNS], "up:: [[Old]]\nrelated::\n", **REST_TAKEN)
    found = on_walk(result)
    assert list(found) == ["related::"] and found["related::"]["line"] == "related:: [[Runs]]"


def test_what_a_line_needs_besides_stays_when_it_is_built_again(run, tmp_path):  # noqa: F811
    result = run([new_moc(), new_moc("Runs", id_="S08")], "up:: [[Old]]\nrelated::\n", **REST_TAKEN)
    created = next(a["id"] for a in result.doc["actions"] if a["action"] == "create_moc")
    found = on_walk(result)
    assert found["up::"]["depends_on"] == [found["related::"]["id"], created]
    assert "depends_on" not in found["related::"] and dryrun(tmp_path, result.doc).returncode == 0


def test_the_parent_stays_when_its_peer_line_is_taken_out(run, producer):  # noqa: F811
    def change(actions, records):
        gone = next(a for a in actions if a.get("marker") == "related::")
        actions.remove(gone)
        records.append(left_out.from_action(gone, rl.CAUSE_LINE_UNCLEAR))
    producer(change)
    result = run([new_moc()], "up:: [[Old]]\nrelated::\n")
    assert changes(result) == []
    assert ("add_relationship", "up::", CAUSE_PARENT_CANNOT_MOVE) in causes(result)


# ── A heading or block link is not the dead link ─────────────────────────────


@pytest.mark.parametrize("dead", [UNLINK, REPLACE])
@pytest.mark.parametrize("link", ["[[Lost#Sec]]", "[[Lost#^b1]]", "[[Lost#Sec|s]]"])
def test_a_link_into_a_dead_note_stays_as_hashi_leaves_it(run, dead, link):  # noqa: F811
    result = run([dead, FILE], f"up:: {link}\n")
    assert [c["action"] for c in changes(result)] == ["resolve_dead_link", "add_relationship"]
    assert changes(result)[1]["line"] == f"up:: {link}, [[Nights]]" and causes(result) == []


@pytest.mark.parametrize("dead,after", [(UNLINK, "Lost"), (REPLACE, "[[Found]]")])
def test_beside_it_the_dead_link_itself_is_resolved(run, dead, after):  # noqa: F811
    result = run([dead, FILE], "up:: [[Lost]], [[Lost#Sec]]\n")
    assert changes(result) == [line("up::", "up:: [[Lost]], [[Lost#Sec]]", f"up:: {after}, [[Lost#Sec]], [[Nights]]")]


def test_a_dead_link_reported_with_its_heading_is_that_link(run):  # noqa: F811
    result = run([{**UNLINK, "target": "Lost#Sec"}, FILE], "up:: [[Lost#Sec]], [[Lost]]\n")
    assert changes(result) == [
        line("up::", "up:: [[Lost#Sec]], [[Lost]]", "up:: Lost#Sec, [[Lost]], [[Nights]]")]
