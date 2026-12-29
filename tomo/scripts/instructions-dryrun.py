#!/usr/bin/env python3
# version: 0.6.0
"""instructions-dryrun.py — Validate an instructions.json is Tomo-Hashi-ready.

Reads an instructions.json file and prints a one-line summary of each action
that the executor (Tomo Hashi, backlog F-01) would run. No Kado calls,
no vault writes — a pure parse + projection.

Checks every action kind any producer emits (/inbox, /note, /amend, /review,
garden audit) for the fields Hashi needs. A schema_version "5" set also needs what
Tomo read before each change (V5_REQUIRED_FIELDS). In every version it reports what
Hashi would refuse or fail: a depends_on that names an action running later,
dropped together with applied, an empty marker, a new_section placed inside.
A set of any shape is reported, never a traceback: a document, an actions list or an
action of the wrong type, an unknown schema_version, an id, a depends_on or an
expectation the schemas refuse. Other field formats are left to the schemas. Note text (content, edit_note_text
match/replace) and the expectations of V5_REQUIRED_FIELDS are never printed, except
the first characters of a section's hash. A failure names the action's position, id
and kind and the fields.

Exit codes:
  0 — every action parsed and has all required fields
  1 — the set has the wrong shape or version, or an action is invalid or lacks a field
  2 — file not found, not readable or not JSON
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import NamedTuple, Optional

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

ANCHORED_KINDS = ("link_to_moc", "insert_under_marker", "replace_section")
INSERT_PLACEMENTS = ("inside", "before", "after")
EDIT_OCCURRENCES = ("first", "all")
KNOWN_VERSIONS = ("3", "4", "5")
GUARDED_VERSION = "5"


class V5Field(NamedTuple):
    """One field a v5 action must carry, with the condition of the schema's `if`."""

    kind: str
    field: str
    unless: Optional[tuple[str, str]] = None     # (property, value): not needed when it has this value
    only_when: Optional[tuple[str, str]] = None  # (property, pattern): needed only when it matches


# The same rules stand in the schemas' if/then; tests/test_052_schemas_and_set_check.py compares them.
V5_REQUIRED_FIELDS = (
    V5Field("replace_section", "expected_section_sha256"),
    V5Field("add_relationship", "expected_line"),
    V5Field("update_tracker", "expected_value", unless=("syntax", "checkbox")),
    V5Field("replace_between_markers", "expected_block_sha256"),
    V5Field("delete_source", "expected_body_sha256", only_when=("source_path", r"\.[mM][dD]$")),
)

SHA256_HEX = re.compile(r"[0-9a-f]{64}")

# The order Hashi runs the kinds in (its src/schema/kindOrder.ts), whatever the ids say.
KIND_ORDER = (
    "create_moc", "move_note", "move_asset", "link_to_moc", "insert_under_marker", "replace_section",
    "replace_between_markers", "edit_note_text", "edit_frontmatter", "remove_up_link", "resolve_dead_link",
    "add_relationship", "update_tracker", "update_log_entry", "update_log_link", "delete_source", "skip",
)

# Hashi refuses the whole set when one of these is empty.
NEVER_EMPTY = {"add_relationship": "marker", "insert_under_marker": "expected_absent_marker"}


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


def _applies(rule: V5Field, action: dict) -> bool:
    if action.get("action") != rule.kind:
        return False
    if rule.unless and action.get(rule.unless[0]) == rule.unless[1]:
        return False
    if rule.only_when:
        name, pattern = rule.only_when
        value = action.get(name)
        # As in JSON Schema: an absent property fails the condition, a pattern constrains strings only.
        return name in action and not (isinstance(value, str) and not re.search(pattern, value))
    return True


def _runs_later(one: dict, other: dict) -> bool:
    """Whether Hashi runs ``one`` after ``other``: by kind, then by the number in the id."""
    kinds = [KIND_ORDER.index(a["action"]) for a in (one, other)]
    if kinds[0] != kinds[1]:
        return kinds[0] > kinds[1]
    numbers = [re.match(r"I?0*([0-9]+)", a["id"]) for a in (one, other)]
    if all(numbers):
        # By length, then by text: int() raises on a number of several thousand digits.
        first, second = ((len(n.group(1)), n.group(1)) for n in numbers)
        return first > second
    return one["id"] > other["id"]


def _has_place(action) -> bool:
    """Whether Hashi can order ``action``: an object with a text id and a known kind."""
    return isinstance(action, dict) and isinstance(action.get("id"), str) and action.get("action") in KIND_ORDER


def later_dependencies(actions: list) -> list[list[str]]:
    """Per action, the ids in its ``depends_on`` that name an action Hashi runs later.

    Hashi refuses such a set. An id that names no action of the set is no error there: the action
    is withheld.
    """
    placed: dict[str, dict] = {}
    for action in actions:
        if _has_place(action):
            placed.setdefault(action["id"], action)
    found = []
    for action in actions:
        known = _has_place(action)
        declared = action.get("depends_on") if known else None
        found.append([i for i in declared if isinstance(i, str) and i in placed and _runs_later(placed[i], action)]
                     if known and isinstance(declared, list) else [])
    return found


def _refused_values(action: dict) -> set[str]:
    """The id, depends_on and expectation fields whose value both schemas refuse, in every version."""
    refused = {"id"} if "id" in action and not isinstance(action["id"], str) else set()
    if "depends_on" in action:
        declared = action["depends_on"]
        if not isinstance(declared, list) or not all(isinstance(i, str) for i in declared):
            refused.add("depends_on")
    for rule in V5_REQUIRED_FIELDS:
        if rule.kind != action.get("action") or rule.field not in action:
            continue
        value = action[rule.field]
        # An empty line or value is an expectation too: the place was empty.
        if not isinstance(value, str) or (rule.field.endswith("_sha256") and not SHA256_HEX.fullmatch(value)):
            refused.add(rule.field)
    return refused


def problems(action: dict, schema_version) -> tuple[set[str], set[str]]:
    """(missing fields, invalid fields) of ``action`` in a set of ``schema_version``.

    The caller has checked that the kind is known.
    """
    kind = action.get("action")
    missing = REQUIRED_FIELDS_BY_KIND[kind] - set(action)
    invalid = _refused_values(action)
    if kind == "edit_frontmatter":
        missing |= _edit_frontmatter_missing(action)
    if kind in ANCHORED_KINDS:
        missing |= _anchor_missing(action)
    if kind == "insert_under_marker" and "placement" in action and action["placement"] not in INSERT_PLACEMENTS:
        invalid.add("placement")
    if kind == "edit_note_text" and "occurrence" in action and action["occurrence"] not in EDIT_OCCURRENCES:
        invalid.add("occurrence")
    if action.get(NEVER_EMPTY.get(kind)) == "":
        invalid.add(NEVER_EMPTY[kind])
    if kind == "link_to_moc" and "new_section" in action and action.get("placement") == "inside":
        # Hashi cannot write a new heading into a callout.
        invalid.add("placement (inside with new_section)")
    if action.get("dropped") is True and action.get("applied") is True:
        invalid.add("applied (with dropped)")
    if schema_version == GUARDED_VERSION:
        missing |= {rule.field for rule in V5_REQUIRED_FIELDS if _applies(rule, action) and rule.field not in action}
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


def _failure(position: int, action, schema_version, later: list[str]) -> Optional[str]:
    """What is wrong with the action at ``position``, or None."""
    where = f"/actions/{position}"
    if not isinstance(action, dict):
        return f"{where} not an object"
    ident = action.get("id") if isinstance(action.get("id"), str) else "?"
    kind = action.get("action")
    if not isinstance(kind, str):
        return f"{where} {ident} unknown kind: not a string"
    if kind not in REQUIRED_FIELDS_BY_KIND:
        return f"{where} {ident} unknown kind: {kind!r}"
    missing, invalid = problems(action, schema_version)
    invalid |= {f"depends_on ({named} runs later)" for named in later}
    if not missing and not invalid:
        return None
    parts = ([f"missing: {sorted(missing)}"] if missing else []) + ([f"invalid: {sorted(invalid)}"] if invalid else [])
    return f"{where} {ident} ({kind}) {' '.join(parts)}"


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

    actions = doc.get("actions") if isinstance(doc, dict) else None
    if not isinstance(actions, list):
        print(f"  [FAIL] {'/actions not a list' if isinstance(doc, dict) else 'not an object'}", file=sys.stderr)
        print("instructions-dryrun: 1 failures", file=sys.stderr)
        return 1
    schema_version = doc.get("schema_version")
    known_version = schema_version in KNOWN_VERSIONS
    if not args.quiet:
        print(f"instructions-dryrun: {path}")
        print(f"  schema_version: {schema_version if known_version else '?'}")
        print(f"  generated:      {doc.get('generated')}")
        print(f"  profile:        {doc.get('profile')}")
        print(f"  action_count:   {doc.get('action_count')} (actual: {len(actions)})")
        print()

    failures = 0
    if not known_version:
        print('  [FAIL] /schema_version not one of "3", "4", "5"', file=sys.stderr)
        failures += 1
    for position, (action, later) in enumerate(zip(actions, later_dependencies(actions))):
        failure = _failure(position, action, schema_version, later)
        if failure:
            print(f"  [FAIL] {failure}", file=sys.stderr)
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
