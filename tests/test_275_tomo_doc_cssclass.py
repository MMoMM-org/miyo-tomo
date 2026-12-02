# version: 0.1.0
"""test_275_tomo_doc_cssclass.py — every Tomo working document carries cssclasses: [miyo-tomo-doc] (#275).

A checked box in a Tomo document means "accepted", but Obsidian's default
(--checklist-done-decoration: line-through) strikes it through. The class lets a
snippet scoped to `.miyo-tomo-doc` undo that for Tomo's documents only.

One test per producer, so a producer that drops the class fails by name:
suggestions (+ fan), MOC proposal, instruction set (with and without run_id —
/note and /review render without one and stamp the tomo: block afterwards),
review document, garden audit. Notes Hashi moves into the vault are out of
scope (owner decision 2026-12-01) and carry no class.
"""
from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

import pytest
import yaml

TESTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TESTS_DIR.parent
SCRIPTS_DIR = REPO_ROOT / "tomo" / "scripts"
SNIPPET = REPO_ROOT / "tomo" / "config" / "snippets" / "miyo-tomo-doc.css"

sys.path.insert(0, str(SCRIPTS_DIR))

from lib.doc_frontmatter import (  # noqa: E402
    TOMO_DOC_CSSCLASS,
    merge_tomo_block_into_markdown,
)
from lib import render_md  # noqa: E402
from lib import review_doc as rd  # noqa: E402


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def _front(text: str) -> dict:
    match = re.match(r"^---\n(.*?)\n---\n", text, re.DOTALL)
    assert match, text[:300]
    return yaml.safe_load(match.group(1)) or {}


def test_the_class_is_tomo_doc():
    assert TOMO_DOC_CSSCLASS == "miyo-tomo-doc"


@pytest.mark.parametrize("variant", ["primary", "fan-resolve"])
def test_suggestions_doc_carries_the_class(variant):
    render = _load("suggestions_render_275", SCRIPTS_DIR / "suggestions-render.py")
    fixtures = _load("suggestions_render_fixture_275", TESTS_DIR / "test_suggestions_render_tomo_block.py")
    doc = fixtures.make_suggestions_doc()
    doc["doc_variant"] = variant
    lines = render.render_frontmatter(doc)
    assert _front("\n".join(lines) + "\n")["cssclasses"] == [TOMO_DOC_CSSCLASS]


def test_moc_proposal_doc_carries_the_class():
    reducer = _load("suggestions_reducer_275", SCRIPTS_DIR / "suggestions-reducer.py")
    fixtures = _load("moc_proposal_fixture_275", TESTS_DIR / "test_suggestions_reducer_moc_proposal_tomo_block.py")
    _name, body = reducer.render_moc_proposal_doc(fixtures._discovery_report(), fixtures._Cfg())
    assert _front(body)["cssclasses"] == [TOMO_DOC_CSSCLASS]


def test_instruction_set_with_run_id_carries_the_class():
    md = render_md.render_instructions_md([], {"generated": "2026-12-01T10:00:00Z", "run_id": "r-275"}, {})
    assert _front(md)["cssclasses"] == [TOMO_DOC_CSSCLASS]


def test_instruction_set_stamped_afterwards_keeps_the_class():
    md = render_md.render_instructions_md([], {"generated": "2026-12-01T10:00:00Z"}, {})
    stamped = merge_tomo_block_into_markdown(md, {"doc_type": "instructions", "state": "pending-apply"})
    front = _front(stamped)
    assert front["cssclasses"] == [TOMO_DOC_CSSCLASS] and front["type"] == "tomo-instructions"


def test_review_doc_carries_the_class():
    inp = rd.DocInput(period_name="2026-W13", kind="week", language="de", stem="2026-W13_review", run_id="r-275",
                      target="Calendar/Weekly/2026-W13.md", target_exists=True, target_found_elsewhere=None,
                      anchor="In my own words", placement="before", not_read=[], partly_read=[],
                      month_groups=False, groups={})
    text, _ = rd.render_document(inp)
    assert _front(text)["cssclasses"] == [TOMO_DOC_CSSCLASS]


def test_review_doc_keeps_the_class_when_marked_delivered():
    inp = rd.DocInput(period_name="2026-W13", kind="week", language="de", stem="2026-W13_review", run_id="r-275",
                      target="Calendar/Weekly/2026-W13.md", target_exists=True, target_found_elsewhere=None,
                      anchor="In my own words", placement="before", not_read=[], partly_read=[],
                      month_groups=False, groups={})
    text, _ = rd.render_document(inp)
    assert _front(rd.mark_delivered(text, "de", "2026-12-01T11:00:00Z"))["cssclasses"] == [TOMO_DOC_CSSCLASS]


def test_garden_audit_report_carries_the_class():
    render = _load("garden_audit_render_275", SCRIPTS_DIR / "garden-audit-render.py")
    lines = render.render_frontmatter({"generated": "2026-12-01T10:00:00Z", "profile": "miyo", "run_id": "r-275"})
    assert _front("\n".join(lines) + "\n")["cssclasses"] == [TOMO_DOC_CSSCLASS]


def test_snippet_turns_the_strike_through_off_for_the_class_only():
    css = SNIPPET.read_text(encoding="utf-8")
    block = re.search(r"\.miyo-tomo-doc\s*\{([^}]*)\}", css)
    assert block, css
    rules = dict(re.findall(r"(--checklist-done-[a-z]+)\s*:\s*([^;]+);", block.group(1)))
    assert rules == {"--checklist-done-decoration": "none", "--checklist-done-color": "var(--text-normal)"}
    assert css.count("{") == 1, "the snippet styles nothing outside .miyo-tomo-doc"
