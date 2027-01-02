# version: 0.1.2
"""connect_items_kit.py — the Okonomiyaki note, its MOCs and its picks, for the tests of spec 053 T2.4.

Everything is synthetic. MOCs are read with the real ``connect_moc.look`` from a fake vault, and sets are applied with
``hashi_stand_in``.
"""
from __future__ import annotations

import copy
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tomo" / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

import hashi_stand_in as hashi  # noqa: E402
from lib import connect_items, connect_moc, connect_picks, set_check  # noqa: E402
from lib.connect_build import Note  # noqa: E402
from lib.connect_related import Candidate  # noqa: E402
from lib.relationship_producers import relationships_of  # noqa: E402
from lib.vault_paths import nfc_lower  # noqa: E402
from note_fake_vault import NoteFakeVault  # noqa: E402

PATH = "Recipes/Okonomiyaki.md"
FOOD, COOKING, JAPAN = "Maps/Food (MOC).md", "Maps/Cooking (MOC).md", "Maps/Japan (MOC).md"
RAMEN, DASHI, PIZZA, UDON = (f"Recipes/{name}.md" for name in ("Ramen", "Dashi", "Pizza", "Udon"))
PLAIN = "Recipes/Plain.md"                       # a parent that is no MOC
EDITABLE = ("blocks", "connect", "anchor")

NOTE = """---
tags: [recipe]
---
# Okonomiyaki

> [!connect] Your way around
> up:: [[Food (MOC)]]

A pancake.

## Steps

Fry it.
"""
MOCS = {
    FOOD: "# Food\n\n## Dishes\n- [[Pizza]]\n\n## Drinks\n- [[Tea]]\n",
    COOKING: "# Cooking\n\n## Japan\n- [[Dashi]]\n- [[Ramen]]\n\n## Italy\n- [[Pizza]]\n",
    JAPAN: "# Japan\n\n## Recipes\n- [[Ramen]]\n",
}
PICKS = {
    "moc": {"name": "Cooking (MOC)", "reason": "A recipe."}, "moc_by": "tomo",
    "runners_up": [{"name": "Japan (MOC)", "reason": "From Osaka."}],
    "current_parent_fits": False, "replaces": None,
    "sections": [{"moc": "Cooking (MOC)", "heading": "Japan"}, {"moc": "Food (MOC)", "heading": "Dishes"}],
    "related": [{"path": RAMEN, "reason": "Also from Japan.", "by": "tomo"},
                {"path": DASHI, "reason": "Used in it.", "by": "tomo"}],
    "tags": [{"tag": "topic/cooking/japan", "reason": "The topic.", "by": "tomo"}],
    "place_heading": {},
}
PREFIXES = [{"name": "topic", "wildcard": True, "proposable": True, "known_values": []},
            {"name": "status", "wildcard": False, "proposable": True, "known_values": ["done"]}]


class Vault(NoteFakeVault):
    def __init__(self, files, graph):
        super().__init__(files)
        self.links = graph

    def graph(self, operation, path, limit=None):
        return [{"path": target} for target in self.links.get(path, ())]


def picks(**changes) -> dict:
    return {**copy.deepcopy(PICKS), **changes}


def moc_pick(name, **changes) -> dict:
    return picks(moc={"name": name, "reason": "It fits."}, **changes)


@dataclass
class Bench:
    """One run: the vault as it is now, the picks, and items.json."""
    note: str = NOTE
    mocs: dict = field(default_factory=lambda: dict(MOCS))
    graph: dict = field(default_factory=dict)            # MOC path: paths it links to
    picks: object = field(default_factory=picks)
    multi: dict = field(default_factory=lambda: {"parent": True, "peer": True})
    position: str = "connect_callout"
    counts: dict = field(default_factory=dict)           # path: notes of that name
    unknown: set = field(default_factory=set)            # MOCs whose links Kado does not know
    missing: set = field(default_factory=set)            # notes that are gone
    excluded: set = field(default_factory=set)
    links_unknown: bool = False                          # Kado gave no answer for the links of the note
    found_in: str = COOKING
    candidates: list = field(default_factory=lambda: [
        Candidate(RAMEN, "section", "Japan", ""), Candidate(DASHI, "section", "Japan", ""),
        Candidate(PIZZA, "tag", "topic/food", ""), Candidate(UDON, "tag", "topic/food", "")])
    doc: dict = field(default_factory=lambda: {"items": []})

    def resolve(self, target):
        every = [*MOCS, RAMEN, DASHI, PIZZA, UDON, PLAIN, PATH]
        wanted = nfc_lower(target)
        return next((p for p in every if wanted in (nfc_lower(p[:-3]), nfc_lower(p[:-3].rsplit("/", 1)[-1]))), None)

    def offer(self):
        inventory = {path: {"up_target": None, "excluded": path in self.excluded} for path in MOCS}
        known = connect_moc.Known(
            note=PATH, count=self.counts.get(PATH, 1), inventory=inventory,
            mocs=[{"name": path[5:-3], "path": path} for path in MOCS if path not in self.excluded])
        vault = Vault({**self.mocs}, self.graph)
        mocs, problems = {}, {}
        name = connect_picks.moc_name(self.picks)
        parents = [path for path in MOCS if f"[[{path[5:-3]}" in self.note]
        for asked in [*([{"name": name}] if name else []), *({"path": path} for path in parents)]:
            moc, problem = connect_moc.look(vault, known, **asked)
            if problem:
                problems[next(iter(asked.values()))] = problem
            else:
                mocs[moc.path] = moc if moc.path not in self.unknown else connect_moc.Moc(
                    moc.path, moc.name, moc.text, None, None, moc.sections)
        notes = [path for path in connect_picks.user_paths(self.picks)
                 if self.resolve(path[:-3]) == path and path not in self.missing]
        gone = [path for path in connect_picks.tomo_paths(self.picks)
                if nfc_lower(path) in {nfc_lower(missing) for missing in self.missing}]
        return connect_picks.Offer(
            known=known, mocs=tuple(mocs.values()), problems=problems, prefixes=PREFIXES, candidates=self.candidates,
            candidates_moc=self.found_in, notes=notes, gone=gone,
            from_moc=self.doc.get("from_moc", {}))

    def now(self):
        block = {role: {"marker": marker, "position": self.position, "multi": self.multi[role], "separator": ", "}
                 for role, marker in (("parent", "up::"), ("peer", "related::"))}
        return Note(text=self.note, frontmatter=hashi.properties(self.note)[0], relationships=relationships_of(block),
                    resolve=self.resolve, count=lambda path: self.counts.get(path, 1), editable=EDITABLE,
                    links_unknown=lambda: self.links_unknown)

    def _kept(self, answer):
        if answer.doc is not None:
            self.doc = copy.deepcopy(answer.doc)
        return answer

    def propose(self):
        return self._kept(connect_items.propose(self.picks, self.offer(), self.now(), self.doc))

    def choose(self, *words):
        return self._kept(connect_items.choose(words, self.picks, self.offer(), self.now(), self.doc))

    def deliver(self):
        return self._kept(connect_items.deliver(self.picks, self.offer(), self.now(), self.doc))

    def items(self, kind=None):
        return [item for item in self.doc["items"] if kind in (None, item["kind"])]

    def item(self, kind):
        found = self.items(kind)
        assert len(found) == 1, (kind, len(found))
        return found[0]

    def edit(self, old, new, moc=None):
        text = self.note if moc is None else self.mocs[moc]
        assert text.count(old) == 1, old
        if moc is None:
            self.note = text.replace(old, new)
        else:
            self.mocs[moc] = text.replace(old, new)

    def apply(self, actions):
        """The files after Hashi has run a set with these actions. The set passes both format checks."""
        actions = [{**action, "id": f"I{n:02d}"} for n, action in enumerate(actions, 1)]
        doc = {"schema_version": "5", "type": "tomo-instructions", "source_suggestions": None,
               "generated": "2027-01-02T10:00:00Z", "profile": None, "tomo_version": "0.0.0",
               "action_count": len(actions), "actions": actions}
        assert set_check.schema_checked() and set_check.set_failures(doc) == []
        run = hashi.apply({PATH: self.note, **self.mocs}, doc)
        assert set(run.outcomes.values()) == {"applied"}, run.outcomes
        return run.files


def run(**changes) -> Bench:
    return Bench(**changes)


def checks(answer) -> list:
    assert answer.status == "refused", answer.status
    return [found["check"] for found in answer.findings]


def notes(source) -> set:
    rows = source.doc["notes"] if isinstance(source, Bench) else source.reasons
    return {(row["note"], row["item"]) for row in rows}
