# suggestions_doc_source.py — the structured document a rendered suggestions document was made from.
# version: 0.2.0
"""Finds what tells an approved suggestions document's notes apart (spec 052).

The rendered text names a note by its display name. Which note that is stands in ``suggestions-doc.json``, and every
Pass 1 run replaces that file: when an older document is approved, it is the file of another run, and its numbers and
names belong to other notes. So it only counts with the run id of the document. Otherwise the wire beside the document
in the vault does, which holds the same paths, and otherwise nothing.

Design notes: docs/tomo/scripts/lib/suggestions_doc_source.md
"""
from __future__ import annotations

from lib import source_run_ids
from lib.proposed_moc_block import _load_json_doc
from lib.wire_version import wire_schema_version


def structured_doc(text: str, doc_path: str, wire_path: str | None) -> dict:
    """What ``text`` was rendered from, in the shape of suggestions-doc.json; ``{}`` when neither file is of its run.

    A text without a run id cannot be compared and takes the document as it is. Without that id no source has a
    baseline either, so nothing is deleted on the strength of it.
    """
    runs = source_run_ids.from_markdown(text)
    doc = _load_json_doc(doc_path)
    if doc and (not runs or not doc.get("run_id") or doc["run_id"] in runs):
        return doc
    wire = _load_json_doc(wire_path) if wire_path else {}
    known = wire.get("schema_version") == wire_schema_version("suggestions-wire.schema.json")
    return _from_wire(wire) if known and wire.get("run_id") in runs else {}


def _from_wire(wire: dict) -> dict:
    """The wire in the shape of the document. Both numbers of a suggestion are the one the user sees."""
    return {
        "run_id": wire["run_id"],
        "sections": [{
            "id": one.get("id"), "stem": one.get("stem"), "item_key": one.get("item_key"),
            "actions": [{"kind": "create_atomic_note", "suggestion_id": one.get("id"),
                         "candidate_mocs": one.get("candidate_mocs") or [], "item": {"title": one.get("title")}}],
        } for one in wire.get("suggestions") or []],
        "proposed_mocs": [{"topic": moc.get("topic"), "items": moc.get("member_ids") or []}
                          for moc in wire.get("proposed_mocs") or []],
        "daily_notes_updates": [{**day, "daily_note_stem": day.get("date")} for day in wire.get("daily_updates") or []],
        "attachment_conflicts": wire.get("attachment_conflicts") or [],
    }
