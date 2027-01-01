# guard_state.py — reading and writing what Tomo keeps about earlier runs.
# version: 0.2.0
"""The file handling that ``source_baselines``, ``review_block_log`` and ``approved_groups`` share (spec 052).

Each keeps one small JSON file, ``{"version": 1, "<section>": {<vault path or run id>: {…}}}``. Losing such a
file only means that Tomo is no longer certain, so a damaged, unreadable or unwritable file stops no run:
each is named on stderr, by path and error class, never with file content.

Design notes: docs/tomo/scripts/lib/guard_state.md
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, Optional

from lib.note_io import atomic_write_text

VERSION = 1

_SHA256 = re.compile(r"[0-9a-f]{64}")
_TIME_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
_MAX_AGE = timedelta(days=180)


def is_sha256(value: object) -> bool:
    return isinstance(value, str) and _SHA256.fullmatch(value) is not None


def time_text(when: datetime) -> str:
    return when.strftime(_TIME_FORMAT)


def is_recent(text: object, now: datetime) -> bool:
    """Whether an entry of that time is kept. Not without a usable time: it would otherwise never go."""
    try:
        return now - datetime.strptime(text, _TIME_FORMAT).replace(tzinfo=timezone.utc) <= _MAX_AGE
    except (TypeError, ValueError):
        return False


def load(path: Path, section: str) -> Optional[Dict[str, dict]]:
    """The section's mapping per key; empty when the file is missing or, with a warning, damaged.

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
