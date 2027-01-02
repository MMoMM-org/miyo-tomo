#!/usr/bin/env python3
# version: 0.3.1
"""tests/test_cli_parser.py — a bad call of a script of /amend, /connect, /note or /review repeats nothing that was typed.

A note name or a heading without quotes reaches argparse as words it does not know. Its own errors print them, and stderr
carries the class of a problem only (spec 051 CON-5, spec 044 CON-3). Every kind of message argparse has is provoked here
with a marker in the call; what comes from the script itself (the flag, what it expects) is still said.

Which scripts these are is read from the commands, their skills and agents and from the folder, so a new one is tested too.
"""
from __future__ import annotations

import argparse
import importlib.util
import re
import sys
from pathlib import Path

import pytest

TOMO = Path(__file__).resolve().parent.parent / "tomo"
SCRIPTS_DIR = TOMO / "scripts"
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
    ("note-process", ("read", "--template", "My", M), "unrecognized arguments"),
    ("note-session", ("match", "--globs", "My", M), "unrecognized arguments"),
    ("review-session", ("match", "--kind", "week", "--format", "x", "--template", "My", M), "unrecognized arguments"),
    ("review-session", ("match", "--kind", "week", "--format", "x", "--template", f"../{M}"), "argument --template: expected "),
    ("review-session", ("match", "--kind", "week", "--format", "x", "--first-day", "monday"),
     "--first-day and --min-days are given together or not at all"),
    ("review-doc", ("parse", "--stem", "2026-W13_review", "--doc-path", "My", M), "unrecognized arguments"),
    ("review-doc", ("parse", "--stem", f"../{M}"), "argument --stem: expected a plain stem"),
    ("review-read", ("--period", "2026-W13", "--kind", M), "argument --kind: invalid choice"),
    ("review-read", ("--period", "2026-W13", "--kind", "week", "--stem", f"../{M}"),
     "argument --stem: expected a plain folder name, not empty, . or .., without / or \\"),
    ("review-digest", ("plan", "--stem", f"../{M}"), "argument --stem: expected the name of a plain folder"),
    ("template-outline", ("--template", "X/My", M, "t.md"), "unrecognized arguments"),
    ("template-outline", ("--template", M), "--template must be a vault path ending in .md"),
    ("template-outline", ("--template", "X/t.md", "--stage", M), "--stage: malformed stem (want YYYY-MM-DD_HHMMSS)"),
    ("template-outline", ("--out", M), "one of the arguments --template --local is required"),
    ("template-outline", ("--template", f"{M}.md", "--local", M), "argument --local: not allowed with argument --template"),
    ("review-doc", ("replace", "--stem", "2026-W13_review", "--doc-path", M, "--confirm", "--abort"),
     "argument --abort: not allowed with argument --confirm"),
]


# What the four commands run besides their own scripts: their calls name files of Tomo only, no text of the user.
OTHERS = {"read-shared-ctx", "vault-config-writer"}


COMMANDS = ("amend", "connect", "note", "review")


def _scripts() -> list:
    """Every script of the four commands: named like one of them, or called from their command, skill or agents."""
    dot = TOMO / "dot_claude"
    prose = [*(dot / "commands" / f"{name}.md" for name in COMMANDS), *(dot / "agents").glob("review-*.md"),
             *(path for name in ("note-amend", "note-connect", "note-from-template", "periodic-review") for path in (dot / "skills" / name).rglob("*.md"))]
    called = {name for path in prose for name in re.findall(r"scripts/([\w-]+)\.py", path.read_text(encoding="utf-8"))}
    return sorted((called | {path.stem for kind in COMMANDS for path in SCRIPTS_DIR.glob(f"{kind}-*.py")}) - OTHERS)


def _main(name: str):
    path = SCRIPTS_DIR / (f"{name}.py" if "-" in name else f"{name}-instructions.py")
    spec = importlib.util.spec_from_file_location(path.stem.replace("-", "_"), path)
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


def test_the_scripts_of_the_commands_are_found():
    assert set(_scripts()) >= {"amend-instructions", "connect-instructions", "note-instructions", "note-process", "note-session", "review-digest", "review-doc",
                               "review-instructions", "review-read", "review-session", "template-outline"}


@pytest.mark.parametrize("name", _scripts())
def test_no_parser_of_a_script_repeats_what_was_typed(name, tmp_path, monkeypatch, capsys):
    """Its parser and those of its subcommands, as the script builds them, get a message with the marker."""
    monkeypatch.chdir(tmp_path)
    built = []

    def caught(parser, *_args, **_kwargs):
        built.append(parser)
        raise SystemExit(99)

    with monkeypatch.context() as patch, pytest.raises(SystemExit) as stop:
        patch.setattr(argparse.ArgumentParser, "parse_args", caught)
        _main(name)([])
    assert stop.value.code == 99, "the script parses its arguments with argparse"
    for parser in built:
        built += [sub for action in parser._actions if isinstance(action, argparse._SubParsersAction) for sub in action.choices.values()]
    for parser in built:
        with pytest.raises(SystemExit):
            parser.error(f"unrecognized arguments: {M}")
        err = capsys.readouterr().err
        assert M not in err and err.endswith("error: unrecognized arguments\n"), parser.prog


@pytest.mark.parametrize("argv, said", [
    ((), "one of the arguments -t/--template --local NAME is required"),
    (("--temp", M, "--loc", M), "argument --local: not allowed with argument -t/--template"),
    ((f"-t{M}", f"--local={M}"), "argument --local: not allowed with argument -t/--template"),
    (("--local", M, M), "argument NAME: not allowed with argument --local"),
])
def test_an_either_or_names_the_flags_as_the_script_spells_them(argv, said, capsys):
    """An alias, a short form and a positional: the names come from the script, whatever the call looked like."""
    from lib.cli_parser import Parser

    parser = Parser(prog="x")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("-t", "--template")
    group.add_argument("--local")
    group.add_argument("name", nargs="?", metavar="NAME")
    with pytest.raises(SystemExit):
        parser.parse_args(argv)
    err = capsys.readouterr().err
    assert M not in err and err.splitlines()[-1] == f"x: error: {said}"


def test_a_value_of_a_wrong_type_names_the_type(capsys):
    from lib.cli_parser import Parser

    def week_2(text):
        raise ValueError(text)

    parser = Parser(prog="x")
    parser.add_argument("--week", type=week_2)
    with pytest.raises(SystemExit):
        parser.parse_args(["--week", M])
    assert capsys.readouterr().err.splitlines()[-1] == "x: error: argument --week: invalid week_2 value"


def test_there_is_one_parser():
    from lib import cli_parser, stage_cli

    assert stage_cli.Parser is cli_parser.Parser


@pytest.mark.parametrize("message", [
    f"{M}: no such thing", "my secret heading: no such thing", "argument --anchor: my secret heading 'x'", "argument --anchor: my secret",
    "can't open 'my secret': no such file", "unrecognized heading my secret: x", "invalid secret value of mine: x",
])
def test_a_message_of_an_unknown_form_is_not_printed(capsys, message):
    from lib.cli_parser import Parser

    with pytest.raises(SystemExit) as stop:
        Parser(prog="x").error(message)
    assert stop.value.code == 2
    assert capsys.readouterr().err.splitlines()[-1] == "x: error: bad arguments"
