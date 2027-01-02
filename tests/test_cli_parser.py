#!/usr/bin/env python3
# version: 0.1.0
"""tests/test_cli_parser.py — a bad call of /amend, /note or /review repeats nothing that was typed.

A note name or a heading without quotes reaches argparse as words it does not know. Its own errors print them, and stderr
carries the class of a problem only (spec 051 CON-5, spec 044 CON-3). Every kind of message argparse has is provoked here
with a marker in the call; what comes from the script itself (the flag, what it expects) is still said.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "tomo" / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

M = "zzpriv-typed"
STEM = "2026-12-22_080000"
NEW = ("new", "--target", "Atlas/A.md", "--anchor", "Kritik", "--kind")

# (script, call, what stderr still says of it)
BAD_CALLS = [
    ("amend", (M,), "argument command: invalid choice"),
    ("amend", ("new", "--target", "Atlas/My", M, "Note.md", "--anchor", "Kritik", "--kind", "insert"), "unrecognized arguments"),
    ("amend", (*NEW, M), "argument --kind: invalid choice"),
    ("amend", ("deliver", "--stem", STEM, f"--restem={M}"), "argument --restem: ignored explicit argument"),
    ("amend", ("new", "--target", M), "the following arguments are required: --anchor, --kind"),
    ("amend", ("drop", "--stem"), "argument --stem: expected one argument"),
    ("note", (M,), "argument command: invalid choice"),
    ("note", ("new", "--template", "X/My", M, "t.md"), "unrecognized arguments"),
    ("note", ("stage", "--stem", STEM, "--title", "My", M), "unrecognized arguments"),
    ("note", ("stage", "--stem", STEM, "--keep-source", M), "argument --keep-source: invalid choice"),
    ("note", ("stage", "--title", M), "the following arguments are required: --stem"),
    ("review", (M,), "argument command: invalid choice"),
    ("review", (f"--t={M}", "status", "--stem", "2026-W13_review"), "ambiguous option"),
    ("review", ("--today", M, "status", "--stem", "2026-W13_review"), "argument --today: invalid fromisoformat value"),
    ("review", ("preview", "--stem", "2026-W13_review", "--place-anchor", "My", M), "unrecognized arguments"),
    ("review", ("preview", "--stem", f"../{M}"), "argument --stem: expected a plain stem like 2026-W13_review"),
    ("review", ("preview", "--stem", "2026-W13_review", "--section-choice", M),
     "argument --section-choice: expected <key>=skip|review|keep|replace"),
    ("review", ("preview", "--stem", "2026-W13_review", "--confirm-moved", M),
     "argument --confirm-moved: expected a section key, each key at most once"),
]


def _main(name: str):
    spec = importlib.util.spec_from_file_location(f"{name}_instructions", SCRIPTS_DIR / f"{name}-instructions.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.main


@pytest.mark.parametrize("script, argv, said", BAD_CALLS, ids=[f"{s}-{i}" for i, (s, _, _) in enumerate(BAD_CALLS)])
def test_a_bad_call_names_the_problem_and_repeats_no_word(script, argv, said, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit) as stop:
        _main(script)(list(argv))
    out, err = capsys.readouterr()
    assert stop.value.code == 2 and out == ""
    assert M not in err
    assert f": error: {said}" in err.splitlines()[-1]
    assert list(tmp_path.iterdir()) == []


def test_a_message_of_an_unknown_form_is_not_printed(capsys):
    from lib.cli_parser import Parser

    with pytest.raises(SystemExit) as stop:
        Parser(prog="x").error(f"{M}: no such thing")
    assert stop.value.code == 2
    assert capsys.readouterr().err.splitlines()[-1] == "x: error: bad arguments"
