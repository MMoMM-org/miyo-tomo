"""test_052_action_dependencies.py — which action needs which move or new MOC (052 T1.4).

SDD ADR-4, "Error Handling"; PRD F5-AC2, F5-AC3. Mechanisms pinned:

- `annotate` names the `move_note` / `create_moc` a MOC entry, relationship, insert or frontmatter edit
  needs, by the path it writes to and by the links it newly writes; a filed note gets no field at all;
- it adds to ids already there, changes nothing on a second run and touches no other kind;
- every id it names belongs to an action Hashi runs earlier;
- `withdraw` follows `depends_on` over any number of steps, removes the dependents from the list, returns
  them unchanged, and never empties a `depends_on` (`[]` means "delete unconditionally").

All data is synthetic.
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tomo" / "scripts"))

from lib import action_dependencies as deps  # noqa: E402
from lib.render_inbox_actions import _build_move_note_actions  # noqa: E402
from lib.render_moc_actions import _build_create_moc_actions, _build_link_to_moc_actions  # noqa: E402
from lib.render_source_actions import _build_insert_under_marker_actions, group_id  # noqa: E402
from relationship_kit import child_actions, garden_actions  # noqa: E402

# Copied from KIND_ORDER in Hashi's src/executor/planner.ts (at abd92d6). Hashi runs a set in this
# order, by id within a kind; a dependency on a later action can never be met. Update both together.
HASHI_KIND_ORDER = (
    "create_moc", "move_note", "move_asset", "link_to_moc", "insert_under_marker", "replace_section",
    "replace_between_markers", "edit_note_text", "edit_frontmatter", "remove_up_link",
    "resolve_dead_link", "add_relationship", "update_tracker", "update_log_entry", "update_log_link",
    "delete_source", "skip",
)


def move(id_="I01", title="Tomato Care", folder="Atlas/202 Notes", **extra):
    return {"id": id_, "action": "move_note", "source": f"100 Inbox/2026-01-02_{id_}.md",
            "destination": f"{folder}/{title}.md", "title": title, **extra}


def new_moc(id_="I02", title="Garden (MOC)"):
    return {"id": id_, "action": "create_moc", "source": f"100 Inbox/moc_{id_}.md",
            "destination": f"Atlas/200 Maps/{title}.md", "title": title}


def link(id_="I10", target="Plants (MOC)", line="- [[Tomato Care]]", path=None, **extra):
    return {"id": id_, "action": "link_to_moc", "target_moc": target, "target_moc_path": path,
            "anchor": {"type": "callout", "value": None}, "placement": "after", "line_to_add": line, **extra}


def relationship(id_="I11", path="Atlas/202 Notes/Filed.md", line="up:: [[Old (MOC)]]", **extra):
    return {"id": id_, "action": "add_relationship", "target_moc_path": path, "marker": "up::",
            "line": line, **extra}


def insert(id_="I12", path="Atlas/202 Notes/Filed.md", content="Plain text"):
    return {"id": id_, "action": "insert_under_marker", "target_path": path, "content": content,
            "anchor": {"type": "heading", "value": "Log"}, "placement": "inside"}


def frontmatter(id_="I13", path="Atlas/202 Notes/Filed.md", **extra):
    return {"id": id_, "action": "edit_frontmatter", "path": path, "property": "up",
            "operation": "set", "value": "[[Old (MOC)]]", **extra}


def delete(id_="I20", depends_on=("I01",)):
    return {"id": id_, "action": "delete_source", "source_path": "100 Inbox/raw.md", "reason": "r",
            "depends_on": list(depends_on)}


NOTE = "Atlas/202 Notes/Tomato Care.md"
MOC = "Atlas/200 Maps/Garden (MOC).md"

NEEDS = {
    # the note the action writes into
    "link into a new moc, by path": (link(line="- [[Filed]]", path=MOC), ["I02"]),
    "link into a new moc, by title": (link(line="- [[Filed]]", target="Garden (MOC)"), ["I02"]),
    "link into a moved note": (link(line="- [[Filed]]", path=NOTE), ["I01"]),
    "relationship on a moved note": (relationship(path=NOTE), ["I01"]),
    "relationship on a new moc": (relationship(path=MOC), ["I02"]),
    "insert into a moved note": (insert(path=NOTE), ["I01"]),
    "insert into a new moc": (insert(path=MOC), ["I02"]),
    "frontmatter of a moved note": (frontmatter(path=NOTE), ["I01"]),
    "frontmatter of a new moc": (frontmatter(path=MOC), ["I02"]),
    "path before the move": (frontmatter(path="100 Inbox/2026-01-02_I01.md"), ["I01"]),
    "path in another case": (frontmatter(path=NOTE.lower()), ["I01"]),
    # the notes the written text links to
    "entry for a moved note": (link(), ["I01"]),
    "entry for a new moc in its parent": (link(line="- [[Garden (MOC)]]"), ["I02"]),
    "moved note into a new moc": (link(target="Garden (MOC)"), ["I02", "I01"]),
    "entry named by path with alias": (link(line="- [[Atlas/202 Notes/Tomato Care|Tomato: Care]]"), ["I01"]),
    "entry with heading": (link(line="- [[Tomato Care#Water]]"), ["I01"]),
    "several entries in one action": (
        link(line="## New\n\n- [[Filed]]\n- [[Garden (MOC)]]\n- [[Tomato Care]]\n"), ["I02", "I01"]),
    "relationship names a new moc": (relationship(line="up:: [[Garden (MOC)]]"), ["I02"]),
    "insert links a new moc": (insert(content="up:: [[Garden (MOC)]]"), ["I02"]),
    "insert links a moved note in a table": (insert(content="| [[Tomato Care\\|care]] | x |"), ["I01"]),
    "frontmatter names a new moc": (frontmatter(value="[[Garden (MOC)]]"), ["I02"]),
    "frontmatter list names a new moc": (frontmatter(value=["[[Old (MOC)]]", "[[Garden (MOC)]]"]), ["I02"]),
    "frontmatter map names a new moc": (frontmatter(value={"a": "[[Garden (MOC)]]"}), ["I02"]),
}

NEEDS_NOTHING = {
    "link between filed notes": link(line="- [[Filed]]"),
    "relationship on a filed note": relationship(),
    "insert into a filed note": insert(),
    "frontmatter of a filed note": frontmatter(),
    "removed property": frontmatter(operation="remove", value=None),
    "longer name with the same ending": link(line="- [[Big Tomato Care]]"),
    "name the moved note only ends with": link(line="- [[Care]]"),
    "same name in another folder": link(line="- [[Archive/Tomato Care]]"),
    "filed target path beats an equal title": link(
        target="Garden (MOC)", path="Archive/Garden (MOC).md", line="- [[Filed]]"),
    "link the line already had": relationship(
        line="related:: [[Garden (MOC)|G]], [[New Peer]]", expected_line="related:: [[Garden (MOC)]]"),
    "link the property already had": frontmatter(
        value=["[[Garden (MOC)]]", "[[New Peer]]"], expected=["[[Garden (MOC)]]"]),
}


@pytest.mark.parametrize(("action", "expected"), NEEDS.values(), ids=NEEDS.keys())
def test_annotate_names_what_the_action_needs(action, expected):
    actions = [new_moc(), move(), copy.deepcopy(action)]
    assert deps.annotate(actions) is None
    assert actions[2]["depends_on"] == expected


@pytest.mark.parametrize("action", NEEDS_NOTHING.values(), ids=NEEDS_NOTHING.keys())
def test_annotate_leaves_an_action_on_filed_notes_as_it_is(action):
    actions = [new_moc(), move(), copy.deepcopy(action)]
    deps.annotate(actions)
    assert actions[2] == action


def test_what_one_action_needs_does_not_reach_the_next():
    actions = [new_moc(), move(), insert("I12", MOC, "[[Tomato Care]]"), insert("I13", MOC)]
    deps.annotate(actions)
    assert [a["depends_on"] for a in actions[2:]] == [["I02", "I01"], ["I02"]]


def test_what_an_unresolved_entry_needs_does_not_reach_the_next():
    """The MOC is looked up by title here, and that table serves the links of every later action."""
    actions = [new_moc(), move(), link(target="Garden (MOC)", line="- [[Tomato Care]]"),
               insert(content="up:: [[Garden (MOC)]]")]
    deps.annotate(actions)
    assert [a["depends_on"] for a in actions[2:]] == [["I02", "I01"], ["I02"]]


def test_a_raw_title_links_the_sanitised_file():
    moc = {**new_moc(title="Sleep- Basics #1"), "title": "Sleep: Basics #1"}
    actions = [moc, relationship(line="up:: [[Sleep: Basics #1]]"), link(target="Sleep: Basics #1", line="- [[Filed]]")]
    deps.annotate(actions)
    assert [a["depends_on"] for a in actions[1:]] == [["I02"], ["I02"]]


def test_an_umlaut_in_decomposed_form_links_the_composed_file():
    actions = [move(title="K\u00fcrbis"), link(line="- [[Ku\u0308rbis]]")]
    deps.annotate(actions)
    assert actions[1]["depends_on"] == ["I01"]


def test_annotate_keeps_ids_and_is_idempotent():
    actions = [new_moc(), move(), link(target="Garden (MOC)", depends_on=["I07", "I01"])]
    deps.annotate(actions)
    assert actions[2]["depends_on"] == ["I07", "I01", "I02"]
    once = copy.deepcopy(actions)
    deps.annotate(actions)
    assert actions == once


def test_annotate_touches_no_other_kind():
    others = [
        delete(depends_on=()),
        {"id": "I21", "action": "delete_source", "source_path": NOTE, "reason": "r"},
        {"id": "I22", "action": "update_log_link", "target_stem": "Tomato Care", "daily_note_path": NOTE},
        {"id": "I23", "action": "skip", "source_path": NOTE},
    ]
    actions = [new_moc(), move(), *copy.deepcopy(others)]
    deps.annotate(actions)
    assert actions == [new_moc(), move(), *others]


def test_two_moves_of_one_name_are_told_apart_by_the_target_moc():
    actions = [
        move("I01", "Dresden", "Atlas/A", parent_mocs=["Cities (MOC)"]),
        move("I02", "Dresden", "Atlas/B", parent_mocs=["Travel (MOC)"]),
        link("I10", "Travel (MOC)", "- [[Dresden]]"),
        link("I11", "Other (MOC)", "- [[Dresden]]"),
    ]
    deps.annotate(actions)
    assert actions[2]["depends_on"] == ["I02"]
    assert actions[3]["depends_on"] == ["I01", "I02"]      # cannot be told apart: both


def test_a_new_moc_is_told_apart_from_a_moved_namesake_by_its_parent():
    actions = [
        {**new_moc("I01", "Dresden"), "parent_moc": "Cities (MOC)"},
        move("I02", "Dresden", parent_mocs=["Travel (MOC)"]),
        link("I10", "Cities (MOC)", "- [[Dresden]]"),
    ]
    deps.annotate(actions)
    assert actions[2]["depends_on"] == ["I01"]


def test_only_a_moc_entry_tells_namesakes_apart():
    """The parent says whose entry a MOC line is; it says nothing about whom a relationship means."""
    actions = [
        move("I01", "Dresden", "Atlas/A", parent_mocs=["Cities (MOC)"]),
        move("I02", "Dresden", "Atlas/B", parent_mocs=["Travel (MOC)"]),
        relationship(line="up:: [[Dresden]]", target_moc="Travel (MOC)"),
    ]
    deps.annotate(actions)
    assert actions[2]["depends_on"] == ["I01", "I02"]


def test_annotate_on_the_real_builders():
    """A renamed or moved field in a builder must fail here, not in a delivered set."""
    counter = [0]
    actions = _build_create_moc_actions(
        [{"action": "create_moc", "title": "Garden: Basics", "rendered_file": "g.md",
          "destination": "Atlas/200 Maps/"}], "100 Inbox/", counter)
    actions += _build_link_to_moc_actions(
        [{"id": "S01", "action": "create_moc", "title": "Garden: Basics", "parent_mocs": ["Plants (MOC)"]}], counter)
    member = SimpleNamespace(resolve_stem_to_path=lambda _stem: "Atlas/202 Notes/Filed.md",
                             read_note=lambda _path: {"content": "up:: [[Old]]\nrelated::\n"})
    actions += child_actions("Filed", "Garden: Basics", True, member, counter)
    actions += garden_actions([
        {"garden_action": "file_note", "stem": "Filed", "path": "Atlas/202 Notes/Filed.md",
         "target_moc": "Garden- Basics", "target_moc_path": "Atlas/200 Maps/Garden- Basics.md"},
        {"garden_action": "edit_frontmatter", "path": "Atlas/202 Notes/Filed.md", "up_value": "[[Gone]]",
         "up_target": "Gone", "choice": "repoint", "new_target": "Garden- Basics"},
    ], counter)
    deps.annotate(actions)
    assert [a["action"] for a in actions] == [
        "create_moc", "link_to_moc", "add_relationship", "link_to_moc", "add_relationship", "edit_frontmatter"]
    assert all(a["depends_on"] == ["I01"] for a in actions[1:])


def test_annotate_on_the_real_move_and_insert_builders():
    """Each expected id rests on one builder field; the comment names it."""
    counter = [0]
    actions = _build_move_note_actions(
        [{"title": "Dresden", "rendered_file": "a.md", "destination": "Atlas/A/", "parent_mocs": ["Cities (MOC)"]},
         {"title": "Dresden", "rendered_file": "b.md", "destination": "Atlas/B/", "parent_mocs": ["Travel (MOC)"]}],
        "100 Inbox/", counter)
    groups = [
        {"handler": "log", "target_path": "Atlas/B/Dresden.md", "marker": "## Log", "composed_block": "Text"},
        {"handler": "log", "target_path": "Atlas/Filed.md", "marker": "## Log", "composed_block": "[[Atlas/A/Dresden]]"},
    ]
    actions += _build_insert_under_marker_actions(groups, [group_id(g) for g in groups], counter)[0]
    actions.append(link("I05", "Travel (MOC)", "- [[Dresden]]"))
    deps.annotate(actions)
    assert [(a["action"], a.get("depends_on")) for a in actions] == [
        ("move_note", None), ("move_note", None),
        ("insert_under_marker", ["I02"]),      # insert target_path, move destination
        ("insert_under_marker", ["I01"]),      # insert content, move destination
        ("link_to_moc", ["I02"]),              # move parent_mocs
    ]


def test_every_named_id_runs_earlier_in_hashis_order():
    for provider in deps.PROVIDER_KINDS:
        for dependent in deps.DEPENDENT_KINDS:
            assert HASHI_KIND_ORDER.index(provider) < HASHI_KIND_ORDER.index(dependent)
    actions = [new_moc(), move(), *(copy.deepcopy(a) for a, _ in NEEDS.values())]
    deps.annotate(actions)
    kind_of = {a["id"]: a["action"] for a in actions[:2]}
    for action in actions[2:]:
        for named in action["depends_on"]:
            assert HASHI_KIND_ORDER.index(kind_of[named]) < HASHI_KIND_ORDER.index(action["action"])


# ── withdraw ────────────────────────────────────────────────────────────────

def test_withdraw_takes_a_chain_of_three_whatever_the_list_order():
    a = relationship("I02", depends_on=["I01"])
    b = insert("I03") | {"depends_on": ["I02"]}
    c = delete("I04", ["I03"])
    for chain in ([a, b, c], [c, b, a]):
        actions = [*copy.deepcopy(chain), link("I05", depends_on=["I09"]), link("I06")]
        gone = deps.withdraw(actions, {"I01"})
        assert [w["id"] for w in gone] == ["I02", "I03", "I04"]
        assert [x["id"] for x in actions] == ["I05", "I06"]


def test_withdraw_returns_the_actions_with_their_dependencies_unchanged():
    dependent = delete("I04", ["I01", "I02"])
    actions = [move("I02"), dependent]
    assert deps.withdraw(actions, {"I01"}) == [delete("I04", ["I01", "I02"])]
    assert actions == [move("I02")]


def test_withdraw_keeps_an_empty_or_absent_depends_on():
    absent = {"id": "I05", "action": "delete_source", "source_path": "100 Inbox/b.md", "reason": "r"}
    actions = [delete("I04", ()), absent]
    before = copy.deepcopy(actions)
    assert deps.withdraw(actions, {"I01"}) == []
    assert actions == before


def test_a_survivor_keeps_its_whole_depends_on():
    actions = [move("I01"), delete("I04", ["I01"]), delete("I05", ["I09"])]
    deps.withdraw(actions, {"I09"})
    assert actions == [move("I01"), delete("I04", ["I01"])]


def test_withdraw_without_a_drop_changes_nothing_and_keeps_the_callers_set():
    actions = [move("I01"), delete("I04", ["I01"])]
    assert deps.withdraw(actions, set()) == []
    assert len(actions) == 2
    dropped = {"I01"}
    deps.withdraw(actions[1:], dropped)
    assert dropped == {"I01"}


def test_an_action_without_an_id_is_withdrawn_but_causes_nothing():
    def nameless(*ids):
        return {k: v for k, v in delete(depends_on=ids).items() if k != "id"}
    unrelated = delete("I05", [None])
    actions = [nameless("I01"), relationship("I02", depends_on=["I01"]), nameless("I02"), unrelated]
    assert deps.withdraw(actions, {"I01"}) == [
        nameless("I01"), relationship("I02", depends_on=["I01"]), nameless("I02")]
    assert actions == [unrelated]


def test_a_withheld_move_takes_its_entry_and_the_deletion():
    actions = [new_moc(), move(), link(), relationship(line="up:: [[Garden (MOC)]]"), delete()]
    deps.annotate(actions)
    actions = [a for a in actions if a["id"] != "I01"]
    assert [w["id"] for w in deps.withdraw(actions, {"I01"})] == ["I10", "I20"]
    assert [a["id"] for a in actions] == ["I02", "I11"]
