# render_member_lines.py — take back the lines built for the members of a new MOC that is not created.
# version: 0.1.0
"""Which relationship line of an existing note was built for which new MOC (spec 052 T2.4, ADR-4).

An approved MOC gives each of its members an ``up::`` line and moves the old parent to ``related::``. When a guard
then leaves the MOC out, both have to go: the note would lose its parent to whatever has the MOC's name. The second
line does not name the MOC, and ``related::`` lines of several MOCs are merged into one, so neither can be found from
the action alone. The builders note here what belongs to what; ``withdraw`` uses it.

Pure: no Kado, no clock, no file I/O. The notes stay out of the actions, so nothing has to be stripped before the wire.

Design notes: docs/tomo/scripts/lib/render_member_lines.md
"""
from __future__ import annotations

from lib import left_out
from lib.vault_paths import path_key


def _joined(marker: str, stems: list[str]) -> str:
    return f"{marker} " + ", ".join(f"[[{s}]]" for s in dict.fromkeys(stems))


class MemberLines:
    """What the builders of one run noted about their relationship lines."""

    def __init__(self) -> None:
        self._moc_of: dict[str, str] = {}
        self._merged: dict[str, tuple[list[str], list[tuple[str, str]]]] = {}

    def add(self, actions: list[dict], destination: str) -> None:
        """``actions`` were built for a member of the new MOC at ``destination``."""
        self._moc_of.update((a["id"], path_key(destination)) for a in actions)

    def add_merged(self, action_id: str, existing: list[str], parts: list[tuple[str, str]]) -> None:
        """The line of ``action_id`` holds ``existing`` and then ``parts``: (id it was built under, link target)."""
        self._merged[action_id] = (existing, parts)

    def withdraw(self, actions: list[dict], left_out_changes: list[dict]) -> list[dict]:
        """``actions`` without the lines of the new MOCs that are not in it; each gets its record.

        A merged line keeps the parts of the others. When its text is no longer the one that was merged, it goes
        as a whole.
        """
        made = {path_key(a.get("destination") or "") for a in actions if a.get("action") == "create_moc"}
        lost = {action_id for action_id, moc in self._moc_of.items() if moc not in made}
        kept: list[dict] = []
        for action in actions:
            existing, parts = self._merged.get(action.get("id"), ([], [(action.get("id"), "")]))
            staying = [part for part in parts if part[0] not in lost]
            if action.get("action") != "add_relationship" or len(staying) == len(parts):
                kept.append(action)
                continue
            marker = action["marker"]
            whole = _joined(marker, existing + [stem for _, stem in parts])
            rest = _joined(marker, existing + [stem for _, stem in staying])
            if staying and action["line"] == whole:
                kept.append({**action, "line": rest})
                if rest != whole:
                    # Without an id: the action that had it is still in the set.
                    left_out_changes.append(left_out.record(
                        "add_relationship", action["target_moc_path"], marker, left_out.PART_LEFT_OUT, None))
            else:
                left_out_changes.append(left_out.from_action(action, left_out.DEPENDENCY_LEFT_OUT))
        return kept
