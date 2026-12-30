# tracker_values.py — a daily note's current tracker value, found where Hashi's update_tracker finds it.
# version: 0.1.3
"""The Hashi mirror tracker proposals read a daily note through (spec 052, ADR-5).

A proposal shows the value it would replace, and the instruction set carries that value as
``expected_value``; Hashi compares it with the value it finds while writing. If Tomo read another
occurrence than Hashi, the user would approve one value and Hashi would compare another. So the
places, their priority and the section rules are Hashi 0.35.0's (``updateTracker.ts``,
``sectionLocator.ts``, ``markdownStructure.ts``), with one trailing ``\\r`` ignored per line.
Lines come from ``hashi_anchor.hashi_lines`` only; never ``str.splitlines``.

No Kado, no clock, no file I/O.

Design notes: docs/tomo/scripts/lib/tracker_values.md
"""
from __future__ import annotations

import re
from typing import Optional, Sequence, Tuple

from lib import review_hashi_text as rht
from lib.hashi_anchor import body_headings, hashi_lines, non_body_mask

TICKED = "true"
NO_VALUE = ""

# ECMAScript's `\s`, `.` and `\w`, spelled out because Python's sets differ.
_S = f"[{re.escape(rht.JS_WS)}]"
_DOT = "[^\n\r\u2028\u2029]"
_WORD = "[A-Za-z0-9_]"

_SECTION_NAME_RE = re.compile(rf"\[!({_WORD}+)\]{_S}*({_DOT}*)")
_CALLOUT_RE = re.compile(rf">{_S}*\[!({_WORD}+)\]{_S}*({_DOT}*)")


def current_value(content: str, field: str, syntax: str, section: Optional[str]) -> Optional[str]:
    """The tracker's trimmed value; ``""`` for a field without one, None for an absent field.

    A checkbox is ``"true"`` when ticked and ``""`` when not. ``section`` counts for
    ``callout_body`` only, where None means the section is named like the field.
    """
    lines = hashi_lines(content)
    if syntax == "inline_field":
        return _inline_value(lines, field)
    if syntax == "callout_body":
        return _callout_value(lines, field, field if section is None else section)
    if syntax == "checkbox":
        return _checkbox_value(lines, field)
    raise ValueError(f"unknown tracker syntax: {syntax}")


def names_a_callout(section: str) -> bool:
    """Whether Hashi looks for this section among the callouts only, because it has a ``[!type]``."""
    return _SECTION_NAME_RE.fullmatch(section) is not None


def _inline_value(lines: Sequence[str], field: str) -> Optional[str]:
    """The first match of the highest class: own line, then bracketed, then parenthesized."""
    name = re.escape(field)
    by_priority = (
        re.compile(rf"^{_S}*(?:[-*]{_S}+)?(?:>{_S}+)?{name}::{_S}*({_DOT}*)\Z"),
        re.compile(rf"\[{name}::{_S}*([^\]]*)\]"),
        re.compile(rf"\({name}::{_S}*([^)]*)\)"),
    )
    for pattern in by_priority:
        for line in lines:
            match = pattern.search(line)
            if match:
                return match.group(1).strip(rht.JS_WS)
    return None


def _callout_value(lines: Sequence[str], field: str, section: str) -> Optional[str]:
    span = _section_span(lines, section)
    if span is None:
        return None
    prefix = f"> {field}::"
    for line in lines[span[0]:span[1]]:
        if line.startswith(prefix):
            return line[len(prefix):].strip(rht.JS_WS)
    return None


def _checkbox_value(lines: Sequence[str], field: str) -> Optional[str]:
    if f"- [x] {field}" in lines:
        return TICKED
    return NO_VALUE if f"- [ ] {field}" in lines else None


def _section_span(lines: Sequence[str], name: str) -> Optional[Tuple[int, int]]:
    """``[start, end)`` of the section, or None: a heading first, then a callout; with a
    ``[!type]`` prefix a callout only."""
    typed = _SECTION_NAME_RE.fullmatch(name)
    if typed:
        return _callout_span(lines, typed.group(1), typed.group(2))
    return _heading_span(lines, name) or _callout_span(lines, None, name)


def _heading_span(lines: Sequence[str], name: str) -> Optional[Tuple[int, int]]:
    found = body_headings(lines)
    for index, (line, level, text) in enumerate(found):
        if text == name:
            end = next((h[0] for h in found[index + 1:] if h[1] <= level), len(lines))
            return line + 1, end
    return None


def _callout_span(lines: Sequence[str], kind: Optional[str], title: str) -> Optional[Tuple[int, int]]:
    """The first callout of that title (and type, if given); it runs through the ``>`` lines below."""
    for index, outside in enumerate(non_body_mask(lines)):
        opener = None if outside else _CALLOUT_RE.fullmatch(lines[index])
        if not opener or not _same(opener.group(2), title):
            continue
        if kind is not None and opener.group(1).lower() != kind.lower():
            continue
        end = index + 1
        while end < len(lines) and lines[end].startswith(">"):
            end += 1
        return index + 1, end
    return None


def _same(left: str, right: str) -> bool:
    return left.strip(rht.JS_WS).lower() == right.strip(rht.JS_WS).lower()
