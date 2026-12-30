"""test_live_walk_cli.py — the entry-point contract of `live_walk.py` (spec 049 ADR-1).

One JSON object on stdout, exit 0 for a result and exit 2 for wrong arguments or
a refusal, stderr kept apart; ten subcommands, each registered by its module.
"""
from __future__ import annotations

import importlib
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
LIB = REPO / "scripts" / "lib"
CLI = LIB / "live_walk.py"
sys.path.insert(0, str(LIB))

import live_walk  # noqa: E402

SUBCOMMANDS = ("snapshot", "prepare-vault", "install", "probe", "vault-action", "user-edit",
               "grade", "validate-set", "scan-secrets", "hash-state")


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(CLI), *args], capture_output=True, text=True, timeout=60)


def test_help_lists_all_ten_subcommands():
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


def _fake_parser(error: BaseException):
    def raise_it(args):
        raise error

    class Parsed:
        func = staticmethod(raise_it)

    class Parser:
        def parse_args(self, argv):
            return Parsed()

    return Parser()


def test_an_os_error_answers_one_json_refusal_with_exit_2(monkeypatch, capsys):
    monkeypatch.setattr(live_walk, "build_parser", lambda: _fake_parser(PermissionError(13, "denied", "/x/note.md")))
    with pytest.raises(SystemExit) as exit_info:
        live_walk.main([])
    assert exit_info.value.code == 2
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 1
    out = json.loads(lines[0])
    assert out["ok"] is False and "/x/note.md" in out["error"]
    assert out["error"].startswith("PermissionError")


def test_an_unexpected_error_answers_json_internal_error_and_traceback_on_stderr(monkeypatch, capsys):
    monkeypatch.setattr(live_walk, "build_parser", lambda: _fake_parser(ValueError("boom")))
    with pytest.raises(SystemExit) as exit_info:
        live_walk.main([])
    assert exit_info.value.code == 2
    captured = capsys.readouterr()
    out = json.loads(captured.out)
    assert out["ok"] is False and out["error"].startswith("internal error") and "boom" in out["error"]
    assert "Traceback" in captured.err and "Traceback" not in captured.out


@pytest.mark.parametrize("blocked, named", [
    ("yaml", "yaml"),                          # a missing dependency of a subcommand module
    ("live_walk_kado", "live_walk_kado"),      # a subcommand module that cannot be imported at all
])
def test_a_module_that_fails_to_load_answers_one_json_refusal(tmp_path, blocked, named):
    """Every module is imported before any subcommand runs, so one broken import fails every subcommand —
    acceptable, as long as the answer is still one JSON object naming the module, exit 2."""
    child = (
        "import runpy, sys\n"
        f"sys.modules[{blocked!r}] = None\n"
        f"sys.argv = [{str(CLI)!r}, 'hash-state', '--paths', {str(tmp_path)!r}]\n"
        f"runpy.run_path({str(CLI)!r}, run_name='__main__')\n"
    )
    proc = subprocess.run([sys.executable, "-c", child], capture_output=True, text=True, timeout=60)
    assert proc.returncode == 2, proc.stderr
    lines = proc.stdout.splitlines()
    assert len(lines) == 1, proc.stdout
    out = json.loads(lines[0])
    assert out["ok"] is False
    assert re.search(r"live_walk_\w+", out["error"]) and named in out["error"], out["error"]
    assert "Traceback" in proc.stderr and "Traceback" not in proc.stdout
