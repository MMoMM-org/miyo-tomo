# render_dependents.py — take out what depends on an action that is not in the set.
# version: 0.2.1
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


def insert_links(actions: list[dict]) -> dict[str, list[str]]:
    """Per insert: the ids of the moves and new MOCs its text links to. Call it before the guards.

    The place it writes into does not count: a handler's note was there before the run. An insert that stands for a
    missing relationship line does not count either: ``MemberLines`` builds it again without the MOC. The other kinds have
    rules of their own (docs/tomo/scripts/lib/render_dependents.md).
    """
    probe = [
        {**a, "target_path": None, "depends_on": None} if a.get("action") == "insert_under_marker" else a
        for a in actions
        if not a.get("expected_absent_marker") and a.get("action") in (*action_dependencies.PROVIDER_KINDS, "insert_under_marker")
    ]
    action_dependencies.annotate(probe)
    return {a["id"]: a["depends_on"] for a in probe
            if a["action"] == "insert_under_marker" and a.get("depends_on")}


def withdraw_linking_inserts(
    actions: list[dict], links: dict[str, list[str]], left_out_changes: list[dict]
) -> list[dict]:
    """``actions`` without the inserts that link to a move or new MOC which is not in it; each gets its record."""
    present = {a.get("id") for a in actions}
    gone = [a for a in actions if not present.issuperset(links.get(a.get("id"), []))]
    left_out_changes += [left_out.from_action(a, left_out.DEPENDENCY_LEFT_OUT) for a in gone]
    taken = {id(a) for a in gone}
    return [a for a in actions if id(a) not in taken]


def _follow_merges(actions: list[dict], left_out_changes: list[dict]) -> list[dict]:
    """Move every dependency on a merged action to the one that makes its change.

    Writes the end of a chain of merges into each record.
    """
    into = {r["id"]: r["merged_into"] for r in left_out_changes if r.get("merged_into")}
    for start in into:
        seen = {start}
        while into[start] in into and into[start] not in seen:
            seen.add(into[start])
            into[start] = into[into[start]]
    for entry in left_out_changes:
        if entry.get("merged_into"):
            entry["merged_into"] = into[entry["id"]]
    return [
        {**a, "depends_on": list(dict.fromkeys(into.get(i, i) for i in a["depends_on"]))}
        if not into.keys().isdisjoint(a.get("depends_on") or []) else a
        for a in actions
    ]


def _settle_merges(actions: list[dict], left_out_changes: list[dict]) -> None:
    """A change whose surviving action is not in the set after all is left out like that one."""
    present = {a.get("id") for a in actions}
    causes = {r["id"]: r["cause"] for r in left_out_changes if r.get("id") and not r.get("merged_into")}
    for entry in left_out_changes:
        if entry.get("merged_into") and entry["merged_into"] not in present:
            entry["cause"] = causes.get(entry.pop("merged_into"), left_out.DEPENDENCY_LEFT_OUT)
            entry.pop("replaced_by", None)


def withdraw_dependents(
    actions: list[dict], dropped_ids: Iterable[str], left_out_changes: list[dict]
) -> tuple[list[dict], list[dict], dict[str, str]]:
    """Take out every action that depends on one that is not in the set, however indirectly.

    ``dropped_ids`` names what the guards took out, ``left_out_changes`` what the producers left out. Call it
    once, after the last of them. Returns ``(kept, withdrawn deletions, causes)``: the deletions as
    ``withdraw_unjustified_deletes`` describes them, ``causes`` with the kept-source cause per id that no
    guard reported. Every other withdrawn action gets its record in ``left_out_changes``.

    What depends on a merged action (``left_out.MERGED``) depends on the one named in its record from here on:
    this is the one place that follows a merge.

    Pure except for ``left_out_changes``, which it extends and whose merges it settles.
    """
    actions = _follow_merges(actions, left_out_changes)
    present = {a.get("id") for a in actions}
    # The record of a replaced or merged change can carry the id of the action that is in the set.
    recorded = {r["id"] for r in left_out_changes if r.get("id") and not r.get("merged_into")} - present
    remaining = list(actions)
    changes = [
        a for a in action_dependencies.withdraw(remaining, {*dropped_ids, *recorded})
        if a.get("action") != "delete_source"
    ]
    left_out_changes += [left_out.from_action(a, left_out.DEPENDENCY_LEFT_OUT) for a in changes]
    # The deletions stay for the pass that also finds undeclared ones and names what is missing.
    taken = {id(a) for a in changes}
    kept, deletions = withdraw_unjustified_deletes([a for a in actions if id(a) not in taken])
    _settle_merges(kept, left_out_changes)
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
