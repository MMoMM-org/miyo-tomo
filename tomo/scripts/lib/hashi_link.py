# hashi_link.py — what Hashi 0.37.1 makes of a MOC when it applies one link_to_moc action.
# version: 0.3.0
"""The Hashi mirror the places of MOC entries are checked through (spec 052 ADR-4, consumer contract 5).

Tomo names an anchor and Hashi finds it again while it writes, in a note the earlier actions of the same set have
changed. Whether an entry lands where Tomo meant can therefore only be told by doing what Hashi does, one action after
the other. ``apply`` is its ``linkToMoc.ts`` with ``processResolved.ts``, ``anchorResolver.ts``, ``sectionPlacement.ts``
and ``blockInsert.ts`` (06f29c0), on a text instead of a vault. Headings and code come from ``hashi_anchor``, hidden
lines from ``hashi_hidden_text``.

No Kado, no clock, no file I/O.

Design notes: docs/tomo/scripts/lib/hashi_link.md
"""
from __future__ import annotations

import re
from typing import List, NamedTuple, Optional, Sequence

from lib import hashi_anchor
from lib import hashi_hidden_text
from lib.review_hashi_text import JS_WS

_S = f"[{re.escape(JS_WS)}]"
_REST = r"([^\n\r\u2028\u2029]*)\Z"                                         # ECMAScript's `(.*)$`
_VALUE_RE = re.compile(rf"^\[!([A-Za-z0-9_]+)\]{_S}*{_REST}")                # ANCHOR_VALUE_PREFIX_RE
_CALLOUT_RE = re.compile(rf"^>{_S}*\[!([A-Za-z0-9_]+)\]{_S}*{_REST}")        # CALLOUT_FIRST_LINE_RE
_CLOSING_HASHES_RE = re.compile(rf"{_S}+#+\Z")
_COMMENTS_RE = re.compile(r"%%[^\n\r\u2028\u2029]*?%%")                       # INLINE_COMMENT_RE
_OPEN_COMMENT_RE = re.compile(r"%%[^\n\r\u2028\u2029]*\Z")                   # OPEN_COMMENT_RE
_LIST_ITEM_RE = re.compile(rf"^{_S}*(?:[-*+]|[0-9]+[.)])(?:{_S}|\Z)")
_INDENTED_TEXT_RE = re.compile(rf"^{_S}+[^{re.escape(JS_WS)}]")
_BARE_LF_RE = re.compile(r"(?:\A|[^\r])\n")
_LINE_END_RE = re.compile(r"\r?\n")

APPLIED, SKIPPED, FAILED = "applied", "skipped-already", "failed"


class Applied(NamedTuple):
    """The note after one action. ``at`` and ``count`` name the lines that were written, ``anchor`` the line of the
    note before where Hashi found the anchor; None when it used none."""
    text: str
    kind: str
    at: int = 0
    count: int = 0
    anchor: Optional[int] = None


def _no_cr(line: str) -> str:
    return line[:-1] if line.endswith("\r") else line


def comparable(text: str) -> str:
    """The text Hashi compares two headings of a section by: what can be seen of it, without comments."""
    text = _OPEN_COMMENT_RE.sub("", _COMMENTS_RE.sub("", text))
    return _CLOSING_HASHES_RE.sub("", text.strip(JS_WS)).strip(JS_WS).lower()


def callout_name(line: str) -> Optional[tuple]:
    """Type and title of the callout ``line`` opens, as Hashi compares them; None for any other line."""
    found = _CALLOUT_RE.match(_no_cr(line))
    return found and (found.group(1).lower(), found.group(2).strip(JS_WS).lower())


def _find(lines: Sequence[str], text: str, anchor: dict) -> Optional[tuple]:
    """``(first line, index after it, index inside it)`` of the anchor, as ``resolveAnchor``."""
    kind, value = anchor.get("type"), anchor.get("value")
    if value is None:
        return None
    if kind == "callout":
        wanted = _VALUE_RE.match(value)
        name = wanted and (wanted.group(1).lower(), wanted.group(2).strip(JS_WS).lower())
        masked = hashi_anchor.non_body_mask([_no_cr(line) for line in lines])
        for index, line in enumerate(lines):
            if name and not masked[index] and callout_name(line) == name:
                end = index
                while end + 1 < len(lines) and lines[end + 1].startswith(">"):
                    end += 1
                return index, end + 1, end + 1
    elif kind == "heading":
        for index, _level, heading in hashi_anchor.headings(text):
            if heading == value:
                return index, index + 1, None
    elif kind == "line":
        for index, line in enumerate(lines):
            if value in line:
                return index, index + 1, None
    elif kind == "block":
        block = [line.rstrip(JS_WS) for line in value.split("\n")]
        for index in range(len(lines) - len(block) + 1):
            if [line.rstrip(JS_WS) for line in lines[index:index + len(block)]] == block:
                return index, index + len(block), None
    return None


def _present(lines: Sequence[str], block: Sequence[str], start: int = 0, end: Optional[int] = None) -> bool:
    end = len(lines) if end is None else min(end, len(lines))
    wanted = [_no_cr(line) for line in block]
    return any([_no_cr(line) for line in lines[i:i + len(block)]] == wanted for i in range(max(0, start), end - len(block) + 1))


def _section(lines: Sequence[str], text: str, wanted: str) -> Optional[tuple]:
    """``(heading line, end, index for a new entry)`` of the first visible heading with the text."""
    headings = hashi_anchor.headings(text)
    hidden = hashi_hidden_text.hidden_mask(lines)
    found = next((h for h in headings if not hidden[h[0]] and comparable(h[2]) == comparable(wanted)), None)
    if found is None:
        return None
    note_end = len(lines) - 1 if lines[-1] == "" else len(lines)
    end = next((h[0] for h in headings if h[0] > found[0] and h[1] <= found[1]), note_end)
    masked = [a or b for a, b in zip(hashi_anchor.non_body_mask([_no_cr(line) for line in lines]), hidden)]
    heads = {h[0] for h in headings}
    first = found[0] + 1
    text_end = next((i for i in range(first, end) if not masked[i] and (lines[i].startswith(">") or i in heads)), end)
    items = [i for i in range(first, text_end) if not masked[i] and _LIST_ITEM_RE.match(lines[i])]
    if not items:
        return found[0], end, first
    after = items[-1] + 1
    while after < text_end and not masked[after] and _INDENTED_TEXT_RE.match(lines[after]):
        after += 1
    return found[0], end, after


def _splice(text: str, at: int, new: List[str], kind_anchor: Optional[int]) -> Applied:
    lines = text.split("\n")
    trailing = text.endswith("\n")
    body = lines[:-1] if trailing else lines
    at = max(0, min(at, len(body)))
    body[at:at] = new
    return Applied("\n".join(body) + ("\n" if trailing else ""), APPLIED, at, len(new), kind_anchor)


def apply(text: str, action: dict) -> Applied:
    """``text`` after Hashi applied the link_to_moc ``action`` to it. The note is taken to exist.

    As ``processResolved``: a note with Windows line ends throughout is edited with plain ones and gets its own back,
    so its last line gets one too when something is written below it. The lines keep their numbers.
    """
    windows = "\r\n" in text and not _BARE_LF_RE.search(text) and "\r\r\n" not in text
    if not windows:
        return _edit(text, action)
    done = _edit(text.replace("\r\n", "\n"), action)
    return done._replace(text=_LINE_END_RE.sub("\r\n", done.text))


def _edit(text: str, action: dict) -> Applied:
    """``linkToMoc`` on the text ``processResolved`` hands over."""
    lines = text.split("\n")
    crlf = "\r\n" in text

    def ended(block: Sequence[str]) -> List[str]:
        return [line + "\r" for line in block] if crlf else list(block)

    anchor, placement = action.get("anchor") or {}, action.get("placement")
    entry = ended(action["line_to_add"].split("\n"))
    section = (action.get("new_section") or "").strip(JS_WS)
    unusable = anchor.get("value") is None or (placement == "inside" and anchor.get("type") != "callout")
    if section:
        found = _section(lines, text, section)
        if found:
            if _present(lines, entry, found[0] + 1, found[1]):
                return Applied(text, SKIPPED)
            done = _splice(text, found[2], entry, None)
            seen = not hashi_hidden_text.hidden_mask(done.text.split("\n"))[done.at]
            return done if seen else Applied(text, FAILED)
    if unusable:
        return Applied(text, FAILED)
    match = _find(lines, text, anchor)
    if match is None or (section and placement == "inside"):
        return Applied(text, FAILED)
    first, after, inside = match
    if section:
        done = _splice(text, first if placement == "before" else after, [*ended([f"## {section}", ""]), *entry, *ended([""])], first)
        return done if _section(done.text.split("\n"), done.text, section) else Applied(text, FAILED)
    block = ended(["> " + line for line in action["line_to_add"].split("\n")]) if placement == "inside" else entry
    if _present(lines, block):
        return Applied(text, SKIPPED)
    return _splice(text, inside if placement == "inside" else first if placement == "before" else after, block, first)
