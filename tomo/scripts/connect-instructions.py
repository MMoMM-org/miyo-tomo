#!/usr/bin/env python3
# version: 0.2.1
"""connect-instructions.py — lifecycle of one /connect run in tomo-tmp/connect/<stem>/.

The note-connect skill calls this script for every step; the skill itself only writes moc-names.txt and picks.json.
Run from the instance root. Every subcommand first removes the views of /connect, /amend and /note.

Subcommands:
  drafts
        Lists the unfinished runs. No Kado call.
        Output: {status: ok, drafts: [{stem, target, items, created, frozen}], stale: [stem]}
  find  --name <text>
        The notes the text can mean (lib/connect_check.find_notes). contains is empty when a name is exact.
        Output: {status: ok, exact: [path], contains: [path], more}      at most 20 each; more: how many are left out
  new   --target <vault path .md> [--despite-waiting]
        Checks the note (lib/connect_check.check_new), reads its parents, related notes and tags, and creates the run
        with note.md, shared-ctx.json and inventory.json. Creates nothing on refused and waiting.
        Output: {status: ok, stem, target, is_moc, parents: [{n, link, path, is_moc}], notices: [{notice, path?}],
                 tags_left_out?: no-prefixes | no-proposable-prefix}
                 the notice links-unknown: Kado gave no links of the note, so no parent has a path
             or {status: waiting, sets: [path]}: sets in the inbox that change this note and are not applied
             or {status: refused, problem: in-inbox | no-moc-list | unreadable | review-note}
  look  --stem S [--moc <name>]... [--moc-path <vault path .md>]...        at most 6 together
        Reads the named MOCs in the order given, then the current parents that are MOCs, each once. --moc-path is for a
        MOC the list does not hold; once it was read, --moc finds it by its name.
        Output: {status: ok, mocs: [{name, path, listed: true | false | null, sections: [{text, entries}]}],
                 left_out: [{name | path, problem}]}       listed null: unknown; left_out: MOCs, also parents, that
                 cannot be used: name for one asked for with --moc, else path
             or {status: refused, problem: moc-unknown | moc-is-note | moc-below-note | moc-excluded | moc-unreadable}
                 when the one MOC asked for cannot be used
             or {status: refused, problems: [{name | path, problem}]}: none of several can be used
  candidates --stem S [--moc <name> --section <heading>]
        Reads the notes that may be related, writes candidates.md. Without a section only shared tags count.
        Output: {status: ok, count, notices?: [{notice: links-unknown, path}]}      the notice: Kado gave no links of the
                 MOC at path, so its section yields no candidate
             or {status: refused, problem: as look, or heading-unknown}

Exit: 0 answered; 1 Kado failed or is not configured; 2 bad invocation, configuration, stage or local I/O (no JSON).
A run of which a file may be in the inbox is frozen: look and candidates answer exit 2.

stdout carries one JSON object; stderr carries the class of a problem, never note text.

Design notes: docs/tomo/scripts/connect-instructions.md
"""
from __future__ import annotations

import argparse
import sys
from functools import cache
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from lib import connect_check, connect_moc, connect_place, connect_read, connect_related, connect_tags  # noqa: E402
from lib import run_id as run_id_lib  # noqa: E402
from lib.amend_meta import remove_view  # noqa: E402
from lib.connect_read import NAME, PATH  # noqa: E402
from lib.connect_build import is_moc, numbered_parents  # noqa: E402
from lib.connect_meta import (  # noqa: E402
    INVENTORY_FILE, NOTE_FILE, SHARED_CTX_FILE, ConnectMeta, create_stage, fill_stage, list_stages, read_meta, stage_dir,
    utc_now,
)
from lib.ctx_inventory import TagPrefixesError  # noqa: E402
from lib.kado_client import KadoClient  # noqa: E402
from lib.stage_cli import UsageError, emit, existing, exit_code, note_arg, refuse_frozen  # noqa: E402

SCRIPT = "connect-instructions"
KADO_INTERVAL_S = 0.3                                # Kado takes 20 calls in 5 seconds from one address
MAX_LOOKED = 6
LINKS_UNKNOWN = "links-unknown"
NO_PROPOSABLE = "no-proposable-prefix"
HEADING_UNKNOWN = "heading-unknown"


def _client():
    client = KadoClient()
    client.min_interval = KADO_INTERVAL_S
    return client


def _refused(problem: str) -> dict:
    return {"status": "refused", "problem": problem}


# ── drafts and find ──────────────────────────────────────────────────────────


def cmd_drafts(_args: argparse.Namespace) -> dict:
    listing = list_stages(Path.cwd())
    return {"status": "ok", "drafts": listing.drafts, "stale": listing.stale}


def cmd_find(args: argparse.Namespace) -> dict:
    found = connect_check.find_notes(_client(), args.name)
    return {"status": "ok", "exact": found.exact, "contains": found.contains, "more": found.more}


# ── new ──────────────────────────────────────────────────────────────────────


def _context(setup: connect_read.Setup):
    try:
        return setup.context()
    except TagPrefixesError as exc:
        raise UsageError(str(exc)) from exc


def cmd_new(args: argparse.Namespace) -> dict:
    target = note_arg(args.target)
    setup = connect_read.load_setup(Path.cwd())
    context = _context(setup)
    client = cache(_client)                          # made by the check, and only when it asks Kado
    check = connect_check.check_new(
        client, target, setup.inbox, context and context.inventory, despite_waiting=args.despite_waiting)
    if check.problem:
        return _refused(check.problem)
    if check.waiting:
        return {"status": "waiting", "sets": check.waiting}
    return _started(setup, context, target, check, connect_read.Lookups(client(), target))


def _started(setup: connect_read.Setup, context, target: str, check: connect_check.Check,
             lookups: connect_read.Lookups) -> dict:
    """Reads the rest, then creates the run."""
    parents, related = (
        connect_place.read(check.content, check.frontmatter, setup.relationships, role, resolve=lookups.resolve).links
        for role in ("parent", "peer"))
    tags = [*connect_tags.read(check.content, check.frontmatter).texts, *connect_tags.in_text(check.content)]
    inventory = connect_read.new_inventory(context, lookups.count(target), parents, related, tags, lookups.links_unknown)
    run = connect_read.run_of(inventory, context.shared_ctx, target, setup)
    left_out = context.tags_left_out or (None if run.proposable else NO_PROPOSABLE)
    stem, stage = create_stage(Path.cwd())
    now = utc_now()
    meta = ConnectMeta(stem=stem, run_id=run_id_lib.generate(), created=now, generated=now, inbox=setup.inbox,
                       target=target, profile=setup.profile)
    fill_stage(stage, {NOTE_FILE: check.content, SHARED_CTX_FILE: context.shared_ctx, INVENTORY_FILE: inventory}, meta)
    return {"status": "ok", "stem": stem, "target": target, "is_moc": is_moc(target, run.known),
            "parents": numbered_parents(run.parents, run.known),
            "notices": check.notices + ([{"notice": LINKS_UNKNOWN}] if lookups.links_unknown else []),
            **({"tags_left_out": left_out} if left_out else {})}


# ── look and candidates ──────────────────────────────────────────────────────


def _run(args: argparse.Namespace):
    """``(stage, meta, setup, run)`` of a run that is not frozen."""
    stage, meta = existing(stage_dir, read_meta, args.stem)
    refuse_frozen(meta, args.command)
    setup = connect_read.load_setup(Path.cwd())
    return stage, meta, setup, connect_read.load_run(stage, meta, setup)


def _moc_row(moc: connect_moc.Moc) -> dict:
    return {"name": moc.name, "path": moc.path, "listed": moc.listed,
            "sections": [{"text": section.text, "entries": section.entries} for section in moc.sections]}


def _asked(pairs: list) -> list:
    """The MOCs of the command line as ``(name or path, value)``, in their order."""
    if len(pairs) > MAX_LOOKED:
        raise UsageError(f"look takes at most {MAX_LOOKED} MOCs")
    return [(kind, note_arg(value, "--moc-path") if kind == PATH else value) for kind, value in pairs]


def cmd_look(args: argparse.Namespace) -> dict:
    asked = _asked(args.asked or [])
    stage, _, _, run = _run(args)
    client, looked = _client(), connect_read.Looked(run.known)
    for kind, value in asked:
        looked.look(client, kind, value)
    if asked and not looked.mocs:
        return _refused(looked.left_out[0]["problem"]) if len(asked) == 1 else {
            "status": "refused", "problems": looked.left_out}
    looked.look_parents(client, run.parents)
    connect_read.remember_mocs(stage, run, looked.known)
    return {"status": "ok", "mocs": [_moc_row(moc) for moc in looked.mocs], "left_out": looked.left_out}


def cmd_candidates(args: argparse.Namespace) -> dict:
    if (args.moc is None) != (args.section is None):
        raise UsageError("--moc and --section are given together or not at all")
    stage, meta, setup, run = _run(args)
    client, section, notices = _client(), None, []
    if args.moc is not None:
        moc, problem = connect_moc.look(client, run.known, name=args.moc)
        if problem:
            return _refused(problem)
        section = connect_related.Section(moc.path, moc.text, args.section, moc.outgoing or ())
        notices = [{"notice": LINKS_UNKNOWN, "path": moc.path}] if moc.outgoing is None else []
    leave_out = connect_related.LeaveOut(
        note=meta.target, links=[*run.parents, *run.related], mocs=[*run.known.inventory, *run.known.named],
        inbox=meta.inbox, eligibility=setup.eligibility())
    try:
        found = connect_related.find(client, leave_out, section=section, tags=run.tags, prefixes=run.proposable)
    except connect_related.HeadingUnknown:
        return _refused(HEADING_UNKNOWN)
    connect_read.write_candidates(stage, run, found, section and section.moc_path)
    return {"status": "ok", "count": len(found), **({"notices": notices} if notices else {})}


# ── entry point ──────────────────────────────────────────────────────────────


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Lifecycle of one /connect run.")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("drafts", help="List the unfinished runs.")
    find = sub.add_parser("find", help="Find the note a name can mean.")
    find.add_argument("--name", required=True, help="Name, path or [[link]] as the user gave it.")
    new = sub.add_parser("new", help="Check the note; start a run.")
    new.add_argument("--target", required=True, help="Vault path of the note (.md).")
    new.add_argument("--despite-waiting", action="store_true", help="Go on although a set for this note waits.")
    look = sub.add_parser("look", help="Read up to 6 MOCs and the current parents.")
    look.add_argument("--stem", required=True)
    for flag, kind, text in (("--moc", NAME, "Name of a MOC in the list."),
                             ("--moc-path", PATH, "Vault path of a MOC the list does not hold.")):
        look.add_argument(flag, dest="asked", action="append", type=lambda value, kind=kind: (kind, value), help=text)
    candidates = sub.add_parser("candidates", help="Read the notes that may be related.")
    candidates.add_argument("--stem", required=True)
    candidates.add_argument("--moc", help="Name of the MOC; with --section.")
    candidates.add_argument("--section", help="Heading in the MOC; with --moc.")
    return p


COMMANDS = {"drafts": cmd_drafts, "find": cmd_find, "new": cmd_new, "look": cmd_look, "candidates": cmd_candidates}


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)

    def answer() -> int:
        remove_view(Path.cwd())
        emit(COMMANDS[args.command](args))
        return 0
    return exit_code(SCRIPT, answer)


if __name__ == "__main__":
    sys.exit(main())
