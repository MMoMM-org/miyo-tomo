#!/usr/bin/env python3
# version: 0.2.0
"""test_note_yaml.py — a value PyYAML cannot build does not stop the reader of a note, and no value is lost.

PyYAML raises ValueError, not YAMLError, for `created: 2024-02-30`. Each test of a reader falsifies a reader that calls
yaml.safe_load itself: with that call the ValueError leaves it.
"""
from __future__ import annotations

import datetime
import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

SCRIPTS_DIR = Path(__file__).parent.parent / "tomo" / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from lib import render_md, review_doc, review_doc_parse, review_doc_read, up_parse  # noqa: E402

IMPOSSIBLE = "created: 2024-02-30\n"
REVIEW = (
    "---\ntomo:\n  doc_type: review\n  state: pending-approval\n  run_id: r-1\n  updated_at: x\n"
    "review_period: 2026-W13\nreview_kind: week\nreview_target: Weekly/2026-W13.md\nreview_target_exists: {exists}\n"
    "review_language: en\nreview_stem: 2026-W13_review\n" + IMPOSSIBLE + "---\n# 2026-W13 Review\n\n- [ ] Approved\n"
)


@pytest.fixture(scope="module")
def load_note_yaml():
    from lib.note_yaml import load_note_yaml as load
    return load


@pytest.fixture(scope="module")
def builder():
    spec = importlib.util.spec_from_file_location("moc_tree_builder_note_yaml", SCRIPTS_DIR / "moc-tree-builder.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# --- the helper ------------------------------------------------------------------------------

@pytest.mark.parametrize("text", [
    "created: 2024-02-29\ncount: 3\nratio: 1.5\ndone: yes\nnone: ~\ntags: [a, 2024]\n", "", "- a\n- b\n", "plain",
    "base: &b {x: 1}\nuse:\n  <<: *b\n",
])
def test_readable_yaml_is_what_safe_load_gives(load_note_yaml, text):
    assert repr(load_note_yaml(text)) == repr(yaml.safe_load(text))


@pytest.mark.parametrize("value", [
    "2024-02-30", "2024-13-01", "2024-02-30T10:00:00Z", "2024-01-01 25:00:00", "0b_",
])
def test_a_value_that_cannot_be_built_stays_as_text(load_note_yaml, value):
    with pytest.raises(ValueError):
        yaml.safe_load(f"created: {value}")
    assert load_note_yaml(f"created: {value}\ntitle: A\n") == {"created": value, "title": "A"}


def test_the_other_values_are_text_but_empty_and_boolean_ones_stay(load_note_yaml):
    found = load_note_yaml(IMPOSSIBLE + "up: null\nempty:\ntilde: ~\nquoted: ''\nyes_text: 'true'\n"
                           "on_it: true\noff_it: No\ncount: 007\nday: 2024-02-29\ntags: [a, 2024]\n")
    assert found == {
        "created": "2024-02-30", "up": None, "empty": None, "tilde": None, "quoted": "", "yes_text": "true",
        "on_it": True, "off_it": False, "count": "007", "day": "2024-02-29", "tags": ["a", "2024"],
    }


def test_broken_yaml_is_still_a_yaml_error(load_note_yaml):
    with pytest.raises(yaml.YAMLError):
        load_note_yaml(IMPOSSIBLE + "title: [never closed\n")


def test_text_no_loader_can_read_is_a_yaml_error(load_note_yaml):
    """The escape fails in the scanner, so the second reading fails as well."""
    with pytest.raises(yaml.YAMLError):
        load_note_yaml('title: "\\UFFFFFFFF"\n')


# --- the readers -----------------------------------------------------------------------------

def test_moc_tree_builder_keeps_title_and_tags(builder):
    found = builder.parse_frontmatter(f"---\n{IMPOSSIBLE}title: My MOC\ntags: [type/others/moc]\n---\nbody\n")
    assert found == {"created": "2024-02-30", "title": "My MOC", "tags": ["type/others/moc"]}


def test_moc_tree_builder_valid_date_is_still_a_date(builder):
    assert builder.parse_frontmatter("---\ncreated: 2024-02-29\n---\n") == {"created": datetime.date(2024, 2, 29)}


def test_moc_tree_builder_runs_over_a_note_with_an_impossible_date(builder):
    """The whole run, as /explore-vault makes it: title, tags and parent come from two parsers of the same text."""
    home, idea = "Atlas/200 Maps/Home.md", "Atlas/202 Notes/Idea.md"
    notes = {
        home: "---\ntitle: Home\ntags: [type/others/moc]\n---\n[[Idea]]\n",
        idea: f"---\n{IMPOSSIBLE}title: My idea\ntags: [topic/a]\nup: '[[Home]]'\n---\nbody\n",
    }
    client = SimpleNamespace(
        search_by_tag=lambda tag, limit=500: [{"path": home}],
        list_notes=lambda path, **_: [{"path": p} for p in notes if p.startswith(path)],
        read_note=lambda path: {"content": notes[path]},
    )
    concepts = {"map_note": {"paths": ["Atlas/200 Maps/"], "tags": ["type/others/moc"]},
                "atomic_note": {"path": "Atlas/202 Notes/"}}
    config = {"profile": "miyo", "concepts": concepts, "tomo": {"moc_structure_cache": {
        "scope_paths": ["Atlas/200 Maps/", "Atlas/202 Notes/"], "exclude_paths": [], "ttl_days": 1,
        "moc_tag": "type/others/moc"}}}
    cache, _feed = builder.run_with_client(client, config)
    entry = {e["path"]: e for e in cache["entries"]}[idea]
    assert (entry["title"], entry["tags"]) == ("My idea", ["topic/a"])
    assert (entry["up_target"], entry["up_state"], entry["up_value"]) == ("Home", "valid", "[[Home]]")


@pytest.mark.parametrize("up,target", [
    ("'[[Home]]'", "Home"), ("['[[Home]]', '[[Other]]']", "Home"), ("Home", "Home"),
    ("true", None), ("no", None), ("null", None), ("", None), ("[]", None),
])
def test_parent_is_the_same_beside_an_impossible_date(up, target):
    """`true` and an empty value are no parent, with and without the date."""
    for date in ("created: 2024-02-29\n", IMPOSSIBLE):
        assert up_parse.parse_up_from_content(f"---\n{date}up: {up}\n---\nbody\n").target == target


def test_parent_in_a_list_text_with_an_impossible_date():
    assert up_parse.parse_up_from_content("---\nup: '[2024-02-30]'\n---\n").target == "2024-02-30"


def test_review_document_is_parsed_as_a_review():
    parsed = review_doc_parse.parse_document(REVIEW.format(exists="true"))
    assert review_doc_parse.FRONTMATTER_BROKEN not in parsed.warnings
    assert parsed.frontmatter["review_period"] == "2026-W13" and parsed.frontmatter["created"] == "2024-02-30"


@pytest.mark.parametrize("exists,mode", [("true", "insert"), ("false", "new-note")])
def test_review_without_a_record_lands_where_the_document_says(exists, mode):
    """The text "false" would be true, and the review would go into a note that does not exist."""
    client = SimpleNamespace(read_note=lambda path: {"content": REVIEW.format(exists=exists), "modified": 1})
    meta, read = review_doc_read.read_review(SimpleNamespace(client=client), "2026-W13_review", None, "Inbox/R.md")
    assert read is not None and meta["mode"] == mode


def test_delivered_mark_is_set_and_the_other_values_are_kept():
    text = REVIEW.format(exists="true")
    assert review_doc.is_delivered(text, "en") is False
    marked = review_doc.mark_delivered(text, "en", "2027-01-02T00:00:00Z")
    assert review_doc.is_delivered(marked, "en") is True
    front = yaml.safe_load(marked.split("---\n")[1])
    assert front["created"] == "2024-02-30" and front["review_target_exists"] is True


def test_up_value_of_an_old_cache_is_unwrapped():
    assert render_md.unwrap_list_repr("[2024-02-30]") == ["2024-02-30"]
    assert render_md.bare_stem("[2024-02-30]") == "2024-02-30"


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
