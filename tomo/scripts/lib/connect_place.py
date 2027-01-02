# connect_place.py — where a note keeps its parents or related notes, and the one action for a change there.
# version: 0.3.1
"""The place of one relationship in one note, read first and changed later (spec 053 T1.3, ADR-4, ADR-5).

    place = read(note_text, frontmatter, relationships, "parent", resolve=resolve, heading=None)
    new = link_to("Maps/Food (MOC).md", count)                  # notes with that name, None when unknown
    action, cause = add(place, path, [new], next_id=next_id)
    action, cause = replace(place, path, place.links[0].inner, new, next_id=next_id)
    text_after(action)                                          # the new line or property, as ``place.text`` is the old

``frontmatter`` is ``content`` of Kado's frontmatter read, ``relationships`` comes from ``relationships_of``, the role
is ``parent`` or ``peer``. A marker without a colon is looked for and written in the text with ``::``. ``resolve``
gets a link's target without display text and heading, and answers the path of the note or None. ``heading`` is the
user's answer to ``ask``: one of ``place.headings``, or ``"none"``.

``Place.form`` is ``line``, ``property``, ``callout``, ``heading``, ``ask`` (a heading is needed, ``headings`` lists those
that can be named) or ``blocked`` with a ``cause``. ``links`` are all links found, also in a blocked place. ``basis`` is a
text that changes only when this place does; it holds note text, so store its hash.

Either an action or a cause comes back, never both; an id is taken only for an action. A link that is there already is
not added again; ``no-change`` when nothing is left. With two places under the same ``heading`` build the peer first: it
needs the smaller id, because Hashi writes each line directly below the heading.
A cause is a fixed identifier, never note text. No Kado, no clock, no file I/O.

Design notes: docs/tomo/scripts/lib/connect_place.md
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field, replace as with_fields
from itertools import groupby
from typing import Any, Callable, List, Mapping, Optional, Sequence, Set, Tuple

from lib import hashi_anchor as ha
from lib import property_edit as pe
from lib import relationship_lines as rl
from lib.moc_hidden_text import hidden
from lib.relationship_producers import Relationships
from lib.review_hashi_text import JS_WS
from lib.source_link import qualified_target
from lib.vault_paths import nfc_lower

LINE, PROPERTY, CALLOUT, HEADING, ASK, BLOCKED = "line", "property", "callout", "heading", "ask", "blocked"
NO_HEADING = "none"

CAUSE_TWO_PLACES = "two-places"
CAUSE_TWO_LINES = "two-lines"
CAUSE_MARKER_UNUSUAL = "marker-unusual"       # Hashi does not find the line, a second one would appear
CAUSE_NO_PLACE = "no-place"
CAUSE_NEEDS_HEADING = "needs-heading"
CAUSE_NOT_ONLY_LINKS = "property-not-only-links"
CAUSE_SAME_NAME = "same-name"                   # another note of that name, or not certain which note it is
CAUSE_BAD_NAME = "name-not-linkable"
CAUSE_LINK_GONE = "link-not-there"

_BOM = "\ufeff"
_IN_FRONTMATTER = ("frontmatter", "end_of_frontmatter")
_QUOTE_RE = re.compile(r"(?:>\s?)+")
_CALLOUT_RE = re.compile(r"\[!\w+\]")
_ONE_LINK_RE = re.compile(r"\s*\[\[([^\[\]]+)\]\]\s*")

Resolve = Callable[[str], Optional[str]]
NextId = Callable[[], str]
Result = Tuple[Optional[dict], Optional[str]]


@dataclass(frozen=True)
class Link:
    """A link's text between the brackets, and the note it points to (None when unknown)."""
    inner: str
    path: Optional[str]


@dataclass(frozen=True)
class Place:
    """Where the relationship stands or goes; see the module docstring."""
    form: str
    cause: Optional[str] = None
    text: str = field(default="", repr=False)   # the line or property as read; "" when it holds nothing
    links: Tuple[Link, ...] = field(default=(), repr=False)
    heading: Optional[str] = field(default=None, repr=False)
    headings: Tuple[str, ...] = field(default=(), repr=False)
    basis: str = field(default="", repr=False)
    note: str = field(default="", repr=False)
    entry: Mapping[str, Any] = field(default_factory=dict, repr=False)
    prop: Optional[pe.Property] = field(default=None, repr=False)


@dataclass(frozen=True)
class _Line:
    """The marker line in the note's body. ``text`` is None without one. ``unusual``: lines Hashi does not find.
    ``hidden``: whether one stands in text that is not visible."""
    text: Optional[str] = None
    filled: bool = False
    inners: Tuple[str, ...] = ()
    cause: Optional[str] = None
    hidden: bool = False
    unusual: Tuple[str, ...] = ()
    unusual_inners: Tuple[str, ...] = ()


# ── Links ────────────────────────────────────────────────────────────────────


def _target(inner: str) -> str:
    return inner.split("|")[0].split("#")[0].strip(JS_WS).removesuffix(".md")


def _name(target: str) -> str:
    return nfc_lower(target.rsplit("/", 1)[-1])


def link_to(path: str, count: Optional[int]) -> Link:
    """The link to the note at ``path``; ``count`` notes carry its name, itself included, None when unknown."""
    name = path.rsplit("/", 1)[-1].removesuffix(".md")
    return Link(name if count == 1 else qualified_target(path, name), path)


def _linkable(link: Link) -> bool:
    """Whether ``[[inner]]`` reads as a link to the note it was made for, and not to a part of another one."""
    path = (link.path or "").removesuffix(".md")
    return rl.is_link(link.inner) and _target(link.inner) in (path, path.rsplit("/", 1)[-1])


def _same_note(there: Link, new: Link) -> bool:
    if there.path is not None:
        return nfc_lower(there.path) == nfc_lower(new.path or "")
    target, wanted = nfc_lower(_target(there.inner)), nfc_lower(_target(new.inner))
    return target == nfc_lower((new.path or "").removesuffix(".md")) or ("/" not in wanted and target == wanted)


def _to_write(new: Sequence[Link], stay: Sequence[Link]) -> Tuple[List[Link], Optional[str]]:
    """The links of ``new`` that are not among ``stay``, or why one of them cannot be written."""
    if not all(_linkable(link) for link in new):
        return [], CAUSE_BAD_NAME
    fresh: List[Link] = []
    for link in new:
        if not any(_same_note(there, link) for there in [*stay, *fresh]):
            fresh.append(link)
    names = {_name(_target(there.inner)) for there in stay}
    if any(_name(_target(link.inner)) in names for link in fresh):
        return [], CAUSE_SAME_NAME
    return fresh, None


# ── Reading ──────────────────────────────────────────────────────────────────


def _property_name(marker: str) -> str:
    return marker.strip(JS_WS + ":*[(")


def _usable_entry(relationships: Relationships, role: str) -> Optional[Mapping[str, Any]]:
    """The configuration of ``role``; None when its marker is no usable one or both roles name one property."""
    entry = relationships.config.get(role)
    wanted = {"parent": relationships.parent_marker, "peer": relationships.peer_marker}
    names = {_property_name(marker).lower() for marker in wanted.values()}
    if entry is None or entry["marker"] != wanted[role] or len(names) < 2 or "" in names:
        return None
    return entry


def _line_marker(marker: str) -> str:
    """The marker as a line has it: a bare word would also find "update the list" for ``up``."""
    return marker if ":" in marker else f"{marker.strip(JS_WS)}::"


def _unusual_re(marker: str) -> re.Pattern:
    """Lines that read as the marker line, but not for Hashi: quoted twice, a task, bold, in brackets, in another case."""
    key, colons = _property_name(marker).strip("_"), "::" if "::" in marker else ":"
    return re.compile(rf"(?:[\s>*_\[(+-]|\d+[.)]\s|\[.\]\s)*{re.escape(key)}[*_]*\s*{colons}", re.IGNORECASE)


def _hidden(lines: Sequence[str]) -> Set[int]:
    """The body lines Obsidian does not show, mostly comments; a quote is read once more without its marks."""
    plain = [line.removesuffix("\r") for line in lines]
    found, start = hidden(plain), 0
    for quoted, run in groupby(plain, key=lambda line: line.startswith(">")):
        inner = [_QUOTE_RE.sub("", line) for line in run]
        if quoted and any(mark in line for line in inner for mark in ("%%", "<!--")):
            found |= {start + index for index in hidden(inner)}
        start += len(inner)
    return {index for index, outside in enumerate(ha.non_body_mask(lines)) if index in found and not outside}


def _find_line(text: str, marker: str) -> _Line:
    lines = text.split("\n")
    unseen, unusual = _hidden(lines), _unusual_re(marker)
    body = [index for index, outside in enumerate(ha.non_body_mask(lines)) if not outside]
    exact = [index for index in body if rl.find_line(lines[index], marker) is not None]
    odd = [index for index in body if index not in exact and unusual.match(lines[index])]
    other = [lines[index] for index in odd if index not in unseen]
    return with_fields(_exact_line(text, lines, [index for index in exact if index not in unseen], marker),
                       hidden=not unseen.isdisjoint([*exact, *odd]),
                       unusual=tuple(rl.find_line(line, "") or "" for line in other),
                       unusual_inners=tuple(inner for line in other for inner in rl.links_on(line, "")))


def _exact_line(text: str, lines: Sequence[str], body: Sequence[int], marker: str) -> _Line:
    found = [(index, line) for index in body if (line := rl.find_line(lines[index], marker)) is not None]
    if not found:
        return _Line()
    first, line = found[0]
    inners = [rl.links_on(text_of, marker) for _, text_of in found]
    known = tuple(inner for of_line in inners for inner in of_line)
    filled = bool(line[len(marker):].strip(JS_WS))
    if any(inners[1:]):
        return _Line("\n".join(text_of for _, text_of in found), True, known, CAUSE_TWO_LINES)
    if rl.line_index(text, marker) != first:                # Hashi takes the first one, wherever it stands
        return _Line(line, True, known, rl.CAUSE_LINE_OUTSIDE_BODY) if filled else _Line()
    return _Line(line, filled, known, rl.CAUSE_LINE_WITHOUT_LINK if filled and not known else None)


def _property_links(prop: pe.Property) -> Tuple[Tuple[str, ...], Optional[str]]:
    """The links in the property, and why it cannot be changed. Blank entries hold nothing."""
    texts = [text for text in prop.texts if text.strip()]
    found = [match[1] for text in texts if (match := _ONE_LINK_RE.fullmatch(text)) and rl.is_link(match[1])]
    return tuple(found), prop.cause or (None if len(found) == len(texts) else CAUSE_NOT_ONLY_LINKS)


def _is_named(text: str, frontmatter: Any, name: str) -> bool:
    """Whether the property name stands in the block or in Kado's answer, also where YAML cannot be read."""
    lines = text.split("\n")
    key = re.compile(rf"""[\s{{]*(["']?){re.escape(name)}\1\s*:(?:\s|$)""", re.IGNORECASE)
    in_text = any(key.match(line) for line in lines[1:max(ha.frontmatter_close(lines), 1)])
    return in_text or (isinstance(frontmatter, dict) and any(str(k).lower() == name.lower() for k in frontmatter))


def _shown(name: str, value: Any) -> str:
    return f"{name}: {json.dumps(value, ensure_ascii=False, default=str)}"


def _in_use(line: _Line, prop: pe.Property, named: bool, to_frontmatter: bool) -> Tuple[Optional[str], Optional[str]]:
    """``(form, cause)`` of the place the note has already (ADR-5); ``(None, None)`` when it has none."""
    if prop.state == pe.BLOCKED and named and not (line.filled and prop.cause == pe.CAUSE_UNREADABLE):
        return BLOCKED, prop.cause
    if line.unusual_inners:
        return BLOCKED, CAUSE_MARKER_UNUSUAL
    there = prop.state not in (pe.ABSENT, pe.BLOCKED)
    filled = there and prop.state != pe.EMPTY
    if line.filled and filled:
        return BLOCKED, CAUSE_TWO_PLACES
    if line.filled:
        return (BLOCKED if line.cause else LINE), line.cause
    if filled:
        cause = _property_links(prop)[1]
        return (BLOCKED if cause else PROPERTY), cause
    if line.unusual:
        return BLOCKED, CAUSE_MARKER_UNUSUAL
    if line.hidden and line.text is None:
        return BLOCKED, rl.CAUSE_LINE_OUTSIDE_BODY
    if there and (to_frontmatter or line.text is None):
        return PROPERTY, None
    return (None if line.text is None else LINE), None


def _callout_note(text: str, entry: Mapping[str, Any]) -> Optional[str]:
    """``text`` without its hidden lines when a new line can go into the callout; None when there is no such callout."""
    lines = text.split("\n")
    unseen = _hidden(lines)
    note = "\n".join("" if index in unseen else line for index, line in enumerate(lines))
    action = _built(note, "", entry, add=["x"])[0]
    if action is None:
        return None
    title = _callout_title("> " + action["anchor"]["value"])
    at = next(index for index, outside in enumerate(ha.non_body_mask(lines))
              if not outside and _callout_title(lines[index]) == title)
    if at in unseen:                                        # Hashi takes the first one of that title
        return None
    end = next((index for index in range(at, len(lines)) if not lines[index].startswith(">")), len(lines))
    return None if end in _hidden([*lines[:end], "> x", *lines[end:]]) else note


def _callout_title(line: str) -> Optional[str]:
    """Type and title of a callout's first line, as Hashi compares them, without any spaces."""
    opener = re.match(r">\s*(\[!.*)", line)
    return "".join(opener[1].split()).lower() if opener else None


def _for_new_line(text: str, entry: Mapping[str, Any], heading: Optional[str]) -> dict[str, Any]:
    """The fields of the place for a line the note does not have yet."""
    if rl.find_line(text, entry["marker"]) is not None:
        return {"form": BLOCKED, "cause": rl.CAUSE_LINE_OUTSIDE_BODY}
    if (note := _callout_note(text, entry)) is not None:
        return {"form": CALLOUT, "note": note}
    found, unseen = ha.headings(text), _hidden(text.split("\n"))
    texts = [name for _, _, name in found]                  # Hashi counts those in a comment too
    once = tuple(name for index, _, name in found if name and texts.count(name) == 1 and index not in unseen
                 and name != NO_HEADING and not _CALLOUT_RE.match(name))
    if heading == NO_HEADING or not once:
        return {"form": BLOCKED, "cause": CAUSE_NO_PLACE}
    return {"form": HEADING, "heading": heading} if heading in once else {"form": ASK, "headings": once}


def _basis(place: Mapping[str, Any], line: _Line, prop: pe.Property) -> str:
    own = {LINE: [line.text], PROPERTY: [prop.name, prop.state == pe.ABSENT, prop.value],
           HEADING: [place.get("heading")], BLOCKED: [place.get("cause"), place.get("text")]}
    return json.dumps([place["form"], *own.get(place["form"], [])], ensure_ascii=False, default=str)


def read(note_text: str, frontmatter: Any, relationships: Relationships, role: str, *, resolve: Resolve,
         heading: Optional[str] = None) -> Place:
    """The place of the relationship ``role`` in this note."""
    entry = _usable_entry(relationships, role)
    if entry is None:
        return Place(BLOCKED, rl.CAUSE_NOT_CONFIGURED, basis=json.dumps([BLOCKED, rl.CAUSE_NOT_CONFIGURED]))
    text, marker = note_text.removeprefix(_BOM), entry["marker"]
    name = _property_name(marker)
    to_frontmatter = entry.get("location_type") == "frontmatter" or entry["position"] in _IN_FRONTMATTER
    entry = {**entry, "marker": _line_marker(marker)}
    line = _find_line(text, entry["marker"])
    prop = pe.read(text, frontmatter, name)

    form, cause = _in_use(line, prop, _is_named(text, frontmatter, name), to_frontmatter)
    if form:
        found: dict[str, Any] = {"form": form, "cause": cause}
    elif to_frontmatter:
        found = {"form": BLOCKED if prop.cause else PROPERTY, "cause": prop.cause}
    else:
        found = _for_new_line(text, entry, heading)

    shown = [line.text] if line.filled else []
    if prop.state in (pe.TEXT, pe.LIST, pe.OTHER):
        shown.append(_shown(prop.name, prop.value))
    if found.get("cause") == CAUSE_MARKER_UNUSUAL:
        shown += line.unusual
    found["text"] = "\n".join(part for part in shown if part)
    links = tuple(Link(inner, resolve(_target(inner))) for inner in
                  [*line.inners, *_property_links(prop)[0], *line.unusual_inners])
    return Place(**{"note": text, **found}, links=links, basis=_basis(found, line, prop), entry=entry, prop=prop)


# ── Changing ─────────────────────────────────────────────────────────────────


def _built(text: str, path: str, entry: Mapping[str, Any], *, add: Sequence[str], remove: Sequence[str] = ()) -> Result:
    """``relationship_lines.build`` without an id. An action that comes with a cause would do only a part."""
    action, cause = rl.build(text, path, entry["marker"], add=add, remove=remove, config={"entry": entry},
                             next_id=lambda: "")
    return (None, cause) if cause else (action, None)


def _under_heading(place: Place, path: str, line: str) -> dict:
    lines = ha.hashi_lines(place.note)
    at = next(index for index, _, text in ha.headings(place.note) if text == place.heading)
    joins = at + 1 < len(lines) and not ha.is_blank(lines[at + 1])
    return {"id": "", "action": "insert_under_marker", "target_path": path,
            "anchor": {"type": "heading", "value": place.heading}, "placement": "after",
            "content": line + ("\n" if joins else ""), "expected_absent_marker": place.entry["marker"]}


def _line_action(place: Place, path: str, fresh: Sequence[Link], old: Optional[str]) -> Result:
    marker = place.entry["marker"]
    # Under a heading the new line is made as if an empty one stood there.
    text = marker if place.form == HEADING else place.note
    action, cause = _built(text, path, place.entry, add=[link.inner for link in fresh],
                           remove=[] if old is None else [old])
    if action is None:
        return None, cause
    wanted = [link.inner for link in place.links]
    if old is not None:
        wanted.remove(old)
    if sorted(rl.links_on(text_after(action), marker)) != sorted([*wanted, *(link.inner for link in fresh)]):
        return None, rl.CAUSE_LINE_UNCLEAR
    return (_under_heading(place, path, action["line"]) if place.form == HEADING else action), None


def _property_action(place: Place, path: str, fresh: Sequence[Link], old: Optional[str]) -> Result:
    texts, new = list(place.prop.texts), [f"[[{link.inner}]]" for link in fresh]
    at = len(texts)
    if old is not None:
        at = next(i for i, text in enumerate(texts) if (match := _ONE_LINK_RE.fullmatch(text)) and match[1] == old)
        del texts[at]
    value, cause = pe.new_value(place.prop, [*texts[:at], *new, *texts[at:]], multi=place.entry["multi"])
    return (None, cause) if cause else pe.build(place.prop, path, value, next_id=lambda: "")


def _change(place: Place, path: str, new: Sequence[Link], old: Optional[str], next_id: NextId) -> Result:
    if place.form in (ASK, BLOCKED):
        return None, place.cause or CAUSE_NEEDS_HEADING
    stay = list(place.links)
    if old is not None:
        gone = next((link for link in stay if link.inner == old), None)
        if gone is None:
            return None, CAUSE_LINK_GONE
        stay.remove(gone)
        if any(_same_note(gone, link) for link in new):
            return None, rl.CAUSE_NO_CHANGE
    fresh, cause = _to_write(new, stay)
    if cause:
        return None, cause
    if old is None and not fresh:
        return None, rl.CAUSE_NO_CHANGE
    if not place.entry["multi"] and fresh and len(stay) + len(fresh) > max(1, len(place.links)):
        return None, rl.CAUSE_SINGLE_LINK_ONLY
    make = _property_action if place.form == PROPERTY else _line_action
    action, cause = make(place, path, fresh, old)
    return (None, cause) if action is None else ({**action, "id": next_id()}, None)


def add(place: Place, path: str, new: Sequence[Link], *, next_id: NextId) -> Result:
    """``(action, cause)``: the one action that adds all of ``new`` to the note at ``path``."""
    return _change(place, path, new, None, next_id)


def replace(place: Place, path: str, old: str, new: Link, *, next_id: NextId) -> Result:
    """``(action, cause)``: the action that puts ``new`` in and takes out ``old``, an ``inner`` of ``place.links``."""
    return _change(place, path, [new], old, next_id)


def text_after(action: Mapping[str, Any]) -> str:
    """The line or property as it stands after ``action``, in the form of ``Place.text``."""
    if action["action"] == "edit_frontmatter":
        return _shown(action["property"], action["value"])
    return action["line"] if action["action"] == "add_relationship" else action["content"].split("\n")[0]
