# section_ids.py — the number each suggestion is shown under, as every reader of suggestions-doc.json takes it.
# version: 0.2.0
"""The heading ids of a structured suggestions document (spec 052).

``sections[].id`` counts the sources, ``actions[].suggestion_id`` the suggestions, and only the second is in a heading
(``### S01 — …``). They run apart as soon as a source makes no suggestion or several. The rule which one is shown is
kept here, once, because a reader that takes the other one binds a suggestion to its neighbour.

Design notes: docs/tomo/scripts/lib/section_ids.md
"""
from __future__ import annotations


def by_heading(doc: dict) -> list[tuple[str, dict, list[dict]]]:
    """``(heading id, section, the actions under it)``, in the order of the document.

    A section without any ``suggestion_id`` is from before the flat numbers: there the heading shows ``section.id``,
    unless another heading has that id already.
    """
    shown: list[tuple[str, dict, list[dict]]] = []
    unnumbered: list[tuple[str, dict, list[dict]]] = []
    for section in (doc or {}).get("sections") or []:
        actions = section.get("actions") or []
        numbered = [action for action in actions if action.get("suggestion_id")]
        shown += [(action["suggestion_id"], section, [action]) for action in numbered]
        if not numbered and section.get("id"):
            unnumbered.append((section["id"], section, actions))
    taken = {sid for sid, _section, _actions in shown}
    return shown + [entry for entry in unnumbered if entry[0] not in taken]


def by_cluster_key(doc: dict) -> dict[str, dict]:
    """``{key in proposed_mocs[].items: {id, stem, item_key, title}}``: the suggestion as the document shows it.

    A key counts sources too: ``S02`` is the first suggestion of the second source, ``S02#1`` the one after it. In a
    document without flat numbers the suggestions of one source share a heading, and the key is the id of the block.
    """
    out: dict[str, dict] = {}
    for section in (doc or {}).get("sections") or []:
        sid, stem = section.get("id"), section.get("stem")
        if not sid or not stem:
            continue
        source = {"stem": stem, "item_key": section.get("item_key")}
        out[sid] = {"id": sid, "title": None, **source}
        made = [action for action in section.get("actions") or [] if action.get("kind") == "create_atomic_note"]
        for at, action in enumerate(made):
            key = f"{sid}#{at}" if at else sid
            title = (action.get("item") or {}).get("title")
            out[key] = {"id": action.get("suggestion_id") or key, "title": title, **source}
    return out


def heading_of(next_number: int, actions: list[dict]) -> str | None:
    """The heading id of a source's first suggestion, which gets ``next_number``; None when it makes no suggestion."""
    makes_one = any(action.get("kind") == "create_atomic_note" for action in actions)
    return f"S{next_number:02d}" if makes_one else None
