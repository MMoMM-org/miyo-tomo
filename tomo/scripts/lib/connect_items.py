# connect_items.py — the list the user approves: numbers, choices, and whether it still holds at delivery.
# version: 0.1.0
"""The items of one /connect run, decided without reading Kado (spec 053 T2.4, ADR-2, ADR-6).

    answer = propose(raw, offer, note, doc)          # raw: picks.json; doc: items.json as last shown, {"items": []} first
    answer = choose(["1=replace:1", "4=drop"], raw, offer, note, doc)
    answer = deliver(raw, offer, note, doc)          # offer and note from fresh readings

``Offer`` is described in lib/connect_picks, ``Note`` and the fields of an item in lib/connect_build. All three build
the list anew on one path, keep number and choice of every item that is still the same, and answer a ``Proposal``:

    refused       ``findings`` ({check, item, detail}, see lib/connect_picks); nothing changed
    needs-place   ``relationship`` (parent or peer) and ``headings``: the user names one or "none", it goes to
                  ``place_heading`` of the picks
    nothing       no item is open or blocked; ``reasons`` [{note, item}] say why
    ok            propose and choose: show ``doc``
    changed       deliver: show ``doc`` and ask again
    ready         deliver: write ``actions``, all of them and in this order; only the ids are missing

``doc`` is what to store as items.json. It is None for ``refused`` and ``needs-place``: keep the old one. It holds
``items`` by number, ``notes``, ``runners_up`` [{name, reason}], and for the next call ``numbers`` and ``from_moc``.
``deliverable``: some item changes something. ``numbers``: the items that changed something before or do now, and are not
as last shown; one that is gone from the list is among them.

``deliver`` takes no finding that only says that the vault has changed: that item is then blocked, and ``changed``.
No Kado except through the lookups of ``Note``, no clock, no file I/O.

Design notes: docs/tomo/scripts/lib/connect_items.md
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from lib.connect_build import BLOCKED, DONE, NAMED, OPEN, Built, Note, build, effective
from lib.connect_picks import MAY_CHANGE, Offer, Picks, check, finding

REFUSED, NEEDS_PLACE, NOTHING, OK = "refused", "needs-place", "nothing", "ok"
CHANGED, READY = "changed", "ready"

_CHOICE_RE = re.compile(r"\s*([0-9]{1,6})\s*=\s*(\S+)\s*")
# What the user approved. Section and neighbours of the entry may move on (F8-AC3).
_SHOWN = ("state", "cause", "choice", "new", "moc", "basis")


@dataclass(frozen=True)
class Proposal:
    """The answer of all three calls; see the module docstring."""
    status: str
    findings: List[dict] = field(default_factory=list)
    relationship: Optional[str] = None
    headings: Tuple[str, ...] = field(default=(), repr=False)
    doc: Optional[dict] = field(default=None, repr=False)
    deliverable: bool = False
    numbers: List[int] = field(default_factory=list)
    reasons: List[dict] = field(default_factory=list)
    actions: List[dict] = field(default_factory=list, repr=False)


# ── The list ─────────────────────────────────────────────────────────────────


def _by_key(doc: Mapping[str, Any]) -> Dict[str, dict]:
    return {item["key"]: item for item in doc["items"]}


def _document(built: Built, picks: Picks, doc: Mapping[str, Any]) -> dict:
    """items.json for what was built. A key keeps its number for the whole run."""
    numbers = dict(doc.get("numbers", {}))
    items = []
    for item in built.items:
        number = numbers.setdefault(item["key"], max(numbers.values(), default=0) + 1)
        items.append({**item, "number": number})
    return {"items": sorted(items, key=lambda item: item["number"]), "notes": built.notes,
            "runners_up": list(picks.runners_up), "numbers": numbers,
            "from_moc": {**doc.get("from_moc", {}), **built.from_moc}}


def _changed(before: Mapping[str, Any], now: Mapping[str, Any]) -> List[int]:
    """The numbers of the items that count and are not as they were shown."""
    old, new = _by_key(before), _by_key(now)
    found = set()
    for key in {*old, *new}:
        pair = [item for item in (old.get(key), new.get(key)) if item is not None]
        if any(effective(item) for item in pair) and (
                len(pair) == 1 or any(pair[0][name] != pair[1][name] for name in _SHOWN)):
            found.add(pair[-1]["number"])
    return sorted(found)


def _reasons(doc: Mapping[str, Any]) -> List[dict]:
    done = [{"note": item["cause"], "item": item["moc_name"] or item["new"]} for item in doc["items"]
            if item["state"] == DONE]
    return [*doc["notes"], *done]


def _offered(built: Built, doc: dict, before: Mapping[str, Any]) -> Proposal:
    """The list as an answer: ``nothing``, or ``ok`` with the actions of everything taken."""
    open_ones = any(item["state"] in (OPEN, BLOCKED) for item in doc["items"])
    return Proposal(OK if open_ones else NOTHING, doc=doc, deliverable=any(map(effective, doc["items"])),
                    numbers=_changed(before, doc), reasons=[] if open_ones else _reasons(doc), actions=built.actions)


def _built(raw: Any, offer: Offer, note: Note, doc: Mapping[str, Any]) -> Tuple[Picks, List[dict], Built]:
    picks, findings = check(raw, offer)
    return picks, findings, build(picks, offer, note, _by_key(doc))


# ── The three calls ──────────────────────────────────────────────────────────


def propose(raw: Any, offer: Offer, note: Note, doc: Mapping[str, Any]) -> Proposal:
    """The list for these picks."""
    picks, findings, built = _built(raw, offer, note, doc)
    if findings or built.findings:
        return Proposal(REFUSED, findings=[*findings, *built.findings])
    if built.needs:
        return Proposal(NEEDS_PLACE, relationship=built.needs[0], headings=built.needs[1])
    answer = _offered(built, _document(built, picks, doc), doc)
    return _without_actions(answer, answer.status)


def _without_actions(answer: Proposal, status: str) -> Proposal:
    return Proposal(status, doc=answer.doc, deliverable=answer.deliverable, numbers=answer.numbers,
                    reasons=answer.reasons)


def _chosen(words: Sequence[str], doc: Mapping[str, Any]) -> Tuple[Dict[int, str], List[dict]]:
    """``({number: choice}, findings)`` for words like ``4=drop``, checked against the list as shown."""
    items = {item["number"]: item for item in doc["items"]}
    chosen: Dict[int, str] = {}
    findings = []
    for position, word in enumerate(words, 1):
        match = _CHOICE_RE.fullmatch(word)
        if match is None:
            findings.append(finding("choice-malformed", f"choice {position}"))
            continue
        number, choice = int(match[1]), match[2].lower()
        if number not in items:
            findings.append(finding("number-unknown", str(number)))
        elif choice not in items[number]["choices"]:
            offered = ", ".join(items[number]["choices"])
            findings.append(finding("choice-unknown", str(number), f"this item offers: {offered}" if offered else
                                    "this item is done; there is nothing to choose"))
        elif chosen.setdefault(number, choice) != choice:
            findings.append(finding("number-twice", str(number)))
    return chosen, findings


def choose(words: Sequence[str], raw: Any, offer: Offer, note: Note, doc: Mapping[str, Any]) -> Proposal:
    """The list with other choices. One wrong word, and nothing changes."""
    chosen, findings = _chosen(words, doc)
    if findings:
        return Proposal(REFUSED, findings=findings)
    items = [{**item, "choice": chosen[item["number"]], NAMED: True} if item["number"] in chosen else item
             for item in doc["items"]]
    return propose(raw, offer, note, {**doc, "items": items})


def deliver(raw: Any, offer: Offer, note: Note, doc: Mapping[str, Any]) -> Proposal:
    """Whether what was shown can be written as it is."""
    picks, findings, built = _built(raw, offer, note, doc)
    wrong = [found for found in findings if found["check"] not in MAY_CHANGE]
    if wrong:
        return Proposal(REFUSED, findings=wrong)
    answer = _offered(built, _document(built, picks, doc), doc)
    if answer.status == NOTHING:
        return _without_actions(answer, NOTHING)
    if answer.numbers or not answer.deliverable:
        return _without_actions(answer, CHANGED)
    return Proposal(READY, doc=answer.doc, deliverable=True, actions=answer.actions)
