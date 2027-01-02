# version: 0.2.0
"""connect_scene_kit.py — one note, its two MOCs and its neighbours, for the end-to-end test of /connect (spec 053 T3.5).

A ``Scene`` says where the note keeps its parents and its related notes before the run (a ``Spot`` each) and everything else
that varies. It builds the vault and the configuration, drives the commands from ``new`` to ``deliver``, and knows what has to
stand in the note afterwards. What a text holds is read here with rules of its own, not with Tomo's libraries. All data is
synthetic.
"""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))

import connect_vault_kit as kit  # noqa: E402
import hashi_stand_in as hashi  # noqa: E402
from lib import connect_meta as cm, set_check  # noqa: E402

LINK = re.compile(r"\[\[([^\[\]]+)\]\]")
ROLES = ("parent", "peer")
ADD, REPLACE, TAKE, NOTHING = "add", "replace:1", "take", "nothing"
LINE, PROPERTY, NEW_PROPERTY, CALLOUT, HEADING = "line", "property", "new property", "callout", "heading"
HEADINGS = {"parent": "Way up", "peer": "See also"}
TAG = "topic/cooking/japan"


def nfd(path: str) -> str:
    return unicodedata.normalize("NFD", path)


@dataclass(frozen=True)
class Names:
    """The paths of one vault. ``old`` is the MOC that is a parent already, ``plain`` a parent that is no MOC."""
    note: str = "Recipes/Okonomiyaki.md"
    moc: str = "Maps/Cooking (MOC).md"
    old: str = "Maps/Food (MOC).md"
    plain: str = "Recipes/Plain.md"
    new: tuple = ("Recipes/Ramen.md", "Recipes/Dashi.md")            # the related notes of the picks
    there: tuple = ("Recipes/Udon.md", "Recipes/Pizza.md")           # those that are related already
    section: str = "Japan"
    namesakes: tuple = ()                                            # files with the name of another one

    def link(self, path: str) -> str:
        """The link Tomo has to write: the name alone only when no other note has it."""
        name = stem(path)
        taken = [other for other in self.namesakes if stem(other) == name]
        return f"{path.removesuffix('.md')}|{name}" if taken else name


PLAIN = Names()
# Decomposed file names, as macOS can have them, and two names that differ by ß and ss only.
UMLAUT = Names(
    note=nfd("Rezepte/Käsespätzle.md"), moc=nfd("Karten/Küche (MOC).md"), old="Karten/Öfen (MOC).md", plain="Rezepte/Übersicht.md",
    new=("Rezepte/Maße.md", nfd("Rezepte/Brühe.md")), there=("Rezepte/Masse.md", "Rezepte/Jägerschnitzel.md"), section="Österreich")
NAMESAKES = Names(namesakes=("Old/Okonomiyaki.md", "Old/Cooking (MOC).md", "Old/Ramen.md"))


def stem(path: str) -> str:
    return path.rsplit("/", 1)[-1].removesuffix(".md")


@dataclass(frozen=True)
class Spot:
    """Where one relationship stands before the run, and what the user takes."""
    form: str
    multi: bool
    how: str                                     # of the parent; NOTHING: this place takes no further link
    links: int = 0                               # how many links are there
    text: bool = False                           # the property is one text and no list

    def __str__(self) -> str:
        return " ".join([self.form, f"{self.links} links" + (" as text" if self.text else ""), "several" if self.multi else "one only",
                         self.how])


PARENTS = [
    Spot(LINE, True, ADD, 2), Spot(LINE, True, REPLACE, 2), Spot(LINE, False, REPLACE, 1), Spot(LINE, True, TAKE), Spot(LINE, False, TAKE),
    Spot(PROPERTY, True, ADD, 2), Spot(PROPERTY, True, REPLACE, 2), Spot(PROPERTY, False, REPLACE, 1),
    Spot(PROPERTY, True, ADD, 1, text=True), Spot(PROPERTY, False, REPLACE, 1, text=True), Spot(PROPERTY, True, TAKE),
    Spot(PROPERTY, False, TAKE),
    *(Spot(form, multi, TAKE) for form in (NEW_PROPERTY, CALLOUT, HEADING) for multi in (True, False))]
PEERS = [
    Spot(LINE, True, TAKE, 2), Spot(LINE, False, NOTHING, 1), Spot(LINE, True, TAKE), Spot(LINE, False, TAKE),
    Spot(PROPERTY, True, TAKE, 2), Spot(PROPERTY, True, TAKE, 1, text=True), Spot(PROPERTY, False, NOTHING, 1, text=True),
    Spot(PROPERTY, True, TAKE), Spot(PROPERTY, False, TAKE),
    *(Spot(form, multi, TAKE) for form in (NEW_PROPERTY, CALLOUT, HEADING) for multi in (True, False))]


@dataclass(frozen=True)
class World:
    """One profile with its configuration. ``markers`` None: the configuration names none, the profile's count."""
    profile: str
    markers: tuple | None
    callout: str                                 # an editable callout of this profile, with a list in it

    def marker(self, role: str) -> str:
        defaults = profile(self.profile)["relationship_defaults"]
        return self.markers[ROLES.index(role)] if self.markers else defaults[role]["marker"]


@cache
def profile(name: str) -> dict:
    return yaml.safe_load((kit.ROOT / "tomo" / "profiles" / f"{name}.yaml").read_text(encoding="utf-8"))


MIYO = World("miyo", ("up::", "related::"), "blocks")
LYT = World("lyt", None, "abstract")
OWN_WORDS = World("lyt", ("parent::", "friends::"), "quote")
TAGS = {"list": ["recipe", "essen/küche"], "text": "recipe", "empty": None}
ENTRIES = {"heading": None, "new_section": "Brand new", "auto": True}


@dataclass
class Scene:
    parent: Spot
    peer: Spot
    names: Names = PLAIN
    world: World = MIYO
    tags: str = "list"                           # a key of TAGS, or "none": there is no such property
    entry: str = "heading"                       # a key of ENTRIES
    crlf: bool = False
    bare: bool = False                           # the note has no frontmatter
    headings: dict = field(default_factory=lambda: dict(HEADINGS))

    # ── The vault before ──

    def spot(self, role: str) -> Spot:
        return getattr(self, role)

    def before(self, role: str) -> list[str]:
        """The links of this role that are there, as the user wrote them."""
        names = (self.names.old, self.names.plain) if role == "parent" else self.names.there
        return [f"{stem(names[0])}|by hand", stem(names[1])][:self.spot(role).links]

    def key(self, role: str) -> str:
        return self.world.marker(role).strip(":")

    def _property(self, role: str) -> dict:
        spot, links = self.spot(role), [f"[[{link}]]" for link in self.before(role)]
        if spot.form != PROPERTY:
            return {}
        return {self.key(role): (links[0] if spot.text else links) if links else None}

    def _line(self, role: str) -> str:
        """The marker line with a text of the user between its links."""
        links = [f"[[{link}]]" for link in self.before(role)]
        return " ".join([self.world.marker(role), ", ".join([f"{links[0]} (mostly)", *links[1:]])]) if links else self.world.marker(role)

    def note(self) -> str:
        callout = LINE == self.parent.form or CALLOUT in (self.parent.form, self.peer.form)
        values = {"title": "Ein Gericht", **self._property("parent"), **({} if self.tags == "none" else {"tags": TAGS[self.tags]}),
                  **self._property("peer"), "aliases": ["Pancake"]}
        head = "" if self.bare else f"---\n{yaml.safe_dump(values, sort_keys=False, allow_unicode=True)}---\n"
        lines = ["# A dish", "", "With [[Salt]] and #pepper.", "",
                 *(["> [!connect] Your way around", *([f"> {self._line('parent')}"] if self.parent.form == LINE else []),
                    "> [[Home]]", ""] if callout else []),
                 "## Steps", "", "1. Fry it.", *(["", f"- {self._line('peer')}"] if self.peer.form == LINE else []), "",
                 "## Way up", "Text right below.", "", "## See also", "", "- [[Books]]", "", "The end."]
        return self._ends(head + "\n".join(lines) + "\n")

    def _ends(self, text: str) -> str:
        return text.replace("\n", "\r\n") if self.crlf else text

    def moc(self) -> str:
        ramen, dashi = map(stem, self.names.new)
        return self._ends(f"# Map\n\nAll about [[Salt]].\n\n> [!{self.world.callout}] Key notes\n> - [[Pepper]]\n\n"
                          f"## {self.names.section}\n- [[{dashi}]]\n- [[{ramen}]]\n\n## Italy\n- [[Pasta]]\n")

    def files(self) -> dict:
        n = self.names
        others = {path: f"Text of {stem(path)}.\n" for path in (*n.new, *n.there, n.plain, *n.namesakes)}
        return {**others, n.note: self.note(), n.moc: self.moc(), n.old: "# Old\n\n## Dishes\n- [[Tea]]\n"}

    def _position(self, role: str) -> dict:
        """The configured place. One in use is configured to stand elsewhere (F6-AC1)."""
        form, other = self.spot(role).form, self.spot("peer" if role == "parent" else "parent").form
        if form in (LINE, NEW_PROPERTY):
            return {"position": "frontmatter"}
        # Without the callout its configuration leads nowhere; where there is one, none may be configured.
        nowhere = other not in (CALLOUT, LINE) or (role == "parent" and other == LINE)
        return {"position": "connect_callout"} if form in (PROPERTY, CALLOUT) or nowhere else {}

    def config(self) -> dict:
        marker = {role: {"marker": self.world.marker(role)} if self.world.markers else {} for role in ROLES}
        folder = self.names.moc.split("/")[0]
        return {**kit.CONFIG, "profile": self.world.profile,
                "concepts": {**kit.CONFIG["concepts"], "map_note": {"paths": [f"{folder}/"]}},
                "callouts": {"editable": profile(self.world.profile)["callout_defaults"]["editable"]},
                "relationships": {role: {**marker[role], **self._position(role), "multi": self.spot(role).multi, "separator": ", "}
                                  for role in ROLES}}

    # ── What has to be there afterwards ──

    def after(self, role: str) -> list[str]:
        """The links of this role once everything was applied."""
        spot, links = self.spot(role), self.before(role)
        if role == "parent":
            new = [self.names.link(self.names.moc)]
            return new + links[1:] if spot.how == REPLACE else links + new
        taken = self.names.new if spot.multi else self.names.new[:1]
        return links + ([] if spot.how == NOTHING else [self.names.link(path) for path in taken])

    def tags_after(self) -> list[str]:
        there = None if self.tags == "none" else TAGS[self.tags]
        return [*(there if isinstance(there, list) else [there] if there else []), TAG]

    def items(self) -> set:
        """What the set changes."""
        return {"parent", "tag", "entry", *(["peer"] if self.peer.how != NOTHING else [])}

    def role_of(self, action: dict) -> str:
        """Which of ``items`` an action is."""
        if action["action"] == "link_to_moc":
            return "entry"
        name = action.get("property") or (action.get("marker") or action["content"].split()[0]).strip(":")
        return "tag" if name == "tags" else next(role for role in ROLES if self.key(role) == name)


# ── Reading a text ───────────────────────────────────────────────────────────


def places(text: str, scene: Scene, role: str) -> dict:
    """Every place of this role that stands in the note: ``{"line 7": links, "property": links}``."""
    text, key = text.replace("\r\n", "\n"), scene.key(role)
    values, body = hashi.properties(text)
    found = {f"line {at}": LINK.findall(line) for at, line in enumerate(body.split("\n"))
             if re.match(rf"(?:> |- )?{re.escape(scene.world.marker(role))}", line)}
    if key in values:
        value = values[key]
        found["property"] = [link for one in (value if isinstance(value, list) else [value or ""]) for link in LINK.findall(one)]
    return found


def rest(text: str, scene: Scene) -> tuple:
    """Everything a run must not touch: the other properties in their order, and every other line with text."""
    values, body = hashi.properties(text.replace("\r\n", "\n"))
    own = {*map(scene.key, ROLES), "tags"}
    lines = [line for line in body.split("\n") if line.strip() and not any(scene.world.marker(role) in line for role in ROLES)]
    return [(key, value) for key, value in values.items() if key not in own], lines


def content(text: str) -> tuple:
    """What a note holds, whatever the order of its properties and lines."""
    values, body = hashi.properties(text)
    return values, sorted(body.split("\n"))


def links(text: str) -> Counter:
    return Counter(LINK.findall(text))


def blank_lines(text: str) -> int:
    return sum(not line.strip() for line in text.split("\n"))


# ── The run ──────────────────────────────────────────────────────────────────


class Delivered:
    """One scene from ``new`` to ``deliver``. ``before`` is the vault as the run found it, ``doc`` the set. ``words`` are the
    choices of the user; without any the parent is chosen as the scene says. The items are 1 parent, 2 entry, 3 and 4 related,
    5 tag."""

    def __init__(self, scene: Scene, cli: kit.Command, root: Path, words: tuple = (), **picks):
        self.scene, self.cli, self.root, self.vault = scene, cli, root, cli.vault
        self.vault.files = scene.files()
        kit.write_instance(root, scene.config(), {"map_notes": [kit.map_note(path) for path in (scene.names.old, scene.names.moc)]})
        self.before = dict(self.vault.files)
        self.stem = cli.ok("new", "--target", scene.names.note)["stem"]
        self._look()
        self.picks = {**self._picks(), **picks}
        self.listed = self._proposed()
        words = words or ((f"1={REPLACE}",) if scene.parent.how == REPLACE else ())
        if words:
            self.listed = cli.ok("choose", "--stem", self.stem, *words)
            assert self.listed["status"] == "ok", self.listed
        self.answer = cli.ok("deliver", "--stem", self.stem)
        assert self.answer["status"] == "delivered", self.answer
        assert {path: self.vault.files[path] for path in self.before} == self.before, "Tomo changes no note itself"
        self.doc = json.loads(self.vault.text(self.answer["instructions_json"]))
        assert set_check.schema_checked() and set_check.set_failures(self.doc) == []

    def _look(self) -> None:
        moc, section = stem(self.scene.names.moc), self.scene.names.section
        assert self.cli.ok("look", "--stem", self.stem, "--moc", moc)["status"] == "ok"
        found = self.cli.ok("candidates", "--stem", self.stem, "--moc", moc, "--section", section)
        assert found["count"] >= 2, found

    def _picks(self) -> dict:
        n, kind = self.scene.names, self.scene.entry
        return {"moc": {"name": stem(n.moc), "reason": "It fits."}, "moc_by": "tomo",
                "sections": [{"moc": stem(n.moc), kind: ENTRIES[kind] or n.section}, {"moc": stem(n.old), "heading": "Dishes"}],
                "related": [{"path": path, "reason": "Close.", "by": "tomo"} for path in n.new],
                "tags": [{"tag": TAG, "reason": "The topic.", "by": "tomo"}]}

    def _proposed(self) -> dict:
        """The list, once every question for a heading is answered."""
        for _ in range(3):
            path = cm.stage_dir(self.root, self.stem) / "picks.json"
            path.write_text(json.dumps(self.picks, ensure_ascii=False), encoding="utf-8")
            answer = self.cli.ok("propose", "--stem", self.stem)
            if answer["status"] != "needs-place":
                assert answer["status"] == "ok", answer
                return answer
            role = answer["relationship"]
            assert self.scene.spot(role).form == HEADING and self.scene.headings[role] in answer["headings"]
            self.picks.setdefault("place_heading", {})[role] = self.scene.headings[role]
        raise AssertionError("asked again for the same place")

    def changes(self) -> set:
        """What the set changes, whatever comes of it."""
        return {self.scene.role_of(action) for action in self.doc["actions"]}

    def texts(self) -> dict:
        """The notes of the vault as the user has them now, without the two files of the set."""
        return {path: self.vault.text(path) for path in self.before}

    def apply(self, files: dict | None = None, doc: dict | None = None) -> hashi.Run:
        return hashi.apply(self.texts() if files is None else files, doc or self.doc)

    def outcomes(self, run: hashi.Run) -> dict:
        """``{item: outcome}`` instead of ids."""
        return {self.scene.role_of(action): run.outcomes[action["id"]] for action in self.doc["actions"] if action["id"] in run.outcomes}
