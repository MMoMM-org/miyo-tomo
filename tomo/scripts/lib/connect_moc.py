# connect_moc.py — one MOC for one note: may it be the parent, does it list the note, where does the entry go.
# version: 0.1.3
"""Reads one MOC and builds the entry of one note in it (spec 053 T2.2, ADR-9).

    known = Known(note=path, count=count, mocs=shared_ctx["mocs"], inventory=inventory["mocs"])
    moc, problem = look(client, known, name="Cooking (MOC)")          # or path="Maps/Cooking (MOC).md"
    found = entry(moc, known, {"heading": "Japan"}, editable=editable, next_id=next_id)

``count`` is how many notes carry the note's name, itself included, None when unknown. ``named`` are MOCs the user gave
by path, in that order; ``look`` finds them by ``Moc.name`` too. ``parent_marker`` is that of ``relationships_of``.

``look`` answers a ``Moc`` or a problem, the first that holds: ``moc-unknown``, ``moc-is-note``, ``moc-excluded``,
``moc-unreadable``, ``moc-below-note``. ``Moc.listed`` is True, False, or None when Kado's graph gave no answer; then
``outgoing`` is None too, and not ``()``. ``path``, ``text`` and ``outgoing`` are what ``connect_related.Section`` needs.
``sections`` are the headings Hashi can write an entry under, each text once, with the number of list items there.

``entry`` takes a row of ``picks.json``: ``heading`` (one the MOC has), ``new_section`` or ``auto``. It answers what
Hashi makes of this text:

    action    the link_to_moc action, None when there is a ``cause``. An id is taken only for an action
    line      the line that is written
    section   the heading it stands under, "" for none; ``is_new`` when Hashi writes that heading
    above, below   the nearest lines with text around what is written, "" at the ends of the note
    basis     a text that changes only when this place does; it can hold a heading, so store its hash
    cause     already-listed, listing-unknown, place-not-named, heading-unknown, name-not-linkable, no-place,
              no-change (the same line stands there already)

Kado calls of ``look``: one read, one graph. One that does not answer, refuses the sign-in or limits the rate raises.
``entry`` makes none. ``shown(call)`` is the rule behind it, for every other question to Kado. Paths and names are compared with ``nfc_lower``: `Maße` and `Masse` are two notes.
No clock, no file I/O. A cause or problem is a fixed identifier, never note text.

Design notes: docs/tomo/scripts/lib/connect_moc.md
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from itertools import takewhile
from typing import Callable, Collection, Dict, Iterable, Iterator, List, Mapping, Optional, Sequence, Tuple, TypeVar

from lib import connect_tags, hashi_anchor, hashi_hidden_text, hashi_link, up_parse
from lib.attachment_index import narrow_candidates
from lib.connect_place import CAUSE_BAD_NAME, _linkable, link_to
from lib.hashi_link import _LIST_ITEM_RE, comparable
from lib.kado_client import KadoConflictError, KadoNotFoundError, KadoToolError, error_text
from lib.moc_entry_place import place_entries
from lib.moc_tags import is_excluded_moc
from lib.relationship_lines import links_on, same_target
from lib.render_moc_actions import _section_text
from lib.render_resolve import FOOTER_CALLOUTS
from lib.review_hashi_text import fenced_mask
from lib.vault_paths import nfc_lower, path_named

MOC_UNKNOWN = "moc-unknown"
MOC_IS_NOTE = "moc-is-note"
MOC_BELOW_NOTE = "moc-below-note"
MOC_EXCLUDED = "moc-excluded"
MOC_UNREADABLE = "moc-unreadable"

CAUSE_LISTED = "already-listed"
CAUSE_LISTING_UNKNOWN = "listing-unknown"
CAUSE_NOT_NAMED = "place-not-named"
CAUSE_HEADING_UNKNOWN = "heading-unknown"
CAUSE_NO_PLACE = "no-place"
CAUSE_NO_CHANGE = "no-change"

_HEADING, _NEW_SECTION, _AUTO = "heading", "new_section", "auto"
_BOM = "\ufeff"
_STAND_IN = "- [[\ue000]]"                       # a line no note has
_BETWEEN_TAGS_RE = re.compile(r"""[\s,"'\[\]]+""")

T = TypeVar("T")


@dataclass(frozen=True)
class Known:
    """What the run knows before it reads a MOC; see the module docstring."""
    note: str
    count: Optional[int]
    mocs: Sequence[Mapping]
    inventory: Mapping[str, Mapping]
    named: Sequence[str] = ()
    parent_marker: str = "up::"


@dataclass(frozen=True)
class Section:
    """A heading an entry can go under, and how many list items stand there."""
    text: str
    entries: int


@dataclass(frozen=True)
class Moc:
    """A MOC as it was read; see the module docstring."""
    path: str
    name: str
    text: str = field(repr=False)
    outgoing: Optional[Tuple[str, ...]] = field(repr=False)
    listed: Optional[bool]
    sections: Tuple[Section, ...] = field(repr=False)


@dataclass(frozen=True)
class Entry:
    """The entry as Hashi writes it; see the module docstring."""
    basis: str = field(repr=False)
    line: str = field(repr=False)
    cause: Optional[str] = None
    action: Optional[dict] = field(default=None, repr=False)
    section: str = field(default="", repr=False)
    is_new: bool = False
    above: str = field(default="", repr=False)
    below: str = field(default="", repr=False)


# ── Which MOC ────────────────────────────────────────────────────────────────


def _stem(path: str) -> str:
    return path.rsplit("/", 1)[-1].removesuffix(".md")


def _path_of(known: Known, name: str) -> Optional[str]:
    """The path of the MOC ``name``: from the list, then one the user named, an excluded one, the note itself."""
    excluded = [path for path, moc in known.inventory.items() if moc["excluded"]]
    return path_named([*((moc["name"], moc["path"]) for moc in known.mocs),
                       *((_stem(path), path) for path in [*known.named, *excluded, known.note]),
                       *((path, path) for path in [*known.named, *excluded])], name)


def _listed_as(known: Known, path: str) -> Tuple[str, str]:
    """``(path, name)`` as the list has them. Another MOC goes by its file name, by its path when that name is taken
    by the list or by a MOC the user named before. ``_path_of`` finds the same MOC by that name."""
    names = {nfc_lower(moc["path"]): (moc["path"], moc["name"]) for moc in known.mocs}
    if nfc_lower(path) in names:
        return names[nfc_lower(path)]
    before = takewhile(lambda other: nfc_lower(other) != nfc_lower(path), known.named)
    taken = {nfc_lower(name) for name in [*(name for _, name in names.values()), *map(_stem, before)]}
    return path, path if nfc_lower(_stem(path)) in taken else _stem(path)


# ── Below the note ───────────────────────────────────────────────────────────


def _index(paths: Iterable[str]) -> Dict[str, List[str]]:
    """The keys of ``paths`` by file name, as ``narrow_candidates`` looks them up."""
    found: Dict[str, List[str]] = {}
    for key in dict.fromkeys(nfc_lower(path) for path in paths):
        found.setdefault(key.rsplit("/", 1)[-1], []).append(key)
    return found


def _meant(link: str, index: Mapping[str, List[str]]) -> List[str]:
    """The keys in ``index`` the link can mean. In a table its bar is escaped."""
    return narrow_candidates(nfc_lower(link.replace("\\|", "|")), index, default_extension=".md")


def _is_below(known: Known, text: str) -> bool:
    """Whether the chain of parents from a MOC with this ``text`` reaches the note."""
    parents = {nfc_lower(path): moc["up_target"] for path, moc in known.inventory.items()}
    mocs, note = _index(known.inventory), _index([known.note])
    waiting, seen = up_parse.all_parents(text, known.parent_marker), set()
    while waiting:
        link = waiting.pop()
        for key in _meant(link, mocs) or _meant(link, note):
            if key == nfc_lower(known.note):
                return True
            if key not in seen and parents[key]:
                waiting.append(parents[key])
            seen.add(key)
    return False


# ── Who is listed ────────────────────────────────────────────────────────────


def _links(text: str) -> Iterator[str]:
    """The links in the text, also in properties and callouts, not in code and comments."""
    lines = hashi_anchor.hashi_lines(text)
    indented = hashi_hidden_text.indented_code(lines, hashi_anchor.non_body_mask(lines))
    for line, *unseen in zip(lines, fenced_mask(lines), indented, hashi_hidden_text.hidden_mask(lines)):
        if not any(unseen):
            yield from links_on(line, "")


def _lists(known: Known, text: str, outgoing: Sequence[str]) -> bool:
    """ADR-9: the graph first; a link in the text only when the graph knows no note it could mean."""
    if nfc_lower(known.note) in {nfc_lower(path) for path in outgoing}:
        return True
    others, note = _index(outgoing), _index([known.note])
    for link in _links(text):
        if _meant(link, others) or not _meant(link, note):
            continue
        if known.count == 1 or same_target(nfc_lower(link.replace("\\|", "|")), nfc_lower(known.note)):
            return True
    return False


# ── Sections ─────────────────────────────────────────────────────────────────


def _visible_headings(text: str) -> List[hashi_anchor.Heading]:
    hidden = hashi_hidden_text.hidden_mask(hashi_anchor.hashi_lines(text))
    return [heading for heading in hashi_anchor.headings(text) if not hidden[heading[0]]]


def _sections(text: str) -> Iterator[Section]:
    lines = hashi_anchor.hashi_lines(text)
    unseen = [any(masks) for masks in zip(hashi_anchor.non_body_mask(lines), hashi_hidden_text.hidden_mask(lines))]
    first = {}
    for heading in _visible_headings(text):
        first.setdefault(comparable(heading[2]), heading)
    for key, (at, _level, heading) in first.items():
        done = hashi_link.apply(text, {"line_to_add": _STAND_IN, _NEW_SECTION: heading})
        if key and done.kind == hashi_link.APPLIED:
            yield Section(heading, sum(bool(_LIST_ITEM_RE.match(lines[i])) and not unseen[i] for i in range(at + 1, done.at)))


# ── Looking ──────────────────────────────────────────────────────────────────


def shown(call: Callable[[], T]) -> Optional[T]:
    """What ``call`` answers, None when Kado does not show it. A failure that concerns every call is raised."""
    try:
        return call()
    except KadoConflictError:
        raise
    except KadoToolError:
        return None
    except KadoNotFoundError as exc:
        if error_text(exc) != "NOT_FOUND":                       # the server is not there, not the note
            raise
        return None


def _has_exclude_tag(text: str) -> bool:
    lines = hashi_anchor.hashi_lines(text)
    properties = "\n".join(lines[:hashi_anchor.frontmatter_close(lines) + 1])
    return is_excluded_moc([*_BETWEEN_TAGS_RE.split(properties), *connect_tags.in_text(text)])


def look(client, known: Known, *, name: Optional[str] = None,
         path: Optional[str] = None) -> Tuple[Optional[Moc], Optional[str]]:
    """``(moc, problem)`` for the MOC with this name, or at this path; see the module docstring."""
    if (name is None) == (path is None):
        raise ValueError("either a name or a path")
    path = _path_of(known, name) if path is None else path
    if path is None:
        return None, MOC_UNKNOWN
    path, name = _listed_as(known, path)
    if nfc_lower(path) == nfc_lower(known.note):
        return None, MOC_IS_NOTE
    if any(moc["excluded"] and nfc_lower(other) == nfc_lower(path) for other, moc in known.inventory.items()):
        return None, MOC_EXCLUDED
    read = shown(lambda: client.read_note(path))
    if read is None:
        return None, MOC_UNREADABLE
    text = (read.get("content") or "").removeprefix(_BOM)
    if _has_exclude_tag(text):
        return None, MOC_EXCLUDED
    if _is_below(known, text):
        return None, MOC_BELOW_NOTE
    nodes = shown(lambda: client.graph("outgoing", path))
    outgoing = None if nodes is None else tuple(node["path"] for node in nodes)
    listed = None if outgoing is None else _lists(known, text, outgoing)
    return Moc(path, name, text, outgoing, listed, tuple(_sections(text))), None


# ── The entry ────────────────────────────────────────────────────────────────


def _place_of(pick: Mapping) -> Tuple[str, str]:
    """``(kind, heading)`` of a row of picks.json; the kind is "" unless it names exactly one place."""
    named = [kind for kind in (_HEADING, _NEW_SECTION, _AUTO) if pick.get(kind)]
    if len(named) != 1:
        return "", ""
    kind, value = named[0], pick[named[0]]
    if kind == _AUTO:
        return (kind, "") if value is True else ("", "")
    heading = _section_text(value) if kind == _NEW_SECTION else value
    return (kind, heading) if isinstance(heading, str) and comparable(heading) else ("", "")


def _action(moc: Moc, note: str, line: str, heading: str, editable: Collection[str]) -> dict:
    """The action with the anchor for this text, without an id."""
    action = {
        "id": "", "action": "link_to_moc", "target_moc": _stem(moc.path), "target_moc_path": moc.path,
        "anchor": {"type": "callout", "value": None}, "placement": "before" if heading else "after",
        "line_to_add": line, "source_note_title": _stem(note), **({_NEW_SECTION: heading} if heading else {})}
    place_entries(moc.text, [action], FOOTER_CALLOUTS, editable)
    return action


def _around(done: hashi_link.Applied) -> dict:
    """Section and neighbours of the line that was written."""
    lines = hashi_anchor.hashi_lines(done.text)
    last = done.at + done.count
    is_new = done.count > 1                                      # a heading and blank lines came with it
    written = done.at + 2 if is_new else done.at
    return {
        "section": next((h[2] for h in reversed(_visible_headings(done.text)) if h[0] < written), ""),
        "is_new": is_new,
        "above": next((line for line in reversed(lines[:done.at]) if not hashi_anchor.is_blank(line)), ""),
        "below": next((line for line in lines[last:] if not hashi_anchor.is_blank(line)), "")}


def entry(moc: Moc, known: Known, pick: Mapping, *, editable: Collection[str], next_id: Callable[[], str]) -> Entry:
    """The entry of the note at the place ``pick`` names; ``editable`` are the callout types of the configuration."""
    link = link_to(known.note, known.count)
    line = f"- [[{link.inner}]]"
    kind, heading = _place_of(pick)
    is_there = comparable(heading) in {comparable(h[2]) for h in _visible_headings(moc.text)} if heading else None

    def answer(cause: Optional[str], **fields) -> Entry:
        place = _AUTO if kind == _AUTO else comparable(heading)
        basis = json.dumps([nfc_lower(moc.path), kind == _AUTO, place, is_there, cause], ensure_ascii=False)
        return Entry(basis=basis, line=line, cause=cause, **fields)

    if moc.listed is not False:
        return answer(CAUSE_LISTED if moc.listed else CAUSE_LISTING_UNKNOWN)
    if not kind:
        return answer(CAUSE_NOT_NAMED)
    if kind == _HEADING and not is_there:
        return answer(CAUSE_HEADING_UNKNOWN)
    if not _linkable(link):
        return answer(CAUSE_BAD_NAME)
    action = _action(moc, known.note, line, heading, editable)
    done = hashi_link.apply(moc.text, action)
    if done.kind != hashi_link.APPLIED:
        return answer(CAUSE_NO_CHANGE if done.kind == hashi_link.SKIPPED else CAUSE_NO_PLACE)
    return answer(None, action={**action, "id": next_id()}, **_around(done))
