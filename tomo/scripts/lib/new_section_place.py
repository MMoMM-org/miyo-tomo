# new_section_place.py — where Hashi could write a new section into a MOC.
# version: 0.5.1
"""Names the places for a new heading that leave every entry under its own (spec 052 ADR-4).

A heading takes everything below it, up to the next one of its level. An entry can go right below a heading or a
callout; a new section there would take over the entries that follow. So a section has places of its own: before the
footer callout, at the end of the note, or before a heading. They are named here in the order of choice, by what the
note is made of. Whether Hashi finds a place, whether Obsidian shows it, and whether it holds with the other entries of
the set is decided in ``moc_entry_place``, on what Hashi makes of the note.

Reads the note's lines, headings and code as Hashi does (``hashi_anchor``), and what is no text as Obsidian does
(``moc_hidden_text``). Pure: no Kado, no clock, no file I/O.

Design notes: docs/tomo/scripts/lib/new_section_place.md
"""
from __future__ import annotations

import re
from collections.abc import Collection, Iterator
from dataclasses import dataclass
from functools import cached_property
from typing import NamedTuple

from lib import hashi_anchor
from lib.moc_hidden_text import hidden
from lib.review_hashi_text import JS_WS

_CALLOUT_RE = re.compile(r"^>\s*\[!([^\[\]]+)\]")                 # the first line of a callout of any type
_BREAK_RE = re.compile(r"^\s*(?:([-*_])(?:\s*\1){2,}\s*)?$")     # blank or a rule
_WORD_RE = re.compile(r"[^\W_]")                                  # without one a line says too little to be found again
_TOKEN_RE = re.compile(r"\{\{|<%")                                # template code, which can become another text


class Place(NamedTuple):
    """An anchor with its placement. ``at`` is the line of the note the anchor begins at."""
    type: str
    value: str
    placement: str | None
    at: int

    def anchor(self) -> dict:
        return {"type": self.type, "value": self.value}


@dataclass(frozen=True)
class Note:
    """A MOC as Hashi and Obsidian read it."""
    lines: list[str]
    headings: list[tuple]                 # (line, level, text), as Hashi parses them
    callouts: dict[int, str]              # per first line of a callout outside code: its type, in small letters
    template: bool                        # the text a MOC will be made from

    @cached_property
    def hidden(self) -> set[int]:
        """What Obsidian does not show as text. Read when it is asked for: a trial of a place may not need it."""
        return hidden(self.lines)

    def is_text(self, index: int) -> bool:
        """Whether the line holds something a heading above it would take over."""
        return not _BREAK_RE.match(self.lines[index])

    def names(self, text: str) -> bool:
        """Whether ``text`` can name a place: in a template its code becomes another text."""
        return not (self.template and _TOKEN_RE.search(text))


def read(content: str, template: bool = False) -> Note:
    lines = hashi_anchor.hashi_lines(content)
    masked = hashi_anchor.non_body_mask(lines)                    # in code no callout begins
    callouts = {i: found.group(1).lower() for i, line in enumerate(lines)
                if not masked[i] and (found := _CALLOUT_RE.match(line))}
    return Note(lines, hashi_anchor.headings(content), callouts, template)


def placement_for(anchor_type: str | None, placement: str) -> str:
    """The placement of a new section at such an anchor: never `inside`, and never `after` a heading."""
    if anchor_type == "heading":
        return "before"
    if placement == "inside":
        return "after" if anchor_type == "line" else "before"
    return placement


def footer_places(note: Note, footers: Collection[str]) -> Iterator[Place]:
    """Before each callout of a footer type."""
    for index, kind in note.callouts.items():
        value = note.lines[index][1:].strip()
        if kind in footers and note.names(value):
            yield Place("callout", value, "before", index)


def last_line(note: Note) -> Place | None:
    """After the last line of the note, when that line says enough to name the place. Hashi takes the first line that
    contains the text; whether that is this one is for ``moc_entry_place.fits`` to say."""
    heads = {h[0] for h in note.headings}
    last = max((i for i, line in enumerate(note.lines) if i not in heads and not hashi_anchor.is_blank(line)), default=-1)
    if last < 0 or last in note.hidden or hashi_anchor.non_body_mask(note.lines)[last]:
        return None
    text = note.lines[last]
    firm = _WORD_RE.search(text) and not _TOKEN_RE.search(text)
    return Place("line", text, "after", last) if firm else None


def last_lines(note: Note) -> Iterator[Place]:
    """After the last lines of the note, as many as Hashi needs to find them there first, then with one and two lines
    more: an entry of the same set can be the same line. Nothing when Hashi takes the end of the note for code: it
    would not find the heading of a section there again."""
    lines = [line.rstrip(JS_WS) for line in note.lines]
    while lines and not lines[-1]:
        lines.pop()
    if hashi_anchor.non_body_mask([*lines, "x"])[-1]:
        return
    text, named = "\n".join(["", *lines, ""]), 0
    for start in reversed(range(len(lines))):
        found = "\n".join(lines[start:])
        unique = text.find(f"\n{found}\n") == text.rfind(f"\n{found}\n")
        # A note without a letter or a digit is named by all its lines.
        if lines[start] and unique and (_WORD_RE.search(found) or not any(lines[:start])) and note.names(found):
            yield Place("block", found, "after", start)
            named += 1
            if named == 3:
                return


def section_places(content: str, footers: Collection[str], template: bool = False) -> Iterator[Place]:
    """The places for a new section in the note ``content``, the best one first.

    ``footers`` names the callout types that end a MOC's content. ``template``: ``content`` is what the MOC will be
    made from.
    """
    note = read(content, template)
    lines, headings = note.lines, note.headings
    large = {h[0] for h in headings if h[1] <= 2}                # a section ends at the next one of these
    quoted = [line.startswith(">") for line in lines] + [False]  # quoted[-1]: nothing is above the first line
    # Per line, whether it may follow a footer: blank, a rule, in a callout, or a heading that ends the section.
    closes = [not note.is_text(i) or i in note.callouts or quoted[i] and quoted[i - 1] or i in large for i in range(len(lines))]
    for place in footer_places(note, footers):
        if not quoted[place.at - 1] and all(closes[place.at:]):
            yield place

    end = last_line(note)
    # A smaller heading below the last line would go under the section.
    if end and next((h[1] for h in headings if h[0] > end.at), 1) <= 2:
        yield end

    # Before a heading that ends a section, the last one first. There a section takes nothing over, whatever the user
    # writes below in the meantime. The note's title is none: nothing goes above it. A smaller heading is none either:
    # it would go under the section with all it holds.
    usable = [h for h in headings if h[1] <= 2 and h[2] and note.names(h[2]) and not (h[1] == 1 and h == headings[0])]
    yield from (Place("heading", h[2], "before", h[0]) for h in reversed(usable))
    yield from last_lines(note)
