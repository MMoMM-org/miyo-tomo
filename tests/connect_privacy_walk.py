# version: 0.4.0
"""connect_privacy_walk.py — every answer and every exit of connect-instructions.py, with a marker in every text (spec 053 T3.5).

``walk(root)`` runs the commands as the skill does, on a fake vault in which each kind of text has a marker of its own, and keeps
the output of each call and what lay in the instance after it. ``test_connect_privacy.py`` judges the result. All data is
synthetic.
"""
from __future__ import annotations

import copy
import io
import json
import re
import sys
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import connect_vault_kit as kit  # noqa: E402
from connect_vault_kit import INBOX  # noqa: E402
from lib import connect_meta as cm, connect_set, set_check  # noqa: E402
from lib.kado_client import KadoConnectionError, KadoToolError  # noqa: E402

# kind: what carries the marker
KINDS = {
    "pth": "path of the note", "nte": "text of the note", "prp": "another property of the note", "ntg": "tag of the note",
    "nhd": "heading or callout of the note", "lnk": "link on the parent or related line", "lin": "other text on that line",
    "mnm": "path of a MOC", "mhd": "heading of a MOC", "mtx": "text of a MOC", "mnb": "a neighbour of the entry in a MOC",
    "cpt": "path of a candidate", "ctx": "text of a candidate", "cfg": "a description in the configuration",
    "cch": "a topic in the cache", "rsn": "a reason in the picks", "ptg": "a tag in the picks", "pck": "a wrong value in the picks",
    "wst": "path of a set in the inbox", "wtx": "text of a set in the inbox", "arg": "a word of a wrong call",
    "exc": "the text of an error", "dmg": "a damaged file of the stage"}
M = {kind: f"zzpriv_{kind}_53e" for kind in KINDS}
MARKER_RE = re.compile(r"zzpriv_([a-z]{3})_53e")


def kinds(text: str) -> set:
    return set(MARKER_RE.findall(text))


NOTE = f"Recipes/Dish {M['pth']}.md"
COOKING, FOOD, JAPAN, OUT, GONE = (f"Maps/{name} {M['mnm']} (MOC).md" for name in ("Cooking", "Food", "Japan", "Out", "Gone"))
RAMEN, DASHI, UDON, PIZZA = (f"Recipes/{name} {M['cpt']}.md" for name in ("Ramen", "Dashi", "Udon", "Pizza"))
PLAIN = f"Recipes/Plain {M['lnk']}.md"
WAITING = f"{INBOX}{M['wst']}_instructions.json"
ASIA, DISHES, WAY, STEPS = f"Asia {M['mhd']}", f"Dishes {M['mhd']}", f"Way {M['nhd']}", f"Steps {M['nhd']}"
TAG = f"topic/{M['ptg']}"
LOST = f"Recipes/Lost {M['pck']}.md"


def name(path: str) -> str:
    return path.rsplit("/", 1)[-1].removesuffix(".md")


PARENT_LINE = f"up:: [[{name(FOOD)}|{M['lnk']}]] {M['lin']}"
TEXT = f"""---
title: {M['prp']}
tags: [topic/{M['ntg']}]
---
# Dish {M['nhd']}

> [!connect] Around {M['nhd']}
> {PARENT_LINE}

Body {M['nte']}.

## {WAY}

More {M['nte']}.

## {STEPS}

Last {M['nte']}.
"""
BARE = TEXT.replace(f"> [!connect] Around {M['nhd']}\n> {PARENT_LINE}\n\n", "")
MOCS = {
    COOKING: f"# Cooking {M['mhd']}\n\nIntro {M['mtx']}.\n\n## {ASIA}\n- [[{name(DASHI)}]]\n- [[{name(RAMEN)}]] {M['mnb']}\n\n"
             f"## Europe {M['mhd']}\n- [[{name(PIZZA)}]] {M['mnb']}\n",
    FOOD: f"# Food {M['mhd']}\n\nIntro {M['mtx']}.\n\n## {DISHES}\n- Tea {M['mnb']}\n",
    JAPAN: f"# Japan\n\nIntro {M['mtx']}.\n", OUT: f"# Out {M['mtx']}\n"}
PREFIX = {"description": M["cfg"], "known_values": [], "wildcard": True, "proposable": True, "required_for": []}
CONFIG = {**kit.CONFIG, "notes": M["cfg"], "tags": {"prefixes": {
    "topic": PREFIX, "private": {**PREFIX, "proposable": False}, "status": {**PREFIX, "wildcard": False, "known_values": ["done"]}}}}
ONE_ONLY = {**CONFIG, "relationships": {role: {**entry, "multi": False} for role, entry in CONFIG["relationships"].items()}}
CACHE = {"map_notes": [{**kit.map_note(path, tags=("MiYo/Tomo/exclude/moc",) if path == OUT else ()), "topics": [M["cch"]]}
                       for path in (FOOD, COOKING, JAPAN, OUT, GONE)]}
RELATED = [{"path": path, "reason": M["rsn"], "by": "tomo"} for path in (RAMEN, DASHI)]
SECTIONS = [{"moc": name(COOKING), "heading": ASIA}, {"moc": name(FOOD), "heading": DISHES}]
PICKS = {
    "moc": {"name": name(COOKING), "reason": M["rsn"]}, "moc_by": "tomo",
    "runners_up": [{"name": name(JAPAN), "reason": M["rsn"]}], "current_parent_fits": False, "replaces": None,
    "sections": SECTIONS, "related": RELATED, "tags": [{"tag": TAG, "reason": M["rsn"], "by": "tomo"}], "place_heading": {}}
FAIL = KadoConnectionError(f"unreachable {M['exc']}")
TOMO = {"reason": M["rsn"], "by": "tomo"}


def moc(path: str) -> dict:
    return {"moc": {"name": name(path), "reason": M["rsn"]}}


# check: a change of the picks that brings it up. In ``SETTINGS_OF`` and ``TEXT_OF`` what else it needs.
FINDINGS = {
    "wrong-type": {"replaces": M["pck"]}, "missing-key": {"related": [{"path": LOST}]}, "unknown-key": {M["pck"]: 1},
    "duplicate": {"related": [RELATED[0]] * 2}, "reason-missing": {"tags": [{"tag": TAG, "by": "tomo"}]},
    "moc-unknown": moc(f"Maps/{M['pck']}.md"), "moc-is-note": moc(NOTE), "moc-below-note": moc(JAPAN), "moc-excluded": moc(OUT),
    "moc-unreadable": moc(GONE), "parent-fits-with-moc": {"current_parent_fits": True},
    "no-parent-to-fit": {"current_parent_fits": True, "moc": None}, "runners-up-too-many": {"runners_up": PICKS["runners_up"] * 3},
    "replaces-unknown": {"replaces": 7}, "replaces-missing": {"moc_by": "user"},
    "section-place": {"sections": [{"moc": name(COOKING)}, SECTIONS[1]]}, "section-missing": {"sections": SECTIONS[:1]},
    "heading-unknown": {"sections": [{"moc": name(COOKING), "heading": M["pck"]}, SECTIONS[1]]},
    "place-heading-unknown": {"place_heading": {"parent": M["pck"], "peer": STEPS}},
    "related-too-many": {"related": [{**TOMO, "path": path} for path in (RAMEN, DASHI, UDON, PIZZA)]},
    "related-not-candidate": {"related": [{**TOMO, "path": LOST}]}, "related-not-found": {"related": [{"path": LOST, "by": "user"}]},
    "tag-invalid": {"tags": [{**TOMO, "tag": f"a {M['pck']}"}]}, "tag-not-proposable": {"tags": [{**TOMO, "tag": f"private/{M['pck']}"}]},
    "tag-unknown": {"tags": [{**TOMO, "tag": f"status/{M['pck']}"}]}}
SETTINGS_OF = {"replaces-missing": ONE_ONLY}
TEXT_OF = {"no-parent-to-fit": BARE, "place-heading-unknown": BARE, "replaces-missing": TEXT.replace("]] ", f"]], [[{name(PLAIN)}]] ")}


class Walk:
    """Runs the script in-process. ``calls`` has one row per call: argv, exit, both streams, and the files after it.
    ``written`` has the text of every file Tomo put into the vault."""

    def __init__(self, root: Path, patch):
        self.root, self.patch, self.calls, self.gone, self.written = root, patch, [], {}, {}
        self.resumed: list = []                  # the answers of a resumed delivery that could not check a name
        self.vault, self.module = kit.Vault(), kit.load_script()
        patch.setattr(self.module, "KadoClient", self.vault)
        self.reset()

    def reset(self, **changes) -> None:
        """The vault and the configuration as at the start."""
        others = {path: f"Text {M['ctx']}.\n" for path in (RAMEN, DASHI, PIZZA, PLAIN)}
        others[UDON] = f"---\ntags: [topic/{M['ntg']}]\n---\nText {M['ctx']}.\n"
        self.vault.fail.clear()
        self.vault.files = {NOTE: TEXT, **MOCS, **others, **changes}
        kit.write_instance(self.root, CONFIG, CACHE)

    def _files(self) -> dict:
        """``{name: kinds}`` of every file of the instance, without its configuration. One that is neither in a stage nor the
        view goes by its path with a slash before it, which no list names."""
        found: dict = {}
        for path in self.root.rglob("*"):
            place = path.relative_to(self.root)
            if path.is_file() and place.parts[0] != "config":
                ours = place.parts[:2] == ("tomo-tmp", "connect")
                found.setdefault(path.name if ours else f"/{place}", set()).update(
                    kinds(path.read_bytes().decode("utf-8", errors="replace")))
        return found

    def __call__(self, *argv: str, code: int = 0) -> dict:
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            try:
                done = self.module.main(list(argv))
            except SystemExit as stop:
                done = stop.code
        self.calls.append({"argv": argv, "code": done, "out": out.getvalue(), "err": err.getvalue(), "files": self._files()})
        self.written.update({path: self.vault.text(path) for path in self.vault.writes})
        self.vault.writes.clear()
        assert done == code, (argv, done, err.getvalue())
        return json.loads(out.getvalue()) if out.getvalue() else {}

    def told(self, status: str, *argv: str, code: int = 0) -> dict:
        answer = self(*argv, code=code)
        assert answer["status"] == status, (argv, answer)
        return answer

    def fails(self, call: tuple, *argv: str, code: int = 1) -> dict:
        """The same call while Kado gives no answer to one question."""
        self.vault.fail[call] = FAIL
        answer = self(*argv, code=code)
        self.vault.fail.clear()
        return answer

    # ── One run ──

    def start(self, **picks) -> str:
        stem = self.told("ok", "new", "--target", NOTE)["stem"]
        self.told("ok", "look", "--stem", stem, "--moc", name(COOKING))
        self.told("ok", "candidates", "--stem", stem, "--moc", name(COOKING), "--section", ASIA)
        self.pick(stem, **picks)
        return stem

    def shown(self, **picks) -> str:
        stem = self.start(**picks)
        self.told("ok", "propose", "--stem", stem)
        return stem

    def stage(self, stem: str) -> Path:
        return cm.stage_dir(self.root, stem)

    def pick(self, stem: str, **changes) -> None:
        self.write(stem, "picks.json", json.dumps({**copy.deepcopy(PICKS), **changes}))

    def write(self, stem: str, file: str, text: str) -> None:
        (self.stage(stem) / file).write_text(text, encoding="utf-8")

    def edit(self, path: str, old: str, new: str) -> None:
        assert self.vault.text(path).count(old) == 1
        self.vault.files[path] = self.vault.text(path).replace(old, new)

    def ends(self, label: str, stem: str) -> None:
        """Notes what is left of a run that is over."""
        self.gone[label] = [str(path.relative_to(self.root)) for path in (
            self.stage(stem), cm.stage_root(self.root) / "view.md") if path.exists()]

    def drop(self, label: str, stem: str) -> dict:
        answer = self.told("ok", "drop", "--stem", stem)
        self.ends(label, stem)
        return answer

    def inbox(self, stem: str) -> list:
        return [f"{INBOX}{stem}_instructions.{end}" for end in ("json", "md")]


def _find_and_new(w: Walk) -> None:
    w.told("ok", "drafts")
    w.told("ok", "find", "--name", name(NOTE))
    w.told("ok", "find", "--name", M["cpt"])
    w.fails(("search_by_name", name(NOTE)), "find", "--name", name(NOTE))
    w.told("refused", "new", "--target", f"{INBOX}{M['pth']}.md")
    w.told("refused", "new", "--target", f"Recipes/Gone {M['pth']}.md")
    w.fails(("read_note", NOTE), "new", "--target", NOTE)
    w.reset(**{NOTE: TEXT + "\n%% tomo:themes %%\n"})
    w.told("refused", "new", "--target", NOTE)
    actions = [{"id": "I01", "action": "edit_frontmatter", "path": NOTE, "property": "tags", "operation": "set", "value": [M["wtx"]]}]
    w.reset(**{WAITING: json.dumps({"schema_version": "5", "type": "tomo-instructions", "actions": actions})})
    w.told("waiting", "new", "--target", NOTE)
    w.drop("despite a waiting set", w.told("ok", "new", "--target", NOTE, "--despite-waiting")["stem"])
    w.reset(**{WAITING: f"{{ {M['wtx']}", NOTE: TEXT.replace("tags: [", "tags: [MiYo/Tomo/exclude/note, ")})
    w.vault.fail[("graph", NOTE)] = KadoToolError(M["exc"], "FORBIDDEN")
    w.drop("all notices", w.told("ok", "new", "--target", NOTE)["stem"])
    w.reset()
    for prefixes in ({}, {"private": {**PREFIX, "proposable": False}}):
        kit.write_instance(w.root, {**CONFIG, "tags": {"prefixes": prefixes}}, CACHE)
        w.drop(f"{len(prefixes)} prefixes", w.told("ok", "new", "--target", NOTE)["stem"])
    for broken in ({**CONFIG, "tags": {"prefixes": [M["cfg"]]}}, {**CONFIG, "tags": {"prefixes": {"topic": M["cfg"]}}},
                   {**CONFIG, "concepts": {**CONFIG["concepts"], "map_note": {"paths": M["cfg"]}}},
                   f"profile: miyo\nconcepts: [{M['cfg']}\n"):
        kit.write_instance(w.root, broken, CACHE)
        w("new", "--target", NOTE, code=2)
    kit.write_instance(w.root, CONFIG, {"map_notes": []})
    w.told("refused", "new", "--target", NOTE)
    w.reset()


def _look_and_candidates(w: Walk) -> None:
    w.reset(**{JAPAN: MOCS[JAPAN] + f"\nup:: [[{name(NOTE)}]]\n"})
    stem = w.told("ok", "new", "--target", NOTE)["stem"]
    other = f"Maps/Other {M['mnm']}.md"
    wrong = [name(JAPAN), name(OUT), name(GONE), f"No such {M['mnm']}"]
    for asked in wrong:
        w.told("refused", "look", "--stem", stem, "--moc", asked)
        w.told("refused", "candidates", "--stem", stem, "--moc", asked, "--section", ASIA)
    w.told("refused", "look", "--stem", stem, "--moc-path", NOTE)
    w.told("refused", "candidates", "--stem", stem, "--moc", name(NOTE), "--section", ASIA)
    several = [part for asked in wrong for part in ("--moc", asked)]
    w.told("refused", "look", "--stem", stem, *several, "--moc-path", other)
    w.told("ok", "look", "--stem", stem, *several, "--moc", name(COOKING), "--moc-path", other)
    w.told("refused", "candidates", "--stem", stem, "--moc", name(COOKING), "--section", f"No {M['mhd']}")
    w.fails(("read_note", COOKING), "look", "--stem", stem, "--moc", name(COOKING))
    w.fails(("read_note", RAMEN), "candidates", "--stem", stem, "--moc", name(COOKING), "--section", ASIA)
    w.vault.fail[("graph", COOKING)] = KadoToolError(M["exc"], "FORBIDDEN")
    w.told("ok", "look", "--stem", stem, "--moc", name(COOKING))
    w.told("ok", "candidates", "--stem", stem, "--moc", name(COOKING), "--section", ASIA)
    w.reset()
    w.told("ok", "candidates", "--stem", stem)
    w.drop("looked at", stem)


def _findings(w: Walk) -> None:
    w.reset(**{JAPAN: MOCS[JAPAN] + f"\nup:: [[{name(NOTE)}]]\n"})
    for check, change in FINDINGS.items():
        kit.write_instance(w.root, SETTINGS_OF.get(check, CONFIG), CACHE)
        w.vault.files[NOTE] = TEXT_OF.get(check, TEXT)
        stem = w.start(**change)
        found = w.told("refused", "propose", "--stem", stem)["findings"]
        assert check in [row["check"] for row in found], (check, found)
        w.drop("with a finding", stem)
    stem = w.start()
    for text, check in ((f"{{ {M['pck']}", "picks-not-json"), (M["pck"] * 20_000, "picks-too-large"), (None, "picks-missing")):
        (w.stage(stem) / "picks.json").unlink() if text is None else w.write(stem, "picks.json", text)
        assert w.told("refused", "propose", "--stem", stem)["findings"][0]["check"] == check
    w.drop("without picks", stem)
    w.reset()


DONE = {NOTE: TEXT.replace("> [!connect]", f"related:: [[{name(RAMEN)}]], [[{name(DASHI)}]] {M['lin']}\n\n> [!connect]").replace(
    PARENT_LINE, f"{PARENT_LINE}, [[{name(COOKING)}]]").replace("tags: [", f"tags: [{TAG}, "),
    COOKING: MOCS[COOKING] + f"- [[{name(NOTE)}]]\n"}


def _propose_and_choose(w: Walk) -> None:
    stem = w.shown()
    w.told("ok", "drafts")
    w.told("ok", "choose", "--stem", stem, "1=replace:1", "4=drop")
    for words in (("1=drop",), ("99=take",), (f"3={M['arg']}", M["arg"]), ("3=take", "3=drop")):
        w.told("refused", "choose", "--stem", stem, *words)
    for command in (("propose", "--stem", stem), ("choose", "--stem", stem, "5=drop")):
        w.fails(("read_note", NOTE), *command)
        text = w.vault.files.pop(NOTE)
        w.told("refused", *command)
        w.vault.files[NOTE] = text
    w.pick(stem, tags=[])
    w.told("refused", "choose", "--stem", stem, "3=drop")
    w.pick(stem)
    w.told("ok", "propose", "--stem", stem)
    w.edit(COOKING, f"## {ASIA}", "## Elsewhere")
    w.told("refused", "choose", "--stem", stem, "3=drop")
    w.reset()
    w.told("ok", "propose", "--stem", stem)
    w.vault.files.update(DONE)
    w.told("nothing", "choose", "--stem", stem, "3=take")
    w.drop("aborted", stem)
    w.reset()
    stem = w.start()
    w.vault.files.update(DONE)
    w.told("nothing", "propose", "--stem", stem)
    w.drop("nothing to do", stem)
    w.reset(**{NOTE: BARE})
    stem = w.start()
    w.told("needs-place", "propose", "--stem", stem)
    w.pick(stem, place_heading={"parent": WAY})
    w.told("needs-place", "propose", "--stem", stem)
    w.pick(stem, place_heading={"parent": WAY, "peer": STEPS})
    w.told("ok", "propose", "--stem", stem)
    w.edit(NOTE, f"## {WAY}", "## Other")
    w.told("refused", "choose", "--stem", stem, "5=drop")
    w.reset(**{NOTE: BARE})
    w.pick(stem, place_heading={"parent": "none", "peer": "none"})
    w.told("ok", "propose", "--stem", stem)
    w.drop("without a place", stem)
    w.reset()
    stem = w.shown(place_heading={})
    w.edit(NOTE, f"> [!connect] Around {M['nhd']}\n> {PARENT_LINE}\n", "")
    w.told("needs-place", "choose", "--stem", stem, "5=drop")
    w.drop("asked in choose", stem)


def _every_note(w: Walk) -> None:
    """The lists that say of something why it has no item."""
    user = [{"path": path, "by": "user"} for path in (NOTE, PLAIN, COOKING, UDON)]
    two_parents = TEXT.replace("]] ", f"]], [[{name(PLAIN)}]] ")
    w.reset(**{NOTE: two_parents.replace("Body", f"related:: [[{name(UDON)}]] {M['lin']}\n\nBody")})
    w.drop("user's notes", w.shown(related=user, tags=[{"tag": f"topic/{M['ntg']}", "by": "user"}]))
    w.reset(**{NOTE: TEXT.replace("Body", f"related:: [[{name(UDON)}]]\n\nBody")})
    kit.write_instance(w.root, ONE_ONLY, CACHE)
    w.drop("one related note", w.shown())
    w.reset()
    stem = w.shown()
    w.pick(stem, **moc(FOOD), sections=SECTIONS[1:])
    w.told("ok", "propose", "--stem", stem)
    w.pick(stem, moc=None, current_parent_fits=True, sections=SECTIONS[1:])
    w.told("ok", "propose", "--stem", stem)
    w.edit(FOOD, f"- Tea {M['mnb']}", f"- [[{name(NOTE)}]]")
    w.pick(stem, moc=None, sections=SECTIONS[1:])
    w.told("ok", "propose", "--stem", stem)
    w.drop("another MOC", stem)
    w.reset(**{NOTE: TEXT.replace(PARENT_LINE, f"{PARENT_LINE}\n> up:: [[{name(PLAIN)}]]")})
    stem = w.start(moc=None, sections=SECTIONS[1:])
    del w.vault.files[FOOD]
    w.told("ok", "propose", "--stem", stem)
    w.drop("a place nobody can use", stem)
    w.reset()
    stem = w.start(moc=None, sections=SECTIONS[1:])
    w.vault.fail[("read_note", FOOD)] = KadoToolError(M["exc"], "FORBIDDEN")
    w.told("ok", "propose", "--stem", stem)
    w.vault.fail[("graph", NOTE)] = KadoToolError(M["exc"], "FORBIDDEN")
    w.told("ok", "propose", "--stem", stem)
    w.reset()
    w.drop("a MOC that is hidden", stem)


def _deliver(w: Walk) -> None:
    w.reset(**{FOOD: MOCS[FOOD] + f"- [[{name(NOTE)}|{M['mnb']}]]\n"})
    stem = w.start()
    w.told("refused", "deliver", "--stem", stem)
    w.told("ok", "propose", "--stem", stem)
    w.told("ok", "choose", "--stem", stem, "1=replace:1")
    deliver = ("deliver", "--stem", stem)
    w.fails(("read_note", NOTE), *deliver)
    text = w.vault.files.pop(NOTE)
    w.told("refused", *deliver)
    w.vault.files[NOTE] = text
    w.edit(NOTE, PARENT_LINE, f"{PARENT_LINE}, [[{name(PLAIN)}]]")
    w.edit(NOTE, "title:", f"# {M['prp']}\ntitle:")
    del w.vault.files[RAMEN]
    w.told("changed", *deliver)
    w.vault.files[w.inbox(stem)[0]] = f"{{ {M['wtx']}"
    w.told("exists", *deliver, code=3)
    del w.vault.files[w.inbox(stem)[0]]
    w.vault.files[w.inbox(stem)[1]] = M["wtx"]
    w.told("exists", *deliver, code=3)
    del w.vault.files[w.inbox(stem)[1]]
    for path in w.inbox(stem):                   # the question about the name, before anything is written
        w.fails(("path_exists", path), *deliver)
    w.fails(("write_file", w.inbox(stem)[0]), *deliver)
    w.fails(("write_note", w.inbox(stem)[1]), *deliver)
    for path in w.inbox(stem):                   # the same question for a run that is resumed: a file did land
        w.resumed.append(w.fails(("path_exists", path), *deliver))
    w.told("ok", "drafts")
    for command in (("look",), ("candidates",), ("propose",), ("choose", "3=drop"), ("deliver", "--restem")):
        w(command[0], "--stem", stem, *command[1:], code=2)
    w.vault.files[w.inbox(stem)[1]] = M["wtx"]
    w.told("exists", *deliver, code=3)
    del w.vault.files[w.inbox(stem)[1]]
    written = w.vault.files[w.inbox(stem)[0]]
    w.vault.files[w.inbox(stem)[0]] = M["wtx"].encode()
    w.told("exists", *deliver, code=3)
    doc = json.loads(written)
    w.vault.files[w.inbox(stem)[0]] = json.dumps({**doc, "actions": [{**one, "applied": True} for one in doc["actions"]]}).encode()
    assert w.told("delivered", *deliver)["already_applied"] is True
    w.ends("delivered", stem)
    w.reset()
    stem = w.shown()
    w.vault.files[w.inbox(stem)[0]] = M["wtx"]
    w.told("exists", "deliver", "--stem", stem, code=3)
    w.told("delivered", "deliver", "--stem", stem, "--restem")
    w.ends("under a new name", stem)
    w.reset()
    stem = w.shown()
    w.vault.files.update(DONE)
    w.told("nothing", "deliver", "--stem", stem)
    w.drop("done by hand", stem)
    w.reset()
    stem = w.shown()
    inventory = cm.read_file(w.stage(stem), "inventory.json")
    next(row for row in inventory["tag_prefixes"] if row["name"] == "topic")["proposable"] = False
    cm.write_file(w.stage(stem), "inventory.json", inventory)
    assert w.told("refused", "deliver", "--stem", stem)["findings"]
    w.drop("a prefix that was taken back", stem)
    stem = w.shown()
    with w.patch.context() as patched:
        build = connect_set.build_set

        def wrong(*args):
            doc = build(*args)
            return {**doc, "actions": [{**action, "surplus": M["exc"]} for action in doc["actions"]]}
        patched.setattr(connect_set, "build_set", wrong)
        w.told("failed", "deliver", "--stem", stem, code=1)

    def refuse(_set, script):                    # the real one raises a number only
        print(f"{script}: refused", file=sys.stderr)
        raise set_check.SetRefused(M["exc"])
    with w.patch.context() as patched:
        patched.setattr(set_check, "require_deliverable", refuse)
        w.told("failed", "deliver", "--stem", stem, code=1)
    w.drop("a set Hashi would refuse", stem)


def _drop(w: Walk) -> None:
    for call, back in (("write_file", False), ("write_note", False), ("write_note", True)):
        stem = w.shown()
        path = w.inbox(stem)[call == "write_note"]
        w.fails((call, path), "deliver", "--stem", stem)
        if back:
            del w.vault.files[w.inbox(stem)[0]]
            w.told("set-gone", "deliver", "--stem", stem)
        w.vault.fail[("path_exists", path)] = FAIL
        assert w.drop(f"no answer after {call}", stem)["landed_unknown"] is True
        w.reset()
    stem = w.shown()
    w.fails(("write_note", w.inbox(stem)[1]), "deliver", "--stem", stem)
    assert w.drop("half delivered", stem)["landed"] == w.inbox(stem)[:1]
    assert w.told("ok", "drop", "--stem", stem)["removed"] is False
    w.reset()
    stem = w.shown()
    w.write(stem, "meta.json", f"{{ {M['dmg']}")
    assert w.told("ok", "drafts")["stale"] == [stem]
    w.drop("stale", stem)


def _bad_calls(w: Walk) -> None:
    w.reset()
    arg, known = M["arg"], w.shown()
    for argv in ((), (arg,), ("drafts", arg), ("find", "--name", "a", arg), ("new", "--target", f"/{arg}.md"), ("new", "--target", arg),
                 ("look", "--stem", arg), ("look", "--stem", "2000-01-01_000000"), ("look", "--stem", known, "--moc-path", arg),
                 ("look", "--stem", known, *["--moc", arg] * 7), ("look", "--stem", known, f"--mo={arg}"),
                 ("candidates", "--stem", known, "--moc", arg), ("candidates", "--stem", known, "--section", "a", arg),
                 ("candidates", "--stem", arg), ("propose", "--stem", arg), ("choose", "--stem", arg, arg), ("choose", "--stem", known),
                 ("deliver", "--stem", arg), ("deliver", "--stem", known, f"--restem={arg}"), ("drop", "--stem", arg)):
        w(*argv, code=2)
    of_run = {"look": (), "candidates": (), "propose": (), "choose": ("3=drop",), "deliver": ()}
    for file in ("meta.json", "inventory.json", "items.json"):
        kept = (w.stage(known) / file).read_text(encoding="utf-8")
        for damage in (f"{{ {M['dmg']}", json.dumps({"items": [{M["dmg"]: 1}], "stem": M["dmg"]})):
            w.write(known, file, damage)
            for command, more in of_run.items():
                if file != "items.json" or command in ("propose", "choose", "deliver"):
                    w(command, "--stem", known, *more, code=2)
        w.write(known, file, kept)
    w.told("ok", "propose", "--stem", known)
    stems = {command: known for command in of_run}

    # These errors carry no text of their own today; the handlers must not rely on it.
    for name_, error in (("read_meta", cm.MetaError(M["exc"])), ("read_meta", ValueError(M["exc"])), ("stage_dir", ValueError(M["exc"]))):
        with w.patch.context() as patched:
            patched.setattr(w.module, name_, lambda *_, error=error: (_ for _ in ()).throw(error))
            w("propose", "--stem", known, code=2)

    def no_list(_base):
        raise PermissionError(13, M["exc"], M["exc"])
    with w.patch.context() as patched:
        patched.setattr(w.module, "list_stages", no_list)
        w("drafts", code=2)

    def full(path, _text):
        raise OSError(28, f"No space left {M['exc']}", f"{path}/{M['exc']}")
    with w.patch.context() as patched:
        patched.setattr(cm, "atomic_write_text", full)
        patched.setattr(cm.amend_meta, "atomic_write_text", full)
        w("new", "--target", NOTE, code=2)
        for command, more in {**of_run, "look": ("--moc-path", PLAIN)}.items():
            w(command, "--stem", stems[command], *more, code=2)
    with w.patch.context() as patched:
        patched.setattr(cm.shutil, "rmtree", lambda path, **_: full(path, ""))
        w("drop", "--stem", known, code=2)
        with w.patch.context() as again:
            again.setattr(cm.amend_meta.shutil, "rmtree", lambda path, **_: full(path, ""))
            w.told("delivered", "deliver", "--stem", known)
    w.drop("could not be removed", known)


def walk(root: Path, patch) -> Walk:
    """Everything, in the folder ``root``, which has to be the current one."""
    w = Walk(root, patch)
    for part in (_find_and_new, _look_and_candidates, _findings, _propose_and_choose, _every_note, _deliver, _drop, _bad_calls):
        part(w)
    return w
