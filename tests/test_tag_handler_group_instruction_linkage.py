#!/usr/bin/env python3
# version: 0.3.4
"""test_tag_handler_group_instruction_linkage.py — T4.1 (spec 024 Phase 4).

Covers the approval→render linkage that turns an APPROVED tag-handler group
into a Hashi insert_under_marker instruction. Four coordinated units:
  1. tag-handler-group.group_id        — deterministic, markdown-safe slug.
  2. suggestions-reducer render         — group_id surfaces in the rendered block.
  3. suggestion-parser                  — approved group ids extracted (skipped NOT).
  4. instruction-render                 — one insert_under_marker per approved group;
                                          marker stripped to anchor value; content
                                          = composed_block (multi-line preserved);
                                          skipped group → no instruction.
Also validates an emitted instruction against hashi-instructions.schema.json.

Fixtures conform to tomo/schemas/tag-handler-group.schema.json.
Spec: docs/XDD/specs/024-tag-handler-framework/solution.md §6.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import pytest

TESTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TESTS_DIR.parent
SCRIPTS_DIR = REPO_ROOT / "tomo" / "scripts"
SCHEMA_DIR = REPO_ROOT / "tomo" / "schemas"

_DEPS = "/tmp/claude/py_deps"
if Path(_DEPS).is_dir() and _DEPS not in sys.path:
    sys.path.insert(0, _DEPS)

sys.path.insert(0, str(SCRIPTS_DIR))


def _load(mod_name: str, filename: str):
    """Load a hyphenated top-level script as a module — house pattern."""
    spec = importlib.util.spec_from_file_location(mod_name, SCRIPTS_DIR / filename)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


_group_mod = _load("tag_handler_group", "tag-handler-group.py")
_reducer_mod = _load("suggestions_reducer", "suggestions-reducer.py")
_parser_mod = _load("suggestion_parser", "suggestion-parser.py")
_render_mod = _load("instruction_render", "instruction-render.py")
_diff_mod = _load("instructions_diff", "instructions-diff.py")

import lib.render_source_actions as _render_source_actions_mod  # noqa: E402
from source_hash_helpers import with_source_hashes  # noqa: E402

group_id = _group_mod.group_id
render_tag_handler_group = _reducer_mod.render_tag_handler_group
render_tag_handler_updates_block = _reducer_mod.render_tag_handler_updates_block
parse_tag_handler_groups = _parser_mod.parse_tag_handler_groups
parse_tag_handler_keep_source = _parser_mod.parse_tag_handler_keep_source
_build_insert_under_marker_actions = _render_mod._build_insert_under_marker_actions
_build_delete_source_actions = _render_mod._build_delete_source_actions
build_actions = _render_mod.build_actions
_marker_to_anchor_value = _render_mod._marker_to_anchor_value
_load_tag_handler_groups = _render_mod._load_tag_handler_groups

# Minimal config for build_actions (mirrors tests/test-008-phase1.py CFG).
_CFG = {
    "concepts.inbox": "100 Inbox/",
    "concepts.calendar.granularities.daily.path": "Calendar/301 Daily/",
    "daily_log.heading": "Daily Log",
    "daily_log.heading_level": 2,
    "profile": "miyo",
}

from jsonschema import validate as _validate  # noqa: E402

INSTRUCTIONS_SCHEMA = json.loads(
    (SCHEMA_DIR / "hashi-instructions.schema.json").read_text(encoding="utf-8")
)


# ── Fixtures ──────────────────────────────────────────────────────────────────


def _group(
    *,
    handler: str = "tsukai",
    target_path: str | None = "Efforts/400 On/Tomo Dev Log.md",
    marker: str = "## Captures",
    composed_block: str = "### 2026-06-23\n\n- Shipped X (feature)\n- Decided Y (architecture)",
    source_paths: list[str] | None = None,
    placement: str | None = "inside",
    compose_mode: str | None = "llm_directive",
) -> dict:
    """Build a minimal valid tag-handler-group result fixture."""
    g: dict[str, Any] = {
        "schema_version": "1",
        "handler": handler,
        "target_path": target_path,
        "marker": marker,
        "composed_block": composed_block,
        "source_paths": source_paths or ["100 Inbox/MiYo-Tsukai-Tomo-cap-1.md"],
    }
    if placement is not None:
        g["placement"] = placement
    if compose_mode is not None:
        g["compose_mode"] = compose_mode
    return g


def _wrap_instructions(actions: list[dict]) -> dict:
    """Wrap actions in a minimal valid tomo-instructions doc for schema validation."""
    return {
        "schema_version": "5",
        "type": "tomo-instructions",
        "generated": "2026-06-23T12:00:00Z",
        "profile": "miyo",
        "actions": actions,
    }


# ── 1. group_id — deterministic & distinct ────────────────────────────────────


def test_group_id_deterministic():
    """Same (handler, target_path) → same id; different pair → different id."""
    g1 = _group(handler="tsukai", target_path="Efforts/Tomo Dev Log.md")
    g2 = _group(handler="tsukai", target_path="Efforts/Tomo Dev Log.md")
    assert group_id(g1) == group_id(g2)

    g3 = _group(handler="tsukai", target_path="Efforts/Kado Dev Log.md")
    assert group_id(g1) != group_id(g3)
    g4 = _group(handler="reading-log", target_path="Efforts/Tomo Dev Log.md")
    assert group_id(g1) != group_id(g4)


def test_group_id_markdown_safe():
    """The id has no spaces or markdown-special chars (embeddable in a suggestion)."""
    gid = group_id(_group())
    assert " " not in gid
    assert all(c.isalnum() or c == "-" for c in gid), gid
    assert gid.startswith("th-")


def test_group_id_null_target_well_formed():
    """A null target_path still yields a well-formed id (group never emits anyway)."""
    gid = group_id(_group(target_path=None))
    assert gid.startswith("th-")
    assert " " not in gid


# ── 2. reducer renders the group id ───────────────────────────────────────────


def test_reducer_renders_group_id():
    """render_tag_handler_group surfaces group_id(group) in its block."""
    g = _group()
    block = render_tag_handler_group(g)
    assert group_id(g) in block
    # Embedded as a **Group:** field line so the parser can extract it.
    assert f"**Group:** `{group_id(g)}`" in block


# ── 3. parser extracts approved ids (skipped NOT) ─────────────────────────────


def _render_section(groups: list[dict]) -> str:
    """Render the full ## Tag-Handler Updates markdown section for a list of groups."""
    return render_tag_handler_updates_block(groups)


def test_parser_extracts_approved_group_id():
    """A group whose Approve box is [x] is extracted by its id."""
    g = _group()
    md = _render_section([g])
    approved = parse_tag_handler_groups(md)
    assert approved == [group_id(g)]


def test_skipped_group_not_extracted():
    """A group ticked [x] Skip (Approve unchecked) is NOT in the approved set."""
    g = _group()
    md = _render_section([g])
    # Flip the default `- [x] Approve` / `- [ ] Skip` to Skip.
    md_skipped = md.replace("- [x] Approve", "- [ ] Approve").replace(
        "- [ ] Skip", "- [x] Skip"
    )
    approved = parse_tag_handler_groups(md_skipped)
    assert approved == []


def test_parser_mixed_approve_skip():
    """Two groups, one approved one skipped → only the approved id returned."""
    g_yes = _group(handler="tsukai", target_path="Efforts/Tomo Dev Log.md")
    g_no = _group(handler="reading-log", target_path="Atlas/Reading Log.md")
    md = _render_section([g_yes, g_no])
    # Skip the SECOND group only — flip its checkboxes in isolation by slicing.
    gid_no = group_id(g_no)
    idx = md.index(f"**Group:** `{gid_no}`")
    head, tail = md[:idx], md[idx:]
    tail = tail.replace("- [x] Approve", "- [ ] Approve", 1).replace(
        "- [ ] Skip", "- [x] Skip", 1
    )
    md = head + tail
    approved = parse_tag_handler_groups(md)
    assert approved == [group_id(g_yes)]


def test_parser_absent_section():
    """A doc with no Tag-Handler Updates section → empty list."""
    assert parse_tag_handler_groups("## Suggestions\n\nnothing here\n") == []


# ── 4. marker → anchor value ──────────────────────────────────────────────────


def test_marker_to_anchor_value_strip():
    """'## Captures' → 'Captures' (leading #-run + single space stripped)."""
    assert _marker_to_anchor_value("## Captures") == "Captures"
    assert _marker_to_anchor_value("# Top") == "Top"
    assert _marker_to_anchor_value("###  Spaced") == "Spaced"  # extra leading space trimmed
    assert _marker_to_anchor_value("No Hashes") == "No Hashes"
    assert _marker_to_anchor_value("  ## Padded  ") == "Padded"


# ── 5. render emits insert_under_marker for approved group ────────────────────


def test_render_emits_insert_under_marker():
    """An approved group → one insert_under_marker with the expected shape."""
    g = _group()
    actions, _ = _build_insert_under_marker_actions([g], [group_id(g)], [0])
    assert len(actions) == 1
    a = actions[0]
    assert a["action"] == "insert_under_marker"
    assert a["target_path"] == "Efforts/400 On/Tomo Dev Log.md"
    assert a["anchor"] == {"type": "heading", "value": "Captures"}
    assert a["placement"] == "inside"
    assert a["content"] == g["composed_block"]
    assert a["id"].startswith("I")


def test_render_emits_validates_against_schema():
    """An emitted insert_under_marker action validates against the Hashi schema."""
    g = _group()
    actions, _ = _build_insert_under_marker_actions([g], [group_id(g)], [0])
    for a in actions:
        a["applied"] = False  # build_actions stamps this; mirror it here
    _validate(instance=_wrap_instructions(actions), schema=INSTRUCTIONS_SCHEMA)


def test_skipped_group_no_instruction():
    """A group NOT in the approved set produces NO instruction."""
    g = _group()
    actions, _ = _build_insert_under_marker_actions([g], [], [0])
    assert actions == []
    # Approved set names a DIFFERENT id → still nothing.
    actions, _ = _build_insert_under_marker_actions([g], ["th-other-x"], [0])
    assert actions == []


def test_content_is_composed_block_multiline():
    """content equals composed_block verbatim — embedded newlines preserved."""
    block = "### 2026-06-23\n\n- line one\n- line two\n\n- after blank"
    g = _group(composed_block=block)
    actions, _ = _build_insert_under_marker_actions([g], [group_id(g)], [0])
    assert actions[0]["content"] == block
    assert "\n" in actions[0]["content"]


def test_placement_default_inside():
    """A group with no placement defaults to 'inside'."""
    g = _group(placement=None)
    actions, _ = _build_insert_under_marker_actions([g], [group_id(g)], [0])
    assert actions[0]["placement"] == "inside"


def test_placement_after_prepends_blank_line():
    """placement='after' guarantees a blank line between heading and content.

    Hashi inserts content verbatim immediately after the heading line, so Tomo
    prepends a newline to keep the block off the heading line (top-of-section).
    """
    block = "### 2026-06-24\n\n- Shipped Z"
    g = _group(placement="after", composed_block=block)
    actions, _ = _build_insert_under_marker_actions([g], [group_id(g)], [0])
    assert actions[0]["placement"] == "after"
    assert actions[0]["content"] == "\n" + block


def test_placement_after_no_double_blank_when_already_leading_newline():
    """Idempotent: content already starting with a newline is not doubled."""
    block = "\n### 2026-06-24\n\n- Shipped Z"
    g = _group(placement="after", composed_block=block)
    actions, _ = _build_insert_under_marker_actions([g], [group_id(g)], [0])
    assert actions[0]["content"] == block


def test_placement_inside_content_verbatim():
    """placement='inside' leaves content verbatim — no blank-line prepend."""
    block = "### 2026-06-24\n\n- Shipped Z"
    g = _group(placement="inside", composed_block=block)
    actions, _ = _build_insert_under_marker_actions([g], [group_id(g)], [0])
    assert actions[0]["content"] == block


def test_null_target_group_no_instruction():
    """An approved group with a null target_path emits no path-less instruction."""
    g = _group(target_path=None)
    actions, _ = _build_insert_under_marker_actions([g], [group_id(g)], [0])
    assert actions == []


# ── 6. end-to-end reducer→parser→render gate ──────────────────────────────────


def test_end_to_end_approved_then_render():
    """Render section → parse approved ids → emit instruction for the approved group."""
    g = _group()
    md = _render_section([g])
    approved = parse_tag_handler_groups(md)
    actions, _ = _build_insert_under_marker_actions([g], approved, [0])
    assert len(actions) == 1
    assert actions[0]["target_path"] == g["target_path"]
    assert actions[0]["content"] == g["composed_block"]


# ── 7. failure path: malformed group file skipped (L1) ────────────────────────


def test_malformed_group_file_is_skipped(tmp_path):
    """_load_tag_handler_groups skips an unparseable JSON file and returns only
    the valid group — no crash (Constitution L1 failure-path coverage)."""
    (tmp_path / "bad.json").write_text("not json{", encoding="utf-8")
    good = _group()
    (tmp_path / "good.json").write_text(json.dumps(good), encoding="utf-8")

    loaded = _load_tag_handler_groups(str(tmp_path))
    assert loaded == [good]


# ── 8. block-anchor emission (spec 025 / T5.1) ───────────────────────────────


_TABLE_ANCHOR_VALUE = "| Date | Type | Description |\n| --- | --- | --- |"
_TABLE_ROW = "| 2026-06-25 | fix | landed |"


def _group_with_output_format(
    *,
    structure: str = "table_row",
    order: str = "newest_first",
    resolved_anchor_type: str = "block",
    resolved_anchor_value: str = _TABLE_ANCHOR_VALUE,
    resolved_anchor_placement: str = "after",
    composed_block: str = _TABLE_ROW,
    placement: str | None = "after",
) -> dict:
    """Build a group-result fixture with output_format + resolved_anchor (spec 025).

    Shape mirrors tag-handler-group.schema.json exactly.
    """
    g = _group(composed_block=composed_block, placement=placement)
    g["output_format"] = {
        "structure": structure,
        "order": order,
        "granularity": "per_item",
        "cells": [{"field": "date"}, {"field": "type"}, {"synthesize": "one-line summary"}],
    }
    g["resolved_anchor"] = {
        "type": resolved_anchor_type,
        "value": resolved_anchor_value,
        "placement": resolved_anchor_placement,
    }
    return g


def test_block_anchor_emitted_for_table_newest_first():
    """table_row + newest_first → anchor.type=block, value byte-identical, placement=after."""
    g = _group_with_output_format()
    actions, _ = _build_insert_under_marker_actions([g], [group_id(g)], [0])
    assert len(actions) == 1
    a = actions[0]
    assert a["action"] == "insert_under_marker"
    assert a["anchor"]["type"] == "block"
    assert a["anchor"]["value"] == _TABLE_ANCHOR_VALUE  # byte-exact
    assert a["placement"] == "after"


def test_block_anchor_value_byte_exact():
    """The block anchor value is NOT re-pretty-printed — it must be byte-identical
    to resolved_anchor.value including embedded newlines and whitespace."""
    custom_value = "| A | B |\n| -- | -- |"
    g = _group_with_output_format(resolved_anchor_value=custom_value)
    actions, _ = _build_insert_under_marker_actions([g], [group_id(g)], [0])
    assert actions[0]["anchor"]["value"] == custom_value


def test_block_anchor_no_leading_blank_line_in_content():
    """CRITICAL: block-anchor table case MUST NOT prepend a blank line to content.

    The legacy heading-after path prepends '\\n' for readability (lines 1179-1180
    in the pre-T5.1 code). For a block-anchor table insertion, that blank line
    would land between the separator row and the first data row — breaking the
    Markdown table. The block-anchor path must skip the '\\n' prepend entirely.
    """
    g = _group_with_output_format(composed_block=_TABLE_ROW, placement="after")
    actions, _ = _build_insert_under_marker_actions([g], [group_id(g)], [0])
    content = actions[0]["content"]
    assert not content.startswith("\n"), (
        f"Block-anchor content must NOT start with a blank line; got: {content!r}"
    )
    assert content == _TABLE_ROW


def test_heading_anchor_emitted_for_append_order():
    """table_row + append (or list_item) → heading anchor (existing path), not block."""
    g = _group_with_output_format(
        structure="table_row",
        order="append",
        resolved_anchor_type="heading",
        resolved_anchor_value="Captures",
        resolved_anchor_placement="inside",
        placement="inside",
    )
    actions, _ = _build_insert_under_marker_actions([g], [group_id(g)], [0])
    a = actions[0]
    assert a["anchor"]["type"] == "heading"
    assert a["anchor"]["value"] == "Captures"
    assert a["placement"] == "inside"


def test_heading_anchor_emitted_for_list_item():
    """list_item structure → heading anchor (not block), regardless of order.

    Also covers the structured heading+after blank-line prepend path: the
    composed_block must receive a leading '\\n' (same as the legacy heading path).
    Mutation guard: deleting the prepend line in instruction-render.py would
    leave this assertion red.
    """
    g = _group_with_output_format(
        structure="list_item",
        order="newest_first",
        resolved_anchor_type="heading",
        resolved_anchor_value="Captures",
        resolved_anchor_placement="after",
        placement="after",
    )
    actions, _ = _build_insert_under_marker_actions([g], [group_id(g)], [0])
    a = actions[0]
    assert a["anchor"]["type"] == "heading"
    assert a["anchor"]["value"] == "Captures"
    # placement=after on a heading anchor must prepend a blank line (top-of-section).
    assert a["content"] == "\n" + _TABLE_ROW


def test_heading_anchor_after_structured_no_double_blank():
    """Idempotent: structured heading+after path does not double-prefix content
    that already starts with a newline."""
    already_prefixed = "\n" + _TABLE_ROW
    g = _group_with_output_format(
        structure="list_item",
        order="newest_first",
        resolved_anchor_type="heading",
        resolved_anchor_value="Captures",
        resolved_anchor_placement="after",
        placement="after",
        composed_block=already_prefixed,
    )
    actions, _ = _build_insert_under_marker_actions([g], [group_id(g)], [0])
    assert actions[0]["content"] == already_prefixed


def test_no_output_format_unchanged_heading_path():
    """A group WITHOUT output_format/resolved_anchor → existing heading+inside path
    is UNCHANGED (backward-compat guarantee).

    heading anchor value is derived from the marker via _marker_to_anchor_value;
    placement defaults to 'inside'; content is composed_block verbatim.
    """
    block = "### 2026-06-25\n\n- Shipped Y (feature)"
    g = _group(composed_block=block, placement="inside")
    # Confirm no output_format key present.
    assert "output_format" not in g
    actions, _ = _build_insert_under_marker_actions([g], [group_id(g)], [0])
    a = actions[0]
    assert a["anchor"]["type"] == "heading"
    assert a["anchor"]["value"] == "Captures"
    assert a["placement"] == "inside"
    assert a["content"] == block


def test_block_anchor_validates_against_instructions_schema():
    """An emitted block-anchor action validates against instructions.schema.json
    (spec 025 T5.2 — schema must now include 'block' in anchor.type enum).

    Uses the Tomo producer schema (instructions.schema.json) rather than the
    Hashi consumer schema (hashi-instructions.schema.json used at module level):
    instruction-render.py is the producer and must satisfy the producer-side
    contract. Both schemas carry 'block' in anchor.type — this test pins the
    producer contract specifically.
    """
    g = _group_with_output_format()
    actions, _ = _build_insert_under_marker_actions([g], [group_id(g)], [0])
    for a in actions:
        a["applied"] = False
    # Producer-side contract: instructions.schema.json (not hashi-instructions.schema.json).
    INSTRUCTIONS_SCHEMA_LOCAL = json.loads(
        (SCHEMA_DIR / "instructions.schema.json").read_text(encoding="utf-8")
    )
    _validate(instance=_wrap_instructions(actions), schema=INSTRUCTIONS_SCHEMA_LOCAL)


# ── 9. tag-handler source deletion + Keep-origin opt-out ─────────────────────


def _delete_sources(group, *, approved, kept=None):
    """Run _build_delete_source_actions for a single tag-handler group in isolation
    (no atomic/daily/skip inputs) and return the emitted delete_source actions.

    Threads the insert-id map from _build_insert_under_marker_actions (spec 036
    T1.3) through the same counter, mirroring how build_actions calls the two
    builders in sequence. Omitting the map would silently give every emitted
    delete `depends_on: []` — the wrong-but-passing state this task closes.

    Thin wrapper over _inserts_and_deletes (defined below in this file; Python
    resolves the call at call time, so the forward reference is fine) — same
    two builders, same counter, same arguments, just discarding the inserts.
    """
    _inserts, deletes = _inserts_and_deletes(group, approved=approved, kept=kept)
    return deletes


def test_approved_group_emits_delete_source_per_source_path():
    """An approved, non-kept group → one delete_source per source_path (happy)."""
    srcs = [
        "100 Inbox/202606242049_a.md",
        "100 Inbox/202606260908_b.md",
        "100 Inbox/202606261644_c.md",
    ]
    g = _group(target_path="Efforts/Tomo Dev Log.md", source_paths=srcs)
    actions = _delete_sources(g, approved=[group_id(g)])
    assert [a["source_path"] for a in actions] == srcs
    assert all(a["action"] == "delete_source" for a in actions)
    assert all(
        a["reason"] == "Source consolidated into Efforts/Tomo Dev Log.md by tsukai handler."
        for a in actions
    )


def test_kept_group_emits_no_delete_source():
    """A group opted out via Keep origin → zero deletes (denial)."""
    g = _group(source_paths=["100 Inbox/x.md"])
    assert _delete_sources(g, approved=[group_id(g)], kept=[group_id(g)]) == []


def test_skipped_group_emits_no_delete_source():
    """A group not in the approved set → zero deletes (denial)."""
    g = _group(source_paths=["100 Inbox/x.md"])
    assert _delete_sources(g, approved=[]) == []


def test_tag_handler_delete_source_validates_against_schema(tmp_path):
    """An emitted tag-handler delete_source conforms to the instructions schema."""
    g = _group(source_paths=["100 Inbox/x.md"])
    actions = with_source_hashes(_delete_sources(g, approved=[group_id(g)]), tmp_path)
    for a in actions:
        a["applied"] = False
    _validate(instance=_wrap_instructions(actions), schema=INSTRUCTIONS_SCHEMA)


def test_delete_source_after_insert_in_build_actions():
    """Full build_actions: the tag-handler delete_source lands AFTER its
    insert_under_marker (positional ordering contract — Hashi applies in order)."""
    g = _group(target_path="Efforts/Tomo Dev Log.md", source_paths=["100 Inbox/x.md"])
    actions, _skipped_assets = build_actions(
        [], [], [], [], _CFG,
        tag_handler_groups=[g],
        approved_tag_handler_group_ids=[group_id(g)],
    )
    insert_idx = next(
        i for i, a in enumerate(actions) if a["action"] == "insert_under_marker"
    )
    delete_idx = next(
        i for i, a in enumerate(actions)
        if a["action"] == "delete_source" and a["source_path"] == "100 Inbox/x.md"
    )
    assert delete_idx > insert_idx


def test_build_actions_keep_source_suppresses_delete():
    """build_actions honors tag_handler_keep_source_group_ids end-to-end (denial)."""
    g = _group(source_paths=["100 Inbox/x.md"])
    actions, _skipped_assets = build_actions(
        [], [], [], [], _CFG,
        tag_handler_groups=[g],
        approved_tag_handler_group_ids=[group_id(g)],
        tag_handler_keep_source_group_ids=[group_id(g)],
    )
    assert not any(a["action"] == "delete_source" for a in actions)


# ── 9b. shared appliability predicate (spec 036 T3.1) ─────────────────────────
# A "tag-handler group" whose target_path is unresolvable must produce ZERO
# insert_under_marker AND ZERO delete_source — the two loops must agree. Today
# they don't: the insert builder skips, the delete loop (site 4) doesn't. See
# docs/XDD/specs/036-delete-outlives-its-justification/plan/phase-3.md T3.1.


def test_unresolvable_target_group_emits_zero_insert_and_zero_delete():
    """An approved group with NO resolvable target_path emits zero
    insert_under_marker AND zero delete_source — the insert and delete loops
    must agree (PRD/F3-AC1)."""
    g = _group(target_path=None, source_paths=["100 Inbox/x.md"])
    actions, _skipped_assets = build_actions(
        [], [], [], [], _CFG,
        tag_handler_groups=[g],
        approved_tag_handler_group_ids=[group_id(g)],
    )
    inserts = [a for a in actions if a["action"] == "insert_under_marker"]
    deletes = [a for a in actions if a["action"] == "delete_source"]
    assert inserts == []
    assert deletes == []


def test_unresolvable_target_three_sources_emits_zero_deletes():
    """A group of three sources with no target emits ZERO deletes — not one,
    not two (PRD/F3-AC3): the count attributable to an unresolvable group is
    exactly zero."""
    srcs = [
        "100 Inbox/202606242049_a.md",
        "100 Inbox/202606260908_b.md",
        "100 Inbox/202606261644_c.md",
    ]
    g = _group(target_path=None, source_paths=srcs)
    actions = _delete_sources(g, approved=[group_id(g)])
    assert len(actions) == 0


def test_resolvable_target_group_unaffected_one_insert_one_delete_per_source():
    """A group WITH a resolvable target behaves exactly as before: one insert
    and one delete per source (PRD/F3-AC2 — regression guard, unchanged
    behaviour)."""
    srcs = ["100 Inbox/a.md", "100 Inbox/b.md"]
    g = _group(target_path="Efforts/Tomo Dev Log.md", source_paths=srcs)
    actions, _skipped_assets = build_actions(
        [], [], [], [], _CFG,
        tag_handler_groups=[g],
        approved_tag_handler_group_ids=[group_id(g)],
    )
    inserts = [a for a in actions if a["action"] == "insert_under_marker"]
    deletes = [a for a in actions if a["action"] == "delete_source"]
    assert len(inserts) == 1
    assert len(deletes) == len(srcs)


def test_both_sites_move_together_when_the_predicate_says_no(monkeypatch):
    """Monkeypatch the shared predicate to return False for a group that would
    otherwise be fully appliable (resolvable target, approved) — both outputs
    must move together: zero inserts AND zero deletes. If either site still
    emits, it is not consulting the shared predicate (ADR-5)."""
    g = _group(target_path="Efforts/Tomo Dev Log.md", source_paths=["100 Inbox/x.md"])
    monkeypatch.setattr(
        _render_source_actions_mod, "_tag_handler_group_has_resolvable_target", lambda group: False
    )
    actions, _skipped_assets = build_actions(
        [], [], [], [], _CFG,
        tag_handler_groups=[g],
        approved_tag_handler_group_ids=[group_id(g)],
    )
    inserts = [a for a in actions if a["action"] == "insert_under_marker"]
    deletes = [a for a in actions if a["action"] == "delete_source"]
    assert inserts == []
    assert deletes == []


# ── 9c. site 4 depends_on names its group's insert id (spec 036 T1.3) ────────
# The unresolvable-target case is covered above (9b) — no insert is built there,
# so no id exists to name, and that gap is already closed. Here every group DOES
# have a resolvable target, so an insert is always built; these tests pin the
# id relation between that insert and the group's deletes.


def _inserts_and_deletes(group, *, approved, kept=None):
    """Both builders, one counter — the id relation is real, not stipulated."""
    counter = [0]
    inserts, insert_ids_by_group = _build_insert_under_marker_actions(
        [group], approved, counter,
    )
    deletes = _build_delete_source_actions(
        [], [], [], [], "100 Inbox/", counter,
        tag_handler_groups=[group],
        approved_tag_handler_group_ids=approved,
        keep_source_group_ids=kept or [],
        insert_action_ids_by_group=insert_ids_by_group,
    )
    return inserts, deletes


def test_site4_delete_names_its_group_insert_id():
    """One approved group, resolvable target, one source → the delete's
    depends_on names the insert's own id (PRD/F5-AC1). Falsifies depends_on
    == [] and any depends_on not equal to the insert's actual id."""
    g = _group(target_path="Efforts/Tomo Dev Log.md", source_paths=["100 Inbox/x.md"])
    inserts, deletes = _inserts_and_deletes(g, approved=[group_id(g)])
    assert len(inserts) == 1
    assert len(deletes) == 1
    insert_id = inserts[0]["id"]
    assert deletes[0]["depends_on"] == [insert_id]


def test_site4_three_sources_share_one_insert_id():
    """A group of three sources → three deletes, all naming the SAME insert id
    (SDD/Complex Logic). Falsifies per-source ids [[id1],[id2],[id3]]."""
    srcs = [
        "100 Inbox/202606242049_a.md",
        "100 Inbox/202606260908_b.md",
        "100 Inbox/202606261644_c.md",
    ]
    g = _group(target_path="Efforts/Tomo Dev Log.md", source_paths=srcs)
    inserts, deletes = _inserts_and_deletes(g, approved=[group_id(g)])
    insert_id = inserts[0]["id"]
    assert len(deletes) == 3
    assert [d["depends_on"] for d in deletes] == [[insert_id]] * 3


def test_site4_depends_on_is_never_empty_for_an_emitted_delete():
    """Every emitted delete for a resolvable, approved group carries a non-empty
    depends_on. Falsifies the [] default leaking through a missed lookup."""
    srcs = ["100 Inbox/a.md", "100 Inbox/b.md"]
    g = _group(target_path="Efforts/Tomo Dev Log.md", source_paths=srcs)
    _inserts, deletes = _inserts_and_deletes(g, approved=[group_id(g)])
    assert deletes
    assert all(d["depends_on"] for d in deletes)


def test_site4_two_groups_do_not_share_insert_ids():
    """Two approved groups with different targets → each group's deletes name
    its OWN insert id, never the other's. Falsifies a lookup keyed too coarsely
    (first-insert-wins, or a scalar instead of a per-group map)."""
    g1 = _group(
        target_path="Efforts/A.md",
        source_paths=["100 Inbox/a1.md", "100 Inbox/a2.md"],
    )
    g2 = _group(
        target_path="Efforts/B.md",
        source_paths=["100 Inbox/b1.md", "100 Inbox/b2.md"],
    )
    counter = [0]
    inserts, insert_ids_by_group = _build_insert_under_marker_actions(
        [g1, g2], [group_id(g1), group_id(g2)], counter,
    )
    deletes = _build_delete_source_actions(
        [], [], [], [], "100 Inbox/", counter,
        tag_handler_groups=[g1, g2],
        approved_tag_handler_group_ids=[group_id(g1), group_id(g2)],
        keep_source_group_ids=[],
        insert_action_ids_by_group=insert_ids_by_group,
    )
    id1 = next(a["id"] for a in inserts if a["target_path"] == "Efforts/A.md")
    id2 = next(a["id"] for a in inserts if a["target_path"] == "Efforts/B.md")
    assert id1 != id2
    deletes_g1 = [d for d in deletes if d["source_path"] in ("100 Inbox/a1.md", "100 Inbox/a2.md")]
    deletes_g2 = [d for d in deletes if d["source_path"] in ("100 Inbox/b1.md", "100 Inbox/b2.md")]
    assert len(deletes_g1) == 2 and len(deletes_g2) == 2
    assert all(d["depends_on"] == [id1] for d in deletes_g1)
    assert all(d["depends_on"] == [id2] for d in deletes_g2)


def test_site4_withholds_delete_when_insert_id_is_missing():
    """An approved, resolvable group whose gid has NO entry in
    insert_action_ids_by_group (the invariant site 4's own comment claims
    always holds) must emit ZERO deletes for that group — never a delete
    with depends_on: []. Falsifies the fail-open fallback (PRD/spec 036)."""
    srcs = ["100 Inbox/a.md", "100 Inbox/b.md"]
    g = _group(target_path="Efforts/Tomo Dev Log.md", source_paths=srcs)
    counter = [0]
    deletes = _build_delete_source_actions(
        [], [], [], [], "100 Inbox/", counter,
        tag_handler_groups=[g],
        approved_tag_handler_group_ids=[group_id(g)],
        keep_source_group_ids=[],
        insert_action_ids_by_group={},  # simulates a missed/mismatched lookup
    )
    assert deletes == []


def test_site4_withholds_delete_for_mismatched_nonempty_map():
    """An approved, resolvable group whose gid is ABSENT from a non-empty
    insert_action_ids_by_group (another group's id present, not this one's) must
    also emit ZERO deletes for this group. The realistic partial-groups-call
    scenario, as opposed to the empty-map case above.

    Same production path as the empty-map test: dict.get(gid) is falsy either
    way, so this documents the scenario rather than covering a distinct branch.
    """
    srcs = ["100 Inbox/a.md", "100 Inbox/b.md"]
    g = _group(target_path="Efforts/Tomo Dev Log.md", source_paths=srcs)
    counter = [0]
    deletes = _build_delete_source_actions(
        [], [], [], [], "100 Inbox/", counter,
        tag_handler_groups=[g],
        approved_tag_handler_group_ids=[group_id(g)],
        keep_source_group_ids=[],
        insert_action_ids_by_group={"th-some-other-gid": "I01"},
    )
    assert deletes == []


# ── 10. parser extracts Keep-origin; reducer renders the checkbox ────────────


def test_parser_extracts_keep_source_group_id():
    """A group with [x] Keep source files → its id in parse_tag_handler_keep_source (happy)."""
    g = _group()
    md = _render_section([g]).replace(
        "- [ ] Keep source files", "- [x] Keep source files", 1
    )
    assert parse_tag_handler_keep_source(md) == [group_id(g)]


def test_parser_no_keep_source_when_unchecked():
    """The default rendered block (Keep source files unchecked) → empty set (denial)."""
    g = _group()
    md = _render_section([g])
    assert parse_tag_handler_keep_source(md) == []


def test_reducer_renders_keep_source_checkbox_without_internals():
    """The tag-handler decision block offers 'Keep source files' — no executor internals leak."""
    block = render_tag_handler_group(_group())
    assert "- [ ] Keep source files" in block
    for internal in ("delete_source", "move_note", "Hashi"):
        assert internal not in block


# ── 11. coverage checker (instructions-diff) reconciles tag-handler deletes ──


def _parsed_for(group, *, approved, kept=None):
    return {
        "confirmed_items": [],
        "daily_updates": [],
        "skipped": [],
        "approved_tag_handler_group_ids": approved,
        "tag_handler_keep_source_group_ids": kept or [],
    }


def _instrs_for(group, *, approved, kept=None):
    actions, _skipped_assets = build_actions(
        [], [], [], [], _CFG,
        tag_handler_groups=[group],
        approved_tag_handler_group_ids=approved,
        tag_handler_keep_source_group_ids=kept or [],
    )
    return {"schema_version": "1", "type": "tomo-instructions",
            "action_count": len(actions), "actions": actions}


def test_coverage_reconciles_tag_handler_deletes():
    """instructions-diff counts the approved group's source deletes → exit 0 (happy)."""
    g = _group(source_paths=["100 Inbox/a.md", "100 Inbox/b.md", "100 Inbox/c.md"])
    parsed = _parsed_for(g, approved=[group_id(g)])
    instrs = _instrs_for(g, approved=[group_id(g)])
    rc, _ = _diff_mod.run_diff(parsed, instrs, [g])
    assert rc == 0


def test_coverage_mismatch_without_groups():
    """Regression: omitting the groups (the pre-fix state) leaves N delete_source
    unexpected → exit 1. Proves the --groups-dir wiring is what closes the gap."""
    g = _group(source_paths=["100 Inbox/a.md", "100 Inbox/b.md"])
    parsed = _parsed_for(g, approved=[group_id(g)])
    instrs = _instrs_for(g, approved=[group_id(g)])
    rc, _ = _diff_mod.run_diff(parsed, instrs, [])  # groups omitted → mismatch
    assert rc == 1


def test_coverage_reconciles_with_keep_source():
    """Keep origin → 0 deletes expected and emitted → exit 0 (denial path)."""
    g = _group(source_paths=["100 Inbox/a.md"])
    parsed = _parsed_for(g, approved=[group_id(g)], kept=[group_id(g)])
    instrs = _instrs_for(g, approved=[group_id(g)], kept=[group_id(g)])
    rc, _ = _diff_mod.run_diff(parsed, instrs, [g])
    assert rc == 0


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
