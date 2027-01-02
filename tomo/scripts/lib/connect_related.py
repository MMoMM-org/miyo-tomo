# connect_related.py — the notes that may be proposed as related notes of one note, each read through Kado.
# version: 0.3.1
"""The candidates for related notes: first from a section of a MOC, then from shared tags (spec 053 T2.3, ADR-3).

    left = LeaveOut(note=path, links=[*parents.links, *related.links], mocs=inventory["mocs"], inbox=inbox,
                    eligibility=NodeEligibility(cache, profile, vault_config))
    section = Section(moc_path, moc_text, "Japan", outgoing)          # None: only the tags count
    found = find(client, left, section=section, tags=tags, prefixes=shared_ctx["tag_prefixes"])

``links`` are ``connect_place.Link``; one without a path leaves out every note it could mean. ``outgoing`` are the paths
of Kado's graph for the MOC. ``tags`` are the note's own, from its property and its text, as ``connect_tags`` reads
them; ``prefixes`` are those Tomo may propose. Links of the section count when Obsidian shows them, in callouts too, but
not in code or comments.

``find`` answers at most ``MAX_CANDIDATES`` ``Candidate``s in order. ``origin`` is ``section`` or ``tag``, ``via`` the
heading or the tag, ``excerpt`` the first ``EXCERPT_CHARS`` characters of the note. Notes that are left out are not
read. A note that cannot be read is skipped; a Kado that does not answer, refuses the sign-in or limits the rate raises.
A heading the MOC does not show raises HeadingUnknown.

Kado calls: one tag list when a tag can be used, one search per tag until the list is full, one read per candidate. A
tag with several spellings costs one search for each, before the others. They follow the client's ``min_interval``. No
clock, no file I/O.

Design notes: docs/tomo/scripts/lib/connect_related.md
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, Iterable, Iterator, List, Mapping, Optional, Pattern, Sequence, Set, Tuple

from lib import hashi_anchor, hashi_hidden_text
from lib.attachment_index import narrow_candidates
from lib.connect_place import Link
from lib.hashi_link import comparable
from lib.kado_client import KadoNotFoundError, KadoToolError, error_text
from lib.link_members import NodeEligibility
from lib.note_paths import is_inside
from lib.relationship_lines import links_on, same_target
from lib.vault_paths import nfc_lower

MAX_CANDIDATES = 12
MAX_NOTES_PER_TAG = 50
EXCERPT_CHARS = 1500

SECTION, TAG = "section", "tag"

_QUOTE = 0                                      # an open quote; an open list item is the columns its text stands in
_QUOTE_RE = re.compile(r"[ \t]*> ?")
_ITEM_RE = re.compile(r"[ \t]*(?:[-*+]|\d{1,9}[.)])(?: {1,4}|\t|\Z)")
_TASK_BOX_RE = re.compile(r"\[.\][ \t]")
_CODE_INDENT_RE = re.compile(r" {0,3}\t| {4}")
_HEADING_RE = re.compile(r" {0,3}#{1,6}(?:[ \t]|\Z)")
_BLOCK_RE = re.compile(r" {0,3}(`{3,}(?!.*`)|~{3,}|%%(?=[^%]*\Z)|<!--(?!.*-->))")
_CLOSED_RE = re.compile(r"(%%.*?%%|(?<!`)(`+)(?!`).*?(?<!`)\2(?!`))|%%|`+")          # closed in its line, or a mark alone
_PATTERN_RE = re.compile(r"[*?]")               # Kado's tag search reads these as a pattern

_Source = Tuple[str, str, str]                  # (path, origin, via)


class HeadingUnknown(ValueError):
    """The MOC shows no heading of this name."""


@dataclass(frozen=True)
class Section:
    """One section of one MOC as it was read, with the paths the MOC links to."""
    moc_path: str
    moc_text: str = field(repr=False)
    heading: str = field(repr=False)
    outgoing: Iterable[str] = field(repr=False)


@dataclass(frozen=True)
class Candidate:
    """A note that was read and may be proposed."""
    path: str
    origin: str
    via: str
    excerpt: str = field(repr=False)


@dataclass(frozen=True)
class LeaveOut:
    """What is never a candidate. ``links`` are the parents and the related notes the note has."""
    note: str
    links: Sequence[Link]
    mocs: Iterable[str]
    inbox: str
    eligibility: NodeEligibility

    def known(self) -> Set[str]:
        """The keys of the paths that are left out by name."""
        return {nfc_lower(path) for path in (self.note, *self.mocs, *(link.path for link in self.links if link.path))}

    def by_rule(self, path: str) -> bool:
        """Whether ``path`` lies in the inbox, is a daily note, a MOC, or what an unclear link could mean."""
        return (is_inside(path, self.inbox)
                or self.eligibility.is_periodic(path) or self.eligibility.is_moc(path)
                or any(_meant(link.inner, _by_name([path])) for link in self.links if not link.path))


# ── Links of a section ───────────────────────────────────────────────────────


def _by_name(paths: Iterable[str]) -> Dict[str, List[str]]:
    """The keys of ``paths`` by file name, as ``narrow_candidates`` looks them up."""
    index: Dict[str, List[str]] = {}
    for key in dict.fromkeys(nfc_lower(path) for path in paths):
        index.setdefault(key.rsplit("/", 1)[-1], []).append(key)
    return index


def _meant(inner: str, index: Mapping[str, List[str]]) -> Optional[str]:
    """The key of the one note in ``index`` the link means. Of several only the one whose whole path it gives."""
    target = nfc_lower(inner.replace("\\|", "|"))                 # in a table the bar is escaped
    hits = narrow_candidates(target, index, default_extension=".md")
    if len(hits) > 1:
        hits = [hit for hit in hits if same_target(target, hit)]
    return hits[0] if hits else None


def _within(text: str, container: int) -> Optional[str]:
    """``text`` without the mark or indent of the open quote or item, None when it stands outside of it."""
    if container == _QUOTE:
        mark = _QUOTE_RE.match(text)
        return text[mark.end():] if mark else None
    column = at = 0
    while column < container and text[at:at + 1] in (" ", "\t"):         # a tab needed in part goes as a whole
        column += 4 if text[at] == "\t" else 1
        at += 1
    belongs = column >= container or not text or (_CODE_INDENT_RE.match(text) and not _ITEM_RE.match(text))
    return text[at:] if belongs else None


def _opened(text: str, beside_item: bool) -> Optional[Tuple[int, str]]:
    """The quote or item that ``text`` begins, and the text behind its mark. Beside an item any indent will do."""
    if _CODE_INDENT_RE.match(text) and not beside_item:
        return None
    quote = _QUOTE_RE.match(text)
    if quote:
        return _QUOTE, text[quote.end():]
    item = _ITEM_RE.match(text)
    return (len(item[0].expandtabs(4)), _TASK_BOX_RE.sub("", text[item.end():], count=1)) if item else None


def _closing(text: str) -> Optional[Pattern[str]]:
    """What closes the code block or comment that ``text`` begins, None when it begins none."""
    mark = _BLOCK_RE.match(text)
    if not mark:
        return None
    return re.compile({"%%": "%%", "<!--": "-->"}.get(mark[1], rf"\A {{0,3}}{re.escape(mark[1])}[`~]*\Z"))


def _shown(lines: Sequence[str]) -> Iterator[Tuple[int, str]]:
    """``(line, text)`` of what can be seen of a note, as Obsidian reads it: every quote and every list item by itself,
    so a block ends with the one it stands in. In doubt a line is shown."""
    inside: List[int] = []                                       # the open quotes and items, the outer ones first
    closing, in_text, blank = None, False, False
    first = hashi_anchor.frontmatter_close(lines) + 1
    for index, line in enumerate(lines[first:], first):
        text, kept = line.rstrip(" \t"), 0
        while kept < len(inside) and (inner := _within(text, inside[kept])) is not None:
            text, kept = inner, kept + 1
        below_blank, blank = blank, not text
        if closing and kept == len(inside):
            end = closing.search(text)
            if end:
                closing, in_text = None, end.end() < len(text)
                yield index, text[end.end():]
            continue
        while mark := _opened(text, any(inside[kept:])):
            inside[kept:] = [mark[0]]
            text, kept, in_text = mark[1], kept + 1, False
        closing = _closing(text)
        plain = bool(text) and not closing and not _HEADING_RE.match(text)
        if below_blank or not plain:                             # text right below others belongs to them
            del inside[kept:]
        in_item = kept and inside[kept - 1] != _QUOTE
        code = plain and not in_text and not in_item and _CODE_INDENT_RE.match(text)
        in_text = plain and not code
        if not closing and not code:
            yield index, line


def _links(text: str) -> List[str]:
    """The link texts in one shown text. It is read as a list item, because three backticks at its start are no block."""
    return links_on("- " + _CLOSED_RE.sub(lambda found: found[1] or " ", text), "")


def _section_links(section: Section) -> Iterator[str]:
    """The link texts the user sees in the section, in order. The heading is the one Hashi takes, and the section goes on
    to the next one of its level or above that can be seen."""
    lines = hashi_anchor.hashi_lines(section.moc_text)
    unseen = hashi_hidden_text.hidden_mask(lines)
    wanted = comparable(section.heading)
    heading = next((h for h in hashi_anchor.headings(section.moc_text)
                    if not unseen[h[0]] and comparable(h[2]) == wanted), None)
    if heading is None:
        raise HeadingUnknown("the MOC shows no such heading")
    for index, text in _shown(lines):
        if index <= heading[0]:
            continue
        if any(level <= heading[1] for _, level, _ in hashi_anchor.body_headings([text])):
            return
        yield from _links(text)


def _from_section(section: Section) -> Iterator[_Source]:
    outgoing = list(section.outgoing)
    spelled, index = {nfc_lower(path): path for path in outgoing}, _by_name(outgoing)
    for inner in _section_links(section):
        key = _meant(inner, index)
        if key:
            yield spelled[key], SECTION, section.heading


# ── Shared tags ──────────────────────────────────────────────────────────────


def _usable_tags(tags: Iterable[str], prefixes: Sequence[Mapping]) -> Dict[str, str]:
    """The tags with a value below one of the ``prefixes``, by their key, in the spelling of the note."""
    names = {nfc_lower(prefix["name"]) for prefix in prefixes}
    usable: Dict[str, str] = {}
    for tag in tags:
        bare = tag.strip().removeprefix("#")
        name, _, value = nfc_lower(bare).partition("/")
        if value and name in names and not _PATTERN_RE.search(bare):
            usable.setdefault(nfc_lower(bare), bare)
    return usable


def _notes_with(client, spellings: Iterable[str]) -> List[str]:
    """The notes with one of the ``spellings``, each once."""
    notes: Dict[str, str] = {}
    for spelling in spellings:
        for hit in client.search_by_tag(spelling):
            notes.setdefault(nfc_lower(hit["path"]), hit["path"])
    return list(notes.values())


def _rarest_first(client, usable: Mapping[str, str]) -> List[Tuple[str, List[str], Optional[List[str]]]]:
    """``(tag, its spellings in the vault, its notes when they had to be counted)``, without the common tags."""
    spelled: Dict[str, Dict[str, int]] = {key: {} for key in usable}
    for entry in client.list_tags():
        key = nfc_lower(entry["path"].removeprefix("#"))
        if key in spelled:
            spelled[key][entry["path"]] = entry["size"]
    kept = []
    for key, counts in spelled.items():
        if not counts or max(counts.values()) > MAX_NOTES_PER_TAG:
            continue
        notes = _notes_with(client, counts) if len(counts) > 1 else None      # a note can have two spellings
        count = sum(counts.values()) if notes is None else len(notes)
        if count <= MAX_NOTES_PER_TAG:
            kept.append((count, (usable[key], list(counts), notes)))
    return [tag for _, tag in sorted(kept, key=lambda entry: entry[0])]


def _from_tags(client, tags: Iterable[str], prefixes: Sequence[Mapping]) -> Iterator[_Source]:
    usable = _usable_tags(tags, prefixes)
    for tag, spellings, notes in _rarest_first(client, usable) if usable else ():
        for path in _notes_with(client, spellings) if notes is None else notes:
            yield path, TAG, tag


# ── The candidates ───────────────────────────────────────────────────────────


def _excerpt(client, path: str) -> Optional[str]:
    """The beginning of the note, or None when Kado cannot show it."""
    try:
        return (client.read_note(path).get("content") or "")[:EXCERPT_CHARS]
    except KadoToolError:
        return None
    except KadoNotFoundError as exc:
        if error_text(exc) != "NOT_FOUND":                       # the server is not there, not the note
            raise
        return None


def find(client, leave_out: LeaveOut, *, section: Optional[Section] = None, tags: Iterable[str] = (),
         prefixes: Sequence[Mapping] = ()) -> List[Candidate]:
    """The candidates in order; see the module docstring."""
    def sources() -> Iterator[_Source]:
        if section:
            yield from _from_section(section)
        yield from _from_tags(client, tags, prefixes)

    seen = leave_out.known() | ({nfc_lower(section.moc_path)} if section else set())
    found: List[Candidate] = []
    for path, origin, via in sources():
        if nfc_lower(path) in seen:
            continue
        seen.add(nfc_lower(path))
        excerpt = None if leave_out.by_rule(path) else _excerpt(client, path)
        if excerpt is not None:
            found.append(Candidate(path, origin, via, excerpt))
            if len(found) == MAX_CANDIDATES:
                break
    return found
