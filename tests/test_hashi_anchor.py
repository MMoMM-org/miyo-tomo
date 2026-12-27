#!/usr/bin/env python3
# version: 0.1.4
"""test_hashi_anchor.py — lib/hashi_anchor.py, the Hashi 0.34.4 mirror /amend reads a note through (051 T1.1).

PRD F2-AC3, F2-AC4, F2-AC5 (missing / duplicate anchor, Hashi heading rules), F3-AC6, F3-AC7, F3-AC8
(draft findings), F5-AC1, F5-AC2 (fingerprint); SDD Implementation Examples (the traced Ikigai note, the
shared fingerprint vectors), ADR-2, ADR-6, ADR-7.

All data is synthetic.
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent
LIB_DIR = TESTS_DIR.parent / "tomo" / "scripts"
sys.path.insert(0, str(LIB_DIR))

from lib import hashi_anchor as ha  # noqa: E402

IKIGAI = ("---\n# a yaml comment\ntitle: Ikigai\n---\n# Ikigai\n## Hintergrund: Ikigai\nText A\n"
          "### Herkunft\nText B\n## Notizen\n")
IKIGAI_HEADINGS = [(4, 1, "Ikigai"), (5, 2, "Hintergrund: Ikigai"), (7, 3, "Herkunft"), (9, 2, "Notizen")]
VECTOR_NOTE = "# T\n\n## A\nx\n\n### s\ny\n## B\nz\n"


def crlf(text: str) -> str:
    return text.replace("\n", "\r\n")


def heading(text: str, wanted: str):
    located = ha.locate(text, wanted)
    assert located.status == "found", located
    return located.heading


# --- headings ----------------------------------------------------------------------------------

def test_headings_traced_ikigai_note_skips_frontmatter():
    assert ha.headings(IKIGAI) == IKIGAI_HEADINGS


def test_headings_skip_fenced_lines():
    assert ha.headings("# T\n```\n# not\n```\n## A\n") == [(0, 1, "T"), (4, 2, "A")]


def test_headings_keep_closing_hashes():
    assert ha.headings("## Woche ##\n") == [(0, 2, "Woche ##")]


def test_frontmatter_lines_are_not_blanked_before_the_fence_mask():
    # the ``` inside the frontmatter opens a fence; the one at line 4 closes it, so line 5 is a heading
    assert ha.headings("---\n```\n---\n# H\n```\n# K\n") == [(5, 1, "K")]


def test_frontmatter_needs_dashes_at_column_zero_as_hashi_trim_end():
    assert ha.headings("  ---\n# H\n---\n") == [(1, 1, "H")]


def test_frontmatter_delimiter_tolerates_trailing_whitespace():
    assert ha.headings("--- \n# yaml\n---\t\n# H\n") == [(3, 1, "H")]


def test_unclosed_frontmatter_is_body():
    assert ha.headings("---\n# H\n") == [(1, 1, "H")]


def test_crlf_note_has_the_headings_of_its_lf_twin():
    assert ha.headings(crlf(IKIGAI)) == IKIGAI_HEADINGS


# --- locate ------------------------------------------------------------------------------------

@pytest.mark.parametrize("text, marked", [
    ("---\na: 1\n---\nx\n```\ny\n```\nz", [0, 1, 2, 4, 5, 6]),
    ("x\n---\na: 1\n---", []),
    ("---\na: 1", []),
    ("---\n```\n---\nx\n```\ny", [0, 1, 2, 3, 4]),
    ("", []),
])
def test_non_body_mask_marks_frontmatter_and_fences(text, marked):
    for lines in (text.split("\n"), crlf(text).split("\n")):
        assert ha.non_body_mask(lines) == [index in marked for index in range(len(lines))]


def test_locate_found_returns_hashi_text():
    located = ha.locate(IKIGAI, "Hintergrund: Ikigai")
    assert (located.status, located.heading) == ("found", (5, 2, "Hintergrund: Ikigai"))


def test_locate_found_through_bare_keeps_hashi_text():
    located = ha.locate("## X ##\n", "X")
    assert (located.status, located.heading) == ("found", (0, 2, "X ##"))


def test_locate_ignores_frontmatter_comment_namesake():
    assert ha.locate(IKIGAI, "a yaml comment").status == "missing"


def test_locate_missing():
    located = ha.locate(IKIGAI, "Nirgends")
    assert (located.status, located.heading, located.occurrences) == ("missing", None, [])


def test_locate_duplicate_lists_every_occurrence():
    located = ha.locate(IKIGAI + "# Ikigai\n", "Ikigai")
    assert located.status == "duplicate"
    assert located.heading is None
    assert located.occurrences == [(4, 1, "Ikigai"), (10, 1, "Ikigai")]


def test_closing_hash_variant_counts_as_duplicate():
    located = ha.locate("## X\ntext\n## X ##\n", "X")
    assert located.status == "duplicate"
    assert located.occurrences == [(0, 2, "X"), (2, 2, "X ##")]


# --- section span and body ---------------------------------------------------------------------

def test_section_span_includes_sub_headings():
    assert ha.section_span(IKIGAI, (5, 2, "Hintergrund: Ikigai")) == (6, 9)
    assert ha.section_body(IKIGAI, (5, 2, "Hintergrund: Ikigai")) == "Text A\n### Herkunft\nText B"


def test_section_body_runs_to_eof_without_final_newline():
    assert ha.section_body("## A\nx\ny", (0, 2, "A")) == "x\ny"


def test_empty_section_body_is_empty_string():
    assert ha.section_body("## E\n## F\n", (0, 2, "E")) == ""


def test_section_span_rejects_a_heading_not_in_the_note():
    with pytest.raises(ValueError):
        ha.section_span(IKIGAI, (1, 1, "a yaml comment"))


# --- fingerprint (ADR-2 shared vectors) ---------------------------------------------------------

@pytest.mark.parametrize("note, wanted, digest", [
    (VECTOR_NOTE, "A", "34facf5e30e84d478fd73330747250878f91fd0b39e1e42c4548870494088249"),
    (VECTOR_NOTE, "B", "594e519ae499312b29433b7dd8a97ff068defcba9755b6d5d00e84c524d67b06"),
    ("## E\n## F\n", "E", "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"),
])
def test_fingerprint_shared_vectors(note, wanted, digest):
    assert ha.section_fingerprint(note, heading(note, wanted)) == digest


def test_fingerprint_crlf_note_hashes_like_its_lf_twin():
    note = crlf(VECTOR_NOTE)
    assert ha.section_fingerprint(note, heading(note, "A")) == \
        "34facf5e30e84d478fd73330747250878f91fd0b39e1e42c4548870494088249"


def test_fingerprint_does_not_split_on_unicode_line_breaks():
    note = "## A\nx\x85y\u2028z\n## B\n"
    expected = hashlib.sha256("x\x85y\u2028z".encode("utf-8")).hexdigest()
    assert ha.section_fingerprint(note, heading(note, "A")) == expected


def test_module_never_calls_str_splitlines():
    source = (LIB_DIR / "lib" / "hashi_anchor.py").read_text(encoding="utf-8")
    assert "splitlines(" not in source


# --- marked (ADR-7) ----------------------------------------------------------------------------

@pytest.mark.parametrize("marker", [
    "%% tomo-review 2026-W13 %%",
    "%% tomo:s1 2026-W13 %%",
    "%% /tomo:s1 2026-W13 %%",
])
def test_marked_section_holds_a_tomo_marker(marker):
    note = f"## A\ntext\n{marker}\n## B\nplain\n"
    assert ha.marked(note, (0, 2, "A")) is True
    assert ha.marked(note, (3, 2, "B")) is False


def test_marked_by_end_marker_alone_below_a_sub_heading():
    note = "## A\n%% tomo:s1 2026-W13 %%\n### S\nx\n%% /tomo:s1 2026-W13 %%\n## B\n"
    assert ha.marked(note, (2, 3, "S")) is True


def test_unmarked_section_with_lookalikes():
    note = "## A\n  %% tomo-review 2026-W13 %%\nsee %% tomo:x %%\n%%tomo-review%%\n"
    assert ha.marked(note, (0, 2, "A")) is False


# --- block_present -----------------------------------------------------------------------------

def test_block_present_finds_a_consecutive_run_anywhere():
    note = "# T\n## A\nfirst\nsecond\n## B\nthird\n"
    assert ha.block_present(note, "first\nsecond\n") is True
    assert ha.block_present(note, "\nsecond\n\n") is True
    assert ha.block_present(note, "first\nthird\n") is False


def test_block_present_in_a_crlf_note():
    note = crlf("# T\n## A\nfirst\nsecond\n")
    assert ha.block_present(note, "first\nsecond\n") is True
    assert ha.block_present(note, crlf("first\nsecond\n")) is True


def test_block_present_empty_content_is_false():
    assert ha.block_present("# T\n\n", "\n \n") is False


# --- draft findings ----------------------------------------------------------------------------

NOTE = "# T\n## Anker\nschon da Zeile\n## Weiter\n"


@pytest.mark.parametrize("content, check, line", [
    ("  \n\n", "blank", 1),
    ("schon da Zeile\n", "already-present", 1),
    ("Geheimwort eins\n## Geheimkopf\n", "heading-level", 2),
    ("Geheimwort eins\n# Geheimkopf\n", "heading-level", 2),
    ("Geheimwort eins\n```\nGeheimcode\n", "open-fence", 2),
    ("Geheimwort <% tp.date.now() %>\n", "templater", 1),
    ("Geheimwort\nzwei <% offen\n", "templater", 2),
])
def test_draft_findings_one_finding_per_class(content, check, line):
    findings = ha.draft_findings(content, 2, NOTE)
    assert [f["check"] for f in findings] == [check]
    finding = findings[0]
    assert finding["status"] == "FAIL"
    assert set(finding) == {"check", "status", "detail", "fix"}
    assert check in finding["detail"] and f"line {line}" in finding["detail"]
    for word in ("Geheim", "schon da", "tp.date"):
        assert word not in finding["detail"]
        assert word not in finding["fix"]


@pytest.mark.parametrize("content", [
    "Neuer Text\n",
    "Neuer Text\n### Unterpunkt\n",
    "```\n## im Code\n```\n",
])
def test_draft_findings_clean_text_has_none(content):
    assert ha.draft_findings(content, 2, NOTE) == []


def test_draft_heading_in_crlf_draft_is_seen():
    assert [f["check"] for f in ha.draft_findings("x\r\n## Kopf\r\n", 2, NOTE)] == ["heading-level"]


def test_draft_closed_fence_is_clean_and_unclosed_fence_names_its_opener():
    assert ha.draft_findings("```\na\n```\n", 2, NOTE) == []
    findings = ha.draft_findings("```\na\n```\nb\n~~~\nc\n", 2, NOTE)
    assert [f["check"] for f in findings] == ["open-fence"]
    assert "line 5" in findings[0]["detail"]


def test_already_present_matches_whole_lines_not_substrings():
    note = "# T\n## A\nIm Jahr 2026\n"
    assert ha.draft_findings("Ja\n", 2, note) == []
    whole = ha.draft_findings("Ja\n", 2, note + "Ja\n")
    assert [f["check"] for f in whole] == ["already-present"]


@pytest.mark.parametrize("content, line", [
    ("```\na\n```\n```\nb\n", 4),
    ("```\n```\n```\nb\n", 3),
])
def test_open_fence_after_an_adjacent_closed_block_names_the_last_opener(content, line):
    findings = ha.draft_findings(content, 2, NOTE)
    assert [f["check"] for f in findings] == ["open-fence"]
    assert f"line {line}" in findings[0]["detail"]


# --- the shared whitespace rule (T1.F) ---------------------------------------------------------

def test_block_present_drops_bom_lines_as_blank():
    assert ha.block_present("# T\na\n", "\ufeff\na\n\ufeff") is True


def test_block_present_keeps_an_x1c_line_as_text():
    assert ha.block_present("# T\na\n", "\x1c\na") is False


@pytest.mark.parametrize("content, blank", [
    ("\ufeff\n", True),
    ("\ufeff \u3000\n\n", True),
    ("\x1c\n", False),
    ("\x1f\x1e\n", False),
])
def test_blank_draft_follows_javascript_whitespace(content, blank):
    checks = [f["check"] for f in ha.draft_findings(content, 2, NOTE)]
    assert ("blank" in checks) is blank


@pytest.mark.parametrize("line, blank", [
    ("", True), (" \t", True), ("\ufeff", True), ("\u2028", True),
    ("\x1c", False), ("\x1d\x1e\x1f", False), ("x", False),
])
def test_is_blank_uses_javascript_whitespace(line, blank):
    assert ha.is_blank(line) is blank
