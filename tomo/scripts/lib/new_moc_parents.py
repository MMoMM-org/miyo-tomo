# new_moc_parents.py — the new MOCs a rendered note must not name as its parent.
# version: 0.1.0
"""Finds, before the notes are rendered, the approved MOCs whose place is taken (spec 052 T2.4, ADR-4).

A note is rendered with ``up:: [[<new MOC>]]`` in its text. The destination guard runs on the finished actions, too
late to change that text, and the link would lead to the note that already has the MOC's name. So the same guard is
asked once before, about the same claims.

Pure apart from ``folder_listing``, the run's cached listing.

Design notes: docs/tomo/scripts/lib/new_moc_parents.md
"""
from __future__ import annotations

from lib.render_helpers import _moc_stem
from lib.render_withhold import validate_destinations
from lib.vault_paths import _dest_join, path_key


def mocs_not_created(confirmed: list[dict], folder_listing) -> set[str]:
    """The keys, as ``made_parents`` takes them, of the new MOCs that the destination guard will leave out."""
    claims: list[dict] = []
    mocs: set[str] = set()
    for item in confirmed:
        if not item.get("template") or item.get("action") == "extend_moc":
            continue
        title = item.get("title") or item.get("source_path") or ""
        destination = _dest_join(item.get("destination") or "", title)
        kind = "create_moc" if item.get("action") == "create_moc" else "move_note"
        if kind == "create_moc":
            # The builder makes one MOC of several for one place.
            if path_key(destination) in mocs:
                continue
            mocs.add(path_key(destination))
        claims.append({"id": len(claims), "action": kind, "title": title, "destination": destination})
    if not mocs:
        return set()
    _kept, clashes = validate_destinations(claims, folder_listing)
    return {
        path_key(_moc_stem(dropped["title"]))
        for clash in clashes for dropped in clash["dropped"] if dropped["action"] == "create_moc"
    }


def made_parents(item: dict, not_created: set[str]) -> tuple[str | None, list[str]]:
    """``(parent_moc, parent_mocs)`` of an item without the MOCs that are not created; the next parent moves up."""
    parent, parents = item.get("parent_moc", ""), item.get("parent_mocs", [])
    if not not_created:
        return parent, parents
    parents = [p for p in parents or [] if path_key(_moc_stem(p)) not in not_created]
    if parent and path_key(_moc_stem(parent)) in not_created:
        parent = parents[0] if parents else ""
    return parent, parents
