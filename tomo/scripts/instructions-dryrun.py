#!/usr/bin/env python3
# version: 0.8.0
"""instructions-dryrun.py — Validate an instructions.json is Tomo-Hashi-ready.

Reads an instructions.json file and prints a one-line summary of each action
that the executor (Tomo Hashi, backlog F-01) would run. No Kado calls,
no vault writes — a pure parse + projection.

The rules are lib/set_check.py's, the same every producer asks before it delivers a set: the
fields Hashi needs per kind, what Tomo read before each change in a schema_version "5" set, a
depends_on that names an action running later, one id twice, and Hashi's schema when jsonschema is
installed. A set of any shape is reported, never a traceback. Note text (content, edit_note_text
match/replace) and the expectations of V5_REQUIRED_FIELDS are never printed, except the first
characters of a section's hash. A failure names the action's position, id and kind and the fields.

Exit codes:
  0 — Hashi accepts the set. When its schema could not be checked, stderr and the last line say so,
      and only Tomo's own rules are met: an unknown field or a wrong format can still be in it
  1 — Hashi would refuse the set, or could not make one of its changes
  2 — file not found, not readable or not JSON
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib import set_check  # noqa: E402
from lib.set_check import EDIT_OCCURRENCES, INSERT_PLACEMENTS, KNOWN_VERSIONS  # noqa: E402
from lib.tracker_proposals import proposal_text  # noqa: E402


def _anchor_text(action: dict) -> str:
    anchor = action.get("anchor")
    if not isinstance(anchor, dict):
        return "?"
    if anchor.get("type") == "heading":
        return f"{anchor.get('value')}"
    return f"{anchor.get('type')}:{anchor.get('value')}"


def describe(action: dict) -> str:
    kind = action.get("action", "?")
    aid = action.get("id", "?")
    if kind == "move_note":
        return (f"{aid} move_note: {action.get('source')} → {action.get('destination')}")
    if kind == "move_asset":
        return (f"{aid} move_asset: {action.get('source')} → {action.get('destination')}")
    if kind == "create_moc":
        return (f"{aid} create_moc: {action.get('source')} → {action.get('destination')} "
                f"(title={action.get('title')!r})")
    if kind == "link_to_moc":
        anchor = action.get("anchor") or {}
        placement = action.get("placement", "?")
        return (f"{aid} link_to_moc: target=[[{action.get('target_moc')}]] "
                f"anchor={anchor.get('type','?')}:{anchor.get('value')!r} "
                f"placement={placement} line={action.get('line_to_add')!r}")
    if kind == "add_relationship":
        return (f"{aid} add_relationship: target={action.get('target_moc_path')!r} "
                f"marker={action.get('marker')!r} line={action.get('line')!r}")
    if kind == "update_tracker":
        return (f"{aid} update_tracker: {action.get('daily_note_path')} "
                f"{action.get('field')}={proposal_text(action.get('value'))} ({action.get('syntax')})")
    if kind == "update_log_entry":
        pos = action.get('position')
        time = f"@{action['time']} " if action.get('time') else ""
        return (f"{aid} update_log_entry: {action.get('daily_note_path')} "
                f"[{pos}] {time}content={action.get('content')!r}")
    if kind == "update_log_link":
        pos = action.get('position')
        time = f"@{action['time']} " if action.get('time') else ""
        return (f"{aid} update_log_link: {action.get('daily_note_path')} "
                f"[{pos}] {time}target=[[{action.get('target_stem')}]]")
    if kind == "delete_source":
        return f"{aid} delete_source: {action.get('source_path')} ({action.get('reason')})"
    if kind == "skip":
        return f"{aid} skip: {action.get('source_path') or '(unspecified)'}"
    if kind == "edit_frontmatter":
        prop = action.get("property")
        op = action.get("operation")
        # value/expected may be a scalar, a list, or null — json.dumps renders
        # whatever is actually there in the artefact's own vocabulary
        # (null/[]/"" not None/[]/''), never normalises/unwraps/str()s it.
        change = f"remove {prop!r}" if op == "remove" else f"set {prop!r} = {json.dumps(action.get('value'))}"
        guard = "expected_absent=True" if "expected_absent" in action else f"expected={json.dumps(action.get('expected'))}"
        return f"{aid} edit_frontmatter: {action.get('path')} {change} ({guard})"
    if kind == "insert_under_marker":
        placement = action.get("placement") if action.get("placement") in INSERT_PLACEMENTS else "?"
        return f"{aid} insert_under_marker: {action.get('target_path')}#{_anchor_text(action)} ({placement})"
    if kind == "replace_section":
        sha = action.get("expected_section_sha256")
        guard = f"guard sha256:{str(sha)[:12]}" if sha is not None else "no guard"
        return f"{aid} replace_section: {action.get('target_path')}#{_anchor_text(action)} ({guard})"
    if kind == "replace_between_markers":
        scope = action.get("scope")
        where = scope.get("heading") if isinstance(scope, dict) else "(note)"
        return (f"{aid} replace_between_markers: {action.get('target_path')}#{where} "
                f"(markers {action.get('start_marker')}..{action.get('end_marker')})")
    if kind == "edit_note_text":
        occurrence = action.get("occurrence", "first")
        occurrence = occurrence if occurrence in EDIT_OCCURRENCES else "?"
        return f"{aid} edit_note_text: {action.get('path')} (occurrence={occurrence})"
    if kind == "remove_up_link":
        return f"{aid} remove_up_link: {action.get('path')} (up:: -[[{action.get('link')}]])"
    if kind == "resolve_dead_link":
        target = action.get("target")
        replace = action.get("replace")
        change = f"unlink [[{target}]]" if replace == "" else f"repoint [[{target}]] -> {replace}"
        return f"{aid} resolve_dead_link: {action.get('path')} ({change})"
    return f"{aid} UNKNOWN ACTION: {kind}"


def main() -> int:
    p = argparse.ArgumentParser(description="Dry-run an instructions.json.")
    p.add_argument("path", help="Path to instructions.json")
    p.add_argument("--quiet", action="store_true", help="Only report failures.")
    args = p.parse_args()

    for stream in (sys.stdout, sys.stderr):
        # A lone surrogate is valid JSON, but printing it raises.
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")

    path = Path(args.path)
    if not path.exists():
        print(f"error: file not found: {path}", file=sys.stderr)
        return 2
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"error: invalid JSON: {exc}", file=sys.stderr)
        return 2
    except (ValueError, RecursionError):
        # Not UTF-8, nested too deeply, or a number too long for int().
        print("error: invalid JSON: cannot be decoded", file=sys.stderr)
        return 2
    except OSError:
        print(f"error: cannot read file: {path}", file=sys.stderr)
        return 2

    broken = set_check.envelope_failures(doc)
    actions = doc.get("actions") if isinstance(doc, dict) else None
    if not isinstance(actions, list):
        print(f"  [FAIL] {broken[0]}", file=sys.stderr)
        print("instructions-dryrun: 1 failures", file=sys.stderr)
        return 1
    schema_version = doc.get("schema_version")
    if not args.quiet:
        print(f"instructions-dryrun: {path}")
        print(f"  schema_version: {schema_version if schema_version in KNOWN_VERSIONS else '?'}")
        print(f"  generated:      {doc.get('generated')}")
        print(f"  profile:        {doc.get('profile')}")
        print(f"  action_count:   {doc.get('action_count')} (actual: {len(actions)})")
        print()

    for failure in broken:
        print(f"  [FAIL] {failure}", file=sys.stderr)
    failures = len(broken)
    for action, failure in zip(actions, set_check.action_failures(actions, schema_version)):
        if failure:
            print(f"  [FAIL] {failure}", file=sys.stderr)
            failures += 1
            continue
        if not args.quiet:
            print(f"  [OK]   {describe(action)}")
    if not failures:
        # Whatever the two views above do not cover.
        for failure in set_check.set_failures(doc):
            print(f"  [FAIL] {failure}", file=sys.stderr)
            failures += 1

    if not args.quiet:
        print()
    if failures:
        print(f"instructions-dryrun: {failures} failures", file=sys.stderr)
        return 1
    if not args.quiet:
        print(f"instructions-dryrun: all {len(actions)} actions OK"
              + ("" if set_check.schema_checked() else " by Tomo's own rules; Hashi's schema was not checked"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
