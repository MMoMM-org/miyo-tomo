# pass1_baselines.py — which inbox notes a Pass 1 run analyses, recorded before the analysts start.
# version: 0.2.1
"""The Pass 1 side of ``source_baselines`` (spec 052): picks the sources out of routing-plan.json and records them.

``shared-ctx-builder.py`` runs before every analyst and calls this once. It is kept apart from that script because
the choice of sources, the limit for a silent Kado and the words the user reads are no part of the shared context.

Nothing here stops a run: without a record Tomo is only less certain and later keeps a source it did not file whole. The skills repeat
every ``WARN:`` line to the user word for word, so such a line says what follows for the notes; everything
technical goes to stderr as a ``[shared-ctx] baselines:`` line.

Design notes: docs/tomo/scripts/lib/pass1_baselines.md
"""
from __future__ import annotations

import contextlib
import io
import json
import sys
import time
from pathlib import Path
from typing import Callable, List, Optional, Tuple

from lib import source_baselines
from lib.kado_client import (
    KadoBudgetExhausted, KadoClient, KadoConnectionError, KadoError, KadoRateLimitError,
)

# Both relative to the working directory, which is the instance folder at runtime.
REGISTRY = Path("state") / "source-baselines.json"
_INSTANCE_MARK = Path("config") / "vault-config.yaml"

# action -> the plan's lists of sources and the key that holds the vault path
_SOURCES = {
    "suggest": (("fresh_sources", "path"), ("handled", "path")),
    "fan-resolve": (("force_atomic_items", "item_key"),),
}
_GIVE_UP_AFTER = 2
_MAX_WAITED_S = 40.0
_NAMED = 5
# Not "will not delete": a source whose whole text is in a filed note may go without a record (certain_deletions).
_KEPT = ('Tomo deletes {} only when a filed note holds the whole text. It keeps the others and names them under '
         '"Not deleted"; delete those yourself once their content is filed.')


def source_paths(plan: dict) -> List[str]:
    """The notes this run's analysts read. Only ``.md``: Kado reads nothing else as a note."""
    paths = [
        entry.get(key)
        for bucket, key in _SOURCES.get(plan.get("action"), ())
        for entry in plan.get(bucket) or []
        if isinstance(entry, dict)
    ]
    return [path for path in paths if isinstance(path, str) and path.lower().endswith(".md")]


def record_for_plan(
    run_id: str,
    plan_path: Path,
    make_client: Callable[[], object] = KadoClient,
    clock: Callable[[], float] = time.monotonic,
) -> None:
    """Record the sources of the plan under ``run_id``; returns when every one was read or given up."""
    if not _INSTANCE_MARK.is_file():
        _log("not run in a Tomo instance; nothing recorded")
        return
    try:
        paths = source_paths(json.loads(plan_path.read_text(encoding="utf-8")))
    except Exception as exc:  # noqa: BLE001 — a safety net must not end the run it protects
        _log(f"{plan_path.name} not usable ({type(exc).__name__}); nothing recorded")
        return
    if not paths:
        return
    unread, messages = _record(run_id, paths, _Reader(make_client, clock))
    for message in messages:
        _log(message.removeprefix("WARN: "))
    losses = [message for message in messages if message.startswith("WARN: ")]
    damaged = [message for message in losses if " is damaged " in message]
    if damaged:
        _warn("Tomo's notes about earlier runs were damaged. "
              + _KEPT.format("inbox notes from suggestions made before this run"))
    if unread is None or (len(losses) > len(damaged) and set(paths) - set(unread)):
        _warn("Tomo could not save which version of the inbox notes it read. "
              + _KEPT.format("the notes of this run"))
    elif unread:
        _warn(f"Tomo could not read {_named(unread)} before the analysis. " + _KEPT.format("them"))


def _record(run_id: str, paths: List[str], reader: _Reader) -> Tuple[Optional[List[str]], List[str]]:
    """What could not be read, None when the recording failed, and the lines printed meanwhile, each once."""
    printed = io.StringIO()
    with contextlib.redirect_stderr(printed):
        try:
            unread = source_baselines.record(reader, run_id, paths, REGISTRY)
        except Exception as exc:  # noqa: BLE001 — see above
            print(f"the recording failed ({type(exc).__name__})", file=sys.stderr)
            unread = None
            # An earlier call under this run id may have left hashes; without a read they become null.
            reader.stop()
            with contextlib.suppress(Exception):
                source_baselines.record(reader, run_id, paths, REGISTRY)
    return unread, list(dict.fromkeys(printed.getvalue().split("\n")[:-1]))


def _named(paths: List[str]) -> str:
    more = f" and {len(paths) - _NAMED} more" if len(paths) > _NAMED else ""
    return f"{len(paths)} inbox note{'s' if len(paths) > 1 else ''} ({', '.join(paths[:_NAMED])}{more})"


def _log(message: str) -> None:
    print(f"[shared-ctx] baselines: {_encodable(message)}", file=sys.stderr)


def _warn(message: str) -> None:
    print(f"WARN: {_encodable(message)}", file=sys.stderr)


def _encodable(message: str) -> str:
    """A path from the plan can hold a lone surrogate, which the UTF-8 file of the warnings cannot."""
    return message.encode("utf-8", "backslashreplace").decode("utf-8")


class _Reader:
    """``read_note`` that stops asking a Kado that does not answer, and raises nothing but ``KadoError``.

    It stops after two unanswered reads in a row, or once unanswered reads took ``_MAX_WAITED_S`` in all: the
    skill's command would otherwise be killed before the analysts start. Time spent on answered reads does not
    count. A client that cannot be made counts as a failed read of every source.
    """

    def __init__(self, make_client: Callable[[], object], clock: Callable[[], float]):
        self._make_client = make_client
        self._clock = clock
        self._client = None
        self._unanswered = 0
        self._waited = 0.0
        self._started = 0.0

    def stop(self) -> None:
        self._unanswered = _GIVE_UP_AFTER

    def read_note(self, path: str) -> dict:
        if self._unanswered >= _GIVE_UP_AFTER:
            raise KadoConnectionError("not asked: Kado left the reads before unanswered")
        self._started = self._clock()
        try:
            if self._client is None:
                self._client = self._make_client()
                self._client.attempt_gate = self._may_send
            note = self._client.read_note(path)
        except (KadoConnectionError, KadoRateLimitError, KadoBudgetExhausted):
            self._unanswered += 1
            self._waited += self._clock() - self._started
            raise
        except KadoError:
            self._unanswered = 0
            raise
        except Exception as exc:  # noqa: BLE001 — a bug in one read costs that source only
            self._waited += self._clock() - self._started
            print(f"a read failed ({type(exc).__name__})", file=sys.stderr)
            raise KadoError("the read failed") from None
        self._unanswered = 0
        return note

    def _may_send(self) -> bool:
        """Asked by the client before every send, retries included: one rate-limited read could sleep four minutes."""
        return self._waited + self._clock() - self._started < _MAX_WAITED_S
