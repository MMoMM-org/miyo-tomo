# version: 0.3.0
"""render_up_preservation.py — Rule 4.x: what a MOC asks of the notes it lists.

Split out of render_actions.py (#216, Constitution L2 file size). Finds each
listed note and hands the wish of the new or extended MOC to MemberLines, which
builds one action per note and marker from the lines as read. Builds only the
stand-ins for notes that cannot be changed at all.
"""
from __future__ import annotations

import sys

from lib.kado_client import KadoError
from lib.render_emit import _next_id
from lib.render_member_lines import MemberLines
from lib.supporting_items import parse_supporting_items as _parse_supporting_items
from lib.vault_paths import _dest_join


def emit_up_preservation_actions(
    child_stem: str,
    new_moc_stem: str,
    override_flag: bool,
    kado_client,
    counter: list[int],
    member_lines: MemberLines,
    place: str | None = None,
) -> list[dict]:
    """For one child, note what a MOC asks of its relationship lines (Rule 4.x).

    ``override_flag`` is the group-level up::-handling override toggle from the
    proposal doc. ``place`` is the destination of a MOC this set creates.

    Rules:
      4.1        — no parent yet → up:: <newMOC>
      4.2        — unchecked Override + existing parents → up:: <newMOC>,
                   the old ones move to related::
      4.4 / 4.5  — checked Override → related:: <newMOC>, up:: not touched
      4.3        — retired: an existing up:: whose target is not a MOC or
                   does not exist follows 4.2 / 4.5 like a valid one

    Returns stand-ins that ``member_lines.settle`` replaces with the built
    actions; none when the first link of up:: is the new MOC already.
    Child missing or not a note: one action with applied=False and an ``error``
    for filter_unappliable_relationships; does NOT raise.
    """
    try:
        child_path = kado_client.resolve_stem_to_path(child_stem)
    except KadoError:
        child_path = None

    parent_marker = member_lines.parent_marker
    if child_path is not None and child_path.endswith(".md"):
        return member_lines.ask(child_path, new_moc_stem, override_flag, counter, place)
    if child_path is not None:
        print(
            f"  [warn] {child_stem!r} resolved to non-markdown: {child_path} — skipping",
            file=sys.stderr,
        )
    return [{
        "id": _next_id(counter),
        "action": "add_relationship",
        "target_moc_path": child_path or child_stem,
        "marker": parent_marker,
        "line": f"{parent_marker} [[{new_moc_stem}]]",
        "applied": False,
        "error": "non-markdown-asset" if child_path else "child-missing",
    }]


def _build_up_preservation_actions(
    manifest: list[dict],
    kado_client,
    counter: list[int],
    member_lines: MemberLines,
) -> list[dict]:
    """Ask for the relationship lines of the children of new MOCs.

    Iterates create_moc manifest items that originate from a ConfirmedMOCProposal.
    The conservative gate: the item must carry BOTH ``supporting_items`` (the
    accepted-children stems, comma-joined) AND ``override_preserve_existing_up``
    (presence flag — value may be True or False).  Items that lack either field
    were produced by the regular inbox flow and are skipped.

    Called by ``build_actions`` after create_moc but before link_to_moc so
    the up:: actions on the children are present in the ordered output.
    """
    if kado_client is None:
        return []
    out: list[dict] = []
    for m in manifest:
        if m.get("action") != "create_moc":
            continue
        if not m.get("supporting_items"):
            continue
        if "override_preserve_existing_up" not in m:
            # Inbox-flow create_moc items lack this field → skip preservation.
            continue
        new_moc_stem = m.get("title", "")
        override_flag = bool(m.get("override_preserve_existing_up", False))
        for child_stem in _parse_supporting_items(m.get("supporting_items")):
            out.extend(emit_up_preservation_actions(
                child_stem, new_moc_stem, override_flag, kado_client, counter, member_lines,
                place=_dest_join(m.get("destination", ""), new_moc_stem),
            ))
    return out
