#!/usr/bin/env python3
# version: 0.1.3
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
- /review "Tomo Review" insert with off-limits rows: where Hashi and `review_hashi_text` disagree on the line or
  the section the insert lands in (a CRLF heading the gate cannot see), `landing-off-limits`, covered or not;
  without off-limits rows there is no gate to pass and the insert is emitted as before; the same holds for a
  mapped section's insert and its re-run's replace (`review_section_plan`);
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
from test_review_section_plan import end, row, start  # noqa: E402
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


CRLF_PRIVATE = f"# {PERIOD}\n\n## Private\r\nsecret\n\n## {OWN}\nmeine Worte\n"


def _inserts(p: ra.ReviewPlan) -> list:
    return [a for a in p.actions if a["action"] == "insert_under_marker"]


def test_an_insert_landing_in_an_off_limits_crlf_section_is_refused():
    p = plan(target_text=CRLF_PRIVATE, setup=setup(off_limits=_off("Private")))
    assert p.problems == ["landing-off-limits"] and p.actions == []


def test_the_lf_control_still_emits_the_insert():
    lf = CRLF_PRIVATE.replace("\r", "")
    p = plan(target_text=lf, setup=setup(off_limits=_off("Elsewhere")))
    assert p.problems == [] and len(_inserts(p)) == 1


def test_a_crlf_section_not_off_limits_is_still_refused_while_the_gate_runs():
    """The gate cannot key a heading `review_hashi_text` does not see, so it cannot tell whether the landing is
    covered: refused whenever off-limits rows exist, even if none names that heading."""
    p = plan(target_text=CRLF_PRIVATE, setup=setup(off_limits=_off("Elsewhere")))
    assert p.problems == ["landing-off-limits"] and p.actions == []


def test_a_crlf_section_without_off_limits_rows_keeps_its_insert():
    p = plan(target_text=CRLF_PRIVATE)
    assert p.problems == [] and len(_inserts(p)) == 1


def test_an_inside_insert_whose_section_end_differs_between_mirrors_is_refused():
    note = f"# {PERIOD}\n\n## {OWN}\nmeine Worte\n## Private\r\nsecret\n"
    p = plan(target_text=note, setup=setup(placement="inside", own_sections=[], off_limits=_off("Private")))
    assert p.problems == ["landing-off-limits"] and p.actions == []
    lf = plan(target_text=note.replace("\r", ""), setup=setup(placement="inside", own_sections=[],
                                                            off_limits=_off("Elsewhere")))
    assert lf.problems == [] and len(_inserts(lf)) == 1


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


def test_a_mapped_insert_landing_in_an_off_limits_crlf_section_stops():
    off = _off("Private")
    lf = ["## Private", "secret", "## A", "x"]
    assert section_plan(row("s1", "A", 2, None, "before"), lf, off_limits=off).stop == "landing-off-limits"
    crlf = section_plan(row("s1", "A", 2, None, "before"), ["## Private\r", *lf[1:]], off_limits=off)
    assert crlf.stop == "landing-off-limits" and crlf.action("I01", "n.md") is None
    control = section_plan(row("s1", "A", 2, None, "before"), lf, off_limits=_off("Elsewhere"))
    assert control.mode == "insert"
    assert section_plan(row("s1", "A", 2, None, "before"), ["## Private\r", *lf[1:]]).mode == "insert"


def test_a_mapped_rerun_whose_block_sits_in_an_off_limits_crlf_section_stops():
    lines = ["## Private\r", start(), "- alt", end(), "## B", "x"]
    p = section_plan(row("s1", "B", 2, None, "before"), lines, off_limits=_off("Private"))
    assert p.stop == "landing-off-limits" and p.action("I01", "n.md") is None
    assert section_plan(row("s1", "B", 2, None, "before"), lines).mode == "replace"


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
