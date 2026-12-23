#!/usr/bin/env python3
# version: 0.1.1
"""test_051_t3_5_ambiguous_anchors.py — no Tomo producer emits a heading anchor Hashi resolves as ambiguous (051 T3.5).

SDD "Known Technical Issues": Hashi 0.34.4+ fails `insert_under_marker` and `replace_section` with
`ambiguous anchor: heading '<text>' occurs N times` when the anchor's EXACT text is the text of more than one
heading (any level; fenced and frontmatter lines skipped; one trailing `\\r` ignored; closing hashes kept).
Mechanisms pinned, per producer, each on a target note that holds the anchor heading twice:

- `hashi_anchor.occurrences` counts as Hashi counts: exact text, frontmatter and fences skipped, CRLF seen,
  `## X` and `## X ##` two different texts;
- tag handlers (`suggestions-reducer.annotate_tag_handler_group_guards`, the producer's marker guard): a marker
  heading twice -> guard `marker_ambiguous`, the block renders without an Approve box, Pass 2 emits nothing; a
  marker Hashi does not see (fenced, frontmatter only) -> `marker_missing`;
- /review "Tomo Review" insert (`review_actions`): the anchor heading twice -> `place-ambiguous`, no action;
  `## X` + `## X ##` is no refusal; an anchor Hashi does not see -> `place-missing`;
- /review "Tomo Review" replace: another heading with the text of the heading above the marker, earlier or
  later -> `user-heading-collision`; the heading above the marker must be one both Hashi and
  `review_hashi_text` (which the off-limits gate reads) see at the same line, else `place-missing`: a CRLF
  heading above the marker is never replaced, so no replace lands in an off-limits section the gate missed;
- /review mapped sections (`review_section_plan`): the duplicate count is Hashi's, so a CRLF twin stops
  `section-ambiguous` (also for the sub-heading an `end` insert anchors on) and a frontmatter `#` line no longer
  makes a false stop;
- `place-ambiguous` refuses the delivery, and the Pass 2 reference tells the user what it means.

All data is synthetic.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TESTS_DIR.parent
sys.path.insert(0, str(REPO_ROOT / "tomo" / "scripts"))
sys.path.insert(0, str(TESTS_DIR))

from lib import hashi_anchor  # noqa: E402
from lib import review_actions as ra  # noqa: E402
from lib import review_delivery  # noqa: E402
from test_review_instructions import HEADING, MARKER, OWN, PERIOD, plan, setup  # noqa: E402
from test_review_section_plan import plan as section_plan  # noqa: E402
from test_review_section_plan import row  # noqa: E402
from test_tag_handler_group_guards import (  # noqa: E402
    FakeKado,
    _approved_then_actions,
    _group,
    annotate_tag_handler_group_guards,
    group_id,
    parse_tag_handler_groups,
    render_tag_handler_group,
    render_tag_handler_updates_block,
)

PASS2 = REPO_ROOT / "tomo" / "dot_claude" / "skills" / "periodic-review" / "reference" / "pass2.md"
TARGET = "Efforts/400 On/Tomo Dev Log.md"
FM = "---\ntype: dev-log\n---\n\n# Tomo Dev Log\n\n"


# ---------------------------------------------------------------- the count Hashi fails on

def test_occurrences_counts_the_exact_text_as_hashi_does():
    note = "## X\na\n### X\nb\n## X ##\nc\n"
    assert hashi_anchor.occurrences(note, "X") == 2                  # any level, exact text
    assert hashi_anchor.occurrences(note, "X ##") == 1               # closing hashes kept
    assert hashi_anchor.occurrences(note, "Y") == 0


def test_occurrences_skips_fences_and_frontmatter_and_sees_crlf():
    assert hashi_anchor.occurrences("---\n# X\n---\n## X\n", "X") == 1
    assert hashi_anchor.occurrences("## X\n```\n## X\n```\n", "X") == 1
    assert hashi_anchor.occurrences("## X\r\n## X\n", "X") == 2


# ---------------------------------------------------------------- tag handlers

def _guarded(content: str) -> dict:
    g = _group(target_path=TARGET)
    annotate_tag_handler_group_guards([g], FakeKado({TARGET: content}))
    return g


def test_a_marker_heading_twice_is_marker_ambiguous_and_never_approvable():
    g = _guarded(FM + "## Captures\n- a\n\n## Captures\n- b\n")
    assert g["guard"] == "marker_ambiguous"
    block = render_tag_handler_group(g)
    assert "- [x] Approve" not in block and "- [ ] Approve" not in block
    assert "**Marker appears more than once** — a heading with the text `Captures` occurs more than once" in block
    assert group_id(g) not in parse_tag_handler_groups(render_tag_handler_updates_block([g]))
    assert _approved_then_actions([g]) == []


def test_a_marker_twin_at_another_level_is_ambiguous_too():
    assert _guarded(FM + "## Captures\n- a\n\n### Captures\n- b\n")["guard"] == "marker_ambiguous"


def test_the_ambiguous_guard_is_tallied():
    g = _group(target_path=TARGET)
    tally = annotate_tag_handler_group_guards([g], FakeKado({TARGET: FM + "## Captures\n## Captures\n"}))
    assert tally["marker_ambiguous"] == 1 and tally["ok"] == 0


def test_a_marker_hashi_does_not_see_is_marker_missing():
    assert _guarded(FM + "```\n## Captures\n```\n")["guard"] == "marker_missing"
    assert _guarded("---\n## Captures\n---\n# Tomo Dev Log\n")["guard"] == "marker_missing"


def test_a_single_marker_stays_ok():
    g = _guarded(FM + "## Captures\n- a\n")
    assert g["guard"] == "ok"
    assert len(_approved_then_actions([g])) == 1


# ---------------------------------------------------------------- /review: the "Tomo Review" insert

def test_the_configured_anchor_twice_is_place_ambiguous_with_no_action():
    note = f"# {PERIOD}\n\n## {OWN}\nerste\n\n## {OWN}\nzweite\n"
    p = plan(target_text=note)
    assert p.problems == [ra.PLACE_AMBIGUOUS] and p.actions == []
    assert ra.PLACE_AMBIGUOUS == "place-ambiguous"
    assert p.headings == [PERIOD, OWN, OWN]


def test_the_anchor_and_its_closing_hash_twin_are_no_refusal():
    note = f"# {PERIOD}\n\n## {OWN}\nerste\n\n## {OWN} ##\nzweite\n"
    p = plan(target_text=note)
    assert p.problems == []
    [action] = [a for a in p.actions if a["action"] == "insert_under_marker"]
    assert action["anchor"] == {"type": "heading", "value": OWN}
    assert hashi_anchor.occurrences(note, OWN) == 1


def test_an_anchor_only_the_frontmatter_holds_is_place_missing():
    note = f"---\n# {OWN}\n---\n# {PERIOD}\n\n## Woche\ntext\n"
    p = plan(target_text=note)
    assert p.problems == [ra.PLACE_MISSING] and p.actions == []


def test_place_ambiguous_refuses_the_delivery():
    assert ra.PLACE_AMBIGUOUS in review_delivery.REFUSING


# ---------------------------------------------------------------- /review: the "Tomo Review" replace

def test_a_later_heading_with_the_text_above_the_marker_is_a_collision():
    note = (f"# {PERIOD}\n\n## {HEADING}\n{MARKER}\n### Erledigt\n- alt\n\n"
            f"## {OWN}\nmeine Worte\n\n## {HEADING}\nnoch einmal\n")
    p = plan(target_text=note)
    assert p.mode == "replace" and p.problems == [ra.HEADING_COLLISION] and p.actions == []


def test_an_earlier_heading_with_the_text_above_the_marker_is_still_a_collision():
    note = (f"# {PERIOD}\n\n## {HEADING}\nfrüher\n\n## {OWN}\nmeine Worte\n\n"
            f"## {HEADING}\n{MARKER}\n### Erledigt\n- alt\n")
    p = plan(target_text=note)
    assert p.problems == [ra.HEADING_COLLISION] and p.actions == []


CRLF_HIDDEN = f"# {PERIOD}\n\n## {HEADING}\n## Hidden\r\n{MARKER}\n### Erledigt\n- alt\n\n## {OWN}\nmeine Worte\n"


def _off(heading: str) -> list:
    return [{"heading": heading, "level": 2, "parent": None, "occurrence": 1, "with_subsections": True}]


def test_a_crlf_heading_above_the_marker_is_place_missing_never_a_replace():
    p = plan(target_text=CRLF_HIDDEN)
    assert p.mode == "replace" and p.problems == [ra.PLACE_MISSING] and p.actions == []
    assert p.place == {"anchor": None, "placement": "replace", "level": None}


def test_an_off_limits_crlf_section_holding_the_review_gets_no_replace():
    lf = f"# {PERIOD}\n\n## Private\nsecret\n\n### {HEADING}\n{MARKER}\n#### Erledigt\n- alt\n\n## {OWN}\nmeine Worte\n"
    off = setup(off_limits=_off("Private"))
    assert plan(target_text=lf, setup=off).actions == []              # the LF control: the gate refuses
    assert plan(target_text=lf.replace("\n", "\r\n"), setup=off).actions == []


def test_an_off_limits_crlf_heading_between_review_and_marker_gets_no_replace():
    assert plan(target_text=CRLF_HIDDEN, setup=setup(off_limits=_off("Hidden"))).actions == []


# ---------------------------------------------------------------- /review: mapped sections

def test_a_mapped_heading_with_a_crlf_twin_stops_ambiguous():
    p = section_plan(row("s1", "A", 2, None, "under"), ["## A\r", "eins", "## A", "zwei"])
    assert p.mode == "ambiguous" and p.stop == "section-ambiguous"


def test_the_sub_heading_an_end_insert_anchors_on_with_a_crlf_twin_stops_ambiguous():
    lines = ["## A", "text", "### B", "b", "## C", "### B\r", "c"]
    p = section_plan(row("s1", "A", 2, None, "end"), lines)
    assert p.mode == "ambiguous"


def test_a_frontmatter_hash_line_is_no_twin_of_a_mapped_heading():
    lines = ["---", "# A", "---", "## P", "### A", "text"]
    p = section_plan(row("s1", "A", 3, "P", "under"), lines)
    assert p.mode == "insert" and p.anchor == "A"


# ---------------------------------------------------------------- the user-facing reference

def _bullet(prefix: str) -> str:
    text = PASS2.read_text(encoding="utf-8")
    hits = [ln for ln in text.splitlines() if ln.startswith(prefix)]
    assert len(hits) == 1, hits
    return hits[0]


def test_pass2_names_place_ambiguous_exactly_once_on_the_insert_place_line():
    text = PASS2.read_text(encoding="utf-8")
    sentence = "that the target note holds this heading more than once (`place-ambiguous`)"
    assert text.count(sentence) == 1
    line = _bullet("  - `place-missing`, `place-ambiguous` or `place-too-deep` with `mode` `insert` or `new-note` →")
    assert sentence in line
    assert len(re.findall(r"`place-ambiguous`", text)) == 2       # the line's head and its sentence, nowhere else


def test_pass2_replace_line_names_another_heading_of_the_same_name():
    line = _bullet("  - `place-missing`, `place-too-deep` or `user-heading-collision` with `mode` `replace` →")
    sentence = "or another heading in the note has the same name (`user-heading-collision`)"
    assert PASS2.read_text(encoding="utf-8").count(sentence) == 1
    assert sentence in line
