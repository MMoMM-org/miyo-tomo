# version: 0.4.0
"""instructions_diff_left_out.py — settle the left-out records against what was approved.

The renderer records every approved change it left out or made another way in
`tomo.left_out` (spec 052). The audit must accept exactly these gaps: a record
settles one expected change, named by kind, note and field. A gap without a
record and a record without an expected change both stay a mismatch, because
either one means that the set and its account of itself disagree.

Design notes: docs/tomo/scripts/lib/instructions_diff_left_out.md
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from lib import left_out
from lib import relationship_lines as rl
from lib.instructions_diff_expected import group_id
from lib.instructions_diff_keys import _parse_supporting_items, _stem
from lib.profile_conventions import Conventions, resolve_conventions
from lib.render_source_actions import _marker_to_anchor_value
from lib.vault_paths import path_key

_PROFILES_DIR = Path(__file__).resolve().parent.parent.parent / "profiles"


def same_path(path: str | None) -> Callable[[str], bool]:
    return lambda note: path_key(note) == path_key(path or "")


def same_name(name: str | None) -> Callable[[str], bool]:
    """For a note the approved document names without its folder."""
    return lambda note: path_key(_stem(note)) == path_key(_stem(name))


def markers_of(instrs: dict) -> Conventions:
    """The relationship markers the set was rendered with: the profile's, unless the set names its own."""
    found = resolve_conventions(profile_override=instrs.get("profile"), profiles_dir=_PROFILES_DIR)
    own = (instrs.get("tomo") or {}).get("relationship_markers")
    return replace(found, parent_marker=own["parent"], peer_marker=own["peer"]) if own else found


class LeftOutRecords:
    """The records of one set. Each can be taken once."""

    def __init__(self, instrs: dict):
        self._actions = instrs.get("actions") or []
        self._open = list((instrs.get("tomo") or {}).get("left_out") or [])
        self._replacements: list[dict] = []
        self._taken: Counter = Counter()
        self._claimed: set[int] = set()
        self.total = len(self._open)
        self.problems: list[str] = []
        ids = {a.get("id") for a in self._actions}
        for entry in self._open:
            in_set = entry.get("id") in ids and entry.get("id") is not None
            if in_set and not entry.get("replaced_by") and entry.get("cause") != left_out.MERGED:
                self.problems.append(f"{self._name(entry)} is recorded as left out but stands in the set")

    @staticmethod
    def _name(entry: dict) -> str:
        return f"{entry.get('kind')} {entry.get('note')} [{entry.get('cause')}]"

    @staticmethod
    def _key(entry: dict) -> tuple:
        return entry["kind"], path_key(_stem(entry["note"])), entry.get("field")

    def take_up_to(self, limit: int, kind: str, name: str, field: str) -> list[dict]:
        """Use up records of this change until ``limit`` of them were taken in all; those taken now."""
        key, found = (kind, path_key(_stem(name)), field), []
        while self._taken[key] < limit and (entry := self.take(kind, same_name(name), field)):
            found.append(entry)
        return found

    def take(self, kind: str, on_note: Callable[[str], bool], *fields: str | None) -> dict | None:
        """Use up the first record of this kind, note and one of ``fields`` (none given: any field)."""
        for index, entry in enumerate(self._open):
            if entry.get("kind") != kind or not on_note(entry.get("note") or ""):
                continue
            if fields and entry.get("field") not in fields:
                continue
            del self._open[index]
            self._taken[self._key(entry)] += 1
            if entry.get("cause") == left_out.MERGED:
                self._require_survivor(entry)
            elif entry.get("replaced_by"):
                self._replacements.append(entry)
            return entry
        return None

    def claim(self, action: dict) -> None:
        """``action`` answers for an approved change of its own, so it cannot replace another one."""
        self._claimed.add(id(action))

    def _on_note(self, kind: str, note: str) -> list[dict]:
        return [a for a in self._actions
                if a.get("action") == kind and same_path(note)(left_out.change_of(a)[0])]

    def _require_survivor(self, entry: dict) -> None:
        kind = entry.get("replaced_by") or entry["kind"]
        found = [a for a in (self._on_note(kind, entry["note"]) if kind in left_out.KINDS else [])
                 if a.get("id") == entry.get("merged_into")]
        if kind == entry["kind"]:
            found = [a for a in found if left_out.change_of(a)[1] == entry.get("field")]
        if not found:
            self.problems.append(f"{self._name(entry)}: no {kind} in the set makes this change")

    def expect_replacements(self, counts: dict[str, int]) -> None:
        """Add to ``counts`` the action that took the place of each replaced change.

        An insert must check for the marker of the line it replaces: another one on the same note is another
        change.
        """
        while self._replacements:
            entry = self._replacements.pop(0)
            kind = entry["replaced_by"]
            found = [a for a in (self._on_note(kind, entry["note"]) if kind in left_out.KINDS else [])
                     if id(a) not in self._claimed
                     and (kind != "insert_under_marker" or a.get("expected_absent_marker") == entry.get("field"))]
            if found:
                self.claim(found[0])
                counts[kind] = counts.get(kind, 0) + 1
            elif self.take(kind, same_path(entry["note"])) is None:
                self.problems.append(f"{self._name(entry)}: its replacement {kind} is not in the set")

    def close(self) -> list[str]:
        """Every disagreement, once all expected changes had their turn."""
        return self.problems + [f"{self._name(e)} was never expected" for e in self._open]

    def note(self) -> str:
        return (f"{self.total} change(s) left out or made another way on purpose — excluded from "
                "expected coverage")


def without_dropped_sources(parsed: dict, dropped: list[dict]) -> tuple[dict, list[str]]:
    """The approved document without the items whose source could not be confirmed, and unmatched records.

    The renderer drops such an item before it builds anything, so the expectation must be derived without it
    too: a daily entry of the same source, for example, then owes the deletion the item would have owed.
    """
    items = list(parsed.get("confirmed_items") or [])
    unmatched: list[str] = []
    for record in dropped:
        key = [record.get(k) or "" for k in ("id", "source_path", "item_key")]
        index = next((i for i, item in enumerate(items)
                      if [item.get(k) or "" for k in ("id", "source_path", "item_key")] == key), None)
        if index is None:
            unmatched.append(f"dropped source {record.get('id')} was never expected")
        else:
            del items[index]
    return {**parsed, "confirmed_items": items}, unmatched


def _is_day(entry: dict) -> Callable[[str], bool]:
    if entry.get("daily_note_path"):
        return same_path(entry["daily_note_path"].removesuffix(".md") + ".md")
    return same_name(entry.get("date"))


def subtract_left_out(expected: dict, records: LeftOutRecords) -> None:
    """Take the recorded trackers and MOC entries out of the expected tallies."""
    for entry in [e for e in expected["expected_daily"] if e["kind"] == "update_tracker"]:
        if records.take("update_tracker", _is_day(entry), entry.get("field")):
            expected["expected_daily"].remove(entry)
            expected["counts"]["update_tracker"] -= 1
    # The entry of a move that a guard withheld is no longer expected, but can still have its own record.
    for moc, title in expected.get("withheld_links") or []:
        records.take("link_to_moc", same_name(moc), title)
    for moc, title in expected.get("unclear_members") or []:
        if not records.take("link_to_moc", same_name(moc), title):
            records.problems.append(f"link_to_moc {moc}: a member that was not clear has no record")
    for name in expected.get("unclear_sources") or []:
        if not records.take(left_out.FORCE_ATOMIC, same_name(name)):
            records.problems.append(f"Force Atomic Note for {name}: a source that was not clear has no record")
    for info in expected["by_item"].values():
        for moc in list(info["expected_links"]):
            if records.take("link_to_moc", same_name(moc), info["title"]):
                info["expected_links"].remove(moc)
                expected["counts"]["link_to_moc"] -= 1


def stands_in(lines: list[dict], title: str, marker: str) -> bool:
    """Whether a built line of ``marker`` links to ``title``, in whatever spelling the user gave that link."""
    return any(rl.names_one_of(title, rl.links_on(line.get("line") or "", marker)) for line in lines)


def explains_gap(entry: dict) -> bool:
    """Whether the record can say why a line lacks a MOC.

    A change merged into a line stands in that line. When a part of a line is left out, the rest is in the set.
    """
    return entry.get("cause") not in (left_out.MERGED, left_out.PART_LEFT_OUT) or bool(entry.get("replaced_by"))


def settle_member_relationships(
    parsed: dict, instrs: dict, records: LeftOutRecords, markers: Conventions,
) -> list[str]:
    """Use up the records of lines in notes that a new or extended MOC lists, and name the gaps.

    How many lines such a note owes depends on its text, which the audit does not have: at most one per MOC
    and marker. But every new MOC in the set stands in the line it was approved for, or a record says why not.
    Extensions have a check of their own.
    """
    actions = instrs.get("actions") or []
    created = {a.get("title") for a in actions if a.get("action") == "create_moc"}
    # Per note, because the records are taken per note: two MOCs can spell its name differently.
    names_of: dict[str, list[str]] = {}
    for item in parsed.get("confirmed_items") or []:
        if item.get("action") == "extend_moc" or "override_preserve_existing_up" in item:
            for name in dict.fromkeys(_parse_supporting_items(item.get("supporting_items"))):
                names_of.setdefault(path_key(_stem(name)), []).append(name)
    missing = []
    for names in names_of.values():
        member, is_member = names[0], same_name(names[0])
        taken = [entry for marker in (markers.parent_marker, markers.peer_marker)
                 for entry in records.take_up_to(len(names), "add_relationship", member, marker)]
        lines = [a for a in actions
                 if a.get("action") == "add_relationship" and is_member(a.get("target_moc_path") or "")]
        unnamed = [item["title"] for item in parsed.get("confirmed_items") or []
                   if "override_preserve_existing_up" in item and item.get("title") in created
                   and any(is_member(name) for name in _parse_supporting_items(item.get("supporting_items")))
                   and not stands_in(lines, item["title"], markers.peer_marker
                                     if item["override_preserve_existing_up"] else markers.parent_marker)]
        if len(unnamed) > len([entry for entry in taken if explains_gap(entry)]):
            missing.append(f"add_relationship {member} for {', '.join(f'[[{t}]]' for t in unnamed)} [MISSING]")
    return missing


def missing_inserts(parsed: dict, groups: list[dict] | None, instrs: dict, records: LeftOutRecords) -> list[str]:
    """The approved tag-handler groups without their insert and without a record for it, and inserts nobody approved."""
    approved = set(parsed.get("approved_tag_handler_group_ids") or [])
    inserts = [a for a in instrs.get("actions") or []
               if a.get("action") == "insert_under_marker" and not a.get("expected_absent_marker")]
    usable = {group_id(g) for g in groups or [] if g.get("target_path") or not g.get("composed_block")}
    missing = [f"insert_under_marker for {name}: its text is not there any more [MISSING]"
               for name in sorted(approved - usable)]
    for group in groups or []:
        if group_id(group) not in approved & usable:
            continue
        target, text = group.get("target_path") or "", group.get("composed_block")
        anchor = group.get("resolved_anchor")
        change = (target, anchor["value"] if anchor else _marker_to_anchor_value(group.get("marker") or ""))
        found = next((a for a in inserts if left_out.change_of(a) == change and _holds(a, text)), None)
        if found is not None:
            inserts = [a for a in inserts if a is not found]
            records.claim(found)
        elif records.take("insert_under_marker", same_path(target), change[1]) is None:
            missing.append(f"insert_under_marker {target} [MISSING]")
    return missing + [f"insert_under_marker {a.get('target_path')} was never approved" for a in inserts]


def _holds(insert: dict, text: str | None) -> bool:
    """Whether the insert writes the text that was approved. The renderer can put an empty line before it."""
    return bool(text) and (insert.get("content") or "").removeprefix("\n") == text.removeprefix("\n")


def lines_into_withheld_mocs(parsed: dict, clashes: list[dict], instrs: dict, parent_marker: str) -> list[str]:
    """The parent lines of notes that lead to a new MOC the renderer did not create.

    Hashi would write them, and the link would lead to whatever has that name.
    """
    actions = instrs.get("actions") or []
    # A MOC of the same name can be there in its own right.
    there = [a.get("title") or "" for a in actions if a.get("action") == "create_moc"] + [
        _stem(i.get("target_moc")) for i in parsed.get("confirmed_items") or [] if i.get("action") == "extend_moc"]
    names = [d["title"] for c in clashes for d in c.get("dropped") or []
             if d.get("action") == "create_moc" and d.get("title") and not rl.names_one_of(d["title"], there)]
    return [f"{a.get('id')} add_relationship {a.get('target_moc_path')} leads to a MOC that is not created"
            for a in actions if a.get("action") == "add_relationship" and a.get("marker") == parent_marker
            and any(stands_in([a], name, parent_marker) for name in names)]


def missing_trackers(expected: dict, instrs: dict) -> list[str]:
    """The expected trackers no action sets. Equal counts do not show that they are the same ones."""
    found = [(a.get("date"), a.get("field")) for a in instrs.get("actions") or []
             if a.get("action") == "update_tracker"]
    missing = []
    for entry in expected["expected_daily"]:
        if entry["kind"] != "update_tracker":
            continue
        change = (entry.get("date"), entry.get("field"))
        if change in found:
            found.remove(change)
        else:
            missing.append(f"update_tracker {change[0]} {change[1]} [MISSING]")
    return missing
