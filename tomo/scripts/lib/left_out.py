# left_out.py — the record of an action Tomo left out of a set or replaced by another kind.
# version: 0.1.0
"""One shape for "this approved change is not in the set, and here is why" (spec 052).

``instructions-diff`` stops a run when an approved item has no action. A deliberate gap must
therefore be written down where the change was left out, in the set's ``tomo`` block, so that the
check can tell it from an accidental one and the user can be told. The record names the change; it
never holds the line, value or text that would have been written.

Pure: no Kado, no clock, no file I/O.

Design notes: docs/tomo/scripts/lib/left_out.md
"""
from __future__ import annotations

import re

_CAUSE_RE = re.compile(r"[a-z0-9]+(?:[-_][a-z0-9]+)*")


def record(
    kind: str, note: str, field: str | None, cause: str,
    action_id: str | None, replaced_by: str | None = None,
) -> dict:
    """Return the record of one action of ``kind`` on ``note`` that is not in the set.

    ``field`` is the marker, tracker or property name, None where the kind has none. ``cause`` is a
    fixed token such as ``child-missing``; free text raises ValueError, because it could carry note
    text. ``replaced_by`` is the kind of the action that took its place; the key is absent without one.
    """
    if not isinstance(cause, str) or not _CAUSE_RE.fullmatch(cause):
        raise ValueError(f"left_out.record: cause for {kind} is not a token (a-z, 0-9, '-', '_')")
    entry = {"id": action_id, "kind": kind, "note": note, "field": field, "cause": cause}
    if replaced_by is not None:
        entry["replaced_by"] = replaced_by
    return entry
