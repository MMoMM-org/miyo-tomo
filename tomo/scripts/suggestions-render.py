#!/usr/bin/env python3
# version: 0.27.2
"""Render tomo-tmp/suggestions-doc.json to final suggestions markdown.

Deterministic markdown renderer — no LLM involved. The orchestrator runs
this after the reducer and writes the output to the vault via kado-write.

Input:  suggestions-doc.json (from suggestions-reducer.py)
Output: Final suggestions markdown file (written to --output path)

Section order (strict):
  1. Frontmatter + Approved checkbox + Decision-precedence note + Summary
  2. Daily Notes Updates (when non-empty)
  3. Tag-Handler Updates (when non-empty)
  4. Attachment Conflicts (when non-empty)
  5. Suggestions (per-item sections)
  6. Proposed MOCs (when non-empty)
  7. Needs Attention (when non-empty)
"""
import json
import re
import sys
import argparse

import yaml

from lib.doc_frontmatter import TOMO_DOC_CSSCLASS, build_tomo_block
from lib.profile_conventions import ensure_suffix
from lib.render_md import compute_payload_digest
from lib.wire_version import wire_schema_version


def render_frontmatter(d: dict) -> list[str]:
    # F-47 T2.5: fan-resolve docs carry doc_type='suggestions-fan' so
    # byFrontmatter queries for doc_type=suggestions don't match them.
    doc_type = (
        "suggestions-fan"
        if d.get("doc_variant") == "fan-resolve"
        else "suggestions"
    )
    tomo_block = build_tomo_block(
        doc_type=doc_type,
        state="pending-approval",
        run_id=d["run_id"],
    )
    fm: dict = {
        "type": "tomo-suggestions",
        "cssclasses": [TOMO_DOC_CSSCLASS],
        "generated": d["generated"],
        "tomo_version": "0.1.0",
        "profile": d["profile"],
        "source_items": d["source_items"],
        "run_id": d["run_id"],
        "tomo": tomo_block,
    }
    body = yaml.dump(fm, allow_unicode=True, sort_keys=False, default_flow_style=False)
    lines = ["---"] + body.rstrip("\n").splitlines() + ["---"]
    return lines


def render_header(d: dict) -> list[str]:
    date = d["generated"][:10]
    variant = d.get("doc_variant", "primary")
    if variant == "fan-resolve":
        h1 = f"# Inbox Suggestions — Force-Atomic Resolve — {date}"
    else:
        h1 = f"# Inbox Suggestions — {date}"
    lines = [
        "",
        h1,
        "",
        "- [ ] Approved — check this box when you have finished reviewing, then run `/inbox` for Pass 2",
        "",
    ]

    precedence = d.get("decision_precedence_note", "").strip()
    if precedence:
        lines.append(f"> {precedence}")
        lines.append("")

    preamble = d.get("attachments_preamble", "").strip()
    if preamble:
        lines.append(f"> {preamble}")
        lines.append("")

    return lines


def render_summary(d: dict) -> list[str]:
    daily_count = len(d.get("daily_notes_updates") or [])
    th_count = len(d.get("tag_handler_updates") or [])
    lines = [
        "## Summary",
        "",
        f"- Items processed: {d['source_items']}",
        f"- Sections: {len(d['sections'])}",
    ]
    if daily_count:
        lines.append(f"- Daily note updates: {daily_count}")
    if th_count:
        lines.append(f"- Tag-handler updates: {th_count}")
    lines.append(f"- Proposed MOCs: {len(d['proposed_mocs'])}")
    lines.append(f"- Needs attention: {len(d['needs_attention'])}")
    lines.append("")
    return lines


def render_daily_updates(d: dict) -> list[str]:
    md = (d.get("rendered_daily_updates_md") or "").strip()
    if not md:
        return []
    return [md, ""]


def render_tag_handler_updates(d: dict) -> list[str]:
    """Render the ## Tag-Handler Updates block from the pre-rendered reducer output.

    Mirrors render_daily_updates: reads rendered_tag_handler_updates_md verbatim,
    returns [] when absent or empty so the section is omitted cleanly.
    """
    md = (d.get("rendered_tag_handler_updates_md") or "").strip()
    if not md:
        return []
    return [md, ""]


def render_attachment_conflicts(d: dict) -> list[str]:
    """Render the ## Attachment Conflicts block from the pre-rendered reducer output.

    Mirrors render_tag_handler_updates: reads rendered_attachment_conflicts_md
    verbatim, returns [] when absent or empty so the section is omitted cleanly
    (spec 037 T2.2).
    """
    md = (d.get("rendered_attachment_conflicts_md") or "").strip()
    if not md:
        return []
    return [md, ""]


def _extract_atomic_title(rendered_md: str, fallback: str) -> str:
    """Extract 'Suggested name' from rendered_md, strip ← hints, fall back to stem."""
    m = re.search(r"\*\*Suggested name:\*\*\s*([^\n]+)", rendered_md)
    title = m.group(1).strip() if m else fallback
    if "←" in title:
        title = title[:title.index("←")].strip()
    return title


def render_suggestions(d: dict) -> list[str]:
    if not d["sections"]:
        return []
    lines = ["## Suggestions", ""]
    for s in d["sections"]:
        for a in s["actions"]:
            if a.get("kind") == "create_atomic_note":
                sid = a.get("suggestion_id") or s["id"]
                title = _extract_atomic_title(a["rendered_md"], s["stem"])
                lines.append(f"### {sid} — {title}")
            lines.append(a["rendered_md"])
            lines.append("")
    return lines


def render_proposed_mocs(d: dict) -> list[str]:
    mocs = d.get("proposed_mocs") or []
    if not mocs:
        return []
    moc_suffix = (d.get("conventions") or {}).get("moc_suffix", "")
    lines = ["## Proposed MOCs", ""]
    for pm in mocs:
        topic = pm.get("topic", "")
        name = pm.get("name") or ensure_suffix(topic, moc_suffix)
        note_titles = pm.get("note_titles")
        if note_titles:
            supporting = ", ".join(note_titles)
        else:
            supporting = ", ".join(pm.get("items", []))
        parent = pm.get("parent", "")
        tags = ", ".join(pm.get("tags", []))
        tag_line = f"- **Suggested tags:** {tags}" if tags else ""
        reason = pm.get("reason", "")

        entry = [
            f"### Proposed MOC: {topic}",
            f"- **Name:** {name}    \u2190 edit this to rename the MOC before approving",
            f"- **Parent:** [[{parent}]]    \u2190 change parent MOC if needed",
            f"- **Supporting notes:** {supporting}",
        ]
        if reason:
            entry.append(f"- **Why:** {reason}")
        if tag_line:
            entry.append(tag_line)
        entry.extend([
            "- **Decision:**",
            "  - [ ] Approve (create this MOC with the Name above)",
            "",
        ])
        lines.extend(entry)
    return lines


def render_needs_attention(d: dict) -> list[str]:
    items = d.get("needs_attention") or []
    if not items:
        return []
    lines = ["## Needs Attention", ""]
    for n in items:
        lines.extend([
            f"### {n.get('stem', '')}",
            f"**Error:** {n.get('error', '')}",
            "",
        ])
    return lines


# ── Suggestions wire (ADR-026) ───────────────────────────────────────────
# A structured, vault-published sibling of _suggestions.md that the Hashi
# Suggestions Editor reads/edits. Projected from the same suggestions-doc.json
# the markdown is rendered from; render-intermediate fields (rendered_md, …) are
# dropped. Conforms to schemas/suggestions-wire.schema.json.


def _wire_selected(moc: dict) -> bool:
    """Pre-checked state for a candidate MOC — mirrors reducer.moc_link_line."""
    if "pre_check" in moc:
        return bool(moc.get("pre_check"))
    return (moc.get("score") or 0) >= 0.5


def _wire_anchor(anchor: dict | None) -> dict | None:
    """Project a suggestions-doc anchor to the wire anchor shape (same keys).

    Guard (ADR-026): `inside` is executable only on callout anchors — the
    executor hard-fails `inside` on heading/line. Coerce it to `after` here so
    the wire can never carry an unexecutable placement.
    """
    if not anchor:
        return None
    placement = anchor.get("placement")
    if placement == "inside" and anchor.get("type") != "callout":
        placement = "after"
    return {
        "type": anchor.get("type"),
        "value": anchor.get("value"),
        "placement": placement,
        "new_section": anchor.get("new_section"),
        "alt_headings": [h for h in (anchor.get("alt_headings") or []) if h],
        "fit_confidence": anchor.get("fit_confidence"),
    }


_PARSER_MOD = None
_THG_MOD = None


def _group_id_fn():
    """Lazily load the tag-handler-group module's stable group_id() (ADR-026
    Hashi flag 3) so the wire can join descriptive fields to each group by id."""
    global _THG_MOD
    if _THG_MOD is None:
        import importlib.util
        import pathlib

        path = pathlib.Path(__file__).resolve().parent / "tag-handler-group.py"
        spec = importlib.util.spec_from_file_location("_thg_for_wire", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _THG_MOD = mod
    return _THG_MOD.group_id


def _parser_mod():
    """Lazily load suggestion-parser.py to reuse its section parsers.

    The daily-note and tag-handler sections are mirrored into the wire by parsing
    our OWN freshly-rendered markdown with the parser's own functions — so the
    wire carries the exact parse-output shape and build_from_wire reproduces it
    (parity by construction). Reusing the parser avoids a second, divergent
    implementation of those intricate sub-parsers.
    """
    global _PARSER_MOD
    if _PARSER_MOD is None:
        import importlib.util
        import pathlib

        path = pathlib.Path(__file__).resolve().parent / "suggestion-parser.py"
        spec = importlib.util.spec_from_file_location("_suggestion_parser_for_wire", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _PARSER_MOD = mod
    return _PARSER_MOD


def _wire_note(section: dict, action: dict) -> dict:
    """Project one create_atomic_note action to a full-mirror wire suggestion."""
    item = action.get("item") or {}
    sid = action.get("suggestion_id") or section["id"]
    worthiness = item.get("worthiness")
    # Mirror the Approve pre-check: checked (⇒ approve) when worthiness >= 0.5.
    decision = "approve" if (worthiness is not None and worthiness >= 0.5) else "skip"
    candidate_mocs = [
        {
            "path": moc["path"],
            "selected": _wire_selected(moc),
            "anchor": _wire_anchor(moc.get("anchor")),
            "source": "tomo",
        }
        for moc in (action.get("candidate_mocs") or [])
        if moc.get("path")
    ]
    return {
        "id": sid,
        "stem": section["stem"],
        # ADR-1: the item's identity, carried verbatim so the wire's consumers
        # (build_from_wire's member binding, instructions-diff's coverage audit)
        # can tell two same-named notes in different subfolders apart. `stem`
        # stays a bare filename and stays display-only (ADR-2). Falls back to
        # `stem` for a section minted before item_key became required.
        "item_key": section.get("item_key") or section["stem"],
        "title": item.get("title") or section["stem"],
        "summary": item.get("summary"),
        "template": item.get("template", ""),
        "location": item.get("location", ""),
        "tags": list(item.get("tags") or []),
        "audio_peer": item.get("audio_peer"),
        "attachments": list(item.get("attachments") or []),
        "decision": decision,
        "keep_source": False,
        "delete_source": False,
        "force_atomic": bool(item.get("force_atomic")),
        "suppressed": bool(item.get("suppressed")),
        "worthiness": worthiness,
        "candidate_mocs": candidate_mocs,
    }


def _wire_attachment_conflict(entry: dict) -> dict:
    """Project one `detect_attachment_conflicts` record (suggestions-reducer.py:582)
    to a wire `attachment_conflicts[]` entry (spec 038 T2.2).

    `remedy` is not a field of the structured record — it is derived here the
    same way `render_attachment_conflicts_block` derives the markdown's
    pre-tick (suggestions-reducer.py:1512-1524): `rename` when a free name was
    found, otherwise `keep_in_inbox`. `owner_source_items` is read but not
    projected — SDD/ADR-3: the consumer derives the owning notes by scanning
    `suggestions[].attachments` for this `source` path, so carrying them here
    would duplicate data the wire already carries elsewhere.
    """
    return {
        "source": entry["source"],
        "destination": entry["destination"],
        # Subscripted, not `.get()`: `detect_attachment_conflicts` builds every
        # record in one literal that always sets all six keys, and for these
        # three a `None` VALUE is meaningful — "could not compare" for
        # same_file, "no free name found" for proposed_name, "the configured
        # asset folder" for proposed_dir. `.get()` would make a dropped key
        # indistinguishable from any of them, so a producer regression would
        # project a plausible null instead of raising.
        "same_file": entry["same_file"],
        "remedy": "rename" if entry["proposed_name"] is not None else "keep_in_inbox",
        "proposed_name": entry["proposed_name"],
        "proposed_dir": entry["proposed_dir"],
    }


_DAILY_BUCKETS = ("trackers", "log_entries", "log_links")

# One METADATA-ONLY field per bucket — used only to help a human LOCATE the
# offending entry in the error below (never to match against; that is what
# the old, retired recovery did, and the reason it had to decline ambiguous
# cases). Deliberately NOT suggestion-parser.py's _DAILY_DISCRIMINATOR,
# which maps log_entries -> "content": that field is the note's own text,
# and the MiYo Constitution (L2, Privacy & Security) requires operation
# traces — an exception message is one — to carry metadata only (paths,
# operations, timestamps, decisions), never note content. "field" (a
# tracker name) and "target_stem" (a note stem) are both metadata;
# log_entries uses its `source_stem` instead of `content` for the same
# reason. The index in the raised message already narrows the entry within
# its bucket/day; this is a supplementary hint, not required to be unique.
_DAILY_LOCATOR_FIELD = {
    "trackers": "field",
    "log_entries": "source_stem",
    "log_links": "target_stem",
}


def _join_daily_source_item_keys(daily_updates: list[dict], structured: list[dict]) -> None:
    """Attach `source_item_key` to each parsed daily entry, by construction (F9).

    `daily_updates` is parsed from our OWN freshly-rendered markdown (parity —
    see `_parser_mod`), which never carries `source_item_key`: the rendered
    text names only a display stem/link. `structured` — `d["daily_notes_updates"]`,
    the block the markdown was rendered FROM — already carries it per entry
    (reducer, since 2026-09-06): the item's own item_key, not a guess from
    matching content.

    Joined POSITIONALLY, not by matching a discriminating field (tracker name /
    log content / link target) — the old recovery's approach, and the reason it
    had to decline ambiguous matches. `render_daily_notes_updates_block` renders
    every entry of every bucket, for every day, in list order, dropping none;
    `parse_daily_updates` recovers the same entries in the same order from that
    text. So two entries sharing identical content in the same bucket on the
    same day — the exact case the discriminator match refused to resolve —
    still join correctly here, because position, not content, is compared.

    Mutates `daily_updates` in place. Raises `ValueError` — naming the day,
    the bucket, and a METADATA-ONLY locator for the entry (see
    `_DAILY_LOCATOR_FIELD`; never the log_entries note text) — the moment a
    parsed entry cannot be given a non-empty `source_item_key`: a day or
    bucket absent from `structured` entirely, a bucket shorter than the
    parsed one, or a matched entry whose own `source_item_key` is falsy.
    F9 made the field required; a `suggestions-doc.json` from a reducer older
    than 2026-09-06 (before `source_item_key` was added to
    `daily_notes_updates`) is the expected cause, and the fix is to re-run
    the reducer against the current source items — never to fabricate a
    placeholder for `source_item_key` itself, fall back to `source_stem` AS
    that value, or silently drop the entry here, each of which would produce
    a document that lies about its own provenance, the exact thing
    `source_item_key` exists to prevent.
    """
    by_stem = {
        day.get("daily_note_stem"): day
        for day in (structured or [])
        if day.get("daily_note_stem")
    }
    for day in daily_updates:
        date = day.get("date")
        source_day = by_stem.get(date) or {}
        for bucket in _DAILY_BUCKETS:
            source_entries = source_day.get(bucket) or []
            entries = day.get(bucket) or []
            locator_field = _DAILY_LOCATOR_FIELD[bucket]
            for i, entry in enumerate(entries):
                source_entry = source_entries[i] if i < len(source_entries) else None
                key = source_entry.get("source_item_key") if source_entry else None
                if not key:
                    raise ValueError(
                        f"suggestions-render: cannot populate source_item_key for "
                        f"daily_updates[date={date!r}].{bucket}[{i}] "
                        f"({locator_field}={entry.get(locator_field)!r}). "
                        "The structured daily_notes_updates block this markdown was "
                        "rendered from carries no identity for this entry — most "
                        "likely because this suggestions-doc.json was produced by a "
                        "reducer older than 2026-09-06, before source_item_key was "
                        "added to daily_notes_updates. Re-run suggestions-reducer.py "
                        "against the current source items; do not hand-edit this "
                        "document to add the field."
                    )
                entry["source_item_key"] = key


def build_wire_payload(d: dict) -> dict:
    """Project suggestions-doc.json to the full-mirror suggestions-wire + emit_digest.

    ADR-026: the wire is a complete, structured serialization of the review
    surface. When Hashi edits it, Pass-2 rebuilds its entire output from the wire
    alone (build_from_wire) — never re-reading the markdown — so every editable
    decision the markdown offers is carried here.
    """
    moc_suffix = (d.get("conventions") or {}).get("moc_suffix", "")

    suggestions = [
        _wire_note(s, a)
        for s in d.get("sections", [])
        for a in s.get("actions", [])
        if a.get("kind") == "create_atomic_note"
    ]

    # proposed_mocs.items are keyed in the reducer's per-SOURCE section_id space
    # (atomic_key = section_id, or section_id#idx for F-41 multi-atomic sources),
    # but each wire suggestion is keyed by its flat per-ATOMIC suggestion_id. The
    # two spaces diverge whenever a daily-only source sits between atomics (its
    # source index is consumed but it emits no atomic), so copying items verbatim
    # made member_ids point at the wrong suggestion. Map atomic_key → the flat id
    # (mirroring the reducer's `_atomic_id` keying) and remap below so member_ids
    # reference the wire's own suggestions.
    atomic_key_to_sid: dict[str, str] = {}
    for s in d.get("sections", []):
        atom_idx = 0
        for a in s.get("actions", []):
            if a.get("kind") != "create_atomic_note":
                continue
            key = s["id"] if atom_idx == 0 else f"{s['id']}#{atom_idx}"
            atomic_key_to_sid[key] = a.get("suggestion_id") or s["id"]
            atom_idx += 1

    proposed_mocs: list[dict] = []
    for i, pm in enumerate(d.get("proposed_mocs") or [], start=1):
        topic = pm.get("topic", "")
        proposed_mocs.append(
            {
                "id": f"M{i:02d}",
                "topic": topic,
                "name": pm.get("name") or ensure_suffix(topic, moc_suffix),
                "parent": pm.get("parent", ""),
                "member_ids": [
                    atomic_key_to_sid.get(it, it) for it in (pm.get("items") or [])
                ],
                "tags": list(pm.get("tags") or []),
                "reason": pm.get("reason", ""),
                # Mirror the markdown default (Approve un-ticked ⇒ not created;
                # un-approving IS skipping). Hashi flips this to "approve" to create.
                "decision": "skip",
            }
        )

    # Daily + tag-handler: mirror the exact parse-output by parsing our own
    # rendered markdown, so build_from_wire reproduces them verbatim (parity).
    pm = _parser_mod()
    daily_updates = pm.parse_daily_updates(d.get("rendered_daily_updates_md") or "", offered=pm.linked_notes(d))
    # F9: source_item_key travels by construction, from the structured block
    # the markdown was rendered from — see _join_daily_source_item_keys.
    _join_daily_source_item_keys(daily_updates, d.get("daily_notes_updates") or [])
    # Tag-handler: decisions (approved/keep_source) come from parsing our own
    # rendered markdown; descriptive context (Hashi flag 3) is joined from the
    # doc's tag_handler_updates by the stable group_id so the editor card can
    # show what's being approved, not a bare id. Two notes can give one id: the
    # blocks stand in the order of the groups, so each takes the next one.
    gid_fn = _group_id_fn()
    doc_groups: dict[str, list[dict]] = {}
    for g in d.get("tag_handler_updates") or []:
        doc_groups.setdefault(gid_fn(g), []).append(g)
    tag_handler_groups = []
    for gid, approved, keep_source in pm._walk_tag_handler_decisions(
        d.get("rendered_tag_handler_updates_md") or ""
    ):
        same = doc_groups.get(gid) or [{}]
        g = same.pop(0) if len(same) > 1 else same[0]
        tag_handler_groups.append({
            "group_id": gid,
            "approved": approved,
            "keep_source": keep_source,
            "handler": g.get("handler", ""),
            "target_path": g.get("target_path"),
            "marker": g.get("marker", ""),
            "source_paths": list(g.get("source_paths") or []),
            "preview": g.get("composed_block", ""),
        })

    # T2.1 made the wire field required; the reducer's doc omits the key on a
    # conflict-free run (suggestions-reducer.py:2884, `if attachment_conflicts:`)
    # so that run renders byte-identically to a pre-037 run. `d.get(...)` alone
    # would project that absence as `None`, which fails the wire's own schema —
    # the `or []` below is load-bearing, not defensive style [ref: plan T2.2].
    attachment_conflicts = [
        _wire_attachment_conflict(entry)
        for entry in (d.get("attachment_conflicts") or [])
    ]

    payload = {
        "schema_version": wire_schema_version("suggestions-wire.schema.json"),
        "generated": d["generated"],
        "run_id": d["run_id"],
        "profile": d["profile"],
        "source_items": d["source_items"],
        "suggestions": suggestions,
        "proposed_mocs": proposed_mocs,
        "daily_updates": daily_updates,
        "tag_handler_groups": tag_handler_groups,
        "attachment_conflicts": attachment_conflicts,
    }
    payload["emit_digest"] = compute_payload_digest(payload)
    return payload


def main() -> int:
    p = argparse.ArgumentParser(
        description="Render suggestions-doc.json to final markdown."
    )
    p.add_argument("--input", required=True, help="Path to suggestions-doc.json")
    p.add_argument("--output", required=True, help="Output markdown file path")
    p.add_argument(
        "--json-output",
        help="Optional path for the structured suggestions-wire JSON (ADR-026).",
    )
    args = p.parse_args()

    with open(args.input, encoding="utf-8") as f:
        d = json.load(f)

    parts: list[str] = []
    parts.extend(render_frontmatter(d))
    parts.extend(render_header(d))
    parts.extend(render_summary(d))
    parts.extend(render_daily_updates(d))
    parts.extend(render_tag_handler_updates(d))
    parts.extend(render_attachment_conflicts(d))
    parts.extend(render_suggestions(d))
    parts.extend(render_proposed_mocs(d))
    parts.extend(render_needs_attention(d))

    content = "\n".join(parts)

    with open(args.output, "w", encoding="utf-8") as f:
        f.write(content)

    if args.json_output:
        wire = build_wire_payload(d)
        with open(args.json_output, "w", encoding="utf-8") as f:
            json.dump(wire, f, ensure_ascii=False, indent=2)

    section_count = len(d.get("sections", []))
    daily_count = len(d.get("daily_notes_updates") or [])
    th_count = len(d.get("tag_handler_updates") or [])
    moc_count = len(d.get("proposed_mocs") or [])
    print(
        f"suggestions-render: sections={section_count} daily={daily_count} "
        f"tag_handler={th_count} mocs={moc_count} out={args.output}",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
