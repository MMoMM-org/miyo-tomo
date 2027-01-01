# moc_hidden_text.py — the lines of a note that Obsidian does not show as text.
# version: 0.2.0
"""Tells where an entry or a heading would stand unseen: in properties, code, a comment, a formula or HTML (spec 052).

Hashi writes where Tomo names a place, and it knows neither comments nor formulas nor HTML. So a place is checked here
before it is named, and the note is read as Obsidian 1.15.0's own parser reads it. A tag or a formula mark right below
another line opens something or nothing, depending on what that line is. Lists and paragraphs are not read here, so
such a mark is read both ways, and a line counts as hidden when one of the readings hides it.

Pure: no Kado, no clock, no file I/O.

Design notes: docs/tomo/scripts/lib/moc_hidden_text.md
"""
from __future__ import annotations

import re
from collections.abc import Collection, Iterator, Sequence
from itertools import product

_CLOSED = "\x00"      # put before a mark that opens nothing in one reading; no note holds it
# A mark begins the line, after three spaces at most. It hides everything up to its closing mark, HTML up to a blank
# line, and without one up to the end of the note. A comment or a formula ends in its first line when a further `%` or
# `$` follows there. `pre`, `script` and `style` go on to their closing tag.
_HIDDEN_RE = re.compile(r"""\A---\s*?$.*?^---\s*?$ | ^\ {0,3}(?:
      (`{3,}(?![^\n]*`)|~{3,}).*?(?:^\ {0,3}\1[`~]*\s*?$|\Z)
    | %%[^%\n]*(?:%%|$.*?(?:%%|\Z))
    | <!--.*?(?:-->|\Z)
    | <(?:pre|script|style)(?=[\s>]|\Z).*?(?:</(?:pre|script|style)>|\Z)
    | \$\$[^$\n]*(?:\$\$|$.*?(?:^[^$\n]*\$\$\ *$|\Z))
    | </?[a-z][\w-]*(?=[\s/>]|\Z).*?(?:^[ \t\x00]*$|\Z))""", re.I | re.M | re.S | re.X)
_TAG_RE = re.compile(r"^ {0,3}</?[a-z]", re.I)
_WHOLE_TAG_RE = re.compile(r"^ {0,3}</?[a-z][\w-]*(?:\s[^<>]*)?>\s*$", re.I)
_FORMULA_RE = re.compile(r"^ {0,3}\$\$")
_LIST_ITEM_RE = re.compile(r"^\s*(?:[-*+]|\d+[.)])(?:\s|$)")
_NEW_BLOCK_RE = re.compile(r"^ {0,3}(?:#{1,6}(?:\s|$)|[>|<`~]|%%)")       # no text that continues a list item
_UNDERLINE_RE = re.compile(r"^ {0,3}(?:-+|=+)[ \t]*$")
_MANY = 8                                                        # up to here every reading is taken: 2 ** 8 of them


def _unsure(lines: Sequence[str]) -> list[list[int]]:
    """The marks that open something or nothing, by what they stand below. Those in one list open together."""
    found: list[list[int]] = []
    item: list[int] = []
    below_text = in_item = False
    for index, line in enumerate(lines):
        heading_text = index + 1 < len(lines) and _UNDERLINE_RE.match(lines[index + 1])
        if _TAG_RE.match(line):
            # A tag can continue a paragraph, be the text of a heading, or the first word of a paragraph.
            if below_text or heading_text or not _WHOLE_TAG_RE.match(line):
                found.append([index])
        elif _FORMULA_RE.match(line):
            if in_item:                       # a formula mark can continue a list item, with all others of its lines
                item.append(index)
            elif heading_text:
                found.append([index])
        below_text = bool(line.strip(" \t"))
        if below_text and not in_item and _LIST_ITEM_RE.match(line):
            item = []
            found.append(item)
        in_item = below_text and (bool(_LIST_ITEM_RE.match(line)) or in_item and not _NEW_BLOCK_RE.match(line))
    return [marks for marks in found if marks]


def _readings(lines: Sequence[str]) -> Iterator[str]:
    """The note with each mark of doubt closed or left open, in every combination. With too many of them only three:
    all open, the tags closed, all closed."""
    unsure = _unsure(lines)
    if len(unsure) <= _MANY:
        choices = product((False, True), repeat=len(unsure))
    else:
        tags = [bool(_TAG_RE.match(lines[marks[0]])) for marks in unsure]
        choices = [[False] * len(unsure), tags, [True] * len(unsure)]
    for choice in choices:
        closed = {i for marks, close in zip(unsure, choice) if close for i in marks}
        yield "\n".join(_CLOSED + line if i in closed else line for i, line in enumerate(lines))


def _spans(lines: Sequence[str]) -> Iterator[range]:
    """The lines of each hidden part, reading after reading."""
    for text in _readings([line.replace(_CLOSED, "") for line in lines]):
        line = at = 0                         # the lines are counted on from the part before, not from the top again
        for found in _HIDDEN_RE.finditer(text):
            first = line + text.count("\n", at, found.start())
            line, at = first + text.count("\n", found.start(), found.end()), found.end()
            yield range(first, line + 1)


def hidden(lines: Sequence[str]) -> set[int]:
    """The lines that hold what Obsidian does not show as text."""
    return {line for span in _spans(lines) for line in span}


def hides(lines: Sequence[str], wanted: Collection[int]) -> bool:
    """Whether ``hidden(lines)`` holds one of the lines ``wanted``. Stops at the first reading that says so: a note
    with eight marks of doubt has 256 readings, and an open comment near its top hides a line in the first."""
    return any(line in span for span in _spans(lines) for line in wanted)
