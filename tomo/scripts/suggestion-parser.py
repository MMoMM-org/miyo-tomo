#!/usr/bin/env python3
# version: 0.55.0
"""
suggestion-parser.py — Parse an approved Tomo suggestions document.

Reads a MiYo-Tomo suggestions markdown file (with `[x] Approved` checkbox)
and extracts user-approved items with any modifications they made to fields,
alternatives, and action checkboxes.

Accepts multiple section header formats:
  - Spec format:    ### S01: filename.md    or    ### S01 — Title
  - LLM output:     ### A1. Title    or    ### B1. Title    (A-E groups)

Usage:
    python suggestion-parser.py --file PATH
    cat suggestions.md | python suggestion-parser.py
"""

import argparse
import copy
import itertools
import json
import os
import re
import sys
from typing import Iterable

# Put the script dir on the path so `lib.*` resolves both when run as a
# hyphenated top-level script and when loaded via spec_from_file_location.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # noqa: E402
from lib import approved_groups, section_ids, source_run_ids  # noqa: E402
from lib.hashi_page import rendered_by_hashi  # noqa: E402
from lib.item_key import derive as derive_item_key  # noqa: E402
from lib.render_md import compute_payload_digest  # noqa: E402
from lib.wire_version import wire_schema_version  # noqa: E402
from lib.suggestion_md import (  # noqa: E402, F401 — D-08 re-export
    RE_BOX,
    RE_CHECKED,
    RE_UNCHECKED,
    RE_FIELD,
    RE_WIKILINK,
    RE_EMPTY_WIKILINK,
    RE_WIKILINK_ALIASED,
    begins_part,
    decided,
    _is_checked,
    _checkbox_text,
    _extract_wikilink,
    _wikilink_or_text,
    _wikilink_display,
    _parse_tags,
)
from lib.delete_box import KEEP_TICKED, KEPT_BECAUSE, ticked_deletions  # noqa: E402
from lib.source_identity import Sources, name_of  # noqa: E402
from lib.suggestions_doc_source import structured_doc  # noqa: E402
from lib.proposed_moc_block import (  # noqa: E402, F401 — D-08 re-export
    RE_PROPOSED_MOC_HEADER,
    _load_json_doc,
    _parent_marker_from_doc,
    _topic_member_stems,
    bind_members,
    moc_title,
    parse_proposed_mocs,
    _merge_proposed_mocs_by_name,
    _MERGE_CASE_NOTE,
    _lift_merged_moc_records,
)
from lib.moc_proposal_doc import (  # noqa: E402, F401 — D-08 re-export
    RE_MOC_SECTION_HEADER,
    RE_FRONTMATTER,
    _extract_frontmatter,
    _parse_children_list,
    _extract_tomo_doc_type,
    _is_moc_proposal_doc,
    RE_CLUSTER_LINE,
    RE_CHILD_WIKILINK,
    RE_AROUND_TRIGGER,
    _is_around_block,
    RE_EXTENDS,
    _is_extension_block,
    _split_moc_blocks,
    enumerate_all_moc_sections,
    enumerate_moc_sections_split,
    parse_moc_proposal_doc,
)
from lib.daily_updates_doc import (  # noqa: E402, F401 — D-08 re-export
    RE_DAILY_DATE_HEADER,
    RE_DAILY_TRACKER_LINE,
    RE_DAILY_LOG_LINE,
    RE_DAILY_LOG_LINK_LINE,
    RE_TIME_HH_MM,
    POSITION_TOKENS,
    _parse_time_position,
    linked_notes,
    parse_daily_updates,
    _DAILY_DISCRIMINATOR,
    enrich_daily_updates_with_item_keys,
)
from lib.tag_handler_doc import (  # noqa: E402, F401 — D-08 re-export
    RE_TAG_HANDLER_GROUP_ID,
    without_section,
    _walk_tag_handler_decisions,
    parse_tag_handler_groups,
    parse_tag_handler_keep_source,
    shown_groups,
)
from lib.attachment_conflicts_doc import (  # noqa: E402, F401 — D-08 re-export
    RE_ATTACHMENT_CONFLICT_SOURCE,
    RE_RENAME_TARGET,
    REMEDY_RENAME,
    REMEDY_KEEP_IN_INBOX,
    REMEDY_IGNORE,
    _resolve_attachment_remedy,
    _ConflictEntry,
    _read_folder_line,
    _walk_attachment_conflicts,
    parse_attachment_conflict_remedies,
    _join_attachment_conflict_remedies,
)


# ──────────────────────────────────────────────────────────────────────────────
# Patterns
# ──────────────────────────────────────────────────────────────────────────────

# Section header: accept both spec format (S01:) and LLM output format (A1., B1., etc.)
#   ### S01: filename.md    ### S01 — Title
#   ### A1. Title           ### B12. Another
RE_SECTION_HEADER = re.compile(r"^#{2,3}\s+([A-Z]\d+)[.:\s—–-]+", re.IGNORECASE)
# As `suggestions-render.py` writes it. In a document with such a heading the others are lines of the user's.
RE_RENDERED_HEADER = re.compile(r"^### S\d+ —(?:\s|$)")
# The line above the boxes of a suggestion: **Decision (atomic note):**
RE_DECISION_LINE = re.compile(r"\*\*Decision\b", re.IGNORECASE)


# Source field value: backtick or plain path
RE_SOURCE = re.compile(r"`([^`]+)`|(\S+\.md)")

# Type field: word_word (confidence: 0.85)  or  word_word (confidence 85%)
RE_TYPE = re.compile(r"([a-z_]+)\s*\(confidence[:\s]*([\d.]+%?)\)")

# ── Placement line reverse-parsers (spec 022/023) ──────────────────────────
# Mirror suggestions-reducer.py _placement_line (the SOURCE OF TRUTH for the
# rendered format). Each reverse-parser recovers the structured anchor the
# reducer rendered so a hand-edited Placement line overrides the doc-JSON
# default; an unedited line round-trips to the same anchor.
#   under `## <H>` [(confidence: N%)]            → heading/after
#   new section `## <X>` (before the footer)     → callout/before + new_section
#   new section `## <X>` (at the end of the MOC) → line/after + new_section
#   inside the `> [!name]` callout               → callout (value)
#   inside the `<ref>` callout                   → callout (value)
RE_PLACEMENT_HEADING = re.compile(
    r"\*\*Placement:\*\*\s*under\s+`##\s*([^`]+?)`", re.IGNORECASE
)
RE_PLACEMENT_NEW_SECTION = re.compile(
    r"\*\*Placement:\*\*\s*new section\s+`##\s*([^`]+?)`\s*\((before the footer|at the end of the MOC)\)",
    re.IGNORECASE,
)
RE_PLACEMENT_CALLOUT = re.compile(
    r"\*\*Placement:\*\*\s*inside the\s+`([^`]+?)`\s+callout", re.IGNORECASE
)


def parse_placement_line(line: str) -> dict | None:
    """Reverse-parse a rendered ``**Placement:**`` line into a structured anchor.

    Returns ``None`` for the last-resort "under the note title" tier or any
    unrecognised line, signalling the caller to fall back to the structured
    doc-JSON default anchor (spec 022/023 BOTH design).
    """
    if not line:
        return None
    m = RE_PLACEMENT_NEW_SECTION.search(line)
    if m:
        section = m.group(1).strip()
        if m.group(2).lower().startswith("before the footer"):
            return {
                "type": "callout",
                "value": None,
                "placement": "before",
                "new_section": section,
            }
        return {
            "type": "line",
            "value": None,
            "placement": "after",
            "new_section": section,
        }
    m = RE_PLACEMENT_HEADING.search(line)
    if m:
        return {
            "type": "heading",
            "value": m.group(1).strip(),
            "placement": "after",
        }
    m = RE_PLACEMENT_CALLOUT.search(line)
    if m:
        return {
            "type": "callout",
            "value": m.group(1).strip(),
            "placement": "inside",
        }
    return None


# ──────────────────────────────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────────────────────────────


def _moc_path_stem(ref: str | None) -> str:
    """Bare lowercase stem of a MOC path/wikilink target for matching.

    `Atlas/200 Maps/Concepts (MOC).md` → `concepts (moc)`
    `Atlas/200 Maps/Concepts (MOC)`    → `concepts (moc)`
    """
    if not ref:
        return ""
    bare = ref.rsplit("/", 1)[-1]
    if bare.endswith(".md"):
        bare = bare[:-3]
    return bare.strip().lower()


def _bind_candidate_anchor(
    result: dict,
    moc_ref: str,
    override: dict | None,
    doc_anchors: dict[str, dict],
) -> None:
    """Append a {path, anchor} entry for a checked MOC (spec 022/023 BOTH design).

    Anchor precedence: the reverse-parsed **Placement:** line (``override``)
    when it parsed to a recognised anchor, else the structured doc-JSON default
    keyed by MOC stem. When neither is available, no candidate is recorded —
    instruction-render falls back to its own resolution.
    """
    anchor = override or doc_anchors.get(_moc_path_stem(moc_ref))
    if anchor is None:
        return
    result["candidate_mocs"].append({"path": moc_ref, "anchor": anchor})


# ── Suggestions wire precedence (ADR-026) ─────────────────────────────────
# The vault-published _suggestions.json sibling carries the editable review
# surface. A page Hashi rendered (`lib.hashi_page`) is a summary: its wire counts,
# edited or not. Otherwise: Edited — its embedded emit_digest no longer matches a recomputation
# over the editable payload — means the wire is the SOLE source: build_from_wire
# rebuilds the ENTIRE output and the markdown is never read. There is no
# per-field merge; the digest answers only "edited at all", never "which
# fields". Unchanged / absent / unparseable / non-current-version ⇒ the markdown
# path is used byte-for-byte (Tomo never assumes Hashi is installed). The
# companion flow needs BOTH wires edited; one edited wire falls back to the
# markdown merge and is discarded.

def load_changed_wire(path: str | None, page: str = "") -> dict | None:
    """Return the wire payload iff present, parseable, the CURRENT schema
    version, AND edited or the wire of a ``page`` that Hashi rendered.

    Edited = the recomputed digest differs from the embedded emit_digest.
    Returns None otherwise, so the caller falls back to the markdown parse.

    The accepted version is read from the schema itself
    (`wire_schema_version`, ADR-5) — never a literal here — so a
    schema_version bump on the producer side (suggestions-render.py) and
    the version this consumer-side gate accepts cannot drift apart. Spec
    035 F9 found this literal still hardcoded to "1" after T3.1 moved every
    EMITTER off a literal; this ACCEPTOR needed the same fix.
    """
    if not path:
        return None
    try:
        with open(path, encoding="utf-8") as fh:
            wire = json.load(fh)
    except (OSError, ValueError) as exc:       # no JSON, or cut inside a letter
        print(
            f"warning: suggestions-json ignored ({exc}); using markdown",
            file=sys.stderr,
        )
        return None
    if not isinstance(wire, dict):
        return None
    current_version = wire_schema_version("suggestions-wire.schema.json")
    version = wire.get("schema_version")
    if version != current_version:
        print(
            f"warning: suggestions-json schema_version {version} != "
            f"{current_version} — ignored, using markdown",
            file=sys.stderr,
        )
        return None
    stored = wire.get("emit_digest")
    if stored and compute_payload_digest(wire) == stored and not rendered_by_hashi(page):
        print(
            "suggestions-json: wire unchanged, markdown is authoritative",
            file=sys.stderr,
        )
        return None  # unchanged — markdown stays authoritative
    return wire


def _wire_moc_ref(path: str) -> str:
    """Wire candidate path (vault path, possibly .md) → parser wikilink ref."""
    return path[:-3] if path.endswith(".md") else path


def _norm_anchor(anchor: dict) -> dict:
    """Normalise a wire anchor to the shape parse_placement_line yields.

    The markdown path recovers a candidate anchor by reverse-parsing the rendered
    **Placement:** line, which keeps only `{type, value, placement}` (+ `new_section`
    for new-section placements). Normalising here keeps the JSON-only output equal
    to the markdown path; the dropped fields (`alt_headings`, `fit_confidence`) are
    advisory and stripped downstream anyway.
    """
    out = {
        "type": anchor.get("type"),
        "value": anchor.get("value"),
        "placement": anchor.get("placement"),
    }
    if anchor.get("new_section"):
        out["new_section"] = anchor.get("new_section")
    return out


def _item_key_of(src: str | None) -> str:
    """Item identity for the Force-Atomic reconciliation join (ADR-1).

    The daily-log path (`source_stem` on a log_entry) and the primary/
    resolve-doc path (`source_path` on a parsed section) both derive
    identity through this one module-level function — the vault-relative
    path verbatim, via `lib.item_key.derive`. No basename extraction, no
    lowercasing: letting the two paths diverge reopens #165 in a form its
    original regression test does not exercise (see
    docs/tomo/scripts/suggestion-parser.md).
    """
    if not src:
        return ""
    return derive_item_key(src)


def build_from_wire(wire: dict, moc_template: str) -> dict:
    """Build the complete parsed-suggestions output from an edited wire alone.

    ADR-026 JSON-only path: when `load_changed_wire` returns a wire (the user
    edited it), Pass-2 reconstructs its ENTIRE output from the wire and never
    re-reads the markdown. Output shape matches `suggestion-parser`'s markdown
    path (verified by the golden test against parse(render(doc))).
    """
    confirmed_items: list[dict] = []
    skipped_items: list[dict] = []
    pending_fan_resolutions: list[dict] = []
    for w in wire.get("suggestions", []):
        stem = w.get("stem")
        item_key = w.get("item_key") or stem
        # Suppressed light block promoted via Force Atomic → resolve subflow (#88).
        # Mirror the section-level pending_fan_resolutions shape (stem is the
        # lowercased source stem; Pass 2 verifies via kado-search).
        if w.get("suppressed") and w.get("force_atomic"):
            summary = (w.get("title") or "").strip()
            if len(summary) > 140:
                summary = summary[:137] + "…"
            pending_fan_resolutions.append({
                "stem": (stem or "").lower(),
                "source_path": stem or "",
                "log_entry_summary": summary,
            })
            if w.get("keep_source"):  # an accepted entry of the day would delete it
                skipped_items.append({"id": w.get("id"), "source_path": stem, "item_key": item_key, "disposition": "skip",
                                      KEPT_BECAUSE: KEEP_TICKED})
            continue
        if w.get("decision") == "approve":
            parent_mocs: list[str] = []
            candidate_mocs: list[dict] = []
            for c in w.get("candidate_mocs", []):
                if not c.get("selected"):
                    continue
                ref = _wire_moc_ref(c.get("path", ""))
                if not ref:
                    continue
                parent_mocs.append(ref)
                anchor = c.get("anchor")
                if anchor:
                    candidate_mocs.append({"path": ref, "anchor": _norm_anchor(anchor)})
            template = w.get("template") or ""
            if template.endswith(".md"):
                template = template[:-3]
            confirmed_items.append({
                "id": w.get("id"),
                # source_path stays the bare display stem (ADR-2); item_key is
                # the identity downstream joins key on (ADR-1).
                "source_path": stem,
                "item_key": item_key,
                "audio_peer": w.get("audio_peer"),
                "attachments": list(w.get("attachments") or []),
                "type": None,
                "approved": True,
                "delete_source": bool(w.get("delete_source")),
                "keep_source": bool(w.get("keep_source")),
                "action": None,
                "title": w.get("title"),
                "tags": list(w.get("tags") or []),
                "parent_moc": parent_mocs[0] if parent_mocs else None,
                "parent_mocs": parent_mocs,
                "candidate_mocs": candidate_mocs,
                "destination": w.get("location"),
                "template": template,
                "summary": None,
                "classification": None,
            })
        else:
            skipped_items.append({
                "id": w.get("id"),
                # source_path stays the bare display stem (ADR-2); item_key is
                # what Pass 2 addresses the note by when it emits a skip or a
                # user-requested delete for it (ADR-1).
                "source_path": stem,
                "item_key": item_key,
                "disposition": "delete_source" if w.get("delete_source") else "skip",
                **({KEPT_BECAUSE: KEEP_TICKED} if w.get("keep_source") else {}),
            })

    total_sections = len(wire.get("suggestions", []))

    # Proposed MOCs (approve) → create_moc confirmed items; the binding pass below
    # keeps those of the member_ids whose note is made.
    wire_mocs: list[dict] = []
    for idx, pm in enumerate(wire.get("proposed_mocs", []), start=1):
        if pm.get("decision") != "approve":
            continue
        name = (pm.get("name") or "").strip()
        if not name:
            continue
        parent = _wikilink_or_text(pm.get("parent", "") or "")
        wire_mocs.append({
            "id": f"MOC{idx:02d}",
            "source_path": None,
            "type": "moc",
            "approved": True,
            "delete_source": False,
            "action": "create_moc",
            "title": moc_title(name),
            "tags": list(pm.get("tags") or []),
            "parent_moc": parent,
            "parent_mocs": [parent] if parent else [],
            "destination": "Atlas/200 Maps/",
            "template": moc_template,
            "summary": None,
            "classification": None,
            "supporting_items": "",
            "topic": pm.get("topic", ""),
            "member_stems": [{"from_resolve": False, "id": mid} for mid in pm.get("member_ids", [])],
        })
    confirmed_items.extend(_merge_proposed_mocs_by_name(wire_mocs))

    bind_members(confirmed_items)
    # Lifted at the same site the other internal fields are stripped: the
    # carrier must not reach a confirmed item, and the record must reach the
    # output dict below.
    merged_moc_proposals = _lift_merged_moc_records(confirmed_items)

    tag_groups = wire.get("tag_handler_groups", [])
    return {
        "confirmed_items": confirmed_items,
        # spec 034 T6.0c: what the by-Name merge absorbed, so instructions.md
        # can say that one MOC was created where more than one was approved
        # (CON-2). Empty list when nothing merged.
        "merged_moc_proposals": merged_moc_proposals,
        # Daily updates are carried in the wire in the parser's own output shape
        # (mirrored at emit), so they pass through verbatim.
        "daily_updates": wire.get("daily_updates", []),
        "skipped": skipped_items,
        "pending_fan_resolutions": pending_fan_resolutions,
        "approved_tag_handler_group_ids": [
            g["group_id"] for g in tag_groups if g.get("approved")
        ],
        "tag_handler_keep_source_group_ids": [
            g["group_id"] for g in tag_groups if g.get("keep_source")
        ],
        # spec 038 T2.3: the wire's `attachment_conflicts[]` (T2.2) carries
        # the owner's remedy — the rendered default if Hashi left it alone,
        # or whatever Hashi wrote in its place. Project to the same
        # {source, remedy, proposed_name} triple `_join_attachment_conflict_
        # remedies` yields for the markdown path; `destination`/`same_file`
        # are wire-only display context, not part of the outcome triple
        # Pass 2 acts on.
        #
        # spec 038 T3.2: `name_is_owner_supplied` is True here, always. The
        # consumer's editor (Hashi or any future wire editor) can change
        # `proposed_name` in place, and this record carries no trace of
        # whether it did — so the only honest provenance claim this path can
        # make is "could have been edited". That is what gates
        # `check_typed_name` in `_build_move_asset_actions`: the wire path
        # is checked, the markdown path (False, below) is not. Internal to
        # this script's own output dict — not a schema or wire field.
        #
        # spec 039 T3.3: `proposed_dir` follows the same rule — owner-supplied
        # whenever non-null, since this path carries no `destination` to
        # compare against. Null is the configured asset folder, not a typed
        # value, so it is never owner-supplied.
        "attachment_conflict_remedies": [
            {
                "source": c["source"],
                "remedy": c["remedy"],
                "proposed_name": c["proposed_name"],
                "name_is_owner_supplied": True,
                "proposed_dir": c.get("proposed_dir"),
                "dir_is_owner_supplied": c.get("proposed_dir") is not None,
            }
            for c in wire.get("attachment_conflicts", [])
        ],
        # The Pass 1 runs this output comes from: Pass 2 looks up the source
        # baselines under them (spec 052).
        "source_run_ids": source_run_ids.from_wires(wire),
        "total_sections": total_sections,
        "total_approved": len(confirmed_items),
        "total_skipped": len(skipped_items),
    }


def build_from_wire_companion(
    primary_wire: dict, fan_wire: dict, moc_template: str
) -> dict:
    """Companion merge from two EDITED wires (ADR-026 JSON-only), no markdown.

    The markdown companion defers the primary's force-atomic'd items and resolves
    them in a fan doc, then merges both. Under JSON-only we do the same by COMBINING
    the two wires into one and running build_from_wire once — so all of its member
    binding + proposed-MOC same-name merge logic is reused over the union, with no
    id collisions or cross-wire membership gaps:

    - The fan's ids are re-namespaced (S## → F-S##, M## → F-M##; member_ids fixed)
      so they never clash with the primary's.
    - The primary's deferred suggestions (the force-atomic'd sources the fan resolves)
      are DROPPED and replaced by the fan's resolved (un-suppressed) versions — so
      there are no leftover pending_fan_resolutions. An approved one stays unless the
      fan has an approved note of its source: dropped, its accepted daily entry would
      delete the source without the note (spec 052).
    - proposed_mocs are concatenated (build_from_wire merges same-name across both);
      daily_updates + tag_handler_groups come from the primary (the fan has none).
    """
    fan = copy.deepcopy(fan_wire)
    id_map: dict[str, str] = {}
    for s in fan.get("suggestions") or []:
        old = s.get("id")
        if old:
            id_map[old] = f"F-{old}"
            s["id"] = id_map[old]
    for pm in fan.get("proposed_mocs") or []:
        if pm.get("id"):
            pm["id"] = f"F-{pm['id']}"
        pm["member_ids"] = [id_map.get(m, m) for m in (pm.get("member_ids") or [])]

    combined = copy.deepcopy(primary_wire)
    resolved = [_wire_source(s) for s in fan.get("suggestions") or []]
    sources = Sources([*map(_wire_source, combined.get("suggestions") or []), *resolved])
    offered = {sources.of(s) for s in resolved} - {None}
    taken = {sources.of(s) for s in resolved if s["decision"] == "approve"} - {None}
    kept = {sources.of(_wire_source(s)) for s in combined.get("suggestions") or [] if s.get("keep_source")} - {None}
    for s in fan.get("suggestions") or []:  # it takes the place of the one the user ticked Keep source files at
        s["keep_source"] = bool(s.get("keep_source")) or sources.of(_wire_source(s)) in kept
    combined["suggestions"] = [
        s for s in (combined.get("suggestions") or [])
        if sources.of(_wire_source(s)) not in (taken if s.get("decision") == "approve" else offered)
    ] + (fan.get("suggestions") or [])
    combined["proposed_mocs"] = (
        (combined.get("proposed_mocs") or []) + (fan.get("proposed_mocs") or [])
    )
    out = build_from_wire(combined, moc_template)
    out["source_run_ids"] = source_run_ids.from_wires(primary_wire, fan_wire)
    return out


def _wire_source(suggestion: dict) -> dict:
    """A wire suggestion as `Sources` reads it."""
    return {"item_key": suggestion.get("item_key"), "source_path": suggestion.get("stem"),
            "decision": suggestion.get("decision")}


def _load_moc_template() -> str:
    """MOC template path from config/vault-config.yaml (empty on any error)."""
    import os
    try:
        config_path = os.path.join(os.getcwd(), "config", "vault-config.yaml")
        if not os.path.isfile(config_path):
            return ""
        import yaml
        with open(config_path, encoding="utf-8") as cf:
            cfg = yaml.safe_load(cf) or {}
        return cfg.get("templates", {}).get("mapping", {}).get("map_note", "")
    except Exception:  # noqa: BLE001
        return ""


def _parse_attachments(value: str) -> list[str]:
    """Parse the **Attachments:** line's backtick-delimited paths.

    e.g. "`100 Inbox/Images/karte.jpg`, `100 Inbox/scan.pdf`" ->
    ["100 Inbox/Images/karte.jpg", "100 Inbox/scan.pdf"].

    Extracts backtick-delimited segments rather than splitting on "," — the
    comma between entries is incidental, not the delimiter, so a comma
    inside a filename (e.g. "photo, cropped.jpg") must not fragment it.
    A literal backtick in a filename is unsupported by this line format
    (the render side has the same limitation: paths are wrapped in a single
    unescaped backtick pair).
    """
    return [p for p in re.findall(r"`([^`]*)`", value) if p]


# ──────────────────────────────────────────────────────────────────────────────
# Section parser
# ──────────────────────────────────────────────────────────────────────────────

def load_doc_anchor_map(doc_path: str) -> dict[str, dict[str, dict]]:
    """Build ``{heading id → {moc_stem → anchor}}`` from a suggestions-doc JSON.

    The reducer persists ``candidate_mocs: [{path, anchor}]`` on each
    create_atomic_note action (spec 022/023). This map is the structured
    apply-time DEFAULT anchor, indexed by heading id (S##) and MOC stem so
    parse_section can look up the anchor for each checked MOC. Returns an empty
    map when the doc is absent or unreadable (backward-compatible — Pass-2 then
    relies on the rendered **Placement:** line alone).
    """
    try:
        with open(doc_path, encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, json.JSONDecodeError):
        return {}
    return anchor_map_from_doc(doc)


def anchor_map_from_doc(doc: dict) -> dict[str, dict[str, dict]]:
    """``load_doc_anchor_map`` over an ALREADY-loaded doc (spec 034 T6.4a).

    The companion resolve document is read once for its members, its identity
    keys and its anchors; splitting the load from the mapping keeps that one
    read instead of three.
    """
    out: dict[str, dict[str, dict]] = {}
    for sec_id, _section, actions in section_ids.by_heading(doc):
        per_moc: dict[str, dict] = {}
        for action in actions:
            for cand in action.get("candidate_mocs") or []:
                anchor = cand.get("anchor")
                path = cand.get("path")
                if anchor and path:
                    per_moc[_moc_path_stem(path)] = anchor
        if per_moc:
            out[sec_id] = per_moc
    return out


# spec 034 T6.4a: each rendered document type is rendered FROM its own
# structured document, and identity is joined back from that one. Every type in
# use is listed, INCLUDING the ones whose answer is the primary doc, so that an
# absent entry means "nobody decided" and can be reported rather than guessed.
_PRIMARY_STRUCTURED_DOC = "suggestions-doc.json"
_STRUCTURED_DOC_BY_TYPE = {
    "suggestions": _PRIMARY_STRUCTURED_DOC,
    "suggestions-fan": "suggestions-fan-doc.json",
    "moc-proposal": _PRIMARY_STRUCTURED_DOC,  # reads the conventions block only
}


def _structured_doc_basename(doc_text: str) -> str:
    """Name the structured document a rendered document was rendered from.

    An unlisted type still resolves to the primary doc — the pre-fan behaviour,
    and a safe answer — but says so, because binding a document against the
    primary map when it has its own is exactly the T6.4a defect.
    """
    doc_type = _extract_tomo_doc_type(doc_text)
    if not doc_type:  # legacy document, no provenance — the primary IS correct
        return _PRIMARY_STRUCTURED_DOC
    basename = _STRUCTURED_DOC_BY_TYPE.get(doc_type)
    if basename is None:
        print(
            f"[warn] unrecognised tomo.doc_type {doc_type!r} — joining identity "
            f"from {_PRIMARY_STRUCTURED_DOC}; add it to "
            f"_STRUCTURED_DOC_BY_TYPE if it has its own structured document",
            file=sys.stderr,
        )
        return _PRIMARY_STRUCTURED_DOC
    return basename


def _default_doc_path(markdown_path: str, doc_text: str = "") -> str:
    """Derive the structured JSON path for a rendered markdown document.

    The pipeline writes each structured doc under ``tomo-tmp/`` (relative to
    the instance cwd). Prefer a sibling file next to the markdown; fall back to
    the canonical tomo-tmp path. Which basename is looked for follows the
    document's own ``tomo.doc_type``: a fan document is rendered from
    ``suggestions-fan-doc.json``, not from the primary ``suggestions-doc.json``,
    and binding it against the primary map leaves every key unset.
    """
    basename = _structured_doc_basename(doc_text)
    if markdown_path:
        sibling = os.path.join(os.path.dirname(markdown_path), basename)
        if os.path.isfile(sibling):
            return sibling
    fallback = os.path.join("tomo-tmp", basename)
    exists = "exists" if os.path.isfile(fallback) else "does NOT exist"
    print(
        f"note: no sibling {basename}; falling back to "
        f"cwd-relative {fallback} ({exists})",
        file=sys.stderr,
    )
    return fallback


def offered_mocs(doc: dict) -> frozenset[str]:
    """The MOCs the structured document proposes for a note, as its page links to them."""
    return frozenset(
        candidate["path"].removesuffix(".md") for section in doc.get("sections") or [] for action in section.get("actions") or []
        for candidate in action.get("candidate_mocs") or [] if candidate.get("path"))


def _moc_of(box: str, offered: Iterable[str]) -> str | None:
    """The MOC a box in the list of MOCs links to, None for any other box. One that was offered counts as it stands there: a
    name can hold what ends a link (`#`, `|`, a bracket). The user can have made it bold."""
    box = box.lstrip("*_=")
    link = RE_WIKILINK.match(box)
    return next((moc for moc in offered if box.startswith(f"[[{moc}]]")), link.group(1).strip() if link else None)


_DECISION_FIELDS = {
    "force atomic": "force_atomic", "approve": "approved", "keep source": "keep_source", "delete source": "delete_source",
}


def parse_section(
    section_id: str,
    lines: list[str],
    doc_anchors: dict[str, dict] | None = None,
    mocs: Iterable[str] = (),
) -> dict | None:
    """
    Parse one section and return a structured dict, or None on fatal error.

    Flat format (LLM output from suggestion-builder v0.6.0+):

        ### A1. Ausdaueraufbau (Endurance Training)
        - **Source:** `202301031251.md`
        - **Suggested name:** Ausdaueraufbau
        - **Type:** #type/note/normal
        - **Destination:** Atlas/202 Notes/
        - **Link to MOC:** [[2200 - Mind-Body Connection]]
        - **Template:** t_note_tomo
        - **Tags:** #topic/exercise
        - **Summary:** ...
        - **Why:** reasoning here
        - [x] Accept
        - [ ] Skip (keep in inbox)
        - [ ] Delete source

    Field aliases handled:
      - "Suggested name" / "Title"       → title
      - "Link to MOC" / "Parent MOC"     → parent_moc
      - "Destination"                    → destination
      - "Template"                       → template
      - "Summary"                        → summary
      - "Type"                           → type (strips leading # and backticks)
      - "Tags" / "Tag"                   → tags list

    ``mocs`` are the `offered_mocs` of the document the page was rendered from.

    Approval checkboxes:
      - "Accept" or "Approve" checked    → approved = true
      - "Delete source" checked          → delete_source = true
      - "Skip" checked (and not Accept)  → approved = false
    """
    result: dict = {
        "id": section_id,
        "source_path": None,
        "audio_peer": None,
        "attachments": [],
        "type": None,
        "approved": False,
        "delete_source": False,
        "keep_source": False,
        "action": None,
        "title": None,
        "tags": [],
        "parent_moc": None,
        "parent_mocs": [],  # all checked MOCs from Link to MOC checkboxes
        # spec 022/023: [{path, anchor}] for each CHECKED MOC. The anchor is the
        # apply-time placement: the reverse-parsed **Placement:** line (override)
        # when recognised, else the structured doc-JSON default (doc_anchors).
        "candidate_mocs": [],
        "destination": None,
        "template": None,
        "summary": None,
        "classification": None,
        # #88: per-item "Force Atomic Note" checkbox on a suppressed low-worthiness
        # light block. When ticked, reconcile routes the stem to the resolve
        # subflow (the light block lacks template/location/MOC, so the atomic is
        # rebuilt from source) rather than promoting the incomplete section.
        "force_atomic": False,
    }
    doc_anchors = doc_anchors or {}

    # State: when we see "Link to MOC:" header, subsequent checkboxes that
    # begin with a link are MOC selections. Reset when we hit a Decision
    # header; any other line in the list is a note of the user's.
    in_moc_list = False
    # The MOC checkbox most recently seen while in_moc_list — its following
    # **Placement:** line (if any) binds to it for anchor override.
    pending_moc: str | None = None
    # Every other box, and where those of the decision begin. A suggestion without a decision has none.
    boxes: list[str] = []
    own = len(lines)

    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue

        # ── Placement line (spec 022/023) — binds to the most recent checked
        # MOC. Handled before generic field parsing so it does NOT reset the
        # MOC-list state (multiple MOC checkboxes can each carry a Placement).
        if in_moc_list and pending_moc and stripped.startswith("**Placement:**"):
            override = parse_placement_line(stripped)
            _bind_candidate_anchor(result, pending_moc, override, doc_anchors)
            pending_moc = None
            continue

        # ── Checkbox lines ────────────────────────────────────────
        cb_checked = RE_CHECKED.match(stripped)
        if RE_BOX.match(stripped):
            text = _checkbox_text(stripped)

            # MOC selection checkboxes (under "Link to MOC:" header)
            if in_moc_list:
                if moc := _moc_of(text, mocs):
                    # Flush any prior checked MOC that had no Placement line — it
                    # falls back to its structured doc-JSON default.
                    if pending_moc:
                        _bind_candidate_anchor(result, pending_moc, None, doc_anchors)
                        pending_moc = None
                    if cb_checked:
                        pending_moc = moc
                        result["parent_mocs"].append(moc)
                    continue

            # Decision checkboxes (force-atomic/approve/skip/delete/keep-source), read together below.
            # "Skip" is the implicit inverse of Accept — no extra handling needed
            boxes.append(stripped)
            continue

        # ── Field lines: - **Field:** value  OR  **Field:** value ─
        # Strip leading "- " if present so RE_FIELD matches both forms.
        # Reject lines with leading whitespace that isn't a list marker: they
        # are body/continuation text, not structural fields (W1 guard).
        if line != line.lstrip() and not stripped.startswith("- "):
            continue
        field_line = stripped
        if field_line.startswith("- "):
            field_line = field_line[2:].strip()

        m = RE_FIELD.match(field_line)
        if not m:
            continue

        # Key may include trailing colon when written as **Field:** (colon inside
        # bold markers). Strip it and any whitespace before comparing.
        key = m.group(1).strip().rstrip(":").strip().lower()
        val = m.group(2).strip()

        # `**Placement:**` and `**Other sections in this MOC:**` are part of a
        # MOC block — they must NOT close the checkbox region (otherwise the
        # next `- [x] [[MOC]]` checkbox is misread as a Decision box). Skip them
        # here; Placement is handled above, Other-sections is display-only.
        if key in ("placement", "other sections in this moc"):
            continue

        # The decision ends the MOC checkbox region. Flush a still-
        # pending checked MOC to its structured doc-JSON default anchor.
        if RE_DECISION_LINE.match(field_line):
            if pending_moc:
                _bind_candidate_anchor(result, pending_moc, None, doc_anchors)
                pending_moc = None
            in_moc_list = False
            own = min(own, len(boxes))

        if key == "source":
            src = RE_SOURCE.search(val)
            if src:
                result["source_path"] = src.group(1) or src.group(2)
            else:
                # Voice source set: "[[stem]] + [[audio.m4a]]" → stem + peer.
                # findall captures ALL wikilinks; index 0 is the transcript
                # stem, index 1 (when present) is the audio peer basename.
                # The DISPLAY text is taken, not the target: a path-qualified
                # source link (spec 034 T5.1) carries the bare stem as its
                # alias, and `source_path` stays that bare stem (ADR-2).
                wikilinks = [
                    (alias.strip() if alias and alias.strip() else target.strip())
                    for target, alias in RE_WIKILINK_ALIASED.findall(val)
                ]
                result["source_path"] = wikilinks[0] if wikilinks else val
                shown = RE_WIKILINK_ALIASED.search(val)
                if shown and "/" in shown.group(1):
                    result["source_link"] = shown.group(1).strip()
                result["audio_peer"] = wikilinks[1] if len(wikilinks) >= 2 else None

        elif key == "type":
            # "#type/note/normal" or "fleeting_note (confidence: 0.85)"
            tm = RE_TYPE.match(val)
            if tm:
                result["type"] = tm.group(1)
            else:
                # Strip backticks, leading #, take first token
                cleaned = val.strip("`").lstrip("#").strip()
                result["type"] = cleaned.split()[0] if cleaned else None

        elif key in ("title", "suggested name", "suggested title", "name"):
            # Strip trailing edit hints like "← change if you want..."
            clean_val = val.split("←")[0].strip() if "←" in val else val
            result["title"] = clean_val

        elif key in ("tags", "tag", "new tags to add", "new tags"):
            result["tags"] = _parse_tags(val)

        elif key == "attachments":
            result["attachments"] = _parse_attachments(val)

        elif key in ("parent moc", "parent_moc", "parentmoc", "link to moc", "moc"):
            in_moc_list = True  # subsequent checkboxes are MOC selections
            wl = _extract_wikilink(val)
            if wl:
                result["parent_moc"] = wl

        elif key in ("destination", "location", "move to"):
            # Strip wrapping backticks/brackets/wikilinks and edit hints
            cleaned = val.split("←")[0].strip().strip("`").strip()
            result["destination"] = _wikilink_or_text(cleaned)

        elif key == "template":
            cleaned = val.split("←")[0].strip().strip("`").strip()
            result["template"] = _wikilink_or_text(cleaned)

        elif key == "summary":
            result["summary"] = val

        elif key == "classification":
            result["classification"] = val

    # Flush a checked MOC still pending at end-of-section (no Placement line,
    # no trailing field) to its structured doc-JSON default anchor.
    if pending_moc:
        _bind_candidate_anchor(result, pending_moc, None, doc_anchors)

    # ── MOC consolidation ──────────────────────────────────────
    # If parent_moc was not set directly but parent_mocs has checked items,
    # use the first checked MOC as the primary parent_moc.
    if not result["parent_moc"] and result["parent_mocs"]:
        result["parent_moc"] = result["parent_mocs"][0]

    # ── Decision ─────────────────────────────────────────────────
    result.update({_DECISION_FIELDS[decision]: ticked for decision, ticked in decided(boxes[own:], boxes[:own]).items()})

    # ── Delete semantics ─────────────────────────────────────────
    # If Accept is checked, Delete is irrelevant — we keep the source. With
    # Keep source files checked nothing deletes it.
    if result["approved"] or result["keep_source"]:
        result["delete_source"] = False

    return result


def _is_source_field_line(line: str) -> bool:
    """True when a section line is a `**Source:**` field (block boundary).

    Mirrors parse_section's field detection: strip a leading "- ", match
    RE_FIELD, normalise the key the same way, and compare to "source".

    The renderer always emits **Source:** flush-left (column 0). Any line
    with leading whitespace is body/continuation text, not a field boundary.
    """
    if line != line.lstrip():
        return False
    stripped = line.strip()
    if not stripped:
        return False
    field_line = stripped[2:].strip() if stripped.startswith("- ") else stripped
    m = RE_FIELD.match(field_line)
    if not m:
        return False
    key = m.group(1).strip().rstrip(":").strip().lower()
    return key == "source"


def split_section_into_blocks(
    section_id: str, lines: list[str]
) -> list[tuple[str, list[str]]]:
    """Split one section's lines into per-atomic-block (block_id, lines) groups.

    A new block begins at each `**Source:**` field line (the first line the
    renderer emits per atomic block). Sections with zero or one Source line
    yield a single group whose id == section_id, so single-block output stays
    byte-identical to the pre-split behaviour. Lines preceding the first
    Source line (heading-level decision boxes, blanks) are attached to the
    first block.
    """
    boundaries = [i for i, ln in enumerate(lines) if _is_source_field_line(ln)]
    if len(boundaries) < 2:
        return [(section_id, lines)]

    groups: list[tuple[str, list[str]]] = []
    for n, start in enumerate(boundaries):
        end = boundaries[n + 1] if n + 1 < len(boundaries) else len(lines)
        if n == 0:
            # Attach any preamble (lines before the first Source) to block 0.
            block_lines = lines[:end]
            block_id = section_id
        else:
            block_lines = lines[start:end]
            block_id = f"{section_id}#{n}"
        groups.append((block_id, block_lines))
    return groups


# ──────────────────────────────────────────────────────────────────────────────
# Document splitter
# ──────────────────────────────────────────────────────────────────────────────

def split_into_sections(text: str, offered: Iterable[str] = ()) -> list[tuple[str, list[str]]]:
    """
    Split the document into (section_id, lines) tuples for each S## section.
    Lines before the first S## header are ignored (document header/preamble).

    A heading of the user's own (`### T5.5 done`, `## Notes`) begins and ends nothing. In a document of the renderer a
    section begins at a heading of its shape, or at one with an id of `offered`, whose heading the user changed, and
    ends at the next part. A document without such a heading, written by hand, is read by the looser rules.
    """
    sections: list[tuple[str, list[str]]] = []
    current_id: str | None = None
    current_lines: list[str] = []
    lines, offered = text.splitlines(), set(offered)
    rendered = any(RE_RENDERED_HEADER.match(line) for line in lines)

    for line in lines:
        m = RE_SECTION_HEADER.match(line)
        if m and (not rendered or RE_RENDERED_HEADER.match(line) or m.group(1).upper() in offered):
            if current_id is not None:
                sections.append((current_id, current_lines))
            current_id = m.group(1).upper()
            current_lines = []
        elif current_id is not None:
            # A level-2 header that isn't an S## section ends the current section.
            # This prevents "## Proposed MOCs", "## Needs Attention", etc. from
            # bleeding into the last S## item.
            if begins_part(line) if rendered else line.startswith("## "):
                sections.append((current_id, current_lines))
                current_id = None
                current_lines = []
            else:
                current_lines.append(line)

    if current_id is not None:
        sections.append((current_id, current_lines))

    return sections


def item_keys_by_section_id(doc: dict) -> dict[str, tuple[str, str] | None]:
    """Map each rendered section id to (item_key, display stem) from the doc.

    The rendered markdown carries only a bare display stem, but the markdown
    PATH is never just the markdown: `synthesis-conductor.md` passes
    `--suggestions-doc`, and that document holds `sections[].item_key` keyed by
    the same id the heading shows (`### S01 — …`). So identity is recoverable
    without changing a byte of what the user reads.

    The heading shows the action's flat `suggestion_id` (F-41), NOT the
    section id. The two are different sequences over one namespace: the
    reducer numbers every section it builds, the renderer numbers only the
    headings it emits, and they diverge as soon as anything is skipped. On the
    2026-09-15 document the reducer's S04 was the Elbsandstein plan while
    heading S04 was Kai.

    So `suggestion_id` is authoritative and `section.id` is a fallback, used
    only for a section that carries no `suggestion_id` at all — a document
    written before the flat counter, whose headings do show the section id.
    Registering both as equals made them collide: six of eleven ids came back
    ambiguous, every confirmed item lost its `item_key`, and Pass 2 fell back
    to reconstructing paths from `inbox_path + stem` — which is wrong for
    exactly the notes that live in a subfolder.

    An id that maps to two different keys is recorded as None — ambiguous, and
    never guessed. That rule is what kept the live failure from filing Kai's
    note out of Elbsandstein's source, and it applies within each tier.
    """
    lookup: dict[str, tuple[str, str] | None] = {}
    for sid, section, _actions in section_ids.by_heading(doc):
        key = section.get("item_key")
        if not key:
            continue
        value = (key, section.get("stem") or "")
        lookup[sid] = value if lookup.get(sid, value) == value else None
    return lookup


def bind_section_item_key(
    item: dict, lookup: dict[str, tuple[str, str] | None]
) -> None:
    """Attach `item_key` to a parsed section, or leave it unset (ADR-1/ADR-2).

    The id match alone is not evidence: the user owns this document and may
    have retyped the Source line. The display stem is therefore cross-checked
    against the one the doc recorded before binding — on a mismatch the key is
    left unset, so the item falls back to the reconstruction. A wrong key names
    a specific wrong note, which is strictly worse than a fallback that may
    simply find nothing.

    Compared on the basename so a path-qualified source link still binds
    (spec 034 T5.1 qualifies links for same-filename groups).
    """
    entry = lookup.get(item.get("id"))
    if not entry:
        return
    key, doc_stem = entry
    parsed = (item.get("source_path") or "").rsplit("/", 1)[-1]
    if parsed.endswith(".md"):
        parsed = parsed[:-3]
    if doc_stem and parsed and parsed != doc_stem:
        return
    item["item_key"] = key


# ──────────────────────────────────────────────────────────────────────────────
# Main
# ──────────────────────────────────────────────────────────────────────────────

def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Parse a confirmed Tomo suggestions document and output approved "
            "items as JSON."
        )
    )
    parser.add_argument(
        "--file",
        metavar="PATH",
        help="Path to the suggestions markdown file (defaults to stdin)",
    )
    parser.add_argument(
        "--fan-resolve-file",
        metavar="PATH",
        help=(
            "Optional companion fan-resolve suggestions doc. When provided, "
            "its approved per-item atomic sections are merged into the "
            "primary doc's FAN log_entries by stem (XDD 012)."
        ),
    )
    parser.add_argument(
        "--fan-resolve-json",
        metavar="PATH",
        help=(
            "Optional vault-published _suggestions-fan.json wire sibling (ADR-026). "
            "When BOTH this and --suggestions-json are edited, the companion merge "
            "is done entirely from the two wires (build_from_wire), never the "
            "markdown — the JSON flow behaves exactly like the markdown companion."
        ),
    )
    parser.add_argument(
        "--suggestions-doc",
        metavar="PATH",
        help=(
            "Optional structured suggestions-doc JSON (reducer output). Supplies "
            "the Pass-1 placement anchor as the apply-time default per checked "
            "MOC (spec 022/023) and the item_key identity join (spec 034). "
            "Defaults to the sibling / tomo-tmp copy of the structured doc the "
            "input markdown was rendered from, chosen by its own tomo.doc_type "
            "(suggestions-fan-doc.json for a fan document, suggestions-doc.json "
            "otherwise); absent → Placement-line parsing only."
        ),
    )
    parser.add_argument(
        "--suggestions-json",
        metavar="PATH",
        help=(
            "Optional vault-published _suggestions.json sibling (ADR-026). When "
            "edited (embedded emit_digest no longer matches), the JSON is "
            "authoritative for MOC selection/anchors and proposed-MOC "
            "rename/decision; otherwise the markdown path is used unchanged."
        ),
    )
    args = parser.parse_args()

    # ── Read input ────────────────────────────────────────────────
    try:
        if args.file:
            with open(args.file, encoding="utf-8") as fh:
                text = fh.read()
        else:
            text = sys.stdin.read()
    except OSError as exc:
        print(f"error: cannot read input: {exc}", file=sys.stderr)
        return 1

    if not text.strip():
        print("error: input is empty", file=sys.stderr)
        return 1

    # ── Pre-parse dispatch: MOC proposal-doc (F-43 T4.1) ─────────
    filename = args.file or ""
    if _is_moc_proposal_doc(text, filename=filename):
        # spec 028 T3.4: the override-header marker follows the active profile's
        # parent marker, carried in the suggestions-doc conventions block; absent
        # block → default up::.
        _doc_path = args.suggestions_doc or _default_doc_path(filename, text)
        _parent_marker = _parent_marker_from_doc(_doc_path)
        proposals = parse_moc_proposal_doc(
            text, filename=filename, parent_marker=_parent_marker
        )
        print(json.dumps(proposals, ensure_ascii=False, indent=2))
        return 0

    def _add_groups(output: dict, shown: list[dict], run_ids: list[str]) -> None:
        """Put in the approved tag-handler groups, with the text and place this document showed (spec 052)."""
        if shown:
            _doc_path = args.suggestions_doc or _default_doc_path(filename, text)
            output.update(approved_groups.of_document(shown, run_ids, _doc_path))

    # Read the companion fan-resolve doc up-front (if any) so its proposed
    # MOCs merge by-name with the primary's: a fanned force-atomic item can
    # have no thematic match and propose a new MOC that joins the same-named
    # primary proposal (#67). resolve_text is reused by the atomic-section
    # reconciliation pass below.
    resolve_text = ""
    if args.fan_resolve_file:
        try:
            with open(args.fan_resolve_file, encoding="utf-8") as fh:
                resolve_text = fh.read()
        except OSError as exc:
            print(
                f"warning: cannot read --fan-resolve-file "
                f"{args.fan_resolve_file}: {exc}",
                file=sys.stderr,
            )
            resolve_text = ""

    # ── ADR-026: JSON-only precedence ─────────────────────────────
    # When the vault _suggestions.json sibling was edited (its emit_digest no
    # longer matches a recomputation), it is the SOLE authoritative source:
    # rebuild the entire output from the wire and never read the markdown. No
    # mixing.
    if not args.fan_resolve_file:
        # Primary flow (no companion): edited primary wire → JSON-only.
        _wire = load_changed_wire(args.suggestions_json, text)
        if _wire is not None:
            # F9: the wire carries source_item_key on every daily entry
            # directly — build_from_wire's verbatim passthrough already
            # reproduces it, no post-hoc restore needed (spec 035).
            _out = build_from_wire(_wire, _load_moc_template())
            _add_groups(_out, _wire.get("tag_handler_groups") or [], _out["source_run_ids"])
            print(json.dumps(_out, indent=2, ensure_ascii=False))
            print(
                "suggestions-json: edited wire is authoritative (JSON-only path)",
                file=sys.stderr,
            )
            return 0
    else:
        # Companion flow: when BOTH the primary and the fan wire were edited, the
        # merge is done entirely from the two wires — the fan-resolve flow now has
        # JSON-only parity with the primary. Mixed/neither edited → markdown below.
        _p = load_changed_wire(args.suggestions_json, text)
        _f = load_changed_wire(args.fan_resolve_json, resolve_text)
        if _p is not None and _f is not None:
            # F9: same passthrough as the primary flow above — no restore.
            _out = build_from_wire_companion(_p, _f, _load_moc_template())
            _add_groups(_out, _p.get("tag_handler_groups") or [], source_run_ids.from_wires(_p))
            print(json.dumps(_out, indent=2, ensure_ascii=False))
            print(
                "companion: both wires edited — JSON-only merge (build_from_wire_companion)",
                file=sys.stderr,
            )
            return 0
        if _p is not None or _f is not None:
            print(
                "warning: companion has only ONE edited wire — falling back to the "
                "markdown merge (mixed markdown/JSON authority is not supported)",
                file=sys.stderr,
            )

    # ── Split and parse ───────────────────────────────────────────
    # The text of a tag-handler group can hold any line. Only its own reader gets it.
    rest = without_section(text)

    # spec 022/023: load the structured Pass-1 anchor map (section id → moc
    # stem → anchor) from the structured doc this markdown was rendered from
    # (spec 034 T6.4a — a fan document resolves its OWN doc). Supplies the
    # apply-time DEFAULT anchor per checked MOC; the rendered **Placement:**
    # line overrides it when hand-edited. Absent doc → empty map (back-compat).
    _own_doc_path = args.suggestions_doc or _default_doc_path(filename, text)
    _own_doc = structured_doc(text, _own_doc_path, args.suggestions_json)
    doc_anchor_map = anchor_map_from_doc(_own_doc)
    # spec 034: the rendered document carries a display stem only, so identity
    # is joined back from the structured doc it was rendered from. Empty when
    # no doc is reachable — every item then falls back to the reconstruction,
    # exactly as before this existed.
    doc_item_keys = item_keys_by_section_id(_own_doc)

    raw_sections = split_into_sections(rest, doc_item_keys)

    if not raw_sections:
        print("warning: no S## sections found in document", file=sys.stderr)

    confirmed_items: list[dict] = []
    skipped_items: list[dict] = []
    total_sections = len(raw_sections)

    # Keep parsed sections so the Force-Atomic reconciliation pass can promote
    # unapproved items later.
    parsed_sections: list[dict] = []

    # F-41: split each rendered section into per-atomic-block groups on
    # **Source:** boundaries. Sections with ≤1 Source line yield one group
    # whose id == section_id, keeping single-block output byte-identical.
    for section_id, lines in itertools.chain.from_iterable(
        split_section_into_blocks(sid, lns) for sid, lns in raw_sections
    ):
        try:
            # Per-block ids carry a "#N" suffix (F-41); the anchor map is keyed
            # by the base section id.
            base_id = section_id.split("#", 1)[0]
            item = parse_section(section_id, lines, doc_anchor_map.get(base_id), offered_mocs(_own_doc))
        except Exception as exc:  # noqa: BLE001
            print(
                f"warning: skipping {section_id} — parse error: {exc}",
                file=sys.stderr,
            )
            skipped_items.append({"id": section_id, "disposition": "error"})
            continue

        if item is None:
            print(
                f"warning: skipping {section_id} — returned None",
                file=sys.stderr,
            )
            skipped_items.append({"id": section_id, "disposition": "error"})
            continue

        bind_section_item_key(item, doc_item_keys)
        parsed_sections.append(item)

        if item["approved"]:
            confirmed_items.append({
                "id": item["id"],
                # source_path stays the display stem (ADR-2); item_key is the
                # identity Pass 2 addresses the note by (ADR-1).
                "source_path": item["source_path"],
                "item_key": item.get("item_key"),
                "audio_peer": item.get("audio_peer"),
                "attachments": item.get("attachments") or [],
                "type": item["type"],
                "approved": item["approved"],
                "delete_source": item["delete_source"],
                "keep_source": item["keep_source"],
                "action": item["action"],
                "title": item["title"],
                "tags": item["tags"],
                "parent_moc": item["parent_moc"],
                "parent_mocs": item["parent_mocs"],
                "candidate_mocs": item.get("candidate_mocs", []),
                "destination": item["destination"],
                "template": item["template"],
                "summary": item["summary"],
                "classification": item["classification"],
            })
        else:
            disposition = "delete_source" if item["delete_source"] else "skip"
            skipped_items.append({
                "id": section_id,
                "source_path": item["source_path"],
                "item_key": item.get("item_key"),
                "disposition": disposition,
                **({KEPT_BECAUSE: KEEP_TICKED} if item["keep_source"] else {}),
            })

    # ── Parse Proposed MOCs ────────────────────────────────────
    moc_template = _load_moc_template()

    # spec 034 T6.4a: the resolve document is a document in its own right —
    # rendered from its own structured doc, with its own section-id namespace.
    # Its identity keys, placement anchors and proposed-MOC members are joined
    # back from THAT doc, resolved by its own tomo.doc_type exactly as the
    # input markdown's are. Unreadable resolve markdown → no doc, and every
    # consumer below is already gated on `resolve_text`.
    _resolve_doc = (
        structured_doc(resolve_text, _default_doc_path(args.fan_resolve_file, resolve_text), args.fan_resolve_json)
        if args.fan_resolve_file and resolve_text.strip() else {}
    )
    resolve_item_keys = item_keys_by_section_id(_resolve_doc)
    resolve_anchor_map = anchor_map_from_doc(_resolve_doc)

    # Recover proposed-MOC members from the structured docs (the render drops
    # the SNN members; we resolve topic → members and bind them to the
    # create_moc below so the new MOC gets its child down-links).
    primary_members = _topic_member_stems(_own_doc)
    fan_members = _topic_member_stems(_resolve_doc, from_resolve=True)
    # Enrich member_stems INSIDE parse (before its internal same-name merge) so
    # a name merged from multiple topics keeps every topic's members.
    primary_pmocs = parse_proposed_mocs(
        rest, config_template=moc_template, topic_members=primary_members
    )
    fan_pmocs = (
        parse_proposed_mocs(
            resolve_text, config_template=moc_template, topic_members=fan_members
        )
        if resolve_text.strip() else []
    )
    proposed_mocs = _merge_proposed_mocs_by_name(primary_pmocs + fan_pmocs)
    if proposed_mocs:
        confirmed_items.extend(proposed_mocs)
        print(
            f"proposed_mocs: {len(proposed_mocs)} approved"
            + (f" ({len(fan_pmocs)} from fan-resolve)" if fan_pmocs else ""),
            file=sys.stderr,
        )

    # ── Parse Tag-Handler Updates (spec 024 T4.1) ─────────────
    approved_tag_handler_group_ids = parse_tag_handler_groups(text)
    tag_handler_keep_source_group_ids = parse_tag_handler_keep_source(text)
    if approved_tag_handler_group_ids:
        print(
            f"tag_handler_groups: {len(approved_tag_handler_group_ids)} approved, "
            f"{len(tag_handler_keep_source_group_ids)} keep-source",
            file=sys.stderr,
        )

    # ── Parse Daily Notes Updates ─────────────────────────────
    daily_updates = parse_daily_updates(rest, keep_links=True, offered=linked_notes(_own_doc))
    # The rendered daily block carries only a display stem, so the identity of
    # each entry's source note is recovered from the structured doc it was
    # rendered from — Pass 2 emits a delete_source for daily-only items.
    _entry_links = {id(e): e.get("source_link") for d in daily_updates for bucket in ("trackers", "log_entries") for e in d.get(bucket) or []}
    enrich_daily_updates_with_item_keys(daily_updates, _own_doc)
    if daily_updates:
        accepted_count = sum(
            1 for d in daily_updates
            for lst in (d.get("trackers", []), d.get("log_entries", []), d.get("log_links", []))
            for item in lst if item.get("accepted")
        )
        print(
            f"daily_updates: {len(daily_updates)} dates, {accepted_count} accepted items",
            file=sys.stderr,
        )

    # ── Parse companion FAN-resolve doc (XDD 012) ───────────────
    # When the user approved a <date>_suggestions-fan.md in addition to
    # the primary doc, its approved atomic sections carry the proposals
    # generated by the force_atomic=true Pass-2 subflow. Parse them into
    # a list so the reconciliation pass below can pick
    # them up for FAN log_entries that had no primary-doc section.
    # F-41 (T4.2): a single SNN heading can carry
    # N atomic blocks (same multi-block render layout as the primary doc).
    resolve_sections: list[dict] = []
    if args.fan_resolve_file and resolve_text.strip():
        for section_id, lines in itertools.chain.from_iterable(
            split_section_into_blocks(sid, lns)
            for sid, lns in split_into_sections(resolve_text, resolve_item_keys)
        ):
            try:
                # Per-block ids carry a "#N" suffix (F-41); both maps are keyed
                # by the base section id.
                base_id = section_id.split("#", 1)[0]
                item = parse_section(
                    section_id, lines, resolve_anchor_map.get(base_id), offered_mocs(_resolve_doc)
                )
            except Exception as exc:  # noqa: BLE001
                print(
                    f"warning: resolve-doc {section_id} parse error: {exc}",
                    file=sys.stderr,
                )
                continue
            if item is None:
                continue
            # spec 034 T6.4a: `_promote_entry` reads `item_key` off this
            # section, so a resolve atomic that never binds one addresses its
            # note by display stem and a subfolder note cannot be filed.
            bind_section_item_key(item, resolve_item_keys)
            resolve_sections.append(item)

    # ── Reconcile Force Atomic Note promotions ─────────────────
    # When the user ticks [x] Force Atomic Note on a log_entry, they're
    # saying "also create a standalone note for this source," even if
    # the per-item section's own Approve box is empty. Three-way lookup:
    #   (a) primary-doc per-item section (legacy promote path, commit 2665f81)
    #   (b) resolve-doc atomic section (XDD 012 new path)
    #   (c) neither → pending_fan_resolutions[] (Pass 2 will trigger the
    #       resolve subflow to generate (b) for next run)
    # All of it is joined over the source note, never over its name: two inbox
    # notes can share one, and the other would be filed unasked (spec 052).
    asked = [
        {**le, "source_link": _entry_links.get(id(le))}
        for d in daily_updates for le in d.get("log_entries", [])
        if le.get("force_atomic_note") and le.get("source_stem")
    ]
    entries = [le for d in daily_updates for bucket in ("trackers", "log_entries", "log_links") for le in d.get(bucket) or []]
    sources = Sources([*parsed_sections, *resolve_sections, *entries, *asked], (_own_doc, _resolve_doc))
    source_by_section = {s["id"]: sources.of(s) for s in parsed_sections}
    # Only approved atomic sections of the resolve doc count. Unchecked = user
    # hasn't accepted the proposal yet.
    resolve_sections = [s for s in resolve_sections if s.get("approved")]
    # Names for which it cannot be told which note was asked for: nothing is
    # promoted, and instruction-render tells the user.
    unclear_sources: list[str] = []

    def _is_unclear(item: dict, source: str | None) -> bool:
        """True, and remembered, when the source of `item` or of a proposal of its name cannot be told."""
        nameless = [s for s in resolve_sections if name_of(s) == name_of(item) and sources.of(s) is None]
        if source is not None and not nameless:
            return False
        if name_of(item) not in unclear_sources:
            unclear_sources.append(name_of(item))
        return True

    promoted = 0
    from_resolve = 0
    pending_fan_resolutions: list[dict] = []
    already_in = {source_by_section.get(c.get("id")) for c in confirmed_items} - {None}
    # Track per-block confirmations by id so a stem with N atomic blocks can
    # have some user-approved and the rest FAN-promoted without duplication.
    confirmed_ids = {c.get("id") for c in confirmed_items}
    seen_pending: set[str] = set()
    # The resolve doc has its OWN S01.. id namespace that collides with the
    # primary doc's, so resolve atomics are de-duped against ids promoted FROM
    # the resolve doc (not the primary confirmed_ids) and re-numbered to a
    # collision-free SNN — otherwise a colliding id both drops the atomic here
    # AND corrupts instruction-render's id_index (same id, two items).
    resolve_promoted_ids: set[str] = set()
    _used_nums = {
        int(m.group(1)) for m in (re.match(r"S0*(\d+)", c or "") for c in confirmed_ids) if m
    }
    _id_counter = [max(_used_nums, default=0)]

    def _alloc_resolve_id() -> str:
        _id_counter[0] += 1
        return f"S{_id_counter[0]:02d}"

    kept_sources = {source_by_section[s["id"]] for s in parsed_sections if s.get("keep_source")} - {None}

    def _promote_entry(sec: dict, from_resolve: bool) -> dict:
        sec["approved"] = True
        sec["delete_source"] = False
        entry = {
            "id": sec["id"],
            "source_path": sec["source_path"],
            "item_key": sec.get("item_key"),
            # Both fields belong to the canonical confirmed-item shape built
            # above; omitting them here filed the note and left its audio peer
            # and attachments behind in the inbox (#161).
            "audio_peer": sec.get("audio_peer"),
            "attachments": sec.get("attachments") or [],
            "type": sec["type"],
            "approved": True,
            "delete_source": False,
            "keep_source": bool(sec.get("keep_source", False)),
            "action": sec.get("action"),
            "title": sec["title"],
            "tags": sec["tags"],
            "parent_moc": sec["parent_moc"],
            "parent_mocs": sec["parent_mocs"],
            "candidate_mocs": sec.get("candidate_mocs", []),
            "destination": sec["destination"],
            "template": sec["template"],
            "summary": sec["summary"],
            "classification": sec["classification"],
            "force_atomic": True,  # trace marker for instruction-render logs
        }
        if from_resolve:
            entry["from_resolve"] = True
            entry["keep_source"] = entry["keep_source"] or sources.of(sec) in kept_sources
            entry["resolve_id"] = sec["id"]
        return entry

    for log_entry in asked:
        source, stem = sources.of(log_entry), _item_key_of(log_entry.get("source_stem"))
        if source is None and _is_unclear(log_entry, source):
            continue
        # Branch (a): primary-doc per-item section(s). A stem may carry N
        # atomic blocks (F-41) — promote every block not already confirmed.
        primary_secs = [
            s for s in parsed_sections
            if sources.of(s) == source and s.get("id") not in confirmed_ids
        ]
        if primary_secs:
            for sec in primary_secs:
                entry = _promote_entry(sec, from_resolve=False)
                confirmed_items.append(entry)
                confirmed_ids.add(entry["id"])
                promoted += 1
            already_in.add(source)
            skipped_items[:] = [
                s for s in skipped_items if source_by_section.get(s.get("id")) != source
            ]
            continue

        if source in already_in:
            continue  # user already checked per-item Approve — Force is a no-op

        # Branch (b): resolve-doc atomic section(s). A stem may carry N
        # blocks (F-41 T4.2) — promote every block not already confirmed.
        resolve_secs = [
            s for s in resolve_sections
            if sources.of(s) == source and s.get("id") not in resolve_promoted_ids
        ]
        if resolve_secs:
            for sec in resolve_secs:
                resolve_promoted_ids.add(sec.get("id"))
                entry = _promote_entry(sec, from_resolve=True)
                entry["id"] = _alloc_resolve_id()
                from_resolve += 1
                confirmed_items.append(entry)
                confirmed_ids.add(entry["id"])
            already_in.add(source)
            # Drop the matching skipped entry (if any) so counts stay clean.
            skipped_items[:] = [
                s for s in skipped_items if source_by_section.get(s.get("id")) != source
            ]
        elif not _is_unclear(log_entry, source):
            # Branch (c): no matching section anywhere. Record the item so
            # Pass 2 can trigger the resolve subflow next.
            if source in seen_pending:
                continue
            seen_pending.add(source)
            # Pull a short summary from the log entry content (first 140
            # chars) for the resolve-doc writer to display.
            summary = (log_entry.get("content") or "").strip()
            if len(summary) > 140:
                summary = summary[:137] + "…"
            pending_fan_resolutions.append({
                "stem": stem,
                # Reconstruct a best-effort source_path; log_entry may only
                # carry source_stem. Pass 2 will verify via kado-search.
                "source_path": log_entry.get("source_path") or f"{stem}.md",
                "log_entry_summary": summary,
            })

    # ── Section-level Force Atomic (suppressed low-worthiness blocks, #88) ──
    # A suppressed light block has no Approve box (→ it landed in skipped_items)
    # and carries no template/location/MOC. Ticking its "Force Atomic Note" box
    # routes the stem to the resolve subflow — Pass 2 rebuilds the full atomic
    # from source. Runs AFTER the daily-driven loop so already_in /
    # seen_pending de-dup against it.
    #
    # Carries the same (b)/(c) split as the daily-driven loop above: consume an
    # approved resolve-doc proposal when one exists, park only when none does.
    # Without (b) this loop parked unconditionally, so the proposal the user
    # had just approved was re-parked on every run and the subflow could never
    # complete — a livelock reported as "you left its Approve box unticked"
    # while the box was ticked (#165).
    for sec in parsed_sections:
        if not sec.get("force_atomic"):
            continue
        source, stem = sources.of(sec), _item_key_of(sec.get("source_path"))
        if not stem or source in already_in or source in seen_pending:
            continue
        if source is None and _is_unclear(sec, source):
            continue

        # (b) resolve-doc atomic section(s) — a stem may carry N blocks (F-41).
        resolve_secs = [
            s for s in resolve_sections
            if sources.of(s) == source and s.get("id") not in resolve_promoted_ids
        ]
        if resolve_secs:
            for rsec in resolve_secs:
                resolve_promoted_ids.add(rsec.get("id"))
                entry = _promote_entry(rsec, from_resolve=True)
                entry["id"] = _alloc_resolve_id()
                from_resolve += 1
                confirmed_items.append(entry)
                confirmed_ids.add(entry["id"])
            already_in.add(source)
            skipped_items[:] = [
                s for s in skipped_items if source_by_section.get(s.get("id")) != source
            ]
            continue
        if _is_unclear(sec, source):
            continue

        # (c) no proposal yet — park so Pass 2 generates one.
        seen_pending.add(source)
        summary = (sec.get("summary") or sec.get("title") or "").strip()
        if len(summary) > 140:
            summary = summary[:137] + "…"
        pending_fan_resolutions.append({
            "stem": stem,
            "source_path": sec.get("source_path") or f"{stem}.md",
            "log_entry_summary": summary,
        })
        # Remove from skipped (it's being force-atomic'd, not skipped). With Keep source files
        # ticked the record stays: an accepted entry of the day would delete the note.
        skipped_items[:] = [
            s for s in skipped_items if source_by_section.get(s.get("id")) != source or s.get(KEPT_BECAUSE)
        ]

    if promoted:
        print(
            f"force_atomic: promoted {promoted} per-item section(s) to confirmed",
            file=sys.stderr,
        )
    if from_resolve:
        print(
            f"force_atomic: merged {from_resolve} atomic(s) from resolve doc",
            file=sys.stderr,
        )
    if pending_fan_resolutions:
        print(
            f"force_atomic: {len(pending_fan_resolutions)} log entries have "
            "Force Atomic Note but no atomic proposal — resolve subflow will "
            "be triggered by Pass 2.",
            file=sys.stderr,
        )

    # The boxes below the daily entries (spec 052 T5.6), after everything that makes a note of a source.
    skipped_items += ticked_deletions(rest, _own_doc, daily_updates, _entry_links, parsed_sections, asked, already_in, sources)

    # Bind proposed-MOC members → supporting_items (down-links). Runs AFTER fan
    # reconciliation so a fan-promoted member (re-numbered id) is resolvable.
    unclear_members = bind_members(confirmed_items, _own_doc, _resolve_doc)
    # Lifted at the same site the other internal fields are stripped: the
    # carrier must not reach a confirmed item, and the record must reach the
    # output dict below.
    merged_moc_proposals = _lift_merged_moc_records(confirmed_items)

    # spec 037 T3.0: the owner's Attachment-Conflicts remedy, joined to its
    # proposed rename basename from the structured doc already loaded above
    # (_own_doc). Empty list when the document carries no ## Attachment
    # Conflicts section — instruction-render.py forwards this key to
    # build_actions -> _build_move_asset_actions, which for now accepts it
    # and ignores it (T3.1 consumes it).
    attachment_conflict_remedies = _join_attachment_conflict_remedies(
        parse_attachment_conflict_remedies(rest), _own_doc
    )

    output = {
        "confirmed_items": confirmed_items,
        # spec 034 T6.0c — see the wire path's note. Same record, same shape;
        # this path merges twice, so the carrier is reentrant across both.
        "merged_moc_proposals": merged_moc_proposals,
        # Members of a new MOC of which it is not clear which note is meant:
        # instruction-render tells the user (spec 052).
        **({"unclear_members": unclear_members} if unclear_members else {}),
        # The same for a ticked Force Atomic Note: nothing was promoted.
        **({"unclear_sources": unclear_sources} if unclear_sources else {}),
        "daily_updates": daily_updates,
        "skipped": skipped_items,
        # XDD 012: items with FAN-without-section that Pass 2 must
        # resolve via a follow-up subflow. Empty list when nothing pending.
        "pending_fan_resolutions": pending_fan_resolutions,
        # spec 024 T4.1: group ids the user approved in ## Tag-Handler Updates.
        # instruction-render maps each to its group-result JSON and emits one
        # insert_under_marker. Empty list when no group approved.
        "approved_tag_handler_group_ids": approved_tag_handler_group_ids,
        # Group ids the user opted out of source-deletion via "Keep source files".
        # instruction-render suppresses the paired delete_source for these.
        "tag_handler_keep_source_group_ids": tag_handler_keep_source_group_ids,
        "attachment_conflict_remedies": attachment_conflict_remedies,
        # Same field as on the wire path. `resolve_text` is empty without a
        # readable fan document, which then adds no id.
        "source_run_ids": source_run_ids.from_markdown(text, resolve_text),
        "total_sections": total_sections,
        "total_approved": len(confirmed_items),
        "total_skipped": len(skipped_items),
    }

    _add_groups(output, shown_groups(text), source_run_ids.from_markdown(text))
    print(json.dumps(output, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
