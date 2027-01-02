#!/usr/bin/env python3
# version: 0.2.0
"""tests/test_connect_end_to_end.py — /connect from `new` to the set that Hashi applied (spec 053 T3.5).

The promises of PRD F6 and F8 on whole notes: nothing that was there is lost except a parent the user replaced, each relationship
stays in the one place it has, the set applied twice leaves nothing twice, and a conflict refuses only its own action (F8-AC4,
F8-AC5). The commands run on the fake vault of connect_vault_kit, the scenes come from connect_scene_kit, and hashi_stand_in
applies the set.

What is combined: every place of the parent with every place of the related notes, in full (18 x 15, with `multi` on and off,
empty and filled, add and replace). The profile with its markers and callouts, the names, the kind of the tag property, the kind
of the entry, Windows line ends and a missing frontmatter are spread over those runs so that each pair of values meets once;
``test_the_runs_cover_every_pair`` holds that.

What is left out, to stay below a minute:
- The full product of those other values: 270 runs would become tens of thousands. None of them chooses the place, so pairs do.
- Conflicts, changes made by hand and lost places run with one spot per form, in the MiYo setup, with plain names and Unix line
  ends: what Hashi compares depends on the form of the place alone. Replacing has a conflict test of its own.
- Keep, `replace:2` and dropped items run on single places: they choose among the actions whose places the full product has.
- A note that has an empty line and an empty property for one relationship, and every further cause of a blocked place: those
  only decide which place is used or that none is, without a new form of action. See test_connect_place.py.
"""
from __future__ import annotations

import itertools

import pytest

import connect_scene_kit as sk
import connect_vault_kit as kit
import hashi_stand_in as hashi
from connect_scene_kit import (
    ADD, CALLOUT, HEADING, LINE, LYT, MIYO, NAMESAKES, NEW_PROPERTY, NOTHING, OWN_WORDS, PARENTS, PEERS, PLAIN, PROPERTY, REPLACE,
    ROLES, TAKE, UMLAUT, Delivered, Scene, Spot, links, places, rest)

FORMS = (LINE, PROPERTY, NEW_PROPERTY, CALLOUT, HEADING)
ITEMS = ("parent", "peer", "tag", "entry")
MINE = "[[Mine]]"
REPLACING = [spot for spot in PARENTS if spot.how == REPLACE]


@pytest.fixture
def deliver(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    vault, module = kit.Vault(), kit.load_script()
    monkeypatch.setattr(module, "KadoClient", vault)
    return lambda scene, **picks: Delivered(scene, kit.Command(module, vault, capsys), tmp_path, **picks)


# ── Every place, applied and applied again ───────────────────────────────────


def scene_of(i: int, j: int) -> Scene:
    """The run in row ``i`` and column ``j``; the other values go round at different speeds."""
    parent, peer = PARENTS[i], PEERS[j]
    bare = PROPERTY not in (parent.form, peer.form) and (i + j) % 2 == 0
    return Scene(
        parent, peer, names=(PLAIN, UMLAUT, NAMESAKES)[(i + j) % 3], world=(MIYO, LYT, OWN_WORDS)[(i + 2 * j) % 3],
        tags="none" if bare else ("list", "text", "empty", "none")[(i + 3 * j + i // 4) % 4],
        entry=("heading", "new_section", "auto")[(i // 3 + j) % 3], crlf=(i // 2 + j // 2) % 2 == 0, bare=bare)


GRID = [(i, j) for i in range(len(PARENTS)) for j in range(len(PEERS))]


def _kept_or_replaced(scene: Scene, before: str, after: str) -> None:
    """Each link, tag and line is there as before, except a parent the user replaced; only what was approved is new."""
    gone, new = links(before) - links(after), links(after) - links(before)
    assert list(gone) == (scene.before("parent")[:1] if scene.parent.how == REPLACE else [])
    assert sorted(new) == sorted(link for role in ROLES for link in scene.after(role) if link not in scene.before(role))
    assert rest(after, scene) == rest(before, scene)
    assert after.count("(mostly)") == before.count("(mostly)"), "the user's own text on a line"
    assert sk.blank_lines(after) >= sk.blank_lines(before)
    assert ("\n" in after.replace("\r\n", "")) is not scene.crlf, "line ends as before"
    tags = hashi.properties(after.replace("\r\n", "\n"))[0].get("tags")
    assert tags == scene.tags_after()


def _one_place(scene: Scene, role: str, before: str, after: str) -> None:
    """The relationship stands where it stood, or in the one configured or named place, and nowhere else."""
    spot, was, now = scene.spot(role), places(before, scene, role), places(after, scene, role)
    assert len(now) == 1, (role, now)
    (place, found), old = next(iter(now.items())), scene.before(role)
    assert sorted(found) == sorted(scene.after(role))
    assert [link for link in found if link in old] == [link for link in old if link in found], "in their order"
    assert (place == "property") is (spot.form in (PROPERTY, NEW_PROPERTY))
    if was:
        assert len(was) == 1 and spot.form in (LINE, PROPERTY)
        return
    lines = after.replace("\r\n", "\n").split("\n")
    at = next((at for at, line in enumerate(lines) if scene.world.marker(role) in line), 0)
    above = {CALLOUT: lambda line: line.startswith("> "), HEADING: lambda line: line == f"## {scene.headings[role]}"}
    assert spot.form == NEW_PROPERTY or above[spot.form](lines[at - 1])
    assert spot.form != HEADING or lines[at + 1] == "", "the text below stays a paragraph of its own"


def _entered_once(scene: Scene, before: str, after: str) -> None:
    """The MOC has one line more, in the place that was asked for, and a new heading only when one was."""
    line = f"- [[{scene.names.link(scene.names.note)}]]"
    was, now = ([one for one in text.replace("\r\n", "\n").split("\n") if one.strip()] for text in (before, after))
    assert now.count(line) == 1 and line not in was
    above = now[:now.index(line)]
    under = {"heading": f"## {scene.names.section}", "new_section": "## Brand new", "auto": "# Map"}[scene.entry]
    assert next(one for one in reversed(above) if one.startswith("#")) == under
    assert scene.entry != "auto" or above[-1] == "> - [[Pepper]]", "directly below the callout with the list"
    assert [one for one in now if one not in (line, "## Brand new")] == was


@pytest.mark.parametrize("i, j", GRID, ids=lambda n: str(n))
def test_nothing_is_lost_and_nothing_is_there_twice(deliver, i, j):
    """Quality "Safety", F6-AC1 to F6-AC3, PRD F8 edge case "applied twice"."""
    scene = scene_of(i, j)
    done = deliver(scene)
    run = done.apply()
    assert done.outcomes(run) == dict.fromkeys(scene.items(), "applied"), run.log
    note, moc = scene.names.note, scene.names.moc
    _kept_or_replaced(scene, done.before[note], run.files[note])
    for role in ROLES:
        _one_place(scene, role, done.before[note], run.files[note])
    _entered_once(scene, done.before[moc], run.files[moc])
    assert {path: text for path, text in run.files.items() if path not in (note, moc)} == {
        path: text for path, text in done.before.items() if path not in (note, moc)}
    again = done.apply(run.files)
    assert again.files == run.files, again.log


def _values(i: int, j: int) -> dict:
    scene = scene_of(i, j)
    return {"parent": i, "peer": j, "names": scene.names.section + str(len(scene.names.namesakes)), "world": scene.world.callout,
            "tags": scene.tags, "entry": scene.entry, "crlf": scene.crlf, "bare": scene.bare}


def _possible(one: tuple, other: tuple) -> bool:
    """A property or a tag cannot be in a note without frontmatter."""
    pair = dict((one, other))
    form = [spots[pair[role]].form for role, spots in (("parent", PARENTS), ("peer", PEERS)) if role in pair]
    return not (pair.get("bare") and (PROPERTY in form or pair.get("tags", "none") != "none"))


def test_the_runs_cover_every_pair():
    runs = [_values(i, j) for i, j in GRID]
    domain = {name: sorted({run[name] for run in runs}) for name in runs[0]}
    assert [len(domain[name]) for name in domain] == [len(PARENTS), len(PEERS), 3, 3, 4, 3, 2, 2]
    met = {pair for run in runs for pair in itertools.combinations(run.items(), 2)}
    wanted = {pair for a, b in itertools.combinations(domain, 2) for pair in itertools.product(
        [(a, value) for value in domain[a]], [(b, value) for value in domain[b]]) if _possible(*pair)}
    assert sorted(map(str, wanted - met)) == []


# ── Other choices of the user ──────────────────────────────────────────────


@pytest.mark.parametrize("parent", [spot for spot in PARENTS if spot.links], ids=str)
def test_a_parent_that_is_kept_stays_and_its_moc_gets_the_entry(deliver, parent):
    """F3-AC3: nothing changes at the parent, and the MOC of the picks gets nothing."""
    done = deliver(Scene(parent, SPOTS["peer"][HEADING]), words=("1=keep",))
    run, scene, n = done.apply(), done.scene, done.scene.names
    assert done.outcomes(run) == dict.fromkeys({*ITEMS} - {"parent"}, "applied")
    assert places(run.files[n.note], scene, "parent") == places(done.before[n.note], scene, "parent")
    assert run.files[n.note].count("(mostly)") == done.before[n.note].count("(mostly)")
    assert run.files[n.moc] == done.before[n.moc]
    assert run.files[n.old] == done.before[n.old].replace("- [[Tea]]\n", "- [[Tea]]\n- [[Okonomiyaki]]\n")


@pytest.mark.parametrize("parent", [spot for spot in REPLACING if spot.links == 2], ids=str)
def test_the_second_parent_is_the_one_that_goes(deliver, parent):
    """F2-AC5: `replace:2` takes out the link with that number and no other."""
    done = deliver(Scene(parent, SPOTS["peer"][HEADING]), words=("1=replace:2",))
    run, scene, note = done.apply(), done.scene, done.scene.names.note
    assert done.outcomes(run) == dict.fromkeys(ITEMS, "applied")
    assert list(places(run.files[note], scene, "parent").values()) == [["Food (MOC)|by hand", "Cooking (MOC)"]]
    assert run.files[note].count("(mostly)") == done.before[note].count("(mostly)")
    assert rest(run.files[note], scene) == rest(done.before[note], scene)
    assert done.answer["changes"][0]["replaces"] == "Plain"


DROPS = {"parent": ("1=drop",), "entry": ("2=drop",), "peer": ("3=drop", "4=drop"), "tag": ("5=drop",)}


@pytest.mark.parametrize("item", DROPS)
def test_a_dropped_item_changes_nothing_and_the_others_are_applied(deliver, item):
    """F7-AC3, F8-AC1, F3-AC5: the place of the dropped item is as it was, every other one as without the drop."""
    scene = two(CALLOUT, PROPERTY)
    whole = deliver(scene).apply().files
    done = deliver(scene, words=DROPS[item])
    run, note, moc = done.apply(), scene.names.note, scene.names.moc
    assert done.outcomes(run) == dict.fromkeys({*ITEMS} - {item}, "applied")
    for role in ROLES:
        assert places(run.files[note], scene, role) == places((done.before if item == role else whole)[note], scene, role)
    tags = [hashi.properties(text[note])[0]["tags"] for text in (run.files, done.before if item == "tag" else whole)]
    assert tags[0] == tags[1] and rest(run.files[note], scene) == rest(done.before[note], scene)
    assert run.files[moc] == (done.before if item == "entry" else whole)[moc]


@pytest.mark.parametrize("word, left", [("3=drop", "Dashi"), ("4=drop", "Ramen")])
def test_one_of_two_related_notes_is_dropped(deliver, word, left):
    """Both are one action; the one that is left keeps its place."""
    done = deliver(two(LINE, PROPERTY), words=(word,))
    run, scene, note = done.apply(), done.scene, done.scene.names.note
    assert done.outcomes(run) == dict.fromkeys(ITEMS, "applied")
    assert places(run.files[note], scene, "peer") == {"property": [*scene.before("peer"), left]}


# ── Conflicts after the delivery ─────────────────────────────────────────────

SPOTS = {"parent": {form: next(spot for spot in PARENTS if spot.form == form and spot.how in (ADD, TAKE)) for form in FORMS},
         "peer": {form: next(spot for spot in PEERS if spot.form == form and spot.how == TAKE) for form in FORMS}}
PAIRS = list(itertools.product(FORMS, FORMS))


def two(parent: str, peer: str, **more) -> Scene:
    return Scene(SPOTS["parent"][parent], SPOTS["peer"][peer], **more)


def with_value(text: str, key: str, change) -> str:
    values, body = hashi.properties(text)
    return hashi.with_properties({**values, key: change(values.get(key))}, body)


def clash(scene: Scene, files: dict, item: str) -> dict:
    """The vault after the user changed the place of this item by hand."""
    note, moc = scene.names.note, scene.names.moc
    text = files[note]
    if item == "entry":                          # neither the heading nor anything beside it is there any more
        return {**files, moc: "# Map\n\nWritten anew.\n"}
    if item == "tag":
        return {**files, note: with_value(text, "tags", lambda there: [*there, "mine"])}
    form, marker = scene.spot(item).form, scene.world.marker(item)
    if form == LINE:
        made = "\n".join(f"{line}, {MINE}" if marker in line else line for line in text.split("\n"))
    elif form in (PROPERTY, NEW_PROPERTY):
        made = with_value(text, scene.key(item), lambda there: [*([there] if isinstance(there, str) else there or []), MINE])
    else:
        made = f"{text}\n{marker} {MINE}\n"
    assert made != text
    return {**files, note: made}


@pytest.mark.parametrize("parent, peer", PAIRS)
def test_a_conflict_refuses_only_its_own_action(deliver, parent, peer):
    """F8-AC4, F8-AC5 and quality "Independence": for every set of places that were changed, exactly those are refused."""
    scene = two(parent, peer)
    done = deliver(scene)
    whole, note, moc = done.apply().files, scene.names.note, scene.names.moc
    for count in range(1, len(ITEMS) + 1):
        for changed in itertools.combinations(ITEMS, count):
            files = done.texts()
            for item in changed:
                files = clash(scene, files, item)
            run = done.apply(files)
            assert done.outcomes(run) == {item: "failed" if item in changed else "applied" for item in ITEMS}, changed
            for role in ROLES:
                source = files if role in changed else whole
                assert sorted(places(run.files[note], scene, role).values()) == sorted(places(source[note], scene, role).values())
            tags = [hashi.properties(text[note])[0]["tags"] for text in (run.files, files if "tag" in changed else whole)]
            assert tags[0] == tags[1] and rest(run.files[note], scene) == rest(files[note], scene)
            assert run.files[moc] == (files if "entry" in changed else whole)[moc]


@pytest.mark.parametrize("parent, peer", PAIRS)
def test_what_the_user_did_by_hand_is_not_there_twice(deliver, parent, peer):
    """PRD F8 edge case: one change is made by hand, in the same form, before the set is applied."""
    scene = two(parent, peer)
    done = deliver(scene)
    whole = done.apply().files
    for item in ITEMS:
        alone = {**done.doc, "actions": [
            {**action, **({} if scene.role_of(action) == item else {"dropped": True})} for action in done.doc["actions"]]}
        by_hand = done.apply(doc=alone).files
        assert by_hand != done.texts()
        run = done.apply(by_hand)
        # Of two new lines in one place, the one the user wrote stands first.
        assert {path: sk.content(text) for path, text in run.files.items()} == {
            path: sk.content(text) for path, text in whole.items()}, item
        assert {name: kind for name, kind in done.outcomes(run).items() if name != item} == {
            name: "applied" for name in ITEMS if name != item}


@pytest.mark.parametrize("parent", REPLACING, ids=str)
def test_a_conflict_on_a_replacement_refuses_only_that(deliver, parent):
    """F8-AC4: the old parent stays, beside what the user wrote, and the new one is not there."""
    done = deliver(Scene(parent, SPOTS["peer"][CALLOUT]))
    scene, note = done.scene, done.scene.names.note
    files = clash(scene, done.texts(), "parent")
    run = done.apply(files)
    assert done.outcomes(run) == {**dict.fromkeys(ITEMS, "applied"), "parent": "failed"}
    assert list(places(run.files[note], scene, "parent").values()) == [[*scene.before("parent"), "Mine"]]
    assert places(run.files[note], scene, "peer") == places(done.apply().files[note], scene, "peer")


GONE = {("parent", HEADING): ("## Way up\n", "## Way down\n"), ("peer", HEADING): ("## See also\n", "## More\n"),
        **{(role, CALLOUT): ("> [!connect] Your way around\n> [[Home]]\n", "") for role in ROLES}}


@pytest.mark.parametrize("role, form", GONE)
def test_a_place_in_the_note_that_is_gone_costs_only_its_line(deliver, role, form):
    done = deliver(two(form, PROPERTY) if role == "parent" else two(PROPERTY, form))
    files, note = done.texts(), done.scene.names.note
    assert files[note].count(GONE[role, form][0]) == 1
    files[note] = files[note].replace(*GONE[role, form])
    run = done.apply(files)
    assert done.outcomes(run) == {**dict.fromkeys(ITEMS, "applied"), role: "failed"}
    assert places(run.files[note], done.scene, role) == {}
    assert rest(run.files[note], done.scene) == rest(files[note], done.scene)


@pytest.mark.parametrize("entry", sk.ENTRIES)
@pytest.mark.parametrize("parent, peer", [(LINE, HEADING), (PROPERTY, CALLOUT), (NEW_PROPERTY, LINE)])
def test_a_moc_that_is_gone_leaves_the_note_its_changes(deliver, parent, peer, entry):
    """F8-AC5, also for the whole MOC."""
    done = deliver(two(parent, peer, entry=entry))
    files, (note, moc) = done.texts(), (done.scene.names.note, done.scene.names.moc)
    del files[moc]
    run = done.apply(files)
    assert done.outcomes(run) == {**dict.fromkeys(ITEMS, "applied"), "entry": "failed"}
    assert run.files[note] == done.apply().files[note] and moc not in run.files


def test_a_heading_that_is_gone_is_written_anew_and_nothing_overwritten(deliver):
    """PRD F8 edge case: the set describes the section."""
    done = deliver(two(LINE, LINE))
    files, moc = done.texts(), done.scene.names.moc
    files[moc] = files[moc].replace("## Japan\n", "## Nippon\n")
    run = done.apply(files)
    assert done.outcomes(run) == dict.fromkeys(ITEMS, "applied")
    lines = [line for line in run.files[moc].split("\n") if line]
    assert lines.count("## Japan") == 1
    at = lines.index("## Japan")
    assert lines[at + 1] == "- [[Okonomiyaki]]"
    assert lines[:at] + lines[at + 2:] == [line for line in files[moc].split("\n") if line]


def test_a_note_that_was_moved_gets_nothing_and_the_moc_its_entry(deliver):
    done = deliver(two(LINE, PROPERTY))
    files, note = done.texts(), done.scene.names.note
    files["Elsewhere/Okonomiyaki.md"] = files.pop(note)
    run = done.apply(files)
    assert done.outcomes(run) == {**dict.fromkeys(ITEMS, "failed"), "entry": "applied"}
    assert run.files["Elsewhere/Okonomiyaki.md"] == done.before[note] and note not in run.files


# ── What cannot be changed leaves the rest ───────────────────────────────────


class Unparsed(kit.Vault):
    """Kado answers that there are no properties when it cannot read them."""

    def read_frontmatter(self, path):
        try:
            return super().read_frontmatter(path)
        except kit.yaml.YAMLError:
            return {"content": {}, "modified": 1}

    def _tags(self, path):
        try:
            return super()._tags(path)
        except kit.yaml.YAMLError:
            return []


BLOCKED = {
    "text without a link": (lambda text: text.replace("[[Food (MOC)|by hand]] (mostly), [[Plain]]", "the food one"), {"parent"}),
    "two places": (lambda text: text.replace("title:", "up: '[[Plain]]'\ntitle:"), {"parent"}),
    "frontmatter that cannot be read": (lambda text: text.replace("title:", "title: [\nsubtitle:"), {"tag"})}


@pytest.mark.parametrize("name", BLOCKED)
def test_a_place_that_cannot_be_read_stays_and_the_rest_is_applied(tmp_path, monkeypatch, capsys, name):
    """F6-AC4, F6-AC5: the set holds everything else, and that is applied."""
    change, blocked = BLOCKED[name]

    class Changed(Scene):
        def note(self):
            made = change(super().note())
            assert made != super().note()
            return made
    monkeypatch.chdir(tmp_path)
    vault, module = Unparsed(), kit.load_script()
    monkeypatch.setattr(module, "KadoClient", vault)
    scene = Changed(SPOTS["parent"][LINE], SPOTS["peer"][LINE])
    done = Delivered(scene, kit.Command(module, vault, capsys), tmp_path)
    assert done.changes() == {*ITEMS} - blocked
    run = done.apply()
    assert set(done.outcomes(run).values()) == {"applied"}
    before, after = (files[scene.names.note].split("\n") for files in (done.before, run.files))
    changed = [line for line in before if line not in after]
    assert all(("related::" in line) or ("up::" in line and "parent" not in blocked) for line in changed), changed
    if "parent" in blocked:
        assert hashi.properties(run.files[scene.names.note])[0].get("up") == hashi.properties(done.before[scene.names.note])[0].get("up")


# ── Whole texts ──────────────────────────────────────────────────────────────


def test_the_walkthrough_of_the_design(deliver):
    """SDD "Traced walkthrough", with the whole text of both notes: 1 replace, drop the second related note."""
    done = deliver(Scene(Spot(LINE, True, REPLACE, 1), Spot(CALLOUT, True, TAKE)), related=[
        {"path": "Recipes/Ramen.md", "reason": "Also from Japan.", "by": "tomo"}])
    run = done.apply()
    assert run.files["Recipes/Okonomiyaki.md"] == """---
title: Ein Gericht
tags:
- recipe
- essen/küche
- topic/cooking/japan
aliases:
- Pancake
---
# A dish

With [[Salt]] and #pepper.

> [!connect] Your way around
> up:: [[Cooking (MOC)]] (mostly)
> [[Home]]
> related:: [[Ramen]]

## Steps

1. Fry it.

## Way up
Text right below.

## See also

- [[Books]]

The end.
"""
    assert run.files["Maps/Cooking (MOC).md"] == done.before["Maps/Cooking (MOC).md"].replace(
        "- [[Ramen]]\n", "- [[Ramen]]\n- [[Okonomiyaki]]\n")
    assert [(row["kind"], row.get("replaces")) for row in done.answer["changes"]] == [
        ("parent", "Food (MOC)|by hand"), ("entry", None), ("related", None), ("tag", None)]


@pytest.mark.parametrize("below, between", [("Way up", [""]), ("See also", [])])
def test_two_lines_under_one_heading(deliver, below, between):
    """The parent on top, and neither runs into the text below. Applied again, neither is there twice."""
    done = deliver(two(HEADING, HEADING, headings=dict.fromkeys(ROLES, below)))
    run = done.apply()
    lines = run.files[done.scene.names.note].split("\n")
    wanted = [f"## {below}", "up:: [[Cooking (MOC)]]", *between, "related:: [[Ramen]], [[Dashi]]", ""]
    at = lines.index(wanted[0])
    assert lines[at:at + len(wanted)] == wanted
    assert rest(run.files[done.scene.names.note], done.scene) == rest(done.before[done.scene.names.note], done.scene)
    assert done.apply(run.files).files == run.files


def test_the_scenes_have_every_place():
    assert {spot.form for spot in PARENTS} == {spot.form for spot in PEERS} == set(FORMS)
    for spots in (PARENTS, PEERS):
        assert {(spot.form, spot.multi) for spot in spots} == set(itertools.product(FORMS, (True, False)))
    assert {spot.how for spot in PARENTS} == {ADD, REPLACE, TAKE} and {spot.how for spot in PEERS} == {TAKE, NOTHING}
