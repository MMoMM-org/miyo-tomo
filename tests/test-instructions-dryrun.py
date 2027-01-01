#!/usr/bin/env python3
# version: 0.2.3
"""test-instructions-dryrun.py — Unit tests for instructions-dryrun.

Covers spec 032 T4.4: registering `edit_frontmatter` in the dry-run validator;
spec 031 T4.3: `move_asset`; spec 051 T3.1: the modify kinds and the v5
`replace_section` fingerprint rule (tests at the end of the file).

  - a dry run over a set containing edit_frontmatter exits 0 and describes
    each action (no "unknown kind" failure)
  - an action missing BOTH expected/expected_absent is reported invalid
    (the schema's mutual-exclusion guard, mirrored here as a presence check)
  - describe() names the note, the property and the operation/change
  - expected/value are rendered faithfully — a list stays a list, a scalar
    stays a scalar, None stays None; never normalised, unwrapped or str()'d
  - the string "unknown kind" never appears for a well-formed edit_frontmatter
    action

Module-under-test has a hyphenated filename, loaded via importlib like its
instructions-diff.py sibling.
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import sys
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TESTS_DIR.parent
SCRIPTS_DIR = REPO_ROOT / "tomo" / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from lib import set_check  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "instructions_dryrun", SCRIPTS_DIR / "instructions-dryrun.py"
)
dryrun = importlib.util.module_from_spec(_spec)
assert _spec.loader is not None
_spec.loader.exec_module(dryrun)


def _set_action(**over) -> dict:
    action = {
        "id": "I01",
        "action": "edit_frontmatter",
        "path": "100 Inbox/foo.md",
        "property": "status",
        "operation": "set",
        "value": "active",
        "expected_absent": True,
    }
    action.update(over)
    return action


def _remove_action(**over) -> dict:
    action = {
        "id": "I02",
        "action": "edit_frontmatter",
        "path": "Atlas/202 Notes/bar.md",
        "property": "up",
        "operation": "remove",
        "expected": ["Old MOC"],
    }
    action.update(over)
    return action


_DEFAULT_VERSION = object()


def _run(actions: list[dict], tmp_path: Path, version=_DEFAULT_VERSION) -> tuple[int, str, str]:
    """Write an instructions.json fixture and invoke main(); capture output.

    ``version`` sets ``schema_version``: left out, "3", the oldest version Hashi runs; None, no key at all.
    """
    doc = {
        "type": "tomo-instructions",
        "generated": "2026-09-02T00:00:00Z",
        "profile": "miyo",
        "action_count": len(actions),
        "actions": actions,
    }
    if version is _DEFAULT_VERSION:
        doc["schema_version"] = "3"
    elif version is not None:
        doc["schema_version"] = version
    fixture = tmp_path / "instructions.json"
    fixture.write_text(json.dumps(doc), encoding="utf-8")

    argv = sys.argv
    stdout, stderr = io.StringIO(), io.StringIO()
    try:
        sys.argv = ["instructions-dryrun.py", str(fixture)]
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = dryrun.main()
    finally:
        sys.argv = argv
    return code, stdout.getvalue(), stderr.getvalue()


def test_dry_run_exits_0_and_describes_each_action(tmp_path):
    actions = [_set_action(), _remove_action()]
    code, out, err = _run(actions, tmp_path)
    assert code == 0, err
    assert "I01" in out
    assert "I02" in out
    assert "unknown kind" not in out
    assert "unknown kind" not in err


def test_action_missing_expected_guard_is_invalid(tmp_path):
    bad = _set_action(id="I03")
    del bad["expected_absent"]
    assert "expected" not in bad and "expected_absent" not in bad

    code, out, err = _run([bad], tmp_path)
    assert code == 1
    assert "I03" in err
    assert "unknown kind" not in err


def test_action_missing_value_for_set_is_invalid(tmp_path):
    bad = _set_action(id="I04")
    del bad["value"]

    code, out, err = _run([bad], tmp_path)
    assert code == 1
    assert "I04" in err


def test_describe_names_note_property_and_change():
    text = dryrun.describe(_set_action())
    assert "100 Inbox/foo.md" in text
    assert "status" in text
    assert "active" in text


def test_describe_faithfully_renders_list_expected_no_normalisation():
    action = _remove_action(expected=["Old MOC", "Other MOC"])
    text = dryrun.describe(action)
    # The raw list, in JSON vocabulary, must appear verbatim — no unwrap, no str() flattening.
    assert json.dumps(["Old MOC", "Other MOC"]) in text


def test_describe_faithfully_renders_null_expected():
    action = _remove_action(expected=None)
    del action["expected"]
    action["expected"] = None
    text = dryrun.describe(action)
    assert "null" in text


def test_edit_frontmatter_registered_in_required_fields():
    assert "edit_frontmatter" in set_check.REQUIRED_FIELDS_BY_KIND


# ──────────────────────────────────────────────────────────────────────────────
# move_asset (spec 031 T4.3) — REQUIRED is a whitelist keyed by action kind;
# an unlisted kind reports "unknown kind" and exits 1 regardless of how
# well-formed the action otherwise is. describe() has its own separate
# if/elif chain that must also gain a move_asset branch, or a well-formed
# action still prints "UNKNOWN ACTION" in the per-action listing.
# ──────────────────────────────────────────────────────────────────────────────

def _move_asset_action(**over) -> dict:
    action = {
        "id": "I05",
        "action": "move_asset",
        "source": "100 Inbox/Attachments/photo.jpg",
        "destination": "Atlas/900 Assets/photo.jpg",
    }
    action.update(over)
    return action


def test_move_asset_dry_run_exits_0_and_describes_each_action(tmp_path):
    actions = [_move_asset_action()]
    code, out, err = _run(actions, tmp_path)
    assert code == 0, err
    assert "I05" in out
    assert "unknown kind" not in out
    assert "unknown kind" not in err


def test_move_asset_missing_destination_is_invalid(tmp_path):
    bad = _move_asset_action(id="I06")
    del bad["destination"]

    code, out, err = _run([bad], tmp_path)
    assert code == 1
    assert "I06" in err
    assert "unknown kind" not in err


def test_move_asset_registered_in_required_fields():
    assert "move_asset" in set_check.REQUIRED_FIELDS_BY_KIND


def test_describe_names_move_asset_source_and_destination():
    text = dryrun.describe(_move_asset_action())
    assert "100 Inbox/Attachments/photo.jpg" in text
    assert "Atlas/900 Assets/photo.jpg" in text
    assert "UNKNOWN ACTION" not in text


# ──────────────────────────────────────────────────────────────────────────────
# Modify actions (spec 051 T3.1, #299): insert_under_marker, replace_section
# (v5 fingerprint), plus the four kinds /review and the garden audit emit.
# ──────────────────────────────────────────────────────────────────────────────

SHA = "0123456789abcdef" * 4
CONTENT_SENTINEL = "SENTINEL-BODY-never-printed"
MATCH_SENTINEL = "SENTINEL-MATCH-never-printed"
REPLACE_SENTINEL = "SENTINEL-REPLACE-never-printed"
PLACEMENT_SENTINEL = "SENTINEL-PLACEMENT-never-printed"
OCCURRENCE_SENTINEL = "SENTINEL-OCCURRENCE-never-printed"
SENTINELS = (CONTENT_SENTINEL, MATCH_SENTINEL, REPLACE_SENTINEL, PLACEMENT_SENTINEL, OCCURRENCE_SENTINEL)

MODIFY_KINDS = ("insert_under_marker", "replace_section", "replace_between_markers",
                "edit_note_text", "remove_up_link", "resolve_dead_link")


def _modify_action(kind: str, **over) -> dict:
    base = {"id": "I01", "action": kind}
    if kind == "insert_under_marker":
        base.update(target_path="Atlas/Foo.md", anchor={"type": "heading", "value": "Notes"},
                    placement="inside", content=CONTENT_SENTINEL)
    elif kind == "replace_section":
        base.update(target_path="Atlas/Foo.md", anchor={"type": "heading", "value": "Notes"},
                    content=CONTENT_SENTINEL, expected_section_sha256=SHA)
    elif kind == "replace_between_markers":
        base.update(target_path="Calendar/2026-W51.md", start_marker="%% s %%", end_marker="%% e %%",
                    scope={"heading": "Habits", "level": 2}, content=CONTENT_SENTINEL, expected_block_sha256=SHA)
    elif kind == "edit_note_text":
        base.update(path="Atlas/Bar.md", match=MATCH_SENTINEL, replace=REPLACE_SENTINEL, occurrence="all")
    elif kind == "remove_up_link":
        base.update(path="Atlas/Bar.md", link="Old MOC")
    elif kind == "resolve_dead_link":
        base.update(path="Atlas/Bar.md", target="Gone Note", replace="")
    base.update(over)
    return base


@pytest.mark.parametrize("kind", MODIFY_KINDS)
def test_modify_kind_registered_in_required_fields(kind):
    assert kind in set_check.REQUIRED_FIELDS_BY_KIND


@pytest.mark.parametrize("kind", MODIFY_KINDS)
def test_modify_kind_dry_run_exits_0(kind, tmp_path):
    code, out, err = _run([_modify_action(kind)], tmp_path, "5")
    assert code == 0, err
    assert "I01" in out
    assert "unknown kind" not in out + err
    assert "UNKNOWN ACTION" not in out


@pytest.mark.parametrize("placement", ["inside", "before", "after"])
def test_insert_under_marker_describes_target_anchor_placement(placement, tmp_path):
    code, out, err = _run([_modify_action("insert_under_marker", placement=placement)], tmp_path, "5")
    assert code == 0, err
    assert f"I01 insert_under_marker: Atlas/Foo.md#Notes ({placement})" in out


def test_replace_section_describes_target_anchor_and_guard(tmp_path):
    code, out, err = _run([_modify_action("replace_section")], tmp_path, "5")
    assert code == 0, err
    assert f"I01 replace_section: Atlas/Foo.md#Notes (guard sha256:{SHA[:12]})" in out


def test_replace_section_without_guard_describes_no_guard():
    action = _modify_action("replace_section")
    del action["expected_section_sha256"]
    assert dryrun.describe(action) == "I01 replace_section: Atlas/Foo.md#Notes (no guard)"


def test_non_heading_anchor_is_shown_with_its_type():
    action = _modify_action("insert_under_marker", anchor={"type": "callout", "value": "[!blocks] Key"})
    assert "Atlas/Foo.md#callout:[!blocks] Key (inside)" in dryrun.describe(action)


def test_describe_replace_between_markers():
    assert dryrun.describe(_modify_action("replace_between_markers")) == (
        "I01 replace_between_markers: Calendar/2026-W51.md#Habits (markers %% s %%..%% e %%)")
    no_scope = _modify_action("replace_between_markers")
    del no_scope["scope"]
    assert "Calendar/2026-W51.md#(note)" in dryrun.describe(no_scope)


def test_describe_edit_note_text():
    assert dryrun.describe(_modify_action("edit_note_text")) == "I01 edit_note_text: Atlas/Bar.md (occurrence=all)"
    first = _modify_action("edit_note_text")
    del first["occurrence"]
    assert dryrun.describe(first) == "I01 edit_note_text: Atlas/Bar.md (occurrence=first)"


def test_describe_remove_up_link():
    assert dryrun.describe(_modify_action("remove_up_link")) == "I01 remove_up_link: Atlas/Bar.md (up:: -[[Old MOC]])"


def test_describe_resolve_dead_link_unlink_and_repoint():
    assert dryrun.describe(_modify_action("resolve_dead_link")) == (
        "I01 resolve_dead_link: Atlas/Bar.md (unlink [[Gone Note]])")
    assert dryrun.describe(_modify_action("resolve_dead_link", replace="[[New]]")) == (
        "I01 resolve_dead_link: Atlas/Bar.md (repoint [[Gone Note]] -> [[New]])")


_REQUIRED_CASES = [
    (kind, field)
    for kind in MODIFY_KINDS
    for field in sorted(_modify_action(kind))
    # scope and occurrence are optional; the fingerprint depends on the version (tested below)
    if field not in ("id", "action", "scope", "occurrence", "expected_section_sha256")
]


@pytest.mark.parametrize("kind,field", _REQUIRED_CASES)
def test_modify_kind_missing_required_field_is_invalid(kind, field, tmp_path):
    bad = _modify_action(kind, id="I07")
    del bad[field]
    code, out, err = _run([bad], tmp_path, "5")
    assert code == 1
    assert "I07" in err
    assert repr(field) in err
    assert "unknown kind" not in err


@pytest.mark.parametrize("kind", ["insert_under_marker", "replace_section"])
@pytest.mark.parametrize("anchor,named", [
    ({"value": "Notes"}, "anchor.type"),
    ({"type": "heading"}, "anchor.value"),
    ("Notes", "anchor.type"),
])
def test_anchor_without_type_or_value_is_invalid(kind, anchor, named, tmp_path):
    code, out, err = _run([_modify_action(kind, id="I08", anchor=anchor)], tmp_path, "5")
    assert code == 1
    assert "I08" in err
    assert named in err


def test_anchor_with_null_value_is_valid(tmp_path):
    action = _modify_action("insert_under_marker", anchor={"type": "heading", "value": None})
    code, out, err = _run([action], tmp_path, "5")
    assert code == 0, err


def test_insert_placement_outside_enum_is_invalid(tmp_path):
    bad = _modify_action("insert_under_marker", id="I09", placement=PLACEMENT_SENTINEL)
    code, out, err = _run([bad], tmp_path, "5")
    assert code == 1
    assert "I09" in err
    assert "invalid" in err
    assert "placement" in err


@pytest.mark.parametrize("occurrence", ["first", "all", None])
def test_edit_note_text_occurrence_in_enum_or_absent_is_valid(occurrence, tmp_path):
    action = _modify_action("edit_note_text", occurrence=occurrence)
    if occurrence is None:
        del action["occurrence"]
    code, out, err = _run([action], tmp_path, "5")
    assert code == 0, err


def test_edit_note_text_occurrence_outside_enum_is_invalid(tmp_path):
    bad = _modify_action("edit_note_text", id="I11", occurrence=OCCURRENCE_SENTINEL)
    code, out, err = _run([bad], tmp_path, "5")
    assert code == 1
    assert "I11" in err
    assert "invalid" in err
    assert "occurrence" in err


def test_describe_shows_question_mark_for_off_enum_occurrence():
    action = _modify_action("edit_note_text", occurrence=OCCURRENCE_SENTINEL)
    assert dryrun.describe(action) == "I01 edit_note_text: Atlas/Bar.md (occurrence=?)"


@pytest.mark.parametrize("version,code_expected", [("5", 1), ("4", 0), ("3", 0)])
def test_replace_section_fingerprint_required_only_in_v5(version, code_expected, tmp_path):
    action = _modify_action("replace_section", id="I10")
    del action["expected_section_sha256"]
    code, out, err = _run([action], tmp_path, version)
    assert code == code_expected, err
    if code_expected:
        assert "I10" in err
        assert "expected_section_sha256" in err


def test_problems_takes_the_doc_version():
    action = _modify_action("replace_section")
    del action["expected_section_sha256"]
    missing5, _ = set_check.problems(action, "5")
    missing4, _ = set_check.problems(action, "4")
    assert "expected_section_sha256" in missing5
    assert missing4 == set()


@pytest.mark.parametrize("version", [None, 5, "6"])
def test_fingerprint_rule_is_exact_string_five(version, tmp_path):
    """Any other version is refused for itself, not for the missing fingerprint."""
    action = _modify_action("replace_section")
    del action["expected_section_sha256"]
    code, out, err = _run([action], tmp_path, version)
    assert code == 1
    assert "/schema_version" in err
    assert "expected_section_sha256" not in err


def test_no_content_is_ever_printed(tmp_path):
    good = [_modify_action(kind, id=f"I{i:02d}") for i, kind in enumerate(MODIFY_KINDS, 1)]
    code, out, err = _run(good, tmp_path, "5")
    assert code == 0, err
    bad = [dict(_modify_action(kind, id=f"I{i:02d}"), target_path=None) for i, kind in enumerate(MODIFY_KINDS, 1)]
    for a in bad:
        a.pop("link", None)
        a.pop("start_marker", None)
    bad.append(_modify_action("insert_under_marker", id="I20", placement=PLACEMENT_SENTINEL))
    bad.append(_modify_action("edit_note_text", id="I22", occurrence=OCCURRENCE_SENTINEL))
    noanchor = _modify_action("replace_section", id="I21")
    del noanchor["anchor"]
    bad.append(noanchor)
    code_bad, out_bad, err_bad = _run(bad, tmp_path, "5")
    assert code_bad == 1
    described = "\n".join(dryrun.describe(a) for a in good + bad)
    for text in (out, err, out_bad, err_bad, described):
        for sentinel in SENTINELS:
            assert sentinel not in text
