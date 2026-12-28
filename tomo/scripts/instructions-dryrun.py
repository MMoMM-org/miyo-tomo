#!/usr/bin/env python3
# version: 0.4.2
"""instructions-dryrun.py — Validate an instructions.json is Tomo-Hashi-ready.

Reads an instructions.json file and prints a one-line summary of each action
that the executor (Tomo Hashi, backlog F-01) would run. No Kado calls,
no vault writes — a pure parse + projection.

Checks every action kind any producer emits (/inbox, /note, /amend, /review,
garden audit) for the fields Hashi needs. In a schema_version "5" set every
replace_section also needs expected_section_sha256. Field formats are left to
the schemas. Note text (content, edit_note_text match/replace) is never printed.

Exit codes:
  0 — every action parsed and has all required fields
  1 — one or more actions missing required fields or using an unknown type
  2 — file not found / JSON parse error
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib.tracker_proposals import proposal_text  # noqa: E402

REQUIRED_FIELDS_BY_KIND = {
    "move_note": {"id", "action", "source", "destination", "title"},
    "move_asset": {"id", "action", "source", "destination"},
    "link_to_moc": {"id", "action", "target_moc", "anchor", "placement", "line_to_add"},
    "add_relationship": {"id", "action", "target_moc_path", "marker", "line"},
    "update_tracker": {"id", "action", "daily_note_path", "date", "field", "value", "syntax"},
    "update_log_entry": {"id", "action", "daily_note_path", "date", "section", "position", "content"},
    "update_log_link": {"id", "action", "daily_note_path", "date", "section", "position", "target_stem"},
    "create_moc": {"id", "action", "source", "destination", "title"},
    "delete_source": {"id", "action", "source_path", "reason"},
    "skip": {"id", "action"},
    "edit_frontmatter": {"id", "action", "path", "property", "operation"},
    "insert_under_marker": {"id", "action", "target_path", "anchor", "placement", "content"},
    "replace_section": {"id", "action", "target_path", "anchor", "content"},
    "replace_between_markers": {"id", "action", "target_path", "start_marker", "end_marker", "content"},
    "edit_note_text": {"id", "action", "path", "match", "replace"},
    "remove_up_link": {"id", "action", "path", "link"},
    "resolve_dead_link": {"id", "action", "path", "target", "replace"},
}

ANCHORED_KINDS = ("insert_under_marker", "replace_section")
INSERT_PLACEMENTS = ("inside", "before", "after")
EDIT_OCCURRENCES = ("first", "all")
FINGERPRINT_VERSION = "5"


def _edit_frontmatter_missing(action: dict) -> set[str]:
    """Extra required-field checks the flat whitelist above can't express.

    The schema states these as conditional (allOf), not flat `required`:
    operation='set' requires `value`, and exactly one of `expected` /
    `expected_absent` must be present (the schema's mutual-exclusion guard).
    """
    missing: set[str] = set()
    if action.get("operation") == "set" and "value" not in action:
        missing.add("value")
    if "expected" not in action and "expected_absent" not in action:
        missing.add("expected (or expected_absent)")
    return missing


def _anchor_missing(action: dict) -> set[str]:
    """The anchor's inner keys; a null value is allowed."""
    if "anchor" not in action:
        return set()
    anchor = action["anchor"]
    if not isinstance(anchor, dict):
        return {"anchor.type", "anchor.value"}
    return {f"anchor.{key}" for key in ("type", "value") if key not in anchor}


def problems(action: dict, schema_version) -> tuple[set[str], set[str]]:
    """(missing fields, invalid fields) of ``action`` in a set of ``schema_version``.

    The caller has checked that the kind is known.
    """
    kind = action.get("action")
    missing = REQUIRED_FIELDS_BY_KIND[kind] - set(action)
    invalid: set[str] = set()
    if kind == "edit_frontmatter":
        missing |= _edit_frontmatter_missing(action)
    if kind in ANCHORED_KINDS:
        missing |= _anchor_missing(action)
    if kind == "insert_under_marker" and "placement" in action and action["placement"] not in INSERT_PLACEMENTS:
        invalid.add("placement")
    if kind == "edit_note_text" and "occurrence" in action and action["occurrence"] not in EDIT_OCCURRENCES:
        invalid.add("occurrence")
    if (kind == "replace_section" and schema_version == FINGERPRINT_VERSION
            and "expected_section_sha256" not in action):
        missing.add("expected_section_sha256")
    return missing, invalid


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

    path = Path(args.path)
    if not path.exists():
        print(f"error: file not found: {path}", file=sys.stderr)
        return 2
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"error: invalid JSON: {exc}", file=sys.stderr)
        return 2

    actions = doc.get("actions") or []
    schema_version = doc.get("schema_version")
    if not args.quiet:
        print(f"instructions-dryrun: {path}")
        print(f"  schema_version: {doc.get('schema_version')}")
        print(f"  generated:      {doc.get('generated')}")
        print(f"  profile:        {doc.get('profile')}")
        print(f"  action_count:   {doc.get('action_count')} (actual: {len(actions)})")
        print()

    failures = 0
    for action in actions:
        kind = action.get("action")
        if kind not in REQUIRED_FIELDS_BY_KIND:
            print(f"  [FAIL] {action.get('id', '?')} unknown kind: {kind!r}", file=sys.stderr)
            failures += 1
            continue
        missing, invalid = problems(action, schema_version)
        if missing or invalid:
            parts = ([f"missing: {sorted(missing)}"] if missing else []) + \
                    ([f"invalid: {sorted(invalid)}"] if invalid else [])
            print(f"  [FAIL] {action.get('id', '?')} ({kind}) {' '.join(parts)}", file=sys.stderr)
            failures += 1
            continue
        if not args.quiet:
            print(f"  [OK]   {describe(action)}")

    if not args.quiet:
        print()
    if failures:
        print(f"instructions-dryrun: {failures} failures", file=sys.stderr)
        return 1
    if not args.quiet:
        print(f"instructions-dryrun: all {len(actions)} actions OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
