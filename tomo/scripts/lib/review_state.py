# review_state.py — the open-review states of /review and the listing a session start prints.
# version: 0.8.0
"""The one owner of ``/review``'s open-review states (spec 045, SDD Complex Logic; ADR-2, ADR-6).

``STATES`` is the canonical list; ``review_state`` is the only function that
classifies a review document — from its frontmatter, the stem's ``meta.json``,
the set JSON in the inbox and two probe answers — and returns a state, or
None for a review that is not listed (withdrawn); nothing else in Tomo spells
a state. ``stem_state`` is the one probe-and-classify step for a stem: it
reads ``<inbox>/<stem>_instructions.json`` through Kado when the document is
approved, probes the move's source and destination or the insert's target
only when the set waits, and calls ``review_state``; ``review-session.py
start`` (per listed document, through ``open_reviews``) and
``review-instructions.py status`` both go through it. A probe answers
"absent" only on ``KadoNotFoundError``; any other Kado failure stops the run
through ``review_vault.kado_stops``. ``read_set`` is the one reader of the
set JSON — ``review-instructions.py drop`` reads through it too, before it
rewrites the set — and returns the parsed object with the file's
``modified`` (``SetRead``); ``md_modified`` is the readable set's
``modified`` for a guarded overwrite (None when absent, any other Kado
failure raised to the writer). An action is finished when it carries ``applied:
true`` or ``dropped: true`` (the user dropped the change in Hashi, spec 052).
``any_applied`` says whether Hashi applied any action (what ``drop`` refuses on),
``all_finished`` whether every one is finished (at least one action),
``partly_applied`` whether some are applied and some not finished (spec 046
ADR-12), ``may_be_overwritten`` whether a rerun may write over the set of an
earlier run (any applied, or all finished; what
``review_delivery.ReviewMeta.second_set`` takes); ``without_hashi_marks`` is the
set without everything Hashi writes into it (``HASHI_WRITES``), for comparing a
landed set with a rebuilt one; ``is_emptied_set`` whether it is
the set ``drop`` writes (an empty ``actions`` list), the one predicate
``review-instructions.py`` uses to refuse ``set-withdrawn``.

The order implemented (the step numbers are the SDD's, Complex Logic): 2 a withdrawn meta → not
listed; 2/3 an emptied set → not listed when no delivery began (meta absent, no step done or in
flight), ``failed-delivery`` under a begun delivery that meta does not call withdrawn (a drop that
wrote the set but failed before the meta mark; the next ``/review`` offers it again); 3a a present
record that never began a delivery and does not carry ``applied_reported``, over a set whose every
action is finished → ``open`` (the finished set of an earlier run of the period, beside a rerun's
fresh record; the minimal record ``start`` writes for a reported applied review is not one); 3b an
approved document without a set whose record carries ``doc_mark`` → not listed (a complete delivery
whose set the user deleted when it was finished); 3 a begun delivery (``review_delivery.ReviewMeta.started()``)
without ``doc_mark``, or an approved document without a set → ``failed-delivery``; 4 no set →
``open``; 5 a set that is not a readable instruction set → ``delivered``; 6 every action finished
→ ``applied``, also when all are dropped; 6a some actions applied, some not finished (one section failed at Hashi) →
``open``, so a new delivery can write over it; 7 a waiting ``move_note`` whose source and destination
both exist → ``move-refused``; 8 a waiting section action (``SECTION_ACTIONS``) whose target is gone →
``target-missing``; 9
otherwise ``delivered`` (an unreadable set among them). ``open_reviews``
drops an ``applied`` review whose meta carries ``applied_reported`` (the
caller that reported it writes the flag), lists a document whose stem fails
``safe_stem`` under ``skipped_review_docs`` with ``stem-unsafe``, and orders
by period start under the configured week rule and name formats, inferring a
missing ``review_kind`` by parsing the period under them. A document whose
``tomo.state`` is ``DOC_STATE_DISCARDED`` (``review-doc.py discard``) is never
listed and costs no Kado call. Each entry carries
``new_read``: whether ``<meta_root>/<stem>/proposals.json`` exists, a Pass 1
whose document was never written (``review-doc.py`` deletes the file once it
writes the document or aborts the read), and ``read_staged``: whether the stage
holds ``manifest.json`` (``review_stage.MANIFEST``) without ``proposals.json``,
a read after the document was written, interrupted before its proposals.
``new_read`` keeps priority: with ``proposals.json`` present ``read_staged`` is
false. A written document's stage holds only ``meta.json``: both are false.

``safe_stem`` is the one guard for a stem: a plain folder name under
``tomo-tmp/review/``, never empty, ``.``, ``..`` or carrying ``/`` or ``\\``.
``read_meta`` applies it, and ``review-read.py`` / ``review-doc.py`` call it
from their ``--stem`` argparse types.

Design notes: docs/tomo/scripts/lib/review_state.md
"""
from __future__ import annotations

import base64
import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

from lib import review_delivery as rdl
from lib.kado_client import KadoNotFoundError
from lib.note_meta import META_FILE
from lib.period import DEFAULT_FORMATS, ISO, KINDS, MONTH, QUARTER, WEEK, WeekRule, parse_name
from lib.review_stage import MANIFEST
from lib.review_vault import Vault, kado_stops

OPEN = "open"
FAILED_DELIVERY = "failed-delivery"
DELIVERED = "delivered"
APPLIED = "applied"
MOVE_REFUSED = "move-refused"
TARGET_MISSING = "target-missing"
STATES = (OPEN, FAILED_DELIVERY, DELIVERED, APPLIED, MOVE_REFUSED, TARGET_MISSING)

DOC_STATE_APPROVED = "approved"
DOC_STATE_DISCARDED = "discarded"
STEM_SUFFIX = "_review"
APPLIED_REPORTED = "applied_reported"
STEM_UNSAFE = "stem-unsafe"
MOVE_NOTE = "move_note"
SECTION_ACTIONS = ("insert_under_marker", "replace_section", "replace_between_markers")
_UNSAFE_MARKS = ("/", "\\", "..")
_NOT_A_FOLDER = ("", ".")
HASHI_WRITES = frozenset({"applied", "dropped", "expected_line", "expected_value", "expected_block_sha256",
                          "expected_body_sha256", "expected_section_sha256"})   # what Hashi changes in a landed set
PROPOSALS_FILE = "proposals.json"   # review-doc.py's PROPOSALS_FILE; that script is not importable from lib


# ---------------------------------------------------------------- the stem

def safe_stem(stem: str) -> bool:
    """Whether ``stem`` names a plain folder under the stage root: not empty or whitespace,
    not ``.`` or ``..``, and without ``/``, ``\\`` or ``..`` anywhere."""
    if not isinstance(stem, str) or stem.strip() in _NOT_A_FOLDER:
        return False
    return not any(mark in stem for mark in _UNSAFE_MARKS)


# ---------------------------------------------------------------- the state

def doc_state(doc: dict) -> Optional[str]:
    tomo = doc.get("tomo") if isinstance(doc, dict) else None
    state = tomo.get("state") if isinstance(tomo, dict) else None
    return state if isinstance(state, str) else None


def _record(meta: Optional[dict]) -> rdl.ReviewMeta:
    """The meta as the delivery reads it; a copy, so the adapter's defaults never reach the caller's dict."""
    return rdl.ReviewMeta(dict(meta) if isinstance(meta, dict) else {})


def _actions(set_json: Optional[dict]) -> Optional[List[dict]]:
    """The set's action list; None when the set is not a readable instruction set."""
    actions = set_json.get("actions") if isinstance(set_json, dict) else None
    if not isinstance(actions, list) or not all(isinstance(a, dict) for a in actions):
        return None
    return actions


def _applied(action: dict) -> bool:
    return action.get("applied") is True


def _finished(action: dict) -> bool:
    """Whether Hashi will not touch the action again: applied, or dropped by the user."""
    return _applied(action) or action.get("dropped") is True


def any_applied(set_json: Optional[dict]) -> bool:
    """Whether any action of a readable set carries ``applied: true``; an unreadable set is never applied."""
    return any(_applied(a) for a in _actions(set_json) or [])


def all_finished(set_json: Optional[dict]) -> bool:
    """Whether a readable set holds at least one action and every one is applied or dropped."""
    actions = _actions(set_json)
    return bool(actions) and all(_finished(a) for a in actions)


def partly_applied(set_json: Optional[dict]) -> bool:
    """Whether a readable set holds an applied action and one that is not finished."""
    return any_applied(set_json) and not all_finished(set_json)


def may_be_overwritten(set_json: Optional[dict]) -> bool:
    """Whether a rerun may write over this set of an earlier run: an action is applied, or none waits."""
    return any_applied(set_json) or all_finished(set_json)


def without_hashi_marks(set_json: Optional[dict]) -> Optional[dict]:
    """``set_json`` without the ``HASHI_WRITES`` keys of its actions; None for an unreadable set. The envelope
    stays: ``generated`` tells this run's set from an earlier one with the same actions."""
    actions = _actions(set_json)
    if actions is None:
        return None
    return {**set_json, "actions": [{k: v for k, v in a.items() if k not in HASHI_WRITES} for a in actions]}


def is_emptied_set(set_json: Optional[dict]) -> bool:
    """Whether ``set_json`` is a readable set with an empty ``actions`` list — what ``drop`` writes."""
    return _actions(set_json) == []


def _is_finished_set_of_an_earlier_run(meta: Optional[dict], record: rdl.ReviewMeta, set_json: Optional[dict]) -> bool:
    """Step 3a: a present record that never began and never reported, beside a finished set."""
    return isinstance(meta, dict) and not record.started() and not applied_reported(meta) and all_finished(set_json)


def _is_delivery_without_its_last_step(record: rdl.ReviewMeta, approved_without_set: bool) -> bool:
    """Step 3: a begun delivery short of ``doc_mark``, or an approved document whose set is gone."""
    return (record.started() and rdl.DOC_MARK not in record.steps_done) or approved_without_set


def _is_delivery_complete_and_set_deleted(record: rdl.ReviewMeta, approved_without_set: bool) -> bool:
    """Step 3b: ``doc_mark`` recorded, the document approved, and the finished set deleted."""
    return approved_without_set and rdl.DOC_MARK in record.steps_done


def review_state(doc: dict, meta: Optional[dict], set_json: Optional[dict] = None, *,
                 target_exists: Optional[bool] = None,
                 inbox_copy_exists: Optional[bool] = None) -> Optional[str]:
    """The state of one review, or None for one that is not listed (withdrawn, or a complete
    delivery whose set is gone): ``doc`` is the document's frontmatter, ``meta`` the stem's
    meta.json (None when absent), ``set_json`` the instruction set when it exists in the inbox
    (None when absent); ``target_exists`` and ``inbox_copy_exists`` are the probe answers for
    steps 7 and 8 (None: not probed)."""
    record = _record(meta)
    actions = _actions(set_json)
    # step 2: a withdrawn review is never listed
    if record.withdrawn():
        return None
    # steps 2 and 3: the emptied set is drop's signature: withdrawn when no begun record contradicts it, a drop
    # that wrote the set but not the meta mark under one
    if actions == []:
        return FAILED_DELIVERY if record.started() else None
    # step 3a: a present record that never began and never reported the set, beside a set every action of which is
    # applied or dropped: the finished set of an earlier run of the period (a rerun after replace --confirm writes over
    # it), not this review's. The minimal record start writes for a reported applied review falls through.
    if _is_finished_set_of_an_earlier_run(meta, record, set_json):
        return OPEN
    approved_without_set = doc_state(doc) == DOC_STATE_APPROVED and set_json is None
    # step 3b: a complete delivery whose set the user deleted after applying — finished, not listed
    if _is_delivery_complete_and_set_deleted(record, approved_without_set):
        return None
    # step 3: a begun delivery without its last step, or an approved document whose set is gone
    if _is_delivery_without_its_last_step(record, approved_without_set):
        return FAILED_DELIVERY
    # step 4
    if set_json is None:
        return OPEN
    # step 5: not a readable instruction set
    if actions is None:
        return DELIVERED
    # step 6
    if all_finished(set_json):
        return APPLIED
    # step 6a: a partly applied set (spec 046 ADR-12) — a new delivery writes over it, so it is never stuck
    if partly_applied(set_json):
        return OPEN
    waiting = [a for a in actions if not _finished(a)]
    # step 7: what a refused move leaves behind — the copy still in the inbox beside the target
    if any(a.get("action") == MOVE_NOTE for a in waiting) and target_exists is True and inbox_copy_exists is True:
        return MOVE_REFUSED
    # step 8
    if any(a.get("action") in SECTION_ACTIONS for a in waiting) and target_exists is False:
        return TARGET_MISSING
    # step 9
    return DELIVERED


# ---------------------------------------------------------------- the probes

@dataclass(frozen=True)
class SetRead:
    """The set JSON as read: ``data`` is ``{}`` for a file that is not a JSON object (present,
    unreadable); ``modified`` is the file's stamp for a guarded write back, None when Kado gave none."""
    data: dict
    modified: Optional[int]


def read_set(vault: Vault, path: str) -> Optional[SetRead]:
    """The set JSON at ``path`` with its ``modified``; None only when Kado says NOT_FOUND. Any other
    Kado failure stops the run."""
    with kado_stops():
        try:
            result = vault.client.read_file(path)
        except KadoNotFoundError:
            return None
    result = result if isinstance(result, dict) else {}
    modified = result.get("modified")
    try:
        data = json.loads(base64.b64decode(result.get("content") or "").decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        data = {}
    return SetRead(data if isinstance(data, dict) else {}, modified if isinstance(modified, int) else None)


def md_modified(vault: Vault, path: str) -> Optional[int]:
    """The ``modified`` of the readable set at ``path`` for a guarded overwrite; None on NOT_FOUND (created
    without one) or when Kado gave none. Any other Kado failure is raised to the caller's write."""
    try:
        modified = vault.client.read_frontmatter(path).get("modified")
    except KadoNotFoundError:
        return None
    return modified if isinstance(modified, int) and not isinstance(modified, bool) else None


def _present(vault: Vault, path) -> Optional[bool]:
    """Whether ``path`` answers through Kado: False only on NOT_FOUND, None when the set names no
    path. Any other Kado failure stops the run — a denial is never read as absent."""
    if not isinstance(path, str) or not path:
        return None
    with kado_stops():
        try:
            if path.lower().endswith(".md"):
                vault.client.read_frontmatter(path)
            else:
                vault.client.read_file(path)
        except KadoNotFoundError:
            return False
    return True


def stem_state(vault: Vault, doc: dict, meta: Optional[dict], stem: str, inbox: str) -> Optional[str]:
    """The state of ``stem`` with the probes: the set JSON is read for an approved document,
    the move's source (then its destination, while the source exists) or the insert's target only
    when the set waits. A withdrawn meta returns None before the set is read: a review that is
    never listed costs no Kado call. ``review_vault.Stopped`` on any Kado failure that is not NOT_FOUND;
    ``review_config.UnsafePath`` when ``inbox`` cannot hold a set."""
    if _record(meta).withdrawn():
        return None
    held = read_set(vault, rdl.set_json_path(inbox, stem)) if doc_state(doc) == DOC_STATE_APPROVED else None
    set_json = held.data if held is not None else None
    state = review_state(doc, meta, set_json)
    if state != DELIVERED:
        return state
    action = next((a for a in _actions(set_json) or [] if not _finished(a)), None)
    target_exists = inbox_copy_exists = None
    if action is not None and action.get("action") == MOVE_NOTE:
        inbox_copy_exists = _present(vault, action.get("source"))
        if inbox_copy_exists:
            target_exists = _present(vault, action.get("destination"))
    elif action is not None and action.get("action") in SECTION_ACTIONS:
        target_exists = _present(vault, action.get("target_path"))
    return review_state(doc, meta, set_json, target_exists=target_exists, inbox_copy_exists=inbox_copy_exists)


# ---------------------------------------------------------------- meta.json

def read_meta(root: Path, stem: str) -> Optional[dict]:
    """``<root>/<stem>/meta.json`` as a dict; None when missing, unparsable, not an object or the stem is unsafe."""
    if not safe_stem(stem):
        return None
    path = Path(root) / stem / META_FILE
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def applied_reported(meta: Optional[dict]) -> bool:
    return isinstance(meta, dict) and meta.get(APPLIED_REPORTED) is True


# ---------------------------------------------------------------- the listing

@dataclass(frozen=True)
class OpenReview:
    period: str
    kind: str
    doc_path: str
    stem: str
    state: str
    new_read: bool = False
    read_staged: bool = False

    def to_dict(self) -> Dict[str, object]:
        return {"period": self.period, "kind": self.kind, "doc_path": self.doc_path,
                "stem": self.stem, "state": self.state, "new_read": self.new_read,
                "read_staged": self.read_staged}


def _str(value) -> Optional[str]:
    return value if isinstance(value, str) and value.strip() else None


def _period_start(period: str, kind: str, rule: WeekRule, formats: Dict[str, str]) -> date:
    """The period's first day under ``formats[kind]`` for ordering; ``date.max`` when it does not parse."""
    fmt = formats.get(kind)
    parsed = parse_name(period, fmt, rule) if fmt else None
    return parsed.start if parsed is not None else date.max


def _infer_kind(period: str, rule: WeekRule, formats: Dict[str, str]) -> str:
    """The first kind (week, month, quarter) whose format parses the name; a name no
    format parses keeps the letter guess (W week, Q quarter, else month) so the listing still shows a kind."""
    for kind in KINDS:
        if _period_start(period, kind, rule, formats) != date.max:
            return kind
    upper = period.upper()
    return WEEK if "W" in upper else QUARTER if "Q" in upper else MONTH


def open_reviews(docs: Iterable[Tuple[str, Optional[dict]]], meta_root: Path, vault: Vault, inbox: str, *,
                 rule: WeekRule = ISO,
                 formats: Optional[Dict[str, str]] = None) -> Tuple[List[OpenReview], List[dict]]:
    """``(reviews ordered by period start, skipped)`` over ``(doc_path, frontmatter)`` pairs, each
    classified through ``stem_state`` with ``vault`` and ``inbox``; ``skipped`` names a document
    with unreadable frontmatter, no period or an unsafe stem. A discarded document, a withdrawn review
    and an applied one whose meta says ``applied_reported`` are not listed. ``new_read`` is true when the stem's stage
    under ``meta_root`` holds ``proposals.json``; ``read_staged`` when it holds ``manifest.json`` and no
    ``proposals.json``. ``formats`` are the configured name formats per kind,
    merged over the defaults."""
    formats = dict(DEFAULT_FORMATS, **(formats or {}))
    reviews: List[Tuple[date, OpenReview]] = []
    skipped: List[dict] = []
    for doc_path, doc in docs:
        if not isinstance(doc, dict):
            skipped.append({"doc_path": doc_path, "reason": "frontmatter-unreadable"})
            continue
        period = _str(doc.get("review_period"))
        if period is None:
            skipped.append({"doc_path": doc_path, "reason": "period-missing"})
            continue
        stem = _str(doc.get("review_stem")) or f"{period}{STEM_SUFFIX}"
        if not safe_stem(stem):
            skipped.append({"doc_path": doc_path, "reason": STEM_UNSAFE})
            continue
        if doc_state(doc) == DOC_STATE_DISCARDED:
            continue
        kind = doc.get("review_kind")
        if kind not in KINDS:
            kind = _infer_kind(period, rule, formats)
        meta = read_meta(meta_root, stem)
        state = stem_state(vault, doc, meta, stem, inbox)
        if state is None or (state == APPLIED and applied_reported(meta)):
            continue
        stage = Path(meta_root) / stem
        new_read = (stage / PROPOSALS_FILE).is_file()
        read_staged = not new_read and (stage / MANIFEST).is_file()
        reviews.append((_period_start(period, kind, rule, formats),
                        OpenReview(period, kind, doc_path, stem, state, new_read, read_staged)))
    reviews.sort(key=lambda item: (item[0], item[1].period, item[1].doc_path))
    return [review for _, review in reviews], skipped
