#!/usr/bin/env python3
# version: 0.1.0
"""by_hand_kit.py — a user who follows a whole instructions.md by its words, from the top to the bottom (052 T4.5).

`User.follow` does what each entry says and ticks its box where the file says so. It knows every sentence of an entry and
fails on any other, so a new sentence needs a rule here, and with it an answer to what a user makes of it. What the
user edited since Tomo read the notes is what differs between `read` and `files`: only the user knows that.

The rules for one kind stand where that kind is tested alone: MOC entries (`Hand`), trackers. Not named `test_*`: pytest
does not collect it.
"""
from __future__ import annotations

import json
import re

import yaml

from readable_by_hand_helpers import BY_HAND
from test_052_moc_entries_by_hand import HEADING, Hand, comparable, spans
from test_052_tracker_by_hand import by_hand as set_tracker

ONLY = re.compile(r"- \*\*Only if (?:step (I\d+) is|steps (I\d+(?:, I\d+)* and I\d+) are) done\.\*\* Otherwise (?:change nothing|keep it)\.")
SKIP_SECTION = "- **Skip this section** if none of its steps below can be done."
NO_LINE = "- **If the note has no such line**, change nothing."
PLAIN = r"(?:>\s*)?(?:(?:[-*+]|\d+\.)\s+)?"                      # "a `>` or a list mark before it does not count"
TIMED = re.compile(r"-\s+(\d\d:\d\d):")
INDENTED = re.compile(r"[ \t]+\S")
C = "(`.*`)"                                                     # one or more code spans, read with `spans`

MOVE = {"?rendered": r"- \*\*Rendered file:\*\* \[\[.*\]\]", "from": rf"- \*\*From:\*\* {C}", "to": rf"- \*\*To:\*\* {C}",
        "?new": r"- \*\*New folder:\*\* .*", "?parent": r"- \*\*Parent MOC:\*\* \[\[.*\]\]", "?items": r"- \*\*Supporting items:\*\* .*",
        "?source": r"- \*\*Source \(reference\):\*\* \[\[.*\]\]", "?after": r"- \*\*After moving:\*\* run `Templater.*"}
NOTE = {"note": r"- \*\*(?:Note|Target):\*\* \[\[.*\]\]", "path": rf"- \*\*Path:\*\* {C}"}
FIND_UP = r"- \*\*Find the line:\*\* the first one that begins with (`.*?`)\. A `>` or a list mark before it does not count, and stays\."
FENCE = r"(`{4,}markdown)"
BELOW = "the next heading of the same or higher level"
EDITED = r"- \*\*Have you edited %s since Tomo read %s\?\*\* Then %s: your edits would be lost\."
# Per beginning of a title: the method of `User` that does it, and the sentences of the entry in their order. `?` before a
# name marks one that not every entry has.
SENTENCES = {
    **{f"{title}: ": ("move", MOVE) for title in ("Create MOC", "Move note", "Move attachment")},
    "Update ": ("relationship", {
        "path": rf"- \*\*Path:\*\* {C}", "marker": rf"- \*\*Marker:\*\* {C}", "find": FIND_UP, "none": re.escape(NO_LINE),
        "stop": rf"- \*\*If it does not read\*\* {C}, change nothing: it was changed after Tomo read the note\.",
        "line": rf"- \*\*Replace marker line with:\*\* {C}"}),
    "Remove broken up:: link": ("up_link", {
        **NOTE, "find": FIND_UP,
        "link": rf"- \*\*Link to remove:\*\* the first {C} on that line, also with a display text \({C}\), together with the comma and "
                r"space between it and the link before it, or after it when it is the first\. `up::` itself stays, also without a link\."}),
    "Unlink dead link": ("dead_link", {
        **NOTE, "how": rf"- \*\*Unlink:\*\* in the text of the note, every {C} becomes {C}, and every {C} becomes {C}\. An embed loses its `!` too\.",
        "leave": rf"- \*\*Leave as they are:\*\* the properties, and links to a part of that note \({C}\)\."}),
    "Repoint dead link": ("dead_link", {
        **NOTE, "how": rf"- \*\*Repoint:\*\* in the text of the note, every {C} becomes {C}, and every {C} becomes {C}\.()",
        "leave": rf"- \*\*Leave as they are:\*\* the properties, and links to a part of that note \({C}\)\."}),
    **{f"{verb} `": ("property", {
        **NOTE, "property": rf"- \*\*Property:\*\* {C}", "change": rf"- \*\*Change:\*\* (?:set to {C}|remove this property)",
        "guard": rf"- \*\*Guard:\*\* (?:property must currently be absent|current value must equal {C}) — otherwise change nothing"}) for verb in ("Set", "Remove")},
    "Add log ": ("log", {
        "day": r"- \*\*Daily note:\*\* \[\[(.*)\]\]", "section": rf"- \*\*Section:\*\* {C}",
        "position": r"- \*\*Position:\*\* (.*)", "line": rf"- \*\*Add this line:\*\* {C}"}),
    "Insert ": ("insert", {
        **NOTE, "anchor": r"- \*\*Anchor:\*\* (.*) \((\w+), placement: (\w+)\)", "where": r"- \*\*Where:\*\* (.*)",
        "?absent": rf"- \*\*If the note has a line that begins with {C} by now\*\*, change nothing\. A `>` or a list mark before it does not count\.",
        "block": r"- \*\*Insert this block:\*\*", "fence": FENCE}),
    "Replace the body of ": ("section", {
        **NOTE, "anchor": rf"- \*\*Anchor:\*\* {C} \(heading\)",
        "where": rf"- \*\*Where:\*\* everything between that heading line and {BELOW} is discarded; the heading line itself stays",
        "?edited": EDITED % ("this section", "it", "change nothing"),
        "block": r"- \*\*Replace it with this block:\*\*", "fence": FENCE}),
    "Replace Tomo's block": ("block", {
        **NOTE, "scope": r"- \*\*Scope:\*\* .*", "start": rf"- \*\*Start marker line:\*\* {C}", "end": rf"- \*\*End marker line:\*\* {C}",
        "where": r"- \*\*Where:\*\* every line between these two marker lines is replaced; both marker lines and all other text stay as they are",
        "?edited": EDITED % ("the lines between the markers", "them", "change nothing"),
        "?none": r"- \*\*Put these lines between them:\*\* none — remove every line between the two marker lines",
        "?block": r"- \*\*Put these lines between them:\*\*", "?fence": FENCE}),
    "Delete source note": ("delete", {
        "source": r"- \*\*Source:\*\* \[\[(.*)\]\]", "?edited": EDITED % ("the text of this note", "it", "keep the note"),
        "action": r"- \*\*Action:\*\* Delete the note from the inbox — .*"}),
    "Skip — ": ("skip", {"?source": r"- \*\*Source:\*\* \[\[.*\]\]", "reason": r"- \*\*Reason:\*\* .*"}),
}


def sentences(title: str, lines: list[str]) -> tuple[str, dict[str, tuple], list[str]]:
    """What does the entry, the groups of each of its sentences by name, and the lines of its block. Fails on a
    sentence without a rule."""
    does, rules = next((rule for begin, rule in SENTENCES.items() if title.startswith(begin)), (None, {}))
    assert does, f"no rule for the entry: {title}"
    found, at = {}, 0
    for name, words in rules.items():
        match = re.fullmatch(words, lines[at]) if at < len(lines) else None
        if match:
            found[name.lstrip("?")], at = match.groups(), at + 1
        else:
            assert name.startswith("?"), f"{title}: no rule for {lines[at:at + 1]}, expected {name}"
    if "fence" in found:
        end = lines.index(found["fence"][0].removesuffix("markdown"), at)
        block, at = lines[at:end], end + 1
    else:
        block = []
    assert at == len(lines), f"{title}: no rule for {lines[at:]}"
    return does, found, block


def one(text: str) -> str:
    """The one text that is put into code in ``text``."""
    (span,) = spans(text)
    return span


def body(text: str) -> str:
    """The text of a note without its properties."""
    return re.sub(r"\A---\n(?:.*\n)*?---\n", "", text)


def entries(md: str) -> list[list[str]]:
    """The blocks below `# Instructions`, each from its heading on. A heading inside a fence is text of a block."""
    blocks, fence = [], None
    for line in md.split("\n"):
        if fence is None and re.match(r"#{2,3} ", line):
            blocks.append([])
        fence = line.removesuffix("markdown") if fence is None and re.fullmatch(FENCE, line) else None if line == fence else fence
        if blocks:
            blocks[-1].append(line)
    return [("\n".join(block).rstrip("\n")).split("\n") for block in blocks]


class User:
    """A vault under the hands of a user without Hashi."""

    def __init__(self, files: dict[str, str], read: dict[str, str] | None = None):
        self.notes = {path: Hand(text) for path, text in files.items()}
        self.read, self.found = read or files, dict(files)
        self.ticked: list[str] = []

    def files(self) -> dict[str, str]:
        return {path: hand.text() for path, hand in self.notes.items()}

    def follow(self, md: str) -> User:
        assert md.split("\n## ")[0].endswith(f"\n\n{BY_HAND}\n"), "nobody says from where to where the file is to be followed"
        sections: dict[str, str] = {}
        for head, *lines in entries(md):
            if section := re.fullmatch(r"### Section (`.*`) in \[\[.*\]\]", head):
                assert lines[0] == SKIP_SECTION, f"no rule for the section: {lines[0]}"
                sections[one(section.group(1))] = "\n".join([head, *lines])
            elif entry := re.fullmatch(r"### (I\d+) — (.*)", head):
                assert lines[0] == "- [ ] Applied", head
                try:
                    made = self.entry(entry.group(2), lines[1:], sections)
                except StopIteration:                                                    # its place is missing
                    made = False
                self.ticked += [entry.group(1)] if made else []
        return self

    def entry(self, title: str, lines: list[str], sections: dict[str, str]) -> bool:
        """Do what one entry says. True: the change is made, or was there already."""
        needed = ONLY.fullmatch(lines[0])
        lines = lines[1:] if needed else lines
        assert not any("Only if" in line for line in lines), title
        if needed and not set(re.findall(r"I\d+", needed.group(1) or needed.group(2))) <= set(self.ticked):
            return False
        if title.startswith("Add link to [["):
            return self.link("\n".join(lines), sections)
        if title.startswith("Daily update: [["):
            return self.tracker(title, lines)
        does, said, block = sentences(title, lines)
        return getattr(self, does)(said, block)

    # What an entry names, or StopIteration when it is not there.

    def note(self, path: str) -> Hand:
        return next(hand for at, hand in self.notes.items() if at == path)

    def named(self, link: str) -> str:
        """The path of the note a link names."""
        name = link.split("|")[0]
        found = [p for p in self.notes if p in (name, f"{name}.md") or p.endswith((f"/{name}.md", f"/{name}"))]
        assert len(found) < 2, "the link leads to one of several notes"
        return next(iter(found))

    @staticmethod
    def begins(hand: Hand, marker: str) -> int | None:
        return next((i for i, line in enumerate(hand.lines) if re.match(PLAIN + re.escape(marker), line)), None)

    @staticmethod
    def heading(hand: Hand, name: str, read=str) -> tuple[int | None, int]:
        """The heading's line, and the line of the next heading of the same or a higher level, or the note's end."""
        code, found = hand.code(), []
        for i, line in enumerate(hand.lines):
            if not code[i] and (head := HEADING.fullmatch(line)):
                found.append((i, len(head.group(1)), head.group(2)))
        at, level = next(((i, level) for i, level, text in found if read(text) == read(name)), (None, 0))
        return at, next((i for i, other, _ in found if at is not None and i > at and other <= level), len(hand.lines))

    # ── One method per kind ──────────────────────────────────────────────────

    def move(self, said, _block) -> bool:
        source, place = one(said["from"][0]), one(said["to"][0])
        if source not in self.notes or place in self.notes:
            return source not in self.notes and place in self.notes            # Obsidian refuses a second file at one place
        self.notes[place] = self.notes.pop(source)
        return True

    def link(self, text: str, sections: dict[str, str]) -> bool:
        line = one(re.search(r"^- \*\*Add this line:\*\* (`.*`)$", text, re.M).group(1))
        if section := re.match(r"- \*\*Section:\*\* (`.*`) in \[\[", text):
            name = one(section.group(1))
            hand = self.note(one(re.search(r"^- \*\*Path:\*\* (`.*`)$", sections[name], re.M).group(1)))
            at, end = self.heading(hand, name, comparable)
            if at is None or line not in hand.lines[at:end]:
                hand.section_entry(name, sections[name], line)
            return True
        hand = self.note(one(re.search(r"^- \*\*Path:\*\* (`.*`)$", text, re.M).group(1)))
        if (f"> {line}" if "placement: inside)" in text else line) not in hand.lines:
            hand.entry(text, line)
        return True

    def relationship(self, said, _block) -> bool:
        hand, marker = self.note(one(said["path"][0])), one(said["find"][0])
        at, new = self.begins(hand, marker), one(said["line"][0])
        if at is None:
            return False
        before, text = re.fullmatch(rf"({PLAIN})(.*)", hand.lines[at]).groups()
        if text.rstrip() not in (one(said["stop"][0]), new):
            return False
        hand.lines[at] = before + new
        return True

    def up_link(self, said, _block) -> bool:
        hand = self.note(one(said["path"][0]))
        at, (plain, shown) = self.begins(hand, one(said["find"][0])), map(one, said["link"])
        words = "(?:" + re.escape(plain) + "|" + re.escape(shown).replace("…", ".*?") + ")"
        if at is not None and (found := re.search(rf", {words}|{words}, |{words}", hand.lines[at])):
            hand.lines[at] = hand.lines[at][:found.start()] + hand.lines[at][found.end():]
        return True

    def dead_link(self, said, _block) -> bool:
        hand = self.note(one(said["path"][0]))
        *pairs, last = said["how"]
        old, new, old_shown, new_shown = map(one, [*pairs, last] if last else pairs)
        assert old_shown == old.replace("]]", "|words]]") and new_shown == (new.replace("]]", "|words]]") if "[[" in new else "words")
        assert one(said["leave"][0]) == old.replace("]]", "#…]]")
        embed = "!?" if last else ""                                                     # only an unlinked embed loses its mark
        text = hand.lines.index("---", 1) + 1 if hand.lines[:1] == ["---"] else 0        # the properties stay
        for i in range(text, len(hand.lines)):
            hand.lines[i] = re.sub(embed + re.escape(old), lambda _: new, hand.lines[i])
            hand.lines[i] = re.sub(embed + re.escape(old_shown).replace("words", r"([^\]]*)"),
                                   lambda m: new_shown.replace("words", m.group(1)), hand.lines[i])
        return True

    def property(self, said, _block) -> bool:
        hand, name = self.note(one(said["path"][0])), one(said["property"][0])
        close = hand.lines.index("---", 1) if hand.lines[:1] == ["---"] else -1
        values = yaml.safe_load("\n".join(hand.lines[1:close])) or {} if close > 0 else {}
        there, wanted = said["guard"][0], said["change"][0]
        assert not any("\\u" in text for text in (there or "", wanted or "")), "nobody reads that as a name"
        if name in values if there is None else name not in values or values[name] != json.loads(one(there)):
            return False
        values.pop(name, None)
        values.update({name: json.loads(one(wanted))} if wanted else {})
        kept = yaml.safe_dump(values, allow_unicode=True, sort_keys=False).split("\n")[:-1] if values else []
        hand.lines[:close + 1] = ["---", *kept, "---"]
        hand.own = [False] * len(hand.lines)
        return True

    def tracker(self, title: str, lines: list[str]) -> bool:
        assert re.fullmatch(r"- \*\*Open:\*\* \[\[.*\]\]", lines[0]), lines[0]
        path = self.named(re.fullmatch(r"Daily update: \[\[(.*)\]\]", title).group(1))
        block, before = "\n".join([title, "- [ ] Applied", *lines]), self.notes[path].text()
        after = set_tracker(block, before)
        self.notes[path] = Hand(after)
        # Made, or there already: the line that the entry asks for, alone or in brackets.
        new = spans(lines[-1])[0] if len(lines) > 3 else spans(lines[1])[-1]
        return after != before or re.search(rf"(?:^|[\[(]|[-*>] ){re.escape(new)}(?:$|[\])])", after, re.M) is not None

    def log(self, said, _block) -> bool:
        hand, line = self.notes[self.named(said["day"][0])], one(said["line"][0])
        name, words = HEADING.fullmatch(one(said["section"][0])).group(2), said["position"][0]
        at, end = self.heading(hand, name)
        if at is None:
            return False
        if line in hand.lines[at:end]:
            return True
        filled = [i for i in range(at + 1, end) if hand.lines[i].strip()]
        last = filled[-1] + 1 if filled else at + 1
        by_time = re.fullmatch(r"by time, right below the last entry of (\d\d:\d\d) or earlier \(and its indented lines\); right below the heading "
                               r"if all are later\. If no entry there begins with a time, as the last line of that section\.", words)
        if words == "right below the heading.":
            to = at + 1
        elif words == f"as the last line of that section, above {BELOW}.":
            to = last
        else:
            assert by_time, f"no rule for the position: {words}"
            timed = [(i, found.group(1)) for i in filled if (found := TIMED.match(hand.lines[i]))]
            earlier = [i for i, time in timed if time <= by_time.group(1)]
            to = earlier[-1] + 1 if earlier else at + 1 if timed else last
            while earlier and to < end and INDENTED.match(hand.lines[to]):
                to += 1
        hand.put(to, [line])
        return True

    def insert(self, said, block) -> bool:
        hand = self.note(one(said["path"][0]))
        (named, kind, placement), where = said["anchor"], said["where"][0]
        if "absent" in said and self.begins(hand, one(said["absent"][0])) is not None:
            return False
        if kind == "heading":
            name = one(named)
            at, end = self.heading(hand, name)
            if at is None:
                return False
            to = {f"immediately above the heading line {named}": at, f"immediately below the heading line {named}, above the section's own body": at + 1,
                  f"as the last lines of the section under {named}, above {BELOW}": end}[where]
        elif kind == "callout":
            assert (placement, where) == ("inside", "right below the last line of that callout that begins with `>`. Put `> ` before each line of the block.")
            _first, to = hand.find("callout", [one(named)], None)
            block = [f"> {line}" for line in block]
        else:
            assert kind == "block" and where == "right below these lines, as the first row of the table"
            lines = spans(re.fullmatch(r"the lines (`.*`), one right below the other", named).group(1))
            to = next(i for i in range(len(hand.lines)) if [x.rstrip() for x in hand.lines[i:i + len(lines)]] == lines) + len(lines)
        hand.put(to, block)
        return True

    def section(self, said, block) -> bool:
        path = one(said["path"][0])
        hand, name = self.note(path), one(said["anchor"][0])
        if "edited" in said and self._part(self.read, path, name) != self._part(self.found, path, name):
            return False
        at, end = self.heading(hand, name)
        if at is None:
            return False
        hand.lines[at + 1:end], hand.own[at + 1:end] = block, [True] * len(block)
        return True

    def _part(self, files, path, name) -> list[str]:
        at, end = self.heading(hand := Hand(files[path]), name)
        return hand.lines[at:end]

    def block(self, said, block) -> bool:
        path, marks = one(said["path"][0]), (one(said["start"][0]), one(said["end"][0]))
        hand = self.note(path)

        def inside(hand):
            first, last = [next(i for i, line in enumerate(hand.lines) if line.rstrip() == mark) for mark in marks]
            return first + 1, last
        read, found = (Hand(files[path]) for files in (self.read, self.found))
        if "edited" in said and read.lines[slice(*inside(read))] != found.lines[slice(*inside(found))]:
            return False
        first, end = inside(hand)
        hand.lines[first:end], hand.own[first:end] = block, [True] * len(block)
        return True

    def delete(self, said, _block) -> bool:
        try:
            path = self.named(said["source"][0])
        except StopIteration:
            return True                                                                  # deleted already
        if "edited" in said and body(self.read[path]) != body(self.found[path]):
            return False
        del self.notes[path]
        return True

    def skip(self, _said, _block) -> bool:
        return True
