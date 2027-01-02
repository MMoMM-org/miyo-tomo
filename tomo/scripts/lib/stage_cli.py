# stage_cli.py — what the scripts that keep a run in a stage share on the command line.
# version: 0.2.0
"""Arguments, answers and exit codes of ``amend-instructions.py`` and ``connect-instructions.py`` (spec 053 T3.2).

    parser = Parser(description=...)                 # an ArgumentParser whose errors repeat nothing that was typed
    emit(answer)                                     # the one JSON object on stdout
    path = note_arg(value)                           # --target as a vault path; UsageError when it is none
    folder = stage_arg(stage_dir, stem)              # the folder of --stem, also when there is none
    stage, meta = existing(stage_dir, read_meta, stem)
    refuse_frozen(meta, "stage")                     # UsageError when a file of the set may be in the inbox
    code = exit_code(script, call)                   # runs ``call`` and turns its errors into 1 or 2

``stage_dir`` and ``read_meta`` are those of ``lib/amend_meta`` or ``lib/connect_meta``. The base is the current folder.

``exit_code``: 1 for a KadoError, 2 for a UsageError, a configuration, a stage or local files that cannot be used. stderr gets
the script and the class of the problem, never the text of an error, except that of a UsageError.

Design notes: docs/tomo/scripts/lib/stage_cli.md
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Callable, Tuple

from lib.amend_meta import MetaError
from lib.kado_client import KadoError
from lib.note_io import ConfigError
from lib.note_paths import vault_note


class UsageError(Exception):
    """Bad invocation, config or local I/O; exit 2. Its text is printed, so it names the class only."""


# What argparse says before it repeats what was typed, and the messages that repeat nothing.
_PROBLEM_RE = re.compile(r"(?:the following arguments are required: |argument \S+: expected ).*"
                         r"|(?:argument [^\s:]+: )?[a-z ]+(?=[:' ])")


class Parser(argparse.ArgumentParser):
    """Names the class of a bad call. A name or a heading without quotes would else go to stderr."""

    def error(self, message: str):
        problem = _PROBLEM_RE.match(message)
        self.print_usage(sys.stderr)
        self.exit(2, f"{self.prog}: error: {problem[0].strip() if problem else 'bad arguments'}\n")


def emit(answer: dict) -> None:
    print(json.dumps(answer, ensure_ascii=False))


def note_arg(value: str, flag: str = "--target") -> str:
    path = vault_note(value)
    if path is None:
        raise UsageError(f"{flag} must be a relative vault path ending in .md")
    return path


def stage_arg(stage_dir: Callable[[Path, str], Path], stem: str) -> Path:
    try:
        return stage_dir(Path.cwd(), stem)
    except ValueError as exc:
        raise UsageError("malformed stem") from exc


def existing(stage_dir: Callable[[Path, str], Path], read_meta: Callable[[Path], Any], stem: str) -> Tuple[Path, Any]:
    stage = stage_arg(stage_dir, stem)
    if not stage.is_dir():
        raise UsageError("no draft with this stem")
    return stage, read_meta(stage)


def refuse_frozen(meta: Any, what: str) -> None:
    if meta.frozen():
        raise UsageError(f"{what} refused: the draft is frozen (deliver or drop it)")


def exit_code(script: str, call: Callable[[], int]) -> int:
    """What ``call`` returns, or the code of its error."""
    try:
        return call()
    except KadoError as exc:
        code, problem = 1, f"Kado failed ({type(exc).__name__})"
    except UsageError as exc:
        code, problem = 2, str(exc)
    except ConfigError as exc:
        code, problem = 2, f"config unusable ({exc.cause})"
    except (MetaError, ValueError) as exc:
        code, problem = 2, f"stage unusable ({type(exc).__name__})"
    except OSError as exc:
        code, problem = 2, f"local I/O failed ({type(exc).__name__})"
    print(f"{script}: {problem}", file=sys.stderr)
    return code
