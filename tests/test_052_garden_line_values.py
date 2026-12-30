#!/usr/bin/env python3
# version: 0.1.0
"""test_052_garden_line_values.py — names and markers that would damage a relationship line (052 T3.2).

PRD F1-AC4, F1-AC5; SDD "One action per note and marker". What the user enters in a garden-audit report can be no
link, or a link with a display text, and the vault configuration can give both lines one marker. The report and its
wire come from the real garden-audit renderer and go through the real parser, then through Pass 2 as in
test_052_relationship_producers.

All data is synthetic; every file goes to tmp_path.
"""
from __future__ import annotations

import pytest

from test_052_relationship_producers import (  # noqa: F401
    BLOCK, FILE, PRODUCERS, REMOVE, REPOINT, WALK, causes, changes, configured, entry, line, new_moc, pass2, run,
)
from test_052_withdrawal_and_coverage import assert_told, vault  # noqa: F401
from test_garden_audit_parser import _make_doc, _report_and_wire, gap

from lib import relationship_lines as rl  # noqa: E402
from lib.relationship_producers import relationships_of  # noqa: E402

# The check, its tier, the field in the report and in the wire, and what the audit found in Walk.
BROKEN = ("broken_up", "integrity", "Repoint to", "repoint",
          {"up_target": "Gone", "up_source": "inline", "up_value": None, "up_broken_reason": "unresolved"})
ORPHAN = ("orphan", "structure", "File under", "file_under", {"candidate_mocs": []})
DEAD = ("dead_link", "integrity", "Replace with", "replace", {"dead_target": "Lost", "count": 1})

GONE = "up:: [[Gone]], [[Alpha]]"
NO_LINK = ["Night [draft]", "[[Night [draft]]]", "#Harbour", "[[#Harbour]]", "[[|Harbour]]"]
LEFT_OUT = ("add_relationship", "up::", "no-usable-link")
TOLD = ("- ⚠️ **Not changed:** `up::` in [[Walk]] — the name of the new parent cannot be linked, for example because "
        "it has brackets or starts with `#`")


def approved(found, entered, editor=False):
    """What the parser makes of a report in which the user typed ``entered``, or set it in Hashi's editor."""
    check, tier, label, field, detail = found
    report, wire = _report_and_wire(_make_doc([{
        "id": "F01", "check": check, "tier": tier, "fixable": True, "target": {"path": WALK, "stem": "Walk"},
        "detail": detail, "decision": {"selected": True, "action": None}}]))
    if editor:
        # The editor stores the text as it is and names the action of a repoint.
        wire["findings"][0]["decision"].update({field: entered, "action": "add_relationship"})
        return gap.build_from_wire(wire)["confirmed_items"]
    empty = f"**{label}:** [[]]"
    assert report.count(empty) == 1
    return gap.build_from_report(report.replace(empty, f"**{label}:** {entered}"), wire)["confirmed_items"]


# ── A name that cannot be a link ─────────────────────────────────────────────


@pytest.mark.parametrize("entered,editor", [*((n, False) for n in NO_LINK), *((n, True) for n in [*NO_LINK, "[[]]"])])
def test_the_broken_parent_stays_when_the_new_one_is_no_link(run, entered, editor):  # noqa: F811
    result = run(approved(BROKEN, entered, editor), f"{GONE}\n")
    assert changes(result) == [] and causes(result) == [LEFT_OUT]
    assert_told(result, TOLD)


@pytest.mark.parametrize("entered", ["Night [draft]", "#Harbour"])
def test_only_the_fix_without_a_link_is_left_out(run, entered):  # noqa: F811
    result = run([*approved(BROKEN, entered), FILE], f"{GONE}\n")
    assert changes(result) == [line("up::", GONE, f"{GONE}, [[Nights]]")] and causes(result) == [LEFT_OUT]
    result = run([*approved(ORPHAN, entered), REPOINT], f"{GONE}\n")
    assert changes(result) == [line("up::", GONE, "up:: [[Alpha]], [[Harbour]]")] and causes(result) == [LEFT_OUT]


def test_a_note_filed_under_a_name_that_is_no_link_gets_the_entry_only(run):  # noqa: F811
    result = run(approved(ORPHAN, "Night [draft]"), f"{GONE}\n", **{"Atlas/200 Maps/Night [draft].md": "# Night\n"})
    assert [a["action"] for a in result.doc["actions"]] == ["link_to_moc"] and causes(result) == [LEFT_OUT]
    assert result.relay == [TOLD]


@pytest.mark.parametrize("marker,expected", [
    ("up::", {"action": "remove_up_link", "path": WALK, "link": "Gone"}),
    ("belongs to::", line("belongs to::", "belongs to:: [[Gone]], [[Alpha]]", "belongs to:: [[Alpha]]")),
])
def test_a_removal_beside_it_is_made(run, configured, marker, expected):  # noqa: F811
    configured(parent=entry(marker))
    result = run([*approved(ORPHAN, "#Harbour"), REMOVE], f"{marker} [[Gone]], [[Alpha]]\n")
    assert changes(result) == [expected]
    assert ("add_relationship", marker, "no-usable-link") in causes(result)


@pytest.mark.parametrize("editor", [False, True])
@pytest.mark.parametrize("link", ["Harbour", "Harbour#Part", "Maps/Harbour|h"])
def test_a_link_with_a_heading_a_folder_or_a_display_text_is_written(run, link, editor):  # noqa: F811
    for found, after in ((BROKEN, f"up:: [[Alpha]], [[{link}]]"), (ORPHAN, f"{GONE}, [[{link}]]")):
        assert changes(run(approved(found, f"[[{link}]]", editor), f"{GONE}\n")) == [line("up::", GONE, after)]


# ── A replaced dead link, as Hashi's resolveDeadLink.ts writes it ────────────


@pytest.mark.parametrize("entered,target", [
    ("[[Found]]", "Found"), ("[[Found|Nice]]", "Found"), ("[[Found#Part|Nice]]", "Found#Part"),
    ("[[Maps/Found|Nice]]", "Maps/Found"), ("[[Maps/Found#^b1]]", "Maps/Found#^b1"),
])
@pytest.mark.parametrize("before,after", [("[[Lost]]", "[[{}]]"), ("[[Lost|l]]", "[[{}|l]]")])
def test_the_display_text_of_the_new_link_does_not_count(run, entered, target, before, after):  # noqa: F811
    result = run([*approved(DEAD, entered), FILE], f"up:: {before}\n")
    assert changes(result) == [line("up::", f"up:: {before}", f"up:: {after.format(target)}, [[Nights]]")]


def test_the_line_holds_what_hashi_has_just_written_there(run):  # noqa: F811
    """The dead link stands elsewhere too, so Hashi resolves it on the line first."""
    result = run([*approved(DEAD, "[[Found|Nice]]", editor=True), FILE], "up:: [[Lost|l]]\n\nSee [[Lost]].\n")
    assert changes(result) == [
        {"action": "resolve_dead_link", "path": WALK, "target": "Lost", "replace": "[[Found|Nice]]"},
        line("up::", "up:: [[Lost|l]]", "up:: [[Found|l]], [[Nights]]")]


# ── One marker for the parent and the peer line ──────────────────────────────

SHARED = [("up::", "up::"), ("up::", "up:: "), ("up:: ", "up::"), ("up", "up::"), ("up::", "- up::")]


@pytest.mark.parametrize("name", PRODUCERS)
@pytest.mark.parametrize("parent,peer", SHARED)
def test_a_line_that_is_found_for_both_markers_is_not_changed(run, configured, name, parent, peer):  # noqa: F811
    configured(parent=entry(parent), peer=entry(peer))
    result = run([PRODUCERS[name][0]], "up:: [[Old]]\n")
    assert changes(result) == [] and causes(result) == [("add_relationship", parent, rl.CAUSE_NOT_CONFIGURED)]
    assert len(result.relay) == 1


def test_two_mocs_for_such_a_line_each_have_a_record(run, configured):  # noqa: F811
    configured(peer=entry("up::"))
    result = run([new_moc(), new_moc("Runs", beside=True, id_="S08")], "up:: [[Old]]\n")
    assert changes(result) == [] and causes(result) == [("add_relationship", "up::", rl.CAUSE_NOT_CONFIGURED)] * 2


@pytest.mark.parametrize("block", [{"parent": {"marker": "beside::"}}, {"peer": {"marker": "above::"}}])
def test_a_marker_from_the_profile_is_compared_too(block):
    found = relationships_of(block, "above::", "beside::")
    for marker in (found.parent_marker, found.peer_marker):
        assert rl.build(f"{marker} [[A]]\n", WALK, marker, add=["B"], config=found.config, next_id=lambda: "I01") == (
            None, rl.CAUSE_NOT_CONFIGURED)


@pytest.mark.parametrize("peer", ["Up::", "ups::", "u::"])
def test_markers_that_only_look_alike_are_two(run, configured, peer):  # noqa: F811
    configured(peer=entry(peer))
    assert changes(run([new_moc()], f"up:: [[Old]]\n{peer}\n")) == [
        line(peer, peer, f"{peer} [[Old]]"), line("up::", "up:: [[Old]]", "up:: [[Rest]]")]


@pytest.mark.parametrize("blank", ["", " ", None])
def test_a_blank_marker_does_not_take_the_other_line_along(run, configured, blank):  # noqa: F811
    configured(parent={**BLOCK["parent"], "marker": blank})
    assert changes(run([new_moc(beside=True)], "up:: [[Old]]\nrelated::\n")) == [
        line("related::", "related::", "related:: [[Rest]]")]
