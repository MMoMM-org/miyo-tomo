# action_dependencies.py — which action of a set needs a note the same set moves or creates.
# version: 0.2.1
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
from collections.abc import Callable, Iterable, Iterator

from lib.relationship_lines import names_one_of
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


def _place_keys(provider: dict) -> set[str]:
    """What an action that writes into the note calls it: its path after or before the move."""
    return {_key(provider.get("destination")), _key(provider.get("source"))}


def _name_keys(provider: dict) -> set[str]:
    """What a link calls the note: its path, any end of it down to the file name, or its raw title."""
    parts = _key(provider.get("destination")).split("/")
    return {"/".join(parts[i:]) for i in range(len(parts))} | {_key(provider.get("title"))}


def _index(providers: list[dict], keys_of: Callable[[dict], set[str]]) -> dict[str, list[dict]]:
    index: dict[str, list[dict]] = {}
    for provider in providers:
        for key in keys_of(provider):
            index.setdefault(key, []).append(provider)
    return index


def _linked(target: str, by_name: dict[str, list[dict]]) -> list[dict]:
    """The providers of the note a link names."""
    # The whole target first: a title may hold a `#` that starts no heading.
    for name in (target, target.split("#", 1)[0]):
        key = _key(name)
        if key and key in by_name:
            return by_name[key]
    return []


def _authors_of_entry(found: list[dict], target_moc: str | None) -> list[dict]:
    """Of several notes with one name, those that name ``target_moc`` as parent; all when none does."""
    moc = _key(_moc_stem(target_moc))
    named = [
        p for p in found
        if moc in {_key(_moc_stem(m)) for m in [*(p.get("parent_mocs") or []), p.get("parent_moc")] if m}
    ]
    return named or found


def _links_before(action: dict) -> list[str]:
    before_field = _FIELDS[action["action"]][2]
    return _link_targets(action.get(before_field)) if before_field else []


def _links_removed(action: dict) -> list[str]:
    """The links that stood at the action's place and do not stand in its new text."""
    after = _link_targets(action.get(_FIELDS[action["action"]][1]))
    return [link for link in _links_before(action) if not names_one_of(link, after)]


def _changes_relationship(action: dict) -> bool:
    """Whether the action writes a relationship line or property, in one of the kinds that can."""
    return action.get("action") in ("add_relationship", "edit_frontmatter") or bool(action.get("expected_absent_marker"))


def _needed(
    action: dict, by_place: dict[str, list[dict]], by_name: dict[str, list[dict]], known: list[str],
) -> list[dict]:
    path_field, text_field, _before_field = _FIELDS[action["action"]]
    path = action.get(path_field)
    needed: list[dict] = []
    if path:
        needed += by_place.get(_key(path), [])
    elif action["action"] == "link_to_moc":
        # Not resolved yet. Only a new MOC is found by its title later; a filed note of that name is another note.
        needed += [p for p in _linked(action.get("target_moc") or "", by_name) if p["action"] == "create_moc"]
    declared = set(action.get("depends_on") or [])
    for target in _link_targets(action.get(text_field)):
        if names_one_of(target, known):
            continue
        found = _linked(target, by_name)
        if len(found) > 1 and action["action"] == "link_to_moc":
            # The builder knows whose entry it is; only without its word the parents have to tell.
            found = [p for p in found if p["id"] in declared] or _authors_of_entry(found, action.get("target_moc"))
        needed += found
    return needed


def annotate(actions: list[dict], occupied: Iterable[str] = ()) -> None:
    """Add to ``depends_on`` the moves and new MOCs each action needs; ids already there stay.

    ``occupied`` are destinations that hold a note already. What writes into that note does not need the move or MOC
    that wants its place; what links to the new note still does.

    An action that needs none gets no field. ``delete_source`` is never touched: its builder
    declares its own reasons, and an empty list there means "delete unconditionally".
    """
    providers = [a for a in actions if a.get("action") in PROVIDER_KINDS and a.get("id")]
    held = {_key(place) for place in occupied}
    by_place = _index([p for p in providers if _key(p.get("destination")) not in held], _place_keys)
    by_name = _index(providers, _name_keys)
    # An old parent that leaves one relationship line for another is no new link there. One that stays excuses nothing.
    removed: dict[str, list[str]] = {}
    for action in actions:
        if action.get("action") in _FIELDS and _changes_relationship(action):
            removed.setdefault(_key(action.get(_FIELDS[action["action"]][0])), []).extend(_links_removed(action))
    for action in actions:
        if action.get("action") not in _FIELDS:
            continue
        ids = list(action.get("depends_on") or [])
        known = _links_before(action)
        if _changes_relationship(action):
            known += removed.get(_key(action.get(_FIELDS[action["action"]][0])), [])
        needed = {p["id"] for p in _needed(action, by_place, by_name, known)}
        added = [p["id"] for p in providers if p["id"] in needed and p["id"] not in ids]
        if added:
            action["depends_on"] = ids + added


def withdraw(actions: list[dict], dropped_ids: set[str]) -> list[dict]:
    """Remove from ``actions`` everything that depends on a dropped action, however indirectly.

    ``dropped_ids`` names the actions the caller left out. Returns the withdrawn actions round by
    round: each depends on a dropped action or on one listed before it, though another of its causes
    may follow it. Their ``depends_on`` is unchanged so that the caller can name the reason. No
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
        gone.update(a["id"] for a in found if a.get("id"))
        # Now, not at the end: an action without an id is not in `gone` and would be found again.
        taken = {id(a) for a in found}
        actions[:] = [a for a in actions if id(a) not in taken]
    return withdrawn
