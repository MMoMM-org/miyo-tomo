#!/usr/bin/env python3
# version: 0.4.0
"""live_walk.py — the one Python entry point of the automated live walks (spec 049, ADR-1).

Why this file exists: the Node runner (`scripts/live-walk/walk.mjs`) needs Kado,
the vault copies, the installer and the checks, which Tomo already speaks in
Python. It calls this one command for all of them, so every Python step has the
same shape: one JSON object on stdout, exit 0 or 2.

Usage:
  ./venv/bin/python scripts/lib/live_walk.py <subcommand> [args]
  ./venv/bin/python scripts/lib/live_walk.py <subcommand> --help

Output contract (every subcommand):
  - Exactly one JSON object on stdout. stderr is never part of it.
  - Exit 0: a usable result, including a verdict of `{"ok": false, ...}`.
  - Exit 2: wrong arguments, a guard refused, a file-system error, or an
    unexpected error; stdout is `{"ok": false, "error": "<reason>"}`. An
    unexpected error's reason starts with `internal error:` and its traceback
    goes to stderr. A subcommand module that fails to import or register
    fails every subcommand the same way, with the module named in the reason.

Subcommands (module that owns each):
  snapshot       live_walk_snapshot  --source <vault> --dest <golden>
                 Copy the test vault into a slim, secret-free golden folder.
  prepare-vault  live_walk_vault     --golden --dest --port --seeds <json>
  install        live_walk_install   --root --name --vault --port --key-file ...
  probe          live_walk_kado      --port --key-file --owner-ports 23026,23027
  vault-action   live_walk_kado      --port --key-file --action <json>
  user-edit      live_walk_user      --vault --action <json>
  grade          live_walk_checks    --turns <dir> --graders <dir>
  validate-set   live_walk_checks    --vault (--period | --kind amend|inbox --changed-files)
  scan-secrets   live_walk_checks    --dir --key-file --token-env NAME
  hash-state     live_walk_checks    --paths ...

Module contract: each module in `MODULES` (all in this folder) exposes
`register(subparsers)`. It adds its subcommands with
`subparsers.add_parser(name, help=..., description=...)` and gives each parser
`set_defaults(func=<callable>)`. The callable takes the parsed `argparse`
namespace and returns the result dict (printed with exit 0), or raises
`live_walk_common.Refusal(message)` (printed as `{"ok": false, "error": ...}`
with exit 2). Shared output and path guards: `live_walk_common`.
"""
from __future__ import annotations

import argparse
import importlib
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from live_walk_common import EXIT_OK, EXIT_REFUSED, Refusal, emit  # noqa: E402

MODULES = (
    "live_walk_snapshot",
    "live_walk_vault",
    "live_walk_install",
    "live_walk_kado",
    "live_walk_user",
    "live_walk_checks",
)


class JsonArgumentParser(argparse.ArgumentParser):
    """An argument error is answered with the JSON refusal on stdout, not argparse's text."""

    def error(self, message: str) -> None:  # type: ignore[override]
        emit({"ok": False, "error": f"{self.prog}: {message}"}, EXIT_REFUSED)


class ModuleLoadError(Exception):
    """A subcommand module failed to import or register; carries the module name."""


def build_parser() -> argparse.ArgumentParser:
    doc = __doc__ or ""
    parser = JsonArgumentParser(prog="live_walk.py", description=doc.split("\n\n", 1)[0],
                                epilog=doc.split("\n\n", 1)[-1],
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    subparsers = parser.add_subparsers(dest="command", metavar="<subcommand>",
                                       parser_class=JsonArgumentParser)
    subparsers.required = True
    for name in MODULES:
        try:
            importlib.import_module(name).register(subparsers)
        except Exception as error:
            raise ModuleLoadError(f"subcommand module {name} failed to load: {type(error).__name__}: {error}") \
                from error
    return parser


def main(argv=None) -> None:
    try:
        parser = build_parser()
    except ModuleLoadError as error:  # every subcommand needs every module registered, so none can run
        traceback.print_exc(file=sys.stderr)
        emit({"ok": False, "error": str(error)}, EXIT_REFUSED)
    args = parser.parse_args(argv)
    try:
        result = args.func(args)
    except Refusal as refusal:
        emit({"ok": False, "error": str(refusal)}, EXIT_REFUSED)
    except OSError as error:
        emit({"ok": False, "error": f"{type(error).__name__}: {error}"}, EXIT_REFUSED)
    except Exception as error:  # the runner reads stdout as JSON, so even a bug must answer in JSON
        traceback.print_exc(file=sys.stderr)
        emit({"ok": False, "error": f"internal error: {type(error).__name__}: {error}"}, EXIT_REFUSED)
    emit(result, EXIT_OK)


if __name__ == "__main__":
    main()
