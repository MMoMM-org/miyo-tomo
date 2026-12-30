# garden_relationship_lines.py — the garden-audit fixes that meet on one relationship line.
# version: 0.2.1
"""One action for everything approved on a note's parent line in a garden-audit report (spec 052 T3.2).

A report can hold several findings for one line: a broken parent, a note without a MOC, a dead link. Hashi replaces
the line as a whole, so separate actions would overwrite each other or be refused. Only a fix that adds a parent
needs the line; then the others that change the same line join it. Without one, ``remove_up_link`` and
``resolve_dead_link`` stay: they name one link and overwrite nothing.

Reads notes through ``NoteTexts``; no clock, no file I/O.

Design notes: docs/tomo/scripts/lib/garden_relationship_lines.md
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from lib import left_out
from lib import relationship_lines as rl
from lib.hashi_anchor import frontmatter_close
from lib.relationship_producers import LINE, NoteTexts, Relationships, account, links_after

_HASHI_MARKER = "up::"                      # removeUpLink.ts knows no other
CAUSE_OTHER_MARKER = "other-marker"         # made as add_relationship, because remove_up_link would find no line
CAUSE_NO_USABLE_LINK = "no-usable-link"     # the name of the new parent cannot be a link
_NEW_TARGET_RE = re.compile(r"!?\[\[([^\]|]+)(?:\|[^\]]*)?\]\]")       # resolveDeadLink.ts extractNewTarget


@dataclass
class _Note:
    parents: list[tuple[dict, list[str], str]] = field(default_factory=list)    # stand-in, new parents, broken one
    removals: list[dict] = field(default_factory=list)
    dead: list[dict] = field(default_factory=list)


def _names(target: str, text: str) -> bool:
    """Whether Hashi's resolve_dead_link would find ``target`` in ``text``."""
    return re.search(rf"\[\[{re.escape(target)}(?:\|[^\]]*)?\]\]", text) is not None


def _new_target(replace: str) -> str:
    """What Hashi's resolve_dead_link points the link to: ``replace`` without its brackets and display text."""
    found = _NEW_TARGET_RE.fullmatch(replace)
    return found[1] if found else replace


class GardenLines:
    """The fixes of one report that can meet on a parent line."""

    def __init__(self, kado_client, relationships: Relationships) -> None:
        self._texts = NoteTexts(kado_client)
        self._rel = relationships
        self._notes: dict[str, _Note] = {}
        self._without_link: list[dict] = []

    def _on(self, path: str) -> _Note:
        return self._notes.setdefault(path, _Note())

    def add_parents(self, action_id: str, path: str, links: list[str], broken: str = "") -> dict:
        """Note new parents for the note at ``path``, in the place of ``broken`` if given. Returns a stand-in.

        When there is none in ``links``, or one that cannot be a link, the fix is left out and ``broken`` stays.
        """
        stand_in = {"id": action_id, "action": LINE, "target_moc_path": path, "marker": self._rel.parent_marker}
        if links and all(rl.is_link(link) for link in links):
            self._on(path).parents.append((stand_in, links, broken))
        else:
            self._without_link.append(stand_in)
        return stand_in

    def note_removal(self, action: dict) -> None:
        self._on(action["path"]).removals.append(action)

    def note_dead_link(self, action: dict) -> None:
        self._on(action["path"]).dead.append(action)

    def settle(self, actions: list[dict], left_out_changes: list[dict]) -> list[dict]:
        """``actions`` with the built lines in place of the stand-ins and of the fixes that joined them."""
        ready: dict[str, dict | None] = dict.fromkeys(s["id"] for s in self._without_link)
        left_out_changes += [left_out.from_action(s, CAUSE_NO_USABLE_LINK) for s in self._without_link]
        for path, asked in self._notes.items():
            if asked.parents or (asked.removals and self._rel.parent_marker != _HASHI_MARKER):
                ready.update(self._settle_note(path, asked, left_out_changes))
        return [built for a in actions if (built := ready.get(a["id"], a)) is not None]

    def _settle_note(self, path: str, asked: _Note, records: list[dict]) -> dict[str, dict | None]:
        """The new action, or None, per id of an action that does not stay as it is."""
        marker = self._rel.parent_marker
        text = self._texts.read(path)
        old = [] if text is None else rl.links_on(text, marker)
        cuts = list(dict.fromkeys([b for _s, _l, b in asked.parents if b] + [r["link"] for r in asked.removals]))
        # A dead link that is also the broken parent goes with it; no text of it stays.
        met = [d for d in asked.dead if any(rl.is_dead(link, d["target"]) for link in old)]
        resolve = {d["target"]: _new_target(d["replace"]) for d in met
                   if not any(rl.same_target(d["target"], cut) for cut in cuts)}
        ids = [s["id"] for s, _l, _b in asked.parents] or [r["id"] for r in asked.removals]
        action, cause = rl.build(
            text, path, marker, add=[link for _s, links, _b in asked.parents for link in links], remove=cuts,
            resolve=resolve, config=self._rel.config, next_id=lambda: ids[0])
        if action and any(_names(d["target"], action.get("line") or "") for d in asked.dead):
            # Hashi resolves it first; this line would write the dead link back.
            action, cause = None, rl.CAUSE_LINE_UNCLEAR
        after = links_after(text, marker, action, cause)
        records += account(path, marker, action, cause, [
            (s["id"], all(rl.names_one_of(link, after) for link in links)) for s, links, _b in asked.parents])

        ready: dict[str, dict | None] = dict.fromkeys(ids)
        if action:
            ready[action["id"]] = action
        settled = action is not None or cause in (rl.CAUSE_NO_CHANGE, rl.CAUSE_SINGLE_LINK_ONLY)
        if settled or marker != _HASHI_MARKER:
            for removal in asked.removals:
                ready.setdefault(removal["id"], None)
                records.append(self._removed(removal, action, None if settled else cause))
        for dead in met if action else []:
            if not self._stands_elsewhere(text, dead["target"]):
                ready[dead["id"]] = None
                records.append(left_out.from_action(dead, left_out.MERGED, action["action"], action["id"]))
        return ready

    @staticmethod
    def _removed(removal: dict, action: dict | None, cause: str | None) -> dict:
        if action is None:
            return left_out.from_action(removal, cause or left_out.NO_CHANGE)
        if action["id"] == removal["id"]:
            return left_out.from_action(removal, CAUSE_OTHER_MARKER, action["action"])
        return left_out.from_action(removal, left_out.MERGED, action["action"], action["id"])

    def _stands_elsewhere(self, text: str, target: str) -> bool:
        """Whether resolve_dead_link still has something to do in the note's body outside the marker line."""
        lines = text.split("\n")
        at = rl.line_index(text, self._rel.parent_marker)
        return _names(target, "\n".join(lines[frontmatter_close(lines) + 1:at] + lines[at + 1:]))
