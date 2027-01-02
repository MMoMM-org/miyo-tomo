# connect_check.py — finds the note the user names and decides whether /connect may work on it.
# version: 0.4.0
"""Which note is meant, and may it be connected (spec 053 T2.1).

    find_notes(client, name)                                      # Found: ``find`` of connect-instructions.py
    check_new(client_factory, target, inbox, inventory,
              despite_waiting=False)                              # Check: ``new``

``Found.exact`` are the notes with that name, case ignored, the same spelling first. Only when there is none,
``Found.contains`` has the notes whose name contains it, the shortest first. Each has at most LIMIT paths; ``more`` is
how many are left out. ``name`` may carry ``.md`` and leading folders, or be a pasted ``[[link#heading|text]]``.

``search_notes(client, text)`` gives the paths of the notes whose file name contains ``text``. ``read_target(client, path)``
gives ``(text, frontmatter)`` of the note, None when Kado does not show it.

``check_new`` takes ``inbox`` as a ``vault_folder`` value and ``inventory`` of ``ctx_inventory.connect_context``, None
when there is no cache. ``Check.problem`` is None or the first that holds:

    in-inbox, no-moc-list     told without Kado
    unreadable                Kado does not show the note
    review-note               it holds a marker line of /review

Without a problem ``content`` and ``frontmatter`` are what was read, and

    waiting   paths of the sets in the inbox with an unfinished action on this note; empty with ``despite_waiting``
    notices   [{"notice": "exclude-note"} | {"notice": "set-unreadable", "path": <set>}]; none of them stops anything

Kado failures other than "this file cannot be shown" are raised, and so is every failure of a search or a listing.
No file writes.

Design notes: docs/tomo/scripts/lib/connect_check.md
"""
from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any, Callable, List, Optional, Sequence, Tuple

from lib import connect_tags, hashi_anchor, landed_set
from lib.connect_moc import shown
from lib.moc_tags import is_excluded_note
from lib.note_paths import is_inside
from lib.vault_paths import nfc_lower, same_spelling

IN_INBOX = "in-inbox"
NO_MOC_LIST = "no-moc-list"
UNREADABLE = "unreadable"
REVIEW_NOTE = "review-note"

NOTICE_EXCLUDE_NOTE = "exclude-note"
NOTICE_SET_UNREADABLE = "set-unreadable"

LIMIT = 20
SET_SUFFIX = "_instructions.json"

# Every field of the wire with the path of something the action changes.
PATH_FIELDS = ("source", "destination", "target_moc_path", "daily_note_path", "source_path", "target_path", "path")
_CHANGES_NOTHING = "skip"

_NOTE_SUFFIX = ".md"
_LINK = re.compile(r"!?\[\[([^\[\]|#]*)[^\[\]]*\]\]")         # the group: the target without #heading and |text
_WILDCARDS = re.compile(r"[*?]")
_TAG_SEPARATORS = re.compile(r"[\s,]+")


@dataclass(frozen=True)
class Found:
    """The notes a typed name can mean; see the module docstring."""
    exact: List[str] = field(default_factory=list)
    contains: List[str] = field(default_factory=list)
    more: int = 0


@dataclass(frozen=True)
class Check:
    """Whether the note may be connected; see the module docstring."""
    problem: Optional[str] = None
    waiting: List[str] = field(default_factory=list)
    notices: List[dict] = field(default_factory=list)
    content: str = ""
    frontmatter: dict = field(default_factory=dict)


# ── Which note ───────────────────────────────────────────────────────────────


def search_notes(client, text: str) -> List[str]:
    """The notes whose file name contains ``text`` in either Unicode form."""
    piece = max(_WILDCARDS.split(text), key=len)
    if not piece.strip():
        return []
    forms = dict.fromkeys(unicodedata.normalize(form, piece) for form in ("NFC", "NFD"))
    paths = dict.fromkeys(hit["path"] for form in forms for hit in client.search_by_name(form))
    return [path for path in paths if path.endswith(_NOTE_SUFFIX)]


def _tail(path: str, parts: int) -> str:
    """The last ``parts`` parts of a note's path, without the ending."""
    return "/".join(path.removesuffix(_NOTE_SUFFIX).split("/")[-parts:])


def _wanted(name: str) -> str:
    """The typed or pasted ``name`` as a path without its ending."""
    link = _LINK.fullmatch(name.strip())
    path = (link[1] if link else name).strip().strip("/")
    return (path[:-len(_NOTE_SUFFIX)] if path.lower().endswith(_NOTE_SUFFIX) else path).strip()


def find_notes(client, name: str) -> Found:
    """The notes ``name`` can mean."""
    wanted = _wanted(name)
    parts = wanted.count("/") + 1
    tails = {path: _tail(path, parts) for path in search_notes(client, wanted.rsplit("/", 1)[-1])}
    key = nfc_lower(wanted)
    exact = sorted((path for path, tail in tails.items() if nfc_lower(tail) == key),
                   key=lambda path: (not same_spelling(tails[path], wanted), path))
    if exact:
        return Found(exact=exact[:LIMIT], more=max(0, len(exact) - LIMIT))
    contains = sorted((path for path, tail in tails.items() if key in nfc_lower(tail)),
                      key=lambda path: (len(tails[path]), path))
    return Found(contains=contains[:LIMIT], more=max(0, len(contains) - LIMIT))


# ── Waiting sets ─────────────────────────────────────────────────────────────


def _changes(action: dict, target: str) -> bool:
    """Whether ``action`` changes the note at ``target`` once it is applied."""
    if action.get("action") == _CHANGES_NOTHING:
        return False
    paths = [action[name] for name in PATH_FIELDS if isinstance(action.get(name), str)]
    if any(nfc_lower(path) == nfc_lower(target) for path in paths):
        return True
    moc = action.get("target_moc")
    if action.get("target_moc_path") or not isinstance(moc, str):
        return False
    # Hashi then takes ``target_moc`` as the path. It is meant to be a name, so a note of that name counts too.
    return nfc_lower(moc) in (nfc_lower(target), nfc_lower(_tail(target, 1)))


def _actions(client, path: str) -> Optional[List[dict]]:
    """The actions of the set at ``path``, or None when it cannot be read."""
    try:
        data = shown(lambda: client.read_file_bytes(path))
        return None if data is None else landed_set.actions_of(json.loads(data))
    except (ValueError, RecursionError):
        return None


def _waiting_sets(client, inbox: str, target: str) -> Tuple[List[str], List[dict]]:
    """``(sets with an unfinished action on target, notices)``."""
    waiting, notices = [], []
    paths = sorted(item["path"] for item in client.list_dir(inbox)
                   if item.get("type") != "folder" and item["path"].endswith(SET_SUFFIX))
    for path in paths:
        actions = _actions(client, path)
        if actions is None:
            notices.append({"notice": NOTICE_SET_UNREADABLE, "path": path})
        elif any(not landed_set.is_finished(action) and _changes(action, target) for action in actions):
            waiting.append(path)
    return waiting, notices


# ── May it be connected ──────────────────────────────────────────────────────


def _property_tags(frontmatter: dict) -> List[str]:
    """The entries of the property ``tags``, its key in any case."""
    tags: List[str] = []
    for key, value in frontmatter.items():
        if str(key).lower() == "tags":
            entries: Sequence[Any] = value if isinstance(value, list) else [value]
            tags += [tag for entry in entries if isinstance(entry, str) for tag in _TAG_SEPARATORS.split(entry)]
    return tags


def _problem_before_reading(target: str, inbox: str, inventory: Optional[dict]) -> Optional[str]:
    if is_inside(target, inbox):
        return IN_INBOX
    return None if (inventory or {}).get("mocs") else NO_MOC_LIST


def read_target(client, target: str) -> Optional[Tuple[str, dict]]:
    """Text and properties of the note; no properties when Kado gives no mapping."""
    read = shown(lambda: client.read_note(target))
    properties = None if read is None else shown(lambda: client.read_frontmatter(target))
    if read is None or properties is None:
        return None
    frontmatter = properties.get("content")
    return read.get("content") or "", frontmatter if isinstance(frontmatter, dict) else {}


def check_new(client_factory: Callable[[], Any], target: str, inbox: str, inventory: Optional[dict], *,
              despite_waiting: bool = False) -> Check:
    """Run every check of ``new`` in order; Kado is asked only after the checks that need no read."""
    problem = _problem_before_reading(target, inbox, inventory)
    if problem:
        return Check(problem=problem)
    client = client_factory()
    read = read_target(client, target)
    if read is None:
        return Check(problem=UNREADABLE)
    content, frontmatter = read
    if hashi_anchor.has_marker(hashi_anchor.hashi_lines(content)):
        return Check(problem=REVIEW_NOTE)
    waiting, notices = _waiting_sets(client, inbox, target)
    if is_excluded_note(_property_tags(frontmatter) + connect_tags.in_text(content)):
        notices.insert(0, {"notice": NOTICE_EXCLUDE_NOTE})
    return Check(waiting=[] if despite_waiting else waiting, notices=notices, content=content,
                 frontmatter=frontmatter)
