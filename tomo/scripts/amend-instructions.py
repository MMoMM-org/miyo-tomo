#!/usr/bin/env python3
# version: 0.6.0
"""amend-instructions.py — lifecycle of one /amend draft in tomo-tmp/amend/<stem>/.

The note-amend skill calls this script for every state change of a draft; the
skill itself only writes draft.md. Run from the instance root. Every subcommand
first removes tomo-tmp/amend/view.md and tomo-tmp/note/view.md, so a view left
by an interrupted /note never stands beside this draft.

Subcommands:
  drafts
        Lists the amend stages (never /note stages).
        Output: {status: ok, drafts: [{stem, target, anchor, kind, created,
                 steps_done, failed_step, frozen}], stale: [stem]}
        Exit: 0
  new   --target <vault path .md> --anchor <heading> --kind insert|replace
        [--placement inside|before]
        Checks the target (lib/amend_target.check_new: inbox, templater, replace
        availability without Kado; one full Kado read; the heading as Hashi
        resolves it; /review markers). On ok draws the stem, writes meta.json and
        section.md (the section plus its neighbours); on a refusal nothing.
        --placement: inside by default for an insert, none for a replace.
        Output: {status: ok, stem, target, anchor, level, kind, placement,
                 section_file}
             or {status: refused, problems: [in-inbox | unreadable |
                 anchor-missing | anchor-duplicate | anchor-templater |
                 marked-section | replace-unavailable],
                 headings?: [{text, level}], occurrences?: [{text, level, line}]}
        Exit: 0 ok or refused; 1 Kado transport, auth, rate limit, budget,
              conflict or no Kado configured; 2 bad invocation, config or
              local I/O (no JSON on stdout)
  stage --stem S [--placement inside|before]
        Checks draft.md (lib/hashi_anchor.draft_findings) against section.md;
        no Kado call. A missing draft.md is a blank draft. Records the
        draft's SHA-256 in meta.json. On a pass writes the view
        (lib/amend_set.render_view). --placement changes an insert's placement.
        Output: {status: ok|refused, check: {ok, findings: [{check, status,
                 detail, fix}]}, target, anchor, kind, placement}
        Exit: 0; 2 unknown stem, a placement on a replace, a frozen draft,
              unusable stage
  deliver --stem S [--restem]
        Not frozen: draft.md differs from the one the last stage checked,
        refused with check finding draft-changed, before any Kado call.
        Reads the whole target once: Kado cannot show it, refused
        unreadable; its SHA-256 differs from meta.note_sha256, changed. Not
        frozen: checks the draft against the whole note (a finding: refused
        with check); --restem (not frozen only) then moves the draft to a new
        stem; builds the set and the readable file and stores both in
        payloads.json. Frozen: delivers payloads.json. Then
        lib/staged_delivery writes instructions_json, then instructions_md,
        at the inbox top level, and the stage is removed. Nothing written on
        refused or changed; the stage is kept.
        Output: {status: delivered, instructions_json, instructions_md,
                 target, anchor}
             or {status: delivered, already_applied: true, target, anchor}:
                the action of the set in the inbox is applied or dropped
             or {status: changed, frozen, stem}
             or {status: refused, problems: [unreadable], frozen, stem}
             or {status: refused, check, target, anchor, kind, placement,
                 frozen, stem}
             or {status: failed, step: kado_config|instructions_json|
                 instructions_md, stem}
             or {status: exists, step, exists_path, frozen, stem}
        stem: the draft's stem as the run ended (the new one after
        --restem), for later deliver and drop calls. frozen: a step landed or
        may have (then only drop remains after changed). Both steps landed but
        the stage cannot be removed: still delivered; drafts lists the stage
        and a re-deliver counts both files as done.
        A removal that fails partway, with meta.json gone, leaves a stale stage
        that only drop cleans. A set gone from the inbox is written again when
        the note is unchanged, else the answer is changed with frozen true.
        A set Hashi would refuse (lib/set_check): failed, nothing stored.
        Exit: 0 delivered, changed or refused; 1 failed or any Kado failure
              at the read (no JSON); 2 unknown stem, --restem or no usable
              payloads.json on a frozen draft, unusable stage; 3 exists
  drop  --stem S
        Removes the stage (also a stale one).
        Output: {status: ok, removed, steps_done, landed: [inbox path]}
        Exit: 0, also for an unknown stem (removed false); 2 malformed stem

stdout carries one JSON object; stderr carries diagnostics that name the
problem class only, never a path, a heading or note text.

Design notes: docs/tomo/scripts/amend-instructions.md
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from lib import amend_set, amend_target, hashi_anchor, run_id as run_id_lib  # noqa: E402
from lib.amend_meta import (  # noqa: E402
    AMEND_STEPS, SECTION_FILE, VIEW_FILE, AmendMeta, MetaError, create_stage, fill_stage,
    list_stages, read_draft, read_meta, read_payloads, remove_stage, remove_view, restem_stage,
    stage_dir, step_targets, utc_now, write_meta, write_payloads,
)
from lib.kado_client import KadoClient, KadoError  # noqa: E402
from lib.landed_set import worked_on, worked_through  # noqa: E402
from lib.note_io import ConfigError, atomic_write_text  # noqa: E402
from lib.note_meta import KADO_CONFIG, mark_step_failed, staged_matches, staged_sha256  # noqa: E402
from lib.note_paths import vault_note  # noqa: E402
from lib.staged_delivery import DeliveryStop, StagedDelivery, check_set  # noqa: E402

SCRIPT = "amend-instructions"
DRAFT_CHANGED = {"check": "draft-changed", "status": "FAIL",
                 "detail": "draft-changed since the last stage",
                 "fix": "Run stage again and approve the new view."}


class UsageError(Exception):
    """Bad invocation, config or local I/O; exit 2. Message names the class only."""


# ── shared helpers ───────────────────────────────────────────────────────


def _emit(obj: dict) -> None:
    print(json.dumps(obj, ensure_ascii=False))


# ── drafts ───────────────────────────────────────────────────────────────


def cmd_drafts(_args: argparse.Namespace) -> int:
    remove_view(Path.cwd())
    listing = list_stages(Path.cwd())
    _emit({"status": "ok", "drafts": listing.drafts, "stale": listing.stale_stages})
    return 0


# ── new ──────────────────────────────────────────────────────────────────


def _target_arg(value: str) -> str:
    target = vault_note(value)
    if target is None:
        raise UsageError("--target must be a relative vault path ending in .md")
    return target


def _placement_arg(kind: str, placement: str | None) -> str | None:
    if kind == "replace":
        if placement is not None:
            raise UsageError("--placement is not used with --kind replace")
        return None
    return placement or "inside"


def _refusal(check) -> dict:
    out = {"status": "refused", "problems": check.problems}
    if check.headings is not None:
        out["headings"] = check.headings
    if check.occurrences is not None:
        out["occurrences"] = check.occurrences
    return out


def _new_meta(stem: str, cfg: dict, target: str, kind: str, placement: str | None,
              check) -> AmendMeta:
    now = utc_now()
    _, level, anchor = check.heading
    return AmendMeta(stem=stem, run_id=run_id_lib.generate(), created=now, generated=now,
                     inbox=cfg["inbox"], target=target, anchor=anchor, anchor_level=level,
                     kind=kind, placement=placement, note_sha256=check.note_sha256,
                     section_sha256=check.section_sha256, note_modified=check.modified,
                     profile=cfg["profile"])


def cmd_new(args: argparse.Namespace) -> int:
    remove_view(Path.cwd())
    target = _target_arg(args.target)
    placement = _placement_arg(args.kind, args.placement)
    cfg = amend_target.read_amend_config()
    check = amend_target.check_new(KadoClient, target, args.anchor, args.kind, cfg["inbox"])
    if check.problems:
        _emit(_refusal(check))
        return 0
    stem, stage = create_stage(Path.cwd())
    meta = _new_meta(stem, cfg, target, args.kind, placement, check)
    fill_stage(stage, check.context, meta)
    _emit({"status": "ok", "stem": stem, "target": target, "anchor": meta.anchor,
           "level": meta.anchor_level, "kind": meta.kind, "placement": placement,
           "section_file": str(stage.relative_to(Path.cwd()) / SECTION_FILE)})
    return 0


# ── stage ────────────────────────────────────────────────────────────────


def _stage_dir(stem: str) -> Path:
    try:
        return stage_dir(Path.cwd(), stem)
    except ValueError as exc:
        raise UsageError("malformed stem") from exc


def _existing(stem: str) -> tuple[Path, AmendMeta]:
    stage = _stage_dir(stem)
    if not stage.is_dir():
        raise UsageError("no draft with this stem")
    return stage, read_meta(stage)


def _refuse_frozen(meta: AmendMeta, what: str) -> None:
    if meta.frozen():
        raise UsageError(f"{what} refused: the draft is frozen (deliver or drop it)")


def _check(meta: AmendMeta, draft: str, note_text: str) -> dict:
    findings = hashi_anchor.draft_findings(draft, meta.anchor_level, note_text)
    return {"ok": not findings, "findings": findings}


def _check_output(meta: AmendMeta, check: dict) -> dict:
    return {"status": "ok" if check["ok"] else "refused", "check": check,
            "target": meta.target, "anchor": meta.anchor, "kind": meta.kind,
            "placement": meta.placement}


def cmd_stage(args: argparse.Namespace) -> int:
    remove_view(Path.cwd())
    stage, meta = _existing(args.stem)
    _refuse_frozen(meta, "stage")
    if args.placement is not None:
        if meta.kind == "replace":
            raise UsageError("--placement is not used with a replace")
        meta.placement = args.placement
    section = (stage / SECTION_FILE).read_text(encoding="utf-8")
    draft = read_draft(stage)
    meta.staged_sha256 = staged_sha256(draft)
    write_meta(stage, meta)
    check = _check(meta, draft, section)
    if check["ok"]:
        atomic_write_text(stage.parent / VIEW_FILE,
                          amend_set.render_view(meta, draft, section))
    _emit(_check_output(meta, check))
    return 0


# ── deliver ──────────────────────────────────────────────────────────────


def _built_payloads(stage: Path, meta: AmendMeta, draft: str, note_text: str) -> dict:
    """Build both inbox texts, check the set and store them in payloads.json before the first upload."""
    doc = amend_set.build_set(meta, draft, note_text)
    payloads = {"instructions_json": json.dumps(doc, indent=2, ensure_ascii=False) + "\n",
                "instructions_md": amend_set.render_readable(meta, doc["actions"])}
    check_set(payloads["instructions_json"], "instructions_json", SCRIPT)
    write_payloads(stage, payloads)
    return payloads


def _kado_or_stop(stage: Path, meta: AmendMeta):
    try:
        return KadoClient()
    except KadoError as exc:
        print(f"{SCRIPT}: Kado is not configured (no URL or token)", file=sys.stderr)
        mark_step_failed(meta, KADO_CONFIG, steps=AMEND_STEPS)
        write_meta(stage, meta)
        raise DeliveryStop("failed", KADO_CONFIG, 1) from exc


def _applied_already(client, meta: AmendMeta, stored: dict | None) -> bool:
    """Whether the set in the inbox shows that Hashi worked on it; a set that is gone shows nothing."""
    path = step_targets(meta)["instructions_json"]
    return (stored is not None and client.path_exists(path)
            and worked_on(client.read_file_bytes(path).decode("utf-8", errors="replace"), stored["instructions_json"]))


def _deliver(stage: Path, meta: AmendMeta, restem: bool) -> dict:
    """Re-read, check, restem, then deliver json and md; return the answer."""
    stored = read_payloads(stage) if meta.frozen() else None
    if stored is None and not staged_matches(meta, read_draft(stage)):
        return _check_output(meta, {"ok": False, "findings": [dict(DRAFT_CHANGED)]})
    client = _kado_or_stop(stage, meta)
    read = amend_target.read_target(client, meta.target)
    if read is None:
        return {"status": "refused", "problems": ["unreadable"]}
    unchanged = hashlib.sha256(read.content.encode("utf-8")).hexdigest() == meta.note_sha256
    if not unchanged and not _applied_already(client, meta, stored):
        return {"status": "changed"}
    if stored is None:
        draft = read_draft(stage)
        check = _check(meta, draft, read.content)
        if not check["ok"]:
            return _check_output(meta, check)
        if restem:
            _, stage = restem_stage(Path.cwd(), meta)
        stored = _built_payloads(stage, meta, draft, read.content)
    elif "instructions_json" not in meta.steps_done:
        check_set(stored["instructions_json"], "instructions_json", SCRIPT)      # stored, maybe by an older Tomo
    delivery = StagedDelivery(client, AMEND_STEPS, step_targets(meta), meta,
                              lambda: write_meta(stage, meta), script=SCRIPT)
    # unchanged: a set that is gone was not applied
    landed = delivery.deliver_step("instructions_json", stored["instructions_json"], rewrite=unchanged)
    delivery.deliver_step("instructions_md", stored["instructions_md"], rewrite=unchanged)
    files = {"already_applied": True} if worked_through(landed, stored["instructions_json"]) else step_targets(meta)
    return {"status": "delivered", **files, "target": meta.target, "anchor": meta.anchor}


def cmd_deliver(args: argparse.Namespace) -> int:
    remove_view(Path.cwd())
    stage, meta = _existing(args.stem)
    if args.restem:
        _refuse_frozen(meta, "--restem")
    try:
        answer = _deliver(stage, meta, args.restem)
    except DeliveryStop as stop:
        out = {"status": stop.status, "step": stop.step}
        if stop.status == "exists":
            out.update(exists_path=stop.exists_path, frozen=meta.frozen())
        out["stem"] = meta.stem
        _emit(out)
        return stop.code
    if answer["status"] != "delivered":
        _emit({**answer, "frozen": meta.frozen(), "stem": meta.stem})
        return 0
    try:
        remove_stage(Path.cwd(), meta.stem)
    except OSError as exc:
        print(f"{SCRIPT}: delivered; stage not removed ({type(exc).__name__})", file=sys.stderr)
    _emit(answer)
    return 0


# ── drop ─────────────────────────────────────────────────────────────────


def cmd_drop(args: argparse.Namespace) -> int:
    remove_view(Path.cwd())
    stage = _stage_dir(args.stem)
    try:
        meta = read_meta(stage) if stage.is_dir() else None
    except MetaError:
        meta = None
    steps = list(meta.steps_done) if meta else []
    landed = [step_targets(meta)[step] for step in steps] if meta else []
    removed = remove_stage(Path.cwd(), args.stem)
    _emit({"status": "ok", "removed": removed, "steps_done": steps, "landed": landed})
    return 0


# ── entry point ──────────────────────────────────────────────────────────


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Lifecycle of one /amend draft.")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("drafts", help="List the kept amend drafts.")
    new = sub.add_parser("new", help="Check the target and heading; start a draft.")
    new.add_argument("--target", required=True, help="Vault path of the note (.md).")
    new.add_argument("--anchor", required=True, help="Heading text of the section.")
    new.add_argument("--kind", required=True, choices=("insert", "replace"))
    new.add_argument("--placement", choices=("inside", "before"),
                     help="Insert at the end of the section (inside, default) or above the heading.")
    stage = sub.add_parser("stage", help="Check draft.md; write the approval view.")
    stage.add_argument("--stem", required=True)
    stage.add_argument("--placement", choices=("inside", "before"))
    deliver = sub.add_parser("deliver", help="Re-read the note; write the set and readable file.")
    deliver.add_argument("--stem", required=True)
    deliver.add_argument("--restem", action="store_true",
                         help="Move the draft to a new stem first (not once frozen).")
    drop = sub.add_parser("drop", help="Remove the draft; report what landed.")
    drop.add_argument("--stem", required=True)
    return p


COMMANDS = {"drafts": cmd_drafts, "new": cmd_new, "stage": cmd_stage,
            "deliver": cmd_deliver, "drop": cmd_drop}


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        return COMMANDS[args.command](args)
    except KadoError as exc:
        print(f"{SCRIPT}: Kado failed ({type(exc).__name__})", file=sys.stderr)
        return 1
    except UsageError as exc:
        print(f"{SCRIPT}: {exc}", file=sys.stderr)
        return 2
    except ConfigError as exc:
        print(f"{SCRIPT}: config unusable ({exc.cause})", file=sys.stderr)
        return 2
    except (MetaError, ValueError) as exc:
        print(f"{SCRIPT}: stage unusable ({type(exc).__name__})", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"{SCRIPT}: local I/O failed ({type(exc).__name__})", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
