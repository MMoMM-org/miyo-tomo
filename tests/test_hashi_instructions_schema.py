#!/usr/bin/env python3
# version: 0.4.5
"""test_hashi_instructions_schema.py — JSON Schema validation tests for hashi-instructions.schema.json.

Covers T4.0 (XDD 024 Phase 4): insert_under_marker action $def.
Also validates insert_under_marker against Tomo's producer schema (instructions.schema.json)
to guard against drift between the two copies.

T1.4 (spec 045 Phase 1): replace_section enters the producer schema (first Tomo
emitter, ADR-3) — the former not-in-producer assertion is inverted, not deleted.

Spec: docs/XDD/specs/024-tag-handler-framework/
      docs/XDD/specs/045-weekly-monthly-review/
Handoff contract: _outbox/for-hashi/2026-06-23_tomo-to-hashi_insert-under-marker-action.md
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

_DEPS = "/tmp/claude/py_deps"
if Path(_DEPS).is_dir() and _DEPS not in sys.path:
    sys.path.insert(0, _DEPS)

from jsonschema import ValidationError, validate  # noqa: E402

TESTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TESTS_DIR.parent
SCHEMA_PATH = REPO_ROOT / "tomo" / "schemas" / "hashi-instructions.schema.json"
PRODUCER_SCHEMA_PATH = REPO_ROOT / "tomo" / "schemas" / "instructions.schema.json"
sys.path.insert(0, str(TESTS_DIR))

from wire_v5_fixture import FINGERPRINT  # noqa: E402


@pytest.fixture(scope="module")
def schema() -> dict:
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def producer_schema() -> dict:
    return json.loads(PRODUCER_SCHEMA_PATH.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Helpers — minimal valid envelope + action fixture builders
# ---------------------------------------------------------------------------

def _make_instructions(actions: list) -> dict:
    """Return a minimal valid instruction-set envelope wrapping the given actions."""
    return {
        "schema_version": "5",
        "type": "tomo-instructions",
        "generated": "2026-06-23T14:00:00Z",
        "profile": "miyo",
        "actions": actions,
    }


def _make_insert_under_marker(**overrides) -> dict:
    """Return a minimal valid insert_under_marker action with all required fields."""
    base = {
        "id": "I01",
        "action": "insert_under_marker",
        "target_path": "Efforts/400 On/Tomo Dev Log.md",
        "anchor": {"type": "heading", "value": "Captures"},
        "placement": "inside",
        "content": "### 2026-06-23\n\n- Shipped X (feature)\n- Decided Y (architecture)",
    }
    base.update(overrides)
    return base


# ---------------------------------------------------------------------------
# T4.0 — insert_under_marker happy path
# ---------------------------------------------------------------------------


def test_valid_insert_under_marker_validates(schema):
    """A minimal valid insert_under_marker action passes validation."""
    validate(
        instance=_make_instructions([_make_insert_under_marker()]),
        schema=schema,
    )


def test_valid_insert_under_marker_validates_against_producer_schema(producer_schema):
    """insert_under_marker must also validate against Tomo's producer schema
    (instructions.schema.json).  This test is the RED gate for the drift fix:
    it fails when insert_under_marker is absent from the producer schema and
    passes after the $def + oneOf ref are added."""
    validate(
        instance=_make_instructions([_make_insert_under_marker()]),
        schema=producer_schema,
    )


def test_anchor_callout_type_validates(schema):
    """anchor with type:callout validates — exercises the shared anchor $def's callout branch."""
    action = _make_insert_under_marker(
        anchor={"type": "callout", "value": "[!captures]"}
    )
    validate(instance=_make_instructions([action]), schema=schema)


def test_multiline_content_ok(schema):
    """content with embedded newlines passes validation (multi-line markdown block)."""
    action = _make_insert_under_marker(
        content="### 2026-06-23\n\n- Line one\n- Line two\n\nParagraph here."
    )
    validate(instance=_make_instructions([action]), schema=schema)


# ---------------------------------------------------------------------------
# T4.0 — required field rejections
# ---------------------------------------------------------------------------


def test_missing_content_fails(schema):
    """An insert_under_marker action missing 'content' is rejected."""
    action = _make_insert_under_marker()
    del action["content"]
    with pytest.raises(ValidationError):
        validate(instance=_make_instructions([action]), schema=schema)


def test_missing_target_path_fails(schema):
    """An insert_under_marker action missing 'target_path' is rejected."""
    action = _make_insert_under_marker()
    del action["target_path"]
    with pytest.raises(ValidationError):
        validate(instance=_make_instructions([action]), schema=schema)


def test_missing_anchor_fails(schema):
    """An insert_under_marker action missing 'anchor' is rejected (required shared $def field)."""
    action = _make_insert_under_marker()
    del action["anchor"]
    with pytest.raises(ValidationError):
        validate(instance=_make_instructions([action]), schema=schema)


def test_invalid_placement_fails(schema):
    """An insert_under_marker action with an invalid placement value is rejected."""
    action = _make_insert_under_marker(placement="top")
    with pytest.raises(ValidationError):
        validate(instance=_make_instructions([action]), schema=schema)


# ---------------------------------------------------------------------------
# T4.0 — existing action shapes still validate (regression)
# ---------------------------------------------------------------------------


def test_existing_instructions_no_regression(schema):
    """Existing action types (link_to_moc, update_log_entry) still validate after the new $def."""
    validate(
        instance=_make_instructions([
            {
                "id": "I01",
                "action": "link_to_moc",
                "target_moc": "Tomo Dev Log",
                "anchor": {"type": "heading", "value": "Captures"},
                "placement": "inside",
                "line_to_add": "- [[My Note]]",
            },
            {
                "id": "I02",
                "action": "update_log_entry",
                "daily_note_path": "Calendar/2026-06-23.md",
                "date": "2026-06-23",
                "section": "Daily Log",
                "position": "after_last_line",
                "content": "Worked on tag-handler framework.",
            },
        ]),
        schema=schema,
    )


# ---------------------------------------------------------------------------
# T1.3 (spec 025 Phase 1) — block anchor + replace_section in mirror
# ADR-7: add 'block' to both wire schemas; mirror replace_section, no Tomo emitter
# (superseded for replace_section by spec 045 T1.4 — see below).
# ---------------------------------------------------------------------------

TOMO_PRODUCER_SCHEMA_PATH = REPO_ROOT / "tomo" / "schemas" / "instructions.schema.json"


@pytest.fixture(scope="module")
def tomo_producer_schema() -> dict:
    return json.loads(TOMO_PRODUCER_SCHEMA_PATH.read_text(encoding="utf-8"))


def test_insert_under_marker_with_block_anchor_validates_hashi(schema):
    """insert_under_marker with anchor.type='block' validates against the Hashi mirror schema (ADR-7)."""
    action = _make_insert_under_marker(
        anchor={"type": "block", "value": "| Tool | Action |\n|------|--------|"}
    )
    validate(instance=_make_instructions([action]), schema=schema)


def test_insert_under_marker_with_block_anchor_validates_tomo_producer(tomo_producer_schema):
    """insert_under_marker with anchor.type='block' validates against Tomo's producer schema (ADR-7)."""
    action = _make_insert_under_marker(
        anchor={"type": "block", "value": "| Tool | Action |\n|------|--------|"}
    )
    validate(instance=_make_instructions([action]), schema=tomo_producer_schema)


# Wire v5 (spec 051 T3.2): every replace_section carries the section fingerprint.
def test_replace_section_validates_in_mirror(schema):
    """replace_section action validates in the Hashi mirror schema (ADR-7, no Tomo emitter)."""
    action = {
        "id": "I01",
        "action": "replace_section",
        "target_path": "Efforts/Tomo Dev Log.md",
        "anchor": {"type": "heading", "value": "Captures"},
        "content": "| Date | Summary |\n|------|---------|",
        "expected_section_sha256": FINGERPRINT,
    }
    validate(instance=_make_instructions([action]), schema=schema)


def _make_replace_section(**overrides) -> dict:
    """Return a minimal valid replace_section action with all required fields."""
    base = {
        "id": "I01",
        "action": "replace_section",
        "target_path": "Calendar/302 Weekly/2026-W13.md",
        "anchor": {"type": "heading", "value": "Tomo Review"},
        "content": "%% tomo-review 2026-W13 %%\n\n- Done this week: X\n",
        "expected_section_sha256": FINGERPRINT,
    }
    base.update(overrides)
    return base


def test_replace_section_present_in_tomo_producer(tomo_producer_schema, schema):
    """replace_section IS present in Tomo's producer schema — inverted from the
    spec 025 ADR-7 asymmetry test when spec 045 ADR-3 (/review rerun delivery)
    became its first Tomo emitter. The $def is a verbatim copy of the contract's,
    so the two definitions must be equal, not merely both present."""
    action_refs = {
        entry.get("$ref", "")[len("#/$defs/"):]
        for entry in tomo_producer_schema["properties"]["actions"]["items"]["oneOf"]
    }
    assert "replace_section" in action_refs, (
        "replace_section must be in Tomo's producer schema actions.items.oneOf — "
        "/review emits it for a rerun (spec 045 ADR-3)."
    )
    assert tomo_producer_schema["$defs"]["replace_section"] == schema["$defs"]["replace_section"], (
        "the producer's replace_section $def must be a verbatim copy of the contract's"
    )


def test_replace_section_validates_against_both_schemas(tomo_producer_schema, schema):
    """[spec 045 T1.4] One instruction set carrying replace_section validates
    against the producer schema AND the Hashi mirror — the set /review writes
    is accepted on both sides of the wire."""
    instance = _make_instructions([_make_replace_section()])
    validate(instance=instance, schema=tomo_producer_schema)
    validate(instance=instance, schema=schema)


def test_replace_section_missing_content_fails_in_producer(tomo_producer_schema):
    """[spec 045 T1.4] The producer copy enforces the contract's required set:
    a replace_section without content is refused before it reaches the wire."""
    action = _make_replace_section()
    del action["content"]
    with pytest.raises(ValidationError):
        validate(instance=_make_instructions([action]), schema=tomo_producer_schema)


def test_replace_section_rejects_unknown_property_in_producer(tomo_producer_schema):
    """[spec 045 T1.4] additionalProperties:false carried over with the copy —
    a placement key (valid on insert_under_marker, not here) is refused."""
    action = _make_replace_section(placement="inside")
    with pytest.raises(ValidationError):
        validate(instance=_make_instructions([action]), schema=tomo_producer_schema)


def test_anchor_block_type_in_hashi_schema(schema):
    """The 'block' type is present in the anchor $def enum in the Hashi mirror schema."""
    anchor_enum = schema["$defs"]["anchor"]["properties"]["type"]["enum"]
    assert "block" in anchor_enum, (
        "anchor.$def.type enum must include 'block' in hashi-instructions.schema.json (ADR-7)"
    )


def test_anchor_block_type_in_tomo_producer_schema(tomo_producer_schema):
    """The 'block' type is present in the anchor $def enum in Tomo's producer schema."""
    anchor_enum = tomo_producer_schema["$defs"]["anchor"]["properties"]["type"]["enum"]
    assert "block" in anchor_enum, (
        "anchor.$def.type enum must include 'block' in instructions.schema.json (ADR-7)"
    )


# ---------------------------------------------------------------------------
# move_asset — attachment moves (Hashi 0.20.1, PR #120).
#
# Tomo DOES emit this kind. It is not produced by the deterministic renderer
# (_build_move_note_actions only ever moves Tomo-rendered .md notes), but by
# session-composed instruction sets — e.g. the cross-vault import that first
# surfaced the need, which emitted 8 move_asset actions for .jpg/.png files.
# Both schemas must therefore accept it: the mirror because Hashi executes it,
# and the producer because Tomo writes it.
# ---------------------------------------------------------------------------

def _make_move_asset(**overrides) -> dict:
    """Return a minimal valid move_asset action with all required fields."""
    base = {
        "id": "I15",
        "action": "move_asset",
        "source": "100 Inbox/Images/karte.jpg",
        "destination": "Atlas/290 Assets/295 Attachments/karte.jpg",
        "applied": False,
    }
    base.update(overrides)
    return base


@pytest.mark.parametrize("schema_name", ["schema", "producer_schema"])
def test_move_asset_valid_in_both_schemas(request, schema_name):
    """A well-formed move_asset validates against the mirror AND the producer schema."""
    target = request.getfixturevalue(schema_name)
    validate(instance=_make_instructions([_make_move_asset()]), schema=target)


@pytest.mark.parametrize("schema_name", ["schema", "producer_schema"])
@pytest.mark.parametrize("missing", ["source", "destination", "action", "id"])
def test_move_asset_requires_core_fields(request, schema_name, missing):
    """Dropping any required field is rejected by both schemas."""
    target = request.getfixturevalue(schema_name)
    action = _make_move_asset()
    del action[missing]
    with pytest.raises(ValidationError):
        validate(instance=_make_instructions([action]), schema=target)


@pytest.mark.parametrize("schema_name", ["schema", "producer_schema"])
def test_move_asset_rejects_move_note_only_fields(request, schema_name):
    """additionalProperties:false — move_note's note-specific fields are not carried.

    Hashi deliberately did not mirror title/parent_mocs/tags/source_inbox_item onto
    move_asset; emitting one must fail loudly rather than be silently dropped.
    """
    target = request.getfixturevalue(schema_name)
    for extra in ("title", "parent_mocs", "tags", "source_inbox_item"):
        action = _make_move_asset(**{extra: "x" if extra in ("title", "source_inbox_item") else []})
        with pytest.raises(ValidationError):
            validate(instance=_make_instructions([action]), schema=target)


def test_move_asset_present_in_producer_schema_oneof(tomo_producer_schema):
    """move_asset must be reachable from the producer schema's actions.items.oneOf.

    Regression guard: it was initially added to the mirror only, on the incorrect
    assumption that Tomo had no emitter. A session-composed instruction set then
    failed validation against the producer schema while applying cleanly in Hashi.
    """
    action_refs = {
        entry.get("$ref", "")[len("#/$defs/"):]
        for entry in tomo_producer_schema["properties"]["actions"]["items"]["oneOf"]
    }
    assert "move_asset" in action_refs


# ---------------------------------------------------------------------------
# delete_source.depends_on (spec 036 T1.1/T4.1) — required, not just present.
# ---------------------------------------------------------------------------

def _make_delete_source(**overrides) -> dict:
    """Return a minimal valid delete_source action with all required fields."""
    base = {
        "id": "I01",
        "action": "delete_source",
        "source_path": "100 Inbox/dresden.md",
        "reason": "Origin consumed by 1 atomic.",
        "depends_on": [],
        "expected_body_sha256": "ab" * 32,
    }
    base.update(overrides)
    return base


@pytest.mark.parametrize("schema_name", ["schema", "producer_schema"])
def test_delete_source_with_depends_on_validates(request, schema_name):
    """A well-formed delete_source, carrying depends_on, validates against
    both the mirror and the producer schema."""
    target = request.getfixturevalue(schema_name)
    validate(instance=_make_instructions([_make_delete_source()]), schema=target)


@pytest.mark.parametrize("schema_name", ["schema", "producer_schema"])
def test_delete_source_missing_depends_on_fails(request, schema_name):
    """depends_on is REQUIRED, not merely an accepted property: an otherwise
    valid delete_source that omits it must fail validation. This is the test
    that distinguishes 'required' from 'present in the schema' — a schema
    that only added depends_on as an optional property would pass every
    other test in this file yet let this one through undetected."""
    target = request.getfixturevalue(schema_name)
    action = _make_delete_source()
    del action["depends_on"]
    with pytest.raises(ValidationError):
        validate(instance=_make_instructions([action]), schema=target)
