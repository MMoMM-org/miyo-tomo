#!/usr/bin/env python3
# version: 0.1.0
"""amend-instructions.py — lifecycle of one /amend draft in tomo-tmp/amend/<stem>/.

The note-amend skill calls this script for every state change of a draft; the
skill itself only writes draft.md. Run from the instance root (paths are
relative to the working directory). Every subcommand first removes
tomo-tmp/amend/view.md.

Subcommands:
  drafts
        Lists the amend stages (never /note stages).
        Output: {status: ok, drafts: [{stem, target, anchor, kind, created,
                 steps_done, failed_step, frozen}], stale: [stem]}
        Exit: 0
  new   --target <vault path .md> --anchor <heading> --kind insert|replace
        [--placement inside|before]
        Checks the target (lib/amend_target.check_new: inbox, templater and
        replace availability without Kado; one full Kado read; the heading as
        Hashi resolves it; /review markers). On ok draws the stem, writes
        meta.json and section.md (the section plus its neighbours). On a
        refusal writes nothing. --placement defaults to inside for an insert;
        a replace takes none.
        Output: {status: ok, stem, target, anchor, level, kind, placement,
                 section_file}
             or {status: refused, problems: [in-inbox | unreadable |
                 anchor-missing | anchor-duplicate | anchor-templater |
                 marked-section | replace-unavailable],
                 headings?: [{text, level}], occurrences?: [{text, level, line}]}
        Exit: 0 ok or refused; 1 Kado transport, auth, rate limit, budget,
              conflict or no Kado configured; 2 bad invocation, config or
              local I/O (no JSON on stdout)

stdout carries one JSON object; stderr carries diagnostics that name the
problem class only, never a path, a heading or note text.

Design notes: docs/tomo/scripts/amend-instructions.md
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from lib import amend_target, run_id as run_id_lib  # noqa: E402
from lib.amend_meta import (  # noqa: E402
    AmendMeta, MetaError, create_stage, list_stages, stage_root, write_meta,
)
from lib.kado_client import KadoClient, KadoError  # noqa: E402
from lib.note_io import ConfigError, atomic_write_text  # noqa: E402
from lib.note_paths import vault_note  # noqa: E402

SECTION_FILE = "section.md"
VIEW_FILE = "view.md"
SCRIPT = "amend-instructions"


class UsageError(Exception):
    """Bad invocation, config or local I/O; exit 2. Message names the class only."""


# ── shared helpers ───────────────────────────────────────────────────────


def _emit(obj: dict) -> None:
    print(json.dumps(obj, ensure_ascii=False))


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def remove_view() -> None:
    (stage_root(Path.cwd()) / VIEW_FILE).unlink(missing_ok=True)


# ── drafts ───────────────────────────────────────────────────────────────


def cmd_drafts(_args: argparse.Namespace) -> int:
    remove_view()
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
    now = _utc_now()
    _, level, anchor = check.heading
    return AmendMeta(stem=stem, run_id=run_id_lib.generate(), created=now, generated=now,
                     inbox=cfg["inbox"], target=target, anchor=anchor, anchor_level=level,
                     kind=kind, placement=placement, note_sha256=check.note_sha256,
                     section_sha256=check.section_sha256, note_modified=check.modified,
                     profile=cfg["profile"])


def _fill_stage(stage: Path, context: str, meta: AmendMeta) -> None:
    """Write section.md and meta.json; on failure remove the stage and re-raise."""
    try:
        atomic_write_text(stage / SECTION_FILE, context)
        write_meta(stage, meta)
    except OSError:
        shutil.rmtree(stage, ignore_errors=True)
        raise


def cmd_new(args: argparse.Namespace) -> int:
    remove_view()
    target = _target_arg(args.target)
    placement = _placement_arg(args.kind, args.placement)
    cfg = amend_target.read_amend_config()
    check = amend_target.check_new(KadoClient, target, args.anchor, args.kind, cfg["inbox"])
    if check.problems:
        _emit(_refusal(check))
        return 0
    stem, stage = create_stage(Path.cwd())
    meta = _new_meta(stem, cfg, target, args.kind, placement, check)
    _fill_stage(stage, check.context, meta)
    _emit({"status": "ok", "stem": stem, "target": target, "anchor": meta.anchor,
           "level": meta.anchor_level, "kind": meta.kind, "placement": placement,
           "section_file": str(stage.relative_to(Path.cwd()) / SECTION_FILE)})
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
    return p


COMMANDS = {"drafts": cmd_drafts, "new": cmd_new}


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
