# new_section_place.py — where Hashi writes a new section into a MOC.
# version: 0.3.0
"""Finds a place for a new heading that leaves every entry under its own (spec 052 ADR-4).

A heading takes everything below it, up to the next one of its level. An entry can go right below a heading or a
callout; a new section there would take over the entries that follow. So a section has places of its own: before the
footer callout, at the end of the note, or before a heading.

Reads the note as Hashi does (``hashi_anchor``), because Hashi finds the place again when it writes, and comments as
Obsidian does, because nobody sees a section inside one. Pure: no Kado, no clock, no file I/O.

Design notes: docs/tomo/scripts/lib/new_section_place.md
"""
from __future__ import annotations

import re
from collections.abc import Collection, Iterable

from lib import hashi_anchor

_CALLOUT_RE = re.compile(r"^>\s*\[!([^\[\]]+)\]\s*(.*\S)?\s*$")   # its first line: type and title
_BREAK_RE = re.compile(r"^\s*(?:([-*_])(?:\s*\1){2,}\s*)?$")     # blank or a rule
# A comment or a formula. In Obsidian it goes on below its line only when its mark begins the line and no further `%` or
# `$` follows there; when it is never closed, to the end of the note.
_HIDDEN_RE = re.compile(r"^ {0,3}(?:%%[^%\n]*(?:%%|$.*?(?:%%|\Z))"
                        r"|\$\$[^$\n]*(?:\$\$|$.*?(?:^[^$\n]*\$\$ *$|\Z))"
                        r"|<!--.*?(?:-->|\Z))", re.M | re.S)
# A last line that is no anchor: a rule, a table's second row or an empty item says too little, a template token is another
# text once the MOC is there, and HTML takes in the heading below it.
_NO_ANCHOR_RE = re.compile(r"^[\s|:*_+-]*$|\{\{|<%|^ {0,3}<")


def placement_for(anchor_type: str | None, placement: str) -> str:
    """The placement of a new section at such an anchor: never `inside`, and never `after` a heading."""
    if anchor_type == "heading":
        return "before"
    if placement == "inside":
        return "after" if anchor_type == "line" else "before"
    return placement


def _name(line: str) -> tuple | None:
    """Type and title of the callout ``line`` begins, as Hashi compares them."""
    found = _CALLOUT_RE.match(line.lower())
    return found and found.groups()


def _hidden(text: str) -> set[int]:
    """The lines of ``text`` that hold a comment or a formula."""
    return {line for found in _HIDDEN_RE.finditer(text)
            for line in range(text.count("\n", 0, found.start()), text.count("\n", 0, found.end()) + 1)}


def section_place(content: str, footers: Collection[str], entries: Iterable[tuple[str, str]] = ()) -> dict | None:
    """The anchor and placement for a new section in the note ``content``, None when no place is safe.

    ``footers`` names the callout types that end a MOC's content. ``entries`` are the callouts and lines the same set
    writes entries without a section to, each with its placement. None of them may come to stand in the section.
    """
    lines = hashi_anchor.hashi_lines(content)
    # In code a mark is text, and no callout begins.
    body = ["" if mask else line for line, mask in zip(lines, hashi_anchor.non_body_mask(lines))]
    hidden = _hidden("\n".join(body))
    headings = hashi_anchor.headings(content)

    callouts = {i: name for i, line in enumerate(body) if (name := _name(line))}
    # Hashi takes the first callout of a type and title.
    first_callout = {name: i for i, name in reversed(callouts.items())}
    quoted = [line.startswith(">") for line in lines] + [False]           # quoted[-1]: nothing is above the first line
    # Per line, whether it may stand below the last text: blank, a rule or in a callout.
    closes = [_BREAK_RE.match(line) or i in callouts or quoted[i] and quoted[i - 1] for i, line in enumerate(lines)]
    heads = {h[0] for h in headings}
    last = max((i for i, line in enumerate(lines) if i not in heads and not hashi_anchor.is_blank(line)), default=-1)

    for value, placement in entries:
        # The callout Hashi finds, else the line.
        at = first_callout.get(_name("> " + value), next((i for i, line in enumerate(lines) if value in line), None))
        if at is not None and placement != "inside":
            closes[at] = False                                            # a section above would take the entry in
        if at is not None and placement != "before" and (at == last or all(quoted[at:last + 1])):
            last = -1                                                     # the entry goes to the end of the note

    closing = [i for i, name in callouts.items()
               if i == first_callout[name] and i not in hidden and not quoted[i - 1] and all(closes[i:])]
    for index in closing:
        if callouts[index][0] in footers:
            return {"type": "callout", "value": lines[index][1:].strip(), "placement": "before"}

    if last >= 0 and body[last] and last not in hidden:
        text = lines[last]
        nested = next((h[1] for h in headings if h[0] > last), 1) > 2     # a smaller heading below would go under it
        # Hashi takes the first line that contains the text.
        if not _NO_ANCHOR_RE.search(text) and not nested and sum(text in line for line in lines) == 1:
            return {"type": "line", "value": text, "placement": "after"}

    # Hashi takes the first heading of a name. The note's title is none: nothing goes above it.
    first_heading = {h[2]: h for h in reversed(headings)}
    usable = [h for h in headings if h[2] and first_heading[h[2]] == h and h[0] not in hidden
              and not (h[1] == 1 and h == headings[0])]
    usable = [h for h in usable if h[1] <= 2] or usable
    if usable:
        return {"type": "heading", "value": usable[-1][2], "placement": "before"}
    # Below the last callout there is no text a section could take over.
    return {"type": "callout", "value": lines[closing[-1]][1:].strip(), "placement": "after"} if closing else None
