#!/usr/bin/env python3
# version: 0.1.0
"""test_052_wire_docs.py — the wire reference, the release notes and the WHY pages of spec 052 (T4.3, PRD F7-AC5).

What the wire holds comes from the schemas, never from a list in this file. A mutation falsifies:

- a field that is not described where its kind is, or one the schema does not know: `test_every_field_*`,
  `test_no_field_is_described_*`;
- a field that is required in v5 and not called so: `test_a_field_v5_requires_*`;
- an example Hashi would refuse: `test_every_example_fits_the_schema`;
- a tracker example the rules read otherwise, a reason of a deletion the code does not write: `test_the_tracker_*`,
  `test_every_reason_*`;
- a sentence of `PINS` cut or doubled: `test_the_page_says_it_once`; an outdated one back: `test_an_outdated_*`;
- the steps of the update in another order: `test_the_update_has_one_order`;
- a library without a WHY page: `test_every_library_has_its_why_page`.

The rebuild steps themselves run in test_052_rebuild_inbox.py, _documents.py and _review.py.
"""
from __future__ import annotations

import ast
import json
import re
import sys
from functools import lru_cache
from pathlib import Path

import jsonschema
import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tomo" / "scripts"))

from lib.tracker_values import current_value  # noqa: E402

DOCS, SCHEMAS = REPO / "docs", REPO / "tomo" / "schemas"
WIRE, NOTES, INDEX = DOCS / "instructions-json.md", DOCS / "release-notes.md", DOCS / "README.md"
CHANGELOG, BACKLOG = REPO / "tomo" / "CHANGELOG.md", DOCS / "XDD" / "backlog.md"
SCHEMA = json.loads((SCHEMAS / "instructions.schema.json").read_text(encoding="utf-8"))
SUGGESTIONS = json.loads((SCHEMAS / "suggestions-wire.schema.json").read_text(encoding="utf-8"))
KINDS = {name: d for name, d in SCHEMA["$defs"].items() if d.get("properties", {}).get("action")}
# Described once for every kind, under this heading.
SHARED, SHARED_FIELDS = "Common invariants", {"id", "action", "applied", "dropped"}
# `update_log_link` says that all other fields mirror this kind.
MIRRORS = {"update_log_link": "update_log_entry"}
EVOLUTION, UPDATE, OLD_SETS, REBUILD = ("Schema and version evolution", "How to update",
                                        "Instruction sets from before the update", "Rebuild a set that was refused")

PINS = [
    # the wire reference
    (WIRE, "Common invariants", "Hashi applies nothing of a set that holds a field it does not know."),
    (WIRE, "Common invariants", "written by Hashi only (spec 052)."),
    (WIRE, "Action lifecycle", "`applied`, `dropped`, and a new value for an expectation"),
    (WIRE, "Format conventions per syntax / position mode", "a value the user entered since is kept and the action is refused (spec 052)."),
    (WIRE, "Companion markdown: `<date>_instructions.md`", "a source stays when a `delete_source` names it and that deletion was not applied; every other source is trashed as before."),
    (WIRE, "`skip`", "Hashi reports the action as `applied` and marks it so, so that the set can be complete."),
    (WIRE, None, "`/inbox` sends `insert_under_marker` as well: for the block of a tag-handler group, and for an `up::` or `related::` line a note does not have yet."),
    (WIRE, "`update_tracker.syntax`", "Hashi only sets an existing tracker; it never adds one."),
    (WIRE, "`update_tracker.syntax`", "| `inline_field` | The **whole note**, frontmatter and code blocks included. `section` is not used."),
    (WIRE, "`update_tracker.syntax`", "| `callout_body` | The section named by `section`; when that is null, the section named like the field."),
    (WIRE, "`update_tracker.syntax`", "| `checkbox` | The **whole note**. `section` is not used."),
    (WIRE, "`update_tracker.syntax`", "For `inline_field` that is the first match in the whole note, so a tracker of the same name elsewhere in the note can be the one compared and written, whatever `section` says."),
    (WIRE, "Action kinds", "for `inline_field` and `checkbox` in the whole note, for `callout_body` in `section`. If the field, or that section, is missing, fail."),
    (WIRE, "Action kinds", "2. Find `section`. If it is missing, fail; Hashi never creates it."),
    (WIRE, "Action kinds", "also when the daily note or the section is missing: the action fails."),
    (WIRE, "Action kinds", "A bare stem is no path, so the action is `failed` with \"MOC target missing\"."),
    (WIRE, "Cleanup contract", "its setting \"Clean up after full apply\", off by default, moves both to the trash once the set is finished"),
    (WIRE, "Cleanup contract", "so `/inbox --pass2` would build a set again from an approved suggestions doc that is still there."),
    (WIRE, EVOLUTION, "**The one exception: v5 was extended in place.**"),
    (WIRE, EVOLUTION, "The owner decided this on 2026-12-27, because v5 was days old and no other user was known; it is recorded in Kokoro ADR-038 §Amendment 2026-12-30."),
    (WIRE, EVOLUTION, "It is a one-off: the next required field raises the version."),
    (WIRE, EVOLUTION, "Update Tomo Hashi to 0.36.0 first, then Tomo."),
    # the release notes
    (NOTES, UPDATE, "If you update Tomo first, your older Hashi applies nothing of a set that carries the new checks."),
    (NOTES, UPDATE, "Build no new instruction set between steps 2 and 3."),
    (NOTES, OLD_SETS, "Hashi 0.36.0 refuses a set from before the update as a whole when it deletes an inbox note, changes an `up::` or `related::` line, sets a tracker value, or replaces an earlier block of a `/review`."),
    (NOTES, OLD_SETS, "It says `This set predates the guard update — have Tomo rebuild it`."),
    (NOTES, OLD_SETS, "If the daily note holds a tracker value that the document does not show, Tomo leaves that tracker out and names it under \"Not changed\"."),
    (NOTES, REBUILD, "Delete both files of the set, the `_instructions.md` and the `_instructions.json`. Keep the suggestions document and the inbox notes."),
    (NOTES, REBUILD, "Run `/inbox --pass2`. A plain `/inbox` does not build a second set from the same document."),
    (NOTES, REBUILD, "Delete the note copies of the old set."),
    (NOTES, REBUILD, "Tomo builds a set from such a document only once."),
    (NOTES, OLD_SETS, "A tracker that is a checkbox does not count: it has no value to compare."),
    (NOTES, REBUILD, "Delete the new MOC of the old set, if there is one."),
    (NOTES, REBUILD, "Run `/garden-audit audit` or `/moc-propose` again."),
    (NOTES, REBUILD, "If you changed the review document, move it out of the inbox, so that you can copy your lines from it later."),
    (NOTES, REBUILD, "Run `/review` with the period, for example `/review 2026-W13`. A bare `/review` does not offer this review again."),
    (NOTES, REBUILD, "Tomo asks for each of its earlier blocks whether to keep or replace it, because it has no record of them yet."),
    (NOTES, "Inbox notes Tomo read before the update", "It deletes such a note only when a filed note holds the whole text. It keeps the others and names them under \"Not deleted\"."),
    (INDEX, "Documentation map", "- [Release notes](release-notes.md)"),
    (CHANGELOG, "History", "is recorded in Kokoro ADR-038 §Amendment 2026-12-30 as a one-off: the next required field raises the version."),
    (BACKLOG, "OPEN — a daily log entry can point to a note that was not moved (spec 052)", "does not depend on the `move_note` that files that note."),
]
GONE = ["intent wins", "ignore unknown fields", "ignores unknown fields", "never mutated in place", "reserved for future",
        "0.35.0 and later", "Create the daily note first", "a new section heading plus its first bullet",
        # Not what Hashi 0.36.0 does (its handlers under src/actions/).
        "Create it if missing", "Line shape Hashi inserts (new field)", "Same three-position matcher", "inserting a new field",
        "fall back to `target_moc` by name", "consumed by move_note", "No automated cleanup exists", "the three cases", "not an executable action",
        "first non-callout, non-heading body line", "implementation shape"]
# As in the user pages of T4.2: no inner name of Hashi or Tomo in the release notes.
INNER = re.compile(r"[a-z]+_(?!instructions)[a-z_]+|sha256|\bv[345]\b|schema|wire|\.py\b|state/|baseline|depends|handler|executor|triage")


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _flat(text: str) -> str:
    return re.sub(r"\s+", " ", text)


@lru_cache(maxsize=64)
def _without_code(text: str) -> str:
    """The same length, so that positions hold; a `#` line in a code block is no heading."""
    return re.sub(r"^```.*?^```", lambda m: re.sub(r"[^\n]", " ", m[0]), text, flags=re.S | re.M)


def _section(text: str, heading: str) -> str:
    """The body of the one heading that starts with this text, up to the next heading of its level or above."""
    plain = _without_code(text)
    found = list(re.finditer(rf"^(#+) {re.escape(heading)}(?: —.*)?$", plain, re.M))
    assert len(found) == 1, f"{len(found)} headings {heading!r}, expected one"
    start = found[0].end()
    end = re.search(rf"^#{{1,{len(found[0][1])}}} ", plain[start:], re.M)
    return text[start:start + end.start()] if end else text[start:]


def _kind(text: str, kind: str) -> str:
    return _section(_section(text, "Action kinds"), f"`{kind}`")


def _rows(section: str) -> dict[str, str]:
    """Field name to its row, of every table in the section whose first column names fields."""
    rows = {}
    for line in section.split("\n"):
        if line.startswith("| `"):
            for name in re.findall(r"`([^`]+)`", line.split(" | ")[0]):
                rows[name] = line
    return rows


def _problem(text: str, heading: str, sentence: str) -> str | None:
    count = _flat(text).count(sentence)
    if count != 1:
        return f"stands {count} times, expected once"
    return None if heading is None or sentence in _flat(_section(text, heading)) else f"does not stand under {heading!r}"


def _name(value: object) -> str:
    return value.stem if isinstance(value, Path) else str(value)[:40]


# ── The wire reference against the schema ────────────────────────────────────


def undescribed(text: str) -> list[str]:
    """Every field of every kind that has no row under its kind, as `kind.field`."""
    shared = _section(text, SHARED)
    missing = [f"every kind.{f}" for f in ("applied", "dropped") if f"**`{f}`" not in shared]
    for kind, definition in KINDS.items():
        rows = _rows(_kind(text, kind))
        if kind in MIRRORS:
            rows = {**_rows(_kind(text, MIRRORS[kind])), **rows}
        missing += [f"{kind}.{f}" for f in definition["properties"] if f not in SHARED_FIELDS and f not in rows]
    return missing


def test_the_kinds_come_from_the_schema():
    assert set(KINDS) == {ref["$ref"].rsplit("/", 1)[1] for ref in SCHEMA["properties"]["actions"]["items"]["oneOf"]}
    assert all({"applied", "dropped"} <= set(d["properties"]) for d in KINDS.values())


def test_every_field_is_described_where_its_kind_is():
    assert undescribed(_text(WIRE)) == []


FIELDS = [(k, f) for k, d in KINDS.items() for f in d["properties"] if f not in SHARED_FIELDS and k not in MIRRORS]


@pytest.mark.parametrize("kind, field", FIELDS, ids="{0}".format)
def test_a_forgotten_field_is_found(kind, field):
    """The row of one field cut: the check names it."""
    text = _text(WIRE)
    section = _kind(text, kind)
    row = _rows(section)[field]
    assert f"{kind}.{field}" in undescribed(text.replace(section, section.replace(row + "\n", "")))


def test_no_field_is_described_that_the_schema_does_not_know():
    for kind, definition in KINDS.items():
        rows = {f for f in _rows(_kind(_text(WIRE), kind)) if re.fullmatch(r"[a-z_0-9]+", f)}
        other = {"callout", "heading", "line", "block", "level"} if kind == "link_to_moc" else set()     # anchor types
        assert rows - other <= set(definition["properties"]), kind


def required_in_v5() -> list[tuple[str, str]]:
    rules = SCHEMA["then"]["properties"]["actions"]["items"]["allOf"]
    return [(r["if"]["properties"]["action"]["const"], f) for r in rules for f in r["then"]["required"]]


def test_a_field_v5_requires_is_called_required():
    pairs = required_in_v5()
    assert len(pairs) == 5
    overview = _section(_text(WIRE), "What Tomo read: the expectation of a change")
    for kind, field in pairs:
        assert '**Required at `schema_version` "5"' in _rows(_kind(_text(WIRE), kind))[field], (kind, field)
        assert len(re.findall(rf"^\| `{kind}` \| `{field}` \| required", overview, re.M)) == 1, (kind, field)


def test_depends_on_names_every_kind_that_can_have_it():
    text = _flat(_section(_text(WIRE), SHARED))
    entry = text[text.index("**`depends_on`"):text.index("**Unknown fields refuse the set.**")]
    kinds = {k for k, d in KINDS.items() if "depends_on" in d["properties"]}
    required = {k for k in kinds if "depends_on" in KINDS[k]["required"]}
    assert required == set(re.findall(r"Required on `(\w+)`", entry))
    optional = re.search(r"optional on (.*?) \(spec 052\)", entry)[1]
    assert set(re.findall(r"`(\w+)`", optional)) == kinds - required


def examples() -> list[dict]:
    blocks = re.findall(r"^```json\n(\{.*?)^```", _text(WIRE), re.S | re.M)
    return [d for d in (json.loads(b) for b in blocks if "..." not in b) if d.get("action") in KINDS]


@pytest.mark.parametrize("name", ["instructions.schema.json", "hashi-instructions.schema.json"])
def test_every_example_fits_the_schema(name):
    found = examples()
    assert {e["action"] for e in found} == set(KINDS)
    assert any("new_section" in e for e in found) and any("expected_absent_marker" in e for e in found)
    validator = jsonschema.Draft202012Validator(json.loads((SCHEMAS / name).read_text(encoding="utf-8")))
    for example in found:
        doc = {"schema_version": "5", "type": "tomo-instructions", "generated": "2026-12-30T10:00:00Z", "profile": "miyo",
               "actions": [example]}
        assert [e.message for e in validator.iter_errors(doc)] == [], example["id"]


def test_the_current_value_of_a_tracker_is_described_as_the_schema_has_it():
    tracker = SUGGESTIONS["properties"]["daily_updates"]["items"]["properties"]["trackers"]["items"]
    assert tracker["properties"]["current_value"]["type"] == ["string", "null"]
    assert "current_value" not in tracker["required"]
    section = _section(_text(WIRE), "The suggestions wire")
    row = _rows(section)["daily_updates[].trackers[].current_value"]
    assert "| string \\| null, optional |" in row and "read-only" in section
    assert f'`"{SUGGESTIONS["properties"]["schema_version"]["const"]}"`' in section


# ── The wire reference against the code ──────────────────────────────────────


def test_the_tracker_examples_are_read_as_the_page_says():
    """tracker_values.py is held to Hashi's rules by the shared vectors; the page is held to it here."""
    section = _section(_text(WIRE), "`update_tracker.syntax`")
    match, no_match = re.findall(r"^```\n(.*?)^```", section, re.S | re.M)
    for block, wanted, count in ((match, "true", 6), (no_match, None, 8)):
        lines = [line.split("←")[0].rstrip() for line in block.rstrip("\n").split("\n")]
        assert len(lines) == count
        assert {line: current_value(line, "Sport", "inline_field", None) for line in lines} == dict.fromkeys(lines, wanted)


def test_every_reason_of_a_deletion_is_named_as_the_code_writes_it():
    table = _kind(_text(WIRE), "delete_source").split("told apart by `reason`:")[1]
    named = re.findall(r"^\| .+? \| `([^`]+)`", table, re.M)[1:]      # without the head row
    source = "".join(_text(REPO / "tomo" / "scripts" / "lib" / f"{n}.py") for n in ("render_source_actions", "note_actions"))
    for reason in named:
        code = reason.replace("<N> atomic.", "{n} atomic").replace("<target path>", "{target}").replace("<handler>", "{handler}")
        assert code in source, reason
    sites = ast.walk(ast.parse(_text(REPO / "tomo" / "scripts" / "lib" / "render_source_actions.py")))
    built = [n for n in sites if isinstance(n, ast.Dict) and any(
        getattr(k, "value", None) == "action" and getattr(v, "value", None) == "delete_source" for k, v in zip(n.keys, n.values))]
    assert len(named) == len(built) + 1, "one row per place that builds a deletion, and /note"


# ── What the pages say ───────────────────────────────────────────────────────


@pytest.mark.parametrize("page, heading, sentence", PINS, ids=_name)
def test_the_page_says_it_once(page, heading, sentence):
    assert _problem(_text(page), heading, sentence) is None, sentence


@pytest.mark.parametrize("page, heading, sentence", PINS, ids=_name)
def test_a_page_without_the_sentence_fails(page, heading, sentence):
    without, cut = re.subn(r"\s+".join(map(re.escape, sentence.split())), "", _text(page))
    assert cut == 1
    assert _problem(without, heading, sentence) == "stands 0 times, expected once"
    assert _problem(f"{_text(page)}\n{sentence}\n", heading, sentence) == "stands 2 times, expected once"


@pytest.mark.parametrize("phrase", GONE)
def test_an_outdated_statement_is_gone(phrase):
    assert phrase not in _flat(_text(WIRE))


def test_the_update_has_one_order():
    steps = re.findall(r"^(\d)\. (.*)$", _section(_text(NOTES), UPDATE), re.M)
    assert steps == [("1", "Apply the instruction sets that wait in your inbox, with the Hashi you have now."),
                     ("2", "Update Tomo Hashi to 0.36.0."), ("3", "Update Tomo.")]


def test_the_release_notes_use_no_inner_name():
    visible = re.sub(r"\]\([^)]*\)", "]", _text(NOTES))
    assert (hit := INNER.search(visible)) is None, hit
    assert INNER.search("carries expected_line") and INNER.search("the wire")


def _anchors(path: Path) -> set[str]:
    heads = re.findall(r"^#+ (.+)$", _text(path), re.M)
    return {re.sub(r"[^\w\- ]", "", re.sub(r"\]\([^)]*\)", "", h).lower()).replace(" ", "-") for h in heads}


@pytest.mark.parametrize("page", [NOTES, INDEX, WIRE], ids=_name)
def test_links_resolve(page):
    broken = []
    for target, _, anchor in re.findall(r"\]\((?!https?:|mailto:)([^)#\s]*)(#([^)\s]+))?\)", _text(page)):
        path = (page.parent / target).resolve() if target else page
        if not path.exists() or (anchor and path.suffix == ".md" and anchor not in _anchors(path)):
            broken.append(f"{target}#{anchor}")
    assert broken == []


LIBRARIES = sorted((REPO / "tomo" / "scripts" / "lib").glob("*.py"))


def test_every_library_has_its_why_page():
    """All libraries of spec 052 name their page in the docstring; the page must be there and be about that file."""
    named = {p: m[1] for p in LIBRARIES if (m := re.search(r"^Design notes: (\S+\.md)$", _text(p), re.M))}
    of_052 = [p for p in LIBRARIES if "spec 052" in _text(p)[:3000]]
    assert len(of_052) >= 30
    for path in of_052:
        assert (DOCS / "tomo" / "scripts" / "lib" / f"{path.stem}.md").exists(), path.name
    for path, page in named.items():
        assert (REPO / page).exists() and path.name in _text(REPO / page), page
