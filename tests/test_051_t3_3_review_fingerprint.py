#!/usr/bin/env python3
# version: 0.1.2
"""test_051_t3_3_review_fingerprint.py — /review's replace_section carries the section fingerprint (051 T3.3).

SDD ADR-2, ADR-4; PRD F5-AC1, F5-AC2. Mechanisms pinned:

- every /review `replace_section` carries `expected_section_sha256`, equal to
  `hashi_anchor.section_fingerprint` of the target text the plan read and to an ADR-2 hash spelled out here
  (split on `\\n`, final empty element dropped, one trailing `\\r` per line removed, joined by `\\n`, SHA-256 hex);
- the value is the Tomo Review section's, never the own section's nor the whole note's: Tomo's reference applier
  (tests/e2e_046_sections_walk.py, Hashi 0.35's check) fails a replace whose section changed after the read and
  writes nothing, and still applies when the change is outside the section; so does the spec 045 walk's applier
  (tests/review_e2e_walk.py) on a re-run whose section the user edited between delivery and apply;
- no action of a /review set that runs before the replace (Hashi's kind order: inserts first) lands inside the
  replaced section: a re-run with an insert applies whole, the fingerprint equals the hash of the text the
  replace meets; an insert one line past the section's end stops as `block-in-review-section`;
- nothing else changes: the replace keeps its five keys besides the field, no other action carries it, the
  preview and `section_md` hold no fingerprint;
- a heading above the marker that only `review_hashi_text` sees (a `# …` line in the leading frontmatter) is
  refused `place-missing` with no action: Hashi 0.34.4+ skips frontmatter and could not resolve it.

All data is synthetic.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TESTS_DIR.parent / "tomo" / "scripts"))
sys.path.insert(0, str(TESTS_DIR))

from lib import hashi_anchor  # noqa: E402
from lib import review_actions as ra  # noqa: E402
from lib import review_section_plan as rsp  # noqa: E402
from e2e_046_sections_walk import APPLY, KIND_ORDER  # noqa: E402
from review_e2e_walk import CONFIG, INBOX, WEEK, WEEK_DOC, WEEK_PERIOD, WEEK_STEM, WEEK_TARGET, Walk  # noqa: E402
from test_046_t5_2_new_note_sections import plan as sections_plan  # noqa: E402
from test_046_t5_4_section_set import kinds  # noqa: E402
from test_review_instructions import HEADING, MARKER, OWN, PERIOD, landed_note, plan  # noqa: E402
from wire_v5_fixture import FIELD  # noqa: E402

REPLACE_KEYS = {"id", "action", "target_path", "anchor", "content"}
_HEAD_RE = re.compile(r"^(#{1,6})[ \t]+(.*?)[ \t]*$")


def adr2(text: str, heading: str) -> str:
    """ADR-2 spelled out, independent of hashi_anchor: the first heading ``heading``'s section (no fences or
    frontmatter in these fixtures)."""
    lines = text.split("\n")
    if text.endswith("\n"):
        lines.pop()
    lines = [ln[:-1] if ln.endswith("\r") else ln for ln in lines]
    heads = [(i, len(m.group(1)), m.group(2)) for i, ln in enumerate(lines) if (m := _HEAD_RE.match(ln))]
    at, level, _ = next(h for h in heads if h[2] == heading)
    end = next((i for i, lvl, _ in heads if i > at and lvl <= level), len(lines))
    return hashlib.sha256("\n".join(lines[at + 1:end]).encode("utf-8")).hexdigest()


def the_replace(p: ra.ReviewPlan) -> dict:
    [action] = [a for a in p.actions if a["action"] == "replace_section"]
    return action


def rerun_with_sections() -> str:
    """A note a mapped delivery built, with s1's block deleted by the user so the re-run inserts it again."""
    note = sections_plan().note_text.split("---\n", 2)[2]
    s1 = re.search(r"\n%% tomo:s1 \S+ %%\n.*?%% /tomo:s1 \S+ %%\n", note, re.S)
    assert s1, note
    return note.replace(s1.group(0), "\n", 1)


# ---------------------------------------------------------------- the value

def test_the_spec_045_rerun_carries_the_fingerprint_of_the_section_it_read():
    note = landed_note()
    action = the_replace(plan(target_text=note))
    value = action[FIELD]
    assert re.fullmatch(r"[0-9a-f]{64}", value)
    assert value == adr2(note, HEADING)
    heading = hashi_anchor.locate(note, HEADING).heading
    assert value == hashi_anchor.section_fingerprint(note, heading)


def test_a_renamed_heading_and_closing_hashes_hash_the_heading_above_the_marker():
    renamed = landed_note().replace(f"## {HEADING}", "## Rückblick der Woche")
    assert the_replace(plan(target_text=renamed))[FIELD] == adr2(renamed, "Rückblick der Woche")
    hashes = f"# {PERIOD}\n\n## Woche ##   \n{MARKER}\n### Erledigt\n- alt\n\n## {OWN}\nmeine Worte\n"
    assert the_replace(plan(target_text=hashes))[FIELD] == adr2(hashes, "Woche ##")


def test_a_crlf_tail_in_the_section_hashes_as_its_lf_twin():
    lf = landed_note()
    mixed = lf.replace(f"{MARKER}\n", f"{MARKER}\r\n")
    assert mixed != lf
    assert the_replace(plan(target_text=mixed))[FIELD] == the_replace(plan(target_text=lf))[FIELD]


def test_a_mapped_rerun_carries_the_fingerprint_of_the_tomo_review_section():
    note = sections_plan().note_text.split("---\n", 2)[2]
    again = sections_plan(target_text=note)
    assert again.problems == [] and [k for _, k, _ in kinds(again)][-1] == "replace_section"
    assert the_replace(again)[FIELD] == adr2(note, HEADING)


# ---------------------------------------------------------------- the wrong section is caught

def test_the_value_is_neither_the_own_section_nor_the_whole_note():
    note = landed_note()
    value = the_replace(plan(target_text=note))[FIELD]
    assert value != adr2(note, OWN)
    assert value != hashlib.sha256(note.encode("utf-8")).hexdigest()


def test_the_reference_applier_refuses_a_section_changed_after_the_read_and_writes_nothing():
    note = landed_note()
    action = the_replace(plan(target_text=note))
    edited = note.replace(f"{MARKER}\n", f"{MARKER}\n- my own line\n")
    assert APPLY["replace_section"](edited, action) == ("failed", edited)
    outside = note.replace("meine Worte", "meine Worte, später ergänzt")
    result, text = APPLY["replace_section"](outside, action)
    assert result == "skipped-already" and text == outside     # the body already equals the content
    changed = dict(action, content=action["content"].replace("### ", "### Neu: ", 1))
    result, text = APPLY["replace_section"](outside, changed)
    assert result == "applied" and "meine Worte, später ergänzt" in text


@pytest.fixture
def ready(tmp_path, monkeypatch, capsys, request):
    """A walk whose setup is already confirmed (the fixture config)."""
    w = Walk(tmp_path, monkeypatch, capsys, request.node.nodeid, config=CONFIG)
    w.vault._record = w.vault.recorded.append     # per test only: the e2e sweeps own review_e2e_walk.WRITES
    yield w
    assert [p for p in w.vault.recorded if not p.startswith(INBOX)] == [], "Tomo wrote outside the inbox"


def test_the_walk_applier_fails_a_rerun_whose_section_the_user_edited_and_writes_nothing(ready: Walk):
    walk = ready
    assert walk.pass1(WEEK_PERIOD, WEEK)["status"] == "written"
    walk.approve(WEEK_DOC)
    assert walk.deliver(WEEK_STEM)["status"] == "delivered" and walk.hashi_apply(WEEK_STEM) == ["applied"]
    assert walk.pass1(WEEK_PERIOD, WEEK)["problems"] == ["review-exists"]
    assert walk.replace(WEEK_STEM, "--confirm")["status"] == "replaced"
    walk.approve(WEEK_DOC)
    assert walk.deliver(WEEK_STEM)["status"] == "delivered"
    assert walk.set_json(WEEK_STEM)["actions"][0]["action"] == "replace_section"
    edited = walk.vault.text(WEEK_TARGET).replace("### Done\n", "### Done\n- my own line\n", 1)
    assert "- my own line" in edited
    walk.vault.files[WEEK_TARGET] = edited                     # the user writes into Tomo's section
    assert walk.hashi_apply(WEEK_STEM) == ["failed"]
    assert walk.vault.text(WEEK_TARGET) == edited, "a refused replace writes nothing"


# ---------------------------------------------------------------- order: nothing lands in the span first

def test_a_rerun_with_an_insert_applies_whole_in_hashis_kind_order():
    note = rerun_with_sections()
    again = sections_plan(target_text=note)
    assert again.problems == [], again.problems
    assert [k for _, k, _ in kinds(again)].count("insert_under_marker") == 1
    text = note
    for action in sorted(again.actions, key=lambda a: KIND_ORDER.index(a["action"])):
        if action["action"] == "replace_section":
            assert action[FIELD] == adr2(text, HEADING), "the text the replace meets hashes as the text read"
        result, text = APPLY[action["action"]](text, action)
        landed = ("applied", "skipped-already") if action["action"] == "replace_between_markers" else ("applied",)
        assert result in landed, (action["id"], action["action"], result)     # s4's unchanged block is skipped


def test_an_insert_one_line_past_the_tomo_review_section_stops():
    note = f"# {PERIOD}\n\n## {HEADING}\n{MARKER}\n- alt\n\n## Plans\nplan text\n"
    row = {"id": "s4", "heading": "Plans", "level": 2, "placement": "before"}
    p = rsp.plan_section(row, note, PERIOD, [{"text": "Plan A"}])
    assert p.mode == rsp.IN_REVIEW


# ---------------------------------------------------------------- nothing else changes

def test_the_replace_keeps_its_keys_and_no_other_output_carries_a_fingerprint():
    note = landed_note()
    p = plan(target_text=note)
    action = the_replace(p)
    assert set(action) - {FIELD} == REPLACE_KEYS
    assert action[FIELD] not in json.dumps(p.preview()) and action[FIELD] not in p.section_md
    for other in (plan(), plan(target_text=None)):
        assert all(FIELD not in a for a in other.actions)
    again = sections_plan(target_text=rerun_with_sections())
    assert [a["action"] for a in again.actions if FIELD in a] == ["replace_section"]


# ---------------------------------------------------------------- a heading Hashi does not see

def test_a_frontmatter_heading_above_the_marker_is_place_missing():
    note = f"---\n# a yaml comment\nkey: value\n---\n{MARKER}\n### Erledigt\n- alt\n"
    p = plan(target_text=note)
    assert p.mode == "replace" and p.problems == ["place-missing"] and p.actions == []
    assert p.place == {"anchor": None, "placement": "replace", "level": None}
