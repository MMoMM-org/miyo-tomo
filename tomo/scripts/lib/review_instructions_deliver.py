# review_instructions_deliver.py — the write side of review-instructions deliver: steps, resume, document mark.
# version: 0.7.0
"""Delivery of one ``Run`` (split out of ``review-instructions.py`` at spec 046 T6.4, constitution L2 file size).

``deliver_run`` decides between the resume with stored payloads, a refusal and a fresh delivery, then
``write_steps`` uploads the undone steps in order through ``lib/staged_delivery`` and marks the document last.
The set this delivery landed itself, but could not record, is recognised first (``_landed_already``): whatever Hashi
wrote into it since, it is never written again. A stored set without the hash of a block it replaces is built again
instead of uploaded (``_lacks_block_hash``). A set written over an earlier run's set goes through ``_overwrite_step``.
A step Kado refused with a conflict stops with the conflict's name (``review_kado_conflict.conflict_name``) on
``DeliveryStop.reason``, printed as ``conflict``. Which blocks the set lands is recorded before the first step
(``review_landed.remember``); a review delivered again replaces the new note it staged itself (``_replace_own_note``). A set Hashi would refuse raises ``set_check.SetRefused`` before
anything is written or stored. Once every step landed, the uploaded blocks are remembered (``review_block_edits``). The Kado client is the run's (``run.vault.client``); nothing here constructs one.

Design notes: docs/tomo/scripts/lib/review_instructions_deliver.md
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Dict, Optional

from lib import review_actions as ra
from lib import review_block_edits as rbe
from lib import review_delivery as rdl
from lib import review_doc as rd
from lib import review_kado_conflict as rkc
from lib import review_landed as rl
from lib import review_state as rs
from lib import set_check
from lib.kado_client import KadoError, KadoNotFoundError
from lib.landed_set import actions_of, without_hashi_marks
from lib.review_doc_parse import APPROVED_MISSING
from lib.review_instructions_run import SET_REPLACED, Run
from lib.staged_delivery import DeliveryStop, StagedDelivery

SCRIPT = "review-instructions"
NEXT = "hashi-or-by-hand"
DOC_CHANGED, KADO_WRITE_FAILED, NAME_TAKEN = "doc-changed", "kado-write-failed", "name-taken"


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _named(stop: DeliveryStop, exc: Optional[BaseException]) -> DeliveryStop:
    """``stop`` with the conflict's name as its reason when ``exc`` is a conflict Kado refused the step with."""
    if isinstance(exc, KadoError) and rkc.is_conflict(exc):
        stop.reason = rkc.conflict_name(exc)
    return stop


def _mark_document(run: Run, delivery: StagedDelivery) -> None:
    """The last step: one guarded write of the marked document, unless it already carries the mark."""
    if rdl.DOC_MARK in run.meta.steps_done:
        return
    language = run.setup.language
    if rd.is_delivered(run.read.text, language):
        delivery.record(rdl.DOC_MARK)
        return
    marked = rd.mark_delivered(run.read.text, language, _utc_now())
    delivery.mark_in_flight(rdl.DOC_MARK)
    try:
        run.vault.client.write_note(run.read.doc_path, marked, expected_modified=run.read.modified)
    except KadoError as exc:
        stop = _named(delivery.fail(rdl.DOC_MARK, exc), exc)
        if rkc.is_conflict(exc):
            stop.status = DOC_CHANGED
        raise stop from exc
    delivery.record(rdl.DOC_MARK)


def _landed_already(run: Run, set_doc: dict) -> bool:
    """Whether the set at the path is the one this delivery writes, what Hashi wrote into it since aside."""
    return run.held is not None and without_hashi_marks(run.held.data) == without_hashi_marks(set_doc)


def _check_set(run: Run, set_doc: dict) -> None:
    """Raise when Hashi would refuse a set that still has to be written. One that landed is only finished."""
    if rdl.SET_JSON not in run.meta.steps_done and not _landed_already(run, set_doc):
        set_check.require_deliverable(set_doc, SCRIPT)


def _overwrite_step(run: Run, delivery: StagedDelivery, step: str, payload: str) -> None:
    """A set step written over the set of an earlier run: the set JSON under the ``modified`` the probe read, the
    MD under its own ``modified`` read just before it (none when absent). Recorded like an uploaded step."""
    path = delivery.targets[step]
    delivery.mark_in_flight(step)
    try:
        if step == rdl.SET_JSON:
            run.vault.client.write_file(path, payload.encode("utf-8"),
                                        expected_modified=run.held.modified if run.held is not None else None)
        else:
            run.vault.client.write_note(path, payload, expected_modified=rs.md_modified(run.vault, path))
    except KadoError as exc:
        raise _named(delivery.fail(step, exc), exc) from exc
    delivery.record(step)


def _replace_own_note(run: Run, delivery: StagedDelivery, payload: str) -> bool:
    """Write the new note over the one an earlier delivery of this review staged and the user left unchanged. False
    when there is none: the usual step decides."""
    path = delivery.targets[rdl.NOTE]
    try:
        staged = run.vault.client.read_note(path)
        text = staged.get("content")
        if not isinstance(text, str) or text == payload or not rl.own_note(run.meta.data, text):
            return False
        delivery.mark_in_flight(rdl.NOTE)
        run.vault.client.write_note(path, payload, expected_modified=staged.get("modified"))
    except KadoNotFoundError:
        return False
    except KadoError as exc:
        raise _named(delivery.fail(rdl.NOTE, exc), exc) from exc
    delivery.record(rdl.NOTE)
    return True


def _deliver_step(delivery: StagedDelivery, step: str, payload: str) -> None:
    """``StagedDelivery.deliver_step``; its stop carries the name of the conflict it was raised from."""
    try:
        delivery.deliver_step(step, payload)
    except DeliveryStop as stop:
        raise _named(stop, stop.__cause__)


def _stop_output(run: Run, stop: DeliveryStop, paths: Dict[str, str]) -> dict:
    if stop.status == "exists":
        if not run.meta.started():
            rdl.remove_payloads(run.stage)                 # nothing began: a fresh delivery builds them again
        return {"status": "refused", "stem": run.stem, "problems": [NAME_TAKEN], "exists_path": stop.exists_path,
                "step": stop.step}
    stopped = {"status": "stopped", "stem": run.stem, "step": stop.step, "failed_step": run.meta.failed_step,
               "paths": rdl.public_paths(paths), "problems": [KADO_WRITE_FAILED]}
    if stop.status == DOC_CHANGED:
        stopped["problems"] = [DOC_CHANGED]
    if stop.reason is not None:
        stopped["conflict"] = stop.reason
    return stopped


def write_steps(run: Run, paths: Dict[str, str], payloads: Dict[str, str], set_doc: dict, replaces_set: bool,
                resumed: bool) -> dict:
    """Upload the undone steps of ``payloads`` in order, then mark the document; the output of the run."""
    rl.remember(run.meta.data, set_doc, payloads.get(rdl.NOTE, ""))    # saved with the first step
    delivery = StagedDelivery(run.vault.client, rdl.STEPS, paths, run.meta,
                              lambda: rdl.save_meta(run.stage, run.meta), script=SCRIPT)
    try:
        for step in (rdl.NOTE, rdl.SET_JSON, rdl.SET_MD):
            if step not in paths or step in run.meta.steps_done:
                continue
            if step == rdl.SET_JSON and _landed_already(run, set_doc):
                delivery.record(step)
            elif replaces_set and step != rdl.NOTE:
                _overwrite_step(run, delivery, step, payloads[step])
            elif step == rdl.NOTE and run.meta.built_again() and _replace_own_note(run, delivery, payloads[step]):
                continue
            else:
                _deliver_step(delivery, step, payloads[step])
        _mark_document(run, delivery)
    except DeliveryStop as stop:
        return _stop_output(run, stop, paths)
    rbe.remember(run.block_log, set_doc, payloads.get(rdl.NOTE, ""))
    rdl.remove_payloads(run.stage)
    out = run.output(section=False, status="resumed" if resumed else "delivered", step="",
                     paths=rdl.public_paths(paths), next=NEXT)
    return rdl.report_delivered_plan(run.meta, out) if resumed else out


def _approval_problem(run: Run) -> Optional[str]:
    """Why the document no longer approves what was stored: its Approved line unreadable or unticked."""
    review = run.read.parsed.approved_review()
    if APPROVED_MISSING in review["warnings"]:
        return APPROVED_MISSING
    return None if review["approved"] else ra.NOT_APPROVED


def _lacks_block_hash(meta: rdl.ReviewMeta, payloads: Dict[str, str]) -> bool:
    """Whether the stored set still has to land but replaces a block without its hash (stored by an older Tomo):
    Hashi would refuse the whole set, and which lines that attempt read is not on record."""
    return rdl.SET_JSON not in meta.steps_done and any(
        a.get("action") == "replace_between_markers" and "expected_block_sha256" not in a
        for a in actions_of(json.loads(payloads[rdl.SET_JSON])) or [])


def _resume_stored(run: Run, paths: Dict[str, str], payloads: Dict[str, str]) -> dict:
    """An open delivery resumed with the payloads its first attempt stored: the rebuilt plan's problems and the
    resume refusals do not apply, the stored texts are uploaded unchanged."""
    approval = _approval_problem(run)
    if approval is not None:
        return {"status": "refused", "stem": run.stem, "problems": [approval], "notices": []}
    replaces_set = (run.meta.data.get(SET_REPLACED) is True
                    or (run.held is not None and rs.may_be_overwritten(run.held.data)))
    run.problems, run.notices = [], []
    set_doc = json.loads(payloads[rdl.SET_JSON])
    _check_set(run, set_doc)
    return write_steps(run, paths, payloads, set_doc, replaces_set, resumed=True)


def _refusal_output(run: Run) -> Optional[dict]:
    refusal = (rdl.resume_refusal(run.meta, run.plan, run.problems, run.anchor_picked, bool(run.choices))
               if run.meta.started() else None)
    if refusal is not None:
        out = {"status": "refused", "stem": run.stem, "problems": [refusal], "notices": run.notices}
        if refusal == rdl.ANCHOR_NEEDED:
            out["headings"] = run.pick_headings
        return out
    if run.problems:
        return {"status": "refused", "stem": run.stem, "problems": run.problems, "notices": run.notices,
                **run.sections(lines=False)}
    return None


def deliver_run(run: Run) -> dict:
    """The output of ``deliver`` for a loaded run."""
    stored = rdl.read_payloads(run.stage, run.meta) if rdl.delivery_open(run.meta, run.problems) else None
    outdated = stored is not None and _lacks_block_hash(run.meta, stored[1])
    if stored is not None and not outdated:
        return _resume_stored(run, *stored)
    refused = _refusal_output(run)
    if refused is not None:
        return refused
    paths = rdl.delivery_paths(run.paths, run.plan)
    set_doc = ra.build_review_instruction_set(run.plan, stem=run.stem, generated=run.meta.generated,
                                              profile=run.profile)
    _check_set(run, set_doc)
    payloads = {rdl.SET_JSON: json.dumps(set_doc, indent=2, ensure_ascii=False) + "\n",
                rdl.SET_MD: rdl.set_md(run.plan, run.meta, run.profile, run.setup.inbox)}
    if rdl.NOTE in paths:
        payloads[rdl.NOTE] = run.plan.note_text or ""
    resumed = run.meta.started()
    if run.replaces_set:
        run.meta.data[SET_REPLACED] = True                     # persisted with the first step's in-flight mark
    if not resumed:                                            # the plan and payloads this run writes, stored the same way
        run.meta.data[rdl.DELIVERED_PLAN] = rdl.plan_record(run.plan, run.setup.anchor, run.anchor_picked,
                                                            bool(run.choices))
    if not resumed or outdated:
        rdl.save_payloads(run.stage, paths, payloads)
    return write_steps(run, paths, payloads, set_doc, run.replaces_set, resumed)
