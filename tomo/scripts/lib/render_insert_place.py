# render_insert_place.py — where a block goes, in the words of the readable file, for each kind of anchor.
# version: 0.1.0
"""Names the place of an ``insert_under_marker`` for a user who works by hand (spec 052 T4.5).

A heading, a callout and the rows of a table are found and written at in different ways. Called a heading, a callout sent
the user to a section that does not exist, and the line ended up outside the callout. The places are those of Hashi's
``insertUnderMarker.ts``. Tomo builds a heading with every placement, a callout with ``inside`` and a block (the first two
rows of a table) with ``after``.

Pure: no Kado, no clock, no file I/O.

Design notes: docs/tomo/scripts/lib/render_insert_place.md
"""
from __future__ import annotations

from lib.render_helpers import code_span

_AT_HEADING = {
    "before": "immediately above the heading line {}",
    # Between the heading line and its body.
    "after": "immediately below the heading line {}, above the section's own body",
    "inside": "as the last lines of the section under {}, above the next heading of the same or higher level",
}
# Per other anchor: what Hashi writes above and what it writes below.
_EDGES = {
    "callout": ("the first line of that callout", "the last line of that callout that begins with `>`"),
    "block": ("these lines", "these lines"),
    "line": ("the first line that contains this text", "the first line that contains this text"),
}


def insert_place(action: dict) -> tuple[str, list[str]]:
    """What the entry's heading calls the anchor, on one line, and the lines that say where the block goes."""
    anchor, placement = action.get("anchor") or {}, action.get("placement") or "inside"
    kind, lines = anchor.get("type") or "heading", (anchor.get("value") or "").split("\n")
    first, *rest = map(code_span, lines)
    named = f"the lines {', '.join([first, *rest[:-1]])} and {rest[-1]}, one right below the other" if rest else first
    if kind in _EDGES:
        above, below = _EDGES[kind]
        where = f"right above {above}" if placement == "before" else f"right below {below}"
        if kind == "callout" and placement == "inside":
            where += ". Put `> ` before each line of the block."
        elif rest and placement == "after" and lines[-1].startswith("|"):
            where += ", as the first row of the table"
    else:
        where = _AT_HEADING.get(placement, _AT_HEADING["inside"]).format(first)
    return first, [f"- **Anchor:** {named} ({kind}, placement: {placement})", f"- **Where:** {where}"]
