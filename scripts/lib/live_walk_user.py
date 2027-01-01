#!/usr/bin/env python3
# version: 0.1.1
"""live_walk_user.py — what the user does to a note during a live walk, and `live_walk.py user-edit` (spec 052 T5.2a).

Why this file exists: a walk through `/inbox` plays a user who ticks boxes in a document whose name holds the time, and
who goes on writing in their notes after Tomo delivered a set. The first kind of edit is text only and goes through the
run's Kado (`live_walk_kado.py` calls the functions here). The second concerns notes outside the inbox, where the run's
Kado key may not write, as the owner's may not either. So `user-edit` changes the file in the run's own vault copy, as
Obsidian would, and only there.

user-edit --vault <run root>/vault --action '<json>'
  -> {ok, path} or {ok: false, path?, error}
  The action is the walk definition's `vault` step object, exactly one of:
    {"edit_seed": {"path", "find", "with"}}   `find` is literal text; its first occurrence is replaced. That the walk
        itself seeded `path` is checked by the loader (`scripts/live-walk/lib/definition.mjs`), so no note of the test
        vault is meant here.
    {"occupy_destination": {"source"}}        writes a note of one line (`OCCUPIED`) at the destination the newest
        `<INBOX>/<YYYY-MM-DD_HHMM>_instructions.json` files the note of `source` under (its `move_note`). A note that
        exists is never overwritten.
  Refused (exit 2): a vault that is not `vault` in a `tomo-live-walk-*` folder directly under the real temp folder, a
  path or destination that is absolute, leaves the vault (through a link too), has an empty or dot segment or is no
  `.md`, a malformed action.
"""
from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path
from typing import List, Optional, Tuple

from live_walk_common import Refusal, is_under, real, tmp_base

INBOX = "100 Inbox"
RUN_ROOT_PREFIX = "tomo-live-walk-"
VAULT_NAME = "vault"
SET_NAME = re.compile(r"\d{4}-\d{2}-\d{2}_\d{4}_instructions\.json")
OCCUPIED = "This note was here first. The live walk put it at the place Tomo wanted to file a note.\n"
FILE_MODE = 0o600
FIELDS = {"edit_seed": {"path", "find", "with"}, "occupy_destination": {"source"}}

_HEADING = re.compile(r"^#{1,6} ")


class EditError(Exception):
    """The note does not hold what the step wants to change; nothing is written."""


# ---------------------------------------------------------------- text

def tick_box(text: str, *, label: str, below: Optional[str]) -> str:
    """The first box labelled ``label`` ticked: below the first line that holds ``below``, before the next heading, or
    anywhere without ``below``. A box that is ticked stays so. Lines split on LF only."""
    lines = text.split("\n")
    start, end = 0, len(lines)
    if below is not None:
        at = next((i for i, line in enumerate(lines) if below in line), None)
        if at is None:
            raise EditError("the text above the box is not in the note")
        start = at + 1
        end = next((i for i in range(start, len(lines)) if _HEADING.match(lines[i])), len(lines))
    box = re.compile(rf"^(\s*- \[)[ xX](\] {re.escape(label)})(?!\w)(?! \w)")
    for i in range(start, end):
        if box.match(lines[i]):
            lines[i] = box.sub(r"\1x\2", lines[i], count=1)
            return "\n".join(lines)
    raise EditError("no box of that label is there")


def replace_lines(text: str, find: str, new: str, count: Optional[int]) -> str:
    """Every line ``find`` matches as a whole replaced by ``new``; another number than ``count`` is an error,
    None takes any."""
    wanted, lines = re.compile(find), text.split("\n")
    found = [i for i, line in enumerate(lines) if wanted.fullmatch(line.rstrip("\r"))]
    if count is not None and len(found) != count:
        raise EditError(f"{len(found)} lines match, not {count}")
    for i in found:
        lines[i] = new + ("\r" if lines[i].endswith("\r") else "")
    return "\n".join(lines)


# ---------------------------------------------------------------- files of the vault copy

def _vault(given: str) -> Path:
    vault = real(given)
    root = vault.parent
    if vault.name != VAULT_NAME or root.parent != tmp_base() or not root.name.startswith(RUN_ROOT_PREFIX) or not vault.is_dir():
        raise Refusal(f"--vault {vault} is not the vault copy of a run")
    return vault


def _note(vault: Path, rel: object) -> Path:
    if not isinstance(rel, str) or not rel.endswith(".md") or "\\" in rel or any(ord(char) < 32 for char in rel) \
            or any(part == "" or part.startswith(".") for part in rel.split("/")):
        raise Refusal(f"{json.dumps(rel)} is not a vault-relative .md path")
    target = vault / rel
    existing = next(p for p in (target, *target.parents) if p.exists() or p.is_symlink())
    if target.is_symlink() or not is_under(existing, vault):
        raise Refusal(f"{json.dumps(rel)} lies outside the vault copy")
    return target


def _edit_seed(vault: Path, body: dict) -> str:
    target = _note(vault, body["path"])
    if not target.is_file():
        raise EditError("the note is not in the vault copy")
    text = target.read_bytes().decode("utf-8")
    if body["find"] not in text:
        raise EditError("the text to replace is not in the note")
    target.write_bytes(text.replace(body["find"], body["with"], 1).encode("utf-8"))
    return body["path"]


def _newest_set(vault: Path) -> List[dict]:
    folder = vault / INBOX
    names = sorted(n for n in os.listdir(folder) if SET_NAME.fullmatch(n)) if folder.is_dir() else []
    if not names:
        raise EditError("no instruction set was delivered")
    try:
        actions = json.loads((folder / names[-1]).read_text(encoding="utf-8"))["actions"]
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise EditError(f"the instruction set is not readable: {type(error).__name__}") from None
    return [action for action in actions if isinstance(action, dict)]


def _occupy(vault: Path, body: dict) -> str:
    moves = [a for a in _newest_set(vault) if a.get("action") == "move_note" and a.get("source_inbox_item") == body["source"]]
    if len(moves) != 1:
        raise EditError(f"the set files {len(moves)} notes of that source, not 1")
    rel = moves[0].get("destination")
    target = _note(vault, rel)
    if target.exists():
        raise EditError("the destination is taken already")
    target.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, FILE_MODE)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(OCCUPIED)
    return rel


def _check(action: object) -> Tuple[str, dict]:
    if not isinstance(action, dict) or len(action) != 1:
        raise Refusal(f"an action holds exactly one of {', '.join(FIELDS)}")
    name, body = next(iter(action.items()))
    if name not in FIELDS or not isinstance(body, dict) or set(body) != FIELDS[name] or not all(isinstance(v, str) for v in body.values()):
        raise Refusal(f"malformed action {json.dumps(name)}")
    if body.get("find") == "":
        raise Refusal("find must be non-empty text")
    return name, body


def user_edit(vault: str, action: object) -> dict:
    name, body = _check(action)
    try:
        return {"ok": True, "path": (_edit_seed if name == "edit_seed" else _occupy)(_vault(vault), body)}
    except EditError as error:
        return {"ok": False, "error": str(error)}


def _run(args: argparse.Namespace) -> dict:
    try:
        action = json.loads(args.action)
    except ValueError:
        raise Refusal("--action is not JSON") from None
    return user_edit(args.vault, action)


def register(subparsers) -> None:
    parser = subparsers.add_parser(
        "user-edit", help="edit a note in the run's vault copy, outside the inbox, as the user would",
        description=(__doc__ or "").split("\n\n", 1)[-1], formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--vault", required=True, help="<run root>/vault")
    parser.add_argument("--action", required=True, help="the walk's vault step object as JSON")
    parser.set_defaults(func=_run)
