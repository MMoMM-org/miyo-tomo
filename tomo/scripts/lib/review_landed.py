# review_landed.py — what of a delivered review is in the periodic note already, so that nothing is written twice.
# version: 0.2.0
"""Answers, for a delivery that ran to its end, what of it reached the user's note (spec 052 T5.0).

A set that Hashi refused is deleted by the user, and so is one that was applied. Only the note tells them apart, so
every delivery records in ``meta.json`` which blocks it sends (``remember``: section keys and hashes, no text), and
``landed`` looks for all of them in the target note. A delivery from before this record is compared with the text its
review document gives today; what cannot be built from the document alone counts as not found.

The answer errs to one side: "landed" is only said when every block is there unchanged. A wrong "not landed" costs
the user one question, a wrong "landed" would cost them their approved review.

``finished`` is the same question per block, for the delivery that follows: a block is not sent again when the note
holds its text, or when an earlier set applied or dropped it. That is recorded before the set is written over
(``carry_over``, ``settle``), because the user may remove the block or the set later. ``own_note`` recognises the new note a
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

# meta.json: the blocks of the last delivery and those finished by any, section key -> hash; hashes of the staged note
BLOCKS, FINISHED, NOTES = "delivered_blocks", "finished_blocks", "delivered_notes"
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

def carry_over(meta: dict, set_json: Optional[dict]) -> None:
    """Record the blocks ``set_json`` applied or dropped, before the next set is written over it. One hash per
    section, the last one: a text the user went back to is not finished because it once was."""
    done = [a for a in actions_of(set_json) or [] if is_finished(a) and a.get("action") in rdl.BLOCK_ACTIONS]
    try:
        _finish(meta, {_key(marker): _hash(lines) for _, marker, lines in rbe.delivered({"actions": done}, "")})
    except (KeyError, TypeError, AttributeError):
        pass                      # a set somebody rewrote by hand: only the note counts


def settle(meta: dict, plans: Sequence[rsp.SectionPlan]) -> None:
    """Record the planned blocks that turned out finished, also those only the note tells of: the user may remove
    one later."""
    _finish(meta, {_key(p.start_marker): _hash(p.lines) for p in plans if p.mode == rsp.DONE})


def _finish(meta: dict, blocks: Dict[str, Optional[str]]) -> None:
    earlier = meta.get(FINISHED) if isinstance(meta.get(FINISHED), dict) else {}
    meta[FINISHED] = {**earlier, **{key: value for key, value in blocks.items() if value is not None}}


def finished(meta: dict, note_text: Optional[str]) -> Finished:
    """Whether a planned block needs no action: the note holds exactly it, or it is what an earlier set of this review
    applied or dropped last (``carry_over``, ``settle``)."""
    here, decided = _hashes(rbe.blocks_in(note_text or "")), meta.get(FINISHED) or {}

    def answer(marker: str, lines: Sequence[str]) -> bool:
        value = _hash(lines)
        return value is not None and (value in here.get(marker.rstrip(rht.JS_WS), ()) or decided.get(_key(marker)) == value)
    return answer


def nothing_finished(marker: str, lines: Sequence[str]) -> bool:
    """The answer for a first delivery: every block is sent."""
    return False
