# connect_related.py — the notes that may be proposed as related notes of one note, each read through Kado.
# version: 0.1.0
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

Kado calls: one tag list when a tag can be used, one search per spelling of a tag until the list is full, one read per
candidate. They follow the client's ``min_interval``. No clock, no file I/O.

Design notes: docs/tomo/scripts/lib/connect_related.md
"""
from __future__ import annotations

from dataclasses import dataclass, field
from itertools import groupby
from typing import Dict, Iterable, Iterator, List, Mapping, Optional, Sequence, Set, Tuple

from lib import hashi_anchor, hashi_hidden_text, moc_hidden_text
from lib.attachment_index import narrow_candidates
from lib.connect_place import Link
from lib.hashi_link import comparable
from lib.kado_client import KadoNotFoundError, KadoToolError, error_text
from lib.link_members import NodeEligibility
from lib.note_paths import is_inside
from lib.relationship_lines import links_on, same_target
from lib.review_md import QUOTE_RE
from lib.vault_paths import nfc_lower, path_key

MAX_CANDIDATES = 12
MAX_NOTES_PER_TAG = 50
EXCERPT_CHARS = 1500

SECTION, TAG = "section", "tag"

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
        return {path_key(path) for path in (self.note, *self.mocs, *(link.path for link in self.links if link.path))}

    def by_rule(self, path: str) -> bool:
        """Whether ``path`` lies in the inbox, is a daily note, a MOC, or what an unclear link could mean."""
        return (is_inside(path, self.inbox)
                or self.eligibility.is_periodic(path) or self.eligibility.is_moc(path)
                or any(_meant(link.inner, _by_name([path])) for link in self.links if not link.path))


# ── Links of a section ───────────────────────────────────────────────────────


def _by_name(paths: Iterable[str]) -> Dict[str, List[str]]:
    """The keys of ``paths`` by file name, as ``narrow_candidates`` looks them up."""
    index: Dict[str, List[str]] = {}
    for key in dict.fromkeys(path_key(path) for path in paths):
        index.setdefault(key.rsplit("/", 1)[-1], []).append(key)
    return index


def _meant(inner: str, index: Mapping[str, List[str]]) -> Optional[str]:
    """The key of the one note in ``index`` the link means. Of several only the one whose whole path it gives."""
    target = path_key(inner.replace("\\|", "|"))                 # in a table the bar is escaped
    hits = narrow_candidates(target, index, default_extension=".md")
    if len(hits) > 1:
        hits = [hit for hit in hits if same_target(target, hit)]
    return hits[0] if hits else None


def _hidden(lines: Sequence[str]) -> Set[int]:
    """The lines that hold code, a comment or HTML for Hashi or for Obsidian; a quote is read once more without its marks."""
    masks = zip(hashi_anchor.non_body_mask(lines), hashi_hidden_text.hidden_mask(lines))
    found = {index for index, mask in enumerate(masks) if any(mask)} | moc_hidden_text.hidden(lines)
    start = 0
    for quoted, run in groupby(lines, key=lambda line: line.startswith(">")):
        inner = [QUOTE_RE.sub("", line) for line in run]
        if quoted:
            # A blank line on top, so that a rule in the first line does not read as the start of properties.
            found |= {start + index - 1 for index in moc_hidden_text.hidden(["", *inner])}
        start += len(inner)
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
    spelled, index = {path_key(path): path for path in outgoing}, _by_name(outgoing)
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
        if value and name in names:
            usable.setdefault(nfc_lower(bare), bare)
    return usable


def _rarest_first(client, usable: Mapping[str, str]) -> List[Tuple[str, List[str]]]:
    """``(tag, its spellings in the vault)``, without the tags that stand on too many notes."""
    counts = dict.fromkeys(usable, 0)
    spellings: Dict[str, List[str]] = {key: [] for key in usable}
    for entry in client.list_tags():
        key = nfc_lower(entry["path"].removeprefix("#"))
        if key in counts:
            counts[key] += entry["size"]
            spellings[key].append(entry["path"])
    kept = [key for key in usable if spellings[key] and counts[key] <= MAX_NOTES_PER_TAG]
    return [(usable[key], spellings[key]) for key in sorted(kept, key=counts.__getitem__)]


def _from_tags(client, tags: Iterable[str], prefixes: Sequence[Mapping]) -> Iterator[_Source]:
    usable = _usable_tags(tags, prefixes)
    for tag, spellings in _rarest_first(client, usable) if usable else ():
        for spelling in spellings:
            for hit in client.search_by_tag(spelling):
                yield hit["path"], TAG, tag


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

    seen = leave_out.known() | ({path_key(section.moc_path)} if section else set())
    found: List[Candidate] = []
    for path, origin, via in sources():
        if path_key(path) in seen:
            continue
        seen.add(path_key(path))
        excerpt = None if leave_out.by_rule(path) else _excerpt(client, path)
        if excerpt is not None:
            found.append(Candidate(path, origin, via, excerpt))
            if len(found) == MAX_CANDIDATES:
                break
    return found
