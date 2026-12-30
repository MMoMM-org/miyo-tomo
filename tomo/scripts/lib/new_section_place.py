# new_section_place.py — where Hashi writes a new section into a MOC.
# version: 0.1.0
"""Finds a place for a new heading that leaves every existing entry under its own (spec 052 ADR-4).

A heading takes everything below it, up to the next one of its level. An entry can go right below a heading; a new
section there would take over that heading's entries. So a section has places of its own: before the footer callout,
at the end of the note, or before a heading.

Reads the note as Hashi does (``hashi_anchor``), because Hashi finds the place again when it writes. Pure: no Kado,
no clock, no file I/O.

Design notes: docs/tomo/scripts/lib/new_section_place.md
"""
from __future__ import annotations

import re
from collections.abc import Collection

from lib import hashi_anchor, moc_structure

_LIST_ITEM_RE = re.compile(r"^\s*(?:[-*+]|\d+[.)])(?:\s|$)")
_NO_TEXT_RE = re.compile(r"^[\s|:*_+-]*$")                      # blank, a rule, a table's second row, an empty item
_COMMENT_RE = re.compile(r"%%|<!--|-->|\$\$")
_TEMPLATE_RE = re.compile(r"\{\{|<%")                           # another text once the MOC is there


def placement_for(anchor_type: str | None, placement: str) -> str:
    """The placement of a new section at such an anchor: never `inside`, and never `after` a heading."""
    if anchor_type == "heading":
        return "before"
    if placement == "inside":
        return "after" if anchor_type == "line" else "before"
    return placement


def _in_comment(lines: list[str], body: list[bool]) -> list[bool]:
    """Per line, whether it holds or stands between the marks of a comment or a formula."""
    mask, opened = [], ""
    for line, is_body in zip(lines, body):
        marks = _COMMENT_RE.findall(line) if is_body else []
        mask.append(bool(opened or marks))
        for mark in marks:
            if not opened:
                opened = {"<!--": "-->", "-->": ""}.get(mark, mark)
            elif mark == opened:
                opened = ""
    return mask


def section_place(content: str, footers: Collection[str]) -> dict | None:
    """The anchor and placement for a new section in the note ``content``, None when no place is safe.

    ``footers`` names the callout types that end a MOC's content.
    """
    lines = hashi_anchor.hashi_lines(content)
    body = [not masked for masked in hashi_anchor.non_body_mask(lines)]
    comment = _in_comment(lines, body)
    headings = hashi_anchor.headings(content)
    breaks = [h[0] for h in headings if h[1] <= 2]

    def rest(index: int) -> range:
        """The lines from ``index`` that a heading written there takes over."""
        return range(index, next((b for b in breaks if b >= index), len(lines)))

    for index, line in enumerate(lines):
        if body[index] and moc_structure.footer_index([line], set(footers)) == 0:
            if not any(body[i] and _LIST_ITEM_RE.match(lines[i]) for i in rest(index)):
                return {"type": "callout", "value": moc_structure.strip_gt_prefix(line.rstrip()), "placement": "before"}

    heads = {h[0] for h in headings}
    last = max((i for i, line in enumerate(lines) if i not in heads and not hashi_anchor.is_blank(line)), default=None)
    if last is not None and body[last] and not comment[last]:
        text = lines[last]
        firm = not _NO_TEXT_RE.match(text) and not _TEMPLATE_RE.search(text)
        # Hashi takes the first line that contains the text.
        if firm and sum(text in line for line in lines) == 1 and not any(i in heads for i in rest(last + 1)):
            return {"type": "line", "value": text, "placement": "after"}

    # Hashi takes the first heading of a name. The note's title is none: nothing goes above it.
    first = {h[2]: h for h in reversed(headings)}
    usable = [h for h in headings if h[2] and first[h[2]] == h and not comment[h[0]]
              and not (h[1] == 1 and h == headings[0])]
    usable = [h for h in usable if h[1] <= 2] or usable
    return {"type": "heading", "value": usable[-1][2], "placement": "before"} if usable else None
