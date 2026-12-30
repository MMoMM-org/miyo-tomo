#!/usr/bin/env python3
# version: 0.2.1
"""test_052_tracker_by_hand.py — a tracker changed by hand as instructions.md says is the one Hashi writes (052 T4.5).

PRD F2-AC1. `by_hand` does to a daily note what the sentences say, taken by their words. The expected notes are what
Hashi's `updateTracker.ts` and `guards/locators.ts` (bd029b2) make of the same action.

All data is synthetic; every file goes to tmp_path.
"""
from __future__ import annotations

import json
import re

import pytest

from test_052_certain_deletions_pass2 import pass2  # noqa: F401
from test_052_withdrawal_and_coverage import trackers, vault  # noqa: F401

from lib.render_md import _render_action_md  # noqa: E402
from lib.tracker_values import current_value  # noqa: E402

HEADING = re.compile(r"(#{1,6})\s+(.*)")
NO_LINE = "- **If the note has no such line**, change nothing."


def spans(text):
    found = [m.group(2) for m in re.finditer(r"(`+)(.+?)(?<!`)\1(?!`)", text)]
    return [s[1:-1] if s[0] == s[-1] == " " and s.strip(" ") else s for s in found]


def section(lines, name, callout_only):
    """The lines below the heading ``name``, or in the callout of that title when the words lead there."""
    if not callout_only:
        for at, line in enumerate(lines):
            if (head := HEADING.fullmatch(line)) and head.group(2) == name:
                level = len(head.group(1))
                return range(at + 1, next((i for i in range(at + 1, len(lines)) if (h := HEADING.fullmatch(lines[i])) and len(h.group(1)) <= level), len(lines)))
    for at, line in enumerate(lines):
        opener = re.fullmatch(r">\s*(\[!\w+\])\s*(.*)", line)
        if opener and name.lower() == (line[1:].strip() if callout_only else opener.group(2)).lower():
            return range(at + 1, next((i for i in range(at + 1, len(lines)) if not lines[i].startswith(">")), len(lines)))
    return range(0)


def by_hand(md, note):
    lines, steps = note.split("\n"), md.split("\n")[3:]
    if tick := re.fullmatch(r"- \*\*Tick the box:\*\* change the first line that is exactly (`.*`) to (`.*`), wherever it stands in the note\. "
                            r"If a line (`.*`) is there already, nothing is left to do\.", steps[0]):
        assert steps[1:] == [NO_LINE], md
        (old,), (new,), (there,) = map(spans, tick.groups())
        if there not in lines and old in lines:
            lines[lines.index(old)] = new
        return "\n".join(lines)
    if untick := re.fullmatch(r"- \*\*Untick the box:\*\* change every line that is exactly (`.*`) to (`.*`), wherever it stands in the note\.", steps[0]):
        assert steps[1:] == [NO_LINE], md
        (old,), (new,) = map(spans, untick.groups())
        return "\n".join(new if line == old else line for line in lines)

    assert steps[1] == NO_LINE and len(steps) == 5, md
    wrong = re.fullmatch(r"- \*\*If its value is (?:not\*\* (`.*`), change nothing: it was changed|there already\*\*, change nothing \(spaces are no value\): it was entered) after Tomo read the note\.",
                         steps[2].replace("**If it has a value already**", "**If its value is there already**"))
    old = spans(wrong.group(1))[0] if wrong and wrong.group(1) else "" if wrong else None          # None: nobody told the user to stop
    assert re.fullmatch(r"- \*\*(?:Replace|Add) the value\.\*\* The tracker then reads:", steps[3]), md
    (new,) = spans(steps[4])
    if inline := re.fullmatch(r"- \*\*Find the tracker:\*\* the first line in the note that begins with (`.*`); before it may stand a `-` or `\*`, then a `>`, each with a space behind it\. "
                              r"Its value is all that follows\. Without one, the first (`.*`) in a line, and without that the first (`.*`): "
                              r"keep the brackets and everything around them\.", steps[0]):
        name = spans(inline.group(1))[0]
        for at, line in enumerate(lines):
            if found := re.fullmatch(rf"(\s*(?:[-*]\s+)?(?:>\s+)?){re.escape(name)}(.*)", line):
                if old in (None, found.group(2).strip()):
                    lines[at] = found.group(1) + new
                return "\n".join(lines)
        for words, closer in ((inline.group(2), "]"), (inline.group(3), ")")):
            opening = spans(words)[0].removesuffix(f" …{closer}")
            for at, line in enumerate(lines):
                if (begin := line.find(opening)) >= 0 and (end := line.find(closer, begin)) >= 0:
                    if old in (None, line[begin + len(opening):end].strip()):
                        lines[at] = line[:begin] + opening[0] + new + line[end:]
                    return "\n".join(lines)
        return note
    callout = re.fullmatch(r"- \*\*Find the tracker:\*\* the first line that begins with (`.*?`+) (?:under the heading (`.*`)\. "
                           r"Without that heading, look in the callout that has this title right after its `\[!…\]`|in the callout (`.*`))\. Its value is all that follows\.", steps[0])
    assert callout, md
    name = spans(callout.group(1))[0]
    where = section(lines, spans(callout.group(2) or callout.group(3))[0], callout.group(3) is not None)
    for at in where:
        if lines[at].startswith(name):
            if old in (None, lines[at][len(name):].strip()):
                lines[at] = new
            break
    return "\n".join(lines)


def action(syntax, value, note="", where=None, field="Sleep"):
    """The action for the ``note`` that Tomo read."""
    kind = "checkbox" if "checkbox" in syntax else syntax
    known = {} if kind == "checkbox" else {"expected_value": current_value(note, field, kind, where) or ""}
    return {"id": "I01", "action": "update_tracker", "daily_note_path": "D.md", "date": "2026-12-27", "field": field, "value": value,
            "syntax": syntax, "section": where, **known}


BOX, DONE = "- [ ] Sleep", "- [x] Sleep"
IN_HABIT = "# Day\n> Sleep:: 1\n\n## Habit\n\n> Sleep:: 7\n> Mood:: 3\n"
CASES = {
    "tick": ("checkbox", True, None, f"# Day\ntext\n{BOX}\n", f"# Day\ntext\n{DONE}\n"),
    "tick, the box stands outside its section": ("checkbox", True, "Habit", f"{BOX}\n\n## Habit\n\ntext\n", f"{DONE}\n\n## Habit\n\ntext\n"),
    "tick, two boxes": ("checkbox", True, None, f"{BOX}\n{BOX}\n", f"{DONE}\n{BOX}\n"),
    "tick, one is ticked": ("checkbox", True, None, f"{BOX}\n{DONE}\n", f"{BOX}\n{DONE}\n"),
    "tick, look-alikes": ("checkbox", True, None, f"{BOX} well\n  {BOX}\n{BOX}\n", f"{BOX} well\n  {BOX}\n{DONE}\n"),
    "tick, another text counts as yes": ("checkbox", "no", None, f"{BOX}\n", f"{DONE}\n"),
    "tick, no box": ("checkbox", True, None, "Sleep:: 7\n", "Sleep:: 7\n"),
    "untick": ("checkbox", False, None, f"{DONE}\ntext\n", f"{BOX}\ntext\n"),
    "untick, two boxes": ("checkbox", False, None, f"{DONE}\n{BOX}\n{DONE}\n", f"{BOX}\n{BOX}\n{BOX}\n"),
    "untick, an empty text": ("checkbox", "", None, f"{DONE}\n", f"{BOX}\n"),
    "untick, zero": ("checkbox", 0, None, f"{DONE}\n", f"{BOX}\n"),
    "tick by the other name": ("task_checkbox", True, None, f"{BOX}\n", f"{DONE}\n"),
    "untick by the other name": ("task_checkbox", False, None, f"{DONE}\n", f"{BOX}\n"),
    "line": ("inline_field", "6", None, "a\nSleep:: 7\n", "a\nSleep:: 6\n"),
    "line outside its section": ("inline_field", "6", "Habit", "Sleep:: 7\n\n## Habit\n\ntext\n", "Sleep:: 6\n\n## Habit\n\ntext\n"),
    "line without a value": ("inline_field", 6, None, "Sleep::\n", "Sleep:: 6\n"),
    "line in a list": ("inline_field", "6", None, "  - Sleep::7\n", "  - Sleep:: 6\n"),
    "line in a callout": ("inline_field", "6", None, "> [!note]\n> Sleep:: 7\n", "> [!note]\n> Sleep:: 6\n"),
    "line below a bracket": ("inline_field", "6", None, "I [Sleep:: 5] well\nSleep:: 7\n", "I [Sleep:: 5] well\nSleep:: 6\n"),
    "brackets": ("inline_field", "6", None, "a (Sleep:: 5)\nI slept [Sleep:: 7] hours\n", "a (Sleep:: 5)\nI slept [Sleep:: 6] hours\n"),
    "round brackets": ("inline_field", "6", None, "I slept (Sleep:: 7) hours\n", "I slept (Sleep:: 6) hours\n"),
    "no line": ("inline_field", "6", None, "text\n", "text\n"),
    "callout form under a heading": ("callout_body", "6", "Habit", IN_HABIT, IN_HABIT.replace("7", "6")),
    "callout form in a callout": ("callout_body", "6", "Habit", "> Sleep:: 1\n\n> [!note] habit\n> Sleep::\n", "> Sleep:: 1\n\n> [!note] habit\n> Sleep:: 6\n"),
    "callout form in a typed callout": ("callout_body", "6", "[!note] Habit", f"{IN_HABIT}\n> [!note] Habit\n> Sleep:: 8\n", f"{IN_HABIT}\n> [!note] Habit\n> Sleep:: 6\n"),
    "callout form in a typed callout, a heading reads the same": ("callout_body", "6", "[!note] Habit", "## [!note] Habit\n> Sleep:: 7\n\n> [!note] Habit\n> Sleep:: 8\n",
                                                                  "## [!note] Habit\n> Sleep:: 7\n\n> [!note] Habit\n> Sleep:: 6\n"),
    "callout form in a section of its own name": ("callout_body", "6", None, "## Sleep\n> Sleep:: 7\n", "## Sleep\n> Sleep:: 6\n"),
    "callout form, the heading has none": ("callout_body", "6", "Habit", "## Habit\n\n> [!note] Habit\n> Mood:: 7\n", "## Habit\n\n> [!note] Habit\n> Mood:: 7\n"),
}


@pytest.mark.parametrize("syntax,value,where,note,written", CASES.values(), ids=CASES)
def test_the_tracker_changed_by_hand_is_what_hashi_writes(syntax, value, where, note, written):
    assert by_hand(_render_action_md(action(syntax, value, note, where), {}), note) == written


SINCE = {                                                                     # syntax, section, read, now, written
    "typed since": ("inline_field", None, "Sleep::\n", "Sleep:: 7\n", None),
    "spaces since": ("inline_field", None, "Sleep::\n", "Sleep::  \t\n", "Sleep:: 6\n"),
    "zero since": ("inline_field", None, "Sleep::\n", "Sleep:: 0\n", None),
    "changed since": ("inline_field", None, "Sleep:: 7\n", "Sleep:: 8\n", None),
    "a word added since": ("inline_field", None, "Sleep:: 7\n", "Sleep:: 7 well\n", None),
    "emptied since": ("inline_field", None, "Sleep:: 7\n", "Sleep::\n", None),
    "changed since, in brackets": ("inline_field", None, "a [Sleep:: 7] b\n", "a [Sleep:: 8] b\n", None),
    "typed since, in round brackets": ("inline_field", None, "a (Sleep:: ) b\n", "a (Sleep:: 8) b\n", None),
    "a line added since": ("inline_field", None, "a [Sleep:: 7] b\n", "a [Sleep:: 7] b\nSleep:: 8\n", None),
    "typed since, in a callout": ("callout_body", "Habit", "> [!note] Habit\n> Sleep::\n", "> [!note] Habit\n> Sleep:: 7\n", None),
    "changed since, in a callout": ("callout_body", "Habit", "> [!note] Habit\n> Sleep:: 7\n", "> [!note] Habit\n> Sleep:: 8\n", None),
    "a foldable callout by its title": ("callout_body", "Habits", "", "> [!habits]- Habits\n> Sleep::\n", None),
    "a foldable callout by type and title": ("callout_body", "[!habits] Habits", "", "> [!habits]- Habits\n> Sleep::\n", None),
    "a foldable callout by its whole first line": ("callout_body", "[!habits]- Habits", "> [!habits]- Habits\n> Sleep:: 7\n", "> [!habits]- Habits\n> Sleep:: 7\n",
                                                   "> [!habits]- Habits\n> Sleep:: 6\n"),
    "no space behind the mark, in a callout": ("callout_body", "Habit", "", "> [!note] Habit\n>Sleep:: 7\n", None),
    "no space behind the mark": ("inline_field", None, "", ">Sleep:: 7\n", None),
    "no space behind the bullet": ("inline_field", None, "", "-Sleep:: 7\n", None),
}


@pytest.mark.parametrize("syntax,where,read,now,written", SINCE.values(), ids=SINCE)
def test_a_value_entered_since_stays(syntax, where, read, now, written):
    """F2-AC6. None: Hashi writes nothing."""
    assert by_hand(_render_action_md(action(syntax, "6", read, where), {}), now) == (written or now)


@pytest.mark.parametrize("syntax,value,note,written", [
    ("checkbox", True, "- [ ] the `b` one\n", "- [x] the `b` one\n"), ("inline_field", "`6`", "the `b` one:: `7`\n", "the `b` one:: `6`\n"),
    ("callout_body", "`6`", "## the `b` one\n> the `b` one:: 7\n", "## the `b` one\n> the `b` one:: `6`\n")])
def test_a_name_and_a_value_keep_their_backticks(syntax, value, note, written):
    assert by_hand(_render_action_md(action(syntax, value, note, field="the `b` one"), {}), note) == written


@pytest.mark.parametrize("configured,value,note,written", [
    ("checkbox", "true", f"{BOX}\n", f"{DONE}\n"), ("task_checkbox", "true", f"{BOX}\n", f"{DONE}\n"),
    ("checkbox", "false", f"{DONE}\n", f"{BOX}\n"), ("task_checkbox", "false", f"{DONE}\n", f"{BOX}\n"),
    ("inline_field", "6", "Sleep:: 7\n", "Sleep:: 6\n"), ("callout_body", "6", "## Habit\n> Sleep:: 7\n", "## Habit\n> Sleep:: 6\n")])
def test_every_configured_syntax_through_pass_2(pass2, tmp_path, configured, value, note, written):  # noqa: F811
    fields = [{"name": "Sleep", "syntax": configured, "section": "Habit"}]
    (tmp_path / "none.json").write_text(json.dumps({"daily_notes": {"tracker_fields": fields}}), encoding="utf-8")
    days = trackers(("Sleep", value))
    days[0]["trackers"][0]["current_value"] = {f"{DONE}\n": "true", f"{BOX}\n": ""}.get(note, "7")
    result = pass2([], days, notes={"Calendar/301 Daily/2026-12-27.md": note})
    (block,) = [b for b in re.split(r"^(?=#{2,3} )", result.md, flags=re.M) if "Daily update: [[" in b]
    assert by_hand(block.rstrip("\n"), note) == written
    assert "tracker section" not in result.md
