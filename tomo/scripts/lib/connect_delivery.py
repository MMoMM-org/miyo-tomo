# connect_delivery.py — writes the two inbox files of one /connect run, or finishes a delivery that stopped.
# version: 0.2.0
"""The writing side of ``connect-instructions.py deliver`` and ``drop`` (spec 053 T3.4, ADR-11).

    report = report_of(meta, doc, mocs)              # what the answer says: {target, moc, changes, old_moc_lists?}
    stored = store(stage, meta, actions, report)     # builds and checks the set, then writes payloads.json
    answer = write_new(client, stage, meta, stored)  # the first delivery: asks for both names, then writes both files
    answer = resume(client, stage, meta)             # a frozen run, from payloads.json; None: no file landed, and the
                                                     # run is not frozen any more
    paths = reached(client_factory, meta)            # every file that is or was in the inbox; asks only when unsure

``doc`` is the approved list, ``mocs`` are those of ``Offer.mocs``. ``changes`` has one row per item that changes something:

    {number, kind, choice, value, replaces?}         value: the name of the MOC, the link of the related note, or the tag;
                                                     replaces: the link that goes

``moc`` is the path of the MOC that gets the entry, else of the new parent, else None. ``old_moc_lists``: the path of the
replaced parent, when it is a MOC that links the note. Without it the old MOC can still list the note: Kado may not know.

An answer is ``{status: delivered, instructions_json, instructions_md, **report, already_applied?}`` or ``{status: set-gone}``.
``already_applied``: the set was found, and every action in it is applied or dropped.
DeliveryStop: ``exists`` (3) for a name that holds another text, ``failed`` (1) for a set Hashi would refuse, a question
or an upload Kado did not answer. ``reason`` is ``SET_INVALID`` for the refused set, else None.
Only an upload freezes the run. A payloads.json that cannot be used raises MetaError.

Design notes: docs/tomo/scripts/lib/connect_delivery.md
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Callable, List, Mapping, Optional, Sequence

from lib import connect_set
from lib.amend_meta import PAYLOADS_FILE
from lib.connect_build import ENTRY, PARENT, REPLACE, effective
from lib.connect_meta import (
    STEPS, ConnectMeta, MetaError, landed, read_payloads, reopen, step_targets, unsure, write_meta, write_payloads,
)
from lib.connect_moc import Moc
from lib.kado_client import KadoError
from lib.landed_set import worked_through
from lib.staged_delivery import DeliveryStop, StagedDelivery, check_set
from lib.vault_paths import nfc_lower

SCRIPT = "connect-instructions"
SET, READABLE = STEPS
SET_INVALID = "set-invalid"                          # Hashi would refuse the set; trying again does not help
REPORT = "report"                                    # in payloads.json, beside the text of each step


# ── What the answer says ─────────────────────────────────────────────────────


def _replaced(item: Mapping[str, Any]) -> Optional[Mapping[str, Any]]:
    """The current parent this item takes out."""
    return next((row for row in item.get("parents", ()) if item["choice"] == f"{REPLACE}{row['n']}"), None)


def _change(item: Mapping[str, Any]) -> dict:
    replaced = _replaced(item)
    return {"number": item["number"], "kind": item["kind"], "choice": item["choice"],
            "value": item["moc_name"] or item["new"], **({"replaces": replaced["link"]} if replaced else {})}


def report_of(meta: ConnectMeta, doc: Mapping[str, Any], mocs: Sequence[Moc]) -> dict:
    """What the user is told about this set; see the module docstring."""
    taken = {item["kind"]: item for item in doc["items"] if effective(item)}
    moc = taken.get(ENTRY) or taken.get(PARENT)
    replaced = _replaced(taken.get(PARENT, {}))
    listing = [one.path for one in mocs if one.listed and replaced
               and nfc_lower(one.path) == nfc_lower(replaced["path"] or "")]
    return {"target": meta.target, "moc": moc and moc["moc"],
            "changes": [_change(item) for item in doc["items"] if effective(item)],
            **({"old_moc_lists": listing[0]} if listing else {})}


# ── payloads.json ────────────────────────────────────────────────────────────


def store(stage: Path, meta: ConnectMeta, actions: Sequence[Mapping[str, Any]], report: dict) -> dict:
    """The texts of both files and the report, stored for a delivery that stops."""
    texts = connect_set.payloads(meta, actions)
    try:
        check_set(texts[SET], SET, SCRIPT)
    except DeliveryStop as stop:
        stop.reason = SET_INVALID
        raise
    stored = {**texts, REPORT: report}
    write_payloads(stage, stored)
    return stored


def _stored(stage: Path) -> dict:
    stored = read_payloads(stage)
    if not isinstance(stored.get(REPORT), dict):
        raise MetaError(f"{PAYLOADS_FILE} unusable: no report")
    return stored


# ── The two files ────────────────────────────────────────────────────────────


def _loop(client, stage: Path, meta: ConnectMeta) -> StagedDelivery:
    return StagedDelivery(client, STEPS, step_targets(meta), meta, lambda: write_meta(stage, meta), script=SCRIPT)


def _found(loop: StagedDelivery, step: str, text: str) -> Optional[str]:
    """The text that stands at the name of this step, None when it is free. Nothing was sent, so nothing is recorded."""
    try:
        return loop.find_step(step, text)
    except KadoError as exc:
        print(f"{SCRIPT}: delivery failed at {step} ({type(exc).__name__})", file=sys.stderr)
        raise DeliveryStop("failed", step, 1) from exc


def _delivered(meta: ConnectMeta, stored: Mapping[str, Any], found: Optional[str]) -> dict:
    finished = worked_through(found, stored[SET])
    return {"status": "delivered", **step_targets(meta), **stored[REPORT],
            **({"already_applied": True} if finished else {})}


def write_new(client, stage: Path, meta: ConnectMeta, stored: Mapping[str, Any]) -> dict:
    """Writes the set, then the readable file, once both names are free."""
    loop = _loop(client, stage, meta)
    found = {step: _found(loop, step, stored[step]) for step in STEPS}
    for step in STEPS:
        if found[step] is None:
            loop.write_step(step, stored[step])
        else:
            loop.record(step)
    return _delivered(meta, stored, found[SET])


def resume(client, stage: Path, meta: ConnectMeta) -> Optional[dict]:
    """Finishes a frozen run as it was built; None when nothing of it landed."""
    stored, loop = _stored(stage), _loop(client, stage, meta)
    found = _found(loop, SET, stored[SET])
    if found is None and not reopen(meta):
        return {"status": "set-gone"}
    if found is None:
        write_meta(stage, meta)
        return None
    loop.record(SET)
    loop.deliver_step(READABLE, stored[READABLE])
    return _delivered(meta, stored, found)


def reached(client_factory: Callable[[], Any], meta: ConnectMeta) -> List[str]:
    """The files of this run that are or were in the inbox."""
    maybe = unsure(meta)
    return [*landed(meta), *([maybe] if maybe and client_factory().path_exists(maybe) else [])]
