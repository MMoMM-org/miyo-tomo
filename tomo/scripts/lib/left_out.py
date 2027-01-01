# left_out.py — the record of an action Tomo left out of a set or replaced by another kind.
# version: 0.6.0
"""One shape for "this approved change is not in the set, and here is why" (spec 052).

``instructions-diff`` stops a run when an approved item has no action. A deliberate gap must
therefore be written down where the change was left out, in the set's ``tomo`` block, so that the
check can tell it from an accidental one and the user can be told. The record names the change; it
never holds the line, value or text that would have been written.

A producer appends ``record(...)`` to the run's ``left_out_changes`` list, or ``from_action(...)`` when it
has built the action already. ``instruction-render.py`` does the rest: it takes out what depends on the
change, writes the records to ``tomo.left_out`` and tells the user.

Pure: no Kado, no clock, no file I/O.

Design notes: docs/tomo/scripts/lib/left_out.md
"""
from __future__ import annotations

import re

# Causes that belong to no single producer.
NO_CHANGE = "no-change"                       # the note already is as approved
MERGED = "merged"                             # another action of the set makes this change too
DEPENDENCY_LEFT_OUT = "dependency-left-out"   # the note it needs is not filed or created
PART_LEFT_OUT = "part-left-out"               # the same for some links of a line; the others are in the set
DAILY_NOTE_MISSING = "daily-note-missing"     # there is no note for its day; the guard that saw it tells the user
FORCE_ATOMIC = "force_atomic_note"            # a kind of record only: the tick for a note of its own, no action
_NOT_TOLD = frozenset({NO_CHANGE, MERGED, DAILY_NOTE_MISSING})

# Per kind that can be left out: the field with the note it changes, and the field with what it changes there.
_CHANGES = {
    "link_to_moc": ("target_moc_path", "source_note_title"),
    "add_relationship": ("target_moc_path", "marker"),
    "remove_up_link": ("path", "link"),
    "resolve_dead_link": ("path", "target"),
    "edit_frontmatter": ("path", "property"),
    "insert_under_marker": ("target_path", None),
    "update_tracker": ("daily_note_path", "field"),
}

KINDS = frozenset(_CHANGES)

_CAUSE_RE = re.compile(r"[a-z0-9]+(?:[-_][a-z0-9]+)*")


def record(
    kind: str, note: str, field: str | None, cause: str,
    action_id: str | None, replaced_by: str | None = None, merged_into: str | None = None,
    source: str | None = None,
) -> dict:
    """Return the record of one action of ``kind`` on ``note`` that is not in the set.

    ``field`` is the marker, tracker or property name, None where the kind has none. ``cause`` is a
    fixed token such as ``child-missing``; free text raises ValueError, because it could carry note
    text. ``replaced_by`` is the kind of the action that took its place; the key is absent without one.
    ``merged_into`` is the id of the action that makes a ``MERGED`` change, and required for that cause only:
    what depends on the merged action is moved to it (``render_dependents``), so a producer changes no
    ``depends_on`` itself. ``source`` is the name of the inbox note the change came from, for changes that note and
    field do not tell apart; the key is absent without one.
    """
    if not isinstance(cause, str) or not _CAUSE_RE.fullmatch(cause):
        raise ValueError(f"left_out.record: cause for {kind} is not a token (a-z, 0-9, '-', '_')")
    if (cause == MERGED) != bool(merged_into):
        raise ValueError(f"left_out.record: merged_into for {kind} belongs to the cause '{MERGED}' and only to it")
    entry = {"id": action_id, "kind": kind, "note": note, "field": field, "cause": cause}
    if replaced_by is not None:
        entry["replaced_by"] = replaced_by
    if merged_into is not None:
        entry["merged_into"] = merged_into
    if source:
        entry["source"] = source
    return entry


def change_of(action: dict) -> tuple[str, str | None]:
    """The ``(note, field)`` of an action's record. KeyError for a kind that is never left out."""
    note_field, name_field = _CHANGES[action["action"]]
    note = action.get(note_field) or action.get("target_moc") or ""
    if action["action"] == "insert_under_marker":
        return note, action.get("expected_absent_marker") or (action.get("anchor") or {}).get("value")
    return note, action.get(name_field)


def from_action(
    action: dict, cause: str, replaced_by: str | None = None, merged_into: str | None = None,
    source: str | None = None,
) -> dict:
    """The record of an action that was built and is not going into the set."""
    note, field = change_of(action)
    return record(action["action"], note, field, cause, action.get("id"), replaced_by, merged_into, source)


def concerns_user(entry: dict) -> bool:
    """Whether the user has to be told: False when the note ends up as approved, or when a guard told it."""
    return not entry.get("replaced_by") and entry.get("cause") not in _NOT_TOLD
