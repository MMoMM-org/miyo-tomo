# connect_items.py — the list the user approves: numbers, choices, and whether it still holds at delivery.
# version: 0.6.2
"""The items of one /connect run, decided without reading Kado (spec 053 T2.4, ADR-2, ADR-6).

    answer = propose(raw, offer, note, doc)          # raw: picks.json; doc: items.json as last shown, {"items": []} first
    answer = choose(["1=replace:1", "4=drop"], raw, offer, note, doc)
    answer = deliver(raw, offer, note, doc)          # offer and note from fresh readings
    findings = wrong_words(["9=drop"], doc)          # what ``choose`` would refuse, told without any reading
    keys = gone_before(doc)                          # of the items shown as related-not-found; ``choose`` leaves them blocked

``Offer`` is described in lib/connect_picks, ``Note`` and the fields of an item in lib/connect_build. All three build
the list anew on one path, keep number and choice of every item that is still the same, and answer a ``Proposal``:

    refused       ``findings`` ({check, item, detail}, see lib/connect_picks); nothing changed
    needs-place   ``relationship`` (parent or peer) and ``headings``: the user names one or "none", it goes to
                  ``place_heading`` of the picks
    nothing       no item is open or blocked; ``reasons`` [{note, item}] say why
    ok            propose and choose: show ``doc``
    changed       deliver: show ``doc`` and ask again
    ready         deliver: write ``actions``, all of them and in this order; only the ids are missing

``doc`` is what to store as items.json; None: keep the old one. ``refused`` and ``needs-place`` have one only from
``choose``, when its words were right but the picks need something first: it holds the choices, and the next ``propose``
goes on with them. Until then ``deliver`` answers ``changed``, because nobody has seen that list. ``doc`` holds
``items`` by number, ``notes``, ``runners_up`` [{name, reason}], and for the next call ``numbers``, ``from_moc`` and
``comment_lost``: a comment in the frontmatter goes with this list, and the view says so.
``deliverable``: some item changes something. ``numbers``: the items that changed something before or do now, and are not
as last shown; one that is gone from the list is among them. ``changed`` without any: choices or a lost comment were not
shown yet, or nothing changes anything.

A ``doc`` of another shape raises the MetaError of lib/connect_meta, which names the problem and never the content.

``deliver`` takes no finding that only says that the vault has changed: that item is then blocked, and ``changed``.
No Kado except through the lookups of ``Note``, no clock, no file I/O.

Design notes: docs/tomo/scripts/lib/connect_items.md
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from lib.connect_build import (
    BLOCKED, DONE, DROP, ENTRY, KEEP, KEPT_PARENT, NAMED, OPEN, PARENT, RELATED, TAG, TAKE, Built, Note, build,
    changes_property, effective,
)
from lib.connect_meta import ITEMS_FILE, MetaError
from lib.connect_picks import MAY_CHANGE, RELATED_NOT_FOUND, Offer, Picks, check, finding, related_key
from lib.property_edit import has_comment
from lib.vault_paths import nfc_lower

REFUSED, NEEDS_PLACE, NOTHING, OK = "refused", "needs-place", "nothing", "ok"
CHANGED, READY = "changed", "ready"

_CHOICE_RE = re.compile(r"\s*([0-9]{1,6})\s*=\s*(\S+)\s*")
# What the user approved. Section and neighbours of the entry may move on (F8-AC3).
_SHOWN = ("state", "cause", "choice", "new", "moc", "basis")
_UNSHOWN = "unshown"                            # in items.json: choices were given that no list has shown yet
_COMMENT_LOST = "comment_lost"                  # in items.json: the list came with the notice on comments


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


# ── items.json as it was stored ──────────────────────────────────────────────


def _is_number(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def _is_text_or_none(value: Any) -> bool:
    return value is None or isinstance(value, str)


def _is_parent_row(row: Any) -> bool:
    return (isinstance(row, dict) and _is_number(row.get("n")) and isinstance(row.get("link"), str)
            and "path" in row and _is_text_or_none(row["path"]))


def _item_problem(item: Any) -> Optional[str]:
    """What is wrong with one stored item, None when every value that is used later can be."""
    if not isinstance(item, dict) or not {*_SHOWN, "key", "kind", "number", "choices"} <= item.keys():
        return "an item is no object with all its keys"
    if item["kind"] not in (PARENT, ENTRY, RELATED, TAG) or item["state"] not in (OPEN, DONE, BLOCKED):
        return "an item has an unknown kind or state"
    if not all(isinstance(text, str) for text in (item["key"], item.get(NAMED, ""))) or not (
            _is_number(item["number"]) and _is_text_or_none(item["moc"])):
        return "an item has a value of the wrong type"
    if item["moc"] is None and item["kind"] in (PARENT, ENTRY):
        return "a parent or an entry has no MOC"
    choices, choice = item["choices"], item["choice"]
    if not isinstance(choices, list) or not all(isinstance(offered, str) for offered in choices):
        return "choices is not a list of texts"
    if choice not in choices if choice is not None else item["state"] == OPEN:
        return "an item has a choice it does not offer"
    if item["kind"] != PARENT:
        return None if {*choices} <= {TAKE, DROP} else "an item has a choice it does not offer"
    parents = item.get("parents")
    return None if isinstance(parents, list) and all(map(_is_parent_row, parents)) else "parents is not a list of parents"


def _problem(doc: Any) -> Optional[str]:
    if not isinstance(doc, dict) or not isinstance(doc.get("items"), list):
        return "items is not a list"
    numbers, from_moc = doc.get("numbers", {}), doc.get("from_moc", {})
    if not isinstance(numbers, dict) or not all(map(_is_number, numbers.values())):
        return "numbers does not hold numbers"
    if not isinstance(from_moc, dict) or not all(isinstance(path, str) for path in from_moc.values()):
        return "from_moc does not hold paths"
    problem = next(filter(None, map(_item_problem, doc["items"])), None)
    if problem:
        return problem
    keys = [item["key"] for item in doc["items"]]
    if len({*keys}) != len(keys) or len({*numbers.values()}) != len(numbers):
        return "a key or a number stands there twice"
    return None if all(numbers.get(item["key"]) == item["number"] for item in doc["items"]) else "numbers and items differ"


def _checked(doc: Any) -> Mapping[str, Any]:
    problem = _problem(doc)
    if problem:
        raise MetaError(f"{ITEMS_FILE} unusable: {problem}")
    return doc


# ── The list ─────────────────────────────────────────────────────────────────


def _by_key(doc: Mapping[str, Any]) -> Dict[str, dict]:
    return {item["key"]: item for item in doc["items"]}


def _document(built: Built, picks: Picks, note: Note, doc: Mapping[str, Any]) -> dict:
    """items.json for what was built. A key keeps its number for the whole run."""
    numbers = dict(doc.get("numbers", {}))
    items = []
    for item in built.items:
        number = numbers.setdefault(item["key"], max(numbers.values(), default=0) + 1)
        items.append({**item, "number": number})
    return {"items": sorted(items, key=lambda item: item["number"]), "notes": built.notes,
            "runners_up": list(picks.runners_up), "numbers": numbers,
            "from_moc": {**doc.get("from_moc", {}), **built.from_moc},
            _COMMENT_LOST: any(map(changes_property, items)) and has_comment(note.text)}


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
    _checked(doc)
    picks, findings = check(raw, offer)
    return picks, findings, build(picks, offer, note, _by_key(doc))


# ── The three calls ──────────────────────────────────────────────────────────


def gone_before(doc: Mapping[str, Any]) -> List[Any]:
    """The keys of the items whose note was not there any more when the list was shown."""
    return [item.get("key") for item in doc["items"] if item.get("cause") == RELATED_NOT_FOUND]


def propose(raw: Any, offer: Offer, note: Note, doc: Mapping[str, Any]) -> Proposal:
    """The list for these picks."""
    return _proposed(raw, offer, note, doc)[0]


def _proposed(raw: Any, offer: Offer, note: Note, doc: Mapping[str, Any],
              known_gone: Sequence[str] = ()) -> Tuple[Proposal, Built]:
    """``propose`` and what it was made from, without a finding for a note the user was already told is gone."""
    picks, findings, built = _built(raw, offer, note, doc)
    told = [pick.at for pick in picks.related if not pick.found and related_key(pick.path) in known_gone]
    findings = [found for found in findings if found["check"] != RELATED_NOT_FOUND or found["item"] not in told]
    if findings or built.findings:
        return Proposal(REFUSED, findings=[*findings, *built.findings]), built
    if built.needs:
        return Proposal(NEEDS_PLACE, relationship=built.needs[0], headings=built.needs[1]), built
    answer = _offered(built, _document(built, picks, note, doc), doc)
    return _without_actions(answer, answer.status), built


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
            state = "done" if items[number]["state"] == DONE else "not possible"
            findings.append(finding("choice-unknown", str(number), f"this item offers: {offered}" if offered else
                                    f"this item is {state}; there is nothing to choose"))
        elif chosen.setdefault(number, choice) != choice:
            findings.append(finding("number-twice", str(number)))
    return chosen, findings


def wrong_words(words: Sequence[str], doc: Mapping[str, Any]) -> List[dict]:
    """The findings about the words alone; with one of them ``choose`` changes nothing."""
    return _chosen(words, _checked(doc))[1]


def _moved_to(entry: Mapping[str, Any], parent: Optional[Mapping[str, Any]]) -> Optional[str]:
    """The value of ``NAMED`` for an entry the user just gave a choice; None when that is for the MOC the entry shows.
    "1 keep, 2 drop" moves the entry and drops it there. ``parent``: the parent item with its choice from this request."""
    if parent is None:
        return None
    keeps, in_chosen = parent["choice"] == KEEP, nfc_lower(entry["moc"]) == nfc_lower(parent["moc"])
    if keeps != in_chosen:
        return None
    return KEPT_PARENT if keeps else parent["moc"]


def _with_choices(items: Sequence[Mapping[str, Any]], chosen: Mapping[int, str]) -> List[dict]:
    """The items with the choices of this request. An entry also says for which MOC, when the request moves it."""
    after = [{**item, "choice": chosen.get(item["number"], item["choice"])} for item in items]
    parent = next((item for item in after if item["kind"] == PARENT), None)
    for item in after:
        if item["kind"] == ENTRY and item["number"] in chosen:
            item.pop(NAMED, None)
            moc = _moved_to(item, parent)
            item.update({} if moc is None else {NAMED: moc})
    return after


def _settled(items: Sequence[Mapping[str, Any]], built: Built) -> List[dict]:
    """The items to keep for the next list. That of a kept parent is known by now, so the entry names its MOC."""
    moc = next((item["moc"] for item in built.items if item["kind"] == ENTRY), None)
    return [{**item, NAMED: moc} if item.get(NAMED) == KEPT_PARENT and moc not in (None, item["moc"]) else dict(item)
            for item in items]


def choose(words: Sequence[str], raw: Any, offer: Offer, note: Note, doc: Mapping[str, Any]) -> Proposal:
    """The list with other choices. One wrong word, and nothing changes."""
    chosen, findings = _chosen(words, _checked(doc))
    if findings:
        return Proposal(REFUSED, findings=findings)
    waiting = {**doc, "items": _with_choices(doc["items"], chosen), _UNSHOWN: True}
    answer, built = _proposed(raw, offer, note, waiting, gone_before(doc))
    if answer.status not in (REFUSED, NEEDS_PLACE):
        return answer
    return replace(answer, doc={**waiting, "items": _settled(waiting["items"], built)})


def deliver(raw: Any, offer: Offer, note: Note, doc: Mapping[str, Any]) -> Proposal:
    """Whether what was shown can be written as it is."""
    picks, findings, built = _built(raw, offer, note, doc)
    wrong = [found for found in findings if found["check"] not in MAY_CHANGE]
    if wrong:
        return Proposal(REFUSED, findings=wrong)
    answer = _offered(built, _document(built, picks, note, doc), doc)
    if answer.status == NOTHING:
        return _without_actions(answer, NOTHING)
    untold = answer.doc[_COMMENT_LOST] and doc.get(_COMMENT_LOST) is not True
    if answer.numbers or not answer.deliverable or doc.get(_UNSHOWN) or untold:
        return _without_actions(answer, CHANGED)
    return Proposal(READY, doc=answer.doc, deliverable=True, actions=answer.actions)
