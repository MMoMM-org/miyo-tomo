#!/usr/bin/env python3
# version: 0.1.0
"""test_052_readable_file.py — what instructions.md says is what the set does (052 T4.5).

PRD F2-AC1; SDD "User Interface & UX". A user who applies the changes by hand has only these sentences: a value that is
replaced is named, a step is promised only when the set holds it, and note text keeps its backticks. Where a MOC entry
goes is followed word by word in `test_052_moc_entries_by_hand.py`.

All data is synthetic; every file goes to tmp_path.
"""
from __future__ import annotations

import re

import pytest

from test_052_certain_deletions_pass2 import pass2  # noqa: F401
from test_052_one_entry_per_note import build, note  # noqa: F401
from test_052_relationship_producers import new_moc
from test_052_withdrawal_and_coverage import MOC_ITEM, WALK, trackers, vault  # noqa: F401

from lib.doc_frontmatter import build_tomo_block, merge_tomo_block_into_markdown, without_tomo_block  # noqa: E402
from lib.kado_client import KadoError  # noqa: E402
from lib.render_helpers import code_span  # noqa: E402
from lib.render_md import _render_action_md  # noqa: E402
from lib.render_new_sections import supporting_items_lines  # noqa: E402
from lib.render_resolve import resolve_section_names  # noqa: E402


# ── A tracker that replaces a value ──────────────────────────────────────────
# Where the line is and how it reads is followed word by word in test_052_tracker_by_hand.py.


@pytest.mark.parametrize("current,words", [
    ("7", "**If its value is not** `7`, change nothing: it was changed after Tomo read the note.\n- **Replace the value.**"),
    ("`c`", "**If its value is not** `` `c` ``, change nothing: it was changed after Tomo read the note.\n- **Replace the value.**"),
    ("", "**If it has a value already**, change nothing (spaces are no value): it was entered after Tomo read the note.\n- **Add the value.**")])
def test_a_tracker_names_the_value_of_the_suggestions(pass2, current, words):  # noqa: F811
    days = trackers(("Sleep", "6"))
    days[0]["trackers"][0]["current_value"] = current
    result = pass2([], days, notes={"Calendar/301 Daily/2026-12-27.md": f"Sleep:: {current}\n"})
    assert [a["expected_value"] for a in result.doc["actions"] if a["action"] == "update_tracker"] == [current]
    assert f"- {words} The tracker then reads:\n  `Sleep:: 6`\n" in result.md


# ── The notes of a new MOC ───────────────────────────────────────────────────

def supporting(result):
    return re.findall(r"^- \*\*Supporting items:\*\* .*$", result.md, re.M)


NOTES = [note("S01", "Dreams", mocs=("Rest",), anchor=None), note("S02", "Naps", mocs=("Rest",), anchor=None)]
MOC_OF_TWO = {**MOC_ITEM, "supporting_items": "S01, S02"}


def test_the_notes_of_a_new_moc_are_links_with_a_step_each(build):  # noqa: F811
    result = build([MOC_OF_TWO, *NOTES])
    assert supporting(result) == ["- **Supporting items:** [[Dreams]], [[Naps]] (a step below adds the link to each of them)"]
    for title in ("Dreams", "Naps"):
        assert f"Add link to [[Rest]] — {title}\n" in result.md


def test_a_note_that_is_not_filed_is_not_promised(build):  # noqa: F811
    result = build([MOC_OF_TWO, *NOTES], taken=["Atlas/202 Notes/Dreams.md"])
    assert supporting(result) == ["- **Supporting items:** [[Naps]] (a step below adds the link to each of them)"]
    assert "Add link to [[Rest]] — Dreams" not in result.md


def test_without_an_entry_nothing_is_promised(build):  # noqa: F811
    result = build([{**MOC_ITEM, "supporting_items": "S01"}, NOTES[0]], taken=["Atlas/202 Notes/Dreams.md"])
    assert "### I01 — Create MOC: Rest" in result.md and supporting(result) == []


def test_a_note_that_is_entered_twice_is_named_once():
    link = {"action": "link_to_moc", "target_moc_path": "A.md", "line_to_add": "- [[Dreams]]"}
    assert supporting_items_lines({"supporting_items": "S01, S02", "destination": "A.md"}, [link, link]) == [
        "- **Supporting items:** [[Dreams]] (a step below adds the link to each of them)"]
    assert supporting_items_lines({"supporting_items": ["Walk", "Walk"]}, []) == ["- **Supporting items:** [[Walk]]"]


def test_the_entries_of_another_moc_are_not_named(build):  # noqa: F811
    both = note("S01", "Dreams", mocs=("Rest", "Nights"), anchor=None)
    result = build([{**MOC_ITEM, "supporting_items": "S01"}, both, note("S02", "Naps", anchor=None)])
    assert supporting(result) == ["- **Supporting items:** [[Dreams]] (a step below adds the link to each of them)"]


def test_the_members_of_a_proposed_moc_stand_in_its_text_already(pass2):  # noqa: F811
    """/moc-propose writes the links into the new MOC itself: there is no step for them."""
    result = pass2([new_moc(members=("Walk", "Swim"))], notes={WALK: "# Walk\nup::\nrelated::\n", "Atlas/202 Notes/Swim.md": "# Swim\nup::\n"})
    assert supporting(result) == ["- **Supporting items:** [[Walk]], [[Swim]]"]
    assert "link_to_moc" not in result.md and "['" not in result.md


# ── Note text with backticks ─────────────────────────────────────────────────

ODD = "a `b` ``c`"
KINDS = [
    ("link_to_moc", {"line_to_add": ODD, "target_moc_path": f"{ODD}.md", "anchor": {"type": "callout", "value": f"[!x] {ODD}"}},
     ["- **Path:** {.md}", "- **Anchor:** {[!x] } (callout", "- **Add this line:** {}"]),
    ("link_to_moc", {"line_to_add": ODD, "target_moc_path": f"{ODD}.md", "anchor": {"type": "line", "value": ODD}, "new_section": "S"},
     ["- **Add this line:** {}"]),
    ("add_relationship", {"target_moc_path": f"{ODD}.md", "marker": "up::", "line": ODD}, ["- **Path:** {.md}", "- **Replace marker line with:** {}"]),
    ("add_relationship", {"target_moc_path": "x.md", "marker": ODD, "line": "x", "expected_line": f"{ODD}d"},
     ["- **Marker:** {}", "begins with {}. A", "- **If it does not read** ```a `b` ``c`d```, change"]),
    ("insert_under_marker", {"target_path": "x.md", "anchor": {"type": "heading", "value": "A"}, "content": "x", "expected_absent_marker": ODD}, ["begins with {} by now**"]),
    ("update_log_link", {"section": ODD, "target_stem": "x"}, ["- **Section:** {## }"]),
    ("update_log_entry", {"section": ODD, "content": "x"}, ["- **Section:** {## }"]),
    ("edit_note_text", {"path": "x.md", "match": ODD, "replace": f"{ODD}d"}, ["- **Match:** {} (first", "- **Replace with:** "]),
    ("resolve_dead_link", {"path": "x.md", "target": "t", "replace": ODD}, ["- **Repoint to:** {} (display"]),
    ("resolve_dead_link", {"path": "x.md", "target": ODD}, ["from {[[]]}, keep"]),
    ("remove_up_link", {"path": "x.md", "link": ODD}, ["- **Link to remove:** {[[]]} (from"]),
    ("move_note", {"source": f"{ODD}.md", "destination": f"{ODD}.md"}, ["- **From:** {.md}", "- **To:** {.md}"]),
    ("move_asset", {"source": f"{ODD}.md", "destination": f"{ODD}.md"}, ["- **From:** {.md}", "- **To:** {.md}"]),
    ("create_moc", {"source": f"{ODD}.md", "destination": f"{ODD}.md"}, ["- **From:** {.md}", "- **To:** {.md}"]),
]


def filled(text):
    """``{pre}`` as the code span of ``pre`` and the odd text; what belongs behind it comes behind."""
    def span(found):
        inner = found.group(1)
        whole = {".md": f"{ODD}.md", "[[]]": f"[[{ODD}]]"}.get(inner, f"{inner}{ODD}")
        return code_span(whole)
    return re.sub(r"\{(.*?)\}", span, text)


@pytest.mark.parametrize("kind,fields,lines", KINDS, ids=[f"{k[0]}-{n}" for n, k in enumerate(KINDS)])
def test_note_text_keeps_its_backticks(kind, fields, lines):
    text = _render_action_md({"id": "I01", "action": kind, "placement": "after", **fields}, {})
    for line in lines:
        assert filled(line) in text, text


def test_a_property_keeps_its_backticks():
    text = _render_action_md({"id": "I01", "action": "edit_frontmatter", "path": "x.md", "property": "up", "operation": "set",
                              "value": "a `b`", "expected": "`c`"}, {})
    assert '- **Change:** set to ``"a `b`"``' in text and '- **Guard:** current value must equal ``"`c`"``' in text


# ── The text of a new MOC ────────────────────────────────────────────────────

BLOCK = build_tomo_block("rendered-note", "pending-move", "2026-12-28-090000-ef56")


@pytest.mark.parametrize("text", ["---\ntags:\n  - a\n\nup: x\n---\n# N\n", "---\ntags: [a]\n---\ntomo: x\n"])
def test_without_the_block_the_note_is_as_it_was_rendered(text):
    assert without_tomo_block(merge_tomo_block_into_markdown(text, BLOCK)) == text


def test_a_note_without_properties_keeps_the_empty_ones():
    """As Hashi's `stripTomoFrontmatter`: it takes the block out and leaves the two fences."""
    assert without_tomo_block(merge_tomo_block_into_markdown("# N\n", BLOCK)) == "---\n\n---\n# N\n"


@pytest.mark.parametrize("text", ["", "# N\ntomo: x\n", "---\ntomo:\n  a: b\n", "---\ntitle: x\n---\n"])
def test_a_text_without_a_block_stays(text):
    assert without_tomo_block(text) == text


@pytest.mark.parametrize("staged", [None, b"\xff\xfe"], ids=["missing", "no text"])
def test_a_new_moc_that_cannot_be_read_leaves_the_entry_open(tmp_path, staged):
    class Kado:
        def read_note(self, path):
            if path == "N.md":
                raise KadoError("not found")
            return {"content": "# {{title}}\n\n{{body}}\n"}
    if staged is not None:
        (tmp_path / "n.md").write_bytes(staged)
    create = {"id": "I1", "action": "create_moc", "destination": "N.md", "template": "X/t_moc", "rendered_file": "n.md"}
    entry = {"id": "I2", "action": "link_to_moc", "target_moc_path": "N.md", "placement": "after", "line_to_add": "- [[a]]",
             "anchor": {"type": "callout", "value": None}}
    assert resolve_section_names([create, entry], Kado(), ["blocks"], tmp_path) == 0
    assert entry["anchor"]["value"] is None
