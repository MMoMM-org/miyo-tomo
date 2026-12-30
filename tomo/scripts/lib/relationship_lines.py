# relationship_lines.py — finds a relationship marker line as Hashi does and builds the one action for it.
# version: 0.3.0
"""One action per note and marker, carrying the line it was built from (spec 052 T1.3).

Hashi replaces a whole ``up::`` / ``related::`` line, so two actions for one line overwrite each other, and
an action built from an older line overwrites the user's edit. ``build`` therefore takes everything approved
for a note and marker, returns one action, and names the line it read (``expected_line``) or that there was
none (``expected_absent_marker``, ``expected_absent``). The action does exactly what was approved and leaves
all other text alone; where that is not certain there is a cause and no action. ``find_line`` mirrors Hashi's
locator in ``addRelationship.ts``; the shared vectors are ``tests/fixtures/052-guard-vectors/lines.json``.

Marker, separator, position and the number of links come from vault-config's ``relationships`` block.
A cause is a fixed identifier, never note text. No Kado, no clock, no file I/O.

Design notes: docs/tomo/scripts/lib/relationship_lines.md
"""
from __future__ import annotations

import re
import unicodedata
from typing import Callable, Iterable, List, Mapping, Optional, Sequence, Tuple

from lib import review_hashi_text as rht
from lib.hashi_anchor import frontmatter_close, non_body_mask
from lib.profile_conventions import marker_word

CAUSE_NOTE_UNREADABLE = "note-unreadable"
CAUSE_NOT_CONFIGURED = "relationship-not-configured"
CAUSE_LINE_WITHOUT_LINK = "line-without-link"
CAUSE_LINE_UNCLEAR = "line-unclear"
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
# A marker line read from the left, the earliest token wins. ``inner`` stands between brackets that hold no further
# bracket; ``_is_link`` tells whether it is a link. ``unsure`` was opened and not properly closed: a comment or
# backtick hides the rest of the line, brackets end at the next ``]]``. An escaped character opens nothing. ``^id``
# after white space is a block id if it ends the line.
_TOKEN_RE = re.compile(
    r"\\[\\`\[]|%%.*?%%|<!--.*?-->|(?P<ticks>`+)(?!`).*?(?<!`)(?P=ticks)(?!`)"
    rf"|(?P<embed>!)?\[\[(?P<inner>[^\[\]]*)\]\]|(?<={_WS})\^[A-Za-z0-9-]+"
    r"|(?P<unsure>(?:%%|<!--|`).*|\[\[.*?(?:\]\]|\Z))")
_NAME_RE = re.compile(r"\[\[([^\[\]]+)")                        # whatever opening brackets name, link or not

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


def _is_link(token: re.Match) -> bool:
    """Whether ``token`` is a link to another note, the only text a change may touch."""
    return not token["embed"] and bool(_target(token["inner"] or ""))


def _plain(tokens: Iterable[re.Match]) -> List[str]:
    """What no change may touch, in line order: comments, code, embeds, uncertain brackets, the block id."""
    return [token[0] for token in tokens if not _is_link(token)]


def _target(link: str) -> str:
    """What a link's inner text points to, in NFC, for comparing only: no alias, heading or ``.md``; a folder stays."""
    return unicodedata.normalize("NFC", link.split("|")[0].split("#")[0].strip(rht.JS_WS).removesuffix(".md"))


def _same(one: str, other: str) -> bool:
    """Whether two links name one note. A bare name matches a path ending in it; two paths must be equal."""
    a, b = _target(one), _target(other)
    if "/" in a and "/" in b:
        return a == b
    return a.rsplit("/", 1)[-1] == b.rsplit("/", 1)[-1]


def _has(links: Iterable[str], link: str) -> bool:
    return any(_same(link, other) for other in links)


def line_index(content: str, marker: str) -> Optional[int]:
    """The index of the line ``find_line`` returns."""
    located = _locate(content.split("\n"), marker)
    return located[0] if located else None


def links_on(content: str, marker: str) -> List[str]:
    """The inner texts of the links to other notes on the marker line; empty without a line in the note's body."""
    lines = content.split("\n")
    located = _locate(lines, marker)
    if located is None or non_body_mask(lines)[located[0]]:
        return []
    return [token["inner"] for token in _TOKEN_RE.finditer(located[1][len(marker):]) if _is_link(token)]


def is_link(name: str) -> bool:
    """Whether ``[[name]]`` reads as a link to another note. ``build`` cannot add a name that does not."""
    return links_on(f"[[{name}]]", "") == [name]


def names_one_of(link: str, others: Iterable[str]) -> bool:
    """Whether ``link`` and one of ``others`` name the same note, as ``build`` compares them."""
    return _has(others, link)


def same_target(link: str, name: str) -> bool:
    """Whether the link points to exactly ``name``: a bare name is not a path that ends in it."""
    return _target(link) == _target(name)


def is_dead(link: str, target: str) -> bool:
    """Whether ``link`` is the dead link ``target`` itself, as in Hashi's ``resolveDeadLink.ts``: only the display text
    does not count. A link to a heading or block of that note is another link."""
    return unicodedata.normalize("NFC", link.partition("|")[0]) == unicodedata.normalize("NFC", target)


def _meant(links: Sequence[str], name: str) -> List[str]:
    """What a removal of ``name`` means among ``links``: the same target; only without one the same name."""
    exact = [link for link in links if _target(link) == _target(name)]
    return exact or [link for link in links if _same(link, name)]


def _distinct(links: Iterable[str]) -> List[str]:
    out: List[str] = []
    for link in links:
        if not _has(out, link):
            out.append(link)
    return out


def _joined(links: Iterable[str], separator: str) -> str:
    return separator.join(f"[[{link}]]" for link in links)


def _cut(value: str, link: re.Match, separator: str) -> str:
    """``value`` without ``link`` and one separator, the one before it if there is one."""
    core = separator.strip(rht.JS_WS)       # empty for a separator of white space: then only that before it goes
    before, after = value[:link.start()], value[link.end():]
    if before.rstrip(rht.JS_WS).endswith(core):
        return before.rstrip(rht.JS_WS).removesuffix(core).rstrip(rht.JS_WS) + after
    if after.lstrip(rht.JS_WS).startswith(core):
        return before + after.lstrip(rht.JS_WS).removeprefix(core).lstrip(rht.JS_WS)
    return before + after


def _append(value: str, links: Sequence[str], separator: str) -> str:
    """``value`` with ``links`` after its last text: before the comments and the block id at its end."""
    blanked = _TOKEN_RE.sub(lambda t: " " * len(t[0]) if t[0].startswith(("%%", "<!--", "^")) else t[0], value)
    end = len(blanked.rstrip(rht.JS_WS))
    text, core = value[:end], separator.strip(rht.JS_WS)
    if not text:
        glue = " "
    elif text.endswith(core):
        glue = separator[len(separator.rstrip(rht.JS_WS)):]
    else:
        glue = separator
    return text + glue + _joined(links, separator) + value[end:]


def _unclear(value: str, tokens: Sequence[re.Match], remove: Iterable[str], replacing: bool) -> bool:
    """Whether it is uncertain which links this change is about: something not closed hides a link while all are to
    be replaced, or what a removal means is on the line only as plain text, or as links to several notes."""
    if replacing and any(_NAME_RE.search(token["unsure"] or "") for token in tokens):
        return True
    links = {token["inner"] for token in tokens if _is_link(token)}
    meant = [_meant(_NAME_RE.findall(value), name) for name in remove]
    return any(names and len({_target(name) for name in links.intersection(names)}) != 1 for names in meant)


def _to_cut(free: Sequence[re.Match], wanted: Sequence[str], remove: Iterable[str],
            replacing: bool) -> List[re.Match]:
    """The links of ``free`` that go: one per removal, and all unwanted ones when replacing."""
    gone: List[re.Match] = []
    for name in remove:
        meant = _meant([link["inner"] for link in free], name)
        gone += [link for link in free if link["inner"] in meant and link not in gone][:1]
    return [link for link in free if link in gone or (replacing and not _has(wanted, link["inner"]))]


def _resolved(value: str, links: Sequence[re.Match], resolve: Mapping[str, str]) -> str:
    """``value`` with every link to a key of ``resolve`` pointing to its value, or as plain text when that is empty.
    The display text stays, as in Hashi's ``resolveDeadLink.ts``."""
    for link in reversed(links):
        found = next((new for name, new in resolve.items() if is_dead(link["inner"], name)), None)
        if found is None:
            continue
        name, bar, shown = link["inner"].partition("|")
        text = f"[[{found}{bar}{shown}]]" if found else (shown if bar else name)
        value = value[:link.start()] + text + value[link.end():]
    return value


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


def _missing_line_action(lines: Sequence[str], outside: Sequence[bool], path: str, new_line: str,
                         links: Sequence[str], entry: Mapping) -> Tuple[Optional[dict], Optional[str]]:
    """ADR-7: a missing line is written only where the place is certain."""
    if entry["position"] == "connect_callout":
        callout = _connect_callout(lines, outside)
        if callout:
            return {"action": "insert_under_marker", "target_path": path,
                    "anchor": {"type": "callout", "value": callout}, "placement": "inside",
                    "content": new_line, "expected_absent_marker": entry["marker"]}, None
    if entry["position"] == "frontmatter":
        key = marker_word(entry["marker"])
        key_re = re.compile(rf"""^(["']?){re.escape(key)}\1[ \t]*:(?:\s|$)""")
        if any(key_re.match(line) for line in lines[1:max(frontmatter_close(lines), 1)]):
            return None, CAUSE_PROPERTY_EXISTS
        values = [f"[[{link}]]" for link in links]
        return {"action": "edit_frontmatter", "path": path, "property": key, "operation": "set",
                "value": values if entry["multi"] else values[0], "expected_absent": True}, None
    return None, CAUSE_NO_CERTAIN_PLACE


def build(content: Optional[str], path: str, marker: str, *, add: Iterable[str] = (), remove: Iterable[str] = (),
          replace_all: Optional[Iterable[str]] = None, resolve: Optional[Mapping[str, str]] = None,
          config: Mapping[str, Mapping], next_id: Callable[[], str]) -> Tuple[Optional[dict], Optional[str]]:
    """The one action for everything approved on ``marker`` in the note at ``path``, and the cause.

    ``content`` is the note as read, None when the read failed. Links are inner texts without brackets
    (``Name`` or ``Folder/Name|Name``). ``remove`` cuts one link each, ``replace_all`` sets the links,
    ``add`` appends. ``resolve`` maps a dead link (``is_dead``) to the note it is to point to, or to "" for its text alone;
    such a link keeps its place and is no newly approved one. ``config`` is vault-config's ``relationships`` block.
    ``next_id`` is called only when an action is returned. No action: the cause says why. An action together with ``single-link-only``: only the
    first new link was written, the others were left out.
    """
    if content is None:
        return None, CAUSE_NOTE_UNREADABLE
    entry = next((e for e in config.values() if _ENTRY_FIELDS <= e.keys() and e["marker"] == marker), None)
    if entry is None or not marker.strip(rht.JS_WS):
        return None, CAUSE_NOT_CONFIGURED

    lines = content.split("\n")
    outside = non_body_mask(lines)
    located = _locate(lines, marker)
    if located and outside[located[0]]:
        return None, CAUSE_LINE_OUTSIDE_BODY
    line = located[1] if located else ""
    value = line[len(marker):]
    tokens = list(_TOKEN_RE.finditer(value))
    found = [token for token in tokens if _is_link(token)]
    if value and not found:
        return None, CAUSE_LINE_WITHOUT_LINK

    before = value
    value = _resolved(before, found, resolve or {})
    if value != before:
        plain = _plain(tokens)
        kept = [t["inner"] for t in found if not any(is_dead(t["inner"], name) for name in resolve or {})]
        tokens = list(_TOKEN_RE.finditer(value))
        found = [token for token in tokens if _is_link(token)]
        if _plain(tokens) != plain or any(link not in [t["inner"] for t in found] for link in kept):
            return None, CAUSE_LINE_UNCLEAR             # the text of the former link hides what follows it

    replacing = replace_all is not None
    asked = _distinct([*(replace_all or ()), *add])
    # Without `multi` one new link is written; what the user has on the line is theirs.
    wanted = asked[:1] if replacing and not entry["multi"] else asked
    keep = {_target(name) for name in wanted}
    remove = [name for name in remove if _target(name) not in keep]             # asked to go and to stay: it stays
    if _unclear(value, tokens, remove, replacing):
        return None, CAUSE_LINE_UNCLEAR
    gone = _to_cut([link for link in found if _target(link["inner"]) not in keep], wanted, remove, replacing)
    stays = [link["inner"] for link in found if link not in gone]
    fresh = [name for name in wanted if not _has(stays, name)]
    cause = None
    if not entry["multi"] and (len(wanted) < len(asked) or len(fresh) > 1):
        fresh, cause = fresh[:1], CAUSE_SINGLE_LINK_ONLY
    if not gone and not fresh and value == before:
        return None, cause or CAUSE_NO_CHANGE

    in_place = replacing or len(gone) == len(found)
    new_line = find_line(marker + _edited_value(value, gone, fresh, in_place, entry["separator"]), marker) or ""
    # Read once more, as the next run will: the links are those that stay and the new ones, all else is as it was.
    again = list(_TOKEN_RE.finditer(new_line[len(marker):]))
    links = [token["inner"] for token in again if _is_link(token)]
    if sorted(links) != sorted([*stays, *fresh]) or _plain(again) != _plain(tokens):
        return None, CAUSE_LINE_UNCLEAR
    if located is None:
        action, missing = _missing_line_action(lines, outside, path, new_line, fresh, entry)
        return ({"id": next_id(), **action}, cause) if action else (None, missing)
    return {"id": next_id(), "action": "add_relationship", "target_moc_path": path, "marker": marker,
            "line": new_line, "expected_line": line, "source_note_title": None}, cause
