# version: 0.1.0
"""Close-out gap tests of spec 051 (/amend, T5.3).

Why this file exists: the close-out mutation sweep, one mutation per fresh
``git archive`` copy, found changes that left the whole suite green:

- F2-AC1 / CON-7: ``amend_target.read_target`` normalising the note's
  trailing newlines (``K3``): every fixture note ended in exactly one ``\\n``,
  so a note with trailing blank lines or no final newline was never hashed.
- F3-AC7: ``hashi_anchor._structure_findings`` reading the draft's headings
  without the ones in a leading ``---`` block (``D6``): mid-note, Hashi has no
  frontmatter there, so such a heading breaks the note's structure.
- ADR-2 / F5-AC1: ``hashi_anchor.section_span`` cutting the section at a
  thematic break (``F3c``: the note's thematic breaks passed to
  ``review_md.section_end`` with ``cut_at_rule=True``): Hashi has no rule
  cut, so the fingerprint must span it. ``cut_at_rule=True`` alone is
  equivalent, because ``section_span`` passes no breaks.
- F1-AC1: the ``/amend`` shim's ``description`` and ``argument-hint``
  (``SH002``, ``SH003``): no test read either value.

Each test was proven RED by the mutation named in its docstring, applied in a
``git archive`` copy (close-out §3).
"""
from __future__ import annotations

import hashlib
import re
import sys
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent
REPO = TESTS_DIR.parent
sys.path.insert(0, str(REPO / "tomo" / "scripts"))
sys.path.insert(0, str(TESTS_DIR))

from lib import amend_meta, hashi_anchor  # noqa: E402

import test_amend_instructions as tai  # noqa: E402

# The amend CLI's own fixtures: an instance root with a vault-config, and the fake vault behind KadoClient.
inst = tai.inst
vault = tai.vault
_new = tai._new

COMMAND = REPO / "tomo" / "dot_claude" / "commands" / "amend.md"
SKILL = REPO / "tomo" / "dot_claude" / "skills" / "note-amend" / "SKILL.md"
TARGET = "Atlas/Books/Ikigai.md"


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ── F2-AC1 / CON-7: both hashes are of the text Kado served ──────────────────

SERVED = {
    "trailing-blank-lines": "# Ikigai\n\n## Quellen\nSources body.\n\n\n",
    "no-final-newline": "# Ikigai\n\n## Quellen\nSources body.",
}


@pytest.mark.parametrize("served", SERVED.values(), ids=SERVED.keys())
def test_new_hashes_the_note_exactly_as_kado_served_it(inst, vault, capsys, served):
    """K3: ``read_target`` returning the content with its trailing newlines normalised to one ``\\n``
    turns this red: the note hash and the section fingerprint (the section runs to EOF) no longer
    match the served text that Hashi hashes at apply time."""
    vault.files[TARGET] = served
    rc, out, _ = _new(capsys, anchor="Quellen", kind="replace")
    assert rc == 0 and out["status"] == "ok"
    meta = amend_meta.read_meta(amend_meta.stage_dir(inst, out["stem"]))
    heading = hashi_anchor.locate(served, "Quellen").heading
    assert meta.note_sha256 == _sha(served)
    assert meta.section_sha256 == hashi_anchor.section_fingerprint(served, heading)


# ── F3-AC7: a draft heading inside a leading --- block still counts ──────────

def test_a_heading_between_dashes_at_the_draft_start_breaks_the_structure():
    """D6: taking the draft's headings through ``body_headings`` (frontmatter skipped) turns this red:
    once inserted under a heading, the ``---`` lines are thematic breaks and ``# Top`` is an H1 that
    Hashi parses, above the H2 anchor."""
    draft = "---\n# Top\n---\nText.\n"
    findings = hashi_anchor.draft_findings(draft, 2, "# Note\n\n## A\nBody.\n")
    assert [f["check"] for f in findings] == ["heading-level"]
    assert findings[0]["detail"] == "heading-level at draft line 2"


# ── ADR-2: a thematic break does not end a section ───────────────────────────

RULE_NOTE = "# T\n\n## A\nx\n\n---\n\ny\n## B\nz\n"


def test_the_section_and_its_fingerprint_run_past_a_thematic_break():
    """F3c: ``section_span`` passing the note's thematic breaks to ``section_end`` with ``cut_at_rule=True``
    turns this red: the section would end at ``---`` while Hashi's section runs to the next heading of
    level 2 or above."""
    heading = hashi_anchor.locate(RULE_NOTE, "A").heading
    assert hashi_anchor.section_body(RULE_NOTE, heading) == "x\n\n---\n\ny"
    assert hashi_anchor.section_fingerprint(RULE_NOTE, heading) == _sha("x\n\n---\n\ny")


# ── F1-AC1: the /amend shim's menu entry ─────────────────────────────────────

def _field(path: Path, name: str) -> str:
    text = path.read_text(encoding="utf-8")
    front = text[4:text.index("\n---\n", 4)]
    match = re.search(rf"^{re.escape(name)}: (.*)$", front, re.MULTILINE)
    assert match, name
    return match.group(1)


def test_the_shim_describes_both_kinds_of_change_and_the_inbox_delivery():
    """SH002: deleting the shim's ``description`` value turns this red; it is the menu text of
    ``/amend``."""
    assert _field(COMMAND, "description") == (
        "Add to or replace a section of an existing note, and deliver the change to the inbox as an "
        "instruction set for Hashi.")


def test_the_shim_argument_hint_is_the_skills():
    """SH003: deleting the shim's ``argument-hint`` value turns this red; the hint names the three parts
    step 2 of the skill asks for, the same hint as the skill's."""
    hint = _field(COMMAND, "argument-hint")
    assert hint == '"the note, the heading, and what to add or replace"'
    assert hint == _field(SKILL, "argument-hint")
