# guard_state.py — reading and writing the two state files of the stale-write guards.
# version: 0.1.1
"""The file handling that ``source_baselines`` and ``review_block_log`` share (spec 052).

Both keep hashes in a small JSON file, ``{"version": 1, "<section>": {<vault path>: {…}}}``. Losing such a
file only means that Tomo is no longer certain, so a damaged, unreadable or unwritable file stops no run:
each is named on stderr, by path and error class, never with file content.

Design notes: docs/tomo/scripts/lib/guard_state.md
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Dict, Optional

from lib.note_io import atomic_write_text

VERSION = 1

_SHA256 = re.compile(r"[0-9a-f]{64}")


def is_sha256(value: object) -> bool:
    return isinstance(value, str) and _SHA256.fullmatch(value) is not None


def load(path: Path, section: str) -> Optional[Dict[str, dict]]:
    """The section's mapping per vault path; empty when the file is missing or, with a warning, damaged.

    None, with a warning, when the file cannot be read: its entries may be intact, so do not save over them.
    """
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except OSError as exc:
        print(f"WARN: {path} cannot be read ({type(exc).__name__}); left unchanged.", file=sys.stderr)
        return None
    except (ValueError, RecursionError) as exc:
        return _damaged(path, type(exc).__name__)
    if not isinstance(data, dict) or data.get("version") != VERSION or not isinstance(data.get(section), dict):
        return _damaged(path, "unexpected form")
    return {key: value for key, value in data[section].items() if isinstance(value, dict)}


def _damaged(path: Path, cause: str) -> Dict[str, dict]:
    print(f"WARN: {path} is damaged ({cause}); treated as empty.", file=sys.stderr)
    return {}


def save(path: Path, section: str, entries: Dict[str, dict]) -> None:
    """Replace the file atomically; a failure leaves the old file and a warning."""
    # ASCII escapes: a vault path with a lone surrogate could not be written as UTF-8.
    text = json.dumps({"version": VERSION, section: entries}, indent=2) + "\n"
    try:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        atomic_write_text(Path(path), text)
    except OSError as exc:
        print(f"WARN: {path} not written ({type(exc).__name__}).", file=sys.stderr)
