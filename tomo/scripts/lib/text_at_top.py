# text_at_top.py — whether a note loses text when everything between its first two `---` lines is dropped.
# version: 0.1.1
"""Tells properties from ordinary text at the top of an inbox source (spec 052).

``guard_text`` takes everything between a first line ``---`` and the next ``---`` as frontmatter, as Obsidian
does. That part is not filed, and the hash Hashi compares does not cover it. When someone typed two rules
around a paragraph, that paragraph would go with the source, so such a source has to stay.

Whatever is not recognisably a property counts as text: a source kept without need costs the user one
deletion by hand, a wrong guess the other way costs them the text.

Design notes: docs/tomo/scripts/lib/text_at_top.md
"""
from __future__ import annotations

import json
import re
from typing import List

from lib.guard_text import after_frontmatter

_BLANK = " \t\r"

# A Templater command may span lines. It stands for a value nobody typed yet, so it is no text of its own.
_COMMAND = re.compile(r"<%.*?%>|\{\{[^{}\n]*\}\}", re.DOTALL)
_FILLED = "\0"  # stands where a command stood

# `name:` and then a blank or the line end, as in YAML, or a placeholder (`tags:{{tags}}`). No name starts with
# a Markdown list, quote, table, link or emphasis mark; `10:30` and `https://…` have no blank behind the colon.
_PROPERTY = re.compile(r"(?![-+][ \t]|\d+[.)][ \t]|[*>|!\[\]{}%@`])[^\n]+?:(?=[ \t\0]|$)(?P<value>.*)")
_LIST_ITEM = re.compile(r"-(?=[ \t]|$)")
_CLOSING = re.compile(r"[\]}][\]},]*")


def has_text_at_top(content: str) -> bool:
    """True when the part of ``content`` that counts as frontmatter holds something that is no property."""
    lines = _between_the_fences(content)
    if _is_json_object(lines):
        return False
    named = takes_list = commented = False
    for line in _COMMAND.sub(_FILLED, "\n".join(lines)).split("\n"):
        text = line.strip(_BLANK)
        if not text.strip(_FILLED + _BLANK):
            continue
        if text.startswith("#"):
            commented = True
            continue
        found = _PROPERTY.match(text)
        if found:
            named, value = True, found["value"].strip(_BLANK)
            if line[0] not in _BLANK:  # a key inside a list item does not end the list
                takes_list = not value or value.startswith("#")
        elif not named:
            return True
        elif not (line[0] in _BLANK or _CLOSING.fullmatch(text) or (takes_list and _LIST_ITEM.match(text))):
            return True
    # A comment belongs to the properties around it; alone it is a heading somebody wrote.
    return commented and not named


def _between_the_fences(content: str) -> List[str]:
    head = content[:len(content) - len(after_frontmatter(content))]
    return head.removesuffix("\n").split("\n")[1:-1]


def _is_json_object(lines: List[str]) -> bool:
    """Obsidian reads a JSON object as properties too."""
    try:
        return isinstance(json.loads("\n".join(lines)), dict)
    except (ValueError, RecursionError):
        return False
