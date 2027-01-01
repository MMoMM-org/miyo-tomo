# delete_box.py — the ticked "Delete [[…]]" boxes below the daily entries of a suggestions document.
# version: 0.3.0
"""Tells which notes the user wants deleted although they accept none of their entries (spec 052 T5.6).

A note that only feeds the daily note has no section, so no "Delete source" either. Its box stands below the daily
entries. A ticked one becomes the same record as "Delete source" on a section, so the deletion passes the same checks.
The box names its note by a link the user can change or move, and a deletion needs the path: that comes from the
structured document only.

Design notes: docs/tomo/scripts/lib/delete_box.md
"""
from __future__ import annotations

import re
from typing import Iterable, Iterator

from lib.source_identity import Sources, name_of
from lib.suggestion_md import RE_CHECKED, RE_WORD_OR_LINK

# On a record whose note stays: the cause, which `certain_deletions` takes over.
KEPT_BECAUSE = "kept_because"
NOTE_ASKED = "note-asked"                     # the user also ticked Force Atomic Note, and that note is not made
TEXT_BEHIND = "text-behind"                   # with words behind the link it can be a task of the user's
KEEP_TICKED = "keep-ticked"                   # Keep source files is ticked at a suggestion the user declined

_RE_DELETE = re.compile(r"[*_=]*delete[*_= \t]+\[\[", re.IGNORECASE)
# The entries that offer their note for deletion. A log link offers none.
_OFFERING = ("trackers", "log_entries")


def ticked_deletions(page: str, doc: dict, days: list[dict], links: dict[int, str | None], sections: Iterable[dict],
                     asked: list[dict], done: set[str], sources: Sources) -> list[dict]:
    """One `skipped` record per note whose box is ticked and of which nothing is taken.

    ``links`` has the Source link of an entry of ``days`` by its `id()`, ``asked`` the entries with a ticked Force Atomic
    Note, and ``done`` the sources a note is made of. The `item_key` is None when it is not certain which note is meant;
    nothing is deleted then, and the user is told.
    """
    entries = [{**entry, "source_link": links.get(id(entry)), "offers": bucket in _OFFERING}
               for day in days for bucket in (*_OFFERING, "log_links") for entry in day.get(bucket) or []]
    suggested = [{**entry, "offers": bucket in _OFFERING}
                 for day in doc.get("daily_notes_updates") or [] for bucket in (*_OFFERING, "log_links") for entry in day.get(bucket) or []]
    offering = [entry for entry in (*entries, *suggested) if entry["offers"]]
    offered = {sources.of(entry) for entry in offering} - {sources.of(section) for section in sections} - {None}
    names = {name_of(entry) or _name(entry.get("source_item_key") or "") for entry in offering} - {""}
    paths = {entry.get("source_item_key") for entry in (*entries, *suggested)} - {None}
    accepted = [entry for entry in entries if entry.get("accepted")]

    records: dict[str, dict] = {}
    found = [note for note in (_note_of(label, offered, names, sources) for label in _ticked(page)) if note]
    for name, source, goes_on in sorted(found, key=lambda note: note[2]):  # a box as Tomo wrote it decides before one with words
        if source is not None and (source in done or any(sources.of(entry) == source for entry in accepted)):
            continue  # an accepted entry or a filed note deletes it already
        # An accepted entry can be one of this note without saying so: the deletion would not wait for it.
        texts = {_text(entry) for entry in suggested if sources.of(entry) == source}
        certain = source in paths and not any(
            name_of(entry) and sources.of(entry) not in paths or not name_of(entry) and sources.of(entry) is None and _text(entry) in texts
            for entry in accepted)
        # Of an entry whose note is not known it can be this one: a link is cut at a `#`, `|` or `]` in the name.
        waits = any(sources.of(entry) == source or sources.of(entry) not in paths for entry in asked)
        cause = NOTE_ASKED if waits else TEXT_BEHIND if goes_on else None
        records.setdefault(source or name, {
            "id": f"DEL{len(records) + 1:02d}", "source_path": name, "item_key": source if certain else None,
            "disposition": "delete_source", **({KEPT_BECAUSE: cause} if cause else {})})
    return list(records.values())


def _ticked(page: str) -> Iterator[str]:
    """What stands behind the `[[` of each ticked box that begins with Delete."""
    for line in page.split("\n"):
        box = RE_CHECKED.match(line)
        begins = _RE_DELETE.match(box.group(1)) if box else None
        if begins:
            yield box.group(1)[begins.end():]


def _note_of(label: str, offered: set[str], names: set[str], sources: Sources) -> tuple[str, str | None, bool] | None:
    """``(name, source, whether words follow)`` of the offered note a link leads to, the source None when several have
    that name; None for any other link. A name can hold what ends a link (`]`, `|`, `#`), so each reading of it is looked up."""
    for end in reversed([found.start() for found in re.finditer(r"(?=\]\])", label)]):
        inside, behind = label[:end], label[end + 2:]
        # With a second link in it, it is no link: cut at a `|` it would hide the words in between.
        cut = () if "[[" in inside else (inside.rsplit("|", 1)[0], inside.split("|", 1)[0], re.split(r"[|#]", inside)[0])
        for target in dict.fromkeys((inside, *cut)):
            target = target.strip().removesuffix(".md")
            source, name = sources.of({"source_path": target, "source_link": target}), _name(target)
            if name and (source in offered if source is not None else name in names):
                return name, source, bool(RE_WORD_OR_LINK.search(behind))
    return None


def _text(entry: dict) -> str | None:
    """What tells an entry from the others of its kind: the tracker, the text of the log entry, or the note it links to."""
    return entry.get("field") or entry.get("content") or entry.get("target_stem")


def _name(path: str) -> str:
    return path.rsplit("/", 1)[-1].removesuffix(".md")
