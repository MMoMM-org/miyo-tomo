# render_new_sections.py — the MOC entries of one new section, under one heading in the readable file.
# version: 0.6.0
"""Shows a new section once and its entries below it, as they stand in the MOC afterwards (spec 052 ADR-4).

Every note has an action of its own, and Hashi finds or writes the heading for each. A user who works through
``instructions.md`` by hand needs the place described once, and the lines to add below it. Hashi ticks an action
between its ``### <id>`` heading and the next heading of level three or deeper, so every entry keeps both, and the
section's own heading carries no checkbox.

Hashi finds each anchor in the note the earlier entries of the set left, and writes right at it. Two things written
after one line therefore stand in the reverse order. The words for such a place say so, and name the line itself:
"the end of the MOC" is another line once the set has added something there.

Pure: no Kado, no clock, no file I/O.

Design notes: docs/tomo/scripts/lib/render_new_sections.md
"""
from __future__ import annotations

import re
from collections.abc import Sequence

from lib.render_helpers import code_span
from lib.supporting_items import parse_supporting_items
from lib.vault_paths import path_key

_CLOSING_MARKS_RE = re.compile(r"\s+#+$")


def _section_key(action: dict) -> tuple[str, str]:
    """Actions with one key end up under one heading: Hashi's comparison in its ``sectionPlacement.ts``."""
    text = _CLOSING_MARKS_RE.sub("", action["new_section"].strip()).strip().lower()
    return path_key(action.get("target_moc_path") or action.get("target_moc") or ""), text


ABOVE_ADDED = "above anything earlier steps have already added there"


def end_of_moc(anchor: dict) -> str:
    """The words for a `block` anchor. `new_section_place` names the end of the MOC so, and nothing else does."""
    first, *rest = map(code_span, anchor["value"].split("\n"))
    return f"the line{'s' if rest else ''} {' to '.join([first, *rest[-1:]])} that ended the MOC before the steps in this file added anything to it"


def entry_at_lines(anchor: dict, placement: str) -> list[str]:
    """The lines of the readable file that say where an entry without a section goes at a `line` or `block` anchor."""
    block = anchor["type"] == "block"
    those, them = ("those lines", "them") if block and "\n" in anchor["value"] else ("that line", "it")
    found = [f"- **Anchor:** {end_of_moc(anchor) if block else code_span(anchor['value'])} ({anchor['type']}, placement: {placement})"]
    if placement in ("before", "after"):
        found.append(f"- **Open the MOC and find {those}**, then add the line below immediately {placement} {them}"
                     f"{', ' + ABOVE_ADDED if placement == 'after' else ''}.")
    return found


def _place(action: dict) -> str:
    anchor = action.get("anchor") or {}
    if not anchor.get("value"):
        return "where it fits"
    side = "before" if action.get("placement") == "before" else "after"
    named = end_of_moc(anchor) if anchor.get("type") == "block" else f"the {anchor.get('type') or 'callout'} {code_span(anchor['value'])}"
    return f"immediately {side} {named}{', ' + ABOVE_ADDED if side == 'after' else ''}"


def _section_heading(first: dict) -> str:
    """The heading and the place, from the entry that writes the section when it is missing."""
    moc, section = first.get("target_moc") or "", first["new_section"]
    lines = [f"### Section {code_span(section)} in [[{moc}]]", "- **Skip this section** if none of its steps below can be done.",
             f"- **Target:** [[{moc}]]"]
    if first.get("target_moc_path"):
        lines.append(f"- **Path:** {code_span(first['target_moc_path'])}")
    lines += [
        f"- **If the MOC has a heading {code_span(section)}** (any level, upper or lower case), use it: add each line "
        "below after the last list item directly under that heading (and after any indented lines right below that item), "
        "or right under the heading when there is no list.",
        f"- **If it has none**, write {code_span('## ' + section)} {_place(first)}, then a blank line, the lines below, "
        "and another blank line.",
    ]
    return "\n".join(lines)


def with_section_headings(actions: list[dict]) -> list[dict | str]:
    """``actions`` with the entries of each new section together, behind the text that introduces the section."""
    groups: dict[tuple[str, str], list[dict]] = {}
    for action in actions:
        if action.get("new_section"):
            groups.setdefault(_section_key(action), []).append(action)
    parts: list[dict | str] = []
    for action in actions:
        if not action.get("new_section"):
            parts.append(action)
        elif group := groups.pop(_section_key(action), None):
            parts += [_section_heading(group[0]), *group]
    return parts


def section_entry_md(action: dict, heading_prefix: str) -> str:
    """One entry of a new section."""
    return "\n".join([
        f"{heading_prefix}Add link to [[{action.get('target_moc', '')}]] — {action.get('source_note_title', '')}",
        "- [ ] Applied",
        f"- **Section:** {code_span(action['new_section'])} in [[{action.get('target_moc', '')}]], as described above",
        f"- **Add this line:** {code_span(action.get('line_to_add', ''))}",
    ])


def supporting_items_lines(create_moc: dict, moc_links: Sequence[dict]) -> list[str]:
    """The line of a new MOC that names its notes, or none.

    A list holds the members of a proposed MOC by name, and its text links them already. A text holds the ids of
    suggestions, which say nothing to a reader: the notes are those the set really enters into this MOC.
    """
    members = create_moc.get("supporting_items")
    if isinstance(members, list):
        links, promise = [f"[[{name}]]" for name in parse_supporting_items(members)], ""
    else:
        home = path_key(create_moc.get("destination") or "")
        links = [a["line_to_add"].removeprefix("- ") for a in moc_links if members and a["action"] == "link_to_moc"
                 and a.get("target_moc_path") and path_key(a["target_moc_path"]) == home]
        promise = " (a step below adds the link to each of them)"
    return [f"- **Supporting items:** {', '.join(dict.fromkeys(links))}{promise}"] if links else []
