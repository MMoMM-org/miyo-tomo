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

import pytest

from test_052_certain_deletions_pass2 import SCRIPTS_DIR, pass2  # noqa: F401
from test_052_relationship_producers import (  # noqa: F401
    CONNECT, FILE, REMOVE, REPLACE, REPOINT, REST_TAKEN, UNLINK, WALK, causes, changes, configured, entry, extension,
    line, new_moc, run,
)
from test_052_withdrawal_and_coverage import audit, producer, vault  # noqa: F401

from lib import action_dependencies, left_out  # noqa: E402
from lib import relationship_lines as rl  # noqa: E402
from lib.relationship_producers import relationships_of  # noqa: E402

RUNS = new_moc("Runs", beside=True, id_="S08")
SPELLINGS = ["[[Rest|r]]", "[[Maps/Rest]]", "[[Rest#x]]", "[[Rest.md]]"]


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


def assert_waits(result, tmp_path, kind="add_relationship", peer="related::"):
    """`up::` depends on the peer action, which runs before it."""
    found = on_walk(result)
    assert found[peer]["action"] == kind and found["up::"]["depends_on"] == [found[peer]["id"]]
    assert "depends_on" not in found[peer]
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
    found = on_walk(run(items, text))
    assert "up::" in found and not any("depends_on" in a for a in found.values())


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


def test_what_a_line_needs_besides_stays_when_it_is_built_again(run, producer, tmp_path):  # noqa: F811
    """`annotate` stands in for T3.5, which runs it in the renderer."""
    producer(lambda actions, _records: action_dependencies.annotate(actions))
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
    assert ("add_relationship", "up::", left_out.DEPENDENCY_LEFT_OUT) in causes(result)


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
