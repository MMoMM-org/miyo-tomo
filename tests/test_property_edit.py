#!/usr/bin/env python3
# version: 0.1.0
"""tests/test_property_edit.py — reading one property and building its one action (spec 053 T1.2).

``frontmatter`` is what Kado returns: the block as Obsidian parsed it, ``{}`` when it could not.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tomo" / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

import hashi_stand_in as hashi  # noqa: E402
from lib import property_edit as pe  # noqa: E402
from lib import set_check  # noqa: E402

PATH = "Recipes/Okonomiyaki.md"
FOOD, COOKING = "[[Food (MOC)]]", "[[Cooking (MOC)]]"


def note(block: str) -> str:
    return f"---\n{block}\n---\n# Okonomiyaki\n\nup: not a property\n"


def read(block: str, frontmatter: object, name: str = "up") -> pe.Property:
    return pe.read(note(block), frontmatter, name)


def changed(prop: pe.Property, value: object) -> dict:
    """The action, after the set check and Hashi's schema have accepted it."""
    action, cause = pe.build(prop, PATH, value, next_id=lambda: "I01")
    assert cause is None
    assert set_check.schema_checked()
    assert set_check.action_failures([action], "5") == [None]
    hashi.SCHEMA.validate(envelope(action))
    return action


def envelope(action: dict) -> dict:
    return {"schema_version": "5", "type": "tomo-instructions", "source_suggestions": None,
            "generated": "2027-01-02T10:00:00Z", "profile": None, "tomo_version": "0.0.0",
            "action_count": 1, "actions": [action]}


# ── Reading ──────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("block, value, state, texts", [
    (f'up: "{FOOD}"', FOOD, "text", (FOOD,)),
    (f'up:\n  - "{FOOD}"\n  - "{COOKING}"', [FOOD, COOKING], "list", (FOOD, COOKING)),
    (f'up: ["{FOOD}"]', [FOOD], "list", (FOOD,)),
    (f'up:\n  - ""\n  - "{FOOD}"', ["", FOOD], "list", ("", FOOD)),
    ("up:", None, "empty", ()),
    ("up: ~", None, "empty", ()),
    ("up: null", None, "empty", ()),
    ('up: ""', "", "empty", ()),
    ('up: "  "', "  ", "empty", ()),
    ("up: []", [], "empty", ()),
    ('up: [""]', [""], "empty", ()),
])
def test_reads_state_and_raw_value(block, value, state, texts):
    prop = read(block, {"up": value})
    assert (prop.state, prop.value, prop.texts, prop.cause) == (state, value, texts, None)


@pytest.mark.parametrize("text, frontmatter", [
    (note("title: x"), {"title": "x"}),
    (note("# only a comment"), {}),
    ("---\n---\nbody", {}),
    ("no frontmatter\nup: x\n", {}),
    ("", {}),
    ("---\nup: a rule above, never closed\n", {}),
    ("---\n\na: b: c\n\ntail\n", {}),
])
def test_absent(text, frontmatter):
    prop = pe.read(text, frontmatter, "up")
    assert (prop.name, prop.state, prop.texts, prop.cause) == ("up", "absent", (), None)


@pytest.mark.parametrize("key, wanted", [("Up", "up"), ("up", "UP"), ("Übersicht", "übersicht")])
def test_key_is_found_in_any_case_and_keeps_its_spelling(key, wanted):
    prop = read(f'{key}: "{FOOD}"', {key: FOOD}, wanted)
    assert (prop.name, prop.state) == (key, "text")
    assert changed(prop, COOKING)["property"] == key


@pytest.mark.parametrize("block, frontmatter", [
    ("up: a\nUp: b", {"up": "a", "Up": "b"}),
    ("up: a\nUp: b", {"up": "a"}),
    ("up: a", {"up": "a", "Up": "b"}),
])
def test_two_keys_that_differ_in_case_are_not_certain(block, frontmatter):
    assert read(block, frontmatter).cause == pe.CAUSE_TWO_KEYS


def test_two_such_keys_do_not_block_another_property():
    assert read("up: a\ntag: b\nTag: c", {"up": "a", "tag": "b", "Tag": "c"}).state == "text"


@pytest.mark.parametrize("block", [
    "up: [a", 'up: "a', "a: b: c", "just text", "- a\n- b", "~", "up: a\nup: b", "title: a\ntitle: b", "up: @x",
])
def test_unreadable_block_is_blocked_although_kado_answers_empty(block):
    prop = read(block, {})
    assert (prop.state, prop.cause) == ("blocked", pe.CAUSE_UNREADABLE)


@pytest.mark.parametrize("escape", [r"\UFFFFFFFF", r"\U00110000"])
def test_unreadable_by_an_escape_beyond_unicode(escape):
    block = f'title: "{escape}"\nup: a # b'
    assert read(block, {}).cause == pe.CAUSE_UNREADABLE
    assert pe.has_comment(note(block)) is False


def test_unreadable_by_too_deep_nesting():
    assert read("up: " + "[" * 5000 + "]" * 5000, {}).cause == pe.CAUSE_UNREADABLE


@pytest.mark.parametrize("block, frontmatter", [
    ("title: x", {"title": "x", "up": FOOD}),       # in Kado's answer only
    (f'title: x\nup: "{FOOD}"', {"title": "x"}),    # in the text only
    (f'up: "{FOOD}"', {"Up": FOOD}),                # renamed since
    ("title: x", {}),                               # PyYAML reads the block, Obsidian did not
    (f'up: "{FOOD}"', {"up": COOKING}),             # another text since
    (f'up: "{FOOD}"', {"up": None}),
    ("up:", {"up": FOOD}),
    (f'up: "{FOOD}"', {"up": [FOOD]}),
    (f'up: ["{FOOD}"]', {"up": FOOD}),
    (f'up: ["{FOOD}", "{COOKING}"]', {"up": [FOOD]}),
    (f'up: ["{FOOD}", "{COOKING}"]', {"up": [COOKING, FOOD]}),
    (f'up: ["{FOOD}"]', {"up": []}),
    ("up:", {"up": []}),                            # both empty, but not the same for Hashi
    ('up: "null"', {"up": None}),
    ("up:", {"up": ""}),
    ("up: null", {"up": "null"}),
    ("up: ~", {"up": "~"}),
    ("up: [~]", {"up": ["~"]}),
    (f'up: "{FOOD}"', None),
    ("title: x", "title: x"),
])
def test_text_and_kado_disagree(block, frontmatter):
    prop = read(block, frontmatter)
    assert (prop.state, prop.cause) == ("blocked", pe.CAUSE_NOT_INDEXED)


def test_property_in_kados_answer_of_a_note_without_frontmatter():
    assert pe.read("body", {"up": FOOD}, "up").cause == pe.CAUSE_NOT_INDEXED


@pytest.mark.parametrize("block, value", [
    ("up: 5", 5), ("up: true", True), ("up: 1.5", 1.5), ("up:\n  a: b", {"a": "b"}),
    ("up: [[Food]]", [["Food"]]), ("up:\n  -", [None]), (f'up: ["{FOOD}", 3]', [FOOD, 3]),
])
def test_other_values_are_named_and_kept(block, value):
    prop = read(block, {"up": value})
    assert (prop.state, prop.cause, prop.value, prop.texts) == ("other", pe.CAUSE_OTHER_VALUE, value, ())


@pytest.mark.parametrize("written, value", [
    ("2027-01-02", "2027-01-02"), ("2027-13-45", "2027-13-45"), ("yes", "yes"), ("Off", "Off"),
    ("12:30:45", "12:30:45"), ("0777_1", "0777_1"), (r'"a\tb"', "a\tb"), ("'it''s'", "it's"),
    ("one\n  two", "one two"), (">-\n  one\n  two", "one two"), ("|\n  one", "one\n"),
])
def test_expected_is_kados_value_where_pyyaml_reads_another_type(written, value):
    prop = read(f"up: {written}", {"up": value})
    assert prop.state == "text"
    assert changed(prop, COOKING)["expected"] == value


def test_crlf_note_and_byte_order_mark():
    text = "\ufeff" + note(f'up: "{FOOD}"').replace("\n", "\r\n")
    assert pe.read(text, {"up": FOOD}, "up").state == "text"


# ── The new value ────────────────────────────────────────────────────────────


@pytest.mark.parametrize("block, current, texts, multi, value", [
    ("up: a", "a", ["a", "b"], True, ["a", "b"]),
    ("up: a", "a", ["b"], True, "b"),
    ("up: a", "a", ["b"], False, "b"),
    ("up: [a]", ["a"], ["a", "b"], True, ["a", "b"]),
    ("up: [a]", ["a"], ["b"], True, ["b"]),
    ("up: [a]", ["a"], ["b"], False, ["b"]),
    ("up: [a, b]", ["a", "b"], ["c", "b"], False, ["c", "b"]),
    ('up: ["", a]', ["", "a"], ["", "b"], False, ["", "b"]),
    ('up: [a, b]', ["a", "b"], ["", "a", "b"], False, ["", "a", "b"]),
    ("up:", None, ["a"], True, ["a"]),
    ("up:", None, ["a"], False, "a"),
    ("up: []", [], ["a"], False, ["a"]),
    ("x: y", "-", ["a"], True, ["a"]),
    ("x: y", "-", ["a"], False, "a"),
])
def test_new_value_keeps_the_form(block, current, texts, multi, value):
    prop = read(block, {"x": "y"} if current == "-" else {"up": current})
    assert pe.new_value(prop, texts, multi=multi) == (value, None)


@pytest.mark.parametrize("block, current, texts", [
    ("up: a", "a", ["a", "b"]), ("up: [a]", ["a"], ["a", "b"]), ("up:", None, ["a", "b"]),
    ("up: [a, b]", ["a", "b"], ["a", "b", "c"]), ('up: ["", a]', ["", "a"], ["", "a", "b"]),
    ('up: ["", a]', ["", "a"], ["a", "b"]),
])
def test_single_value_does_not_grow(block, current, texts):
    assert pe.new_value(read(block, {"up": current}), texts, multi=False) == (None, pe.CAUSE_SINGLE_VALUE)


def test_new_value_without_a_certain_property_or_without_texts():
    assert pe.new_value(read("up: 5", {"up": 5}), ["a"]) == (None, pe.CAUSE_OTHER_VALUE)
    assert pe.new_value(read("up: a", {"up": "a"}), [" "]) == (None, pe.CAUSE_NO_VALUE)
    assert pe.new_value(read("up: a", {"up": "a"}), []) == (None, pe.CAUSE_NO_VALUE)


# ── The action ───────────────────────────────────────────────────────────────


def test_list_action_is_the_one_of_the_design():
    prop = read(f'up: ["{FOOD}"]', {"up": [FOOD]})
    assert changed(prop, [FOOD, COOKING]) == {
        "id": "I01", "action": "edit_frontmatter", "path": PATH, "property": "up", "operation": "set",
        "value": [FOOD, COOKING], "expected": [FOOD]}


@pytest.mark.parametrize("block, value", [("up:", None), ('up: ""', ""), ("up: []", []), ("up: a", "a")])
def test_present_property_carries_expected(block, value):
    action = changed(read(block, {"up": value}), ["x"])
    assert action["expected"] == value and type(action["expected"]) is type(value)
    assert "expected_absent" not in action


def test_absent_property_carries_expected_absent():
    action = changed(read("title: x", {"title": "x"}, "related"), ["x"])
    assert (action["property"], action["expected_absent"]) == ("related", True)
    assert "expected" not in action


@pytest.mark.parametrize("block, frontmatter, cause", [
    ("up: [a", {}, pe.CAUSE_UNREADABLE), ("up: a", {"x": "y"}, pe.CAUSE_NOT_INDEXED),
    ("up: a\nUp: b", {"up": "a", "Up": "b"}, pe.CAUSE_TWO_KEYS), ("up: 5", {"up": 5}, pe.CAUSE_OTHER_VALUE),
])
def test_no_action_and_no_id_without_a_certain_property(block, frontmatter, cause):
    assert pe.build(read(block, frontmatter), PATH, ["x"], next_id=pytest.fail) == (None, cause)


@pytest.mark.parametrize("value", [None, "", " ", [], [""], 5, ["a", 5], ["a", None], {"a": "b"}])
def test_no_action_for_a_value_that_is_no_text(value):
    prop = read("up: a", {"up": "a"})
    assert pe.build(prop, PATH, value, next_id=pytest.fail) == (None, pe.CAUSE_NO_VALUE)


@pytest.mark.parametrize("block, value", [("up: a", "a"), ("up: [a, b]", ["a", "b"])])
def test_no_action_for_the_value_that_is_there(block, value):
    assert pe.build(read(block, {"up": value}), PATH, value, next_id=pytest.fail) == (None, pe.CAUSE_NO_CHANGE)


def test_action_shares_no_list_with_its_input():
    current, wanted = ["a"], ["a", "b"]
    action = changed(read("up: [a]", {"up": current}), wanted)
    current.append("later")
    wanted.append("later")
    assert (action["expected"], action["value"]) == (["a"], ["a", "b"])


def test_hashi_applies_it_and_refuses_it_after_an_edit():
    text = note(f'title: x\nup: ["{FOOD}"]')
    doc = envelope(changed(pe.read(text, {"title": "x", "up": [FOOD]}, "up"), [FOOD, COOKING]))
    done = hashi.apply({PATH: text}, doc)
    assert done.outcomes == {"I01": hashi.APPLIED}
    assert hashi.properties(done.files[PATH])[0] == {"title": "x", "up": [FOOD, COOKING]}
    edited = text.replace("Food", "Drinks")
    late = hashi.apply({PATH: edited}, doc)
    assert (late.files[PATH], late.refused) == (edited, {"I01": "expected"})


# ── Comments ─────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("block", [
    "# first\nup: a", "up: a # behind", "up: a\n# last", "up:\n  - a\n  # between\n  - b", "up: [a, # inside\n  b]",
    "tags: #topic", "up: |  # header\n  text", "up: >  # header\n  text",
    "up: |\n  text\n# after", '"a#b": "c#d" # real', "#",
])
def test_comment_is_found(block):
    assert pe.has_comment(note(block)) is True


@pytest.mark.parametrize("block", [
    'tags: "#topic"', "tags: ['#a', \"# b\"]", "tags: [a#b, topic/c#]", "up: a#b", "up: |\n  # a heading\n  text",
    "up: >-\n  one\n  # two", '"# key": a', 'up: "one\n  # two"', "up: a", "",
])
def test_no_comment(block):
    assert pe.has_comment(note(block)) is False


def test_comment_only_counts_in_a_readable_frontmatter():
    assert pe.has_comment("# heading\n\ntext # more\n") is False
    assert pe.has_comment(note("up: a")) is False                  # the body holds a heading
    assert pe.has_comment(note("up: [a # broken")) is False
    assert pe.has_comment(note("up: a # b").replace("\n", "\r\n")) is True


# ── Privacy ──────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("block", ["secret: [a", "secret: a\nsecret: b", "secret: a"])
def test_nothing_is_printed(block, capsys):
    prop = read(block, {})
    assert "secret" not in prop.cause
    assert capsys.readouterr() == ("", "")
