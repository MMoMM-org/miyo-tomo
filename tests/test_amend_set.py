#!/usr/bin/env python3
# version: 0.1.2
"""test_amend_set.py — Behavioural tests for lib.amend_set (spec 051 T1.3).

Covers what one /amend draft delivers (SDD Internal API Changes, User Interface & UX, ADR-2, ADR-4):
- one action I01 on a heading anchor; insert placement inside|before, never after; the blank line rule
- replace carries expected_section_sha256 = hashi_anchor.section_fingerprint; a stale stage refuses
- the envelope reads schema_version from the schema and names the md peer
- the readable file: tomo.sources == [], no old text, no fingerprint, a "view" line
- the approval view: header, diff fence with +/-/context lines, the subsection notice for replace
- edge notes: CRLF, an empty section, no final newline; CRLF/LF/no-newline drafts give one result
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest
import yaml

SCRIPTS_DIR = Path(__file__).parent.parent / "tomo" / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from lib import amend_set, hashi_anchor  # noqa: E402
from lib.amend_meta import AmendMeta  # noqa: E402
from lib.wire_version import wire_schema_version  # noqa: E402

STEM = "2026-12-21_101500"
TARGET = "Atlas/Notes/Project Alpha.md"
OLD_LINE = "Old decision text that must stay in the note"
NOTE = (
    "---\n"
    "title: Project Alpha\n"
    "---\n"
    "# Project Alpha\n"
    "\n"
    "## Decisions\n"
    f"{OLD_LINE}\n"
    "\n"
    "### Detail\n"
    "Sub detail line\n"
    "\n"
    "## Next steps\n"
    "Call Bob\n"
)
NEW_BLOCK = "New paragraph one\nNew paragraph two\n"


def _heading(note: str, anchor: str):
    return hashi_anchor.locate(note, anchor).heading


def _meta(kind: str = "insert", placement: str | None = "inside", anchor: str = "Decisions",
          note: str = NOTE, **overrides) -> AmendMeta:
    values = dict(
        stem=STEM, run_id="2026-12-21T10-15-00Z-abc123", created="2026-12-21T10:15:00Z",
        generated="2026-12-21T10:15:00Z", inbox="100 Inbox/", target=TARGET, anchor=anchor,
        anchor_level=2, kind=kind, placement=placement, note_sha256="a" * 64,
        section_sha256=hashi_anchor.section_fingerprint(note, _heading(note, anchor)),
        profile="miyo",
    )
    values.update(overrides)
    return AmendMeta(**values)


def _tomo(md: str) -> dict:
    front = md.split("---\n", 2)[1]
    return yaml.safe_load(front)["tomo"]


# --- action -----------------------------------------------------------------------------------


@pytest.mark.parametrize("placement", ["inside", "before"])
def test_insert_is_one_heading_action_with_its_placement(placement):
    action = amend_set.build_action(_meta(placement=placement), NEW_BLOCK, NOTE)
    assert action["id"] == "I01"
    assert action["action"] == "insert_under_marker"
    assert action["target_path"] == TARGET
    assert action["anchor"] == {"type": "heading", "value": "Decisions"}
    assert action["placement"] == placement
    assert "expected_section_sha256" not in action


def test_insert_never_after():
    with pytest.raises(ValueError):
        amend_set.build_action(_meta(placement="after"), NEW_BLOCK, NOTE)


@pytest.mark.parametrize("placement", ["inside", "before"])
def test_insert_content_ends_in_a_blank_line(placement):
    action = amend_set.build_action(_meta(placement=placement), NEW_BLOCK, NOTE)
    assert action["content"] == "New paragraph one\nNew paragraph two\n"


def test_insert_trims_trailing_blank_draft_lines_to_one_blank_line():
    meta = _meta(anchor="Next steps")
    action = amend_set.build_action(meta, "Tail line\n\n\n", NOTE)
    assert action["content"] == "Tail line\n"


@pytest.mark.parametrize("lines,point,expected", [
    (["a", "", "## b"], 1, False),      # the note has a blank line at the insertion point
    (["a", " \t", "## b"], 1, False),   # JavaScript whitespace counts as blank
    (["a", "## b"], 1, True),           # a heading follows: the block would glue to it
    (["a"], 1, True),                   # end of file
])
def test_needs_blank_after_rule(lines, point, expected):
    assert amend_set.needs_blank_after(lines, point) is expected


def test_replace_carries_the_section_fingerprint():
    meta = _meta(kind="replace", placement=None)
    action = amend_set.build_action(meta, NEW_BLOCK, NOTE)
    assert action["action"] == "replace_section"
    assert action["expected_section_sha256"] == hashi_anchor.section_fingerprint(
        NOTE, _heading(NOTE, "Decisions"))
    assert "placement" not in action


def test_replace_refuses_a_stage_fingerprint_that_does_not_match_the_note():
    meta = _meta(kind="replace", placement=None, section_sha256="b" * 64)
    with pytest.raises(ValueError):
        amend_set.build_action(meta, NEW_BLOCK, NOTE)


@pytest.mark.parametrize("anchor", ["Nowhere", "Twice"])
def test_a_missing_or_duplicate_anchor_refuses(anchor):
    note = NOTE + "## Twice\nx\n## Twice\ny\n"
    meta = _meta(anchor="Decisions", note=note)
    meta.anchor = anchor
    with pytest.raises(ValueError):
        amend_set.build_action(meta, NEW_BLOCK, note)


# --- envelope ---------------------------------------------------------------------------------


def test_set_envelope_reads_the_schema_version_and_names_the_md_peer():
    doc = amend_set.build_set(_meta(), NEW_BLOCK, NOTE)
    assert doc["schema_version"] == wire_schema_version("instructions.schema.json")
    assert doc["md_peer"] == f"{STEM}_instructions"
    assert doc["type"] == "tomo-instructions"
    assert doc["generated"] == "2026-12-21T10:15:00Z"
    assert doc["profile"] == "miyo"
    assert [a["id"] for a in doc["actions"]] == ["I01"]


# --- readable file ----------------------------------------------------------------------------


def _readable(kind: str, placement: str | None) -> str:
    meta = _meta(kind=kind, placement=placement)
    return amend_set.render_readable(meta, amend_set.build_set(meta, NEW_BLOCK, NOTE)["actions"])


@pytest.mark.parametrize("kind,placement", [("insert", "inside"), ("insert", "before"),
                                            ("replace", None)])
def test_readable_file_names_no_source(kind, placement):
    md = _readable(kind, placement)
    block = _tomo(md)
    assert block["sources"] == []
    assert block["doc_type"] == "instructions"
    assert block["state"] == "pending-apply"
    assert block["updated_at"] == "2026-12-21T10:15:00Z"
    assert TARGET not in str(block)


@pytest.mark.parametrize("kind,placement", [("insert", "inside"), ("replace", None)])
def test_readable_file_holds_no_old_text_and_no_fingerprint(kind, placement):
    md = _readable(kind, placement)
    assert OLD_LINE not in md
    assert "Sub detail line" not in md
    assert _meta().section_sha256 not in md


def test_readable_file_says_it_is_a_view():
    md = _readable("insert", "inside")
    assert md.count(amend_set.VIEW_LINE) == 1
    body = md.split("# Instructions\n", 1)[1]
    assert body.lstrip("\n").startswith(amend_set.VIEW_LINE)


# --- approval view ----------------------------------------------------------------------------


def _fence_split(view: str) -> tuple[str, list[str], list[str]]:
    """The view's opening fence (without ``diff``), the fenced body and the lines after the fence."""
    lines = view.split("\n")
    start = next(i for i, line in enumerate(lines) if line.startswith("`") and line.endswith("diff"))
    fence = lines[start][:-len("diff")]
    end = lines.index(fence, start + 1)
    return fence, lines[start + 1:end], lines[end + 1:]


def _fence(view: str) -> list[str]:
    return _fence_split(view)[1]


def _longest_backtick_run(lines: list[str]) -> int:
    return max((len(run) for line in lines for run in re.findall("`+", line)), default=0)


def test_view_header_names_target_heading_placement_and_inbox_files():
    view = amend_set.render_view(_meta(), NEW_BLOCK, NOTE)
    header = view.split("\n", 1)[0]
    assert TARGET in header
    assert "Decisions" in header
    assert "end of section" in header
    assert f"{STEM}_instructions.json" in header and f"{STEM}_instructions.md" in header
    assert " · " in header


def test_view_before_names_above_the_heading():
    view = amend_set.render_view(_meta(placement="before"), NEW_BLOCK, NOTE)
    assert "above the heading" in view.split("\n", 1)[0]


def test_view_inside_adds_the_block_at_the_section_end():
    lines = _fence(amend_set.render_view(_meta(), NEW_BLOCK, NOTE))
    assert lines[0] == "  ## Decisions"
    assert f"  {OLD_LINE}" in lines
    assert "  Sub detail line" in lines
    assert lines[-4:] == ["+ New paragraph one", "+ New paragraph two", "+", "  ## Next steps"]
    assert not any(line.startswith("- ") for line in lines)


def test_view_before_adds_the_block_above_the_heading():
    lines = _fence(amend_set.render_view(_meta(placement="before"), NEW_BLOCK, NOTE))
    assert lines[:4] == ["+ New paragraph one", "+ New paragraph two", "+", "  ## Decisions"]
    assert lines[-1] == "  ## Next steps"


def test_view_replace_marks_removed_and_new_lines_and_the_subsection_rule():
    view = amend_set.render_view(_meta(kind="replace", placement=None), NEW_BLOCK, NOTE)
    lines = _fence(view)
    assert lines[0] == "  ## Decisions"
    assert f"- {OLD_LINE}" in lines
    assert "- ### Detail" in lines and "- Sub detail line" in lines
    assert "+ New paragraph one" in lines and "+ New paragraph two" in lines
    assert lines[-1] == "  ## Next steps"
    assert view.count(amend_set.SUBSECTION_NOTICE) == 1
    assert amend_set.SUBSECTION_NOTICE == "Subsections under this heading are replaced too."


def test_view_insert_has_no_subsection_notice():
    view = amend_set.render_view(_meta(), NEW_BLOCK, NOTE)
    assert amend_set.SUBSECTION_NOTICE not in view


# --- edge notes -------------------------------------------------------------------------------


CRLF_NOTE = "## A\r\nx\r\n\r\n## B\r\ny\r\n"
EMPTY_NOTE = "## A\n## B\ny\n"
NO_NEWLINE_NOTE = "## A\nx"
EDGE_CASES = [(kind, placement) for kind, placement in
              [("insert", "inside"), ("insert", "before"), ("replace", None)]]


def _edge_meta(note: str, kind: str, placement: str | None) -> AmendMeta:
    return _meta(kind=kind, placement=placement, anchor="A", note=note)


def _view_lines(note: str, kind: str, placement: str | None, content: str = "new") -> list[str]:
    return _fence(amend_set.render_view(_edge_meta(note, kind, placement), content, note))


@pytest.mark.parametrize("kind,placement", EDGE_CASES)
def test_crlf_note_gives_lf_content_and_diff(kind, placement):
    action = amend_set.build_action(_edge_meta(CRLF_NOTE, kind, placement), "new", CRLF_NOTE)
    assert "\r" not in action["content"]
    lines = _view_lines(CRLF_NOTE, kind, placement)
    assert not any("\r" in line for line in lines)
    assert "  ## A" in lines and "  ## B" in lines


def test_crlf_note_replace_carries_hashi_fingerprint_and_shows_old_lines():
    meta = _edge_meta(CRLF_NOTE, "replace", None)
    action = amend_set.build_action(meta, "new", CRLF_NOTE)
    assert action["expected_section_sha256"] == hashi_anchor.section_fingerprint(
        CRLF_NOTE, _heading(CRLF_NOTE, "A"))
    assert _view_lines(CRLF_NOTE, "replace", None) == ["  ## A", "- x", "-", "+ new", "+", "  ## B"]


@pytest.mark.parametrize("kind,placement,expected", [
    ("insert", "inside", ["  ## A", "+ new", "+", "  ## B"]),
    ("insert", "before", ["+ new", "+", "  ## A", "  ## B"]),
    ("replace", None, ["  ## A", "+ new", "+", "  ## B"]),
])
def test_empty_section(kind, placement, expected):
    action = amend_set.build_action(_edge_meta(EMPTY_NOTE, kind, placement), "new", EMPTY_NOTE)
    assert action["content"] == "new\n"
    assert _view_lines(EMPTY_NOTE, kind, placement) == expected


def test_empty_section_replace_carries_the_empty_fingerprint():
    action = amend_set.build_action(_edge_meta(EMPTY_NOTE, "replace", None), "new", EMPTY_NOTE)
    assert action["expected_section_sha256"] == hashi_anchor.section_fingerprint(
        EMPTY_NOTE, _heading(EMPTY_NOTE, "A"))


def test_note_without_final_newline_inside():
    action = amend_set.build_action(_edge_meta(NO_NEWLINE_NOTE, "insert", "inside"), "new", NO_NEWLINE_NOTE)
    assert action["content"] == "new\n"
    assert _view_lines(NO_NEWLINE_NOTE, "insert", "inside") == ["  ## A", "  x", "+ new", "+"]


@pytest.mark.parametrize("note", [NOTE, CRLF_NOTE, EMPTY_NOTE, NO_NEWLINE_NOTE],
                         ids=["lf", "crlf", "empty-section", "no-final-newline"])
@pytest.mark.parametrize("kind,placement", EDGE_CASES)
def test_draft_line_endings_give_one_result(note, kind, placement):
    anchor = "Decisions" if note is NOTE else "A"
    meta = _meta(kind=kind, placement=placement, anchor=anchor, note=note)
    actions = [amend_set.build_action(meta, draft, note) for draft in ("new", "new\r\n", "new\n")]
    views = [amend_set.render_view(meta, draft, note) for draft in ("new", "new\r\n", "new\n")]
    assert actions[0] == actions[1] == actions[2]
    assert views[0] == views[1] == views[2]


# --- fence length and the shared whitespace rule (T1.F) -----------------------------------------

FENCED_NOTE = "## A\nBefore\n```python\nprint(1)\n```\nAfter\n## B\ny\n"
LONG_RUN_NOTE = "## A\n````\nliteral ``` inside\n````\n## B\ny\n"


@pytest.mark.parametrize("note,kind,placement", [
    (FENCED_NOTE, "replace", None),
    (LONG_RUN_NOTE, "insert", "inside"),
], ids=["three-backtick-block", "four-backtick-run"])
def test_view_fence_outlasts_every_backtick_run_in_the_section(note, kind, placement):
    view = amend_set.render_view(_edge_meta(note, kind, placement), "new", note)
    fence, body, after = _fence_split(view)
    assert set(fence) == {"`"}
    assert view.count(f"{fence}diff\n") == 1
    assert len(fence) > _longest_backtick_run(body)
    assert not any(line.lstrip(" ").startswith(fence) for line in body)
    assert not any(line.startswith(fence) for line in after)
    assert any("```" in line for line in body)


@pytest.mark.parametrize("draft,expected", [
    ("\ufeff\nnew\n\ufeff\n", "new\n"),        # U+FEFF is JavaScript whitespace: a blank line
    ("\x1c\nnew\n", "\x1c\nnew\n"),           # U+001C is not: the line stays in the block
], ids=["bom-line-is-blank", "x1c-line-is-text"])
def test_insert_block_trims_blank_lines_by_javascript_whitespace(draft, expected):
    action = amend_set.build_action(_edge_meta(EMPTY_NOTE, "insert", "inside"), draft, EMPTY_NOTE)
    assert action["content"] == expected


@pytest.mark.parametrize("draft", ["\ufeff\nnew\n\ufeff\n", "\x1c\nnew\n", " \t\nnew\n\n", "new"])
def test_presence_check_reads_the_block_that_is_emitted(draft):
    action = amend_set.build_action(_edge_meta(EMPTY_NOTE, "insert", "inside"), draft, EMPTY_NOTE)
    emitted = action["content"].split("\n")[:-1]
    assert hashi_anchor.block_lines(draft) == emitted
