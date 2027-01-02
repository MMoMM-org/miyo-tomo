# connect_related.py — the notes that may be proposed as related notes of one note, each read through Kado.
# version: 0.2.0
"""The candidates for related notes: first from a section of a MOC, then from shared tags (spec 053 T2.3, ADR-3).

    left = LeaveOut(note=path, links=[*parents.links, *related.links], mocs=inventory["mocs"], inbox=inbox,
                    eligibility=NodeEligibility(cache, profile, vault_config))
    section = Section(moc_path, moc_text, "Japan", outgoing)          # None: only the tags count
    found = find(client, left, section=section, tags=tags, prefixes=shared_ctx["tag_prefixes"])

``links`` are ``connect_place.Link``; one without a path leaves out every note it could mean. ``outgoing`` are the paths
of Kado's graph for the MOC. ``tags`` are the note's own, from its property and its text, as ``connect_tags`` reads
them; ``prefixes`` are those Tomo may propose.

``find`` answers at most ``MAX_CANDIDATES`` ``Candidate``s in order. ``origin`` is ``section`` or ``tag``, ``via`` the
heading or the tag, ``excerpt`` the first ``EXCERPT_CHARS`` characters of the note. Notes that are left out are not
read. A note that cannot be read is skipped; a Kado that does not answer, refuses the sign-in or limits the rate raises.
A heading the MOC does not show raises ValueError.

Kado calls: one tag list when a tag can be used, one search per tag until the list is full, one read per candidate. A
tag with several spellings costs one search for each, before the others. They follow the client's ``min_interval``. No clock, no file I/O.

Design notes: docs/tomo/scripts/lib/connect_related.md
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, Iterable, Iterator, List, Mapping, Optional, Sequence, Set, Tuple

from lib import hashi_anchor, hashi_hidden_text, moc_hidden_text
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

_LIST_MARK = r"(?:(?:[-*+]|\d{1,9}[.)])[ \t]+(?:\[.\][ \t]+)?)"
_QUOTE_RE = re.compile(rf"([ \t]*{_LIST_MARK}*)>[ \t]?")
_LIST_FENCE_RE = re.compile(rf"^[ \t]*{_LIST_MARK}+(?=`{{3,}}(?!.*`)|~{{3}})")
_QUOTE_DEPTH = 8                                # quotes in quotes that are read; deeper ones stay as they are
_PATTERN_RE = re.compile(r"[*?]")               # Kado's tag search reads these as a pattern

_Source = Tuple[str, str, str]                  # (path, origin, via)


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


def _quotes(lines: Sequence[str]) -> List[Tuple[int, List[str]]]:
    """``(first line, its lines without one quote mark)`` of each quote, also one in a list item."""
    found: List[Tuple[int, List[str]]] = []
    inside = False
    for index, line in enumerate(lines):
        mark = _QUOTE_RE.match(line)
        if mark and (not inside or mark[1].strip()):             # a further list item begins a further quote
            found.append((index, []))
        inside = bool(mark)
        if mark:
            found[-1][1].append(line[mark.end():])
    return found


def _indented_code(lines: Sequence[str], body: Sequence[bool], headings: Iterable[int]) -> List[bool]:
    """Per line, whether it is code by its indent. Each part below a heading is read alone: a heading ends a list."""
    mask = [False] * len(lines)
    start = 0
    for end in (*headings, len(lines)):
        mask[start:end] = hashi_hidden_text.indented_code(lines[start:end], body[start:end])
        start = end + 1
    return mask


def _hidden(lines: Sequence[str], depth: int = _QUOTE_DEPTH) -> Set[int]:
    """The lines that hold code, a comment or HTML for Hashi or for Obsidian. A quote is read again without its mark."""
    view = [_LIST_FENCE_RE.sub(lambda marks: " " * len(marks[0]), line) for line in lines]
    body = hashi_anchor.non_body_mask(view)
    code = _indented_code(lines, body, [heading[0] for heading in hashi_anchor.body_headings(view)])
    masks = zip(body, code, hashi_hidden_text.hidden_mask(view))
    found = {index for index, mask in enumerate(masks) if any(mask)} | moc_hidden_text.hidden(view)
    for start, inner in _quotes(lines) if depth else ():
        # A blank line on top, so that a rule in the first line does not read as the start of properties.
        found |= {start + index - 1 for index in _hidden(["", *inner], depth - 1)}
    return found


def _section_links(section: Section) -> Iterator[str]:
    """The link texts the user sees in the section, in order. The heading is the one Hashi takes."""
    lines = hashi_anchor.hashi_lines(section.moc_text)
    unseen = hashi_hidden_text.hidden_mask(lines)
    wanted = comparable(section.heading)
    heading = next((h for h in hashi_anchor.headings(section.moc_text)
                    if not unseen[h[0]] and comparable(h[2]) == wanted), None)
    if heading is None:
        raise ValueError("the MOC shows no such heading")
    hidden = _hidden(lines)
    for index in range(*hashi_anchor.section_span(section.moc_text, heading)):
        if index not in hidden:
            yield from links_on(lines[index], "")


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
