#!/usr/bin/env python3
# version: 0.2.0
"""live_walk_common.py — the output contract and the path guards every live_walk subcommand shares (spec 049).

Why this file exists: `live_walk.py` is the one entry point (ADR-1), and each
subcommand lives in its own module. Every one of them must answer the same way
(one JSON object on stdout, exit 0 or 2) and refuse the same unsafe paths, so
the contract and the guards sit here once instead of in each module.

- `Refusal(message)`: raise it from a subcommand for wrong input or a guard that
  refused. The entry point prints `{"ok": false, "error": message}` and exits 2.
- `emit(obj, code)`: print exactly one JSON object on stdout and exit with `code`.
- `real(path)`: the absolute path with every existing symbolic link resolved
  (`os.path.realpath`), so a guard judges where a write really lands.
- `is_under(path, root)`: `path` is `root` or lies below it, both resolved.
- `refuse_inside_repo(path, what)`: refuse a path in this repository.
- `require_under(path, root, what)`: refuse a path that does not lie strictly
  below `root`.
- `refuse_overlap(a, b, what)`: refuse two paths when either holds the other.
- `require_module(module, command)`: import a third-party module only for the
  command that needs it; a missing one refuses that command alone.
- `tmp_base()`: the real system temp folder exactly as Node's
  `realTmpBase()` (`scripts/docs-shots/lib/session.mjs`) computes it, so a
  guard here accepts the same run roots as the Node runner. The two must match.
"""
from __future__ import annotations

import importlib
import json
import os
import sys
from pathlib import Path
from typing import NoReturn, Union

PathLike = Union[str, "os.PathLike[str]"]

EXIT_OK = 0
EXIT_REFUSED = 2

REPO_ROOT = Path(os.path.realpath(Path(__file__).resolve().parents[2]))


class Refusal(Exception):
    """Wrong arguments or a guard refused; the entry point exits 2."""


def emit(obj: dict, code: int = EXIT_OK) -> NoReturn:
    sys.stdout.write(json.dumps(obj, ensure_ascii=False, sort_keys=True) + "\n")
    sys.stdout.flush()
    sys.exit(code)


def real(path: PathLike) -> Path:
    return Path(os.path.realpath(os.path.abspath(os.path.expanduser(os.fspath(path)))))


def is_under(path: PathLike, root: PathLike) -> bool:
    p, r = real(path), real(root)
    return p == r or r in p.parents


def refuse_inside_repo(path: PathLike, what: str) -> Path:
    p = real(path)
    if is_under(p, REPO_ROOT):
        raise Refusal(f"{what} {p} lies inside the repository {REPO_ROOT}")
    return p


def require_under(path: PathLike, root: PathLike, what: str) -> Path:
    p, r = real(path), real(root)
    if r not in p.parents:
        raise Refusal(f"{what} {p} does not lie below {r}")
    return p


def refuse_overlap(a: PathLike, b: PathLike, what: str) -> None:
    if is_under(a, b) or is_under(b, a):
        raise Refusal(f"{what}: {real(a)} and {real(b)} overlap")


def tmp_base() -> Path:
    """`realpathSync(os.tmpdir())` of Node on POSIX: the first non-empty of TMPDIR, TMP, TEMP, else /tmp.

    Must match `realTmpBase` in scripts/docs-shots/lib/session.mjs. Python's
    `tempfile.gettempdir()` differs (TEMP before TMP, falls back to the current
    folder when a candidate is missing or not writable), so it is not used.
    """
    base = next((os.environ[name] for name in ("TMPDIR", "TMP", "TEMP") if os.environ.get(name)), "/tmp")
    if len(base) > 1 and base.endswith("/"):
        base = base[:-1]
    return real(base)


def require_module(module: str, command: str):
    """``module``, imported only by the command that needs it, so a missing third-party package (PyYAML
    behind `grader_eval`, jsonschema) refuses that one command and leaves every other subcommand working."""
    try:
        return importlib.import_module(module)
    except ImportError as err:
        raise Refusal(f"{command} needs the Python module {err.name or module}, which is not installed") from err
