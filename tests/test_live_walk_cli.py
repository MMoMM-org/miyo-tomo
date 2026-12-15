"""test_live_walk_cli.py — the entry-point contract of `live_walk.py` (spec 049 ADR-1).

One JSON object on stdout, exit 0 for a result and exit 2 for wrong arguments or
a refusal, stderr kept apart; nine subcommands, each registered by its module.
"""
from __future__ import annotations

import importlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
LIB = REPO / "scripts" / "lib"
CLI = LIB / "live_walk.py"
sys.path.insert(0, str(LIB))

import live_walk  # noqa: E402

SUBCOMMANDS = ("snapshot", "prepare-vault", "install", "probe", "vault-action",
               "grade", "validate-set", "scan-secrets", "hash-state")


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(CLI), *args], capture_output=True, text=True, timeout=60)


def test_help_lists_all_nine_subcommands():
    proc = run("--help")
    assert proc.returncode == 0
    for name in SUBCOMMANDS:
        assert name in proc.stdout, name


def test_every_subcommand_is_registered_exactly_once():
    parser = live_walk.build_parser()
    action = next(a for a in parser._actions if a.dest == "command")
    assert sorted(action.choices) == sorted(SUBCOMMANDS)


@pytest.mark.parametrize("module", live_walk.MODULES)
def test_every_module_exposes_register(module):
    assert callable(importlib.import_module(module).register)


@pytest.mark.parametrize("argv", [[], ["no-such-command"], ["snapshot"], ["snapshot", "--source", "x"]])
def test_wrong_arguments_answer_one_json_refusal_with_exit_2(argv):
    proc = run(*argv)
    assert proc.returncode == 2
    lines = proc.stdout.splitlines()
    assert len(lines) == 1, proc.stdout
    out = json.loads(lines[0])
    assert out["ok"] is False and out["error"]
    assert "{" not in proc.stderr
