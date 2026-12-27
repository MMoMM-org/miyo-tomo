# pass1_baselines.py — which inbox notes a Pass 1 run analyses, recorded before the analysts start.
# version: 0.1.0
"""The Pass 1 side of ``source_baselines`` (spec 052): picks the sources out of routing-plan.json and records them.

``shared-ctx-builder.py`` runs before every analyst and calls this once. It is kept apart from that script because
the choice of sources, the limit for a silent Kado and the words the user reads are no part of the shared context.

Nothing here stops a run: without a record Tomo is only less certain and later keeps the source. The skills repeat
every ``WARN:`` line to the user word for word, so such a line says what follows for the notes; everything
technical goes to stderr as a ``[shared-ctx] baselines:`` line.

Design notes: docs/tomo/scripts/lib/pass1_baselines.md
"""
from __future__ import annotations

import contextlib
import io
import json
import sys
from pathlib import Path
from typing import Callable, List

from lib import source_baselines
from lib.kado_client import KadoClient, KadoConnectionError, KadoError, KadoRateLimitError

# Both relative to the working directory, which is the instance folder at runtime.
REGISTRY = Path("state") / "source-baselines.json"
_INSTANCE_MARK = Path("config") / "vault-config.yaml"

# action -> the plan's lists of sources and the key that holds the vault path
_SOURCES = {
    "suggest": (("fresh_sources", "path"), ("handled", "path")),
    "fan-resolve": (("force_atomic_items", "item_key"),),
}
_GIVE_UP_AFTER = 2
_NAMED = 5
_KEPT = "Tomo will not delete {}; delete them yourself once their content is filed."


def source_paths(plan: dict) -> List[str]:
    """The notes this run's analysts read. Only ``.md``: Kado reads nothing else as a note."""
    paths = [
        entry.get(key)
        for bucket, key in _SOURCES.get(plan.get("action"), ())
        for entry in plan.get(bucket) or []
        if isinstance(entry, dict)
    ]
    return [path for path in paths if isinstance(path, str) and path.lower().endswith(".md")]


def record_for_plan(run_id: str, plan_path: Path, make_client: Callable[[], object] = KadoClient) -> None:
    """Record the sources of the plan under ``run_id``; returns when every one was read or given up."""
    if not _INSTANCE_MARK.is_file():
        _log("not run in a Tomo instance; nothing recorded")
        return
    try:
        paths = source_paths(json.loads(plan_path.read_text(encoding="utf-8")))
    except (OSError, ValueError, AttributeError, TypeError) as exc:
        _log(f"{plan_path.name} not usable ({type(exc).__name__}); nothing recorded")
        return
    if not paths:
        return
    printed = io.StringIO()
    try:
        with contextlib.redirect_stderr(printed):
            unread = source_baselines.record(_Reader(make_client), run_id, paths, REGISTRY)
            read = [path for path in paths if path not in unread]
            saved = any(source_baselines.lookup(REGISTRY, path, [run_id]) for path in read)
    finally:
        messages = list(dict.fromkeys(printed.getvalue().split("\n")[:-1]))
        for message in messages:
            _log(message.removeprefix("WARN: "))
    if read and not saved:
        _warn("Tomo could not save which version of the inbox notes it read. "
              + _KEPT.format("the notes of this run"))
        return
    if saved and any(message.startswith("WARN: ") for message in messages):
        _warn("Tomo's notes about earlier runs were damaged and have been started again. "
              + _KEPT.format("inbox notes from suggestions made before this run"))
    if unread:
        _warn(f"Tomo could not read {_named(unread)} before the analysis. " + _KEPT.format("them"))


def _named(paths: List[str]) -> str:
    more = f" and {len(paths) - _NAMED} more" if len(paths) > _NAMED else ""
    return f"{len(paths)} inbox note{'s' if len(paths) > 1 else ''} ({', '.join(paths[:_NAMED])}{more})"


def _log(message: str) -> None:
    print(f"[shared-ctx] baselines: {message}", file=sys.stderr)


def _warn(message: str) -> None:
    print(f"WARN: {message}", file=sys.stderr)


class _Reader:
    """``read_note`` that stops asking once Kado left two reads in a row unanswered.

    A silent Kado costs the client's full timeout per read; with many sources the skill's command would be
    killed before the analysts start. A client that cannot be made counts as a failed read of every source.
    """

    def __init__(self, make_client: Callable[[], object]):
        self._make_client = make_client
        self._client = None
        self._unanswered = 0

    def read_note(self, path: str) -> dict:
        if self._unanswered >= _GIVE_UP_AFTER:
            raise KadoConnectionError("not asked: Kado left the reads before unanswered")
        try:
            if self._client is None:
                self._client = self._make_client()
            note = self._client.read_note(path)
        except (KadoConnectionError, KadoRateLimitError):
            self._unanswered += 1
            raise
        except KadoError:
            self._unanswered = 0
            raise
        self._unanswered = 0
        return note
