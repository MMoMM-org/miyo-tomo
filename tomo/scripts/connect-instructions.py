#!/usr/bin/env python3
# version: 0.5.1
"""connect-instructions.py — lifecycle of one /connect run in tomo-tmp/connect/<stem>/.

The note-connect skill calls this script for every step; the skill itself only writes moc-names.txt and picks.json.
Run from the instance root. Every subcommand first removes the views of /connect, /amend and /note.

Subcommands:
  drafts
        Finishes a --restem that was cut short, then lists the unfinished runs. No Kado call.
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
  propose --stem S
        Builds the list from picks.json and from fresh readings, and writes the view. Items that are the same keep number
        and choice.
        Output: {status: ok, items: [{number, kind, choice, choices}], notes: [{note, item, links?}],
                 runners_up: [{name, reason}], deliverable}      kind: parent | entry | related | tag; choice null: done;
                 deliverable false: nothing in the list changes anything
             or {status: nothing, reasons: [{note, item, links?}]}: everything is there, or there is nothing to propose
             or {status: needs-place, relationship: parent | peer, headings: [text]}: ask under which heading the line
                 goes; the answer, or "none", goes into place_heading of picks.json; then propose again
             or {status: refused, findings: [{check, item, detail}]}: correct picks.json; then propose again
             or {status: refused, problem: unreadable}
        Without ok there is no view, but see choose. notes, reasons and checks: lib/connect_build and lib/connect_picks.
  choose --stem S <number>=<choice>...
        The same list with other choices. One wrong word, and no choice changes: then the answer is refused with findings
        choice-malformed, number-unknown, choice-unknown or number-twice, Kado is not asked, and the view of this list
        stays as it was, if it was still there. With every other answer but ok there is no view.
        Output: as propose. When it is needs-place, or refused for something in picks.json, the choices are kept for the
                 next propose
             or {status: refused, problem: picks-changed}: picks.json is not the one of the last list; propose first
  deliver --stem S [--restem]
        Reads the note, the MOCs and the related notes again. When every item still fits what was shown, writes the set,
        then the readable file, and removes the run. A run of which a file landed is finished as it was built.
        --restem: under a new name, for exists; only while nothing landed.
        Output: {status: delivered, instructions_json, instructions_md, target, moc, changes: [{number, kind, choice, value,
                 replaces?}], old_moc_lists?, already_applied?}      lib/connect_delivery says what each field holds;
                 without old_moc_lists the old MOC may still list the note, Kado could not always tell
             or {status: changed, numbers, deliverable}: these items no longer fit; the view shows the list as it is now, ask
                 again. numbers is empty when choices were never shown, when a comment in the frontmatter would be
                 lost and the list did not say so, or when nothing changes anything
             or {status: nothing, reasons}: as propose
             or {status: refused, problem: picks-changed | unreadable} or {status: refused, findings}: as propose
             or {status: set-gone}: the set was in the inbox and is not there any more; only drop is left
             or {status: failed, frozen, step, stem, problem?: set-invalid}: exit 1; deliver again writes only what is missing.
                 frozen true: a file is or may be in the inbox. set-invalid: Hashi would refuse the set, nothing was
                 written, and deliver fails the same way for this list until Tomo is repaired
             or {status: exists, exists_path, frozen, step, stem}: exit 3, the name is taken, nothing was overwritten
        stem: that of the run from now on; --restem changes it.
  drop --stem S
        Removes the run, also a stale one. Takes nothing out of the inbox.
        Output: {status: ok, removed, landed: [path], landed_unknown?: true}      landed: the files that reached the inbox;
                 landed_unknown: nobody can tell whether any more did: a stale run, or Kado gave no answer (named on stderr)

Exit: 0 answered; 1 Kado failed or is not configured (drop answers 0 even then); 2 bad invocation, configuration, stage or local I/O (no JSON); 3 the
inbox name is taken. With 1 there is JSON only for failed.
A run of which a file may be in the inbox is frozen: look, candidates, propose and choose answer exit 2.

stdout carries one JSON object; stderr carries the class of a problem, never note text.

Design notes: docs/tomo/scripts/connect-instructions.md
"""
from __future__ import annotations

import argparse
import sys
from functools import cache, partial
from pathlib import Path
from typing import Callable

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from lib import (  # noqa: E402
    connect_check, connect_delivery, connect_items, connect_moc, connect_now, connect_place, connect_read, connect_related,
    connect_set, connect_tags,
)
from lib import run_id as run_id_lib  # noqa: E402
from lib.amend_meta import remove_view  # noqa: E402
from lib.connect_read import NAME, PATH  # noqa: E402
from lib.connect_build import LINKS_UNKNOWN, is_moc, numbered_parents  # noqa: E402
from lib.connect_meta import (  # noqa: E402
    INVENTORY_FILE, ITEMS_FILE, NOTE_FILE, SHARED_CTX_FILE, ConnectMeta, MetaError, create_stage, fill_stage, finish_restems, landed,
    list_stages, mark_proposed, picks_proposed, read_items, read_meta, read_view, remove_stage, restem_stage, stage_dir,
    utc_now, write_file, write_view,
)
from lib.ctx_inventory import TagPrefixesError  # noqa: E402
from lib.kado_client import KadoClient, KadoError  # noqa: E402
from lib.stage_cli import Parser, UsageError, emit, existing, exit_code, note_arg, refuse_frozen, stage_arg  # noqa: E402
from lib.staged_delivery import DeliveryStop  # noqa: E402

SCRIPT = connect_delivery.SCRIPT
EXIT_CODES = {"failed": 1, "exists": 3}               # by status; every other answer is 0
KADO_INTERVAL_S = 0.3                                # Kado takes 20 calls in 5 seconds from one address
MAX_LOOKED = 6
NO_PROPOSABLE = "no-proposable-prefix"
HEADING_UNKNOWN = "heading-unknown"
PICKS_CHANGED = "picks-changed"
SHOWN_OF_ITEM = ("number", "kind", "choice", "choices")


def _client():
    client = KadoClient()
    client.min_interval = KADO_INTERVAL_S
    return client


def _refused(problem: str) -> dict:
    return {"status": "refused", "problem": problem}


# ── drafts and find ──────────────────────────────────────────────────────────


def cmd_drafts(_args: argparse.Namespace) -> dict:
    finish_restems(Path.cwd())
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


# ── propose and choose ───────────────────────────────────────────────────────


def _show(stage: Path, meta: ConnectMeta, doc: dict, note_text: str, picks_sha256: str | None = None) -> None:
    """Writes the view, then the list it shows; with a hash the picks.json this list was made from. While the two do not
    belong together, none is recorded. When anything cannot be stored, the view goes too."""
    try:
        write_view(Path.cwd(), connect_set.render_view(meta.target, doc, note_text))
        if picks_sha256 is not None:
            mark_proposed(stage, meta, "")
        write_file(stage, ITEMS_FILE, doc)
        if picks_sha256 is not None:
            mark_proposed(stage, meta, picks_sha256)
    except BaseException:
        remove_view(Path.cwd())
        raise


def _listed(answer: connect_items.Proposal) -> dict:
    """The answer on stdout: numbers, choices and causes; the values stand in the view."""
    if answer.status == connect_items.REFUSED:
        return {"status": answer.status, "findings": answer.findings}
    if answer.status == connect_items.NEEDS_PLACE:
        return {"status": answer.status, "relationship": answer.relationship, "headings": list(answer.headings)}
    if answer.status == connect_items.NOTHING:
        return {"status": answer.status, "reasons": answer.reasons}
    return {"status": answer.status, "items": [{key: item[key] for key in SHOWN_OF_ITEM} for item in answer.doc["items"]],
            "notes": answer.doc["notes"], "runners_up": answer.doc["runners_up"], "deliverable": answer.deliverable}


def _list(run_parts: tuple, picks: connect_now.PicksFile, decide: Callable[..., connect_items.Proposal], *,
          mark: bool) -> dict:
    """Reads, lets ``decide`` build the list, stores and shows it; ``mark``: these picks are the ones of the list now."""
    stage, meta, setup, run = run_parts
    if picks.findings:
        return {"status": connect_items.REFUSED, "findings": picks.findings}
    doc = read_items(stage)
    now = connect_now.read_now(_client(), run, setup, picks.raw, doc)
    if now is None:
        return _refused(connect_check.UNREADABLE)
    answer = decide(picks.raw, now.offer, now.note, doc)
    if answer.status == connect_items.OK:
        _show(stage, meta, answer.doc, now.note.text, picks.sha256 if mark else None)
    elif answer.doc is not None:
        write_file(stage, ITEMS_FILE, answer.doc)
    return _listed(answer)


def cmd_propose(args: argparse.Namespace) -> dict:
    run_parts = _run(args)
    return _list(run_parts, connect_now.read_picks(run_parts[0]), connect_items.propose, mark=True)


def _put_back(view: str | None, meta: ConnectMeta, doc: dict) -> None:
    """Writes the view again that this call removed, if it shows exactly the list of this run. All runs share one file."""
    try:
        possible = connect_set.possible_views(meta.target, doc)
    except (KeyError, TypeError, AttributeError):    # a damaged list; nobody can tell whether the view is its own
        return
    if view in possible:
        write_view(Path.cwd(), view)


def cmd_choose(args: argparse.Namespace) -> dict:
    stage, meta, *_ = run_parts = _run(args)
    picks = connect_now.read_picks(stage)
    if not picks_proposed(meta, picks.sha256):
        return _refused(PICKS_CHANGED)
    doc = read_items(stage)
    findings = connect_items.wrong_words(args.choices, doc)
    if findings:
        _put_back(args.view, meta, doc)
        return {"status": connect_items.REFUSED, "findings": findings}
    return _list(run_parts, picks, partial(connect_items.choose, args.choices), mark=False)


# ── deliver and drop ─────────────────────────────────────────────────────────


def _deliver_new(client: Callable[[], KadoClient], stage: Path, meta: ConnectMeta, restem: bool) -> dict:
    """Compares the approved list with what is there now, then writes it."""
    picks = connect_now.read_picks(stage)
    if not picks_proposed(meta, picks.sha256):
        return _refused(PICKS_CHANGED)
    setup = connect_read.load_setup(Path.cwd())
    run, doc = connect_read.load_run(stage, meta, setup), read_items(stage)
    now = connect_now.read_now(client(), run, setup, picks.raw, doc, delivery=True)
    if now is None:
        return _refused(connect_check.UNREADABLE)
    answer = connect_items.deliver(picks.raw, now.offer, now.note, doc)
    if answer.status == connect_items.READY:
        report = connect_delivery.report_of(meta, answer.doc, now.offer.mocs)
        if restem:
            _, stage = restem_stage(Path.cwd(), meta)
        stored = connect_delivery.store(stage, meta, answer.actions, report)
        return connect_delivery.write_new(client(), stage, meta, stored)
    if answer.status == connect_items.CHANGED:
        connect_read.remember_count(stage, run, now.offer.known)
        _show(stage, meta, answer.doc, now.note.text)
        return {"status": answer.status, "numbers": answer.numbers, "deliverable": answer.deliverable}
    if answer.doc is not None:
        write_file(stage, ITEMS_FILE, answer.doc)
    return _listed(answer)


def _stopped(stop: DeliveryStop, meta: ConnectMeta) -> dict:
    more = {"exists_path": stop.exists_path} if stop.status == "exists" else {"problem": stop.reason} if stop.reason else {}
    return {"status": stop.status, **more, "frozen": meta.frozen(), "step": stop.step, "stem": meta.stem}


def cmd_deliver(args: argparse.Namespace) -> dict:
    stage, meta = existing(stage_dir, read_meta, args.stem)
    client = cache(_client)                          # made when Kado is asked
    if args.restem and connect_delivery.reached(client, meta):
        refuse_frozen(meta, "--restem")
    try:
        answer = connect_delivery.resume(client(), stage, meta) if meta.frozen() else None
        answer = answer or _deliver_new(client, stage, meta, args.restem)
    except DeliveryStop as stop:
        return _stopped(stop, meta)
    if answer["status"] == "delivered":
        try:
            remove_stage(Path.cwd(), meta.stem)
        except OSError as exc:
            print(f"{SCRIPT}: delivered; stage not removed ({type(exc).__name__})", file=sys.stderr)
    return answer


def cmd_drop(args: argparse.Namespace) -> dict:
    stage, meta, paths, unknown = stage_arg(stage_dir, args.stem), None, [], {}
    try:
        meta = read_meta(stage) if stage.is_dir() else None
        paths = connect_delivery.reached(_client, meta) if meta else []
    except MetaError:
        unknown = {"landed_unknown": True}
    except KadoError as exc:
        print(f"{SCRIPT}: Kado failed ({type(exc).__name__})", file=sys.stderr)
        paths, unknown = landed(meta), {"landed_unknown": True}
    return {"status": "ok", "removed": remove_stage(Path.cwd(), args.stem), "landed": paths, **unknown}


# ── entry point ──────────────────────────────────────────────────────────────


def _parser() -> Parser:
    p = Parser(description="Lifecycle of one /connect run.")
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
    propose = sub.add_parser("propose", help="Build the list from picks.json and show it.")
    propose.add_argument("--stem", required=True)
    choose = sub.add_parser("choose", help="Change choices in the list.")
    choose.add_argument("--stem", required=True)
    choose.add_argument("choices", nargs="+", metavar="<number>=<choice>", help="For example 1=replace:1 4=drop.")
    deliver = sub.add_parser("deliver", help="Compare the approved list again; write both files into the inbox.")
    deliver.add_argument("--stem", required=True)
    deliver.add_argument("--restem", action="store_true", help="Under a new name; only while nothing landed.")
    drop = sub.add_parser("drop", help="Remove the run; name what reached the inbox.")
    drop.add_argument("--stem", required=True)
    return p


COMMANDS = {"drafts": cmd_drafts, "find": cmd_find, "new": cmd_new, "look": cmd_look, "candidates": cmd_candidates,
            "propose": cmd_propose, "choose": cmd_choose, "deliver": cmd_deliver, "drop": cmd_drop}


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)

    def answer() -> int:
        args.view = read_view(Path.cwd())
        remove_view(Path.cwd())
        result = COMMANDS[args.command](args)
        emit(result)
        return EXIT_CODES.get(result["status"], 0)
    return exit_code(SCRIPT, answer)


if __name__ == "__main__":
    sys.exit(main())
