#!/usr/bin/env python3
# version: 0.2.0
"""test_051_t3_2_wire_v5.py — the instruction wire moves to v5: `replace_section` carries the section fingerprint
(spec 051 T3.2, ADR-3, ADR-4, CON-6).

The vendored copy is Hashi's 0.36.0 file since spec 052 T3.1, which added the other expectations to the same
version; tests/test_052_schemas_and_set_check.py covers those.

Pinned hash derivation, recompute with:
  git -C ../Hashi show 0.36.0:src/schema/instructions.schema.json | shasum -a 256

Mechanisms each test falsifies:
- the vendored copy not being Hashi's 0.36.0 file byte for byte (an edit, a working-tree copy, the old v4 copy):
  ``test_vendored_copy_is_hashi_0_36_0``, ``test_vendored_copy_matches_the_hashi_tag``
- the producer still declaring "4": ``test_producer_declares_version_5``, ``test_wire_schema_version_reads_5``,
  ``test_every_producer_set_validates_against_both_schemas``
- the producer's conditional missing or differing from Hashi's: ``test_producer_conditional_is_the_contracts``,
  ``test_a_v5_replace_without_the_fingerprint_fails_both_schemas``
- the fingerprint moved into ``replace_section.required`` (breaks v3/v4 sets on the mirror and parity rule 2):
  ``test_the_fingerprint_is_not_in_the_required_list``, ``test_a_v4_replace_without_the_fingerprint_stays_valid_on_the_contract``
- the field's definition or md_peer text drifting from the contract: ``test_producer_field_and_md_peer_are_the_contracts``
- a fingerprint of the wrong shape accepted: ``test_a_malformed_fingerprint_fails_both_schemas``
- the shape manifest left at "4": ``test_shape_manifest_is_at_version_5``

Spec: docs/XDD/specs/051-note-amend/plan/phase-3.md (T3.2)
Ref: SDD/ADR-3; SDD/CON-6; PRD/F5-AC1, F5-AC2
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import jsonschema
import pytest

TESTS_DIR = Path(__file__).resolve().parent
REPO = TESTS_DIR.parent
SCHEMAS = REPO / "tomo" / "schemas"
PRODUCER = SCHEMAS / "instructions.schema.json"
VENDORED = SCHEMAS / "hashi-instructions.schema.json"
MANIFEST = SCHEMAS / "shapes" / "instructions.shape.json"
HASHI_REPO = REPO.parent / "Hashi"
HASHI_TAG = "0.36.0"
VENDORED_SHA256 = "5ca2156d55ea192f69ee0bf4d6aae50e32f30776e684cddbd1cad9ee3198785a"
SCHEMA_PATHS = [PRODUCER, VENDORED]

sys.path.insert(0, str(REPO / "tomo" / "scripts"))
from lib import amend_set, hashi_anchor, note_actions, note_meta  # noqa: E402
from lib import review_actions as ra  # noqa: E402
from lib.amend_meta import AmendMeta  # noqa: E402
from lib.wire_version import wire_schema_version  # noqa: E402
sys.path.insert(0, str(TESTS_DIR))
from wire_v5_fixture import FIELD, FINGERPRINT  # noqa: E402

NOTE = "# Alpha\n\n## Decisions\nOld line\n\n## Next\nCall Bob\n"


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _errors(doc: dict, path: Path) -> list[str]:
    return [e.message for e in jsonschema.Draft202012Validator(_load(path)).iter_errors(doc)]


def _replace(**overrides) -> dict:
    action = {"id": "I01", "action": "replace_section", "target_path": "Atlas/Alpha.md",
              "anchor": {"type": "heading", "value": "Decisions"}, "content": "New line"}
    action.update(overrides)
    return action


def _set(version: str, *actions: dict) -> dict:
    return {"schema_version": version, "type": "tomo-instructions", "generated": "2026-12-23T09:00:00Z",
            "profile": "miyo", "md_peer": "2026-12-23_090000_instructions", "actions": list(actions)}


# ---------------------------------------------------------------- the vendored contract

def test_vendored_copy_is_hashi_0_36_0():
    assert hashlib.sha256(VENDORED.read_bytes()).hexdigest() == VENDORED_SHA256


def test_vendored_copy_matches_the_hashi_tag():
    if not (HASHI_REPO / ".git").exists():
        pytest.skip(f"the Hashi checkout is absent: {HASHI_REPO} not found")
    shown = subprocess.run(["git", "-C", str(HASHI_REPO), "show", f"{HASHI_TAG}:src/schema/instructions.schema.json"],
                           capture_output=True, check=True).stdout
    assert shown == VENDORED.read_bytes()


# ---------------------------------------------------------------- the producer mirrors the contract

def test_producer_declares_version_5():
    assert _load(PRODUCER)["properties"]["schema_version"] == {"const": "5"}
    assert "5" in _load(VENDORED)["properties"]["schema_version"]["enum"]


def test_wire_schema_version_reads_5():
    assert wire_schema_version("instructions.schema.json") == "5"


def test_producer_conditional_is_the_contracts():
    producer, vendored = _load(PRODUCER), _load(VENDORED)
    assert (producer["if"], producer["then"]) == (vendored["if"], vendored["then"])


def test_producer_field_and_md_peer_are_the_contracts():
    producer, vendored = _load(PRODUCER), _load(VENDORED)
    assert producer["$defs"]["replace_section"]["properties"][FIELD] == \
        vendored["$defs"]["replace_section"]["properties"][FIELD]
    assert producer["properties"]["md_peer"] == vendored["properties"]["md_peer"]


@pytest.mark.parametrize("path", SCHEMA_PATHS, ids=lambda p: p.name)
def test_the_fingerprint_is_not_in_the_required_list(path):
    assert FIELD not in _load(path)["$defs"]["replace_section"]["required"]


# ---------------------------------------------------------------- what the wire accepts

@pytest.mark.parametrize("path", SCHEMA_PATHS, ids=lambda p: p.name)
def test_a_v5_replace_with_the_fingerprint_passes_both_schemas(path):
    assert _errors(_set("5", _replace(**{FIELD: FINGERPRINT})), path) == []


@pytest.mark.parametrize("path", SCHEMA_PATHS, ids=lambda p: p.name)
def test_a_v5_replace_without_the_fingerprint_fails_both_schemas(path):
    assert _errors(_set("5", _replace()), path) == [f"'{FIELD}' is a required property"]


@pytest.mark.parametrize("path", SCHEMA_PATHS, ids=lambda p: p.name)
@pytest.mark.parametrize("value", ["AB" * 32, "ab" * 31 + "a", "ab" * 32 + "a", "g" * 64, ""],
                         ids=["upper", "63", "65", "non-hex", "empty"])
def test_a_malformed_fingerprint_fails_both_schemas(path, value):
    assert _errors(_set("5", _replace(**{FIELD: value})), path) != []


def test_a_v4_replace_without_the_fingerprint_stays_valid_on_the_contract():
    assert _errors(_set("4", _replace()), VENDORED) == []
    assert _errors(_set("4", _replace()), PRODUCER) == ["'5' was expected"]


def test_shape_manifest_is_at_version_5():
    manifest = _load(MANIFEST)
    assert manifest["schema_version"] == "5"
    assert {"/if", "/then"} <= set(manifest["nodes"])


# ---------------------------------------------------------------- every producer's set

def _amend_meta(kind: str, placement) -> AmendMeta:
    heading = hashi_anchor.locate(NOTE, "Decisions").heading
    return AmendMeta(stem="2026-12-23_090000", run_id="2026-12-23T09-00-00Z-abc123", created="2026-12-23T09:00:00Z",
                     generated="2026-12-23T09:00:00Z", inbox="100 Inbox/", target="Atlas/Alpha.md",
                     anchor="Decisions", anchor_level=2, kind=kind, placement=placement, note_sha256="a" * 64,
                     section_sha256=hashi_anchor.section_fingerprint(NOTE, heading), profile="miyo")


def _producer_sets() -> dict:
    meta = note_meta.new_meta(stem="s", run_id="r", created="2026-12-23T09:00:00Z", generated="2026-12-23T09:00:00Z",
                              template="Templates/t.md", template_stem="t", source_path=None, inbox="100 Inbox/",
                              title="T", destination="Atlas", default_destination="Atlas/", profile="miyo")
    return {
        "note": note_actions.build_note_instruction_set(meta),
        "amend-insert": amend_set.build_set(_amend_meta("insert", "inside"), "Added line\n", NOTE),
        "amend-replace": amend_set.build_set(_amend_meta("replace", None), "New line\n", NOTE),
        "review-new": ra.build_review_instruction_set(
            ra.ReviewPlan(mode="new", target="Calendar/Weekly/2026-W13.md", target_moved=False, duplicates=[],
                          place={}),
            stem="2026-W13_review", generated="2026-12-23T09:00:00Z", profile="miyo"),
    }


@pytest.mark.parametrize("path", SCHEMA_PATHS, ids=lambda p: p.name)
@pytest.mark.parametrize("producer", ["note", "amend-insert", "amend-replace", "review-new"])
def test_every_producer_set_validates_against_both_schemas(producer, path):
    doc = _producer_sets()[producer]
    assert doc["schema_version"] == "5"
    assert _errors(doc, path) == []
