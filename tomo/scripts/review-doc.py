#!/usr/bin/env python3
# review-doc.py — The review document of /review in the inbox: write it, parse it back, replace or discard it.
# version: 0.12.3
"""The review document of /review: write (Pass 1), parse (Pass 2), replace (start over), discard (spec 045, PRD F4-F6;
spec 047 walk F-R5-2).

After the period was read (the stage ``tomo-tmp/review/<stem>/``, loaded
through ``lib/review_stage.load``, spec 047 T2.4) and the model wrote its proposals
(``proposals.json``), ``write`` checks the proposals against the period
(the groups through ``lib/review_doc``, the sections through
``lib/review_sections``), computes the habits from the tracker values,
builds the "Vault growth" group from the created notes per folder (the
setup's calendar base path) and the read's MOC lists (``lib/review_growth``;
a proposed ``growth`` group is never read),
probes the target note, renders
``<period> Review.md`` and writes it to the inbox through Kado — the only
vault write of Pass 1. The Pass 1 counts and the source-link stems per Tomo
item (``pass1_links``, nothing text-derived) go to ``meta.json`` of the
stem, with a mapping also ``pass1_sections`` ``[{key, count, empty}]``;
the stage content (``lib/review_stage.discard``: all but meta.json and
payloads.json) and ``proposals.json`` are deleted once the document is written (ADR-9). ``parse`` reads the edited document back through Kado and
prints counts and ids only; it writes no file — the document is the source
of truth and Phase 4 reads it fresh. ``replace`` is the confirmed
start-over: it writes a new document over Tomo's own from the files
``write`` kept on ``review-exists``; ``--abort`` discards the stage
content and ``proposals.json`` instead (also the Pass 1 abort after the read).
``discard`` marks an open review document ``tomo.state: discarded`` through
Kado (``lib/review_discard``: one frontmatter read, one merge guarded by its
``modified``), keeps the file, and then deletes the stage content and
``proposals.json`` as ``replace --abort`` does; ``lib/review_state`` no longer
lists the document.

Usage (cwd = instance root):
    python3 scripts/review-doc.py write --stem <period>_review --proposals <json>
        [--run-id R] [--tmp tomo-tmp/review] [--config config/vault-config.yaml]
        [--profiles-dir profiles]
    python3 scripts/review-doc.py parse --stem <period>_review [--doc-path P]
    python3 scripts/review-doc.py replace --stem <period>_review [--confirm | --abort]
        [--proposals <json>] [--run-id R]
    python3 scripts/review-doc.py discard --stem <period>_review [--doc-path P]

Output: one JSON object on stdout, ASCII-escaped.
    write: status written, stem, doc_path, target, target_exists, target_found_elsewhere?,
           counts {group or section key: n}, rejected [{group | section, index, reason}],
           previous? [{kind, name, state, carried, carry_failed?}], not_condensed? [{unit, days}], carry_failed?,
           carried_moved? [{key, to, count}] (each only when non-empty / true), calls
         | status refused, problems [condense-incomplete | proposals-invalid | doc-name-taken | review-exists |
           read-missing | read-stale | read-invalid | setup-missing | setup-invalid | inbox-not-configured |
           sections-changed],
           errors? [pointers, or "<pointer>: <error>" for a section or carried check, or
           "carried-missing (<id>)"]
         | status stopped, stem, target, target_exists, problems [kado-write-failed], error {kind, code?}
           (code: Kado's uppercase error code, e.g. CONFLICT, only when one is parsable),
           conflict? open-unsaved|changed-since-read|name-taken|guard-missing (only when Kado refused the
           write with a conflict), calls
         | status stopped, stem, error {kind kado-unreachable|kado-auth, detail}
    parse: status ok, stem, doc_path, approved, nothing_to_deliver,
           items {group: [{id?, origin tomo|user, kept, edited}]},
           counts {kept, unticked, deleted, added},
           warnings [approved-line-missing | unknown-group | item-outside-group | duplicate-group |
                     frontmatter-broken | section-checkbox-missing],
           section_problems? [{key, restore}], section_counts? {key: {ticked, kept, unticked, added, empty}}
           (both only for a mapped document)
         | status not-found, stem, doc_path?        (no meta.json and no --doc-path, or nothing at the path)
         | status stopped, stem, error {kind kado-unreachable|kado-auth, detail}
    replace: status needs-confirm, stem, doc_path   (neither flag: nothing written, no Kado call)
           | --confirm: as write, with status replaced instead of written
           | --abort: status aborted, stem
    discard: status discarded, stem, doc_path
           | status stopped, stem, doc_path?, reason doc-missing | not-a-review | doc-changed | kado-failed,
             conflict open-unsaved|changed-since-read|name-taken|guard-missing (doc-changed only, always),
             error? {kind, code?} (kado-failed only: the class name, or modified-missing)

Rules:
    The proposals are validated before any Kado call, the section checks
    (unknown-section, duplicate-section, over-cap (<key>), double-placement,
    mark-not-allowed) included, on ``write`` and ``replace --confirm`` alike;
    a read whose section keys are not the configured rows' ids is
    refused ``sections-changed``; a stage without manifest.json (also a
    pre-047 stage of read.json) is ``read-missing``, a stage file whose
    read_id is not the manifest's ``read-stale``, an unreadable or
    malformed one ``read-invalid``. ``write`` and ``replace --confirm`` refuse
    ``condense-incomplete`` while ``condensed.json`` is missing or holds a unit
    ``pending`` or ``retry`` (before the proposals are read); the days of a
    ``failed`` unit (``review_digest.not_condensed`` over ``review_stage.units``)
    are no sources. With a passed carryover, ``review_carried.overflow`` first
    moves the carried items of a full section into the group of their mark
    (``carried_moved``); then the group and section checks run, each carried
    failure an error, and ``review_carried.coverage`` once over the document.
    A ``proposals-invalid`` refusal after a move writes the moved proposals
    back to their file, so every error pointer names an entry of the file as
    it now stands; every other exit leaves the file byte-identical.
    ``carry_failed``: a previous note was found and the carryover did not pass.
    A part lands where its configured row
    says; for a new note the template (or its ``_tomo`` variant) is read and
    a part whose heading it cannot take is marked routed to "Tomo Review"
    (``review_section_set.routed_keys``). The target is the first
    of the period's note paths (flat, then the year subfolder) that exists;
    when neither does, one byName search finds a note of that exact name the
    user moved, and the document targets it there. ``write`` never
    overwrites: a ``<period> Review.md`` that is not Tomo's review document
    gives ``doc-name-taken``, Tomo's own review of the period gives
    ``review-exists`` with its ``doc_path``; only ``replace --confirm``
    writes over it, from the kept stage, and resets ``meta.json``. A refused
    or failed write keeps the stage, ``proposals.json`` and ``meta.json``
    as they were, but for a carried move written back on ``proposals-invalid``.
    ``replace --abort`` deletes the stage content and
    ``proposals.json`` and touches neither the document, ``meta.json`` nor
    ``payloads.json``. ``discard`` takes the path from ``--doc-path`` or the
    ``doc_path`` of ``meta.json`` (neither: ``doc-missing`` without a Kado
    call), writes nothing but the one frontmatter merge, deletes no vault
    file, and clears the stage only once the mark landed; every ``stopped``
    keeps the stage, ``proposals.json`` and ``meta.json`` as they were.
    ``parse`` reads the document at ``--doc-path`` or at the ``doc_path`` of
    ``meta.json`` through ``lib/review_doc_read`` (shared with
    ``review-instructions.py``) and writes nothing; ``edited`` per Tomo item
    is whether its link stems differ from ``pass1_links`` (an id the map
    lacks is never edited). Nothing of a proposal, a daily or the document
    reaches stdout or stderr.

Exit codes:
    0 — output usable (every status)
    1 — unexpected exception; stderr carries the exception class name only
    2 — bad invocation (unknown subcommand or flag, missing argument, a --stem that is
        empty, ".", "..", or carries / or \\ — lib/review_state.safe_stem)

Design notes: docs/tomo/scripts/review-doc.md
"""
from __future__ import annotations

import argparse
import json
import posixpath
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from typing import List, Optional, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from lib import review_carried as rcar  # noqa: E402
from lib import review_config as rc  # noqa: E402
from lib import review_doc as rd  # noqa: E402
from lib import review_delivery as rdl  # noqa: E402
from lib import review_digest as rdg  # noqa: E402
from lib import review_discard as rdisc  # noqa: E402
from lib import review_growth as rgw  # noqa: E402
from lib import review_doc_parse as rdp  # noqa: E402
from lib import review_habits as rh  # noqa: E402
from lib import review_kado_conflict as rkc  # noqa: E402
from lib import review_new_note as rnn  # noqa: E402
from lib import review_section_set as rss  # noqa: E402
from lib import review_sections as rs  # noqa: E402
from lib import review_stage  # noqa: E402
from lib.cli_parser import Parser  # noqa: E402
from lib.kado_client import KadoAuthError, KadoClient, KadoError, KadoNotFoundError  # noqa: E402
from lib.note_io import ConfigError, atomic_write_text, load_vault_config  # noqa: E402
from lib.period import Period, render_name  # noqa: E402
from lib.review_doc_read import doc_path_of, read_review  # noqa: E402
from lib.review_stage_codec import encode  # noqa: E402
from lib.review_state import META_FILE, read_meta, safe_stem  # noqa: E402
from lib.review_vault import Stopped, Vault  # noqa: E402
from lib.run_id import generate as generate_run_id  # noqa: E402

DEFAULT_PROFILES_DIR = SCRIPT_DIR.parent / "profiles"
DEFAULT_TMP = "tomo-tmp/review"
PROPOSALS_FILE = "proposals.json"


class Refused(Exception):
    """``write`` cannot go on; ``problem`` names why, ``extra`` joins the output."""

    def __init__(self, problem: str, **extra):
        super().__init__(problem)
        self.problem = problem
        self.extra = extra


# ---------------------------------------------------------------- Kado probes

def _probe(vault: Vault, path: str) -> bool:
    """Whether ``path`` exists; ``Stopped`` when Kado cannot answer."""
    try:
        vault.client.read_frontmatter(path)
    except KadoNotFoundError:
        return False
    except KadoAuthError as exc:
        raise Stopped("kado-auth", str(exc)) from None
    except KadoError as exc:
        raise Stopped("kado-unreachable", str(exc)) from None
    return True


def find_target(vault: Vault, candidates: List[str], name: str) -> Tuple[str, bool, Optional[str]]:
    """``(target, exists, found_elsewhere)``: the first candidate that exists, else a moved note of that name."""
    for path in candidates:
        if _probe(vault, path):
            return path, True, None
    try:
        hits = vault.client.search_by_name(f"{name}.md")
    except KadoAuthError as exc:
        raise Stopped("kado-auth", str(exc)) from None
    except KadoError as exc:
        raise Stopped("kado-unreachable", str(exc)) from None
    moved = sorted(str(h.get("path")) for h in hits
                   if isinstance(h, dict) and posixpath.basename(str(h.get("path") or "")) == f"{name}.md")
    if moved:
        return moved[0], True, moved[0]
    return candidates[0], False, None


ABSENT, NOT_TOMO, TOMO_REVIEW = "absent", "not-tomo", "tomo-review"


def _read(vault: Vault, path: Optional[str]) -> Optional[str]:
    """The note's text; None when ``path`` is None or nothing is there; ``Stopped`` when Kado cannot answer."""
    if path is None:
        return None
    try:
        content = vault.client.read_note(path).get("content")
    except KadoNotFoundError:
        return None
    except KadoAuthError as exc:
        raise Stopped("kado-auth", str(exc)) from None
    except KadoError as exc:
        raise Stopped("kado-unreachable", str(exc)) from None
    return content if isinstance(content, str) else None


def route_new_note(vault: Vault, setup: rc.ReviewSetup, period_name: str, parts: List[rs.SectionPart]) -> None:
    """Marks the parts a new note's template cannot take as routed to "Tomo Review" (spec 046 F4-AC5)."""
    raw, variant = rdl.template_paths(setup)
    template = rnn.Template(raw=_read(vault, raw), variant=_read(vault, variant))
    routed = set(rss.routed_keys(setup.sections, rnn.template_choice(setup, template)[0], period_name,
                                 setup.off_limits))
    for part in parts:
        part.routed = part.key in routed


def doc_state(vault: Vault, doc_path: str) -> Tuple[str, Optional[int]]:
    """``(state, modified)`` at ``doc_path``: the state ``ABSENT``, ``NOT_TOMO`` (a file that is not Tomo's
    review) or ``TOMO_REVIEW``; ``modified`` the stamp Kado reported (None when absent or not reported)."""
    try:
        found = vault.client.read_frontmatter(doc_path)
    except KadoNotFoundError:
        return ABSENT, None
    except KadoAuthError as exc:
        raise Stopped("kado-auth", str(exc)) from None
    except KadoError as exc:
        raise Stopped("kado-unreachable", str(exc)) from None
    content = found.get("content")
    modified = found.get("modified")
    modified = modified if isinstance(modified, int) and not isinstance(modified, bool) else None
    tomo = content.get("tomo") if isinstance(content, dict) else None
    state = TOMO_REVIEW if isinstance(tomo, dict) and tomo.get("doc_type") == rd.DOC_TYPE else NOT_TOMO
    return state, modified


def write_error(exc: KadoError) -> dict:
    """The stopped write's ``error``: the exception's class name, plus Kado's code when it is a closed
    uppercase token (never the message)."""
    return rkc.error_of(exc)


# ---------------------------------------------------------------- write

def _load_read(stage: Path) -> dict:
    """The period read as ``review_stage.load`` rebuilds it from the stage."""
    try:
        return review_stage.load(stage)
    except review_stage.StageMissing:
        raise Refused("read-missing") from None
    except review_stage.StageStale:
        raise Refused("read-stale") from None
    except review_stage.StageInvalid:
        raise Refused("read-invalid") from None


def _load_condensed(stage: Path) -> dict:
    """The read once every unit is condensed or failed, with ``not_condensed`` [{unit, days}] of the failed ones."""
    read = _load_read(stage)
    condensed = read.get("condensed")
    jobs = (condensed or {}).get("units") or {}
    if not isinstance(condensed, dict) or any((j or {}).get("state") in (rdg.PENDING, rdg.RETRY)
                                              for j in jobs.values()):
        raise Refused("condense-incomplete")
    try:
        read["not_condensed"] = rdg.not_condensed(condensed, review_stage.units(stage))
    except (review_stage.StageMissing, review_stage.StageInvalid, KeyError, TypeError):
        raise Refused("read-invalid") from None
    except review_stage.StageStale:
        raise Refused("read-stale") from None
    return read


def _carry_failed(read: dict) -> bool:
    """A previous note was found and the carryover did not pass (pending, retry or failed)."""
    found = any((row or {}).get("state") == "found" for row in read.get("previous") or [])
    state = ((read.get("condensed") or {}).get("carryover") or {}).get("state")
    return found and state != rdg.PASSED


def _drop_stage_content(stage: Path, proposals_path: Path) -> None:
    review_stage.discard(stage)
    proposals_path.unlink(missing_ok=True)


def _setup(args: argparse.Namespace, kind: str, today: date) -> Tuple[dict, rc.ReviewSetup]:
    try:
        config = load_vault_config(args.config)
    except ConfigError:
        config = {}
    profile = rc.load_profile(Path(args.profiles_dir), config)
    try:
        setup = rc.review_setup(config, profile, kind, today=today)
    except rc.SetupInvalid as invalid:
        raise Refused("setup-invalid", errors=invalid.pointers) from None
    except ValueError:
        raise Refused("read-invalid") from None
    if setup is None:
        raise Refused("setup-missing")
    return config, setup


def _write_meta(stage: Path, inp: rd.DocInput, counts: dict, doc_path: str, text: str) -> None:
    meta = {
        "stem": inp.stem, "period": inp.period_name, "kind": inp.kind, "doc_path": doc_path,
        "target": inp.target, "target_exists": inp.target_exists,
        "mode": "insert" if inp.target_exists else "new-note", "run_id": inp.run_id,
        "generated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "pass1_counts": counts, "pass1_links": rdp.link_stems(text),
        "steps_done": [], "failed_step": "", "withdrawn": False,
    }
    if inp.sections is not None:
        meta["pass1_sections"] = [{"key": p.key, "count": counts[p.key], "empty": p.empty} for p in inp.sections]
    atomic_write_text(stage / META_FILE, json.dumps(meta, ensure_ascii=True, indent=2) + "\n")


def _resolve(args: argparse.Namespace, read: dict) -> Tuple[dict, rc.ReviewSetup, Period, str]:
    """``(config, setup, period, doc_path)`` of the stem's read (loaded from the stage), without a Kado call."""
    kind = str((read.get("period") or {}).get("kind"))
    config, setup = _setup(args, kind, args.today)
    try:
        period = rd.period_of(read, setup.rule)
    except rd.ReadInvalid:
        raise Refused("read-invalid") from None
    try:
        doc_path = setup.inbox_path(rd.doc_name(period.name))
    except rc.UnsafePath:
        raise Refused("inbox-not-configured") from None
    return config, setup, period, doc_path


def render_and_write(args: argparse.Namespace, *, allow_overwrite_review: bool) -> dict:
    """Check, render and write the document; over Tomo's own review only when the flag says so."""
    stage = Path(args.tmp) / args.stem
    read = _load_condensed(stage)
    proposals_path = Path(args.proposals) if args.proposals else stage / PROPOSALS_FILE
    proposals, problems = rd.load_proposals(proposals_path)
    if proposals is None:
        raise Refused("proposals-invalid", errors=problems)
    config, setup, period, doc_path = _resolve(args, read)

    carryover = read.get("carryover")
    defs = rs.definitions(read)
    moved: List[dict] = []
    if carryover is not None:
        proposals, moved = rcar.overflow(proposals, defs or {}, carryover)
    accepted, rejected, errors = rd.check_items(proposals, read)
    sections = rs.check(proposals, read)
    errors = sections.errors + errors + rcar.coverage(proposals, carryover)
    if errors:
        if moved:
            atomic_write_text(proposals_path, encode(proposals))
        raise Refused("proposals-invalid", errors=errors)
    try:
        parts = rs.parts(defs or {}, setup.sections, sections.accepted)
    except rs.SectionsChanged:
        raise Refused("sections-changed") from None
    habits = rh.habits(rh.tracker_defs(config), read.get("days") or [], period.days(), setup.language)
    accepted[rd.HABITS] = [{"text": item["text"], "links": []} for item in habits]
    accepted[rd.GROWTH] = rgw.group(read, setup.language, setup.calendar_base)

    vault = Vault(KadoClient)
    target, exists, elsewhere = find_target(vault, period.note_paths(setup.folder, setup.format),
                                            render_name(period, setup.format))
    if defs is not None and not exists:
        route_new_note(vault, setup, period.name, parts)
    result = {"stem": args.stem, "doc_path": doc_path, "target": target, "target_exists": exists}
    if elsewhere:
        result["target_found_elsewhere"] = elsewhere
    state, modified = doc_state(vault, doc_path)
    if state == NOT_TOMO:
        return {"status": "refused", **result, "problems": ["doc-name-taken"]}
    if state == TOMO_REVIEW and not allow_overwrite_review:
        return {"status": "refused", **result, "problems": ["review-exists"]}

    inp = rd.DocInput(
        period_name=period.name, kind=period.kind, language=setup.language, stem=args.stem,
        run_id=args.run_id or generate_run_id(), target=target, target_exists=exists,
        target_found_elsewhere=elsewhere, anchor=setup.anchor, placement=setup.placement,
        not_read=[str(p) for p in read.get("not_read") or []],
        partly_read=[str(d.get("date")) for d in read.get("days") or [] if d.get("partly_read")],
        month_groups=any(g in accepted for g in rd.CHILD_GROUPS.get(period.kind, ())), groups=accepted,
        sections=parts if defs is not None else None, review_heading=setup.heading,
        previous=rd.previous_rows(read, accepted, sections.accepted), not_condensed=read["not_condensed"],
        carry_failed=_carry_failed(read),
    )
    text, counts = rd.render_document(inp)
    try:
        vault.client.write_note(doc_path, text, expected_modified=modified if state == TOMO_REVIEW else None)
    except KadoError as exc:
        return {"status": "stopped", "stem": args.stem, "target": target, "target_exists": exists,
                "problems": ["kado-write-failed"], "error": write_error(exc), **rkc.conflict_of(exc),
                "calls": vault.client.call_count}
    _write_meta(stage, inp, counts, doc_path, text)
    _drop_stage_content(stage, proposals_path)
    return {"status": "written", **result, "counts": counts, "rejected": rejected + sections.rejected,
            **_top_facts(inp, moved), "calls": vault.client.call_count}


def _top_facts(inp: rd.DocInput, moved: List[dict]) -> dict:
    """The new ``written`` keys, each only when it has something to say (spec 046's result stays as it was)."""
    facts = {"previous": [{k: row[k] for k in ("kind", "name", "state", "carried", "carry_failed") if k in row}
                          for row in inp.previous],
             "not_condensed": inp.not_condensed, "carry_failed": inp.carry_failed, "carried_moved": moved}
    return {key: value for key, value in facts.items() if value}


def write_document(args: argparse.Namespace) -> dict:
    """The ``write`` subcommand: never over Tomo's own review document."""
    return render_and_write(args, allow_overwrite_review=False)


# ---------------------------------------------------------------- parse

def parse_document(args: argparse.Namespace) -> dict:
    """The ``parse`` subcommand: the edited document → counts and ids on stdout, nothing written."""
    meta = read_meta(Path(args.tmp), args.stem)
    doc_path = doc_path_of(meta, args.doc_path)
    if doc_path is None:
        return {"status": "not-found", "stem": args.stem}
    _, read = read_review(Vault(KadoClient), args.stem, meta, args.doc_path, foreign=True)
    if read is None:
        return {"status": "not-found", "stem": args.stem, "doc_path": doc_path}
    parsed = read.parsed
    out = {"status": "ok", "stem": args.stem, "doc_path": doc_path, "approved": parsed.approved,
           "nothing_to_deliver": parsed.nothing_to_deliver(), "items": parsed.public_items(),
           "counts": parsed.counts(), "warnings": parsed.warnings}
    if parsed.sections:                         # a mapped document only: spec 045's output stays as it was
        out["section_problems"] = [problem.public() for problem in parsed.section_problems]
        out["section_counts"] = parsed.section_counts()
    return out


# ---------------------------------------------------------------- replace

def replace_document(args: argparse.Namespace) -> dict:
    """The ``replace`` subcommand: ask (``needs-confirm``), start over (``--confirm``) or give up (``--abort``)."""
    stage = Path(args.tmp) / args.stem
    if args.abort:
        _drop_stage_content(stage, stage / PROPOSALS_FILE)
        return {"status": "aborted", "stem": args.stem}
    if not args.confirm:
        _, _, _, doc_path = _resolve(args, _load_read(stage))
        return {"status": "needs-confirm", "stem": args.stem, "doc_path": doc_path}
    result = render_and_write(args, allow_overwrite_review=True)
    if result.get("status") == "written":
        result["status"] = "replaced"
    return result


# ---------------------------------------------------------------- discard

def discard_document(args: argparse.Namespace) -> dict:
    """The ``discard`` subcommand: mark the open document discarded, keep the file, then clear the stage."""
    stage = Path(args.tmp) / args.stem
    doc_path = doc_path_of(read_meta(Path(args.tmp), args.stem), args.doc_path)
    if doc_path is None:
        return {"status": "stopped", "stem": args.stem, "reason": rdisc.DOC_MISSING}
    try:
        client = KadoClient()
    except KadoError as exc:
        return {"status": "stopped", "stem": args.stem, "doc_path": doc_path, "reason": rdisc.KADO_FAILED,
                "error": rkc.error_of(exc)}
    stop = rdisc.discard(client, doc_path)
    if stop is not None:
        return {"status": "stopped", "stem": args.stem, "doc_path": doc_path, **stop}
    _drop_stage_content(stage, stage / PROPOSALS_FILE)
    return {"status": "discarded", "stem": args.stem, "doc_path": doc_path}


# ---------------------------------------------------------------- main

def _date_arg(text: str) -> date:
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise argparse.ArgumentTypeError("expected YYYY-MM-DD") from None


def _stem_arg(text: str) -> str:
    if not safe_stem(text):
        raise argparse.ArgumentTypeError("expected a plain stem like 2026-W13_review (not empty, . or .., no / or \\)")
    return text


def build_parser() -> argparse.ArgumentParser:
    p = Parser(description="The review document of /review: write, parse, replace or discard it.")
    p.add_argument("--config", default="config/vault-config.yaml", help="vault-config.yaml path")
    p.add_argument("--profiles-dir", default=str(DEFAULT_PROFILES_DIR), help="framework profiles directory")
    p.add_argument("--tmp", default=DEFAULT_TMP, help="Where tomo-tmp/review/<stem>/ lives")
    sub = p.add_subparsers(dest="command", required=True)

    w = sub.add_parser("write", help="Check the proposals, render the document and write it to the inbox")
    w.add_argument("--stem", required=True, type=_stem_arg, help="<period>_review, the tomo-tmp/review/ folder")
    w.add_argument("--proposals", required=True, help="The model's proposals.json")
    w.add_argument("--run-id", help="Run id for the document's tomo: block (default: a fresh one)")
    w.add_argument("--today", type=_date_arg, default=date.today(), help=argparse.SUPPRESS)

    r = sub.add_parser("parse", help="Read the edited document back: counts and ids on stdout, nothing written")
    r.add_argument("--stem", required=True, type=_stem_arg, help="<period>_review, the tomo-tmp/review/ folder")
    r.add_argument("--doc-path", help="The document's vault path (default: doc_path of meta.json)")

    x = sub.add_parser("replace", help="Start over: write a new document over Tomo's own (asks without --confirm)")
    x.add_argument("--stem", required=True, type=_stem_arg, help="<period>_review, the tomo-tmp/review/ folder")
    choice = x.add_mutually_exclusive_group()
    choice.add_argument("--confirm", action="store_true", help="The user confirmed: replace the document")
    choice.add_argument("--abort", action="store_true", help="The user declined: delete the stage content and proposals.json")
    x.add_argument("--proposals", help="The kept proposals.json (default: the stage copy)")
    x.add_argument("--run-id", help="Run id for the new document's tomo: block (default: a fresh one)")
    x.add_argument("--today", type=_date_arg, default=date.today(), help=argparse.SUPPRESS)

    d = sub.add_parser("discard", help="Mark an open review document discarded (the file stays), then clear the stage")
    d.add_argument("--stem", required=True, type=_stem_arg, help="<period>_review, the tomo-tmp/review/ folder")
    d.add_argument("--doc-path", help="The document's vault path (default: doc_path of meta.json)")
    return p


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        try:
            commands = {"write": write_document, "parse": parse_document, "replace": replace_document,
                        "discard": discard_document}
            result = commands[args.command](args)
        except Refused as refused:
            result = {"status": "refused", "stem": args.stem, "problems": [refused.problem], **refused.extra}
        except Stopped as stop:
            result = {"status": "stopped", "stem": args.stem, "error": {"kind": stop.kind, "detail": stop.detail}}
    except Exception as exc:  # noqa: BLE001 — the contract: class name only, exit 1
        print(type(exc).__name__, file=sys.stderr)
        return 1
    sys.stdout.write(json.dumps(result, ensure_ascii=True) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
