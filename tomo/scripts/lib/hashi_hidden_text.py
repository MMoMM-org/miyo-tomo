# hashi_hidden_text.py — which lines of a note Hashi 0.37.1 takes for hidden when it adds an entry to a section.
# version: 0.1.0
"""The mirror of Hashi's ``hiddenText.ts`` (06f29c0), for ``hashi_link``.

Hidden is a line that starts inside an Obsidian comment or belongs to a CommonMark HTML block. This is Hashi's reading,
not Obsidian's: what the user really sees is for ``moc_hidden_text`` to say.

No Kado, no clock, no file I/O.

Design notes: docs/tomo/scripts/lib/hashi_hidden_text.md
"""
from __future__ import annotations

import re
from typing import Callable, List, Optional, Sequence

from lib import hashi_anchor
from lib.review_hashi_text import JS_WS

_WS = re.escape(JS_WS)
_S = f"[{_WS}]"
_COMMENT = "%%"
_ASCII_I = re.ASCII | re.IGNORECASE                    # ECMAScript's `i` folds no other letter to an ASCII one

_INDENT_RE = re.compile(rf" {{0,3}}(?=[^{_WS}])")
_BLOCK_TAGS = frozenset(
    "address article aside base basefont blockquote body caption center col colgroup dd details dialog dir "
    "div dl dt fieldset figcaption figure footer form frame frameset h1 h2 h3 h4 h5 h6 head header hr html "
    "iframe legend li link main menu menuitem nav noframes ol optgroup option p param search section summary "
    "table tbody td tfoot th thead title tr track ul".split())
_RAW_TAG_RE = re.compile(rf"<(?:script|pre|style|textarea)(?:{_S}|>|\Z)", _ASCII_I)
_RAW_END_RE = re.compile(r"</(?:script|pre|style|textarea)>", _ASCII_I)
_TAG_NAME_RE = re.compile(rf"</?([A-Za-z][A-Za-z0-9-]*)(?:{_S}|/?>|\Z)")
_ATTRIBUTE = rf"{_S}+[A-Za-z_:][A-Za-z0-9_.:-]*(?:{_S}*={_S}*(?:[^{_WS}\"'=<>`]+|'[^']*'|\"[^\"]*\"))?"
_COMPLETE_TAG_RE = re.compile(rf"(?:<[A-Za-z][A-Za-z0-9-]*(?:{_ATTRIBUTE})*{_S}*/?>|</[A-Za-z][A-Za-z0-9-]*{_S}*>){_S}*\Z")
_HEADING_RE = re.compile(r" {0,3}#{1,6}(?:[ \t]|\Z)")
_LIST_ITEM_RE = re.compile(r" {0,3}(?:[-*+]|[0-9]{1,9}[.)])(?:[ \t]|\Z)")
_CODE_INDENT_RE = re.compile(r" {4}|\t")
_BACKTICKS_RE = re.compile(r"`+")

_Ends = Callable[[str], bool]


def _until_blank(_line: str) -> bool:
    """The end of types 6 and 7. No line of the block ends it; the blank line after it does."""
    return False


def _has(marker: str) -> _Ends:
    return lambda line: marker in line


def _html_block(line: str, after_paragraph: bool) -> Optional[_Ends]:
    """What ends the HTML block that ``line`` opens, None when it opens none."""
    indent = _INDENT_RE.match(line)
    text = line[indent.end():] if indent else ""
    if not text.startswith("<"):
        return None
    if _RAW_TAG_RE.match(text):
        return lambda one: bool(_RAW_END_RE.search(one))
    for opening, closing in ((r"<!--", "-->"), (r"<\?", "?>"), (r"<![A-Za-z]", ">"), (r"<!\[CDATA\[", "]]>")):
        if re.match(opening, text):
            return _has(closing)
    name = _TAG_NAME_RE.match(text)
    if name and name.group(1).lower() in _BLOCK_TAGS:
        return _until_blank
    return _until_blank if not after_paragraph and _COMPLETE_TAG_RE.match(text) else None


def _indented_code(lines: Sequence[str], skip: Sequence[bool]) -> List[bool]:
    """Per line, whether it is indented code: after a blank line or another such line, and not in a list."""
    mask = [False] * len(lines)
    in_list, after_blank = False, True
    for index, line in enumerate(lines):
        if skip[index]:
            after_blank = False
        elif hashi_anchor.is_blank(line):
            after_blank = True
        else:
            indented = bool(_CODE_INDENT_RE.match(line))
            if indented and not in_list and (after_blank or mask[index - 1]):
                mask[index] = True
            elif _LIST_ITEM_RE.match(line):
                in_list = True
            elif not indented and after_blank:
                in_list = False
            after_blank = False
    return mask


def _comment_open_after(line: str, is_open: bool) -> bool:
    """Whether a comment is open at the end of ``line``. Outside one, a ``%%`` in inline code opens none."""
    at = 0
    while at < len(line):
        if is_open:
            close = line.find(_COMMENT, at)
            if close < 0:
                return True
            is_open, at = False, close + len(_COMMENT)
        elif line[at] == "`":
            run = _BACKTICKS_RE.match(line, at)
            closing = next((r for r in _BACKTICKS_RE.finditer(line, run.end()) if len(r.group()) == len(run.group())), run)
            at = closing.end()
        elif line.startswith(_COMMENT, at):
            is_open, at = True, at + len(_COMMENT)
        else:
            at += 1
    return is_open


def hidden_mask(lines: Sequence[str]) -> List[bool]:
    """Per line, whether Hashi's ``hiddenLineMask`` marks it. Of a comment and a block, the first to open wins."""
    view = [line[:-1] if line.endswith("\r") else line for line in lines]
    non_body = hashi_anchor.non_body_mask(view)
    code = _indented_code(view, non_body)
    mask = [False] * len(view)
    comment, in_paragraph = False, False
    ends: Optional[_Ends] = None
    for index, line in enumerate(view):
        unread = non_body[index] or code[index]
        if ends is _until_blank and (unread or hashi_anchor.is_blank(line)):
            ends = None
        if unread:
            in_paragraph = False
        elif comment:
            mask[index], in_paragraph = True, False
            comment = _comment_open_after(line, True)
        elif ends:
            mask[index] = True
            ends = None if ends(line) else ends
        elif opened := _html_block(line, in_paragraph):
            mask[index], in_paragraph = True, False
            ends = None if opened(line) else opened
        else:
            comment = _comment_open_after(line, False)
            in_paragraph = not hashi_anchor.is_blank(line) and not _HEADING_RE.match(line)
    return mask
