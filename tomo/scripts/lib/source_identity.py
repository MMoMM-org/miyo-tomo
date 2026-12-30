# source_identity.py — which inbox note a section or a daily entry of a suggestions document is about.
# version: 0.1.0
"""Tells the sources of an approved suggestions document apart, two notes of one name included (spec 052).

The parser joins sections, daily entries and the Force Atomic document over their source. The document shows a name, and
two inbox notes can share one: what the user ticked for the one was then done for the other, up to filing it and deleting
its source. So a join goes by the path. A name counts only while the documents know one note of it.

Design notes: docs/tomo/scripts/lib/source_identity.md
"""
from __future__ import annotations

from typing import Iterable


class Sources:
    """The sources of the documents one run works from, from everything in them that names one."""

    def __init__(self, items: Iterable[dict], docs: Iterable[dict] = ()):
        self._paths: dict[str, set[str]] = {}
        for path in [*map(_path_of, items), *(key for doc in docs for key in _keys_in(doc))]:
            if path:
                self._paths.setdefault(_name_in(path), set()).add(path)

    def of(self, item: dict) -> str | None:
        """What identifies the source of ``item``; None when it only has a name that several notes share, or none."""
        path, name = _path_of(item), name_of(item)
        if path or not name:
            return path
        known = self._paths.get(name) or {name}
        return next(iter(known)) if len(known) == 1 else None


def name_of(item: dict) -> str:
    """The name the document shows for the source of a section (``source_path``) or a daily entry (``source_stem``)."""
    return _name_in(item.get("source_path") or item.get("source_stem") or "")


def _path_of(item: dict) -> str | None:
    """The path of the source: as the structured document has it, otherwise as its link shows it."""
    key = item.get("item_key") or item.get("source_item_key")
    link = item.get("source_link") or ""
    return key or (f"{link.removesuffix('.md')}.md" if "/" in link else None)


def _name_in(path: str) -> str:
    return path.rsplit("/", 1)[-1].removesuffix(".md")


def _keys_in(doc: dict) -> Iterable[str | None]:
    yield from (section.get("item_key") for section in doc.get("sections") or [])
    for day in doc.get("daily_notes_updates") or []:
        for bucket in ("trackers", "log_entries", "log_links"):
            yield from (entry.get("source_item_key") for entry in day.get(bucket) or [])
