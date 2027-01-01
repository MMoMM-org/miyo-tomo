#!/usr/bin/env python3
# version: 0.1.0
"""test_052_end_to_end_refused.py — a whole `/inbox` in which Kado refuses a call, for every call a run makes (052 T5.1).

SDD "Error Handling" and "Privacy". What Kado says about an error can name anything of the vault, so no script passes its words on:
not to the terminal, where the model reads along, and not into a file. And whatever is missing then, applying what was delivered
costs no text.

The run is that of `test_052_end_to_end.py`; `inbox_run_checks` says what must hold after every run. All data is invented; every
file goes to tmp_path.
"""
from __future__ import annotations

import re

import pytest

from inbox_run_checks import SOURCES, WHOLE, drive, nothing_is_printed, settled, sources
from inbox_run_kit import ASSETS, DAILY, DOC, LOG, MOC, NOTES, WIRE, InboxRun, Stopped
from inbox_run_vault import KADO_SAYS
from producer_sweep_kit import INBOX, MOCS, Bench
from test_052_end_to_end_bindings import NEW, two_notes_each


@pytest.fixture
def start(tmp_path, monkeypatch, capsys):
    bench = Bench(tmp_path, monkeypatch, capsys)
    return lambda **kw: InboxRun(bench, **kw)


TEMPLATES, RENDERED = ("T/whole.md", "T/gist.md"), ("_bad-night.md", "_naps.md", "_stairs.md", "_resting.md")
EVERY = ""                                                           # a call is refused for each path with one of the endings
FILED, ENTERED = ({f"{verb} {title}" for title in ("Bad night", "Naps", "Stairs", "Resting")} for verb in ("file", "enter"))
DELETED = {name for name in WHOLE if name.startswith("delete")}
THEIR_SOURCES = {"delete Sleep", "delete Nap", "delete Nap.m4a", "delete Dream", "delete Rest"}
UNSEEN = {"set Sleep", "set Calm", "delete Day"}                     # the user was not shown what these values would replace

# The steps of the run and the call Kado refuses in them, for which paths; the script at which the run ends then, if it does; and
# what the user does not get: it is not in the set, or Hashi does not do it. None: there is no set.
CALLS = [
    ("triage", "list_dir", INBOX, "inbox_triage", None),
    ("triage", "search_by_frontmatter", EVERY, "inbox_triage", None),
    ("triage", "list_notes", INBOX, None, {"file bed.png"}),
    ("triage", "read_frontmatter", SOURCES, None, {"insert into Log"}),              # `Capture` is analysed like any other note
    ("setup", "list_dir", MOCS.rstrip("/"), None, set()),
    ("setup", "read_note", SOURCES, None, {"delete Dream", "delete Day", "delete Capture", "delete Old"}),         # not filed whole
    ("suggest", "list_dir", (NOTES, ASSETS), None, set()),
    ("suggest", "read_note", (DAILY, LOG), None, UNSEEN),
    ("suggest", "path_exists", SOURCES, None, set()),
    ("suggest", "read_note", DOC, "kado_write_file", None),
    ("suggest", "write_note", DOC, "kado_write_file", None),
    ("suggest", "read_file", WIRE, "kado_write_file", None),
    ("suggest", "write_file", WIRE, "kado_write_file", None),
    ("suggest", "read_frontmatter", SOURCES, None, set()),
    ("suggest", "write_frontmatter", SOURCES, None, set()),
    ("synthesize", "list_dir", INBOX, "inbox_triage", None),
    ("synthesize", "search_by_frontmatter", EVERY, "inbox_triage", None),
    ("synthesize", "list_notes", INBOX, None, set()),
    ("synthesize", "read_frontmatter", SOURCES, None, set()),
    ("synthesize", "read_note", DOC, "inbox_triage", None),
    ("synthesize", "read_file", WIRE, "inbox_triage", None),
    ("synthesize", "note_exists", (*SOURCES, DAILY), None, FILED | ENTERED | THEIR_SOURCES | {"file bed.png"}),
    ("synthesize", "list_dir", (NOTES, ASSETS), None, set()),
    ("synthesize", "_call_tool", ".png", None, set()),               # whether another file has the name of the picture
    ("synthesize", "search_by_name", "Nights", None, ENTERED),
    ("synthesize", "read_note", TEMPLATES, "instructions_diff", None),
    ("synthesize", "read_note", SOURCES, None, DELETED),
    ("synthesize", "read_note", MOC, None, ENTERED),
    ("suggest synthesize", "read_note", DAILY, None, UNSEEN),        # Pass 2 reads it only when the document does not know the value
    ("synthesize", "write_note", RENDERED, "upload_rendered", FILED | ENTERED | THEIR_SOURCES),
    ("synthesize", "write_note", "_instructions.md", "upload_rendered", set()),
    ("synthesize", "write_file", "_instructions.json", "upload_rendered", None),
    ("synthesize", "write_frontmatter", DOC, "state_promoter", set()),               # not caught, see `InboxRun.call`
    # A script that cannot even make its client, because the address or the key is missing by now.
    ("triage", "start", "inbox_triage", "inbox_triage", None),
    ("setup", "start", "shared_ctx_builder", None, {"delete Dream", "delete Day", "delete Capture", "delete Old"}),
    ("suggest", "start", "suggestions_reducer", None, UNSEEN),
    ("suggest", "start", "kado_write_file", "kado_write_file", None),
    ("suggest", "start", "mark_captured", None, set()),
    ("synthesize", "start", "inbox_triage", "inbox_triage", None),
    ("synthesize", "start", "instruction_render", "instruction_render", None),
    ("synthesize", "start", "upload_rendered", "upload_rendered", None),
    ("synthesize", "start", "state_promoter", "state_promoter", set()),
]


# What only other runs ask Kado: one with a new MOC, and one in which the picture meets a file at its place.
CALLS_FOR_A_MOC = [
    ("synthesize", "read_note", "T/moc.md", "instructions_diff", None),
    ("synthesize", "list_dir", MOCS, None, set()),
    ("synthesize", "read_note", "/Walking (MOC).md", None, set()),
]
CALLS_FOR_THE_PICTURE = [("suggest", "read_file", "/bed.png", None, set())]
APPROVED, IN_THE_WAY = (("Proposed MOC: Walking", "Approve"),), {f"{ASSETS}bed.png": "mine"}


def passed_on(run: InboxRun) -> list[str]:
    """What is printed or kept of Kado's words."""
    kept = [path.read_text(encoding="utf-8") for path in run.root.rglob("*") if path.is_file()]
    return [text for text in (run.printed, *run.files.values(), *kept) if KADO_SAYS in text]


def table(rows: list[tuple]) -> dict:
    return {"argnames": "steps, call, paths, ends, costs", "argvalues": rows, "ids": [
        f"{row[0]}, {row[1]} {'every' if row[2] == EVERY else row[2] if isinstance(row[2], str) else row[2][0]}" for row in rows]}


def check(run: InboxRun, edits: dict, moment: str, whole: set, steps: str, call: str, paths, ends, costs, **approval) -> None:
    ended = None
    try:
        drive(run, edits, moment, refused={step: {call: paths} for step in steps.split()}, **approval)
    except Stopped as stopped:
        ended = stopped.args[0]
    assert run.vault.refused, "no script asks Kado that"
    assert ended == ends and not passed_on(run)
    nothing_is_printed(run)
    if costs is None:
        assert not [path for path in run.files if path.endswith("_instructions.json")] and sources(run) <= set(run.files)
        return
    # The readable file leaves it to the user where to enter a note in a MOC that Tomo could not read.
    assert (whole - set(run.named)) | settled(run, by_hand=paths != MOC).keys() == costs


@pytest.mark.parametrize(**table(CALLS))
def test_no_word_of_kado_is_passed_on_and_no_text_is_lost(start, steps, call, paths, ends, costs):
    check(start(), {}, "after", WHOLE, steps, call, paths, ends, costs)


@pytest.mark.parametrize(**table(CALLS_FOR_A_MOC))
def test_the_same_holds_with_a_new_moc(start, steps, call, paths, ends, costs):
    check(two_notes_each(start), {}, "after", WHOLE | NEW, steps, call, paths, ends, costs, ticks=APPROVED)


@pytest.mark.parametrize(**table(CALLS_FOR_THE_PICTURE))
def test_the_same_holds_where_the_picture_meets_a_file(start, steps, call, paths, ends, costs):
    check(start(), IN_THE_WAY, "during", WHOLE, steps, call, paths, ends, costs)


@pytest.mark.parametrize("call, path", [("read_frontmatter", "_instructions.md"), ("read_note", DOC), ("read_file", WIRE)])
def test_the_same_holds_for_the_next_run_while_the_set_waits(start, call, path):
    """`/inbox --pass2` asks for the set of the approved document and for the document. Only triage runs here, and it writes nothing
    into the vault."""
    run = drive(start(), {}, "after")
    before, run.vault.refuses = run.files, {call: path}
    run.triage("--pass2")
    assert run.vault.refused and not passed_on(run) and run.files == before
    assert settled(run) == {}


def test_every_call_a_run_makes_stands_in_a_table(start):
    """A call that is new in a script needs a row."""
    missing = set()
    for run in (drive(start(), {}, "after"), drive(two_notes_each(start), {}, "after", ticks=APPROVED), drive(start(), IN_THE_WAY, "during")):
        for step, call, path in run.vault.asked:
            # One note of the inbox stands for all, and one that was rendered.
            path = SOURCES[0] if path in sources(run) else re.sub(r"_\d{4}_(?!suggestions|instructions)[\w-]+\.md$", RENDERED[0], path)
            if not any(step in steps.split() and call == name and path.endswith(paths)
                       for steps, name, paths, *_ in (*CALLS, *CALLS_FOR_A_MOC, *CALLS_FOR_THE_PICTURE)):
                missing.add((step, call, path))
    assert not missing
