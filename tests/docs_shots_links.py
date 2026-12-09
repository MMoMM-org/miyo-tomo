#!/usr/bin/env python3
# version: 0.1.0
"""docs_shots_links.py — link and action-target resolution for the docs screenshots vault (spec 048, PRD F1-AC1).

Why this file exists: a picture of a Tomo document is only honest if what the
document links to and acts on is really in the vault it was taken in. The two
checks here answer that for any vault folder, the checked-in demo vault and a
built one alike.

Test helper only: reads the files under a directory, writes nothing.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Iterator

# At least one character between the brackets: the empty `[[]]` is the
# placeholder Tomo's documents leave for the user to fill in (`File under: [[]]`,
# garden-audit-render.py; read back as "untouched" by garden-audit-parser.py and
# suggestion-parser.py). It names nothing, so there is nothing to resolve.
WIKILINK = re.compile(r"\[\[([^\[\]\n]+)\]\]")
LINKING_SUFFIXES = (".md", ".json")
# Keys of an instruction-set action that name one note by its vault path ...
_PATH_KEYS = ("source", "source_inbox_item", "source_path", "target_moc_path")
# ... and by its stem (a string or a list of them).
_STEM_KEYS = ("target_moc", "parent_mocs")
_CREATED_KEY = "destination"


def created_stems(instructions: dict) -> set[str]:
    """The stems of the notes the instruction set would create: they are not in
    the vault before it is applied, so a link to one cannot resolve yet."""
    return {
        Path(action[_CREATED_KEY]).stem
        for action in instructions["actions"] if action.get(_CREATED_KEY)
    }


def wikilink_problems(vault: Path, to_be_created: frozenset[str] | set[str] = frozenset()) -> list[str]:
    """`<file>: [[<link>]]` for every wikilink in `vault` that names nothing there.

    A link is resolved the way Obsidian does by default: `|alias` and `#heading`
    dropped, then the note stem matched anywhere in the vault, case-sensitive.
    A target ending in `/` is a folder link (suggestions-reducer.py
    `_location_link` writes the proposed location as `[[Notes/]]`) and resolves
    to that folder. `[[#heading]]` points into the note itself. A stem in
    `to_be_created` is skipped. `Templates/` is left out: its links are
    placeholders such as `[[{{up}}]]`.
    """
    files = sorted(p for p in vault.rglob("*") if p.is_file() and p.suffix in LINKING_SUFFIXES)
    stems = {p.stem for p in files if p.suffix == ".md"}
    problems: list[str] = []
    for file in files:
        relative = file.relative_to(vault)
        if relative.parts[0] == "Templates":
            continue
        for link in WIKILINK.findall(file.read_text(encoding="utf-8")):
            target = link.split("|")[0].split("#")[0].strip()
            if not target:
                continue
            if target.endswith("/"):
                resolved = (vault / target).is_dir()
            else:
                stem = target.rsplit("/", 1)[-1]
                resolved = stem in stems or stem in to_be_created
            if not resolved:
                problems.append(f"{relative.as_posix()}: [[{link}]]")
    return problems


def _named_notes(action: dict) -> Iterator[tuple[str, str, bool]]:
    """(key, value, value is a path) for every existing note the action names."""
    for key in _PATH_KEYS:
        if action.get(key):
            yield key, action[key], True
    for key in _STEM_KEYS:
        value = action.get(key) or []
        for stem in [value] if isinstance(value, str) else value:
            yield key, stem, False


def action_target_problems(vault: Path, instructions: dict) -> list[str]:
    """`<action id> <key>: <value>` for every existing note an action of the
    instruction set names (by path or by stem) that is not in `vault`. The
    note an action would create (`destination`) is not looked for."""
    stems = {p.stem for p in vault.rglob("*.md") if p.is_file()}
    problems: list[str] = []
    for action in instructions["actions"]:
        for key, value, is_path in _named_notes(action):
            found = (vault / value).is_file() if is_path else value in stems
            if not found:
                problems.append(f"{action['id']} {key}: {value}")
    return problems
