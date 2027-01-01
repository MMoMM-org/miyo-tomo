#!/usr/bin/env python3
# version: 0.2.0
"""live_walk_vault_graders.py — the vault graders of `live_walk.py grade` and the changed list they read (spec 049 T2.5, spec 051 T5.2a).

Why this file exists: the transcript graders share one semantics with the eval
gate (`grader_eval`); the vault graders are the live walks' own, read the run's
vault copy and its changed list, and grew with the amend walks. They sit here so
`live_walk_checks.py` keeps only the subcommands.

Grader files whose frontmatter `type` starts with `vault_` (`vault_graders`):
    type: vault_exists | vault_absent | vault_matches
    path: <vault-relative path, e.g. "100 Inbox/2026-W13_review_instructions.json">
    pattern: <Python `re.search` pattern, no flags>      # vault_matches only
  read from the vault copy as it is when `grade` runs (`grade_vault`):
    vault_exists   passes when the path exists (a symbolic link inside the vault
                   counts as itself; a path whose link leads out of the vault
                   fails every vault grader);
    vault_absent   passes when it does not;
    vault_matches  passes when it is a regular file whose text matches `pattern`.
    type: vault_changed
    pattern: <Python `re.fullmatch` pattern on a vault-relative changed path>
    count: <integer >= 0>
    content: <Python `re.search` pattern>      # optional
  read from the run's changed list (`grade_changed`): passes when exactly
  `count` changed paths match `pattern`, and, with `content`, every matching
  path is a regular file in the vault copy whose text matches `content`.
Refused (Refusal, exit 2 at the entry point): a `type: vault_*` not in the
list, a path that is absolute, has a `..` segment or leaves the vault (a changed
path that `content` would read included), a `vault_matches` without a valid
pattern, a `vault_changed` without a valid pattern, count or content pattern.

`read_changed(file)`: the lines of the runner's `changed-files.txt` (one
vault-relative path per line: changed, new or gone); an unreadable file refuses.
`amend_sets(changed)`: the changed paths that are a delivered amend set,
`<INBOX>/<YYYY-MM-DD_HHMMSS>_instructions.json`, sorted. `inbox_sets(changed)`:
the same for a set of `/inbox`, whose name ends the time at the minute.
"""
from __future__ import annotations

import os
import re
from pathlib import Path, PurePosixPath
from typing import List, Tuple

from live_walk_common import Refusal, real, require_module

INBOX = "100 Inbox"
VAULT_GRADER_TYPES = ("vault_exists", "vault_absent", "vault_matches", "vault_changed")
AMEND_SET = re.compile(rf"{re.escape(INBOX)}/\d{{4}}-\d{{2}}-\d{{2}}_\d{{6}}_instructions\.json")
INBOX_SET = re.compile(rf"{re.escape(INBOX)}/\d{{4}}-\d{{2}}-\d{{2}}_\d{{4}}_instructions\.json")


def read_changed(file: str) -> List[str]:
    """The runner's changed list, one vault-relative path per line."""
    try:
        return [line for line in Path(file).read_text(encoding="utf-8").splitlines() if line]
    except (OSError, UnicodeDecodeError) as err:
        raise Refusal(f"--changed-files {file} is not readable: {err}") from err


def amend_sets(changed: List[str]) -> List[str]:
    """The changed paths that are a delivered amend set, sorted and unique."""
    return sorted({rel for rel in changed if AMEND_SET.fullmatch(rel)})


def inbox_sets(changed: List[str]) -> List[str]:
    """The changed paths that are a set of ``/inbox``, sorted and unique."""
    return sorted({rel for rel in changed if INBOX_SET.fullmatch(rel)})


def vault_graders(grader_dir: Path) -> List[Tuple[str, dict]]:
    found = []
    for path in sorted(grader_dir.glob("*.md")):
        try:
            data = require_module("grader_eval", "grade").parse_frontmatter(path.read_text(encoding="utf-8"))
        except (ValueError, OSError) as err:
            raise Refusal(f"grader {path.name}: {err}") from err
        kind = data.get("type")
        if isinstance(kind, str) and kind.startswith("vault_"):
            if kind not in VAULT_GRADER_TYPES:
                raise Refusal(f"grader {path.name}: unknown vault grader type {kind!r}")
            found.append((path.stem, data))
    return found


def vault_target(vault: Path, name: str, rel: object) -> Path:
    if not isinstance(rel, str) or not rel.strip():
        raise Refusal(f"grader {name}: a vault grader needs a vault-relative `path`")
    pure = PurePosixPath(rel)
    if pure.is_absolute() or ".." in pure.parts or "\\" in rel:
        raise Refusal(f"grader {name}: path {rel!r} must stay inside the vault")
    return vault / pure


def _compile(name: str, source: object, what: str) -> "re.Pattern[str]":
    if not isinstance(source, str) or not source:
        raise Refusal(f"grader {name}: vault_changed needs a `{what}`")
    try:
        return re.compile(source)
    except re.error as err:
        raise Refusal(f"grader {name}: `{what}` is a bad pattern: {err}") from err


def grade_changed(name: str, data: dict, vault: Path, changed: List[str]) -> dict:
    """One `vault_changed` grader against the run's changed list: ``{name, turn: None, passed, detail}``."""
    pattern = _compile(name, data.get("pattern"), "pattern")
    count = data.get("count")
    if type(count) is not int or count < 0:
        raise Refusal(f"grader {name}: vault_changed needs a `count` (an integer >= 0)")
    content = _compile(name, data["content"], "content") if "content" in data else None
    matching = [rel for rel in changed if pattern.fullmatch(rel)]
    passed, detail = len(matching) == count, f"count={len(matching)}"
    if content is not None:
        for rel in matching:
            target = vault_target(vault, name, rel)
            if os.path.lexists(target) and real(target) != real(vault) and real(vault) not in real(target).parents:
                raise Refusal(f"grader {name}: path {rel!r} must stay inside the vault")
            if not target.is_file() or target.is_symlink():
                passed, detail = False, f"{detail}; {rel} is not a regular file"
            elif content.search(target.read_text(encoding="utf-8", errors="replace")) is None:
                passed, detail = False, f"{detail}; {rel} does not match content"
    return {"name": name, "turn": None, "passed": passed, "detail": detail}


def grade_vault(name: str, data: dict, vault: Path) -> dict:
    """One vault grader against the vault as it is now: ``{name, turn: None, passed, detail}``."""
    kind = data["type"]
    target = vault_target(vault, name, data.get("path"))
    pattern = None
    if kind == "vault_matches":
        source = data.get("pattern")
        if not isinstance(source, str) or not source:
            raise Refusal(f"grader {name}: vault_matches needs a `pattern`")
        try:
            pattern = re.compile(source)
        except re.error as err:
            raise Refusal(f"grader {name}: bad pattern: {err}") from err
    exists = os.path.lexists(target)
    if exists and real(target) != real(vault) and real(vault) not in real(target).parents:
        return {"name": name, "turn": None, "passed": False, "detail": "path leaves the vault"}
    if kind == "vault_exists":
        passed, detail = exists, "exists" if exists else "missing"
    elif kind == "vault_absent":
        passed, detail = not exists, "exists" if exists else "missing"
    elif not exists or target.is_symlink() or not target.is_file():
        passed, detail = False, "missing" if not exists else "not a regular file"
    else:
        passed = pattern.search(target.read_text(encoding="utf-8", errors="replace")) is not None
        detail = "matched" if passed else "no match"
    return {"name": name, "turn": None, "passed": passed, "detail": detail}
