# review_block_log.py — which blocks /review delivered, so that an edited one is noticed.
# version: 0.1.1
"""Remembers the hash of every block and "Tomo Review" section ``/review`` delivered, and tells whether the
one in the note is still among them (spec 052).

The expectation in an instruction set only covers edits made after the run. An edit made before it is found
here, and ``/review`` asks before it replaces the block. "Not edited" skips that question, so it is only
answered for a block that matches a delivered hash; without a usable record the answer is "unknown".

The file, ``state/review-blocks.json``, holds paths, markers and hashes, no note text.

Design notes: docs/tomo/scripts/lib/review_block_log.md
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence

from lib import guard_state
from lib.guard_text import block_sha256

_SECTION = "targets"
_MAX_HASHES = 5


def remember(log: Path, target: str, start_marker: str, lines: Sequence[str]) -> None:
    """Put the delivered block first in its list; the oldest beyond five go.

    A log that cannot be read is left as it is.
    """
    delivered = _hash(lines)
    if delivered is None:
        print(f"WARN: a block of {target} has no hash and is not remembered.", file=sys.stderr)
        return
    targets = guard_state.load(log, _SECTION)
    if targets is None:
        return
    older = [value for value in _hashes(targets, target, start_marker) if value != delivered]
    targets.setdefault(target, {})[start_marker] = [delivered, *older][:_MAX_HASHES]
    guard_state.save(log, _SECTION, targets)


def edited(log: Path, target: str, start_marker: str, lines: Sequence[str]) -> Optional[bool]:
    """False: a block Tomo delivered. True: none of them. None: unknown, nothing usable is on record."""
    known = _hashes(guard_state.load(log, _SECTION) or {}, target, start_marker)
    current = _hash(lines)
    if not known or current is None:
        return None
    # Any delivery counts, not only the last: its set may never have been applied.
    return current not in known


def _hash(lines: Sequence[str]) -> Optional[str]:
    try:
        return block_sha256(lines)
    except UnicodeError:
        return None


def _hashes(targets: Dict[str, dict], target: str, start_marker: str) -> List[str]:
    values = targets.get(target, {}).get(start_marker)
    return [value for value in values if guard_state.is_sha256(value)] if isinstance(values, list) else []
