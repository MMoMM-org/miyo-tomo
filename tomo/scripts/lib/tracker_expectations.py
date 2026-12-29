# tracker_expectations.py — the value every tracker change of a set replaces, or why the change is left out.
# version: 0.1.0
"""Puts ``expected_value`` on the ``update_tracker`` actions of a Pass 2 run (spec 052, ADR-1 and ADR-5).

The user approved replacing the value the suggestions document showed. That value is what Hashi must still
find, so it is never read again here: an entry the user made since would become the expected one and be
overwritten. Only a document that does not know the value sends Pass 2 to the daily note, and then only a
blank tracker can go on. Whatever cannot be known is left out and named, never guessed.

Kado only through the client handed in; no value in any message or record.

Design notes: docs/tomo/scripts/lib/tracker_expectations.md
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping

from lib import left_out, tracker_values
from lib.relationship_lines import CAUSE_NOTE_UNREADABLE
from lib.review_hashi_text import JS_WS
from lib.tracker_proposals import proposal_text, read_daily_note, tracker_place
from lib.vault_paths import path_key

CAUSE_TWO_VALUES = "tracker-two-values"
CAUSE_HAS_VALUE = "tracker-has-value"
CAUSE_NOT_CONFIGURED = "tracker-not-configured"

_CHECKBOX = "checkbox"
_WIRE_SYNTAXES = ("inline_field", "callout_body", _CHECKBOX)  # no set: a broken configuration can hold a list


def needs_reading(daily_updates: Iterable[dict], tracker_fields: Mapping[str, dict]) -> bool:
    """Whether an accepted tracker's value is in the daily note only, so that Pass 2 needs Kado."""
    return any(
        entry.get("accepted") and not isinstance(entry.get("current_value"), str)
        and tracker_place(tracker_fields, entry)[0] != _CHECKBOX
        for day in daily_updates for entry in day.get("trackers") or []
    )


def settle_trackers(
    actions: list[dict], shown: Mapping[str, object], client, left_out_changes: list[dict],
) -> list[dict]:
    """``actions`` with one change per tracker and daily note, each with the value it replaces.

    ``shown`` holds the document's ``current_value`` per action id. Every change that is not in the result has
    its record in ``left_out_changes``; its id stays what a deletion depends on.
    """
    groups: dict[tuple, list[dict]] = {}
    for action in actions:
        if action["action"] == "update_tracker":
            groups.setdefault((path_key(action["daily_note_path"]), action["field"]), []).append(action)
    notes: dict = {}
    gone: set[str] = set()
    for group in groups.values():
        first, *others = group
        cause = _settle(group, shown, client, notes)
        if cause:
            left_out_changes += [left_out.from_action(a, cause, source=a.get("source_stem")) for a in group]
            gone.update(a["id"] for a in group)
        else:
            left_out_changes += [left_out.from_action(a, left_out.MERGED, merged_into=first["id"]) for a in others]
            gone.update(a["id"] for a in others)
    return [a for a in actions if a["id"] not in gone]


def _settle(group: list[dict], shown: Mapping[str, object], client, notes: dict) -> str | None:
    """Complete the first action of ``group``, or return the cause why none of them can be sent."""
    action = group[0]
    if not _usable(action):
        return CAUSE_NOT_CONFIGURED
    if len({proposal_text(a["value"]).strip(JS_WS) for a in group}) > 1:
        return CAUSE_TWO_VALUES
    if action["syntax"] == _CHECKBOX:
        return None
    known = next((v for v in (shown.get(a["id"]) for a in group) if isinstance(v, str)), None)
    if known is None:
        cause = _why_not_blank(action, client, notes)
        if cause:
            return cause
        known = tracker_values.NO_VALUE
    action["expected_value"] = known
    return None


def _usable(action: dict) -> bool:
    """Whether Hashi can be told where the tracker is. Only a callout is found through its section."""
    if action["syntax"] not in _WIRE_SYNTAXES:
        return False
    if isinstance(action["section"], (str, type(None))):
        return True
    if action["syntax"] == "callout_body":
        return False
    action["section"] = None
    return True


def _why_not_blank(action: dict, client, notes: dict) -> str | None:
    """None when the daily note holds no value for the tracker, or there is no such note."""
    exists, content = read_daily_note(client, action["daily_note_path"], notes)
    if not exists:
        return None
    if content is None:
        return CAUSE_NOTE_UNREADABLE
    found = tracker_values.current_value(content, action["field"], action["syntax"], action["section"])
    return CAUSE_HAS_VALUE if found else None
