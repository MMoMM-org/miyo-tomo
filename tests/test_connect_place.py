#!/usr/bin/env python3
# version: 0.3.1
"""tests/test_connect_place.py — the place of a relationship and its one action (spec 053 T1.3).

Every action goes through Hashi's schema, the set check and ``hashi_stand_in``; the resulting note is compared.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tomo" / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

import hashi_stand_in as hashi  # noqa: E402
from lib import connect_place as cp  # noqa: E402
from lib import property_edit as pe  # noqa: E402
from lib import relationship_lines as rl  # noqa: E402
from lib import set_check  # noqa: E402
from lib.relationship_producers import relationships_of  # noqa: E402

PATH = "Recipes/Okonomiyaki.md"
VAULT = {"food (moc)": "Maps/Food (MOC).md", "cooking (moc)": "Maps/Cooking (MOC).md", "ramen": "Recipes/Ramen.md",
         "dashi": "Recipes/Dashi.md", "old/garden": "Old/Garden.md", "maps/garden": "Maps/Garden.md",
         "garden": "Old/Garden.md", "maße": "Units/Maße.md", "masse": "Units/Masse.md"}
ROLES = [("parent", "up"), ("peer", "related")]
both = pytest.mark.parametrize("role, key", ROLES)


def config(position="connect_callout", *, double="::", **changes):
    return {role: {"marker": f"{key}{double}", "position": position, "location_type": "inline", "multi": True,
                   "separator": ", ", **changes} for role, key in ROLES}


BARE = {role: {"marker": key, "format": "{{link}}", "position": "frontmatter", "location_type": "frontmatter",
               "multi": role == "peer"} for role, key in ROLES}         # relationship-config.md, section 5


def resolve(target):
    return VAULT.get(target.lower())


def kado(text):
    return hashi.properties(text)[0]


def read(text, role="parent", block=None, heading=None, frontmatter=None):
    return cp.read(text, kado(text) if frontmatter is None else frontmatter,
                   relationships_of(config() if block is None else block), role, resolve=resolve, heading=heading)


def link(name, count=1):
    return cp.link_to(VAULT[name.lower()], count)


def apply(text, *actions):
    doc = {"schema_version": "5", "type": "tomo-instructions", "source_suggestions": None,
           "generated": "2027-01-02T10:00:00Z", "profile": None, "tomo_version": "0.0.0",
           "action_count": len(actions), "actions": list(actions)}
    assert set_check.schema_checked()
    assert set_check.set_failures(doc) == []
    return hashi.apply({PATH: text}, doc)


def done(text, result):
    """The note after the action, after a second run has changed nothing more."""
    action, cause = result
    assert cause is None
    run = apply(text, action)
    assert run.outcomes == {action["id"]: "applied"}
    again = apply(run.files[PATH], action)
    assert again.files[PATH] == run.files[PATH]
    return run.files[PATH]


def ids():
    numbers = iter(range(1, 9))
    return lambda: f"I{next(numbers):02d}"


def add(place, *links):
    return cp.add(place, PATH, links, next_id=ids())


def replace(place, old, new):
    return cp.replace(place, PATH, old, new, next_id=ids())


def fm(*lines, body="# Okonomiyaki\n\ntext\n"):
    return "---\n" + "".join(f"{line}\n" for line in lines) + f"---\n{body}"


CALLOUT = "# Okonomiyaki\n\n> [!connect] Your way around\n> x:: y\n\ntext\n"

# ── Which place ──────────────────────────────────────────────────────────────


@both
@pytest.mark.parametrize("position", ["frontmatter", "connect_callout", None])
def test_a_filled_line_is_used_also_against_the_configuration(role, key, position):
    place = read(f"{key}:: [[Ramen]]\n", role, config(position))
    assert (place.form, place.cause, place.text) == ("line", None, f"{key}:: [[Ramen]]")
    assert place.links == (cp.Link("Ramen", "Recipes/Ramen.md"),)


@both
@pytest.mark.parametrize("position", ["frontmatter", "connect_callout", None])
def test_a_filled_property_is_used_also_against_the_configuration(role, key, position):
    place = read(fm(f'{key}: ["[[Ramen]]"]') + CALLOUT, role, config(position))
    assert (place.form, place.cause, place.text) == ("property", None, f'{key}: ["[[Ramen]]"]')
    assert place.links == (cp.Link("Ramen", "Recipes/Ramen.md"),)


@both
def test_two_filled_places_are_blocked_and_all_links_are_known(role, key):
    place = read(fm(f'{key}: "[[Dashi]]"', body=f"{key}:: [[Ramen]]\n"), role)
    assert (place.form, place.cause) == ("blocked", cp.CAUSE_TWO_PLACES)
    assert [known.inner for known in place.links] == ["Ramen", "Dashi"]
    assert place.text == f'{key}:: [[Ramen]]\n{key}: "[[Dashi]]"'
    assert add(place, link("Food (MOC)")) == (None, cp.CAUSE_TWO_PLACES)
    assert replace(place, "Ramen", link("Food (MOC)")) == (None, cp.CAUSE_TWO_PLACES)


@both
@pytest.mark.parametrize("prop, line, form", [
    ("{}:", "{}:: [[Ramen]]", "line"),
    ('{}: "[[Ramen]]"', "{}::", "property"),
    ("{}:", "text", "property"),
    ("title: x", "{}::", "line"),
    ("title: x", "> - {}::   ", "line"),
])
@pytest.mark.parametrize("position", ["frontmatter", "connect_callout", None])
def test_one_filled_or_the_only_one_there(role, key, prop, line, form, position):
    text = fm(prop.format(key), body=line.format(key) + "\n" + CALLOUT)
    assert read(text, role, config(position)).form == form


@both
@pytest.mark.parametrize("position, form", [
    ("frontmatter", "property"), ("end_of_frontmatter", "property"), ("connect_callout", "line"), (None, "line")])
def test_both_empty_the_configured_one_else_the_line(role, key, position, form):
    assert read(fm(f"{key}:", body=f"{key}::\n"), role, config(position)).form == form


@both
def test_neither_uses_the_configured_place(role, key):
    assert read(CALLOUT, role).form == "callout"
    assert read(CALLOUT, role, config("frontmatter")).form == "property"
    assert read(CALLOUT, role, config(None)).form == "ask"
    assert read(CALLOUT, role, config("top_of_body")).form == "ask"
    assert read("# Okonomiyaki\n", role).form == "ask"


@both
def test_bare_key_configuration_reads_the_property_only(role, key):
    text = f"# Okonomiyaki\n\n{key}date the list [[Dashi]]\n"
    place = read(text, role, BARE)
    assert (place.form, place.cause, place.links) == ("property", None, ())
    after = done(text, add(place, link("Ramen")))
    assert kado(after) == {key: "[[Ramen]]" if role == "parent" else ["[[Ramen]]"]}
    assert after.endswith(text)


@both
def test_location_type_alone_means_a_new_property(role, key):
    assert read(CALLOUT, role, config("connect_callout", location_type="frontmatter")).form == "property"


FRONTMATTER = [BARE, config("frontmatter", location_type="frontmatter"), config("frontmatter", double=""),
               config(None, double="")]


@both
@pytest.mark.parametrize("block", FRONTMATTER)
@pytest.mark.parametrize("prop", ["title: x", "{}:"])
def test_a_filled_line_is_used_with_a_frontmatter_configuration(role, key, block, prop):
    text = fm(prop.format(key), body=f"{key}date the list\n\n> - {key}:: [[Ramen]]\n")
    place = read(text, role, block)
    assert (place.form, place.cause, place.text) == ("line", None, f"{key}:: [[Ramen]]")
    result = replace(place, "Ramen", link("Dashi"))
    assert (result[0]["marker"], result[0]["expected_line"]) == (f"{key}::", f"{key}:: [[Ramen]]")
    assert done(text, result) == text.replace("Ramen", "Dashi")
    if block[role]["multi"]:
        assert done(text, add(place, link("Dashi"))) == text.replace("[[Ramen]]", "[[Ramen]], [[Dashi]]")


@both
@pytest.mark.parametrize("block", FRONTMATTER)
def test_line_and_property_with_a_frontmatter_configuration(role, key, block):
    line = f"{key}:: [[Ramen]]\n"
    assert read(fm(f'{key}: "[[Dashi]]"', body=line), role, block).cause == cp.CAUSE_TWO_PLACES
    assert read(fm(f'{key}: "[[Dashi]]"', body=f"{key}::\n"), role, block).form == "property"
    assert read(f"{key}::\n", role, block).form == "line"


@both
def test_both_empty_with_a_bare_key(role, key):
    text = fm(f"{key}:", body=f"{key}::\n")
    assert read(text, role, BARE).form == "property"
    assert read(text, role, config(None, double="")).form == "line"


@both
@pytest.mark.parametrize("block", [None, *FRONTMATTER])
@pytest.mark.parametrize("value, links", [(" [[Dashi]]", ["Dashi"]), ("", []), (" see below", [])])
def test_marker_in_another_case_is_blocked(role, key, block, value, links):
    for head in ("", "> - "):
        for beside in ("", f"{key}::\n"):
            place = read(f"{head}{key.title()}::{value}\n{beside}{CALLOUT}", role, block)
            assert (place.form, place.cause) == ("blocked", cp.CAUSE_MARKER_UNUSUAL)
            assert place.text == f"{key.title()}::{value}"
            assert [known.inner for known in place.links] == links
            assert add(place, link("Ramen")) == (None, cp.CAUSE_MARKER_UNUSUAL)
    assert read(fm(f"{key}:", body=f"{key.title()}::{value}\n"), role, block).cause == cp.CAUSE_MARKER_UNUSUAL


UNUSUAL = ["> > {}::", ">> - {}::", "{} ::", "**{}**::", "**{}::**", "__{}__::", "[{}::", "({}::", "- [ ] {}::", "> 1. [x] {}::",
           "- **{}** ::", "1) {}::"]


@both
@pytest.mark.parametrize("form", UNUSUAL)
@pytest.mark.parametrize("upper", [False, True])
def test_unusual_marker_line(role, key, form, upper):
    line = form.format(key.upper() if upper else key)
    end = {"[": "]", "(": ")"}.get(line[0], "")
    for block in (None, BARE):
        for value in (f" [[Dashi]]{end}", f"{end}", f" see below{end}"):
            place = read(f"{line}{value}\n{CALLOUT}", role, block)
            assert (place.form, place.cause) == ("blocked", cp.CAUSE_MARKER_UNUSUAL)
            assert place.text and place.text in f"{line}{value}"
        assert [known.inner for known in read(f"{line} [[Dashi]]{end}\n", role, block).links] == ["Dashi"]
    filled = f"{key}:: [[Ramen]]\n"
    assert read(f"{line} [[Dashi]]{end}\n{filled}", role).cause == cp.CAUSE_MARKER_UNUSUAL
    assert read(f"{line}{end}\n{filled}", role).form == "line"


@pytest.mark.parametrize("line", ["update :: [[Dashi]]", "- up [[Dashi]]", "up: [[Dashi]]", "see up:: [[Dashi]]", "**update**:: x"])
def test_other_text_is_no_unusual_marker_line(line):
    assert read(f"{line}\n{CALLOUT}").form == "callout"


def test_unusual_line_for_a_single_colon():
    for line in ("**up**: [[Dashi]]", "up : [[Dashi]]", "- [ ] Up: [[Dashi]]"):
        assert read(f"{line}\n", block=config(double=":")).cause == cp.CAUSE_MARKER_UNUSUAL


# ── What is not visible ──────────────────────────────────────────────────────

COMMENTS = ["%%\n{}\n%%\n", "<!--\n{}\n-->\n", "%% old\n{}\n%%\n", "%%\r\n{}\r\n%%\r\n"]
QUOTED = ["> %%\n> {}\n> %%\n", "> [!note]\n> <!--\n> - {}\n> -->\n"]


@both
@pytest.mark.parametrize("comment", COMMENTS + QUOTED)
@pytest.mark.parametrize("value", ["", " [[Dashi]]"])
def test_marker_line_in_a_comment(role, key, comment, value):
    hidden = comment.format(f"{key}::{value}") + "\n"
    for rest in (CALLOUT, f"{key}:: [[Ramen]]\n", f"{key}::\n", "# A\n"):
        place = read(hidden + rest, role)
        assert (place.form, place.cause) == ("blocked", rl.CAUSE_LINE_OUTSIDE_BODY)
        assert "Dashi" not in [known.inner for known in place.links]
    assert read(fm(f"{key}:", body=hidden), role).cause == rl.CAUSE_LINE_OUTSIDE_BODY
    assert read(fm(f'{key}: "[[Ramen]]"', body=hidden), role).form == "property"
    visible = f"{key}:: [[Ramen]]\n\n"
    assert done(visible + hidden, add(read(visible + hidden, role), link("Food (MOC)"))) == (
        f"{key}:: [[Ramen]], [[Food (MOC)]]\n\n{hidden}")


def test_unusual_marker_line_in_a_comment_blocks_too():
    hidden = COMMENTS[0].format("**up**:: [[Dashi]]")
    assert read(hidden + CALLOUT).cause == rl.CAUSE_LINE_OUTSIDE_BODY
    assert read(hidden + "up:: [[Ramen]]\n").form == "line"


def test_a_comment_mark_that_hides_nothing():
    for text in ("100 %% sure\nup:: [[Ramen]]\n", "%% one line %%\nup:: [[Ramen]]\n", "> %%\n\nup:: [[Ramen]]\n",
                 "> %% a %%\n> up:: [[Ramen]]\n", "<div>\r\n</div>\r\n\r\nup:: [[Ramen]]\r\n",
                 "up::\n\n%%\nup:: [[Dashi]]\n%%\n"):
        assert read(text).form == "line"


@pytest.mark.parametrize("comment", COMMENTS)
def test_callout_in_a_comment_is_not_used(comment):
    hidden = comment.format("> [!connect] Old") + "\n# A\n"
    place = read(hidden)
    assert (place.form, place.headings) == ("ask", ("A",))
    text = hidden + "> [!connect] New\n"
    after = done(text, add(read(text), link("Ramen")))
    assert after.replace("\r", "") == text.replace("\r", "") + "> up:: [[Ramen]]\n"
    assert read(hidden + "> [!Connect]   OLD\n").form == "ask"         # Hashi takes the first of that title


@pytest.mark.parametrize("before", ["```\n> [!connect]\n```\n", "> > [!connect]\n\n", "%%\n> > [!connect]\n%%\n"])
def test_a_callout_hashi_does_not_take_is_not_in_the_way(before):
    text = f"{before}> [!connect]\n> x:: y\n\ntext\n"
    assert done(text, add(read(text), link("Ramen"))) == text.replace("> x:: y\n", "> x:: y\n> up:: [[Ramen]]\n")


def test_callout_that_only_hashi_or_only_obsidian_sees_is_not_used():
    assert read("# A\n%%\n> [!connect]\n> x:: y %%\n\n> [!connect]\n").form == "ask"
    assert read("# A\n````\n```\n````\n> [!connect]\n").form == "ask"


def test_callout_whose_end_is_in_a_comment_is_not_used():
    assert read("# A\n\n> [!connect]\n> %%\n> x:: y\n").form == "ask"
    assert read("# A\n\n> [!connect]\n> %%\n> x:: y\n> %%\n").form == "callout"
    assert read("```\n> [!connect]\n```\n# A\n\n> [!connect]\n> %%\n> x:: y\n").form == "ask"


@pytest.mark.parametrize("comment", COMMENTS)
def test_heading_in_a_comment_is_not_offered_but_counts(comment):
    text = comment.format("# Old\n# Twice") + "\n# A\n# Twice\n"
    assert read(text).headings == ("A",)
    assert read(text, heading="Old").form == "ask"
    assert read(comment.format("# Old")).cause == cp.CAUSE_NO_PLACE


def test_headings_that_cannot_be_named():
    assert read("# none\n# [!x] a\n# A [!x]\n# None\n").headings == ("A [!x]", "None")
    assert read("# none\n").cause == cp.CAUSE_NO_PLACE


@both
@pytest.mark.parametrize("prop, line", [("title: x", "{}:: [[Ramen]]\n"), ('{}: "[[Ramen]]"', "")])
def test_marker_in_another_case_next_to_a_filled_place(role, key, prop, line):
    def text(value):
        return fm(prop.format(key), body=f"{line.format(key)}{key.upper()}::{value}\n")

    linked = read(text(" [[Dashi]]"), role)
    assert (linked.form, linked.cause) == ("blocked", cp.CAUSE_MARKER_UNUSUAL)
    assert [known.inner for known in linked.links] == ["Ramen", "Dashi"]
    assert linked.text.endswith(f"\n{key.upper()}:: [[Dashi]]")
    for value in ("", " see below"):
        place = read(text(value), role)
        assert place.form in ("line", "property") and "Ramen" in place.text
        assert f"{key.upper()}::{value}\n" in done(text(value), add(place, link("Dashi")))


def test_marker_in_another_case_counts_in_the_body_only():
    assert read("```\nUp:: [[Dashi]]\n```\n" + CALLOUT).form == "callout"
    assert read(fm('Up: "[[Dashi]]"'), block=config(double=":")).form == "property"
    assert read("Update the list [[Dashi]]\n" + CALLOUT, block=BARE).form == "property"


@both
@pytest.mark.parametrize("position", ["connect_callout", "top_of_body", None])
@pytest.mark.parametrize("callout", [True, False])
def test_bare_word_with_an_inline_configuration_writes_a_normal_line(role, key, position, callout):
    """A line that begins with the word itself ("update the list") is neither the place nor in the way."""
    text = f"# A\n\n{key}date the list [[Dashi]]\n\n" + ("> [!connect]\n> x:: y\n" if callout else "text\n")
    block = config(position, double="")
    place = read(text, role, block)
    if position == "connect_callout" and callout:
        assert (place.form, place.links) == ("callout", ())
        expected = f"{text}> {key}:: [[Ramen]]\n"
    else:
        assert (place.form, place.headings, place.links) == ("ask", ("A",), ())
        place = read(text, role, block, heading="A")
        expected = text.replace("# A\n", f"# A\n{key}:: [[Ramen]]\n")
    result = add(place, link("Ramen"))
    assert result[0]["expected_absent_marker"] == f"{key}::"
    after = done(text, result)
    assert after == expected
    assert read(after, role, block).text == f"{key}:: [[Ramen]]"


def test_bare_word_still_uses_a_property_that_is_there():
    assert read(fm('up: "[[Dashi]]"'), block=config(double="")).form == "property"


@pytest.mark.parametrize("parent, peer", [("up::", "up::"), ("up", "up::"), ("up::", "Up:")])
def test_one_place_for_both_relationships_is_no_configuration(parent, peer):
    block = config("frontmatter")
    block["parent"]["marker"], block["peer"]["marker"] = parent, peer
    for role, _ in ROLES:
        assert read(fm("up:"), role, block).cause == rl.CAUSE_NOT_CONFIGURED


def test_unusable_marker_is_not_configured():
    assert read("up:: [[Dashi]]\n", block=config(marker="  ")).cause == rl.CAUSE_NOT_CONFIGURED


def test_property_name_keeps_hyphen_and_space():
    for marker in ("parent-moc::", "parent moc:"):
        place = read(CALLOUT, block={"parent": {"marker": marker, "position": "frontmatter"}})
        assert kado(done(CALLOUT, add(place, link("Ramen")))) == {marker.rstrip(":"): ["[[Ramen]]"]}


# ── What cannot be read for certain ──────────────────────────────────────────


@both
@pytest.mark.parametrize("line", ["see the old list", "%% [[Dashi]] %%", "![[Dashi]]"])
def test_line_with_text_only_is_blocked(role, key, line):
    place = read(f"{key}:: {line}\n", role)
    assert (place.form, place.cause, place.text) == ("blocked", rl.CAUSE_LINE_WITHOUT_LINK, f"{key}:: {line}")


@pytest.mark.parametrize("value, cause", [
    ('"Food"', cp.CAUSE_NOT_ONLY_LINKS), ('"see [[Dashi]]"', cp.CAUSE_NOT_ONLY_LINKS),
    ('"[[Dashi]], [[Ramen]]"', cp.CAUSE_NOT_ONLY_LINKS), ('["[[Dashi]]", "x"]', cp.CAUSE_NOT_ONLY_LINKS),
    ("[[Dashi]]", pe.CAUSE_OTHER_VALUE), ("7", pe.CAUSE_OTHER_VALUE),
])
def test_property_with_something_else_than_links_is_blocked(value, cause):
    place = read(fm(f"up: {value}"))
    assert (place.form, place.cause) == ("blocked", cause)


@pytest.mark.parametrize("first", ["up:: [[Ramen]]", "up::"])
def test_a_second_line_with_links_is_blocked(first):
    place = read(f"{first}\n\nup:: [[Dashi]]\n")
    assert (place.form, place.cause) == ("blocked", cp.CAUSE_TWO_LINES)
    assert "Dashi" in [known.inner for known in place.links]


def test_a_second_line_without_link_does_not_matter():
    assert read("up:: [[Ramen]]\n\nup:: more\n").form == "line"


def test_line_that_hashi_would_not_reach_is_blocked():
    sample = "```\nup:: [[X]]\n```\n"
    assert read(sample + "up:: [[Dashi]]\n").cause == rl.CAUSE_LINE_OUTSIDE_BODY
    assert read(sample + CALLOUT).cause == rl.CAUSE_LINE_OUTSIDE_BODY
    assert read(sample + CALLOUT, heading="Okonomiyaki", block=config(None)).cause == rl.CAUSE_LINE_OUTSIDE_BODY
    assert read(fm('up: "[[Dashi]]"', body=sample)).form == "property"


def test_single_colon_marker_and_the_property_of_that_name():
    block = config(double=":")
    assert read(fm('up: "[[Dashi]]"'), block=block).form == "property"
    assert read(fm("up:", body="up: [[Dashi]]\n"), block=block).cause == rl.CAUSE_LINE_OUTSIDE_BODY
    assert read(fm("up:", body="up:\n"), block=block).form == "property"
    assert read(fm("a:", "  up: x"), block=block, heading="Okonomiyaki").cause == rl.CAUSE_LINE_OUTSIDE_BODY
    assert read("\ufeff" + fm("up:"), block=block, frontmatter={"up": None}).form == "property"


def test_unreadable_frontmatter_blocks_only_what_needs_it():
    broken = fm("title: a: b", body="{}")
    named = fm("title: a: b", "up:", body="{}")
    assert read(named.format("up:: [[Dashi]]\n"), frontmatter={}).form == "line"
    for text, block in ((named.format("up::\n"), None), (named.format(CALLOUT), None),
                        (broken.format(CALLOUT), config("frontmatter"))):
        place = read(text, block=block, frontmatter={})
        assert (place.form, place.cause) == ("blocked", pe.CAUSE_UNREADABLE)
    assert read(broken.format("up::\n"), frontmatter={}).form == "line"
    assert read(broken.format(CALLOUT), frontmatter={}).form == "callout"


def test_property_not_indexed_yet():
    line = "up:: [[Dashi]]\n"
    assert read(fm('up: "[[Ramen]]"', body=line), frontmatter={"title": "x"}).cause == pe.CAUSE_NOT_INDEXED
    assert read(fm("title: x", body=line), frontmatter={"up": "[[Ramen]]"}).cause == pe.CAUSE_NOT_INDEXED
    assert read(fm('"Up": "[[Ramen]]"', body=line), frontmatter={}).cause == pe.CAUSE_NOT_INDEXED
    assert read(fm("title: x", body=line), frontmatter={}).form == "line"
    assert read(fm("up: a", "Up: b", body=line)).cause == pe.CAUSE_TWO_KEYS


# ── Changing a line ──────────────────────────────────────────────────────────


@both
@pytest.mark.parametrize("head", ["", "> ", "> - "])
def test_add_keeps_links_and_text(role, key, head):
    text = f"# A\n\n{head}{key}:: see [[Ramen|soup]] first, [[Nowhere]] %% [[Older]] %% ^id\n\ntext\n"
    place = read(text, role)
    assert place.links == (cp.Link("Ramen|soup", "Recipes/Ramen.md"), cp.Link("Nowhere", None))
    result = add(place, link("Dashi"), link("Food (MOC)"))
    assert result[0]["expected_line"] == place.text
    assert done(text, result) == text.replace("[[Nowhere]]", "[[Nowhere]], [[Dashi]], [[Food (MOC)]]")
    assert cp.text_after(result[0]) == place.text.replace("[[Nowhere]]", "[[Nowhere]], [[Dashi]], [[Food (MOC)]]")


def test_replace_takes_one_of_several_parents():
    text = "up:: see [[Food (MOC)|F]], [[Ramen]] and [[Dashi]]\ntext [[Ramen]]\n"
    after = done(text, replace(read(text), "Ramen", link("Cooking (MOC)")))
    assert after == "up:: see [[Food (MOC)|F]] and [[Dashi]], [[Cooking (MOC)]]\ntext [[Ramen]]\n"


@both
def test_fill_an_empty_line(role, key):
    text = f"> [!connect]\n> {key}::\n> x:: y\n"
    assert done(text, add(read(text, role), link("Ramen"))) == f"> [!connect]\n> {key}:: [[Ramen]]\n> x:: y\n"


def test_windows_line_ends_stay():
    text = "# A\r\n\r\nup:: [[Ramen]]\r\n"
    assert done(text, add(read(text), link("Dashi"))) == "# A\r\n\r\nup:: [[Ramen]], [[Dashi]]\r\n"


@pytest.mark.parametrize("text", ["up:: [[ramen]], [[Food (MOC)]]\n", fm('up: ["[[ramen]]", "[[Food (MOC)]]"]')])
def test_other_case_is_the_same_note(text):
    place = read(text)
    assert add(place, link("Ramen")) == (None, rl.CAUSE_NO_CHANGE)
    assert replace(place, "ramen", link("Ramen")) == (None, rl.CAUSE_NO_CHANGE)
    after = read(done(text, add(place, link("Ramen"), link("Dashi"))))
    assert [known.inner for known in after.links] == ["ramen", "Food (MOC)", "Dashi"]


def test_other_case_counts_without_a_path_too():
    place = cp.read("up:: [[ramen#Part|x]]\n", {}, relationships_of(config()), "parent", resolve=lambda _: None)
    assert add(place, link("Ramen")) == (None, rl.CAUSE_NO_CHANGE)
    assert add(place, link("Ramen", 2)) == (None, cp.CAUSE_SAME_NAME)
    full = cp.read("up:: [[recipes/ramen]]\n", {}, relationships_of(config()), "parent", resolve=lambda _: None)
    assert add(full, link("Ramen", 2)) == (None, rl.CAUSE_NO_CHANGE)


SHARP_S = pytest.mark.parametrize("there, new", [("Maße", "Masse"), ("Masse", "Maße")])
FORMS = pytest.mark.parametrize("form", ["up:: {}\n", fm('up: ["{}"]')], ids=["line", "property"])


def links_after(text, result):
    return [known.inner for known in read(done(text, result)).links]


@SHARP_S
@FORMS
@pytest.mark.parametrize("known", [True, False])
@pytest.mark.parametrize("before", ["{}", "Units/{}"])
def test_sharp_s_and_double_s_are_two_notes(there, new, form, known, before):
    inner = before.format(there)
    text = form.replace("{}", f"[[{inner}]]")
    place = cp.read(text, kado(text), relationships_of(config()), "parent",
                    resolve=lambda _: VAULT[there.lower()] if known else None)
    for wanted in (link(new), link(new, None)):
        assert links_after(text, add(place, wanted)) == [inner, wanted.inner]
        assert links_after(text, replace(place, inner, wanted)) == [wanted.inner]


@SHARP_S
@FORMS
def test_sharp_s_and_double_s_side_by_side(there, new, form):
    text = form.replace("{}", "[[Ramen]]")
    assert links_after(text, add(read(text), link(there), link(new))) == ["Ramen", there, new]
    separator = "]], [[" if form.startswith("up::") else ']]", "[['
    text = form.replace("{}", f"[[Ramen{separator}{there}]]")
    assert sorted(links_after(text, replace(read(text), "Ramen", link(new)))) == sorted([there, new])
    text = form.replace("{}", f"[[{there}{separator}{new}]]")
    assert add(read(text), link(new)) == (None, rl.CAUSE_NO_CHANGE)
    assert links_after(text, replace(read(text), there, link("Ramen"))) == (
        ["Ramen", new] if form.startswith("---") else [new, "Ramen"])


@pytest.mark.parametrize("text", [
    "up:: [[Garden]]\n", "up:: [[Old/Garden]]\n", fm('up: "[[Garden]]"'), fm('up: ["[[Old/Garden]]"]')])
def test_parent_of_the_same_name_blocks_add_and_allows_replace(text):
    place, new = read(text), link("Maps/Garden", 2)
    assert add(place, new) == (None, cp.CAUSE_SAME_NAME)
    after = read(done(text, replace(place, place.links[0].inner, new)))
    assert after.links == (cp.Link("Maps/Garden|Garden", "Maps/Garden.md"),)


def test_replacing_another_parent_by_a_namesake_of_one_that_stays_is_blocked():
    for text in ("up:: [[Garden]], [[Ramen]]\n", fm('up: ["[[Garden]]", "[[Ramen]]"]')):
        assert replace(read(text), "Ramen", link("Maps/Garden", 2)) == (None, cp.CAUSE_SAME_NAME)


def test_replace_by_a_parent_that_is_there_only_takes_the_old_one():
    text = "up:: [[Ramen]], [[Dashi]]\n"
    assert done(text, replace(read(text), "Ramen", link("Dashi"))) == "up:: [[Dashi]]\n"
    text = fm('up: ["[[Ramen]]", "[[Dashi]]"]')
    assert kado(done(text, replace(read(text), "Ramen", link("Dashi")))) == {"up": ["[[Dashi]]"]}


def test_never_takes_another_link_than_the_chosen_one():
    place = read("up:: [[Ramen]], [[Ramen|soup]]\n")
    assert replace(place, "Ramen|soup", link("Dashi")) == (None, rl.CAUSE_LINE_UNCLEAR)
    assert replace(place, "Dashi", link("Food (MOC)")) == (None, cp.CAUSE_LINK_GONE)


@pytest.mark.parametrize("text", ["up:: [[Ramen]]\n", fm('up: "[[Ramen]]"'), fm('up: ["", "[[Ramen]]"]')])
def test_one_parent_only(text):
    place = read(text, block=config(multi=False))
    assert add(place, link("Dashi")) == (None, rl.CAUSE_SINGLE_LINK_ONLY)
    assert [known.inner for known in read(done(text, replace(place, "Ramen", link("Dashi")))).links] == ["Dashi"]


@pytest.mark.parametrize("text", ["up::\n", CALLOUT, fm("up:"), "# H\n"])
def test_one_link_only_never_writes_the_first_of_two(text):
    calls = []
    place = read(text, block=config(multi=False), heading="H")
    result = cp.add(place, PATH, [link("Dashi"), link("Ramen")], next_id=lambda: calls.append(1))
    assert (result, calls) == ((None, rl.CAUSE_SINGLE_LINK_ONLY), [])
    after = read(done(text, add(place, link("Dashi"))), block=config(multi=False))
    assert [known.inner for known in after.links] == ["Dashi"]


# ── Changing a property ──────────────────────────────────────────────────────


@both
@pytest.mark.parametrize("value, after", [
    ('"[[Ramen]]"', ["[[Ramen]]", "[[Dashi]]"]),
    ('["[[Ramen|x]]", "", "[[Nowhere]]"]', ["[[Ramen|x]]", "", "[[Nowhere]]", "[[Dashi]]"]),
    ("", ["[[Dashi]]"]),
    ("[]", ["[[Dashi]]"]),
])
def test_add_to_a_property(role, key, value, after):
    text = fm("title: x", f"{key.upper()}: {value}")
    result = add(read(text, role), link("Dashi"))
    assert kado(done(text, result)) == {"title": "x", key.upper(): after}
    assert result[0]["expected"] == yaml.safe_load(value or "null")


def test_replace_in_a_property_keeps_the_place():
    text = fm('up: ["[[Food (MOC)]]", "[[Ramen]]", "[[Nowhere]]"]')
    after = done(text, replace(read(text), "Ramen", link("Dashi")))
    assert kado(after)["up"] == ["[[Food (MOC)]]", "[[Dashi]]", "[[Nowhere]]"]


@both
def test_new_property(role, key):
    text = "# Okonomiyaki\n\ntext\n"
    result = add(read(text, role, config("frontmatter")), link("Ramen"))
    assert result[0]["expected_absent"] is True
    assert kado(done(text, result)) == {key: ["[[Ramen]]"]}


# ── A missing line ───────────────────────────────────────────────────────────


@both
def test_new_line_in_the_callout(role, key):
    result = add(read(CALLOUT, role), link("Ramen"))
    assert result[0]["expected_absent_marker"] == f"{key}::"
    assert done(CALLOUT, result) == CALLOUT.replace("> x:: y\n", f"> x:: y\n> {key}:: [[Ramen]]\n")
    assert cp.text_after(result[0]) == f"{key}:: [[Ramen]]"


def test_asks_with_the_headings_that_occur_once():
    text = fm("# comment: x", body="# A\n## Twice\n```\n# code\n```\n### Twice\n## \n## Links ##\n")
    place = read(text)
    assert (place.form, place.cause, place.headings) == ("ask", None, ("A", "Links ##"))
    assert add(place, link("Ramen")) == (None, cp.CAUSE_NEEDS_HEADING)
    for unknown in ("Twice", "code", "Gone", ""):
        assert read(text, heading=unknown).form == "ask"


@pytest.mark.parametrize("text, heading", [("only text\n", None), ("## Twice\n## Twice\n", None), ("# A\n", "none")])
def test_no_heading_or_none_is_no_place(text, heading):
    place = read(text, heading=heading)
    assert (place.form, place.cause) == ("blocked", cp.CAUSE_NO_PLACE)
    assert add(place, link("Ramen")) == (None, cp.CAUSE_NO_PLACE)


def test_the_answer_is_not_needed_when_there_is_a_place():
    assert read("up::\n# A\n", heading="A").form == "line"
    assert read("up::\n# A\n", heading="none").form == "line"


@both
@pytest.mark.parametrize("below, new", [
    ("\ntext\n", "{}\n\ntext\n"), ("text\n", "{}\n\ntext\n"), ("---\n", "{}\n\n---\n"), (" \t\ntext\n", "{}\n \t\ntext\n"),
    ("", "{}\n"),
])
def test_new_line_under_a_heading(role, key, below, new):
    text = f"# A\n## Links\n{below}"
    place = read(text, role, heading="Links")
    assert (place.form, place.heading) == ("heading", "Links")
    result = add(place, link("Ramen"), link("Dashi"))
    assert result[0]["expected_absent_marker"] == f"{key}::"
    assert done(text, result) == "# A\n## Links\n" + new.format(f"{key}:: [[Ramen]], [[Dashi]]")
    assert cp.text_after(result[0]) == f"{key}:: [[Ramen]], [[Dashi]]"


@pytest.mark.parametrize("below, between", [("\ntext\n", ""), ("text\n", "\n")])
def test_both_lines_under_one_heading(below, between):
    text, numbers = f"## Links\n{below}", ids()
    peer, parent = (read(text, role, heading="Links") for role in ("peer", "parent"))
    related, _ = cp.add(peer, PATH, [link("Ramen")], next_id=numbers)
    up, _ = cp.add(parent, PATH, [link("Food (MOC)")], next_id=numbers)
    run = apply(text, up, related)
    assert run.files[PATH] == f"## Links\nup:: [[Food (MOC)]]\n{between}related:: [[Ramen]]\n\ntext\n"
    # One line appeared since: its action is refused, the other one still stands above a blank line.
    for marker, kept in (("up::", "related:: [[Ramen]]"), ("related::", "up:: [[Food (MOC)]]")):
        changed = f"{marker} [[Dashi]]\n{text}"
        run = apply(changed, up, related)
        assert sorted(run.outcomes.values()) == ["applied", "failed"]
        assert run.files[PATH] == f"{marker} [[Dashi]]\n## Links\n{kept}\n\ntext\n"


# ── Links ────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("count, inner", [
    (1, "Garden"), (2, "Maps/Garden|Garden"), (None, "Maps/Garden|Garden"), (0, "Maps/Garden|Garden")])
def test_link_names_the_path_unless_the_name_is_unique(count, inner):
    new = cp.link_to("Maps/Garden.md", count)
    assert new == cp.Link(inner, "Maps/Garden.md")
    for text, expected in (("up::\n", f"up:: [[{inner}]]\n"), ("# A\n", f"# A\nup:: [[{inner}]]\n")):
        assert done(text, add(read(text, heading="A"), new)) == expected


@pytest.mark.parametrize("name", ["C# notes", "a|b", "a]]b", "a[b"])
@pytest.mark.parametrize("text", ["up::\n", fm("up:"), "up:: [[Ramen]]\n"])
def test_name_that_is_no_link(name, text):
    for count in (1, 2):
        new = cp.link_to(f"Maps/{name}.md", count)
        assert add(read(text), new) == (None, cp.CAUSE_BAD_NAME)
        if "Ramen" in text:
            assert replace(read(text), "Ramen", new) == (None, cp.CAUSE_BAD_NAME)


def test_nothing_to_add():
    assert add(read("up::\n")) == (None, rl.CAUSE_NO_CHANGE)


@pytest.mark.parametrize("text", ["up::\n", "up:: [[Ramen]]\n", CALLOUT])
def test_an_action_with_a_cause_is_not_handed_out(text, monkeypatch):
    place, build = read(text), rl.build
    monkeypatch.setattr(rl, "build", lambda *args, **more: (build(*args, **more)[0], rl.CAUSE_SINGLE_LINK_ONLY))
    assert add(place, link("Dashi")) == (None, rl.CAUSE_SINGLE_LINK_ONLY)


# ── Basis ────────────────────────────────────────────────────────────────────


def test_basis_changes_with_the_place_only():
    def basis(text, **more):
        return read(text, **more).basis

    assert basis("up:: [[Ramen]]\n") == basis(CALLOUT + "up:: [[Ramen]]  \nmore\n")
    assert basis(CALLOUT) == basis(CALLOUT.replace("Your way around", "Links") + "more\n")
    assert basis("# A\n", heading="A") == basis("# A\n\ntext\n# B\n", heading="A")
    different = [
        basis("up:: [[Ramen]]\n"), basis("up:: [[Dashi]]\n"), basis("up::\n"), basis(CALLOUT), basis("# A\n"),
        basis("# A\n", heading="A"), basis("# A\n# B\n", heading="B"), basis(fm("up:")), basis(fm('up: ""')),
        basis(fm("up: []")), basis(fm('up: "[[Ramen]]"')), basis(fm('up: ["[[Ramen]]"]')),
        basis("# A\n", block=config("frontmatter")), basis("up:: text\n"), basis("up:: other\n"), basis("none\n"),
    ]
    assert len(set(different)) == len(different)


def test_basis_and_text_of_two_lines_cover_both():
    place = read("up:: [[Ramen]]\n\nup:: [[Dashi]]\n")
    assert place.text == "up:: [[Ramen]]\nup:: [[Dashi]]"
    assert place.basis != read("up:: [[Ramen]]\n\nup:: [[Garden]]\n").basis


def test_no_note_text_in_repr():
    assert "Ramen" not in repr(read("up:: [[Ramen]]\n")) + repr(read(fm('up: "[[Ramen]]"')))
