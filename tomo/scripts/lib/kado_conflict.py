# kado_conflict.py — the one reader of a Kado conflict's cause and its retry rule.
# version: 0.1.0
"""Maps a ``KadoConflictError`` to one of Kado's conflict causes and says
whether that cause is worth a re-read and retry.

A missing, empty or unrecognised reason is ``UNKNOWN``; ``UNKNOWN`` retries.
Kado's message text is never read.

Design notes: docs/tomo/scripts/lib/kado_conflict.md
"""
from __future__ import annotations

UNKNOWN = "unknown"

CAUSES = frozenset({
    "modified-mismatch",
    "heading-moved",
    "editor-unsaved",
    "already-exists",
    "modified-required",
})

_RETRYING = frozenset({"modified-mismatch", "heading-moved", UNKNOWN})


def cause_of(exc) -> str:
    """Kado's reason on ``exc`` when it is one of ``CAUSES``, else ``UNKNOWN``."""
    reason = getattr(exc, "reason", None)
    return reason if isinstance(reason, str) and reason in CAUSES else UNKNOWN


def retries(cause: str) -> bool:
    """True when a fresh read can resolve ``cause``."""
    return cause in _RETRYING
