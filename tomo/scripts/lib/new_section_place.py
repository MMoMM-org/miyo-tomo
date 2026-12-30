# new_section_place.py — where Hashi writes a new section into a MOC.
# version: 0.4.0
"""Finds a place for a new heading that leaves every entry under its own (spec 052 ADR-4).

A heading takes everything below it, up to the next one of its level. An entry can go right below a heading or a
callout; a new section there would take over the entries that follow. So a section has places of its own: before the
footer callout, at the end of the note, or before a heading.

Reads the note as Hashi does (``hashi_anchor``), because Hashi finds the place again when it writes, and what is no text
as Obsidian does, because nobody sees a section there. Pure: no Kado, no clock, no file I/O.

Design notes: docs/tomo/scripts/lib/new_section_place.md
"""
from __future__ import annotations

import re
from collections.abc import Collection, Iterable, Sequence

from lib import hashi_anchor
from lib.review_hashi_text import JS_WS

_CALLOUT_RE = re.compile(r"^>\s*\[!([^\[\]]+)\]\s*(.*\S)?\s*$")   # its first line: type and title
_HASHI_TYPE_RE = re.compile(r"[a-z0-9_]+")                        # the types Hashi finds
_BREAK_RE = re.compile(r"^\s*(?:([-*_])(?:\s*\1){2,}\s*)?$")     # blank or a rule
_WORD_RE = re.compile(r"[^\W_]")                                  # without one a line says too little to be found again
_TOKEN_RE = re.compile(r"\{\{|<%")                                # template code, which can become another text
# What Obsidian does not show as text: properties, code, a comment, a formula, HTML. Its mark begins the line. It goes on
# to its closing mark, HTML to a blank line, and without one to the end of the note. A comment or a formula ends in its
# first line when a further `%` or `$` follows there.
_HIDDEN_RE = re.compile(r"""\A---\s*?$.*?^---\s*?$ | ^\ {0,3}(?:
      (`{3,}(?![^\n]*`)|~{3,}).*?(?:^\ {0,3}\1[`~]*\s*?$|\Z)
    | %%[^%\n]*(?:%%|$.*?(?:%%|\Z))
    | \$\$[^$\n]*(?:\$\$|$.*?(?:^[^$\n]*\$\$\ *$|\Z))
    | <!--.*?(?:-->|\Z)
    | </?[a-z][\w-]*(?=[\s/>]|\Z).*?(?:^\s*?$|\Z))""", re.I | re.M | re.S | re.X)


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


def _hidden(lines: Sequence[str]) -> set[int]:
    """The lines that hold what Obsidian does not show as text."""
    text = "\n".join(lines)
    return {line for found in _HIDDEN_RE.finditer(text)
            for line in range(text.count("\n", 0, found.start()), text.count("\n", 0, found.end()) + 1)}


def _last_lines(content: str, template: bool) -> str | None:
    """The last lines of the note, as many as Hashi needs to find them there first. None when nobody would see a section
    below them."""
    lines = [line.rstrip(JS_WS) for line in hashi_anchor.hashi_lines(content)]
    while lines and not lines[-1]:
        lines.pop()
    below = [*lines, "x"]
    if len(lines) in _hidden(below) or hashi_anchor.non_body_mask(below)[-1]:
        return None
    note = "\n".join(["", *lines, ""])
    for start in reversed(range(len(lines))):
        found = "\n".join(lines[start:])
        unique = note.find(f"\n{found}\n") == note.rfind(f"\n{found}\n")
        if lines[start] and unique and _WORD_RE.search(found) and not (template and _TOKEN_RE.search(found)):
            return found
    return None


def section_place(
    content: str, footers: Collection[str], entries: Iterable[tuple[str, str]] = (), template: bool = False,
) -> dict | None:
    """The anchor and placement for a new section in the note ``content``, None when no place is safe.

    ``footers`` names the callout types that end a MOC's content. ``entries`` are the callouts and lines the same set
    writes entries without a section to, each with its placement. Hashi writes them after the section, so at the end of
    the note they come to stand above it. ``template``: ``content`` is what the MOC will be made from.
    """
    lines = hashi_anchor.hashi_lines(content)
    # In code no callout begins, and a line there is no text.
    body = ["" if mask else line for line, mask in zip(lines, hashi_anchor.non_body_mask(lines))]
    hidden, headings = _hidden(lines), hashi_anchor.headings(content)

    callouts = {i: name for i, line in enumerate(body) if (name := _name(line))}
    # Hashi takes the first callout of a type and title.
    first_callout = {name: i for i, name in reversed(callouts.items()) if _HASHI_TYPE_RE.fullmatch(name[0])}
    quoted = [line.startswith(">") for line in lines] + [False]           # quoted[-1]: nothing is above the first line
    # Per line, whether it may stand below the last text: blank, a rule or in a callout.
    closes = [_BREAK_RE.match(line) or i in callouts or quoted[i] and quoted[i - 1] for i, line in enumerate(lines)]
    for value, placement in entries:
        # The callout Hashi finds, else the line.
        at = first_callout.get(_name("> " + value), next((i for i, line in enumerate(lines) if value in line), None))
        if at is not None and placement != "inside":
            closes[at] = False                                            # a section above it would take the entry in
    for index, name in callouts.items():
        if (name[0] in footers and index == first_callout.get(name) and index not in hidden and not quoted[index - 1]
                and all(closes[index:])):
            return {"type": "callout", "value": lines[index][1:].strip(), "placement": "before"}

    heads = {h[0] for h in headings}
    last = max((i for i, line in enumerate(lines) if i not in heads and not hashi_anchor.is_blank(line)), default=-1)
    if last >= 0 and body[last] and last not in hidden:
        text = lines[last]
        nested = next((h[1] for h in headings if h[0] > last), 1) > 2     # a smaller heading below would go under it
        # Hashi takes the first line that contains the text.
        if _WORD_RE.search(text) and not _TOKEN_RE.search(text) and not nested and sum(text in line for line in lines) == 1:
            return {"type": "line", "value": text, "placement": "after"}

    # Hashi takes the first heading of a name. The note's title is none: nothing goes above it.
    first_heading = {h[2]: h for h in reversed(headings)}
    usable = [h for h in headings if h[2] and first_heading[h[2]] == h and h[0] not in hidden
              and not (h[1] == 1 and h == headings[0])]
    large = [h for h in usable if h[1] <= 2]
    # A smaller heading would go under the section, so the end of the note comes first.
    if not large and (end := _last_lines(content, template)):
        return {"type": "block", "value": end, "placement": "after"}
    return {"type": "heading", "value": (large or usable)[-1][2], "placement": "before"} if usable else None
