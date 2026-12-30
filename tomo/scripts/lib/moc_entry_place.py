# moc_entry_place.py — the places of all entries that one set writes into one MOC.
# version: 0.1.1
"""Gives every MOC entry of a set an anchor that Hashi finds, where the entry can be seen (spec 052 ADR-4, contract 5).

Hashi runs the entries of a set by id, each in the note the earlier ones left. A place that is right for one entry
alone can be wrong in the set: a new section takes in the entry that goes below the same callout, or a line anchor is
found in the section that was just written. So nothing is decided by a rule per kind of entry. The places are named in
the order of choice (``entry_places`` here, ``new_section_place.section_places``), and the first one is taken that
holds when the whole set is applied as Hashi applies it (``hashi_link``). Without one the anchor stays empty, and Hashi
reports that entry alone.

Pure: no Kado, no clock, no file I/O.

Design notes: docs/tomo/scripts/lib/moc_entry_place.md
"""
from __future__ import annotations

from collections.abc import Collection, Iterator

from lib import hashi_link
from lib import moc_structure
from lib.moc_hidden_text import hides
from lib.new_section_place import Note, Place, footer_places, last_line, last_lines, read, section_places

_PREFERRED_HEADINGS = {"key concepts", "concepts", "notes"}
_STAND_IN = "- [[\ue000]]"                 # for an action that names no line: one no note has
_SCORES = {"blocks": 3, "connect": 1}      # `connect` is navigation (up::, related::), so it comes last


def entry_places(content: str, footers: Collection[str], editable: Collection[str], template: bool = False) -> Iterator[Place]:
    """The places for an entry without a section in the note ``content``, the best one first: below an editable
    callout, below a content heading, before the footer, at the end of the note. A callout brings no placement: the
    entry keeps its own. Whether Hashi finds a place and Obsidian shows it is for ``fits`` to say."""
    note = read(content, template)
    lines = note.lines
    callouts = [i for i in note.callouts if moc_structure._callout_name(lines[i].rstrip()) in editable]
    for index in sorted(callouts, key=lambda i: (-_SCORES.get(note.callouts[i], 2), i)):
        value = moc_structure.strip_gt_prefix(lines[index].rstrip())
        if note.names(value):
            yield Place("callout", value, None, index)

    footer = min((i for i, kind in note.callouts.items() if kind in footers), default=len(lines))
    headings = [h for h in note.headings if 2 <= h[1] and h[0] < footer and note.names(h[2])]
    for heading in sorted(headings, key=lambda h: h[2].lower() not in _PREFERRED_HEADINGS):
        yield Place("heading", heading[2], "after", heading[0])

    yield from footer_places(note, footers)
    yield from (place for place in [last_line(note)] if place)
    yield from last_lines(note)


def _taken_over(note: Note, source: list[int], sections: dict[int, str], placed: set[int]) -> bool:
    """Whether a heading that a ``placed`` entry wrote has taken over a line of the MOC or an entry that is not of its
    section. ``source`` names per line the entry that wrote it, ``sections`` the section of each such entry."""
    heads = {h[0]: h for h in note.headings}
    path: list[tuple] = []
    callout = False
    for index, line in enumerate(note.lines):
        callout = line.startswith(">") and (callout or index in note.callouts)
        if index in heads:
            path = [h for h in path if h[1] < heads[index][1]] + [heads[index]]
        elif not callout and note.is_text(index):
            section = sections.get(source[index])
            at_home = section is not None and path and hashi_link.comparable(path[-1][2]) == hashi_link.comparable(section)
            if not at_home and any(source[h[0]] in placed for h in path):
                return True
    return False


def fits(content: str, entries: list[tuple[dict, Place | None]]) -> bool:
    """Whether every entry lands as it was meant when Hashi applies ``entries`` in this order to the note ``content``.

    Each entry comes with the place that was chosen for it here, or None for an anchor from elsewhere. A chosen anchor
    is found at its place, also in the note the earlier entries left; what is written there can be seen; nothing but
    its own entries stands under a heading that was written there.
    """
    text = content
    source = [-1] * len(content.split("\n"))               # per line the entry that wrote it, -1 for the note itself
    origin = list(range(len(source)))                       # per line its line in the note
    for number, (action, place) in enumerate(entries):
        done = hashi_link.apply(text, action)
        if place and (done.kind == hashi_link.FAILED or done.anchor is not None and origin[done.anchor] != place.at):
            return False
        if done.kind == hashi_link.APPLIED:
            source[done.at:done.at] = [number] * done.count
            origin[done.at:done.at] = [-1] * done.count
        text = done.text
    note = read(text)
    sections = {number: action["new_section"] for number, (action, _place) in enumerate(entries) if action.get("new_section")}
    if _taken_over(note, source, sections, {number for number in sections if entries[number][1]}):
        return False
    # Last, because it costs the most: up to 256 readings of the note.
    return not hides(note.lines, [i for i, number in enumerate(source) if number >= 0 and entries[number][1]])


def _put(action: dict, place: Place) -> None:
    action["anchor"], action["placement"] = place.anchor(), place.placement or action.get("placement") or "after"


def place_entries(
    content: str, entries: list[dict], footers: Collection[str], editable: Collection[str], template: bool = False,
) -> int:
    """Give the link_to_moc actions ``entries`` their anchors in the note ``content``. Returns how many got one.

    ``entries`` are all entries of one set for this MOC, in the order Hashi runs them. One with an anchor keeps it.
    The entries without a section are placed first, and stay there: a section gives way to them, never the reverse.
    """
    def trial(waiting: list[dict], place: Place, missing: bool) -> list[tuple[dict, Place | None]]:
        """The set with ``waiting`` at ``place``; ``missing``: as if the headings of their sections were gone."""
        ids, found = {id(action) for action in waiting}, []
        for action in entries:
            copy = {"line_to_add": _STAND_IN, **action}
            if id(action) in ids:
                _put(copy, place)
                if missing and copy.get("new_section"):
                    copy["new_section"] += _STAND_IN
            found.append((copy, place if id(action) in ids else None))
        return found

    def settle(section: bool, places: Iterator[Place]) -> int:
        """Give the entries of this kind that have no anchor the first place at which the whole set fits."""
        waiting = [a for a in entries if bool(a.get("new_section")) == section and not a["anchor"].get("value")
                   and a["anchor"].get("type") in ("callout", "line")]
        for place in places if waiting else ():
            # A section whose heading exists needs no anchor. It keeps one for the case that the heading is gone by
            # then, so the place must hold for a heading that is missing too.
            # Without a section among them the second trial is the first one again.
            if fits(content, trial(waiting, place, False)) and (not section or fits(content, trial(waiting, place, True))):
                for action in waiting:
                    _put(action, place)
                return len(waiting)
        return 0

    return (settle(False, entry_places(content, footers, editable, template))
            + settle(True, section_places(content, footers, template)))


def section_place(content: str, footers: Collection[str], template: bool = False) -> dict | None:
    """The anchor and placement for a new section that is the only entry for the note, None when no place is safe."""
    entry = {"anchor": {"type": "callout", "value": None}, "placement": "before", "new_section": "\ue000"}  # no note has it
    place_entries(content, [entry], footers, (), template)
    return entry["anchor"]["value"] and {**entry["anchor"], "placement": entry["placement"]}
