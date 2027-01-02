#!/usr/bin/env python3
# version: 0.2.2
"""tests/test_connect_tags.py — which tags a note may get and the one action that adds them (spec 053 T1.4)."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tomo" / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

import hashi_stand_in as hashi  # noqa: E402
from lib import connect_tags as ct  # noqa: E402
from lib import ctx_inventory, set_check  # noqa: E402
from lib import property_edit as pe  # noqa: E402

PATH = "Recipes/Okonomiyaki.md"


def _prefix(known: list, *, wildcard: bool, proposable: bool) -> dict:
    return {"description": "x", "known_values": known, "wildcard": wildcard, "proposable": proposable,
            "required_for": []}


# The real inventory, so that a change of its shape shows here.
PREFIXES = ctx_inventory.connect_context({}, {"tags": {"prefixes": {
    "topic": _prefix(["cooking/japan", "Travel"], wildcard=True, proposable=True),
    "status": _prefix(["inwork/💭", "done"], wildcard=False, proposable=True),
    "type": _prefix(["note/normal"], wildcard=False, proposable=False),
    "Raindrop": _prefix(["japan"], wildcard=True, proposable=False),
    "year": _prefix([2026], wildcard=False, proposable=True),
    True: _prefix(["x"], wildcard=True, proposable=True),                    # "on:" in the file
}}}).inventory["tag_prefixes"]


def note(block: str) -> str:
    return f"---\n{block}\n---\n# Okonomiyaki\n"


def prop_of(block: str, frontmatter: dict) -> pe.Property:
    return ct.read(note(block), frontmatter)


def listed(*tags: str) -> pe.Property:
    return pe.Property("tags", pe.LIST, list(tags), tuple(tags))


ABSENT = pe.Property("tags", pe.ABSENT)


# ── Who may name which tag ───────────────────────────────────────────────────


@pytest.mark.parametrize("tag, spelled", [
    ("topic/cooking/japan", "topic/cooking/japan"),
    ("topic/new/thing", "topic/new/thing"),
    ("status/inwork/💭", "status/inwork/💭"),
    ("#topic/new", "topic/new"),
    (" topic/new ", "topic/new"),
    ("year/2026", "year/2026"),
    ("TOPIC/travel", "topic/Travel"),
    ("Topic/New", "topic/New"),
    ("STATUS/Done", "status/done"),
])
def test_tomos_tag_is_accepted_in_the_spelling_of_the_configuration(tag, spelled):
    assert ct.check(tag, PREFIXES, by="tomo") == (spelled, None)


@pytest.mark.parametrize("tag, cause", [
    ("type/note/normal", ct.CAUSE_NOT_PROPOSABLE),
    ("type/other", ct.CAUSE_NOT_PROPOSABLE),
    ("Raindrop/japan", ct.CAUSE_NOT_PROPOSABLE),
    ("recipe", ct.CAUSE_NOT_PROPOSABLE),
    ("topics/x", ct.CAUSE_NOT_PROPOSABLE),
    ("on/x", ct.CAUSE_NOT_PROPOSABLE),
    ("true/x", ct.CAUSE_NOT_PROPOSABLE),
    ("status/open", ct.CAUSE_UNKNOWN),
    ("status/inwork", ct.CAUSE_UNKNOWN),
    ("status", ct.CAUSE_UNKNOWN),
    ("topic", ct.CAUSE_UNKNOWN),
])
@pytest.mark.parametrize("by, confirmed", [("tomo", False), ("tomo", True), ("User", True), (None, True)])
def test_tomos_tag_is_refused_also_when_confirmed(tag, cause, by, confirmed):
    assert ct.check(tag, PREFIXES, by=by, confirmed=confirmed) == (None, cause)


@pytest.mark.parametrize("tag", [
    "type/note/normal", "Raindrop/anything", "recipe", "other/x", "topic/new", "topic", "Status/Done", "TYPE/Note/Normal",
    "on/x",
])
def test_users_tag_needs_no_proposable_prefix_and_stays_as_typed(tag):
    assert ct.check(f"#{tag}", PREFIXES, by="user") == (tag, None)


@pytest.mark.parametrize("tag", ["status/open", "type/other", "status"])
def test_users_unknown_value_waits_for_the_confirmation(tag):
    assert ct.check(tag, PREFIXES, by="user") == (None, ct.CAUSE_UNKNOWN)
    assert ct.check(tag, PREFIXES, by="user", confirmed="no") == (None, ct.CAUSE_UNKNOWN)
    assert ct.check(tag, PREFIXES, by="user", confirmed=True) == (tag, None)


def test_without_prefixes_only_the_user_adds_tags():
    assert ct.check("topic/x", [], by="tomo") == (None, ct.CAUSE_NOT_PROPOSABLE)
    assert ct.check("topic/x", [], by="user") == ("topic/x", None)


def test_of_two_prefixes_that_differ_in_case_the_exact_one_counts():
    both = [{"name": "Topic", "wildcard": True, "proposable": False, "known_values": []},
            {"name": "topic", "wildcard": True, "proposable": True, "known_values": []}]
    assert ct.check("topic/x", both, by="tomo") == ("topic/x", None)
    assert ct.check("Topic/x", both, by="tomo") == (None, ct.CAUSE_NOT_PROPOSABLE)


# ── What Obsidian accepts ────────────────────────────────────────────────────


@pytest.mark.parametrize("tag", [
    "", " ", "#", "##x", "a b", "a\tb", "a\u00a0b", "a\ufeffb", "a\nb", "2026", "#2026", "a#b", "a/", "/a", "a//b", "a,b",
    "a\u200bb", "a\u2e00b", *(f"a{c}b" for c in "'!\"$%&()*+.:;<=>?@^`{|}~[]\\"), None, 5, ["a"],
])
@pytest.mark.parametrize("by", ["tomo", "user"])
def test_what_is_no_tag_is_refused_for_everybody(tag, by):
    assert ct.check(tag, PREFIXES, by=by, confirmed=True) == (None, ct.CAUSE_INVALID)


@pytest.mark.parametrize("tag", ["küche", "日本/料理", "💭", "60-00", "2026/07", "y2026", "_", "a-b_c", "٣"])
def test_other_scripts_emoji_and_digits_with_more_are_tags(tag):
    assert ct.check(tag, PREFIXES, by="user") == (tag, None)


# ── Which property ───────────────────────────────────────────────────────────


@pytest.mark.parametrize("block, frontmatter, name, state", [
    ("tags: [a]", {"tags": ["a"]}, "tags", pe.LIST),
    ("Tags: a", {"Tags": "a"}, "Tags", pe.TEXT),
    ("TAGS: [a]", {"TAGS": ["a"]}, "TAGS", pe.LIST),
    ("tags:", {"tags": None}, "tags", pe.EMPTY),
    ("title: x", {"title": "x"}, "tags", pe.ABSENT),
])
def test_the_property_that_is_there_is_used(block, frontmatter, name, state):
    prop = prop_of(block, frontmatter)
    assert (prop.name, prop.state, prop.cause) == (name, state, None)


@pytest.mark.parametrize("block, frontmatter, cause", [
    ("tag: a", {"tag": "a"}, ct.CAUSE_OLD_PROPERTY),
    ("TAG: [a]", {"TAG": ["a"]}, ct.CAUSE_OLD_PROPERTY),
    ("tag:", {"tag": None}, ct.CAUSE_OLD_PROPERTY),
    ("tag: a, b", {"tag": "a, b"}, ct.CAUSE_OLD_PROPERTY),
    ("tag: 5", {"tag": 5}, ct.CAUSE_OLD_PROPERTY),
    ("tags: [a]\ntag: b", {"tags": ["a"], "tag": "b"}, ct.CAUSE_TWO_PROPERTIES),
    ("tags:\ntag: b", {"tags": None, "tag": "b"}, ct.CAUSE_TWO_PROPERTIES),
    ("tags: [a]\ntag:", {"tags": ["a"], "tag": None}, ct.CAUSE_TWO_PROPERTIES),
    ("tags: 5\ntag: b", {"tags": 5, "tag": "b"}, ct.CAUSE_TWO_PROPERTIES),
    ("tags: a, b", {"tags": "a, b"}, ct.CAUSE_SEVERAL_IN_ONE),
    ("tags: a,b", {"tags": "a,b"}, ct.CAUSE_SEVERAL_IN_ONE),
    ("tags: a b", {"tags": "a b"}, ct.CAUSE_SEVERAL_IN_ONE),
    ('tags: "a\\tb"', {"tags": "a\tb"}, ct.CAUSE_SEVERAL_IN_ONE),
    ("tags: 2026", {"tags": 2026}, pe.CAUSE_OTHER_VALUE),
    ("tags: [a, 5]", {"tags": ["a", 5]}, pe.CAUSE_OTHER_VALUE),
    ("tags: [a", {}, pe.CAUSE_UNREADABLE),
    ("tags: [a]", {"tags": ["b"]}, pe.CAUSE_NOT_INDEXED),
    ("tag: a", {"title": "x"}, pe.CAUSE_NOT_INDEXED),
    ("tags: [a]\ntag: b", {"tags": ["a"]}, pe.CAUSE_NOT_INDEXED),
    ("tags: a\nTags: b", {"tags": "a", "Tags": "b"}, pe.CAUSE_TWO_KEYS),
    ("tags: a\nTags: b\ntag: c", {"tags": "a", "Tags": "b", "tag": "c"}, pe.CAUSE_TWO_KEYS),
])
def test_not_certain_property_has_a_cause_and_gets_no_tag(block, frontmatter, cause):
    prop = prop_of(block, frontmatter)
    assert prop.cause == cause
    assert ct.new_value(prop, ["topic/x"]) == (None, cause)
    assert ct.build(prop, PATH, ["topic/x"], next_id=pytest.fail) == (None, cause)


def test_a_comma_or_blank_in_a_list_entry_does_not_matter():
    prop = prop_of('tags: ["a b", "c,d"]', {"tags": ["a b", "c,d"]})
    assert ct.new_value(prop, ["e"]) == (["a b", "c,d", "e"], None)


# ── Already there ────────────────────────────────────────────────────────────


@pytest.mark.parametrize("there", ["topic/x", "#topic/x", "Topic/X", "#TOPIC/x", " topic/x ", "# topic/x"])
def test_a_tag_of_the_note_is_left_out(there):
    assert ct.missing(["topic/X", "topic/y"], listed("a", there)) == ["topic/y"]
    assert ct.missing(["topic/X", "topic/y"], ABSENT, [there]) == ["topic/y"]


def test_only_the_same_tag_counts_as_there():
    wanted = ["topic", "topic/x/y", "strasse"]
    assert ct.missing(wanted, listed("topic/x"), ["straße", "##topic"]) == wanted


def test_a_tag_named_twice_is_kept_once_in_the_first_spelling():
    assert ct.missing(["b", "#a", "A", "B"], ABSENT) == ["b", "a"]


# ── Tags in the text ─────────────────────────────────────────────────────────


@pytest.mark.parametrize("line, tags", [
    ("#küche and #日本/料理, #status/inwork/💭.", ["küche", "日本/料理", "status/inwork/💭"]),
    ("#a #a-b_c/2 #2026/07", ["a", "a-b_c/2", "2026/07"]),
    ("(#a) **#b** | #c | > #d\t#e", ["a", "b", "c", "d", "e"]),
    ("#a, #b! #c", ["a", "b", "c"]),
    ("#topic/ end", ["topic"]),
    ("#a #A #a", ["a", "A"]),
    ("# A heading with #a", ["a"]),
    ("- [ ] #task", ["task"]),
    ("`code` #a `more`", ["a"]),
    ("a stray ` and #a", ["a"]),
    ("``x ` #no`` #a", ["a"]),
    (r"\`#a and `", ["a"]),
    ("[[Note#no|name]] #a", ["a"]),
    ("[text #a](path#no)", ["a"]),
    ("](see #a)", ["a"]),
    ("    #indented", ["indented"]),
    ("%% #comment %%", ["comment"]),
])
def test_a_tag_of_the_text_is_seen(line, tags):
    assert ct.in_text(f"start\n{line}\nend") == tags


@pytest.mark.parametrize("line", [
    "# Heading", "## Heading", "##x", "#", "#2026", "C#x", "ü#x", "a/#x", "&#39;", "&#x27;", r"\#x", "`#x`", "``a ` #x``", "`` #x ``", "`a```#x`",
    "[[#x]]", "[[Note (old)#x]]", "![[Note (old)#x|#y]]", "[t](#x)", "[t](a_(b)#x)", "[t](<my note (1)#x>)",
    '[t](a "#x")', "https://a.de/b(1)#x", "obsidian://open?#x", "<https://a.de/?#x>",
])
def test_what_is_no_tag_of_the_text_is_not_seen(line):
    assert ct.in_text(f"start\n{line}\nend") == []


@pytest.mark.parametrize("text, tags", [
    ("```\n#no\n```\n#a", ["a"]),
    ("```python\n#no\n```  \n#a", ["a"]),
    ("~~~\n#no\n```\n#no\n~~~\n#a", ["a"]),
    ("````\n```\n#no\n````\n#a\n\n```\n#no\n```\n#b", ["a", "b"]),
    ("   ```\n#no\n   ```\n#a", ["a"]),
    ("- ```js\n  #no\n  ```\n\nWir sind in der #küche.", ["küche"]),
    ("* ```\n  #no\n  ```\n#a", ["a"]),
    ("+ ~~~\n  #no\n  ~~~\n#a", ["a"]),
    ("1. ```\n   #no\n   ```\n#a", ["a"]),
    ("12) ```\n    #no\n    ```\n#a", ["a"]),
    ("- [ ] ```\n  #no\n  ```\n#a", ["a"]),
    ("1. [x] ```\n   #no\n   ```\n#a", ["a"]),
    ("- 1. * ```\n       #no\n       ```\n#a", ["a"]),
    ("- x\n\t- ```\n\t  #no\n\t  ```\n#a", ["a"]),
    ("- ```\n#no\n```\n#a", ["a"]),
    ("1. x\n\n    ```\n    #no\n    ```\n#a", ["a"]),
    ("```\n- ```\n#no\n```\n#a", ["a"]),
    ("```\n> ```\n#no\n```\n#a", ["a"]),
    ("> ```\n> #no\n> ```\n> #a", ["a"]),
    ("> [!note]\n> ```js\n> #no\n> ```\n\n#a", ["a"]),
    (">```\n>#no\n>```\n#a", ["a"]),
    ("> > ```\n> > #no\n> > ```\n> #a", ["a"]),
    ("> - ```\n>   #no\n>   ```\n> #a", ["a"]),
    ("- > ```\n  > #no\n  > ```\n- #a", ["a"]),
    ("```not `a` fence\n#a\n```", ["a"]),
    ("```\n#no\n`````\n#a", ["a"]),
    ("```\n#no\n```\n#a\n```\n#no\n```", ["a"]),
    ("one `\n#a\n` two", ["a"]),
])
def test_a_code_block_holds_no_tag_and_hides_none_after_it(text, tags):
    assert ct.in_text(text) == tags
    assert ct.in_text(text.replace("\n", "\r\n")) == tags


@pytest.mark.parametrize("text, tags", [
    ("#a\n```\n#b", ["a", "b"]),
    ("- ```js\n  #a\n\n#b", ["a", "b"]),
    ("````\n#a\n```\n#b", ["a", "b"]),
    ("~~~\n#a\n```\n#no\n```\n#b", ["a", "b"]),
    ("```js\n#a\n````js\n#b\n```js\n#c", ["a", "b", "c"]),
    ("> ```\n> #a\n\n#b\n\n```\n#no\n```\n#c", ["a", "b", "c"]),
    ("> > ```\n> > #a\n> #b\n> > ```\n> > #no\n> > ```\n#c", ["a", "b", "c"]),
    ("> ```js\n> #a\n\n> ```\n> #no\n> ```\n#b", ["a", "b"]),
    ("````js\n#a\n```\n#no\n```\n#b", ["a", "b"]),
    ("-```\n#a\n```", ["a"]),
])
def test_a_fence_that_never_closes_hides_nothing(text, tags):
    assert ct.in_text(text) == tags


def test_many_open_fences_are_read_in_one_go(monkeypatch):
    looks = []
    monkeypatch.setattr(ct, "_closing", lambda *args, real=ct._closing: looks.append(1) or real(*args))
    for line in ("```js", "> ```js", "- ~~~"):
        assert ct.in_text(f"{line}\n" * 50 + "#a") == ["a"]
    assert len(looks) == 3


@pytest.mark.parametrize("text, tags", [
    ('---\ntitle: "x #no"\n# no\n#no\n---\n#a', ["a"]),
    ("\ufeff---\n#no\n---\n#a", ["a"]),
    ("---\nx: |\n  ```\n---\n#a", ["a"]),
    ("---\n#a", ["a"]),
    ("#a", ["a"]),
    ("", []),
])
def test_only_the_body_is_read(text, tags):
    assert ct.in_text(text) == tags


def test_a_tag_of_the_text_is_not_proposed_again():
    assert ct.missing(["küche", "x"], ABSENT, ct.in_text("Wir sind in der #Küche.")) == ["x"]


# ── The change ───────────────────────────────────────────────────────────────


@pytest.mark.parametrize("block, current, value", [
    ("tags: [recipe]", ["recipe"], ["recipe", "topic/x", "y"]),
    ('tags: ["#Zed", a, A, "", "#Zed"]', ["#Zed", "a", "A", "", "#Zed"], ["#Zed", "a", "A", "", "#Zed", "topic/x", "y"]),
    ("tags: Recipe", "Recipe", ["Recipe", "topic/x", "y"]),
    ('tags: "#Recipe"', "#Recipe", ["#Recipe", "topic/x", "y"]),
    ("tags:", None, ["topic/x", "y"]),
    ('tags: ""', "", ["topic/x", "y"]),
    ("tags: []", [], ["topic/x", "y"]),
])
def test_new_tags_follow_the_old_ones_in_one_action(block, current, value):
    text, frontmatter = note(f"title: x\n{block}"), {"title": "x", "tags": current}
    action, cause = ct.build(ct.read(text, frontmatter), PATH, ["#topic/x", "y", "Y"], next_id=lambda: "I01")
    assert cause is None
    assert action == {"id": "I01", "action": "edit_frontmatter", "path": PATH, "property": "tags", "operation": "set",
                      "value": value, "expected": current}
    done = applied(text, action)
    assert hashi.properties(done.files[PATH])[0] == {"title": "x", "tags": value}


def applied(text: str, action: dict) -> hashi.Run:
    """What Hashi makes of the note, after the set check and the schema have accepted the action."""
    assert set_check.action_failures([action], "5") == [None]
    doc = {"schema_version": "5", "type": "tomo-instructions", "source_suggestions": None,
           "generated": "2027-01-02T10:00:00Z", "profile": None, "tomo_version": "0.0.0", "action_count": 1,
           "actions": [action]}
    done = hashi.apply({PATH: text}, doc)
    assert done.outcomes == {"I01": hashi.APPLIED}
    return done


@pytest.mark.parametrize("text", ["# Okonomiyaki\n", note("title: x")])
def test_one_tag_of_a_note_without_tags_becomes_a_list(text):
    frontmatter = {"title": "x"} if "title" in text else {}
    action, _ = ct.build(ct.read(text, frontmatter), PATH, ["topic/x"], next_id=lambda: "I01")
    assert (action["property"], action["value"], action["expected_absent"]) == ("tags", ["topic/x"], True)
    assert hashi.properties(applied(text, action).files[PATH])[0] == {**frontmatter, "tags": ["topic/x"]}


@pytest.mark.parametrize("block, current", [("tags: [A]", ["A"]), ("tags: A", "A")])
def test_nothing_new_makes_no_action(block, current):
    prop = prop_of(block, {"tags": current})
    for tags in ([], ["a"], ["#A"]):
        assert ct.build(prop, PATH, tags, next_id=pytest.fail) == (None, pe.CAUSE_NO_CHANGE)


def test_no_tags_for_a_note_without_tags_makes_no_action():
    assert ct.build(ABSENT, PATH, [], next_id=pytest.fail) == (None, pe.CAUSE_NO_VALUE)


# ── The basis ────────────────────────────────────────────────────────────────


def test_basis_text_differs_for_every_other_state_of_the_property():
    props = [prop_of("x: y", {"x": "y"}), *(prop_of(block, {name: value}) for block, name, value in [
        ("tags:", "tags", None), ('tags: ""', "tags", ""), ("tags: []", "tags", []), ("tags: a", "tags", "a"),
        ("tags: [a]", "tags", ["a"]), ("tags: [A]", "tags", ["A"]), ("tags: [a, b]", "tags", ["a", "b"]),
        ("tags: [b, a]", "tags", ["b", "a"]), ("Tags: [a]", "Tags", ["a"])])]
    assert len({ct.basis_text(prop) for prop in props}) == len(props)


def test_basis_text_is_stable_and_ignores_the_rest_of_the_note():
    one = ct.read("---\ntags: [ü, 💭]\n---\nbody", {"tags": ["ü", "💭"]})
    two = ct.read("---\ntitle: x\ntags:\n  - ü\n  - 💭\n---\n#other", {"title": "x", "tags": ["ü", "💭"]})
    assert ct.basis_text(one) == ct.basis_text(two) == '["tags", "list", ["\\u00fc", "\\ud83d\\udcad"]]'


# ── Privacy ──────────────────────────────────────────────────────────────────


def test_nothing_is_printed_and_no_cause_names_a_tag(capsys):
    causes = [ct.check("secret", PREFIXES, by="tomo")[1], ct.check("secret x", PREFIXES, by="user")[1],
              prop_of("tags: secret, b", {"tags": "secret, b"}).cause]
    assert "secret" not in "".join(causes)
    assert capsys.readouterr() == ("", "")
