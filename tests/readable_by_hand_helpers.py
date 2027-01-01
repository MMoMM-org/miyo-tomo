#!/usr/bin/env python3
# version: 0.1.0
"""readable_by_hand_helpers.py — what spec 052 T4.5 added to every readable file, for tests with an older recording.

The recordings of specs 034, 039 and 047 stay as they were made. A test takes the added lines out of today's file, each
of them exactly as often as it is meant to stand there, and compares the rest byte for byte.
"""
from __future__ import annotations

import re

BY_HAND = ("**By hand:** take the steps from the top to the bottom, and tick the box of each one that is done. A change that is there "
           "already is done too. If its place is missing or taken, or the step says to change nothing or to keep the note, leave it "
           "undone and its box empty.")
_CONDITION_RE = re.compile(r"^- \*\*Only if (.*) done\.\*\* Otherwise (.*)\.\n", re.M)


def without_by_hand(text: str, conditions: tuple[tuple[str, str], ...] = ()) -> str:
    """``text`` without the general rule at its top and without ``conditions``, in this order: the steps an entry needs
    ("step I01 is") and what the user does otherwise ("keep it"). A condition stands right below the box of its entry."""
    rule = f"# Instructions\n\n{BY_HAND}\n"
    assert text.count(BY_HAND) == text.count(rule) == 1
    assert tuple(_CONDITION_RE.findall(text)) == conditions
    assert len(re.findall(r"^- \[ \] Applied\n- \*\*Only if ", text, re.M)) == len(conditions)
    return _CONDITION_RE.sub("", text.replace(rule, "# Instructions\n"))
