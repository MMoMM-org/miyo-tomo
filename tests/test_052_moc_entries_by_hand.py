#!/usr/bin/env python3
# version: 0.3.0
"""test_052_moc_entries_by_hand.py — instructions.md followed by hand gives the MOC Hashi makes (052 T3.5).

SDD ADR-4; PRD F5-AC4. Hashi runs the MOC entries of a set by id and finds each anchor in the note the earlier ones
left: two things written after one line end up in the reverse order, the later one above. A user who works through the
readable file from top to bottom must get the same MOC. `by_hand` does to a MOC what each sentence of the file says,
taken by its words, and knows no sentence that names "the end" of a MOC that has grown in the meantime. The sets come
from the real `instruction-render.py`.

All data is synthetic; every file goes to tmp_path.
"""
from __future__ import annotations

import re

import pytest

from test_052_certain_deletions_pass2 import CFG, pass2  # noqa: F401
from test_052_new_section_mixed import after
from test_052_one_entry_per_note import SECTION, build, entries, note  # noqa: F401
from test_052_relationship_producers import extension
from test_052_withdrawal_and_coverage import MOC_ITEM, vault  # noqa: F401

from lib.render_new_sections import entry_at_lines, with_section_headings  # noqa: E402

ABOVE = "above anything earlier steps have already added there"
ENDED = "that ended the MOC before the steps in this file added anything to it"
BELOW_ITEM = "after the last list item directly under that heading (and after any indented lines right below that item), or right under the heading "
SPAN = re.compile(r"(`+)(.+?)(?<!`)\1(?!`)")
HEADING = re.compile(r"(#{1,6})\s+(.*)")
ITEM = re.compile(r"\s*(?:[-*+]|\d+[.)])\s")
PLACE = re.compile(rf"the (callout|heading|line|lines) (`.*`)( {ENDED})?")


def spans(text):
    """The texts of the code spans in ``text``; one space of padding goes, as CommonMark takes it off."""
    found = [m.group(2) for m in SPAN.finditer(text)]
    return [s[1:-1] if s[0] == s[-1] == " " and s.strip(" ") else s for s in found]


def comparable(text):
    return re.sub(r"\s+#+$", "", text.strip()).strip().lower()


class Hand:
    """A MOC under the hands of a user who follows the readable file. ``own`` marks the lines the set has added."""

    def __init__(self, moc):
        self.lines, self.end = moc.split("\n"), moc.endswith("\n")
        if self.end:
            self.lines.pop()
        self.own = [False] * len(self.lines)

    def text(self):
        return "\n".join(self.lines) + "\n" * self.end

    def put(self, at, new):
        self.lines[at:at] = new
        self.own[at:at] = [True] * len(new)

    def code(self):
        """Per line, whether it stands in a code block: no callout and no heading is found there."""
        inside, found = False, []
        for line in self.lines:
            fence = line.startswith(("```", "~~~"))
            found.append(inside or fence)
            inside ^= fence
        return found

    def find(self, kind, named, ended):
        """``(first line, the line after it)`` of what the words name."""
        lines = self.lines
        if ended:
            last = max(i for i, line in enumerate(lines) if line.strip() and not self.own[i])
            assert lines[last].rstrip() == named[-1].rstrip() and any(line.rstrip() == named[0].rstrip() for line in lines[:last + 1])
            return last, last + 1
        (value,) = named
        code = self.code()
        if kind == "callout":
            first = next(i for i, line in enumerate(lines) if not code[i] and line.startswith(">") and line[1:].strip().lower() == value.lower())
            return first, next((i for i in range(first + 1, len(lines)) if not lines[i].startswith(">")), len(lines))
        if kind == "heading":
            first = next(i for i, line in enumerate(lines) if not code[i] and (found := HEADING.fullmatch(line)) and found.group(2) == value)
        else:
            first = next(i for i, line in enumerate(lines) if value in line)
        return first, first + 1

    def place(self, words):
        """Where the words "immediately before/after the …" point to."""
        side, rest = re.match(r"immediately (before|after) (.*)", words).groups()
        found = PLACE.match(rest)
        assert found, f"no rule for the place: {words}"
        kind, named, ended = found.groups()
        tail = rest[found.end():]
        assert tail in ("", f", {ABOVE}"), f"no rule for the place: {words}"
        first, behind = self.find(kind, spans(named), ended)
        return first if side == "before" else behind

    def section_entry(self, name, intro, line):
        code = self.code()
        heads = [i for i, text in enumerate(self.lines) if not code[i] and HEADING.fullmatch(text)]
        at = next((i for i in heads if comparable(HEADING.fullmatch(self.lines[i]).group(2)) == comparable(name)), None)
        if at is not None:
            assert "after the last list item directly under that heading" in intro, f"no rule for: {intro}"
            end = next((i for i in range(at + 1, len(self.lines)) if i in heads or self.lines[i].startswith(">")), len(self.lines))
            items = [i for i in range(at + 1, end) if not code[i] and ITEM.match(self.lines[i])]
            behind = items[-1] + 1 if items else at + 1
            while items and BELOW_ITEM in intro and behind < end and re.match(r"[ \t]+\S", self.lines[behind]):
                behind += 1
            return self.put(behind, [line])
        found = re.search(rf"\*\*If it has none\*\*, write {re.escape('`## ' + name + '`')} (.*), then a blank line, the lines below, "
                          r"and another blank line\.$", intro, re.M)
        assert found, f"no rule for: {intro}"
        self.put(self.place(found.group(1)), [f"## {name}", "", line, ""])

    def entry(self, block, line):
        anchor = re.search(r"^- \*\*Anchor:\*\* (.*) \((\w+), placement: (\w+)\)$", block, re.M)
        kind, placement = anchor.group(2), anchor.group(3)
        named = anchor.group(1) if kind == "block" else f"the {kind} {anchor.group(1)}"
        sentence = re.search(r"^- \*\*Open the MOC.*", block, re.M)
        told = sentence and re.fullmatch(
            r"- \*\*Open the MOC and find (that callout|that heading|that line|those lines)\*\*, then add the line below "
            r"(inside it: right below its last `>` line, and with `> ` before it|immediately (before|after) (?:it|them)(?:, " + ABOVE + r")?)\.",
            sentence.group(0))
        assert told and (told.group(3) or "inside") == placement, f"no rule for: {sentence and sentence.group(0)}"
        inside = placement == "inside"
        self.put(self.place(f"immediately {'after' if inside else placement} {named}"), [f"> {line}" if inside else line])


def by_hand(md, moc):
    """``moc`` after a user did what ``md`` says about its links, block by block from the top. An editor keeps the
    line ends of a note, so one with Windows line ends is read without them and gets them back."""
    if "\r\n" in moc:
        return by_hand(md, moc.replace("\r\n", "\n")).replace("\n", "\r\n")
    hand, intros = Hand(moc), {}
    for block in re.split(r"^(?=#{2,3} )", md, flags=re.M):
        head = block.split("\n")[0]
        if found := re.fullmatch(r"### Section (`.*`) in \[\[.*\]\]", head):
            intros[spans(found.group(1))[0]] = block
        elif " — Add link to [[" in head:
            ((line,),) = [spans(text) for text in re.findall(r"^- \*\*Add this line:\*\* (`.*`)$", block, re.M)]
            if section := re.search(r"^- \*\*Section:\*\* (`.*`) in \[\[", block, re.M):
                name = spans(section.group(1))[0]
                hand.section_entry(name, intros[name], line)
            else:
                hand.entry(block, line)
    return hand.text()


PROPERTIES = "---\ntags:\n  - type/others/moc\n---\n"
MOCS = {
    "title only (block)": "# Nights\n",
    "properties only (block of two lines)": PROPERTIES,
    "title and list (line)": "# Nights\n\n- [[E1]]\n- [[E2]]\n",
    "a query at the end (block)": "# Nights\n\nAll about nights.\n\n```dataview\nLIST\nSORT file.name\n```\n",
    "footer (callout, before)": "# Nights\n\n- [[E1]]\n\n> [!compass] Way\n> [[Home]]\n",
    "a callout with a list inside": "# Nights\n\n> [!blocks] Key Concepts\n> - [[E1]]\n",
    "headings": "# Nights\n\n## Notes\n\n- [[E1]]\n\n## More\n\ntext\n",
    "the footer also in code": "```\n> [!compass] Way\n```\n\n- [[E1]]\n\n> [!compass] Way\n",
    "windows line ends": "# Nights\r\n\r\n## A\r\n\r\n- [[E1]]\r\n",
    "backticks in the last line (line)": "# Nights\n\n- run `make` and ``a`b``\n",
    "backticks around the last line (line)": "# Nights\n\n`make`\n",
    "backticks in a heading": "# Nights\n\n## Notes on `make`\n\n- [[E1]]\n",
    "backticks in a callout": "# Nights\n\n> [!blocks] The `make` tool\n> - [[E1]]\n",
    "the section with an indented text below its last item": "# Nights\n\n## Sleep\n\n- [[E1]]\n- [[E2]]\n  more about it\n\tand more\n\ntext\n\n## More\n",
    "the section with an indented text below a blank line": "# Nights\n\n## Sleep\n\n- [[E1]]\n\n  a paragraph of the item\n",
    "the section with a list in the list": "# Nights\n\n## Sleep\n\n1. [[E1]]\n   - [[E2]]\n     more\n",
    "the section with no list and an indented text": "# Nights\n\n## Sleep\n  text\n\nmore\n",
}
FOOD = {**SECTION, "new_section": "Food"}
SETS = {
    "a section and an ordinary entry": lambda: [note("S01", "Dreams"), note("S02", "Walks", anchor=None)],
    "an ordinary entry and a section": lambda: [note("S01", "Walks", anchor=None), note("S02", "Dreams")],
    "two sections": lambda: [note("S01", "Dreams"), note("S02", "Yawns", anchor=FOOD)],
    "two ordinary entries": lambda: [note("S01", "Walks", anchor=None), note("S02", "Runs", anchor=None)],
    "a section and an extension entry": lambda: [note("S01", "Dreams"), extension()],
    "titles with backticks": lambda: [note("S01", "The `make` tool"), note("S02", "Runs of ``a`b``", anchor=None)],
    "two sections of two entries, an extension entry and an ordinary one": lambda: [
        note("S01", "Dreams"), note("S02", "Yawns", anchor=FOOD), note("S03", "Naps"), note("S04", "Soups", anchor=FOOD),
        note("S06", "Walks", anchor=None), extension()],
}


@pytest.mark.parametrize("items", SETS.values(), ids=SETS)
@pytest.mark.parametrize("moc", MOCS.values(), ids=MOCS)
def test_the_readable_file_followed_by_hand_gives_what_hashi_writes(build, moc, items):  # noqa: F811
    result = build(items(), moc=moc)
    found = entries(result)
    assert all(a["anchor"]["value"] for a in found)
    assert by_hand(result.md, moc) == after(moc, found)


# ── A MOC that the set creates ───────────────────────────────────────────────

NEW_MOCS = {
    "placeholder at the end": ("# {{title}}\n\n{{body}}\n", ("block", "# Rest", "after")),
    "placeholder below properties": ("---\ntags: [map]\n---\n\n# {{title}}\n\n{{body}}\n", ("block", "# Rest", "after")),
    "placeholder in the last line": ("# {{title}}\n\nAll about {{title}}\n", ("line", "All about Rest", "after")),
    "nothing but the placeholder": ("{{body}}\n", ("block", "---\n\n---", "after")),
    "properties and the placeholder": ("---\ntags: [map]\n---\n{{body}}\n", ("block", "tags: [map]\n---", "after")),
    "only heading with a placeholder": ("# T\n\n## About {{title}}\n\n{{body}}\n", ("heading", "About Rest", "after")),
    # What the template alone can tell stays as it was.
    "callout": ("# {{title}}\n\n> [!blocks] Key Concepts\n\n{{body}}\n", ("callout", "[!blocks] Key Concepts", "after")),
    "heading": ("# {{title}}\n\n## About {{title}}\n\n## More\n\n{{body}}\n", ("heading", "More", "after")),
    # Templater can still replace this, so the user decides.
    "templater code at the end": ("# T\n\n<% tp.date.now() %>\n", None),
}


@pytest.mark.parametrize("template,place", NEW_MOCS.values(), ids=NEW_MOCS)
def test_an_entry_into_a_new_moc_is_anchored_on_what_that_moc_holds(build, monkeypatch, tmp_path, template, place):  # noqa: F811
    monkeypatch.setitem(CFG, "callouts.editable", ["blocks"])
    items = [{**MOC_ITEM, "supporting_items": "S01, S02"}, *(note(i, t, mocs=("Rest",), anchor=None) for i, t in (("S01", "Dreams"), ("S02", "Walks")))]
    result = build(items, template=template)
    found = entries(result)
    assert [a["target_moc"] for a in found] == ["Rest", "Rest"]
    if place is None:
        assert [a["anchor"]["value"] for a in found] == [None, None]
        return
    assert [(a["anchor"]["type"], a["anchor"]["value"], a["placement"]) for a in found] == [place] * 2
    (create,) = [a for a in result.doc["actions"] if a["action"] == "create_moc"]
    staged = (tmp_path / "tomo-tmp" / "rendered" / create["rendered_file"]).read_text(encoding="utf-8")
    moc = re.sub(r"^tomo:\n(?:[ \t].*\n)+", "" if "tags:" in staged else "\n", staged, count=1, flags=re.M)      # Hashi takes the block out
    assert "tomo:" not in moc and "{{" not in moc
    made = after(moc, found)
    assert "- [[Dreams]]" in made and "- [[Walks]]" in made
    assert by_hand(result.md, moc) == made


def said(md, title):
    block = md[md.index(f" — {title}\n"):]
    return block.split("\n\n")[0].rstrip("\n").split("\n")[5:7]


@pytest.mark.parametrize("moc,anchor,sentence", [
    ("# Nights\n", f"the line `# Nights` {ENDED} (block, placement: after)", "find that line**, then add the line below immediately after it"),
    (PROPERTIES, f"the lines `  - type/others/moc` to `---` {ENDED} (block, placement: after)",
     "find those lines**, then add the line below immediately after them"),
    ("# Nights\n\n- [[E1]]\n- [[E2]]\n", "`- [[E2]]` (line, placement: after)", "find that line**, then add the line below immediately after it"),
], ids=["block", "block of two lines", "line"])
def test_an_entry_after_a_line_is_said_to_go_above_what_the_set_added_there(build, moc, anchor, sentence):  # noqa: F811
    """The section was written after the same line just before, so "the end" is no longer where the entry goes."""
    result = build([note("S01", "Dreams"), note("S02", "Walks", anchor=None)], moc=moc)
    section, entry = entries(result)
    assert section["anchor"] == entry["anchor"] and (section["placement"], entry["placement"]) == ("after", "after")
    assert said(result.md, "Walks") == [f"- **Anchor:** {anchor}", f"- **Open the MOC and {sentence}, {ABOVE}."]
    place = anchor.split(" (")[0]
    assert f"write `## Sleep` immediately after {place if 'the line' in place else 'the line ' + place}, {ABOVE}, then a blank line" in result.md
    assert "the end" not in result.md.lower() and "last line" not in result.md


def test_other_places_keep_their_sentences(build):  # noqa: F811
    """A callout and a heading name one place however much stands below them; "before" puts the later one below."""
    assert "write `## Sleep` immediately before the callout `[!compass] Way`, then a blank line" in build(
        [note("S01", "Dreams")], moc=MOCS["footer (callout, before)"]).md
    result = build([note("S01", "Walks", anchor=None)], moc=MOCS["footer (callout, before)"])
    assert said(result.md, "Walks") == ["- **Anchor:** `[!compass] Way` (callout, placement: before)",
                                        "- **Open the MOC and find that callout**, then add the line below immediately before it."]
    result = build([note("S01", "Walks", anchor=None)], moc=MOCS["headings"])
    assert said(result.md, "Walks") == ["- **Anchor:** `Notes` (heading, placement: after)",
                                        "- **Open the MOC and find that heading**, then add the line below immediately after it."]


@pytest.mark.parametrize("kind,value,placement,lines", [
    ("line", "- [[E2]]", "before", ["- **Anchor:** `- [[E2]]` (line, placement: before)",
                                    "- **Open the MOC and find that line**, then add the line below immediately before it."]),
    ("block", "- a\n\n- b", "before", [f"- **Anchor:** the lines `- a` to `- b` {ENDED} (block, placement: before)",
                                         "- **Open the MOC and find those lines**, then add the line below immediately before them."]),
    ("line", "- [[E2]]", "inside", ["- **Anchor:** `- [[E2]]` (line, placement: inside)"]),
    ("block", "x\n```", "after", [f"- **Anchor:** the lines `x` to ```` ``` ```` {ENDED} (block, placement: after)",
                                  f"- **Open the MOC and find those lines**, then add the line below immediately after them, {ABOVE}."]),
    ("line", "a\nb", "after", ["- **Anchor:** `a\nb` (line, placement: after)",
                               f"- **Open the MOC and find that line**, then add the line below immediately after it, {ABOVE}."])])
def test_only_an_entry_after_its_lines_is_told_where_it_stands_among_the_others(kind, value, placement, lines):
    """Before a line the later entry stands below the earlier one, as "before" says; Hashi refuses `inside`."""
    assert entry_at_lines({"type": kind, "value": value}, placement) == lines


def test_by_hand_takes_the_words_as_they_stand():
    """The reader of this file is no better than its rules: the end of a MOC that has grown is not the line named."""
    def link(id_, title, section=None, anchor=None):
        return {"id": id_, "action": "link_to_moc", "target_moc": "A", "target_moc_path": None, "source_note_title": title,
                "anchor": anchor or {"type": "block", "value": "# A"}, "placement": "after", "line_to_add": f"- [[{title}]]",
                **({"new_section": section} if section else {})}
    parts = with_section_headings([link("I1", "One", "Sleep"), link("I2", "Two", "Food")])
    md = "\n\n".join(p if isinstance(p, str) else f"### {p['id']} — Add link to [[A]] — x\n- **Section:** `{p['new_section']}` in [[A]], "
                     f"as described above\n- **Add this line:** `{p['line_to_add']}`" for p in parts) + "\n\n"
    assert by_hand(md, "# A\n") == "# A\n## Food\n\n- [[Two]]\n\n## Sleep\n\n- [[One]]\n\n"
    with pytest.raises(AssertionError, match="no rule for the place"):
        by_hand(md.replace(f"the line `# A` {ENDED}", "the last line of the MOC (`# A`)"), "# A\n")
    with pytest.raises(AssertionError, match="no rule for"):
        Hand("# A\n").entry("- **Anchor:** `# A` (line, placement: after)\n- **Open the MOC and go to its end**, then add the line below.", "x")
