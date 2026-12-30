# review_landed.py — what of a delivered review is in the periodic note already, so that nothing is written twice.
# version: 0.1.0
"""Answers, for a delivery that ran to its end, what of it reached the user's note (spec 052 T5.0).

A set that Hashi refused is deleted by the user, and so is one that was applied. Only the note tells them apart, so
every delivery records in ``meta.json`` which blocks it sends (``remember``: section keys and hashes, no text), and
``landed`` looks for all of them in the target note. A delivery from before this record is compared with the text its
review document gives today; what cannot be built from the document alone counts as not found.

The answer errs to one side: "landed" is only said when every block is there unchanged. A wrong "not landed" costs
the user one question, a wrong "landed" would cost them their approved review.

``finished`` is the same question per block, for the delivery that follows: a block is not sent again when the note
holds its text, or when the set at the path carries it as applied or dropped. ``own_note`` recognises the new note a
delivery staged in the inbox, so that only an unchanged one is replaced.

Kado is only read. No clock, no file I/O.

Design notes: docs/tomo/scripts/lib/review_landed.md
"""
from __future__ import annotations

import hashlib
import re
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Set, Tuple

from lib import review_actions as ra
from lib import review_block_edits as rbe
from lib import review_delivery as rdl
from lib import review_hashi_text as rht
from lib import review_section_plan as rsp
from lib import review_target_read as rtr
from lib.guard_text import block_sha256
from lib.landed_set import actions_of, is_finished
from lib.review_doc_parse import SECTION_KEY
from lib.review_doc_read import doc_path_of, read_document
from lib.review_vault import Vault

BLOCKS, NOTES = "delivered_blocks", "delivered_notes"     # meta.json: section key -> hash; hashes of the staged note
Finished = Callable[[str, Sequence[str]], bool]           # (start marker, lines) -> whether it is not sent again

_SECTION = re.compile(r"%% tomo:(\S+) ")
_REVIEW = "review"                                         # the key of "Tomo Review", which has no row


def _key(marker: str) -> str:
    section = _SECTION.match(marker)
    return section[1] if section else _REVIEW


def _marker(key: str, period: str) -> str:
    return rht.marker_line(period) if key == _REVIEW else rsp.start_marker(key, period)


def _hash(lines: Sequence[str]) -> Optional[str]:
    try:
        return block_sha256(lines)
    except UnicodeError:
        return None


def _note_hash(text: str) -> str:
    return hashlib.sha256(text.removesuffix("\n").encode("utf-8", "surrogatepass")).hexdigest()


def _hashes(blocks: Iterable[Tuple[str, List[str]]]) -> Dict[str, Set[Optional[str]]]:
    out: Dict[str, Set[Optional[str]]] = {}
    for marker, lines in blocks:
        out.setdefault(marker.rstrip(rht.JS_WS), set()).add(_hash(lines))
    return out


# ---------------------------------------------------------------- the record

def remember(meta: dict, set_doc: dict, note_text: str) -> None:
    """Record what the set about to be written lands. The hashes of earlier staged notes stay: a delivery that dies
    before its note is written leaves the earlier one in the inbox."""
    meta[BLOCKS] = {_key(marker): _hash(lines) for _, marker, lines in rbe.delivered(set_doc, note_text)}
    if note_text:
        meta[NOTES] = list(dict.fromkeys([_note_hash(note_text), *_strings(meta.get(NOTES))]))


def _strings(value: object) -> List[str]:
    return [v for v in value if isinstance(v, str)] if isinstance(value, list) else []


def own_note(meta: dict, text: str) -> bool:
    """Whether ``text`` is a new note this review staged, unchanged since."""
    return _note_hash(text) in _strings(meta.get(NOTES))


# ---------------------------------------------------------------- the whole delivery

def landed(vault: Vault, meta: dict) -> bool:
    """Whether the recorded target holds every block of the delivery, unchanged. ``Stopped`` on any Kado failure
    but NOT_FOUND."""
    plan = meta.get(rdl.DELIVERED_PLAN)
    plan = plan if isinstance(plan, dict) else {}
    target = plan.get("target")
    if not isinstance(target, str) or not target:
        return False
    sent = meta.get(BLOCKS) if isinstance(meta.get(BLOCKS), dict) else _from_document(vault, meta, plan)
    if not sent or None in sent.values():
        return False
    text = rtr.note_text(vault, target)
    here = _hashes(rbe.blocks_in(text or ""))
    period = str(meta.get("period") or "")
    return all(value in here.get(_marker(key, period), ()) for key, value in sent.items())


def _from_document(vault: Vault, meta: dict, plan: dict) -> Dict[str, Optional[str]]:
    """The record of a delivery that kept none, from its document as it is now; empty when a text went into
    "Tomo Review" under a heading only the setup knows."""
    path = doc_path_of(meta)
    read = read_document(vault, path, meta) if path else None
    if read is None:
        return {}
    review = read.parsed.approved_review()
    groups = review["groups"]
    sections = plan.get(rdl.SECTIONS)
    modes = {s.get("key"): s.get("mode") for s in sections if isinstance(s, dict)} if isinstance(sections, list) else {}
    out: Dict[str, Optional[str]] = {}
    for key, items in groups.items():
        lines = rsp.block_lines(items)[0] if SECTION_KEY.fullmatch(key) else []
        mode = modes.get(key)
        if not lines or mode in (rsp.KEEP, rsp.SKIP):
            continue
        if mode not in (rsp.INSERT, rsp.REPLACE):
            return {}
        out[key] = _hash(lines)
    labelled = ra.landed_groups(review)[0]
    if labelled and modes.get(rsp.REVIEW_KEY) != rsp.KEEP:
        place = plan.get("place")
        level = place.get("level") if isinstance(place, dict) else None
        if not isinstance(level, int):
            return {}
        body = ra.render_section("", level, str(review.get("period") or ""), labelled)[1]
        out[_REVIEW] = _hash(rbe.without_blank_end(body.split("\n")))
    return out


# ---------------------------------------------------------------- block by block

def finished(set_json: Optional[dict], note_text: Optional[str]) -> Finished:
    """Whether a planned block needs no action: the note holds exactly it, or ``set_json`` applied or dropped it."""
    done = [a for a in actions_of(set_json) or [] if is_finished(a) and a.get("action") in rdl.BLOCK_ACTIONS]
    known = _hashes(rbe.blocks_in(note_text or ""))
    try:
        for marker, hashes in _hashes((m, lines) for _, m, lines in rbe.delivered({"actions": done}, "")).items():
            known.setdefault(marker, set()).update(hashes)
    except (KeyError, TypeError, AttributeError):
        pass                      # a set somebody rewrote by hand: only the note counts
    for hashes in known.values():
        hashes.discard(None)
    return lambda marker, lines: _hash(lines) in known.get(marker.rstrip(rht.JS_WS), ())


def nothing_finished(marker: str, lines: Sequence[str]) -> bool:
    """The answer for a first delivery: every block is sent."""
    return False
