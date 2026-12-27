# relationship_lines.py — finds a relationship marker line as Hashi does and builds the one action for it.
# version: 0.1.3
"""One action per note and marker, carrying the line it was built from (spec 052 T1.3).

Hashi replaces a whole ``up::`` / ``related::`` line, so two actions for one line overwrite each other, and
an action built from an older line overwrites the user's edit. ``build`` therefore takes everything approved
for a note and marker, returns one action, and names the line it read (``expected_line``) or that there was
none (``expected_absent_marker``, ``expected_absent``). ``find_line`` mirrors Hashi's locator in
``addRelationship.ts``; the shared vectors are ``tests/fixtures/052-guard-vectors/lines.json``.

Marker, separator, position and the number of links come from vault-config's ``relationships`` block.
A cause is a fixed identifier, never note text. No Kado, no clock, no file I/O.

Design notes: docs/tomo/scripts/lib/relationship_lines.md
"""
from __future__ import annotations

import re
from typing import Callable, Iterable, List, Mapping, Optional, Sequence, Tuple

from lib import review_hashi_text as rht
from lib.hashi_anchor import frontmatter_close, non_body_mask
from lib.profile_conventions import marker_word

CAUSE_NOTE_UNREADABLE = "note-unreadable"
CAUSE_NOT_CONFIGURED = "relationship-not-configured"
CAUSE_LINE_WITHOUT_LINK = "line-without-link"
CAUSE_LINE_OUTSIDE_BODY = "line-outside-body"
CAUSE_NO_CERTAIN_PLACE = "no-certain-place"
CAUSE_PROPERTY_EXISTS = "property-exists"
CAUSE_SINGLE_LINK_ONLY = "single-link-only"
CAUSE_NO_CHANGE = "no-change"

_WS = f"[{re.escape(rht.JS_WS)}]"
_CALLOUT_PREFIX_RE = re.compile(rf"^>{_WS}*")                    # addRelationship.ts CALLOUT_PREFIX_RE
_LIST_BULLET_RE = re.compile(rf"^(?:[-*+]|[0-9]+\.){_WS}+")      # addRelationship.ts LIST_BULLET_RE
# markdownStructure.ts CALLOUT_FIRST_LINE_RE with ECMAScript's `.`. Matched on a line without its trailing `\r`:
# Hashi 0.35.x keeps it and misses a titled callout in a CRLF note, a bug the contract does not follow.
_CALLOUT_OPENER_RE = re.compile(rf"^>{_WS}*(\[!([A-Za-z0-9_]+)\]{_WS}*[^\n\r\u2028\u2029]*)\Z")
# A marker line read from the left, the earliest token wins. ``link`` is a certain link to another note (group 2:
# its inner text). ``plain`` is what no change may touch: comment, inline code, embed, uncertain brackets. A
# comment or backtick that is not closed runs to the end of the line. An escaped bracket or backtick opens nothing.
_TOKEN_RE = re.compile(
    r"\\[\\`\[]"
    rf"|(?P<link>\[\[((?!{_WS}*[#\]|])[^\[\]|]+(?:\|[^\[\]]*)?)\]\])"
    r"|(?P<plain>%%.*?(?:%%|\Z)|<!--.*?(?:-->|\Z)|(?P<ticks>`+)(?:.*?(?<!`)(?P=ticks)(?!`)|.*)|!?\[\[.*?\]\])")
_BLOCK_ID_RE = re.compile(rf"(?:\A|(?<={_WS}))\^[A-Za-z0-9-]+\Z")

_ENTRY_FIELDS = {"marker", "position", "multi", "separator"}

_Located = Tuple[int, str]          # (line index, the line without prefix, bullet and trailing whitespace)


def _locate(lines: Sequence[str], marker: str) -> Optional[_Located]:
    for index, raw in enumerate(lines):
        text = _CALLOUT_PREFIX_RE.sub("", raw, count=1).lstrip(rht.JS_WS)
        text = _LIST_BULLET_RE.sub("", text, count=1)
        if text.startswith(marker):
            return index, text.rstrip(rht.JS_WS)
    return None


def find_line(content: str, marker: str) -> Optional[str]:
    """The first line Hashi would replace for ``marker``, without callout prefix, bullet and trailing
    whitespace; None when no line starts with it."""
    located = _locate(content.split("\n"), marker)
    return located[1] if located else None


def _links(value: str) -> List[re.Match]:
    """The links on a marker line that a change may touch; ``[2]`` is the inner text."""
    return [token for token in _TOKEN_RE.finditer(value) if token["link"]]


def _tail_start(value: str) -> int:
    """Where the block id, comments, embeds and code at the end of ``value`` begin, their whitespace included."""
    starts = {token.end(): token.start() for token in _TOKEN_RE.finditer(value) if token["plain"]}
    end = len(value.rstrip(rht.JS_WS))
    while True:
        start = starts.get(end)            # first: what looks like a block id may stand in an unclosed comment
        if start is None:
            block_id = _BLOCK_ID_RE.search(value[:end])
            if not block_id:
                return end
            start = block_id.start()
        end = len(value[:start].rstrip(rht.JS_WS))


def _target(link: str) -> str:
    """What a link's inner text points to: no alias, heading or ``.md``; a folder stays."""
    return link.split("|")[0].split("#")[0].strip(rht.JS_WS).removesuffix(".md")


def _same(one: str, other: str) -> bool:
    """Whether two links name one note. A bare name matches a path ending in it; two paths must be equal."""
    a, b = _target(one), _target(other)
    if "/" in a and "/" in b:
        return a == b
    return a.rsplit("/", 1)[-1] == b.rsplit("/", 1)[-1]


def _has(links: Iterable[str], link: str) -> bool:
    return any(_same(link, other) for other in links)


def _distinct(links: Iterable[str]) -> List[str]:
    out: List[str] = []
    for link in links:
        if _target(link) and not _has(out, link):
            out.append(link)
    return out


def _joined(links: Iterable[str], separator: str) -> str:
    return separator.join(f"[[{link}]]" for link in links)


def _cut(value: str, link: re.Match, separator: str) -> str:
    """``value`` without ``link`` and one separator, the one before it if there is one."""
    core = separator.strip(rht.JS_WS)
    pattern = rf"{_WS}*{re.escape(core)}{_WS}*" if core else rf"{_WS}+"
    before, after = value[:link.start()], value[link.end():]
    found = re.search(rf"{pattern}\Z", before)
    if found:
        return before[:found.start()] + after
    return before + re.sub(rf"\A{pattern}", "", after, count=1)


def _append(value: str, links: Sequence[str], separator: str) -> str:
    """``value`` with ``links`` after its last text, before what ``_tail_start`` finds."""
    end = _tail_start(value)
    value, tail = value[:end], value[end:]
    core = separator.strip(rht.JS_WS)
    if not value:
        glue = " "
    elif core and value.endswith(core):
        glue = separator[len(separator.rstrip(rht.JS_WS)):]
    else:
        glue = separator
    return value + glue + _joined(links, separator) + tail


def _to_cut(found: Sequence[re.Match], wanted: Sequence[str], remove: Iterable[str],
            replacing: bool) -> List[re.Match]:
    """The links that go, in line order: all unwanted ones when replacing, else one per removal."""
    if replacing:
        return [link for link in found if not _has(wanted, link[2])]
    gone: List[re.Match] = []
    for name in remove:
        hit = next((m for m in found if m not in gone and _same(m[2], name) and not _has(wanted, name)), None)
        if hit:
            gone.append(hit)
    return sorted(gone, key=lambda link: link.start())


def _edited_value(value: str, gone: Sequence[re.Match], fresh: Sequence[str], in_place: bool,
                  separator: str) -> str:
    """``value`` without ``gone`` and with ``fresh``, where the first link of ``gone`` stood if ``in_place``,
    so text around it keeps its meaning. Runs from the right, so earlier offsets stay valid."""
    swap = gone[0] if in_place and gone and fresh else None
    for link in reversed(gone):
        if link is not swap:
            value = _cut(value, link, separator)
    if swap:
        return value[:swap.start()] + _joined(fresh, separator) + value[swap.end():]
    return _append(value, fresh, separator) if fresh else value


def _connect_callout(lines: Sequence[str], outside: Sequence[bool]) -> Optional[str]:
    """The anchor value of the first ``[!connect]`` callout in the note's body, or None."""
    for line, skipped in zip(lines, outside):
        opener = None if skipped else _CALLOUT_OPENER_RE.match(line.removesuffix("\r"))
        if opener and opener[2].lower() == "connect":
            return opener[1].rstrip(rht.JS_WS)
    return None


def _missing_line_action(lines: Sequence[str], outside: Sequence[bool], path: str, marker: str,
                         links: Sequence[str], entry: Mapping) -> Tuple[Optional[dict], Optional[str]]:
    """ADR-7: a missing line is written only where the place is certain."""
    if entry["position"] == "connect_callout":
        callout = _connect_callout(lines, outside)
        if callout:
            return {"action": "insert_under_marker", "target_path": path,
                    "anchor": {"type": "callout", "value": callout}, "placement": "inside",
                    "content": f"{marker} {_joined(links, entry['separator'])}",
                    "expected_absent_marker": marker}, None
    if entry["position"] == "frontmatter":
        key = marker_word(marker)
        key_re = re.compile(rf"""^(["']?){re.escape(key)}\1[ \t]*:(?:\s|$)""")
        if any(key_re.match(line) for line in lines[1:max(frontmatter_close(lines), 1)]):
            return None, CAUSE_PROPERTY_EXISTS
        values = [f"[[{link}]]" for link in links]
        return {"action": "edit_frontmatter", "path": path, "property": key, "operation": "set",
                "value": values if entry["multi"] else values[0], "expected_absent": True}, None
    return None, CAUSE_NO_CERTAIN_PLACE


def build(content: Optional[str], path: str, marker: str, *, add: Iterable[str] = (), remove: Iterable[str] = (),
          replace_all: Optional[Iterable[str]] = None, config: Mapping[str, Mapping],
          next_id: Callable[[], str]) -> Tuple[Optional[dict], Optional[str]]:
    """The one action for everything approved on ``marker`` in the note at ``path``, and the cause.

    ``content`` is the note as read, None when the read failed. Links are inner texts without brackets
    (``Name`` or ``Folder/Name|Name``). ``remove`` cuts one link each, ``replace_all`` sets the links,
    ``add`` appends. ``config`` is vault-config's ``relationships`` block. ``next_id`` is called only when an
    action is returned. No action: the cause says why. An action together with ``single-link-only``: only the
    first new link was written, the others were left out.
    """
    if content is None:
        return None, CAUSE_NOTE_UNREADABLE
    entry = next((e for e in config.values() if _ENTRY_FIELDS <= e.keys() and e["marker"] == marker), None)
    if entry is None:
        return None, CAUSE_NOT_CONFIGURED

    lines = content.split("\n")
    outside = non_body_mask(lines)
    located = _locate(lines, marker)
    if located and outside[located[0]]:
        return None, CAUSE_LINE_OUTSIDE_BODY
    line = located[1] if located else ""
    value = line[len(marker):]
    found = _links(value)
    if value.strip(rht.JS_WS) and not found:
        return None, CAUSE_LINE_WITHOUT_LINK

    replacing = replace_all is not None
    wanted = _distinct([*(replace_all or ()), *add])
    cause = None
    if not entry["multi"]:
        # The limit is on newly approved links; what the user has on the line is theirs.
        kept = [] if replacing else [w for w in wanted if _has((m[2] for m in found), w)]
        allowed = kept + [w for w in wanted if w not in kept][:1]
        cause = CAUSE_SINGLE_LINK_ONLY if len(allowed) < len(wanted) else None
        wanted = allowed
    gone = _to_cut(found, wanted, remove, replacing)
    fresh = [w for w in wanted if not _has((m[2] for m in found), w)]
    if not gone and not fresh:
        return None, cause or CAUSE_NO_CHANGE

    if located is None:
        action, missing = _missing_line_action(lines, outside, path, marker, fresh, entry)
        return ({"id": next_id(), **action}, cause) if action else (None, missing)
    in_place = replacing or len(gone) == len(found)
    new_line = marker + _edited_value(value, gone, fresh, in_place, entry["separator"])
    return {"id": next_id(), "action": "add_relationship", "target_moc_path": path, "marker": marker,
            "line": new_line.rstrip(rht.JS_WS), "expected_line": line, "source_note_title": None}, cause
