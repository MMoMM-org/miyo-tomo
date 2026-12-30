# render_new_sections.py — the MOC entries of one new section, under one heading in the readable file.
# version: 0.3.0
"""Shows a new section once and its entries below it, as they stand in the MOC afterwards (spec 052 ADR-4).

Every note has an action of its own, and Hashi finds or writes the heading for each. A user who works through
``instructions.md`` by hand needs the place described once, and the lines to add below it. Hashi ticks an action
between its ``### <id>`` heading and the next heading of level three or deeper, so every entry keeps both, and the
section's own heading carries no checkbox.

Pure: no Kado, no clock, no file I/O.

Design notes: docs/tomo/scripts/lib/render_new_sections.md
"""
from __future__ import annotations

import re

from lib.render_helpers import code_span
from lib.vault_paths import path_key

_CLOSING_MARKS_RE = re.compile(r"\s+#+$")


def _section_key(action: dict) -> tuple[str, str]:
    """Actions with one key end up under one heading: Hashi's comparison in its ``sectionPlacement.ts``."""
    text = _CLOSING_MARKS_RE.sub("", action["new_section"].strip()).strip().lower()
    return path_key(action.get("target_moc_path") or action.get("target_moc") or ""), text


def end_of_moc(anchor: dict) -> str:
    """The words for a `block` anchor. `new_section_place` names the end of the MOC so, and nothing else does."""
    first, *rest = map(code_span, anchor["value"].split("\n"))
    return f"the last line{'s' if rest else ''} of the MOC ({' to '.join([first, *rest[-1:]])})"


def _place(action: dict) -> str:
    anchor = action.get("anchor") or {}
    if not anchor.get("value"):
        return "where it fits"
    side = "before" if action.get("placement") == "before" else "after"
    if anchor.get("type") == "block":
        return f"immediately {side} {end_of_moc(anchor)}"
    return f"immediately {side} the {anchor.get('type') or 'callout'} {code_span(anchor['value'])}"


def _section_heading(first: dict) -> str:
    """The heading and the place, from the entry that writes the section when it is missing."""
    moc, section = first.get("target_moc") or "", first["new_section"]
    lines = [f"### Section {code_span(section)} in [[{moc}]]", f"- **Target:** [[{moc}]]"]
    if first.get("target_moc_path"):
        lines.append(f"- **Path:** `{first['target_moc_path']}`")
    lines += [
        f"- **If the MOC has a heading {code_span(section)}** (any level, upper or lower case), use it: add each line "
        "below after the last list item directly under that heading, or right under the heading when there is no list.",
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
        f"- **Add this line:** `{action.get('line_to_add', '')}`",
    ])
