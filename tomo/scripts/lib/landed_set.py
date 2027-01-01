# landed_set.py — whether an instruction set in the inbox is the one a delivery wrote, whatever Hashi did to it since.
# version: 0.3.0
"""Tells a delivery's own set from another one after Hashi worked on it (spec 052).

A delivery can die between writing its set and recording that. Hashi may apply the set before the delivery is
resumed, and it writes into the file: marks per action, and new values for the expectations it carried along. A
plain comparison would take that set for a foreign one, and the draft could never be finished. ``/note``,
``/amend`` and ``/review`` all ask here, so what Hashi may change is listed once.

Hashi replaces an expectation, it never adds or removes one. A set without the field another one has is therefore a
different set: the older one would be refused as a whole.

No Kado, no clock, no file I/O.

Design notes: docs/tomo/scripts/lib/landed_set.md
"""
from __future__ import annotations

import json
from typing import List, Optional

HASHI_ADDS = frozenset({"applied", "dropped"})
HASHI_REPLACES = frozenset({"expected_line", "expected_value", "expected_block_sha256", "expected_body_sha256",
                            "expected_section_sha256"})


def actions_of(set_json: Optional[dict]) -> Optional[List[dict]]:
    """The set's action list; None when the set is not a readable instruction set."""
    actions = set_json.get("actions") if isinstance(set_json, dict) else None
    if not isinstance(actions, list) or not all(isinstance(a, dict) for a in actions):
        return None
    return actions


def is_applied(action: dict) -> bool:
    return action.get("applied") is True


def is_finished(action: dict) -> bool:
    """Whether Hashi will not touch the action again: applied, or dropped by the user."""
    return is_applied(action) or action.get("dropped") is True


def without_hashi_marks(set_json: Optional[dict]) -> Optional[dict]:
    """``set_json`` without Hashi's marks and without the values it may replace; None for an unreadable set. The
    envelope stays: ``generated`` tells this run's set from an earlier one with the same actions."""
    actions = actions_of(set_json)
    if actions is None:
        return None
    return {**set_json, "actions": [
        {k: None if k in HASHI_REPLACES else v for k, v in a.items() if k not in HASHI_ADDS} for a in actions]}


def same_set(landed: str, built: str) -> Optional[dict]:
    """The set in the text ``landed`` when it is the one in ``built``, Hashi's changes aside; else None."""
    try:
        landed_doc, built_doc = json.loads(landed), json.loads(built)
    except (ValueError, RecursionError):
        return None
    compared = without_hashi_marks(landed_doc)
    return landed_doc if compared is not None and compared == without_hashi_marks(built_doc) else None


def worked_on(landed: str, built: str) -> bool:
    """Whether ``landed`` is the set in ``built`` and the user has applied or dropped an action of it."""
    return any(is_finished(action) for action in actions_of(same_set(landed, built)) or [])


def worked_through(landed: Optional[str], built: str) -> bool:
    """Whether ``landed`` is the set in ``built`` and nothing in it is left to apply: every action is applied or
    dropped. None stands for a path where no set was found."""
    actions = None if landed is None else actions_of(same_set(landed, built))
    return bool(actions) and all(is_finished(action) for action in actions)
