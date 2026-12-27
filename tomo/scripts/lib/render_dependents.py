# render_dependents.py — take out what depends on an action that is not in the set.
# version: 0.1.0
"""The last withdrawal of a Pass 2 run: everything that needs an action left out before it (spec 052, 036).

A guard or a producer leaves an action out for its own reason. What depends on that action must go too, or
Hashi would link to a note that was never filed, or delete a source whose content is nowhere.
``withdraw_dependents`` does this for every kind that declares ``depends_on``.

Pure: no Kado, no clock, no file I/O.

Design notes: docs/tomo/scripts/lib/render_dependents.md
"""
from __future__ import annotations

from collections.abc import Iterable

from lib import action_dependencies, left_out
from lib.certain_deletions import CONTENT_LEFT_OUT, TRANSCRIPT_KEPT


def withdraw_dependents(
    actions: list[dict], dropped_ids: Iterable[str], left_out_changes: list[dict]
) -> tuple[list[dict], list[dict], dict[str, str]]:
    """Take out every action that depends on one that is not in the set, however indirectly.

    ``dropped_ids`` names what the guards took out, ``left_out_changes`` what the producers left out. Call it
    once, after the last of them. Returns ``(kept, withdrawn deletions, causes)``: the deletions as
    ``withdraw_unjustified_deletes`` describes them, ``causes`` with the kept-source cause per id that no
    guard reported. Every other withdrawn action gets its record in ``left_out_changes``.

    Pure except for ``left_out_changes``, which it extends.
    """
    present = {a.get("id") for a in actions}
    # The record of a replaced or merged change can carry the id of the action that is in the set.
    recorded = {r["id"] for r in left_out_changes if r.get("id")} - present
    remaining = list(actions)
    changes = [
        a for a in action_dependencies.withdraw(remaining, {*dropped_ids, *recorded})
        if a.get("action") != "delete_source"
    ]
    left_out_changes += [left_out.from_action(a, left_out.DEPENDENCY_LEFT_OUT) for a in changes]
    # The deletions stay for the pass that also finds undeclared ones and names what is missing.
    taken = {id(a) for a in changes}
    kept, deletions = withdraw_unjustified_deletes([a for a in actions if id(a) not in taken])
    causes = dict.fromkeys([*recorded, *(a["id"] for a in changes if a.get("id"))], CONTENT_LEFT_OUT)
    causes.update((d["id"], TRANSCRIPT_KEPT) for d in deletions if d.get("id"))
    return kept, deletions, causes


def withdraw_unjustified_deletes(
    actions: list[dict],
) -> tuple[list[dict], list[dict]]:
    """Drop every delete whose declared justification did not survive the guards.

    Runs ONCE, after every drop site (spec 036 T2.1). Repeats until nothing changes: the delete of an
    audio file depends on the delete of its transcript (spec 052), so taking
    out one delete can orphan another.

    Only ``delete_source`` actions are governed; ``withdraw_dependents`` covers
    the other kinds.

    ``depends_on: []`` and a missing ``depends_on`` key are NOT the same
    reading (spec 036 T2.3, owner decision 2026-09-17 — fail closed). A
    destructive action must justify itself; ``[]`` is a positive assertion
    that nothing conditions this delete ("perform it unconditionally"), while
    an absent key declares nothing at all. Reading the absence the same way
    as the assertion is fail-**open** on a delete: it tells the executor to
    remove a note whose justification cannot be established. This also
    matches T1.3's stance — a delete whose partner id could not be resolved
    is withheld, not shipped.

    - ``depends_on: []`` → kept unconditionally.
    - ``depends_on`` missing, or explicitly ``None`` → withdrawn. ``None`` is
      treated identically to a missing key: both mean "nothing declared",
      not "nothing required".
    - ``depends_on: [ids...]`` → kept only if every named id survived
      (AND semantics); withdrawn, naming the missing ones, otherwise.

    Pure: no I/O, does not mutate ``actions`` or any action dict in it.
    """
    withdrawn: list[dict] = []
    while True:
        actions, found = _withdraw_once(actions)
        if not found:
            return actions, withdrawn
        withdrawn += found


def _withdraw_once(actions: list[dict]) -> tuple[list[dict], list[dict]]:
    """One round of `withdraw_unjustified_deletes` over what is still in the set."""
    surviving = {a.get("id") for a in actions if a.get("id")}
    kept: list[dict] = []
    withdrawn: list[dict] = []
    for action in actions:
        if action.get("action") != "delete_source":
            kept.append(action)
            continue
        if action.get("depends_on") is None:
            withdrawn.append({
                "id": action.get("id"),
                "source_path": action.get("source_path"),
                "reason": action.get("reason"),
                "missing_dependencies": None,
                "depends_on_declared": False,
            })
            continue
        missing = [d for d in action["depends_on"] if d not in surviving]
        if missing:
            withdrawn.append({
                "id": action.get("id"),
                "source_path": action.get("source_path"),
                "reason": action.get("reason"),
                "missing_dependencies": missing,
                "depends_on_declared": True,
            })
            continue
        kept.append(action)
    return kept, withdrawn
