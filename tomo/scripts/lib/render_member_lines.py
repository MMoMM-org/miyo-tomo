# render_member_lines.py — the relationship lines of the notes that new and extended MOCs list.
# version: 0.4.0
"""Collects what every MOC of a run asks of its members, and builds one action per note and marker (spec 052).

A new or extended MOC becomes the parent of each member, and the old parents move to the peer line (rule 4.2), or it
goes beside the parent (4.5). Several MOCs can list one note, so nothing can be built before all have asked. When a
guard then leaves a new MOC out, its lines have to go: the note would lose its parent to whatever has the MOC's name.
``withdraw`` builds the lines of such a note again from what the other MOCs ask, from the same text.

An old parent is never dropped: if it finds no place on the peer line, the parent line stays as it is. The action for
the parent line depends on the one that writes the old parent to the peer line, so the same holds while Hashi applies.

Reads notes through ``NoteTexts``; no clock, no file I/O. What is noted here stays out of the actions, so nothing has
to be stripped before the wire.

Design notes: docs/tomo/scripts/lib/render_member_lines.md
"""
from __future__ import annotations

from dataclasses import dataclass, field

from lib import action_dependencies, left_out
from lib import relationship_lines as rl
from lib.relationship_producers import (
    CAUSE_PARENT_CANNOT_MOVE,
    LINE,
    NoteTexts,
    Relationships,
    account,
    links_after,
    relationships_of,
)
from lib.render_emit import _next_id
from lib.vault_paths import path_key


@dataclass
class _Ask:
    """One MOC's wish for one member."""

    moc: str
    beside: bool                    # rule 4.5: the MOC becomes a peer, the parent stays
    place: str | None               # of a MOC the set creates; None for one that is in the vault
    parent_id: str | None = None    # ids of the actions this wish needs on each line, None where it needs none
    peer_id: str | None = None

    @property
    def satisfied(self) -> bool:
        return self.parent_id is None and self.peer_id is None


@dataclass
class _Lines:
    """What was built for one note: the action per marker, and the records of everything not openly in one."""

    actions: dict[str, dict] = field(default_factory=dict)
    records: list[dict] = field(default_factory=list)


class MemberLines:
    """The relationship lines of the members of one run."""

    def __init__(self, kado_client=None, relationships: Relationships | None = None) -> None:
        self._texts = NoteTexts(kado_client)
        self._rel = relationships or relationships_of(None)
        self._asks: dict[str, list[_Ask]] = {}
        self._built: dict[str, _Lines] = {}
        self._moc_ids: dict[str, str] = {}

    @property
    def parent_marker(self) -> str:
        return self._rel.parent_marker

    def ask(self, note: str, moc: str, beside: bool, counter: list[int], place: str | None = None) -> list[dict]:
        """Note that ``moc`` lists the member at ``note``. Returns what stands in the action list until ``settle``.

        Empty when the MOC is the note's parent already.
        """
        text = self._texts.read(note)
        parents = [] if text is None else rl.links_on(text, self._rel.parent_marker)
        ask = _Ask(moc, beside, path_key(place) if place else None)
        stand_ins = []
        if not (parents and rl.names_one_of(moc, parents[:1])):
            # The peer line first: the parent line can depend on it, and Hashi runs the smaller id first.
            if beside or parents:
                ask.peer_id = _next_id(counter)
                stand_ins.append(self._stand_in(ask.peer_id, note, self._rel.peer_marker))
            if not beside:
                ask.parent_id = _next_id(counter)
                stand_ins.append(self._stand_in(ask.parent_id, note, self._rel.parent_marker))
        self._asks.setdefault(note, []).append(ask)
        return stand_ins

    @staticmethod
    def _stand_in(action_id: str, note: str, marker: str) -> dict:
        return {"id": action_id, "action": LINE, "target_moc_path": note, "marker": marker}

    def settle(self, actions: list[dict], left_out_changes: list[dict]) -> list[dict]:
        """``actions`` with the built lines in the place of what ``ask`` returned. Call it when all have asked."""
        self._moc_ids = {path_key(a["destination"]): a["id"] for a in actions if a.get("action") == "create_moc"}
        ready, stand_ins = {}, set()
        for note, asks in self._asks.items():
            lines = self._built[note] = self._build(note, asks)
            left_out_changes += lines.records
            ready.update((a["id"], a) for a in lines.actions.values())
            stand_ins.update(i for ask in asks for i in (ask.parent_id, ask.peer_id) if i)
        # Copies: `withdraw` compares what is in the set then with what was built here.
        return [dict(ready[a["id"]]) if a["id"] in ready else a
                for a in actions if a["id"] in ready or a["id"] not in stand_ins]

    def _build(self, note: str, asks: list[_Ask]) -> _Lines:
        parent_marker, peer_marker = self._rel.parent_marker, self._rel.peer_marker
        text = self._texts.read(note)
        old = [] if text is None else rl.links_on(text, parent_marker)
        lines = _Lines(records=[left_out.record(LINE, note, parent_marker, rl.CAUSE_NO_CHANGE, None)
                                for ask in asks if ask.satisfied])
        joining = [ask for ask in asks if ask.parent_id]
        moves: list[str] = []
        parent, cause, after = None, None, []
        if joining:
            # A MOC that is the parent already comes first, so it is the one that stays where only one is allowed.
            present = [ask.moc for ask in asks if ask.satisfied and not ask.beside]
            parent, cause = rl.build(
                text, note, parent_marker, replace_all=present + [ask.moc for ask in joining],
                config=self._rel.config, next_id=lambda: joining[0].parent_id)
            after = links_after(text, parent_marker, parent, cause)
            if any(rl.names_one_of(ask.moc, after) for ask in joining):
                moves = [link for link in old if not rl.names_one_of(link, after)]
            else:
                parent = None

        peer, peer_cause, peers = self._build_peers(note, asks, moves)
        if moves and not all(rl.names_one_of(link, peers) for link in moves):
            lines.records += [left_out.record(LINE, note, parent_marker, CAUSE_PARENT_CANNOT_MOVE, ask.parent_id)
                              for ask in joining]
            lines.records += [left_out.record(LINE, note, peer_marker, peer_cause, ask.peer_id) for ask in joining]
            parent, moves, joining = None, [], []
            peer, peer_cause, peers = self._build_peers(note, asks, moves)
        if parent and peer and not all(rl.names_one_of(link, rl.links_on(text, peer_marker)) for link in moves):
            # A line with a displaced parent exists, so `parent` is an add_relationship. No peer kind runs later.
            parent["depends_on"] = [peer["id"]]
        lines.records += account(note, parent_marker, parent, cause, [
            (ask.parent_id, rl.names_one_of(ask.moc, after)) for ask in joining])
        lines.records += account(note, peer_marker, peer, peer_cause, [
            (ask.peer_id, not ask.beside or rl.names_one_of(ask.moc, peers))
            for ask in asks if ask.peer_id and (ask.beside or moves)])
        lines.actions = {m: a for m, a in ((parent_marker, parent), (peer_marker, peer)) if a}
        return lines

    def _build_peers(self, note: str, asks: list[_Ask], moves: list[str]):
        """The peer line with ``moves`` and every MOC that goes beside the parent: (action, cause, its links)."""
        links, ids, moved = [], [], False
        for ask in asks:
            if ask.beside and ask.peer_id:
                links.append(ask.moc)
            elif moves and ask.peer_id:
                links += [] if moved else moves
                moved = True
            else:
                continue
            ids.append(ask.peer_id)
        if not links:
            return None, None, []
        text, marker = self._texts.read(note), self._rel.peer_marker
        action, cause = rl.build(text, note, marker, add=links, config=self._rel.config, next_id=lambda: ids[0])
        return action, cause, links_after(text, marker, action, cause)

    def withdraw(self, actions: list[dict], left_out_changes: list[dict]) -> list[dict]:
        """``actions`` without what the new MOCs that are not in it asked for; each such change gets its record.

        The lines of a note that other MOCs list too are built again without it. When a line is no longer the one
        that was built, a later step changed it, and the note's lines go as a whole.
        """
        made = {path_key(a.get("destination") or "") for a in actions if a.get("action") == "create_moc"}
        for note, asks in self._asks.items():
            staying = [ask for ask in asks if ask.place is None or ask.place in made]
            if len(staying) == len(asks):
                continue
            before = self._built[note]
            ids = {a["id"]: marker for marker, a in before.actions.items()}
            present = {ids[a["id"]]: a for a in actions if a.get("id") in ids}
            untouched = all(_same_change(present.get(m), a) for m, a in before.actions.items())
            now = self._build(note, staying) if untouched else _Lines()
            gone = {self._moc_ids.get(ask.place) for ask in asks if ask not in staying}
            for marker, action in now.actions.items():
                # What these lines need of each other was decided anew; `ids` are those of the lines before.
                needed = [*action.get("depends_on", []), *(
                    i for i in present.get(marker, {}).get("depends_on") or [] if i not in gone and i not in ids)]
                action.update({"applied": False, **({"depends_on": needed} if needed else {})})
            # A line can appear only now, for example when the peer line has room for the old parent again.
            action_dependencies.annotate(
                [a for a in actions if a.get("action") in action_dependencies.PROVIDER_KINDS] + list(now.actions.values()))

            replaced = {id(r) for r in before.records}
            left_out_changes[:] = [r for r in left_out_changes if id(r) not in replaced] + now.records
            for marker, old in before.actions.items():
                new = now.actions.get(marker)
                if new is None:
                    left_out_changes.append(left_out.record(
                        LINE, note, marker, left_out.DEPENDENCY_LEFT_OUT, old["id"]))
                elif not _same_change(new, {**old, "id": new["id"]}):
                    # Without an id: the action that has it can still be in the set.
                    left_out_changes.append(left_out.record(LINE, note, marker, left_out.PART_LEFT_OUT, None))
            self._asks[note], self._built[note] = staying, now
            actions = _exchange(actions, ids, now.actions)
        return actions


def _same_change(one: dict | None, other: dict) -> bool:
    """Whether two actions write the same; what later steps add for every action does not count."""
    added = ("applied", "depends_on")
    return one is not None and {k: v for k, v in one.items() if k not in added} == \
        {k: v for k, v in other.items() if k not in added}


def _exchange(actions: list[dict], ids: dict[str, str], new: dict[str, dict]) -> list[dict]:
    """``actions`` with each action of ``ids`` (id to marker) replaced by the new one for its marker, or taken out."""
    out, left = [], dict(new)
    for action in actions:
        if action.get("id") not in ids:
            out.append(action)
        elif ids[action["id"]] in left:
            out.append(left.pop(ids[action["id"]]))
    return out + list(left.values())
