# source_baselines.py — which text of an inbox source a run worked from.
# version: 0.3.0
"""Records the body hash of every inbox source before the analysts read it, and looks it up when the
instruction set is built (spec 052).

A source may only be deleted while its body is still the one that was processed. Pass 1 and Pass 2 are
separate sessions, so what Pass 1 read has to survive between them, in ``state/source-baselines.json``.

A returned hash permits a deletion. Whatever is uncertain (not read, read twice with different results,
malformed, damaged) is therefore no baseline. The same goes for a text the hash does not cover completely
(``text_at_top``). The file holds paths, run ids, hashes and times, no note text.

Design notes: docs/tomo/scripts/lib/source_baselines.md
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

from lib import guard_state
from lib.guard_text import body_sha256
from lib.kado_client import KadoError
from lib.text_at_top import has_text_at_top

_SECTION = "sources"
_TIME_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
_MAX_AGE = timedelta(days=180)

# why_uncertain's answers
NOT_RECORDED = "not-recorded"
UNREAD_BEFORE = "unread-before"
CHANGED_BETWEEN = "changed-between"
TEXT_AT_TOP = "text-at-top"


def record(client, run_id: str, paths: Iterable[str], registry: Path) -> List[str]:
    """Store what ``run_id`` reads of each path now; returns the paths that could not be read.

    When the run already has an entry for a path, the entry keeps its hash only if this read gives the same
    one; otherwise it becomes null and stays null. A registry that cannot be read is left as it is.
    """
    reads = {path: _read(client, path) for path in dict.fromkeys(paths)}
    unread = [path for path, (found, why) in reads.items() if found is None and why is None]
    sources = guard_state.load(registry, _SECTION)
    if sources is None:
        return unread
    now = _utc_now()
    for path, (found, why) in reads.items():
        runs = sources.setdefault(path, {})
        if run_id in runs:
            why = why or _why_of(runs[run_id])
            if _hash_of(runs[run_id]) != found:
                found = None
        runs[run_id] = {"body_sha256": found, "read_at": now.strftime(_TIME_FORMAT), **({"why": why} if why else {})}
    guard_state.save(registry, _SECTION, _without_old_runs(sources, now))
    return unread


def lookup(registry: Path, path: str, run_ids: Iterable[str]) -> Optional[str]:
    """The one hash all of ``run_ids`` recorded for ``path``; None when there is none or no certain one.

    Runs without an entry for the path are ignored: they did not process it.
    """
    found = {_hash_of(entry) for entry in _entries(registry, path, run_ids)}
    return found.pop() if len(found) == 1 else None


def why_uncertain(registry: Path, path: str, run_ids: Iterable[str]) -> Optional[str]:
    """Why ``lookup`` has no hash, as a token; None when it has one."""
    entries = _entries(registry, path, run_ids)
    found = {_hash_of(entry) for entry in entries}
    if not found:
        return NOT_RECORDED
    if None in found:
        return TEXT_AT_TOP if any(map(_why_of, entries)) else UNREAD_BEFORE
    return CHANGED_BETWEEN if len(found) > 1 else None


def _entries(registry: Path, path: str, run_ids: Iterable[str]) -> List[object]:
    runs = (guard_state.load(registry, _SECTION) or {}).get(path, {})
    return [runs[run_id] for run_id in run_ids if run_id in runs]


def _utc_now() -> datetime:
    """A function of its own so that tests can set the time."""
    return datetime.now(timezone.utc)


def _read(client, path: str) -> Tuple[Optional[str], Optional[str]]:
    """``(hash, None)``, ``(None, TEXT_AT_TOP)``, or ``(None, None)`` when the note could not be read."""
    try:
        note = client.read_note(path)
        # The client answers an empty Kado reply with {}: that is no empty note.
        content = note.get("content") if isinstance(note, dict) else None
        if not isinstance(content, str):
            return None, None
        return (None, TEXT_AT_TOP) if has_text_at_top(content) else (body_sha256(content), None)
    except (KadoError, UnicodeError):
        return None, None


def _hash_of(entry: object) -> Optional[str]:
    value = entry.get("body_sha256") if isinstance(entry, dict) else None
    return value if guard_state.is_sha256(value) else None


def _why_of(entry: object) -> Optional[str]:
    return TEXT_AT_TOP if isinstance(entry, dict) and entry.get("why") == TEXT_AT_TOP else None


def _without_old_runs(sources: Dict[str, dict], now: datetime) -> Dict[str, dict]:
    kept = {
        path: {run_id: entry for run_id, entry in runs.items() if _is_recent(entry, now)}
        for path, runs in sources.items()
    }
    return {path: runs for path, runs in kept.items() if runs}


def _is_recent(entry: object, now: datetime) -> bool:
    """False without a usable time as well: such an entry would otherwise never go."""
    try:
        read_at = datetime.strptime(entry["read_at"], _TIME_FORMAT).replace(tzinfo=timezone.utc)
    except (KeyError, TypeError, ValueError):
        return False
    return now - read_at <= _MAX_AGE
