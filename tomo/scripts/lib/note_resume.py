# note_resume.py — what became of the instruction set of a /note draft since an earlier delivery run.
# version: 0.2.1
"""Say where a resumed /note delivery finds its instruction set.

A draft can be resumed days after its set reached the inbox. By then Hashi may have applied the set and cleaned it
up, or the user may have deleted it, and it may come from a Tomo whose set today's Hashi refuses. Each case needs
another end of the delivery, and a set that is gone does not say by itself which one it is: the note does.

``set_state`` reads the vault and returns one of the constants below; it writes nothing and stops nothing. A
KadoError is the caller's: no state is guessed from a failed read.

    WAITING    not landed yet, or in the inbox and not worked on: the delivery runs with all its checks
    WORKED_ON  in the inbox, an action applied or dropped
    OUTDATED   in the inbox, with a deletion without the hash Hashi requires, and an action left to apply
    FINISHED   the same older set with every action applied or dropped
    DELETED    recorded but gone while the note still waits in the inbox: never applied
    FILED      recorded but gone, the note left the inbox and one is at its destination: applied
    UNKNOWN    recorded but gone, and the note is in neither place

``move_applied`` tells from a set found in the inbox whether the note has left it.

Design notes: docs/tomo/scripts/lib/note_resume.md
"""
from __future__ import annotations

import json

from lib.landed_set import actions_of, is_applied, worked_on, worked_through
from lib.note_meta import NoteDraftMeta, is_keep_source_frozen

WAITING, WORKED_ON, OUTDATED, FINISHED = "waiting", "worked-on", "outdated", "finished"
DELETED, FILED, UNKNOWN = "deleted", "filed", "unknown"
SET_STEP = "instructions_json"


def built_before_the_update(meta: NoteDraftMeta, landed: str) -> bool:
    """Whether ``landed`` is this draft's set with a deletion that carries no hash. A draft with a hash never has one."""
    if not meta.source_stays():
        return False
    try:
        doc = json.loads(landed)
    except (ValueError, RecursionError):
        return False
    return any(a.get("action") == "delete_source" and a.get("source_path") == meta.source_path
               and "expected_body_sha256" not in a and doc.get("generated") == meta.generated
               for a in actions_of(doc) or [])


def set_state(client, meta: NoteDraftMeta, path: str, payload: str) -> str:
    """The state of the set ``payload`` at ``path``; see the module docstring."""
    if not is_keep_source_frozen(meta):
        return WAITING
    if client.path_exists(path):
        landed = client.read_file_bytes(path).decode("utf-8", errors="replace")
        if built_before_the_update(meta, landed):
            # Compared with itself: the set built today has no deletion, so it is never the same one.
            return FINISHED if worked_through(landed, landed) else OUTDATED
        return WORKED_ON if worked_on(landed, payload) else WAITING
    if SET_STEP not in meta.steps_done:
        return WAITING
    if client.path_exists(meta.inbox_file):
        return DELETED
    return FILED if client.path_exists(meta.destination_file()) else UNKNOWN


def move_applied(landed: str | None) -> bool:
    """Whether Hashi moved the note of ``landed``, the draft's own set as a delivery step found it; None when there
    was none. A dropped move leaves the note in the inbox."""
    actions = [] if landed is None else actions_of(json.loads(landed)) or []
    return any(a.get("action") == "move_note" and is_applied(a) for a in actions)
