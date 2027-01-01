#!/usr/bin/env python3
# version: 0.1.0
"""test_052_review_answers.py — every answer /review offers at a stop leads on (spec 052 T2.5, ADR-9).

One answer can open or close another question, and tests of single scenarios missed such a pair. So this follows every
offered answer through the real planner and classification: two mapped sections in all states of their block, every
kind of "Tomo Review", with and without items of its own. The dialogue is the one of the skill (reference/pass2.md,
step 7): the user answers every listed section, the others keep the flag of the last preview.

The note does not change meanwhile, so these are wrong:

- `refused`: an answer that was offered comes back as `choice-invalid`, which tells the user that the note changed;
- `no way out`: a question that takes nothing but the answers that led to it;
- `loop`: a new answer leads back to an earlier question;
- `unsaid`: an approved item that does not land, while the preview does not say so, or the other way round;
- `overwritten`: a block not known to be unedited that is replaced without the answer `replace`.

All data is synthetic.
"""
from __future__ import annotations

import itertools
import sys
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TESTS_DIR.parent / "tomo" / "scripts"))
sys.path.insert(0, str(TESTS_DIR))

from lib import review_actions as ra  # noqa: E402
from lib import review_delivery as rdl  # noqa: E402
from lib import review_section_plan as rsp  # noqa: E402
from test_046_t5_2_new_note_sections import row  # noqa: E402
from test_review_instructions import GENERATED, HEADING, MARKER, OWN, PERIOD, TARGET, setup  # noqa: E402

KEYS = {"s1": "One", "s2": "Two"}
SETUP = setup(sections=[*(row(key, heading, "under") for key, heading in KEYS.items()), row("s9", "Numbers", "review")])

# a section's state: how often its heading is in the note, where Tomo's block of it sits, whether that was edited
STATES = {
    "first": (1, None, False), "same": (1, "home", False), "edited": (1, "home", True), "unknown": (1, "home", None),
    "half": (1, "half", None), "inside": (1, "review", False),
    "twice": (2, None, False), "twice-same": (2, "home", False),
    "moved": (1, "else", False), "moved-edited": (1, "else", True), "moved-top": (1, "top", False),
    "gone": (0, None, False), "gone-half": (0, "half", None), "gone-moved": (0, "else", False),
    "gone-edited": (0, "else", True), "gone-unknown": (0, "else", None),
    # the heading is gone, and the block cannot be replaced where it sits
    "gone-top": (0, "top", False), "gone-inside": (0, "review", False), "gone-twin": (0, "twin", False),
    "gone-split": (0, "split", False),
}
PLACES = {"half": "{start}\n", "else": "## Else {key}\n{block}", "twin": "## Else {key}\n## Else {key}\n{block}",
          "split": "## Else {key}\n{start}\n### Within\n{end}\n"}
REVIEWS = {"absent": None, "same": False, "edited": True, "unknown": None}      # "Tomo Review": whether it was edited
OWN_ITEMS = ({}, {"done": "new in a group"}, {"s9": "new in an analysis row"})  # what goes there without an answer
ENDS = {"delivered", "nothing-to-deliver"}
STOPS = {"section-missing", "section-ambiguous", "section-broken", "section-moved", "block-edited"}
REACHED = {"absent": STOPS | ENDS, "same": STOPS | ENDS | {"block-in-review-section"},
           **dict.fromkeys(("edited", "unknown"), STOPS | ENDS | {"block-in-review-section", "items-without-place"})}


def note(states: dict, review: str) -> str:
    top = sections = inside = ""
    for key, state in states.items():
        times, where, _ = STATES[state]
        start, end = rsp.start_marker(key, PERIOD), rsp.end_marker(key, PERIOD)
        block = f"{start}\n- old {key}\n{end}\n"
        for n in range(times):
            sections += f"## {KEYS[key]}\n{block if where == 'home' and n == 0 else ''}own words\n"
        sections += PLACES.get(where, "").format(key=key, start=start, end=end, block=block)
        top += block if where == "top" else ""
        inside += block if where == "review" else ""
    tomo = "" if review == "absent" else f"## {HEADING}\n{MARKER}\n- old\n{inside}"
    return f"{top}# {PERIOD}\n{sections}{tomo}## {OWN}\nown words\n"


def follow(states: dict, review: str, own: dict) -> tuple:
    """``([(what is wrong, the answers up to there), ...], names of the questions and ends reached)``."""
    text, items = note(states, review), {key: f"new {key}" for key in KEYS} | own
    approved = {"approved": True, "period": PERIOD, "language": "en", "warnings": [],
                "groups": {key: [{"text": item}] for key, item in items.items()}}
    keys = {rsp.start_marker(key, PERIOD): key for key in KEYS} | {MARKER: rsp.REVIEW_KEY}
    edited = {marker: STATES[states[key]][2] if key in states else REVIEWS[review] for marker, key in keys.items()}
    wrong, reached, done = [], set(), []

    def visit(flags: dict, before: tuple) -> None:
        plan = ra.build_review_plan(approved, SETUP, ra.Target(TARGET, text), choices=flags,
                                    edited=lambda marker, _: edited[marker], run_id="r", generated=GENERATED)
        problems, notices = rdl.classify(plan, choices=flags)
        sections = rdl.section_report(plan, {}, flags, lines=False)["sections"]
        reached.update(problems or ["delivered"])
        path, asked = (*before, flags), {s["key"]: s["choices"] for s in sections if "stop" in s}
        if rdl.CHOICE_INVALID in problems:
            wrong.append(("refused", path))
        elif asked:
            rest = {key: choice for key, choice in flags.items() if key not in asked}
            answers = [{**rest, **dict(zip(asked, answer))} for answer in itertools.product(*asked.values())]
            if answers in ([], [flags]):
                wrong.append(("no way out", path))
            for answer in answers:
                if answer in before:
                    wrong.append(("loop", (*path, answer)))
                elif answer != flags and answer not in done:        # the same answer gets the same question
                    visit(answer, path)
        else:
            wrong.extend((name, path) for name in wrong_end(plan, notices, sections, flags))
        done.append(flags)

    def wrong_end(plan, notices, sections, flags):
        landed = "\n".join(action["content"] for action in plan.actions)
        left_out = {s["key"] for s in sections if s["mode"] in (rsp.SKIP, rsp.KEEP)}
        if rsp.REVIEW_KEY in left_out and rsp.REVIEW_SECTION_KEPT in notices:
            left_out |= {key for key, item in own.items() if item in plan.section_md}     # the preview names these too
        if any((item in landed) == (key in left_out) for key, item in items.items()):
            yield "unsaid"
        replaced = [action.get("start_marker") or action["content"].split("\n")[0] for action in plan.actions
                    if action["action"].startswith("replace")]
        if any(edited[marker] is not False and flags.get(keys[marker]) != rsp.REPLACE for marker in replaced):
            yield "overwritten"

    visit({}, ())
    return wrong, reached


@pytest.mark.parametrize("review", REVIEWS)
def test_every_offered_answer_leads_on(review: str):
    found, reached = [], set()
    for pair in itertools.product(STATES, repeat=2):
        if review == "absent" and any(STATES[state][1] == "review" for state in pair):
            continue
        for own in OWN_ITEMS:
            wrong, names = follow(dict(zip(KEYS, pair)), review, own)
            found += [(pair, sorted(own), *w) for w in wrong]
            reached |= names
    assert not found, f"{len(found)}, the first: {found[0]}"
    assert reached == REACHED[review], "a state that no longer reaches its stop proves nothing"
