# action_dependencies.py — which action of a set needs a note the same set moves or creates.
# version: 0.1.0
"""Set and follow ``depends_on`` across an instruction set (spec 052 ADR-4).

When Hashi cannot move a note or create a MOC, nothing may link to that note and nothing may be
written into whatever occupies its place. Hashi only knows this when the set says so. ``annotate``
names the move or creation each action needs; ``withdraw`` applies the same relation on Tomo's side
when an action is left out before the set is delivered. Call ``annotate`` on the complete list,
before any pass that leaves actions out: afterwards the move that was needed is no longer there to
be named.

Pure: no Kado, no clock, no file I/O. Both functions change the list or its actions in place.

Design notes: docs/tomo/scripts/lib/action_dependencies.md
"""
from __future__ import annotations

import re
from collections.abc import Iterator

from lib.render_helpers import _moc_stem
from lib.vault_paths import path_key

# Hashi runs every provider kind before every dependent kind; tests/test_052_action_dependencies.py
# pins that order. A kind added here must keep it, or its dependency can never be met.
PROVIDER_KINDS = ("create_moc", "move_note")

# Per dependent kind: the field with the path it writes into, the field with the text it writes, and
# the field with what stood there before. Links that were there before need nothing.
_FIELDS = {
    "link_to_moc": ("target_moc_path", "line_to_add", None),
    "add_relationship": ("target_moc_path", "line", "expected_line"),
    "insert_under_marker": ("target_path", "content", None),
    "edit_frontmatter": ("path", "value", "expected"),
}
DEPENDENT_KINDS = tuple(_FIELDS)

_WIKILINK_RE = re.compile(r"\[\[([^\[\]\n]+)\]\]")


def _key(name: str | None) -> str:
    """A path, title or link target as Obsidian compares it, without ``.md``."""
    return path_key((name or "").strip()).removesuffix(".md")


def _strings(value: object) -> Iterator[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, list):
        for entry in value:
            yield from _strings(entry)
    elif isinstance(value, dict):
        for entry in value.values():
            yield from _strings(entry)


def _link_targets(value: object) -> list[str]:
    """The wikilink targets in ``value``, alias removed (``\\|`` is the pipe inside a table)."""
    return [
        link.split("|", 1)[0].rstrip("\\")
        for text in _strings(value)
        for link in _WIKILINK_RE.findall(text)
    ]


def _written_to(path: str, providers: list[dict]) -> list[dict]:
    """The providers of the note at ``path``, named by its place after or before the move."""
    key = _key(path)
    return [p for p in providers if key in (_key(p.get("destination")), _key(p.get("source")))]


def _linked(target: str, providers: list[dict]) -> list[dict]:
    """The providers of the note a link names: by path, by file name, or by unsanitised title."""
    # The whole target first: a title may hold a `#` that starts no heading.
    for name in (target, target.split("#", 1)[0]):
        key = _key(name)
        if not key:
            continue
        found = [
            p for p in providers
            if f"/{_key(p.get('destination'))}".endswith(f"/{key}") or _key(p.get("title")) == key
        ]
        if found:
            return found
    return []


def _authors_of_entry(found: list[dict], target_moc: str | None) -> list[dict]:
    """Of several notes with one name, those that name ``target_moc`` as parent; all when none does."""
    moc = _key(_moc_stem(target_moc))
    named = [
        p for p in found
        if moc in {_key(_moc_stem(m)) for m in [*(p.get("parent_mocs") or []), p.get("parent_moc")] if m}
    ]
    return named or found


def _needed(action: dict, providers: list[dict]) -> list[dict]:
    path_field, text_field, before_field = _FIELDS[action["action"]]
    path = action.get(path_field)
    if path:
        needed = _written_to(path, providers)
    elif action["action"] == "link_to_moc":
        # Not resolved yet: until then the MOC is known by its title only.
        needed = _linked(action.get("target_moc") or "", providers)
    else:
        needed = []
    before = {_key(t) for t in _link_targets(action.get(before_field))} if before_field else set()
    for target in _link_targets(action.get(text_field)):
        if _key(target) in before:
            continue
        found = _linked(target, providers)
        if len(found) > 1 and action["action"] == "link_to_moc":
            found = _authors_of_entry(found, action.get("target_moc"))
        needed += found
    return needed


def annotate(actions: list[dict]) -> None:
    """Add to ``depends_on`` the moves and new MOCs each action needs; ids already there stay.

    An action that needs none gets no field. ``delete_source`` is never touched: its builder
    declares its own reasons, and an empty list there means "delete unconditionally".
    """
    providers = [a for a in actions if a.get("action") in PROVIDER_KINDS and a.get("id")]
    for action in actions:
        if action.get("action") not in _FIELDS:
            continue
        ids = list(action.get("depends_on") or [])
        needed = {p["id"] for p in _needed(action, providers)}
        added = [p["id"] for p in providers if p["id"] in needed and p["id"] not in ids]
        if added:
            action["depends_on"] = ids + added


def withdraw(actions: list[dict], dropped_ids: set[str]) -> list[dict]:
    """Remove from ``actions`` everything that depends on a dropped action, however indirectly.

    ``dropped_ids`` names the actions the caller left out. Returns the withdrawn actions, a cause
    before its effect, with ``depends_on`` unchanged so that the caller can name the reason. No
    ``depends_on`` is ever shortened: an emptied one would turn a deletion that needed something
    into an unconditional one.
    """
    gone = set(dropped_ids)
    withdrawn: list[dict] = []
    while True:
        found = [
            a for a in actions
            if a.get("id") not in gone and not gone.isdisjoint(a.get("depends_on") or [])
        ]
        if not found:
            break
        withdrawn += found
        gone.update(a.get("id") for a in found)
    ids = {id(a) for a in withdrawn}
    actions[:] = [a for a in actions if id(a) not in ids]
    return withdrawn
