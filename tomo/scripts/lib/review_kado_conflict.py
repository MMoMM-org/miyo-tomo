# review_kado_conflict.py — a /review write Kado refused: whether it was a conflict, its Tomo name, its error fields.
# version: 0.2.0
"""Read a ``KadoError`` a ``/review`` write caught (spec 045 ADR-11; split out of ``review_delivery`` at spec 046
T6.2; spec 050 ADR-3).

``is_conflict`` says Kado refused the write with a conflict (the client's ``KadoConflictError``).
``conflict_name`` is that conflict's Tomo name, from ``kado_conflict.cause_of``:

    editor-unsaved                                -> open-unsaved
    modified-mismatch, heading-moved, unknown     -> changed-since-read
    already-exists                                -> name-taken
    modified-required                             -> guard-missing

``conflict_of`` is ``{"conflict": <name>}`` for a conflict, ``{}`` for any other error. ``error_of`` is a failed
write's ``error`` for a script's output: the exception's class name, plus ``exc.code`` when it is a closed
uppercase token. Nothing here reads Kado's message.

Imports the exception classes and ``kado_conflict`` only; no Kado call, no clock, no file I/O.

Design notes: docs/tomo/scripts/lib/review_kado_conflict.md
"""
from __future__ import annotations

import re

from lib.kado_client import KadoConflictError, KadoError, KadoToolError
from lib.kado_conflict import cause_of

OPEN_UNSAVED, CHANGED_SINCE_READ, NAME_TAKEN, GUARD_MISSING = (
    "open-unsaved", "changed-since-read", "name-taken", "guard-missing")
NAMES = (OPEN_UNSAVED, CHANGED_SINCE_READ, NAME_TAKEN, GUARD_MISSING)
_NAME_OF_CAUSE = {
    "editor-unsaved": OPEN_UNSAVED,
    "already-exists": NAME_TAKEN,
    "modified-required": GUARD_MISSING,
}                                                       # every other cause, unknown included: CHANGED_SINCE_READ
ERROR_CODE = re.compile(r"[A-Z][A-Z_]{0,39}")           # a closed code token, never free text


def is_conflict(exc: KadoError) -> bool:
    """Kado refused the write with a conflict."""
    return isinstance(exc, KadoConflictError)


def conflict_name(exc: KadoConflictError) -> str:
    """The Tomo name of the conflict's cause; never read from Kado's message."""
    return _NAME_OF_CAUSE.get(cause_of(exc), CHANGED_SINCE_READ)


def conflict_of(exc: KadoError) -> dict:
    """``{"conflict": <name>}`` when Kado refused the write with a conflict, else ``{}``."""
    return {"conflict": conflict_name(exc)} if is_conflict(exc) else {}


def error_of(exc: KadoError) -> dict:
    """``{kind, code?}``: the exception's class name, plus ``exc.code`` when it is a closed uppercase token."""
    error = {"kind": type(exc).__name__}
    code = exc.code if isinstance(exc, KadoToolError) else None
    if isinstance(code, str) and ERROR_CODE.fullmatch(code):
        error["code"] = code
    return error
