#!/usr/bin/env python3
# version: 0.1.1
"""test_052_moc_entry_place.py — the places of all entries a set writes into one MOC (052 T3.5).

SDD ADR-4, consumer contract 5. What must hold is said about the MOC after Hashi applied the set: nothing of the MOC
and no entry without a section stands under a new section; every entry can be seen; every anchor is found where it was
meant; without a safe place the anchor stays empty. `fits` checks that on what `hashi_link.apply` makes of the MOC, and
these tests name each condition with a set that breaks it.

All data is synthetic.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tomo" / "scripts"))

from lib import hashi_link  # noqa: E402
from lib.moc_entry_place import entry_places, fits, place_entries, section_place  # noqa: E402
from lib.moc_hidden_text import hidden, hides  # noqa: E402
from lib.new_section_place import Place, last_lines, read, section_places  # noqa: E402

FOOTERS = {"video", "calendar", "puzzle", "compass"}
DEFAULT = {"connect", "blocks", "anchor"}
MIYO = DEFAULT | FOOTERS
KEY, WAY = "[!blocks] Key Concepts", "[!compass] Way"


def link(number, section=None, kind="callout", value=None, placement="after"):
    """An entry as the builder emits it; ``value`` set is an anchor from Pass 1."""
    title = f"{'Sec' if section else 'Ord'}{number}"
    return {"id": f"I{number:02}", "action": "link_to_moc", "anchor": {"type": kind, "value": value}, "placement": placement,
            "line_to_add": f"- [[{title}]]", **({"new_section": section} if section else {})}


def places(moc, entries, editable=DEFAULT, template=False):
    place_entries(moc, entries, FOOTERS, editable, template)
    return [a["anchor"]["value"] and (a["anchor"]["type"], a["anchor"]["value"], a["placement"]) for a in entries]


def applied(moc, entries):
    for action in entries:
        moc = hashi_link.apply(moc, action).text
    return moc


# ── The places of an entry without a section, in their order ─────────────────

def test_the_places_of_an_entry_are_named_in_the_order_of_choice():
    moc = ("> [!connect] Your way around\n> up:: [[Home]]\n\n# N\n\n> [!anchor] Overview\n\n## Sources\n\n## Notes\n\n"
           f"> {KEY}\n\n> [!anchor] Second\n\n> {WAY}\n\n## Related\n\n> [!puzzle] Topics\n\nlast words\n")
    found = [(p.type, p.value, p.placement) for p in entry_places(moc, FOOTERS, DEFAULT)]
    assert found == [
        ("callout", KEY, None), ("callout", "[!anchor] Overview", None), ("callout", "[!anchor] Second", None),
        ("callout", "[!connect] Your way around", None),                                 # navigation comes last
        ("heading", "Notes", "after"), ("heading", "Sources", "after"),                  # a content name first; none below the footer
        ("callout", WAY, "before"), ("callout", "[!puzzle] Topics", "before"), ("line", "last words", "after"),
        ("block", "last words", "after"), ("block", "> [!puzzle] Topics\n\nlast words", "after"),
        ("block", "## Related\n\n> [!puzzle] Topics\n\nlast words", "after")]              # an entry of the set can be the same line
    lines = moc.split("\n")
    assert [lines[p.at] for p in entry_places(moc, FOOTERS, DEFAULT)][4:6] == ["## Notes", "## Sources"]


@pytest.mark.parametrize("moc,place", [
    (f"> [!BLOCKS] key concepts\n\n> {KEY}\n\n## Notes\n", ("heading", "Notes", "after")),      # Hashi takes the upper callout
    (f"> {KEY}\n\n> {KEY}\n> - x\n\n## Notes\n", ("callout", KEY, "after")),                      # the first of two is the anchor
    ("# Notes\n\n## Notes\n\n## Other\n", ("heading", "Other", "after")),                         # Hashi takes the title
    (f"## A\n\n> {WAY}\n\n## B\n\ntext\n", ("heading", "A", "after")),                            # a heading below the footer is none
    (f"text\n\n> [!Compass] WAY\n\n> {WAY}\n", ("callout", "[!Compass] WAY", "before")),          # Hashi takes the upper footer
    (f"> [!multi-column] x\n\n> {WAY}\n", ("callout", WAY, "before")),
    (f"```\n> {WAY}\n```\n\n## Notes\n\ntext\n", ("heading", "Notes", "after")),                # in code no footer begins
    ("- [[Old]] and more\n\n- [[Old]]\n", ("block", "- [[Old]]", "after")),                      # a line anchor would be the upper line
], ids=["callout in other letters above", "callout twice", "heading named as the title", "heading below the footer",
        "footer in other letters above", "a type Hashi does not find", "footer in code", "last line in another line"])
def test_an_anchor_is_the_one_hashi_takes(moc, place):
    assert places(moc, [link(1)], DEFAULT | {"multi-column"}) == [place]


@pytest.mark.parametrize("moc,place", [
    ("> [!blocks] {{title}}\n\n## Notes\n", ("heading", "Notes", "after")),
    (f"## About {{{{title}}}}\n\n> {WAY}\n", ("callout", WAY, "before")),
    ("text\n\n> [!compass] <% tp.file.title %>\n\n", None),
    ("# {{title}}\n\ntext\n", ("line", "text", "after")),
], ids=["callout", "heading", "footer", "title"])
def test_in_a_template_no_anchor_holds_template_code(moc, place):
    assert places(moc, [link(1)], template=True) == [place]
    assert places(moc, [link(1)], template=False) != [place] or "{{title}}\n\ntext" in moc


# ── What `fits` checks ───────────────────────────────────────────────────────

def at(action, kind, value, placement, line):
    return {**action, "anchor": {"type": kind, "value": value}, "placement": placement}, Place(kind, value, placement, line)


def test_an_anchor_that_hashi_does_not_find_fits_nowhere():
    assert fits("# N\n\ntext\n", [at(link(1), "line", "text", "after", 2)])
    assert not fits("# N\n\ntext\n", [at(link(1), "line", "gone", "after", 2)])
    assert not fits(f"```\n> {KEY}\n```\n", [at(link(1), "callout", KEY, "after", 1)])


def test_an_anchor_must_be_found_at_the_line_it_was_chosen_for():
    moc = "- [[Old]] and more\n\n- [[Old]]\n"
    assert fits(moc, [at(link(1), "line", "- [[Old]]", "after", 0)])
    assert not fits(moc, [at(link(1), "line", "- [[Old]]", "after", 2)])
    assert fits(moc, [at(link(1), "block", "- [[Old]]", "after", 2)])


def test_an_earlier_entry_of_the_set_can_take_the_anchor():
    """The section is written before `# B`, and `- ` then stands in it first."""
    moc = "# N\n\ntext\n\n# B\n\n- \n"
    section = at(link(1, "Sleep"), "heading", "B", "before", 4)
    assert fits(moc, [section, at(link(2), "block", "# B\n\n-", "after", 4)])
    assert not fits(moc, [section, at(link(2), "line", "- ", "after", 6)])
    assert fits(moc, [at(link(2), "line", "- ", "after", 6)])


def test_an_entry_that_joins_an_existing_section_can_take_the_anchor_too():
    """`# Sleep` exists, and the note of the section has the name of the MOC's last line. Hashi writes that line under
    `Sleep` first, so the last line alone no longer names the end of the note. Two lines do."""
    moc = "# N\n\n# Sleep\n\n- [[Old]]\n\n# B\n\n- [[Sec1]]\n"
    assert places(moc, [link(2)]) == [("line", "- [[Sec1]]", "after")]
    found = [link(1, "Sleep"), link(2)]
    assert places(moc, found)[1] == ("block", "# B\n\n- [[Sec1]]", "after")
    assert applied(moc, found) == "# N\n\n# Sleep\n\n- [[Old]]\n- [[Sec1]]\n\n# B\n\n- [[Sec1]]\n- [[Ord2]]\n"


@pytest.mark.parametrize("moc,line", [(f"%%\n> {KEY}\n%%\n", 1), (f"<div>\n> {KEY}\n", 1), (f"---\na: |\n  x\n---\n> {KEY}\n", 4)],
                         ids=["comment", "html", "below the properties"])
def test_what_is_written_must_be_seen(moc, line):
    assert fits(moc, [at(link(1), "callout", KEY, "after", line)]) is (line == 4)
    assert fits(moc, [(link(1, kind="callout", value=KEY), None)]), "an anchor from elsewhere is not judged here"


def test_an_entry_in_the_properties_or_in_code_fits_nowhere():
    assert not fits("---\ntags:\n  - a\n---\n", [at(link(1), "line", "  - a", "after", 2)])
    assert fits("---\ntags:\n  - a\n---\n", [at(link(1), "block", "  - a\n---", "after", 2)])
    assert not fits("```dataview\nLIST\n```\n", [at(link(1), "line", "LIST", "after", 1)])
    assert fits("```dataview\nLIST\n```\n", [at(link(1), "block", "LIST\n```", "after", 1)])


TAKEN = {
    "a line of the MOC": ("# N\n\n### A\n\n- [[Old]]\n", [("heading", "A", "before", 2)], False),
    "a heading with nothing below it": ("# N\n\n### A\n", [("heading", "A", "before", 2)], True),
    "an entry in a callout": (f"# N\n\n- [[Old]]\n\n> {WAY}\n> [[Home]]\n", [("callout", WAY, "before", 4)], True),
    "a quote that is no callout": (f"# N\n\n> {WAY}\n\n> quoted\n", [("callout", WAY, "before", 2)], False),
    "a rule and a blank line": (f"# N\n\n> {WAY}\n\n---\n\n", [("callout", WAY, "before", 2)], True),
    "an empty item": (f"# N\n\n> {WAY}\n\n- \n", [("callout", WAY, "before", 2)], False),
}


@pytest.mark.parametrize("moc,trial,ok", TAKEN.values(), ids=TAKEN)
def test_a_new_heading_takes_nothing_over(moc, trial, ok):
    assert fits(moc, [at(link(n, "Sleep"), *place) for n, place in enumerate(trial, 1)]) is ok


def test_an_entry_of_the_set_must_not_stand_under_the_new_heading():
    moc = f"# N\n\n- [[Old]]\n\n> {WAY}\n"
    section, entry = at(link(1, "Sleep"), "callout", WAY, "before", 4), at(link(2), "callout", WAY, "before", 4)
    assert fits(moc, [section]) and fits(moc, [entry])
    assert not fits(moc, [section, entry])
    assert not fits(moc, [section, (entry[0], None)]), "also not one with an anchor from Pass 1"
    assert fits(moc, [section, at(link(2), "line", "- [[Old]]", "after", 2)])


def test_an_entry_of_a_section_must_stand_under_its_own_heading():
    """`### sleep` ends the note. The first entry joins it; `## Food` after the last line would then take that entry in."""
    moc = "> [!video] Do\n\n### sleep\n\n- [[Old]]\n"
    sleep, food = (link(1, "Sleep", "line"), None), at(link(2, "Food"), "line", "- [[Old]]", "after", 4)
    assert fits(moc, [food]) and fits(moc, [food, sleep])
    assert not fits(moc, [sleep, food])
    assert places(moc, [link(1, "Sleep"), link(2, "Food")]) == [None, None]
    assert places(moc, [link(1, "Food"), link(2, "Sleep")]) == [("line", "- [[Old]]", "after")] * 2


def test_the_anchor_of_an_existing_section_holds_when_its_heading_is_gone():
    """Hashi uses the anchor only when the heading is missing by then. Before the footer the section would then take in
    the entry that goes below that callout."""
    moc = f"## Sleep\n\n- [[Old]]\n\n> {WAY}\n"
    assert places(moc, [link(1, "Sleep")], MIYO) == [("callout", WAY, "before")]
    assert places(moc, [link(1, "Sleep"), link(2)], MIYO) == [("line", f"> {WAY}", "after"), ("callout", WAY, "after")]
    assert places(moc, [link(1, "Sleep"), link(2)], DEFAULT) == [("callout", WAY, "before"), ("heading", "Sleep", "after")]


def test_a_heading_that_pass_1_placed_costs_no_other_section_its_place():
    """Pass 1 names `### A` for a section, which takes `- [[Old]]` over. No place of `Sleep` could mend that."""
    moc = "# N\n\n### A\n\n- [[Old]]\n\ntext\n"
    given = link(1, "Food", "heading", "A", "before")
    assert places(moc, [given, link(2, "Sleep")]) == [("heading", "A", "before"), ("line", "text", "after")]
    assert places(moc, [link(1, "Food"), link(2, "Food", "heading", "A", "before")])[0] == ("line", "text", "after")


# ── The whole set ────────────────────────────────────────────────────────────

SETS = {
    "the entry's callout is the footer": (f"## A\n\n- [[Old]]\n\n> {WAY}\n", MIYO, ("line", f"> {WAY}", "after"), ("callout", WAY, "after")),
    "both go to the end": ("# N\n\ntext\n", DEFAULT, ("line", "text", "after"), ("line", "text", "after")),
    "the entry goes before the footer": (f"# N\n\ntext\n\n> {WAY}\n> [[Home]]\n", DEFAULT, ("line", "> [[Home]]", "after"), ("callout", WAY, "before")),
    "the entry goes below a heading": ("# N\n\n## A\n\n- [[Old]]\n", DEFAULT, ("line", "- [[Old]]", "after"), ("heading", "A", "after")),
    "no place for the section": (f"# N\n\n> {KEY}\n\n- [[Old]]\n\n<br>\n", DEFAULT, None, ("callout", KEY, "after")),
    "no place for the entry": ("# N\n\n- [[Old]]\n\n%%\nnote\n", DEFAULT, None, None),
}


@pytest.mark.parametrize("moc,editable,section,entry", SETS.values(), ids=SETS)
def test_a_section_gives_way_to_the_entries_without_one(moc, editable, section, entry):
    """As the builder numbers them: the sections first."""
    entries = [link(1, "Sleep"), link(2, "Sleep"), link(3), link(4)]
    assert places(moc, entries, editable) == [section, section, entry, entry]
    assert places(moc, [link(9)], editable) == [entry], "an entry goes where it goes without a section in the set"
    text = applied(moc, [a for a in entries if a["anchor"]["value"]])
    assert all(a["line_to_add"] in text for a in entries if a["anchor"]["value"])


def test_only_an_open_callout_or_line_anchor_is_placed():
    moc = f"# N\n\n> {KEY}\n\ntext\n"
    entries = [link(1, kind="heading"), link(2, kind="callout", value="[!note] gone"), link(3, kind="line"), link(4, placement="inside"),
               link(5, "Sleep", "heading"), link(6, "Sleep", placement="inside")]
    assert place_entries(moc, entries, FOOTERS, DEFAULT) == 3
    assert [(a["anchor"], a["placement"]) for a in entries] == [
        ({"type": "heading", "value": None}, "after"), ({"type": "callout", "value": "[!note] gone"}, "after"),
        ({"type": "callout", "value": KEY}, "after"), ({"type": "callout", "value": KEY}, "inside"),
        ({"type": "heading", "value": None}, "after"), ({"type": "line", "value": "text"}, "after")]


def test_the_entries_are_applied_in_the_order_they_are_given():
    """`text` ends the note. The section is written first and the entry goes above it; the other way round the section
    would take the entry in, so it has no place there."""
    moc = "### A\n\ntext\n"
    assert places(moc, [link(1, "Sleep"), link(2, kind="line", value="text")])[0] == ("line", "text", "after")
    assert places(moc, [link(1, kind="line", value="text"), link(2, "Sleep")])[1] is None


def test_an_action_without_a_line_is_placed_too():
    entry = {"anchor": {"type": "callout", "value": None}, "placement": "after"}
    assert place_entries(f"> {KEY}\n", [entry], FOOTERS, DEFAULT) == 1 and "line_to_add" not in entry


def test_a_section_alone_gets_the_first_place_that_fits():
    assert section_place(f"# N\n\n- [[Old]]\n\n> {WAY}\n", FOOTERS) == {"type": "callout", "value": WAY, "placement": "before"}
    assert section_place("# {{title}}\n\n{{body}}\n", FOOTERS, template=True) is None
    assert section_place("", FOOTERS) is None


def test_the_places_of_a_section_are_named_in_the_order_of_choice():
    moc = f"# N\n\n## A\n\n- [[Old]]\n\n## B\n\ntext\n\n> {WAY}\n\n> [!puzzle] Topics\n"
    assert [(p.type, p.value, p.placement) for p in section_places(moc, FOOTERS)] == [
        ("callout", WAY, "before"), ("callout", "[!puzzle] Topics", "before"), ("line", "> [!puzzle] Topics", "after"),
        ("heading", "B", "before"), ("heading", "A", "before"), ("block", "> [!puzzle] Topics", "after"),
        ("block", f"> {WAY}\n\n> [!puzzle] Topics", "after"), ("block", f"text\n\n> {WAY}\n\n> [!puzzle] Topics", "after")]
    assert {p.type for p in section_places("# N\n\n### A\n\n- [[Old]]\n\n---\n", FOOTERS)} == {"block"}
    assert all(p.value for p in section_places("# N\n\n## \n\n- [[Old]]\n\n## #\n", FOOTERS)), "a heading without a text names nothing"


@pytest.mark.parametrize("end,runs", [
    ("- a\nText\n- b\n- a", ["- b\n- a", "Text\n- b\n- a", "- a\nText\n- b\n- a"]),       # the shortest that is the first one, then longer
    ("- a\n\n- a", ["- a\n\n- a", "# N\n\n- a\n\n- a"]),                                 # none begins with a blank line
    ("x\n---", ["x\n---", "# N\n\nx\n---"]), ("", ["# N"])])
def test_the_last_lines_are_runs_that_stand_once_in_the_note(end, runs):
    assert [p.value for p in last_lines(read(f"# N\n\n{end}\n"))] == runs


def test_a_note_without_a_letter_is_named_by_all_its_lines():
    assert [p.value for p in last_lines(read("- \n\n---\n"))] == ["-\n\n---"]
    assert places("- \n\n---\n", [link(1)]) == [("block", "-\n\n---", "after")]
    assert places("- \n", [link(1, "Sleep"), link(2)]) == [("block", "-", "after")] * 2


# ── Marks that are read both ways ────────────────────────────────────────────

def shown(text):
    lines = text.split("\n")
    return len(lines) - 1 not in hidden(lines)


def test_the_hidden_parts_are_named_by_their_lines():
    """Several parts in one note: each is counted on from the one before."""
    note = "%% a %%\nx\n```\ny\n```\nz\n\n<div>\nw\n\nv\n%%\nu"
    assert hidden(note.split("\n")) == {0, 2, 3, 4, 7, 8, 9, 11, 12}


@pytest.mark.parametrize("note", [
    "%% a %%\nx\n```\ny\n```\nz\n\n<div>\nw\n\nv\n%%\nu", "x\n<br>\n%%\n\ny\n<br>\n%%\n\n- [[Old]]", "---\na: b\n---\n\n# N\n\n- [[Old]]",
    "x\n<br>\n\n" * 7 + "x\n<br>\n- x\n$$\nf\n\n- [[Old]]", "x\n<br>\n\n" * 6 + "x\n<br>\n%%\n\ny\n<br>\n%%\n\n- [[Old]]", "# N\n\n- [[Old]]"])
def test_asking_for_some_lines_says_what_reading_all_of_them_says(note):
    """`fits` asks for the lines it wrote, and the answer comes with the first reading that hides one."""
    lines = note.split("\n")
    found = hidden(lines)
    seen = [i for i in range(len(lines)) if i not in found]
    assert [i for i in range(len(lines)) if hides(lines, [i])] == sorted(found)
    assert not hides(lines, seen) and not hides(lines, [])
    assert all(hides(lines, [*seen, i]) and hides(lines, [i, *seen]) for i in found)


def test_two_marks_of_doubt_are_read_in_every_combination():
    """If the first tag is HTML it takes the first `%%` in, and the second `%%` begins a comment that never ends. Neither
    "both are HTML" nor "none is" hides the last line."""
    doubt = "x\n<br>\n%%\n\ny\n<br>\n%%\n\n- [[Old]]"
    assert not shown(doubt)
    assert shown("x\n\n<br>\n%%\n\ny\n\n<br>\n%%\n\n- [[Old]]"), "a tag below a blank line is HTML, without a doubt"


def test_with_many_marks_of_doubt_three_readings_are_enough():
    many = "x\n<br>\n\n" * 7
    assert shown(many + "- [[Old]]") and not shown(many + "x\n<br>\n%%\n\n- [[Old]]")
    assert shown(many + "x\n<br>\n%%\n\ny\n<br>\n%%\n\n- [[Old]]"), "nine marks: all open, the tags closed, all closed"
    assert not shown("x\n<br>\n\n" * 6 + "x\n<br>\n%%\n\ny\n<br>\n%%\n\n- [[Old]]"), "eight marks are still read in every combination"
    assert not shown(many + "x\n<br>\n\n- x\n$$\n\n$$\n\n- [[Old]]")
    assert not shown(many + "x\n<br>\n- x\n$$\nf\n\n- [[Old]]"), "the tag is text and the formula begins: the second of the three"
    assert shown(many + "x\n<br>\n- x\n$$\nf\n$$\n\n- [[Old]]")


@pytest.mark.parametrize("above,sees", [
    ("x\n$$\nf\n$$", True), ("- x\n$$\nf\n$$", True), ("- x\n$$\n\n$$", False), ("- x\ny\n$$\n\n$$", False), ("- x\n\n$$\n\n$$", True), ("- x\n$$\n# h\n$$", False),
    ("$$\n- x\n$$", True),                                               # a mark that is read as closed still ends the formula
    ("<b>x\n%%", False), ("<b>\n%%", True), ("<div>\n---\n%%", False), ("<div>\n=\n```", False), ("$$\n---\n\n$$", False),
    ("<pre>\n\nx\n</pre>", True), ("<pre>\n\nx", False), ("x\n<script>\n\ny\n</script>", True), ("<style>\n\nx\n</STYLE> y", True),
    ("<div>\n \t", True), ("x\n<br>\n\ny", True)])
def test_a_mark_of_doubt_hides_the_line_below_in_one_reading(above, sees):
    assert shown(f"{above}\n\n- [[Old]]") is sees


def test_a_line_of_one_non_breaking_space_ends_no_html():
    assert shown("<div>\n \n- [[Old]]") and not shown("<div>\n\u00a0\n- [[Old]]")
