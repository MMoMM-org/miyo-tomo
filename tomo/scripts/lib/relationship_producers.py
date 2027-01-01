# relationship_producers.py — what the producers of relationship lines share: configuration, reads and records.
# version: 0.3.0
"""The part of a relationship change that does not depend on who asks for it (spec 052 T3.2).

New MOCs, extended MOCs and ``/garden-audit`` change the same lines. Each collects what was approved for a note,
builds it once with ``relationship_lines.build`` and accounts for every approved change. Which markers count, that a
note is read once per run, what the line names afterwards and which record a change gets are the same for all of them
and stand here.

Reads notes through the Kado client it is given; writes nothing.

Design notes: docs/tomo/scripts/lib/relationship_producers.md
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from lib import left_out
from lib import relationship_lines as rl
from lib.kado_client import KadoError

LINE = "add_relationship"
CAUSE_LINE_MISSING = "line-missing"                 # made as an insert or a property instead
_SEPARATOR = ", "
CAUSE_PARENT_CANNOT_MOVE = "parent-cannot-move"     # the old parent finds no place on the peer line


@dataclass(frozen=True)
class Relationships:
    """The markers of this vault and the entries ``relationship_lines.build`` needs for them."""

    parent_marker: str
    peer_marker: str
    config: dict[str, dict]


def _several(multi: object) -> bool:
    """Whether the line takes several new links. What is no clear yes means one: the others are then reported."""
    if isinstance(multi, str):
        return multi.strip().lower() in ("yes", "true", "on")
    return multi is None or multi is True


def relationships_of(
    block: object, parent_marker: str = "up::", peer_marker: str = "related::",
) -> Relationships:
    """The vault configuration's ``relationships`` block, with the profile's markers where it names no entry.

    What an entry leaves out is filled up, but not its position. A marker that is there and unusable stays as it is:
    ``build`` then answers ``relationship-not-configured``. The change is reported under the profile's marker. If a
    line with one marker is also found for the other, neither is usable: a parent that has to move would be lost.
    """
    entries, markers = {}, []
    for name, default in (("parent", parent_marker), ("peer", peer_marker)):
        entry = block.get(name) if isinstance(block, dict) else None
        entry = entry if isinstance(entry, dict) else {}
        separator = entry.get("separator")
        entries[name] = entry = {
            "marker": default, **entry,
            # No default: where a missing line would go is the user's to say (ADR-7).
            "position": entry.get("position"),
            "multi": _several(entry.get("multi")),
            "separator": separator if isinstance(separator, str) else _SEPARATOR,
        }
        marker = entry.get("marker")
        markers.append(marker if isinstance(marker, str) and marker.strip() else default)
    parent, peer = markers
    shared = rl.find_line(parent, peer) or rl.find_line(peer, parent)
    return Relationships(parent, peer, {} if shared else entries)


class NoteTexts:
    """Reads each note once per run, so that all its lines are built from one state."""

    def __init__(self, kado_client) -> None:
        self._client = kado_client
        self._texts: dict[str, str | None] = {}

    def read(self, path: str) -> str | None:
        """The whole text of the note; None when it could not be read, never an assumed empty one."""
        if path not in self._texts:
            self._texts[path] = self._read(path)
        return self._texts[path]

    def _read(self, path: str) -> str | None:
        if self._client is None:
            return None
        try:
            note = self._client.read_note(path)
        except KadoError:
            return None
        text = note.get("content") if isinstance(note, dict) else None
        return text if isinstance(text, str) else None


def links_after(text: str | None, marker: str, action: dict | None, cause: str | None) -> list[str]:
    """The links the marker's line names once ``action`` is applied; empty when the change is left out."""
    if action is None:
        settled = text is not None and cause in (rl.CAUSE_NO_CHANGE, rl.CAUSE_SINGLE_LINK_ONLY)
        return rl.links_on(text, marker) if settled else []
    if action["action"] == "edit_frontmatter":
        value = action["value"]
        return [v[2:-2] for v in (value if isinstance(value, list) else [value])]
    return rl.links_on(action.get("line") or action["content"], marker)


def account(
    note: str, marker: str, action: dict | None, cause: str | None, asked: Iterable[tuple[str | None, bool]],
) -> list[dict]:
    """The records of the approved changes of one marker line that have no action of their own.

    ``asked`` holds per change its id and whether the line is as approved afterwards. ``action`` answers for the first
    of those; when it is an insert or a property, a record says so. Every further one is merged into it.
    """
    records, answered = [], False
    for ask_id, made in asked:
        if action is None or not made:
            why = rl.CAUSE_NO_CHANGE if made else cause or rl.CAUSE_LINE_UNCLEAR
            # An id that stands in the set cannot be recorded as left out.
            own_id = None if action and ask_id == action["id"] else ask_id
            records.append(left_out.record(LINE, note, marker, why, own_id))
            continue
        kind = action["action"] if action["action"] != LINE else None
        if answered:
            records.append(left_out.record(LINE, note, marker, left_out.MERGED, ask_id, kind, action["id"]))
        elif kind:
            records.append(left_out.record(LINE, note, marker, CAUSE_LINE_MISSING, ask_id, kind))
        answered = True
    return records
