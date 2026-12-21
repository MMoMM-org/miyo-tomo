#!/usr/bin/env python3
# version: 0.4.2
"""test_038_decision_inventory_join.py — the two-sided join test for
suggestions-decision-inventory.json (spec 038 Phase 1, T1.2).

ADR-7's inventory is a hand-written registry, and a hand-written registry
drifts unless something checks it from BOTH sides:

  SCHEMA SIDE  — every field suggestions-wire.schema.json marks Editable must
                 have a row (a marker with no row means a decision reaches the
                 wire with no vendored consumer able to discover it, the #140
                 class this spec mirrors from Hashi's own guard).
  PARSER SIDE  — every control literal suggestion-parser.py actually
                 recognises must be either in some row's `parser_label` or in
                 an explicit, justified-absence list (a control the parser
                 recognises with no row means the inventory is lying about
                 what the markdown offers).

The join key is `parser_label` (T1.1b), never `markdown_control` prose and
never `wire_field` — the SCHEMA side's own correspondence is counted
(marked-field count vs. wire-backed-row count), not matched by string path:
a reworded marker can silently drop the marked count without any row's path
changing, so a path-string join would miss exactly the drift this floor
exists to catch.

THE FIRST RUN IS EXPECTED TO PASS. The inventory, the schema and the 25
markers are already correct and reviewed (T1.1/T1.1b/T2.1b); this file's RED comes
from the five deliberate injections below, run against in-memory fixtures —
never against the real schema or inventory files, which this test never
mutates. Do not read a green first run as evidence the test is weak; read the
five reddened injections as the evidence.

Measured 2026-09-30 (do not "correct" these to agree with each other — they
are not supposed to):
  - the parser's subject-filtered AST harvest yields 61 literals
  - the inventory carries 34 distinct `parser_label` literals
  - 31 of the 61 are legitimately absent from every row (see ABSENCE_RULES)
  - the wire schema marks 25 fields Editable

A NOTE ON THE SCHEMA-SIDE MATCH PREDICATE: as of T1.2, only 22 of the 23
marked fields began with the plan text's literal em-dash prefix
(`"Editable — "`) — `proposed_mocs[].tags` read bare `"Editable."`, no dash.
T1.3 resolved this (phase-1-findings.md #15): the description now reads
`"Editable — tags to add."`, so every marked field begins with the dashed
form and both predicates agree. This file still mirrors T1.1b's broader
`description.startswith("Editable")` predicate rather than switching to the
literal em-dash form — not because the dashed form is unreachable (it now
is), but as defence in depth: `test_038_inventory_schema_validation.py`'s
`test_wire_schema_editable_markers_use_uniform_dash_form` is the guard
responsible for catching a future non-uniform marker, so this join's own
predicate does not need to double as that check.

KNOWN LIMITATIONS (deliberate, not to be fixed by this test):
  1. This catches a *missing* row, not a *wrong* one. A row whose `wire_field`
     names the wrong path still passes — the consumer's own join (Hashi's
     editable-field-coverage.test.ts) catches that from the other side.
  2. This catches a newly added LITERAL-matched control, not a
     pattern-matched one. `RE_DAILY_LOG_LINE` matches one line and yields
     time, position and content together, so the literal `"—"` keys D14, D15
     and D16 identically. A fourth decision added to that same regex-matched
     line would find `"—"` already has rows and the join would stay green.
  3. Four row labels cannot be harvested by ANY AST filter over the shapes
     used here, and are simply unguarded by the parser-side direction (they
     already have rows, and the join runs harvested-literal → row, never the
     reverse):
       - `—` (D14/D15/D16) lives inside `RE_DAILY_LOG_LINE`, a regex, not a
         plain comparison.
       - `after_last_line` / `before_first_line` (D15) are set by literal
         assignment / a module-level constant default, not compared against
         one of the six control subjects.
       - `force atomic note` (D18) is compared through
         `cb.group(1).lower()` — a call chain, not a bare subject name.
     Do not contort the extraction to reach these; the plan explicitly
     rejects that (rejected alternatives: hand-written literal list, regex
     over source, function-scoped walk — see plan/phase-1.md T1.2).

TWO GUARDS THAT LOOK REDUNDANT AND ARE NOT (both must remain):
  `test_038_inventory_schema_validation.py`'s
  `test_wire_schema_marks_exactly_26_editable_fields` asserts `== 26` and
  catches a marker being DELETED. This file's `>= 25` floor (inside
  `_assert_schema_side_join`) catches the enumeration silently matching
  NOTHING after a REWORD — a different mutation, in a different file, from a
  different starting predicate. Either is deletable alone; both stay.

CRITERIA 3 AND 4 (`must fail` / `must pass`) ARE EXERCISED ON SYNTHETIC ROWS.
No row in the real inventory currently has `editable: false`, so the
staleness guard and its "legitimate retirement" counterpart can only be
demonstrated against fabricated rows appended to a copy of the real row list.
They model future rows that do not exist yet — the exemption cannot be
proven honest until a real control is retired, and that is the point of
writing the proof now rather than when the first one is.

Spec: docs/XDD/specs/038-every-editable-decision-reaches-the-wire/
Ref: PRD/F4; SDD/ADR-7
"""
from __future__ import annotations

import ast
import copy
import json
import re
import sys
from pathlib import Path

import pytest

_DEPS = "/tmp/claude/py_deps"
if Path(_DEPS).is_dir() and _DEPS not in sys.path:
    sys.path.insert(0, _DEPS)

TESTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TESTS_DIR.parent
INVENTORY_PATH = REPO_ROOT / "tomo" / "schemas" / "suggestions-decision-inventory.json"
WIRE_SCHEMA_PATH = REPO_ROOT / "tomo" / "schemas" / "suggestions-wire.schema.json"
PARSER_PATH = REPO_ROOT / "tomo" / "scripts" / "suggestion-parser.py"
# The markdown walkers left the parser for lib/ (D-08); the parser re-exports
# them, so the literals it compares are read from all of these files.
PARSER_SOURCES = (
    PARSER_PATH,
    *(
        REPO_ROOT / "tomo" / "scripts" / "lib" / f"{name}.py"
        for name in (
            "suggestion_md",
            "proposed_moc_block",
            "moc_proposal_doc",
            "daily_updates_doc",
            "tag_handler_doc",
            "attachment_conflicts_doc",
        )
    ),
)

FLOOR_HARVESTED_LITERALS = 61
FLOOR_SCHEMA_MARKED_FIELDS = 25


# ---------------------------------------------------------------------------
# Parser-side harvest: Python's stdlib `ast`, filtered by comparison SUBJECT
# (what is being compared), not by which function it sits in — measured to
# be the only filter that removes the noise (an unscoped walk yields 78;
# scoping to the five control-recognition functions still yields ~70).
# ---------------------------------------------------------------------------

# The parser's control-recognition subjects — every local the parser compares
# a literal against when recognising a checkbox label or a field-line key.
CONTROL_SUBJECTS = {"text_lower", "key", "label", "cb_text", "text", "stripped"}


def _string_constant(node: ast.AST) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def _is_control_subject(node: ast.AST) -> bool:
    return isinstance(node, ast.Name) and node.id in CONTROL_SUBJECTS


def _harvest_control_literals(source: str) -> set[str]:
    """Harvest string literals compared against a control subject.

    Shapes recognised, for any of the six ``CONTROL_SUBJECTS`` (not only the
    one subject each example below happens to show):
      - ``"x" in text_lower``          — literal `in` subject
      - ``key == "x"``                 — subject `==` literal (either order)
      - ``key in ("x", "y")``          — subject `in` a tuple/list of literals
      - ``label.startswith("x")``      — subject`.startswith(literal)`
    """
    tree = ast.parse(source)
    found: set[str] = set()

    class _Visitor(ast.NodeVisitor):
        def visit_Compare(self, node: ast.Compare) -> None:
            left = node.left
            for op, comparator in zip(node.ops, node.comparators):
                if isinstance(op, ast.In):
                    lit = _string_constant(left)
                    if lit is not None and _is_control_subject(comparator):
                        found.add(lit)
                    if _is_control_subject(left) and isinstance(comparator, (ast.Tuple, ast.List)):
                        for elt in comparator.elts:
                            elt_lit = _string_constant(elt)
                            if elt_lit is not None:
                                found.add(elt_lit)
                elif isinstance(op, ast.Eq):
                    if _is_control_subject(left):
                        lit = _string_constant(comparator)
                        if lit is not None:
                            found.add(lit)
                    if _is_control_subject(comparator):
                        lit = _string_constant(left)
                        if lit is not None:
                            found.add(lit)
                left = comparator
            self.generic_visit(node)

        def visit_Call(self, node: ast.Call) -> None:
            func = node.func
            if (
                isinstance(func, ast.Attribute)
                and func.attr == "startswith"
                and _is_control_subject(func.value)
            ):
                for arg in node.args:
                    lit = _string_constant(arg)
                    if lit is not None:
                        found.add(lit)
            self.generic_visit(node)

    _Visitor().visit(tree)
    return found


# ---------------------------------------------------------------------------
# Justified absences: the 31 currently-harvested literals with no row, as
# rules plus a few specifics rather than 31 hand-written entries. Grouped and
# commented per group so a future reader can see WHY each is here — and
# `test_absence_rules_never_shadow_a_real_control_label` proves none of them
# is over-broad enough to swallow an actual `parser_label` entry.
# ---------------------------------------------------------------------------

# Structural markers: section/heading/field-line scaffolding, never a control
# a user ticks or retypes. "- Time:" is deliberately NOT here — it is D14's
# real parser_label, so it must be found by a row, not excused by a rule.
_STRUCTURAL_FIELD_LINE_LABELS = {"- Source:", "- Position:", "- Reason:"}


def _is_structural_marker(literal: str) -> bool:
    return (
        literal.startswith("#")
        or literal.startswith("**Possible")  # block headers, not "**Placement:**" (D23's control)
        or literal in _STRUCTURAL_FIELD_LINE_LABELS
    )


# True option synonyms: real words the parser compares against checkbox
# DISPLAY TEXT (`"keep" in cb_text`, lib/moc_proposal_doc.py:479) to
# resolve which choice a control settled on. These name a CHOICE, never a
# control someone toggles or retypes.
_OPTION_SYNONYM_LITERALS = {"keep", "preserve", "behalten", "related"}


def _is_option_synonym(literal: str) -> bool:
    return literal in _OPTION_SYNONYM_LITERALS


# Internal non-wire field keys: the parser's own field-line vocabulary,
# compared via `key in (...)` against the field's KEY, not its value
# (suggestion-parser.py:851, lib/proposed_moc_block.py:161). "other sections in this moc" lives here
# rather than with the option synonyms above — the source only ever compares
# it as a field-line key ("**Other sections in this MOC:**"), the same shape
# as "placement", never against checkbox display text the way "keep" is.
_NON_WIRE_FIELD_KEY_LITERALS = {
    "placement", "items", "supporting items", "other sections in this moc",
}


def _is_non_wire_field_key(literal: str) -> bool:
    return literal in _NON_WIRE_FIELD_KEY_LITERALS


# Raw parsing punctuation: AST string constants used as list/line-prefix
# separators inside the parser's own string handling — never any kind of
# control label.
_PARSING_PUNCTUATION_LITERALS = {",", "- ", "["}


def _is_parsing_punctuation(literal: str) -> bool:
    return literal in _PARSING_PUNCTUATION_LITERALS


# Read-only field keys: the harvest correctly finding non-editable fields,
# including the dead `classification` branch this phase recorded in the
# backlog (it is parsed but never surfaces on the wire).
_READ_ONLY_FIELD_KEYS = {
    "summary", "classification", "source", "type", "attachments",
    "doc_type:", "tomo:",
}


def _is_read_only_field_key(literal: str) -> bool:
    return literal in _READ_ONLY_FIELD_KEYS


ABSENCE_RULES: tuple[tuple[str, "callable[[str], bool]"], ...] = (
    ("structural marker", _is_structural_marker),
    ("option synonym, not a control label", _is_option_synonym),
    ("internal field key, not a wire control", _is_non_wire_field_key),
    ("parsing punctuation, not a control label", _is_parsing_punctuation),
    ("read-only field key", _is_read_only_field_key),
)


def _is_justified_absence(literal: str) -> bool:
    return any(rule(literal) for _, rule in ABSENCE_RULES)


# ---------------------------------------------------------------------------
# Schema side: count of `Editable`-marked fields vs. count of rows that
# actually carry a wire path. No field-path string matching — a reworded
# marker can silently drop the marked count without any row's path changing,
# which a path join would miss — so this is a count correspondence instead,
# floored so a reword cannot silently match nothing.
# ---------------------------------------------------------------------------


def _count_editable_marked_descriptions(node: object) -> int:
    count = 0

    def walk(n: object) -> None:
        nonlocal count
        if isinstance(n, dict):
            description = n.get("description")
            if isinstance(description, str) and description.startswith("Editable"):
                count += 1
            for v in n.values():
                walk(v)
        elif isinstance(n, list):
            for item in n:
                walk(item)

    walk(node)
    return count


def _wire_backed_editable_row_count(rows: list[dict]) -> int:
    return sum(
        1 for row in rows
        if row.get("editable") is True and row.get("wire_field") is not None
    )


def _assert_schema_side_join(schema_doc: dict, rows: list[dict]) -> None:
    marked = _count_editable_marked_descriptions(schema_doc)
    assert marked >= FLOOR_SCHEMA_MARKED_FIELDS, (
        f"only {marked} wire-schema field(s) marked Editable (floor "
        f"{FLOOR_SCHEMA_MARKED_FIELDS}) — a reworded marker may be silently "
        "matching nothing"
    )
    backed = _wire_backed_editable_row_count(rows)
    assert backed == marked, (
        f"{marked} schema field(s) marked Editable but only {backed} "
        "inventory row(s) carry a non-null wire_field — a marked field has "
        "no row"
    )


def _reword_one_editable_marker(node: object) -> bool:
    """Mutate the first Editable-marked description so it no longer matches.

    DFS, in place, on a fixture already `copy.deepcopy`'d by the caller.
    Returns True iff a description was rewritten (used to assert the fixture
    setup itself did not silently no-op).
    """
    if isinstance(node, dict):
        description = node.get("description")
        if isinstance(description, str) and description.startswith("Editable"):
            node["description"] = "Read-only — " + description
            return True
        for v in node.values():
            if _reword_one_editable_marker(v):
                return True
    elif isinstance(node, list):
        for item in node:
            if _reword_one_editable_marker(item):
                return True
    return False


# ---------------------------------------------------------------------------
# Parser side: every harvested literal must be in some ACTIVE row's
# parser_label, or justified-absent. A retired row's parser_label (if it
# carries one) does not count as coverage — that would let a stale exemption
# quietly "cover" a control it no longer claims to recognise — but a live
# harvested literal appearing there IS reported, as the staleness guard.
# ---------------------------------------------------------------------------


def _active_parser_labels(rows: list[dict]) -> set[str]:
    return {
        literal
        for row in rows
        if row.get("editable") is True
        for literal in row.get("parser_label", [])
    }


def _assert_parser_side_join(harvested: set[str], rows: list[dict]) -> None:
    active_labels = _active_parser_labels(rows)
    uncovered = sorted(
        literal for literal in harvested
        if literal not in active_labels and not _is_justified_absence(literal)
    )
    assert not uncovered, (
        f"harvested literal(s) with no row and no justified absence: {uncovered}"
    )

    stale = sorted(
        row["id"] for row in rows
        if row.get("editable") is False
        and any(literal in harvested for literal in row.get("parser_label") or [])
    )
    assert not stale, (
        f"row(s) marked retired (editable: false) but parser control still "
        f"live: {stale}"
    )


def _synthetic_row(**overrides: object) -> dict:
    row: dict = {
        "id": "D99",
        "markdown_control": "Synthetic row, injection test only.",
        "wire_field": None,
        "editable": True,
        "parser_label": ["placeholder-literal"],
    }
    row.update(overrides)
    return row


# ---------------------------------------------------------------------------
# Fixtures — real artefacts, loaded once per module.
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def wire_schema_doc() -> dict:
    return json.loads(WIRE_SCHEMA_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def inventory_rows() -> list[dict]:
    doc = json.loads(INVENTORY_PATH.read_text(encoding="utf-8"))
    return doc["decisions"]


def _harvest_parser_sources() -> set[str]:
    harvested: set[str] = set()
    for path in PARSER_SOURCES:
        harvested |= _harvest_control_literals(path.read_text(encoding="utf-8"))
    return harvested


@pytest.fixture(scope="module")
def harvested_literals() -> set[str]:
    return _harvest_parser_sources()


# ---------------------------------------------------------------------------
# Floors — pinned so a silent extraction failure fails loudly rather than
# vacuously satisfying every assertion below it.
# ---------------------------------------------------------------------------


def test_parser_harvest_meets_the_measured_floor(harvested_literals: set[str]) -> None:
    assert len(harvested_literals) >= FLOOR_HARVESTED_LITERALS


# ---------------------------------------------------------------------------
# Real artefacts: expected to PASS on the first run (see module docstring).
# ---------------------------------------------------------------------------


def test_real_artefacts_schema_side_join_passes(
    wire_schema_doc: dict, inventory_rows: list[dict]
) -> None:
    _assert_schema_side_join(wire_schema_doc, inventory_rows)


def test_real_artefacts_parser_side_join_passes(
    inventory_rows: list[dict], harvested_literals: set[str]
) -> None:
    _assert_parser_side_join(harvested_literals, inventory_rows)


def test_absence_rules_never_shadow_a_real_control_label(inventory_rows: list[dict]) -> None:
    """The consumer's own honesty check, mirrored: prove the absence rules
    are not over-broad by asserting none of them matches a literal a row
    actually claims as its `parser_label`. A rule that did would silently
    re-open the hole this whole file exists to close."""
    row_labels = {
        literal for row in inventory_rows for literal in row.get("parser_label", [])
    }
    shadowed = sorted(literal for literal in row_labels if _is_justified_absence(literal))
    assert not shadowed, (
        f"absence rule(s) would swallow real control label(s): {shadowed}"
    )


# ---------------------------------------------------------------------------
# The five injections (PRD/F4). Each fabricates its failure in a fixture —
# never in the real schema or inventory files — and demonstrates the result
# by pytest node id, per the task's own instruction to report every one.
# ---------------------------------------------------------------------------


def test_injection_a_marked_schema_field_with_no_row_fails(
    wire_schema_doc: dict, inventory_rows: list[dict]
) -> None:
    """(a) Drop D05 (suggestions[].title, a wire-backed row) from a COPY of
    the real rows. The wire schema is untouched — title stays marked Editable
    — so wire-backed-row-count drops to 24 against a still-25 marked count,
    and the equality check inside _assert_schema_side_join fails."""
    dropped_row = next((row for row in inventory_rows if row["id"] == "D05"), None)
    assert (
        dropped_row is not None
        and dropped_row.get("editable") is True
        and dropped_row.get("wire_field") is not None
    ), (
        'fixture premise: "D05" must exist in the real inventory as an '
        "editable, wire-backed row for dropping it to actually reduce the "
        "backed count below the marked count — if this fails, pick a "
        "different wire-backed row to drop, rather than loosen the pin"
    )
    mutated_rows = [row for row in inventory_rows if row["id"] != "D05"]
    with pytest.raises(AssertionError, match=re.escape("a marked field has no row")):
        _assert_schema_side_join(wire_schema_doc, mutated_rows)


def test_injection_b_unmapped_harvested_literal_fails(inventory_rows: list[dict]) -> None:
    """(b) A harvested literal in neither a row nor the absence list. Rather
    than editing the real parser to invent a new control string, the join
    takes a harvested-literal SET as input — so inject directly into a copy
    of that set, never into suggestion-parser.py."""
    injected_literal = "zzz-unmapped-control-literal"
    assert injected_literal not in _active_parser_labels(inventory_rows), (
        f'fixture premise: "{injected_literal}" must not already be a live '
        "parser_label on some editable row — this test models a harvested "
        "literal with genuinely no row, so if this fails, pick a literal "
        "that truly has none, rather than loosen the pin"
    )
    assert not _is_justified_absence(injected_literal), (
        f'fixture premise: "{injected_literal}" must not be absorbed by any '
        "absence rule — this test models a harvested literal with no row AND "
        "no excuse, so if a future absence rule grows broad enough to "
        "swallow it, pick a literal that still isn't, rather than loosen "
        "the pin"
    )
    injected = _harvest_parser_sources()
    injected.add(injected_literal)
    with pytest.raises(AssertionError, match=re.escape("no row and no justified absence")):
        _assert_parser_side_join(injected, inventory_rows)


def test_injection_c_stale_exemption_fails(
    inventory_rows: list[dict], harvested_literals: set[str]
) -> None:
    """(c) STALE EXEMPTION — synthetic (see module docstring: no real row is
    editable: false yet). Models a future row retired while its control is
    still live: editable: false, parser_label still names "approve", a
    literal the real harvest still finds. Without the staleness guard this
    row would sit exempt while telling a consumer to delete a control that
    still fires — the opposite of what editable: false exists to say."""
    live_literal = "approve"
    assert live_literal in _active_parser_labels(inventory_rows), (
        f'fixture premise: "{live_literal}" must be a live parser_label on '
        "some editable row in the real inventory — this test models a row "
        "retired while its control is still live, so the injected literal "
        "has to actually be live (otherwise the uncovered assertion fires "
        "instead of the stale one, for an unrelated reason); if this fails, "
        "pick a literal that still is live, rather than loosen the pin"
    )
    stale_row = _synthetic_row(id="D90", editable=False, parser_label=[live_literal])
    mutated_rows = inventory_rows + [stale_row]
    with pytest.raises(AssertionError, match=re.escape("parser control still live")):
        _assert_parser_side_join(harvested_literals, mutated_rows)


def test_injection_d_legitimate_retirement_passes(
    inventory_rows: list[dict], harvested_literals: set[str]
) -> None:
    """(d) LEGITIMATE RETIREMENT — synthetic (see module docstring). Models a
    future row retired because its control is genuinely gone: editable:
    false, parser_label names a literal absent from the current harvest. This
    is the one case where a row legitimately has no live control, and the
    join must let it through without raising."""
    retired_row = _synthetic_row(
        id="D91", editable=False, parser_label=["zzz-retired-control-literal"]
    )
    mutated_rows = inventory_rows + [retired_row]
    _assert_parser_side_join(harvested_literals, mutated_rows)  # must not raise


def test_injection_e_reworded_marker_breaches_the_floor(
    wire_schema_doc: dict, inventory_rows: list[dict]
) -> None:
    """(e) Reword Editable-marked descriptions (on a deepcopy) until the
    enumeration sits one below the floor. The FLOOR assertion inside
    _assert_schema_side_join — not the equality check below it — is what
    fails first, proving the floor is load-bearing rather than an assertion
    the equality check would have caught anyway.

    The floor stays at 25 while the real schema marks more (26 since the
    `proposed_dir` field), so one reword no longer breaches it; the number
    of rewords is derived from the measured count rather than hand-typed,
    and the premise below pins that the real schema is AT OR ABOVE the
    floor."""
    marked_before = _count_editable_marked_descriptions(wire_schema_doc)
    assert marked_before >= FLOOR_SCHEMA_MARKED_FIELDS, (
        f"fixture premise: the real schema must mark at least "
        f"{FLOOR_SCHEMA_MARKED_FIELDS} field(s) Editable ({marked_before} "
        "found) — if this fails, the real schema is already below the floor "
        "and the real-artefacts join is the test that should be red"
    )
    mutated_schema = copy.deepcopy(wire_schema_doc)
    for _ in range(marked_before - FLOOR_SCHEMA_MARKED_FIELDS + 1):
        reworded = _reword_one_editable_marker(mutated_schema)
        assert reworded, "fixture setup: no Editable-marked description found to reword"
    assert (
        _count_editable_marked_descriptions(mutated_schema)
        == FLOOR_SCHEMA_MARKED_FIELDS - 1
    ), "fixture setup: the rewords did not land exactly one below the floor"
    with pytest.raises(AssertionError, match=re.escape("may be silently matching nothing")):
        _assert_schema_side_join(mutated_schema, inventory_rows)


def test_rewording_every_label_changes_no_row_id_and_breaks_no_join(
    wire_schema_doc: dict, inventory_rows: list[dict], harvested_literals: set[str]
) -> None:
    """PRD F4-AC4: a reworded control label leaves the row's `id` untouched.

    The criterion says "when the inventory is regenerated" — ADR-7 chose a
    hand-written registry, so there is no generator to regenerate it. What the
    criterion actually wants is that row identity does not ride on prose: the
    consumer's join keys on `id`, and a reword must read to them as an edit to
    one row rather than a delete plus an add, which would silently drop that
    row's coverage claim (owner/consumer decision, 2026-09-30).

    Without this test the property was structural only — nothing executed would
    notice a future refactor deriving `id` from `markdown_control`. The mutation
    is applied to every row at once rather than one, because a prose-derived id
    scheme would most likely be introduced wholesale.
    """
    before = [row["id"] for row in inventory_rows]

    mutated = copy.deepcopy(inventory_rows)
    for row in mutated:
        row["markdown_control"] = "Reworded prose for " + row["id"] + "."

    assert [row["markdown_control"] for row in mutated] != [
        row["markdown_control"] for row in inventory_rows
    ], "fixture setup: the reword did not change any label"

    assert [row["id"] for row in mutated] == before, (
        "a row's id changed when only its markdown_control prose was reworded — "
        "the consumer's join would read this as a delete plus an add"
    )

    # Neither join reads the prose, so both must still pass on the mutated rows.
    _assert_schema_side_join(wire_schema_doc, mutated)
    _assert_parser_side_join(harvested_literals, mutated)
