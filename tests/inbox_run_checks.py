#!/usr/bin/env python3
# version: 0.2.0
"""inbox_run_checks.py — how the `test_052_end_to_end*` files drive a run of `inbox_run_kit`, and what must hold after each (052 T5.1).

The user edits at one of three moments: `during` the analysis (the texts are recorded, the document is not written), `between` the
passes, `after` the set was built. In each step Kado can refuse calls. A test names what the set lacks compared with a run without
an edit (`WHOLE`), what Tomo tells the user, and what Hashi does not apply; everything else must be applied. `settled` applies the
set and checks for all of them:

- no line the user has written is gone, except a value the suggestions document showed and the user approved to replace;
- a source is deleted only when it is as the analysts read it, or a filed note holds all of its text;
- followed by hand, the readable file leaves the same notes (`by_hand_kit`);
- no note text and no value in what the scripts print, in both files step 4 passes on, in `state/` and in Hashi's log.

Not named `test_*`: pytest does not collect it.
"""
from __future__ import annotations

import re

import hashi_stand_in as hashi
from by_hand_kit import User
from inbox_run_kit import (
    CAPTURE, DAYLOG, DOC, DREAM, HELD, MEMO, NAP, OLD, OTHER, REST, SLEEP, WANTED, InboxRun)
from note_fake_vault import split_frontmatter
from producer_sweep_kit import INBOX
from test_052_sets_by_hand import as_compared

SOURCES = (SLEEP, NAP, DREAM, REST, DAYLOG, CAPTURE, OLD)
WHOLE = {"file Bad night", "file Naps", "file Stairs", "file Resting", "file bed.png", "enter Bad night", "enter Naps", "enter Stairs",
         "enter Resting", "set Sleep", "set Calm", "set Walk", "log the entry", "log Bad night", "insert into Log", "delete Sleep",
         "delete Nap", "delete Nap.m4a", "delete Dream", "delete Rest", "delete Day", "delete Capture", "delete Old"}
MOMENTS = ("during", "between", "after")
BODY, LINE, NEEDS, FAILED = "expected_body_sha256", "expected_value", "skipped-dependency", "failed"
IS = f"Sleep:: {HELD}"                                              # as the daily note has it


def drive(run: InboxRun, edits: dict, moment: str, *, ticks: tuple = (), refused: dict | None = None, in_hashi: bool = False,
          **approval) -> InboxRun:
    """The run up to the set that stands in the inbox, with the user's edits at their moment. ``ticks``: boxes the user ticks beside
    those of `InboxRun.approve`, or the user decides ``in_hashi``. ``refused``: per step the calls Kado does not allow, each with the
    endings of its paths."""
    def user(now: str) -> None:
        for path, change in edits.items() if now == moment else ():
            run.edit(path, change)

    def step(name: str) -> None:
        run.vault.step, run.vault.refuses = name, (refused or {}).get(name, {})
        getattr(run, name)()

    run.recorded = run.files
    step("triage")
    step("setup")
    user("during")
    step("suggest")
    run.approve_in_hashi() if in_hashi else run.approve(**approval)
    run.tick(*ticks) if ticks else None
    user("between")
    try:
        step("synthesize")
    finally:                                                        # a run that ends early can have delivered a part
        run.built, run.vault.refuses = run.files, {}
    user("after")
    return run


def sources(run: InboxRun) -> set[str]:
    """The notes that lay in the inbox when the run began."""
    return {path for path in run.recorded if path.startswith(INBOX) and path.endswith(".md")}


def settled(run: InboxRun, *, relink: bool = False, by_hand: bool = True) -> dict[str, str]:
    """Hashi applies the set. Returns what it did not simply apply, after the checks that hold for every scenario. ``by_hand``: the
    readable file says everything, so that who follows it has the same notes in the end."""
    before, actions, md, relay = run.files, run.doc["actions"], run.readable, run.relay
    left = run.apply(relink=relink)
    _nothing_is_lost(run, before, relink)
    if md:                                                          # Kado can refuse the readable file alone
        if by_hand and not relink:
            _by_hand(run, before, actions, md)
        assert {line for line in md.split("\n") if "**Not deleted:**" in line} == {line for line in relay if "**Not deleted:**" in line}
    assert [source["path"] for source in run.doc["tomo"]["sources"]] == [DOC], "Hashi's clean-up takes every note that is named here"
    _nothing_is_told(run)
    return left


def _nothing_is_lost(run: InboxRun, before: dict, relink: bool) -> None:
    filed = ["\n".join(hashi.body(text)) for path, text in run.files.items() if path not in before]
    for path in (p for p in sources(run) if p in before and p not in run.files):
        text = "\n".join(hashi.body(before[path]))
        assert text == "\n".join(hashi.body(run.recorded[path])) or any(f"\n{text}\n" in f"\n{note}\n" for note in filed), path
        assert isinstance(split_frontmatter(before[path])[0], dict), f"{path}: text in the place of the properties is deleted"
    moved = {a["source"] for a in run.doc["actions"] if "destination" in a and a.get("applied")}
    shown = {f"{field}:: {value}" for field, value in re.findall(r"^- \*\*(\w+)\*\* → .* \(currently `(.*)`\)$", run.shown, re.M)}
    for path in (p for p in before.keys() - moved - {*sources(run), MEMO} if p != run.set_path and not (relink and _of_tomo(p))):
        gone = set(before[path].split("\n")) - set(run.files[path].split("\n"))
        assert all(line.removeprefix("> ") in shown or line == "- [ ] Walk" or line.rstrip().endswith("::") for line in gone), (path, gone)


def _of_tomo(path: str) -> bool:
    """A template, or a document of Tomo's that is no note of the user."""
    return path.startswith("T/") or re.search(r"_(suggestions|instructions)\.\w+$", path) is not None


def _by_hand(run: InboxRun, before: dict, actions: list[dict], md: str) -> None:
    """The user knows a source as Tomo read it: in Pass 1, or in Pass 2 when the new note holds that text. Blanks and line ends
    are nothing the user wrote. The lines that only tell something ask for nothing."""
    expected = {a["source_path"]: a[BODY] for a in actions if BODY in a}
    read = {path: next((texts[path] for texts in (before, run.recorded, run.built)
                        if path in texts and hashi.seen(texts[path], {"action": "delete_source", "source_path": path})[2] == wanted), None)
            for path, wanted in expected.items()}
    assert None not in read.values(), "a deletion rests on a text that Tomo never read"
    user = User(before, {**before, **read}).follow(re.sub(r"^- (?:⚠️|\*\*Embed written with path:\*\*) .*\n", "", md, flags=re.M))
    by_hand, by_hashi = ({path: text for path, text in files.items() if not _of_tomo(path)} for files in (user.files(), run.files))
    # `as_compared` parses the properties; a note that has text in their place is compared as it is.
    odd = {path for path in sources(run) if path in before and not isinstance(split_frontmatter(before[path])[0], dict)}
    assert {path: by_hand.pop(path, None) for path in odd} == {path: by_hashi.pop(path, None) for path in odd}
    assert as_compared(actions, by_hand) == as_compared(actions, by_hashi)
    assert sorted(user.ticked) == sorted(i for i, kind in run.done.outcomes.items() if kind in (hashi.APPLIED, hashi.DONE))


# The numbers stand for the values of a field of its own, which take another way through the scripts than a text does.
OF_THE_VAULT = re.compile(rf"(?i)private|mine|:: |\b({HELD}|{WANTED}|{OTHER})\b")


def nothing_is_printed(run: InboxRun) -> None:
    """No note text and no value in what the scripts have printed so far, and in both files step 4 passes on. For a run that ends
    early; `settled` asks it of the others."""
    for where, text in {"printed": run.printed, "relay": "".join(run.relay), "attachments": "".join(run.attachment_relay)}.items():
        assert not OF_THE_VAULT.search(text), where


def _nothing_is_told(run: InboxRun) -> None:
    nothing_is_printed(run)
    state = "".join(path.read_text(encoding="utf-8") for path in (run.root / "state").glob("*"))
    assert "body_sha256" in state
    for where, text in {"state": state, "log": "".join(run.done.log), "report": str(run.doc["tomo"])}.items():
        assert not OF_THE_VAULT.search(text), where


def swap(old: str, new: str):
    def change(text: str) -> str:
        assert text.count(old) == 1, old
        return text.replace(old, new)
    return change
