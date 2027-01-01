# set_check.py — whether Hashi would accept an instruction set, asked before it is delivered.
# version: 0.2.0
"""The rules every instruction set must meet (spec 052, PRD F7-AC1).

Hashi refuses a whole set for one wrong action, and only when the user applies it. Every producer therefore asks
``require_deliverable`` right before it writes a set, and ``instructions-dryrun.py`` reports the same findings for a
file. Two layers: the rules below, which need no package and name what the schema cannot express (a dependency on an
action that runs later, one id twice, a new section inside a callout), and Hashi's own schema, when ``jsonschema`` and
the vendored copy are there. Without them the rules still run, and one line on stderr says what was not checked.

A finding names the position, id and kind of the action and the fields, never a value: a value can be the user's text.
A set Hashi has worked on (``applied``, ``dropped``) and the older versions "3" and "4" are valid.

No Kado, no clock; reads the schema file only.

Design notes: docs/tomo/scripts/lib/set_check.md
"""
from __future__ import annotations

import functools
import json
import re
import sys
from pathlib import Path
from typing import NamedTuple, Optional

try:
    import jsonschema
except ImportError:  # pragma: no cover - the image and the test environment have it
    jsonschema = None

SCHEMA_PATH = Path(__file__).resolve().parents[2] / "schemas" / "hashi-instructions.schema.json"

REQUIRED_FIELDS_BY_KIND = {
    "move_note": {"id", "action", "source", "destination", "title"},
    "move_asset": {"id", "action", "source", "destination"},
    "link_to_moc": {"id", "action", "target_moc", "anchor", "placement", "line_to_add"},
    "add_relationship": {"id", "action", "target_moc_path", "marker", "line"},
    "update_tracker": {"id", "action", "daily_note_path", "date", "field", "value", "syntax"},
    "update_log_entry": {"id", "action", "daily_note_path", "date", "section", "position", "content"},
    "update_log_link": {"id", "action", "daily_note_path", "date", "section", "position", "target_stem"},
    "create_moc": {"id", "action", "source", "destination", "title"},
    "delete_source": {"id", "action", "source_path", "reason", "depends_on"},
    "skip": {"id", "action", "source_path"},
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


# ── Hashi's schema ───────────────────────────────────────────────────────────


def _pattern(validator, pattern, instance, _schema):
    """``pattern`` as JavaScript reads it: its ``$`` does not match before a final newline, Python's does."""
    if validator.is_type(instance, "string") and not re.search(re.sub(r"(?<!\\)\$$", r"\\Z", pattern), instance):
        yield jsonschema.ValidationError("pattern")


@functools.lru_cache(maxsize=1)
def _schema() -> Optional[dict]:
    """The vendored schema; None when it cannot be used, so that a broken install does not stop every delivery.

    Read once per run, so the user is told once.
    """
    if jsonschema is not None:
        try:
            schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
            if _is_whole(schema):
                return schema
        except (OSError, ValueError, RecursionError):
            pass
    reason = "jsonschema is not installed" if jsonschema is None else f"{SCHEMA_PATH.name} is missing or damaged"
    print(f"set-check: Hashi's schema was not checked ({reason}); unknown fields and wrong formats go unnoticed. "
          "Run update-tomo.", file=sys.stderr)
    return None


def _is_whole(schema: object) -> bool:
    """Whether the file is a schema and has the parts that are asked."""
    if not isinstance(schema, dict) or not isinstance(schema.get("properties"), dict):
        return False
    kinds = schema.get("$defs")
    if not isinstance(kinds, dict) or not all(isinstance(kinds.get(kind), dict) for kind in KIND_ORDER):
        return False
    try:
        jsonschema.Draft202012Validator.check_schema(schema)
    except jsonschema.SchemaError:
        return False
    return True


def schema_checked() -> bool:
    """Whether the findings of this run also cover Hashi's schema."""
    return _schema() is not None


@functools.lru_cache(maxsize=None)
def _validator(part: str):
    """A validator for ``set`` (all of it), ``envelope`` (without the actions) or one kind of action."""
    schema = _schema()
    if part == "envelope":
        schema = {k: v for k, v in schema.items() if k not in ("if", "then")}
        schema["properties"] = {**schema["properties"], "actions": {}, "schema_version": {}}
    elif part != "set":
        schema = {"$defs": schema["$defs"], "$ref": f"#/$defs/{part}"}
    return jsonschema.validators.extend(jsonschema.Draft202012Validator, {"pattern": _pattern})(schema)


def _schema_problems(part: str, instance: dict) -> tuple[set[str], set[str]]:
    """(missing fields, invalid fields) by Hashi's schema; both empty when it cannot be asked."""
    missing: set[str] = set()
    invalid: set[str] = set()
    for error in _validator(part).iter_errors(instance) if _schema() else ():
        inside = [step for step in error.absolute_path if isinstance(step, str)]
        if error.validator == "required":
            missing |= {".".join([*inside, name]) for name in error.validator_value if name not in error.instance}
        elif error.validator == "additionalProperties":
            invalid |= {f"{'.'.join([*inside, name])} (unknown field)"
                        for name in error.instance if name not in error.schema.get("properties", {})}
        else:
            invalid.add(".".join(inside) or COMBINATION)
    return missing, invalid


COMBINATION = "fields that do not go together"


# ── The whole set ────────────────────────────────────────────────────────────


def _is_json(action: dict) -> bool:
    """Whether the action can be written as JSON in UTF-8: Python also holds NaN and half of a character pair."""
    try:
        json.dumps(action, ensure_ascii=False, allow_nan=False).encode("utf-8")
    except (ValueError, RecursionError):
        return False
    return True


def _failure(position: int, action, schema_version, later: list[str], repeated: bool) -> Optional[str]:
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
    if repeated:
        invalid.add("id (stands twice)")
    if _is_json(action):
        also_missing, also_invalid = _schema_problems(kind, action)
        missing |= also_missing
        invalid |= also_invalid if not (missing or invalid) else also_invalid - {COMBINATION}
    else:
        invalid.add("text or a number that is no JSON")
    return f"{where} {ident} ({kind}) {_fields(missing, invalid)}" if missing or invalid else None


def _fields(missing: set[str], invalid: set[str]) -> str:
    return " ".join(([f"missing: {sorted(missing)}"] if missing else [])
                    + ([f"invalid: {sorted(invalid)}"] if invalid else []))


def action_failures(actions: list, schema_version) -> list[Optional[str]]:
    """Per action, what is wrong with it, or None."""
    ids = [a.get("id") if isinstance(a, dict) and isinstance(a.get("id"), str) else None for a in actions]
    return [
        _failure(position, action, schema_version, later, ids[position] is not None and ids[position] in ids[:position])
        for position, (action, later) in enumerate(zip(actions, later_dependencies(actions)))
    ]


def envelope_failures(doc) -> list[str]:
    """What is wrong with the set around its actions."""
    if not isinstance(doc, dict):
        return ["not an object"]
    if not isinstance(doc.get("actions"), list):
        return ["/actions not a list"]
    found = [] if doc.get("schema_version") in KNOWN_VERSIONS else ['/schema_version not one of "3", "4", "5"']
    missing, invalid = _schema_problems("envelope", doc)
    missing.discard("schema_version")
    return found + ([f"/ {_fields(missing, invalid)}"] if missing or invalid else [])


def set_failures(doc) -> list[str]:
    """Everything Hashi would refuse in ``doc``; empty for a set it accepts."""
    found = envelope_failures(doc)
    if isinstance(doc, dict) and isinstance(doc.get("actions"), list):
        found += [f for f in action_failures(doc["actions"], doc.get("schema_version")) if f]
    if not found and _schema() and not _validator("set").is_valid(doc):
        # The parts above are the whole schema; should Hashi add a rule elsewhere, this still stops the set.
        found.append("the set does not match Hashi's schema")
    return found


class SetRefused(Exception):
    """The set would be refused by Hashi and was not delivered. The findings are on stderr."""


def require_deliverable(instruction_set: dict | str, script: str) -> None:
    """Raise ``SetRefused`` when Hashi would refuse the set, and name every finding on stderr.

    Call it right before the first file of a delivery is written. ``instruction_set`` is the set or its JSON text.
    """
    doc = json.loads(instruction_set) if isinstance(instruction_set, str) else instruction_set
    found = set_failures(doc)
    if not found:
        return
    print(f"{script}: this is not a valid instruction set for Hashi; it was not delivered:", file=sys.stderr)
    for line in found:
        print("  " + line.encode("ascii", "backslashreplace").decode("ascii"), file=sys.stderr)
    raise SetRefused(f"{len(found)} problem(s)")
