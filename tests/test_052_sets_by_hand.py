#!/usr/bin/env python3
# version: 0.1.0
"""test_052_sets_by_hand.py — a whole instructions.md followed by hand leaves the vault Hashi leaves (052 T4.5).

PRD F2-AC1, F5-AC2, F5-AC3. The steps of a set affect each other: an earlier one changes the line or the place a later
one names, and what was not done takes others with it. So every set here comes from the scripts the runtime calls
(`producer_sweep_kit`), its readable file is followed from the top to the bottom by the words (`by_hand_kit.User`), and the
notes and the ticked boxes are compared with what Hashi's `InstructionExecutor` (bd029b2) made of the same set. Its
results are recorded in `fixtures/052-by-hand/sets.json`, together with the set and the notes it got. A set that is built
otherwise by now fails; `record.mjs` there says how to record it again.

Two things count as equal: a note moved by hand keeps the property `tomo`, which Hashi takes out, and the blank lines of
a daily note stand elsewhere where Hashi adds to its log.

All data is synthetic; every file goes to tmp_path.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

import pytest
import yaml

import producer_sweep_kit as kit
from by_hand_kit import User, body, entries
from producer_sweep_kit import (
    CALLOUT, DAILY, DAY, INBOX, KINDS, MOCS, NOTES, PROPERTY, Bench, amend, item, note, of_sleep, pass_2, render)
from review_e2e_walk import Walk

RECORDED = Path(__file__).parent / "fixtures" / "052-by-hand" / "sets.json"
FOR_HASHI = os.environ.get("TOMO_052_SETS")           # write the sets there instead of comparing them
WALK, NIGHTS, REST = f"{NOTES}Walk.md", f"{MOCS}Nights.md", f"{MOCS}Rest.md"
SLEEP, LOG = f"{INBOX}Sleep.md", "Efforts/Log.md"

# ── What the user approved ───────────────────────────────────────────────────


def fix(action, **fields):
    return {"garden_action": action, "path": WALK, "stem": "Walk", **fields}


FILE = fix("file_note", target_moc="Nights")
REPOINT = fix("add_relationship", up_line="up:: [[Harbour]]", link="Gone")
REMOVE = fix("remove_up_link", link="Gone")
UNLINK = fix("resolve_dead_link", target="Lost", replace="")
REPLACE = fix("resolve_dead_link", target="Lost", replace="[[Found|Nice]]")
UNLINK_GONE = fix("resolve_dead_link", target="Gone", replace="")
UNLINK_IN_MOC = {**UNLINK, "path": NIGHTS, "stem": "Nights"}
PARENTS = ["[[Gone]]", "[[Lost]]", "[[Übersicht]]"]
PROPERTY_GONE, PROPERTY_LOST = (fix("edit_frontmatter", up_value=PARENTS, up_target=name, choice="remove") for name in ("Gone", "Lost"))
PROPERTY_ONLY = {**PROPERTY_GONE, "up_value": "[[Gone]]"}
NEW_MOC = {"id": "S01", "action": "create_moc", "title": "Rest", "template": "T/note.md", "parent_mocs": ["Nights"], "parent_moc": "Nights",
           "destination": MOCS, "tags": []}
MOC = {**NEW_MOC, "override_preserve_existing_up": False}
EXTENDED = {"id": "S02", "action": "extend_moc", "target_moc": "Nights", "override_preserve_existing_up": False}


def garden(*fixes, walk, nights="# Nights\n\n> [!blocks] Key\n> - [[Old]]\n", place=CALLOUT):
    items = [{"id": f"G{n}", **one} for n, one in enumerate(fixes, 1)]
    return lambda bench: pass_2(bench, "garden-audit", {"confirmed_items": items}, {WALK: walk, NIGHTS: nights}, relationships=place)


def propose(*mocs, walk, nights="# Nights\n\n> [!blocks] Key\n> - [[Old]]\n", place=CALLOUT, members=("Walk",)):
    items = [{"supporting_items": list(members), **moc} for moc in mocs]
    return lambda bench: pass_2(bench, "moc-proposal", {"confirmed_items": items}, {WALK: walk, NIGHTS: nights}, relationships=place)


def dreams(**anchor):
    """An approved note with an entry in the MOC Nights at the place the user chose."""
    return item("S01", "Dreams", "Sleep", parent_moc="Nights", parent_mocs=["Nights"], candidate_mocs=[{"path": NIGHTS, "anchor": {
        "type": "callout", "value": None, "placement": "after", **anchor}}] if anchor else [])


def inbox(*items, nights="# Nights\n\n- [[Old]]\n", days=(), daily="# Day\n", skipped=()):
    files = {SLEEP: "Slept well.\n", f"{INBOX}Sleep.m4a": "", f"{INBOX}bed.png": "", f"{INBOX}Nap.md": "Short.\n", NIGHTS: nights, DAILY: daily}
    parsed = {"confirmed_items": list(items), "daily_updates": [{"date": DAY, **day} for day in days], "skipped": list(skipped)}
    return lambda bench: pass_2(bench, "suggestions", parsed, files)


def group(placement, text, **fields):
    one = {"handler": "log", "target_path": LOG, "marker": "## Captures", "composed_block": "- x\n  y\n- z", "source_paths": [SLEEP],
           "placement": placement, **fields}
    return lambda bench: pass_2(bench, "suggestions", {"approved_tag_handler_group_ids": [render.group_id(one)]},
                                {SLEEP: "Slept well.\n", LOG: text}, groups=[one])


NAP = item("S02", "Nap", "Nap", parent_moc="Nights", parent_mocs=["Nights"], candidate_mocs=[{"path": NIGHTS, "anchor": {
    "type": "callout", "value": None, "placement": "before", "new_section": "Short sleep"}}])
TRACKERS = {"trackers": [of_sleep(field="Sleep", value="6", current_value="7"), of_sleep(field="Calm", value="8", current_value=""),
                         of_sleep(field="Walk", value="true", current_value="")]}
ENTRIES = {"log_entries": [of_sleep(content="Slept", time="06:00", position="at_time"), of_sleep(content="Woke `early`"),
                           of_sleep(content="Dreamt", position="before_first_line")],
           "log_links": [of_sleep(target_stem="Dreams", time="09:30", position="at_time"), of_sleep(target_stem="Nap")]}
DAY_NOTE = "# Day\nSleep:: 7\n\n> [!note] Evening\n> Calm::\n\n- [ ] Walk\n"
TABLE = "| Day | What |\n| --- | --- |"
IN_TABLE = {"output_format": {"type": "table_row"}, "composed_block": "| 2 | b |", "resolved_anchor": {"type": "block", "value": TABLE, "placement": "after"}}
PEERS, GONE = "# Walk\nup:: [[Old]]\n\n> [!connect] Way\n", "up:: [[Gone]], [[Lost]]\n\nsee [[Lost]] here\n"
CAPTURES = "# Log\n\n## Captures\n\n- old\n\n### Part\n\nmore\n\n## End\n"

# Per set: what drives it, what the user changed after Tomo read the notes (None: the note is gone), and which set of
# several it is.
SETS = {
    # One relationship line and the fixes that touch it, in each order.
    "a dead link is unlinked, then the note gets a parent": (garden(UNLINK, FILE, walk=GONE), {}),
    "the note gets a parent, then a dead link is unlinked": (garden(FILE, UNLINK, walk=GONE), {}),
    "a dead link is replaced, then the parent is repointed": (garden(REPLACE, REPOINT, walk=GONE), {}),
    "the user has changed the line since": (garden(UNLINK, FILE, walk=GONE), {WALK: GONE.replace("[[Gone]]", "[[Gone]], [[Mine]]")}),
    "the broken parent is a dead link too": (garden(UNLINK_GONE, REMOVE, walk="up:: [[Gone]], [[Old]]\n\nsee [[Gone]]\n"), {}),
    "the MOC ends in a dead link": (garden(UNLINK_IN_MOC, FILE, walk="up::\n", nights="# Nights\n\n- [[Old]]\n- [[Lost]]\n"), {}),
    "the note has the parent by now": (garden(FILE, walk="up::\n"), {WALK: "up:: [[Nights]]\n"}),
    # One link leaves the parent line.
    "the first of two": (garden(REMOVE, walk="up:: [[Gone]], [[Old]]\n"), {}),
    "the last of two, in a list in a callout": (garden(REMOVE, walk="> - up:: [[Old]], [[Gone|that one]]\n"), {}),
    "the only one": (garden(REMOVE, walk="up:: [[Gone]]\n"), {}),
    "none is there": (garden(REMOVE, walk="up:: [[Old]]\n\n[[Gone]]\n"), {}),
    # A dead link in every form.
    "every form of a dead link": (garden(UNLINK, walk="---\nsee: \"[[Lost]]\"\n---\n[[Lost]], [[Lost|that]], ![[Lost]], ![[Lost|300]], [[Lost#Part]]\n"), {}),
    "every form of a replaced link": (garden(REPLACE, walk="---\nsee: \"[[Lost]]\"\n---\n[[Lost]], [[Lost|that]], [[Lost#Part]], [[Lost and more]]\n"), {}),
    # Properties.
    "two broken parents in the properties": (garden(PROPERTY_GONE, PROPERTY_LOST, walk="---\nup:\n" + "".join(f"  - \"{p}\"\n" for p in PARENTS) + "---\n# Walk\n"), {}),
    "the only parent in the properties is broken": (garden(PROPERTY_ONLY, walk="---\ntags: [a]\nup: \"[[Gone]]\"\n---\n# Walk\n"), {}),
    "a new parent becomes a property": (garden({**FILE, "target_moc": "Nights"}, walk="# Walk\n", place=PROPERTY), {}),
    "there is such a property by now": (garden(FILE, walk="# Walk\n", place=PROPERTY), {WALK: "---\nup: \"[[Mine]]\"\n---\n# Walk\n"}),
    # A line that is missing goes into the callout.
    "a missing line below the peers": (garden(UNLINK, FILE, walk="# Walk\n\n> [!connect] Way\n> related:: [[Lost]]\n\ntext\n\n## More\n"), {}),
    "the old parent moves to a missing line": (propose(MOC, walk=PEERS), {}),
    "there is a peer line by now": (propose(MOC, walk=PEERS), {WALK: PEERS + "\nrelated:: [[Mine]]\n"}),
    "both lines are missing": (propose(MOC, {**EXTENDED, "override_preserve_existing_up": True}, walk="# Walk\n\n> [!connect] Way\n"), {}),
    "the old parent moves to a property": (propose(MOC, walk="up:: [[Old]]\n", place={**PROPERTY, "parent": CALLOUT["parent"]}), {}),
    # MOCs.
    "a MOC that ends in its parent line": (propose({**MOC, "supporting_items": ["Walk", "Nights"]}, EXTENDED, walk="up:: [[Old]]\nrelated::\n",
                                                   nights="# Nights\n\nrelated::\nup:: [[Old]]\n"), {}),
    "the place of the new MOC is taken by now": (propose(MOC, EXTENDED, walk="up:: [[Old]]\nrelated::\n"), {REST: "# Mine\n"}),
    "a new MOC with its notes": (inbox(dreams(), NAP, {**NEW_MOC, "id": "S09", "supporting_items": "S01, S02"}), {}),
    "an entry inside a callout": (inbox(dreams(value="[!blocks] Key", placement="inside"), nights="# Nights\n\n> [!blocks] Key\n> - [[Old]]\n\ntext\n"), {}),
    "an entry inside a callout that holds nothing": (inbox(dreams(value="[!blocks] Key", placement="inside"), nights="> [!blocks] Key\n"), {}),
    "an entry below a heading": (inbox(dreams(type="heading", value="Notes"), nights="# Nights\n\n## Notes\n\n- [[Old]]\n"), {}),
    "an entry before the footer": (inbox(dreams(), NAP, nights="# Nights\n\n- [[Old]]\n\n> [!compass] Way\n> [[Home]]\n"), {}),
    "a new section before the footer": (inbox(NAP, nights="# Nights\n\n## Next\n\n- [[Old]]\n\n> [!compass] Way\n> up:: [[Old]]\n"), {}),
    "a new section before a heading": (inbox(dreams(), NAP, nights="# Nights\n\n## A\n\n- [[Old]]\n\n## B\n\n- [[Old]]\n"), {}),
    "a MOC that is a heading only": (inbox(dreams(), NAP, nights="# Nights\n"), {}),
    "a MOC that ends in a query": (inbox(dreams(), NAP, nights="# Nights\n\n```dataview\nLIST\nSORT file.name\n```\n"), {}),
    "the MOC has the entry already": (inbox(dreams(), NAP, nights="# Nights\n\n## Short sleep\n\n- [[Nap]]\n\n- [[Dreams]]\n"), {}),
    "the places of the notes are taken by now": (inbox(dreams(), NAP), {f"{NOTES}Dreams.md": "# Mine\n", f"{NOTES}Nap.md": "# Mine\n"}),
    # Daily notes.
    "a full day": (inbox(item("S01", "Dreams", "Sleep", audio_peer="Sleep.m4a", attachments=[f"{INBOX}bed.png"]), days=[{**TRACKERS, **ENTRIES}],
                         daily=f"{DAY_NOTE}\n## Daily Log\n\n- 05:00: up\n- 06:00: tea\n- 08:00: work\n\n### Later\n\ntext\n\n## End\n"), {}),
    "a log without times": (inbox(days=[ENTRIES], daily="## Daily Log\n- start\n"), {}),
    "a log that is empty": (inbox(days=[ENTRIES], daily="# Day\n\n## Daily Log\n\n## End\n"), {}),
    "a log with later times only": (inbox(days=[{"log_entries": ENTRIES["log_entries"][:1]}], daily="## Daily Log\n\n- 08:00: work\n"), {}),
    "no log": (inbox(days=[ENTRIES], daily="# Day\n"), {}),
    "a tracker line is missing": (inbox(item("S01", "Dreams", "Sleep", audio_peer="Sleep.m4a"), days=[TRACKERS], daily="Sleep:: 7\n"), {}),
    "a box is unticked": (inbox(days=[{"trackers": [of_sleep(field="Walk", value="false", current_value="")]}], daily="- [x] Walk\n- [x] Walk\n"), {}),
    "the user has set a tracker since": (inbox(days=[TRACKERS], daily=DAY_NOTE), {DAILY: DAY_NOTE.replace("Sleep:: 7", "Sleep:: 8")}),
    "the user has made the changes since": (inbox(days=[TRACKERS], daily=DAY_NOTE), {
        DAILY: DAY_NOTE.replace("Sleep:: 7", "Sleep:: 6").replace("[ ]", "[x]")}),
    "the user has edited the source since": (inbox(dreams(), skipped=[{"id": "S03", "source_path": "Nap", "item_key": f"{INBOX}Nap.md",
                                                                       "disposition": "delete_source"}]), {SLEEP: "Slept well.\nAnd long.\n"}),
    # Tag handlers.
    **{f"a group {place}": (group(place, CAPTURES), {}) for place in ("inside", "after", "before")},
    "a group at the end of the note": (group("inside", CAPTURES.split("\n### ")[0]), {}),
    "a row of a table": (group("after", f"# Log\n\n| Day | What |\n|---|---|\n\n{TABLE}\n| 1 | a |\n\ntext\n", **IN_TABLE), {}),
    "the place of a group is gone by now": (group("inside", CAPTURES), {LOG: "# Log\n"}),
    # A note is not where Tomo read it.
    "a note is gone by now": (garden(UNLINK, FILE, walk=GONE), {WALK: None}),
    "the MOC is gone by now": (inbox(dreams(), NAP), {NIGHTS: None}),
    "the daily note is gone by now": (inbox(item("S01", "Dreams", "Sleep"), days=[{**TRACKERS, **ENTRIES}], daily=f"{DAY_NOTE}\n## Daily Log\n"), {DAILY: None}),
    "the source is deleted by now": (inbox(dreams()), {SLEEP: None}),
    "the new note is moved by now": (inbox(dreams()), {f"{INBOX}NOW_dreams.md": None, f"{NOTES}Dreams.md": "# Dreams\n"}),
    # The scripts that deliver on their own.
    **{f"/review, {what}": (kit.CASES["/review and again"][0], since, at) for what, since, at in (
        ("first", {}, 0), ("again", {}, 1),
        ("again, a block and the section edited since", {KINDS["week"].target: lambda text: text.replace(
            "- Wins item", "- mine\n- Wins item").replace("### Done\n", "### Done\n- mine\n")}, 1))},
    "/note": (kit.CASES["/note"][0], {}, 0),
    "/note, the source edited since": (kit.CASES["/note"][0], {note.SOURCE: lambda text: f"{text}More.\n"}, 0),
    **{f"/amend {what}": (kit.CASES["/amend"][0], since, at) for what, since, at in (
        ("inside", {}, 0), ("before", {}, 1), ("replace", {}, 2),
        ("replace, edited since", {amend.TARGET: lambda text: text.replace("Diagram body.", "Mine.")}, 2))},
}

# ── The set, its readable file and the notes ─────────────────────────────────


def stable(text: str) -> str:
    """The time of the run is in file names and in the property `tomo`."""
    return re.sub(r"\d{4}-\d\d-\d\d_\d{4}(?:\d\d)?(?=_)|\d{4}-\d\d-\d\dT\d\d[:-]\d\d[:-]\d\dZ(?:-\w+)?", "NOW", text)


def about(actions: list[dict]) -> set[str]:
    """The paths a set names."""
    fields = ("source", "destination", "target_moc_path", "target_path", "path", "daily_note_path", "source_path")
    return {action[field] for action in actions for field in fields if action.get(field)}


@pytest.fixture
def delivered(tmp_path, monkeypatch, capsys):
    """One of ``SETS``, by name or as it stands there, the way its producer leaves it in the inbox: actions, readable
    file, the notes Tomo read, and the notes as they are when the user begins."""
    taken: list[tuple] = []

    def take(files: dict) -> None:
        files = {stable(path): stable(text if isinstance(text, str) else text.decode("utf-8")) for path, text in files.items()}
        for path in sorted(files):
            if path.endswith("_instructions.json"):
                actions = json.loads(files[path])["actions"]
                taken.append((actions, files[f"{path[:-5]}.md"], {p: files[p] for p in sorted(about(actions)) if p in files}))

    real_sets, real_set = kit.sets_in, Walk.set_json
    monkeypatch.setattr(kit, "sets_in", lambda fake: take(fake.files) or real_sets(fake))
    monkeypatch.setattr(Walk, "set_json", lambda walk, stem: take(walk.vault.files) or real_set(walk, stem))

    def deliver(one):
        drive, since, *at = SETS[one] if isinstance(one, str) else one
        drive(Bench(tmp_path, monkeypatch, capsys))
        actions, md, read = taken[at[0] if at else 0]
        now = {path: change(read[path]) if callable(change) else change for path, change in since.items()}
        assert all(read.get(path) != text for path, text in now.items()), "the user changed nothing"
        return actions, md, read, {path: text for path, text in {**read, **now}.items() if text is not None}
    return deliver


def as_compared(actions: list[dict], files: dict) -> dict:
    """The notes with their properties parsed; see the two exceptions above."""
    logs = {a["daily_note_path"] for a in actions if a["action"].startswith("update_log")}
    found = {}
    for path, text in files.items():
        block = re.match(r"---\n((?:.*\n)*?)---\n", text)
        properties = (yaml.safe_load(block[1]) or {}) if block else {}
        properties.pop("tomo", None)
        found[path] = (properties, re.sub(r"\n+", "\n", body(text)) if path in logs else body(text))
    return found


def by_hand(actions, md, read, files):
    user = User(files, read).follow(md)
    return as_compared(actions, user.files()), sorted(user.ticked)


CASES = {case["name"]: case for case in json.loads(RECORDED.read_text(encoding="utf-8"))["cases"]} if RECORDED.exists() else {}


def test_every_set_is_recorded():
    assert list(CASES) == list(SETS)


@pytest.mark.parametrize("name", SETS)
def test_the_file_followed_by_hand_leaves_what_hashi_leaves(delivered, name):
    actions, md, read, files = delivered(name)
    if FOR_HASHI:
        with open(FOR_HASHI, "a", encoding="utf-8") as sets:
            sets.write(json.dumps({"name": name, "files": files, "actions": actions}) + "\n")
        pytest.skip("written for record.mjs")
    hashi = CASES[name]
    assert (actions, files) == (hashi["actions"], hashi["files"]), "the set is built otherwise now: record it again with Hashi"
    assert by_hand(actions, md, read, files) == (as_compared(actions, hashi["after"]), sorted(hashi["applied"]))


@pytest.mark.parametrize("name", SETS)
def test_a_step_stands_below_the_steps_it_needs(delivered, name):
    actions, md, *_ = delivered(name)
    shown = [head.split(" ")[1] for head, *_ in entries(md) if re.match(r"### I\d", head)]
    assert sorted(shown) == sorted(a["id"] for a in actions)
    for action in actions:
        for needed in action.get("depends_on") or []:
            assert shown.index(needed) < shown.index(action["id"]), (action["id"], needed)


# ── The reader ───────────────────────────────────────────────────────────────


def turned(md):
    """The file with the entries of its links in the order of their ids, as it was before."""
    links = md[md.index("### ", md.index("## MOC Links")):]
    parts = re.split(r"^(?=### )", links, flags=re.M)
    return md.replace(links, "\n".join(sorted(part.rstrip("\n") + "\n" for part in parts)))


@pytest.mark.parametrize("name,change", [
    ("a dead link is unlinked, then the note gets a parent", turned), ("the MOC ends in a dead link", turned),
    ("a tracker line is missing", lambda md: re.sub(r"- \*\*Only if .*\n", "", md)),
    ("the places of the notes are taken by now", lambda md: re.sub(r"- \*\*Only if .*\n", "", md))],
    ids=["order, a relationship line", "order, a line of a MOC", "condition, a deletion", "condition, an entry"])
def test_in_another_order_or_without_its_conditions_the_file_leads_elsewhere(delivered, name, change):
    """The reader above is no better than its rules: it has to see these."""
    actions, md, read, files = delivered(name)
    assert change(md) != md
    assert by_hand(actions, change(md), read, files)[0] != as_compared(actions, CASES[name]["after"])


@pytest.mark.parametrize("old,new", [
    ("- **Position:** right below the heading.", "- **Position:** at the top."), ("- [ ] Applied\n", "- [ ] Applied\n- **Also:** look around.\n"),
    ("take the steps from the top to the bottom", "take the steps")])
def test_the_reader_knows_no_other_sentence(delivered, old, new):
    _actions, md, read, files = delivered("a full day")
    assert old in md
    with pytest.raises(AssertionError, match="no rule|nobody says"):
        User(files, read).follow(md.replace(old, new, 1))


# ── Where the file leads elsewhere on purpose ────────────────────────────────


def test_a_new_line_of_a_log_goes_below_what_belongs_to_the_entry_above_it(delivered):
    """Hashi writes it right below `- 05:00: up`, and `- early` then belongs to the new entry."""
    day = inbox(days=[{"log_entries": ENTRIES["log_entries"][:1]}], daily="## Daily Log\n- 05:00: up\n  - early\n- 08:00: work\n")
    assert by_hand(*delivered((day, {})))[0][DAILY] == ({}, "## Daily Log\n- 05:00: up\n  - early\n- 06:00: Slept\n- 08:00: work\n")


def test_an_embed_that_is_redirected_stays_an_embed(delivered):
    """Hashi writes `[[Found]]` for `![[Lost]]`: the picture or note is no longer shown in the text."""
    assert by_hand(*delivered((garden(REPLACE, walk="![[Lost]] ![[Lost|300]]\n"), {})))[0][WALK] == ({}, "![[Found]] ![[Found|300]]\n")
