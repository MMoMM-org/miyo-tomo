#!/usr/bin/env python3
# version: 0.1.0
"""test_052_wire_docs_general.py — the general parts of the wire reference against what Tomo delivers (T4.3, PRD F7-AC5).

What all kinds share: the two files and their names, the envelope, the state of an action, the readable file, the
paths, the checks before delivery. Each statement of docs/instructions-json.md is held to the sets every producer
really delivers (producer_sweep_kit.py), to the demo set of the docs pictures, or to the code that decides it, and
read from the page, so that a wrong page fails here. A sentence about Hashi cannot be tried in this repository:
test_052_wire_docs.py pins those. They were measured with the executor of Hashi 0.36.0 (bd029b2).
"""
from __future__ import annotations

import ast
import json
import re
import subprocess
import sys
from collections import Counter
from typing import NamedTuple

import pytest

from note_fake_vault import NoteFakeVault, split_frontmatter
from producer_sweep_kit import CASES, Bench
from test_052_certain_deletions_pass2 import AUDIO, NOTE, TICKED, daily, item, pass2  # noqa: F401  (a fixture)
from test_052_wire_docs import BACKLOG, CHANGELOG, DOCS, KINDS, REPO, SCHEMA, WIRE, _flat, _kind, _rows, _section, _text
from lib import set_check
from lib.render_actions import _OPTIONAL_PATH_FIELDS, _REQUIRED_PATH_FIELDS
from lib.render_emit import _wikilink
from lib.render_md import SECTION_TITLES
from lib.tracker_values import current_value

FILES, ENVELOPE, PATHS, SOURCES = ("Two files, one contract", "Top-level structure", "Path Shape Contract",
                                   "The MD peer's `tomo.sources`")
OWN_SCRIPTS = ("/note", "/review", "/amend")       # every other case of the kit goes through instruction-render.py
SCRIPTS = REPO / "tomo" / "scripts"
DEMO = REPO / "tests" / "fixtures" / "048-docs-shots" / "expected"


class Pair(NamedTuple):
    name: str          # of both files, without the ending
    doc: dict
    md: str

    @property
    def sources(self) -> list | None:
        return split_frontmatter(self.md)[0]["tomo"].get("sources")


_FOUND: dict[str, list[tuple[str, Pair]]] = {}


@pytest.fixture
def pairs(tmp_path, monkeypatch, capsys):
    """Producer and pair, for every set that stands in a vault after a case of the kit. Built once, in two seconds."""
    if not _FOUND:
        found, vaults, real = {}, [], NoteFakeVault.__init__

        def seen(self, *args, **kwargs):
            real(self, *args, **kwargs)
            vaults.append(self)

        monkeypatch.setattr(NoteFakeVault, "__init__", seen)
        for number, (case, (drive, *_)) in enumerate(CASES.items()):
            vaults.clear()
            (tmp_path / str(number)).mkdir()
            drive(Bench(tmp_path / str(number), monkeypatch, capsys))
            producer = next((p for p in OWN_SCRIPTS if case.startswith(p)), "/inbox")
            found[case] = [(producer, Pair(path[:-5], json.loads(vault.text(path)), vault.text(f"{path[:-5]}.md")))
                           for vault in vaults for path in sorted(vault.files) if path.endswith("_instructions.json")]
        assert all(found.values()) and {p for some in found.values() for p, _ in some} == {"/inbox", *OWN_SCRIPTS}
        _FOUND.update(found)
    return [one for some in _FOUND.values() for one in some]


def _table(section: str, head: str) -> list[list[str]]:
    """The cells of every row of the table whose first column is called ``head``."""
    lines = section.split("\n")
    start = next(i for i, line in enumerate(lines) if re.match(rf"\| {re.escape(head)} +\|", line))
    rows = []
    for line in lines[start + 2:]:
        if not line.startswith("|"):
            break
        rows.append([cell.strip() for cell in re.split(r"(?<!\\)\|", line)[1:-1]])
    return rows


def _producers(cell: str) -> list[str]:
    return re.findall(r"`(/\w+)`", cell)


# ── The two files and the envelope ───────────────────────────────────────────


def test_every_set_is_a_pair_in_the_inbox_named_as_the_page_says(pairs):
    names = {p: re.findall(r"`([^`]+)`", row[1])[-1] for row in _table(_section(_text(WIRE), FILES), "Set from")
             for p in _producers(row[0])}
    assert set(names) == {"/inbox", *OWN_SCRIPTS}
    for producer, pair in pairs:
        # A letter of the date or a digit of the example stands for one digit; a month or a quarter has another period.
        shape = re.sub(r"[YMDHS\d]", r"\\d", names[producer]).replace(r"W\d\d", r"(W\d\d|\d\d|Q\d)")
        assert re.fullmatch(rf"100 Inbox/{shape}_instructions", pair.name), (producer, pair.name, shape)
        assert pair.doc["md_peer"] == pair.name.rsplit("/", 1)[1]


def test_the_envelope_has_the_fields_the_page_gives_each_producer(pairs):
    rows = {name.removesuffix("[]"): row for name, row in _rows(_section(_text(WIRE), ENVELOPE)).items()}
    inbox_only = {name for name, row in rows.items() if "Only in sets from `/inbox`" in row}
    assert inbox_only and set(rows) - inbox_only >= {"schema_version", "actions"}
    for producer, pair in pairs:
        assert set(pair.doc) == set(rows) - (inbox_only if producer != "/inbox" else set()), (producer, pair.name)
        if producer == "/inbox":
            assert pair.doc["action_count"] == len(pair.doc["actions"])
    # The work file of the runbook: its name is what `source_suggestions` holds, whatever document the set is from.
    runbook = _text(REPO / "tomo" / "dot_claude" / "agents" / "synthesis-conductor.md")
    assert set(re.findall(r"--suggestions tomo-tmp/(\S+)", runbook)) == {"parsed-suggestions.json"}
    assert "always `parsed-suggestions.json`" in rows["source_suggestions"]
    # The launcher hands the version over; without one in its config it says so.
    assert 'INSTANCE_VERSION="unknown"' in _text(REPO / "scripts" / "lib" / "begin-tomo.sh.template")
    assert '`"unknown"` or `null` when it is not known' in rows["tomo_version"]


def test_applied_comes_from_the_producers_the_page_names(pairs):
    writes, leaves_out = re.search(r"counts as `false`\. (.*?) on every action; (.*?) leave the field out\.",
                                   _flat(_section(_text(WIRE), "Action lifecycle"))).groups()
    assert _producers(writes) == ["/inbox"] and set(_producers(leaves_out)) == set(OWN_SCRIPTS)
    for producer, pair in pairs:
        wanted = {False} if producer == "/inbox" else {"absent"}
        assert {a.get("applied", "absent") for a in pair.doc["actions"]} == wanted, (producer, pair.name)


def test_the_sources_are_those_of_the_table(pairs):
    rows = {p: row[1] for row in _table(_section(_text(WIRE), SOURCES), "Producer") if "withdrawn" not in row[0]
            for p in _producers(row[0])}
    assert set(rows) == {"/inbox", *OWN_SCRIPTS}
    for producer, pair in pairs:
        assert (pair.sources == []) == rows[producer].startswith("`[]`"), (producer, pair.sources)
        if producer == "/inbox":
            assert [s["path"] for s in pair.sources] == ["100 Inbox/doc.md"], "the document the set was built from"
        if producer == "/review":
            assert re.fullmatch(r"100 Inbox/\S+ Review\.md", pair.sources[0]["path"])
            moved = [a["source"] for a in pair.doc["actions"] if a["action"] == "move_note"]
            assert [s["path"] for s in pair.sources[1:]] == moved


# ── The readable file ────────────────────────────────────────────────────────


def test_an_entry_and_its_action_share_the_id_and_not_the_place(pairs, pass2):  # noqa: F811
    (sections,) = [line for line in _section(_text(WIRE), "Layout rules").split("\n") if line.startswith("| Sections |")]
    listed = re.findall(r"`## ([^`]+)`", sections)
    assert listed == [title for _, title in SECTION_TITLES]
    same_order = set()
    for _, pair in pairs:
        ids, entries = [a["id"] for a in pair.doc["actions"]], re.split(r"^### (?=I\d+ )", pair.md, flags=re.M)[1:]
        shown = [entry.split(" ", 1)[0] for entry in entries]
        assert sorted(shown) == sorted(ids), pair.name
        # The first bullet, not the next line: the anchor of a table row breaks its heading in two.
        assert {re.search(r"^- .*$", entry, re.M)[0] for entry in entries} == {"- [ ] Applied"}, pair.name
        same_order.add(shown == ids)
        for title, body in re.findall(r"^## (.*)\n((?:(?!## ).*\n?)*)", pair.md, re.M):
            assert title in listed or not re.search(r"^### I\d", body, re.M), (pair.name, title)
    assert same_order == {True, False}
    missing = pass2([item(parent_moc="Nowhere (MOC)", parent_mocs=["Nowhere (MOC)"])])
    assert [a["id"] for a in missing.doc["actions"]] == ["I01", "I03"], "an id that was taken out leaves a gap"


def test_an_entry_without_its_moc_is_left_out_and_named(pairs, pass2):  # noqa: F811
    links = [a for _, pair in pairs for a in pair.doc["actions"] if a["action"] == "link_to_moc"]
    assert links and all(isinstance(a["target_moc_path"], str) for a in links)
    created = {(id(pair), a["title"]): a["destination"] for _, pair in pairs for a in pair.doc["actions"]
               if a["action"] == "create_moc"}
    into_new = [(a["target_moc_path"], created[id(pair), a["target_moc"]]) for _, pair in pairs
                for a in pair.doc["actions"] if a["action"] == "link_to_moc" and (id(pair), a["target_moc"]) in created]
    assert into_new and all(path == destination for path, destination in into_new)
    result = pass2([item(parent_moc="Nowhere (MOC)", parent_mocs=["Nowhere (MOC)"])])
    assert "link_to_moc" not in {a["action"] for a in result.doc["actions"]}
    named = re.search(r'the `\.md` names it under "([^"]+)"', _flat(_kind(_text(WIRE), "link_to_moc")))[1]
    assert f"**{named}**" in result.md and "[[Nowhere (MOC)]]" in result.md.split(f"**{named}**")[1]


def test_a_note_gets_one_entry_in_each_of_its_mocs(pairs):
    assert "Tomo sends one `link_to_moc` per note and MOC." in _flat(_kind(_text(WIRE), "link_to_moc"))
    per_note = Counter()
    for number, (_, pair) in enumerate(pairs):
        entries = [(a["source_note_title"], a["target_moc_path"]) for a in pair.doc["actions"] if a["action"] == "link_to_moc"]
        assert len(entries) == len(set(entries)), pair.name
        per_note.update((number, title) for title, _ in entries)
    assert max(per_note.values()) == 2


def test_the_page_says_that_no_command_sends_edit_note_text():
    """The kind has a builder, but the parser of the report never asks for it."""
    assert '"garden_action": "edit_note_text"' not in _text(SCRIPTS / "garden-audit-parser.py")
    assert "No Tomo command sends it today" in _flat(_kind(_text(WIRE), "edit_note_text"))


def test_a_relationship_line_comes_without_the_name_of_its_note(pairs):
    lines = [a for _, pair in pairs for a in pair.doc["actions"] if a["action"] == "add_relationship"]
    assert lines and not any("target_moc" in a for a in lines)
    assert "Tomo leaves it out." in _rows(_kind(_text(WIRE), "add_relationship"))["target_moc"]


def test_every_function_the_page_names_is_where_it_says():
    text, sources = _flat(_text(WIRE)), {p.relative_to(SCRIPTS).as_posix(): _text(p) for p in SCRIPTS.rglob("*.py")}
    placed = re.findall(r"`(\w+)` (?:> )?(?:\(|in )`(?:tomo/scripts/)?((?:lib/)?[\w-]+\.py)`", text)
    assert {name for name, _ in placed} >= {"_dest_join", "_ensure_md_extension", "sanitize_stem"}
    assert [(name, file) for name, file in placed if not re.search(rf"^def {name}\(", sources[file], re.M)] == []
    defined = set(re.findall(r"^def (\w+)\(", "\n".join(sources.values()), re.M))
    assert set(re.findall(r"`(_[a-z_]+)`", text)) - {"_review"} <= defined      # `_review` is a part of a file name


# ── The examples ─────────────────────────────────────────────────────────────


def test_the_examples_are_the_demo_set():
    """The set whose picture the user pages show; its own test holds it to the renderer, byte for byte."""
    demo = json.loads(_text(DEMO / "instructions_json.json"))
    text = _text(WIRE)
    envelopes = [re.search(r"^```json\n(.*?)^```", _section(text, h), re.S | re.M)[1] for h in (ENVELOPE, "Worked example (abridged)")]
    for block in envelopes:
        shown = dict(re.findall(r'^  "(\w+)": ("[^"]*"|\d+|null),$', block, re.M))
        assert set(re.findall(r'^  "(\w+)":', block, re.M)) == set(demo)
        assert {k: json.loads(v) for k, v in shown.items() if k != "tomo_version"} == {
            k: v for k, v in demo.items() if k not in ("tomo_version", "actions", "tomo")}
    lines = re.findall(r"^    (\{.*\}),?$", envelopes[1], re.M)
    actions = [json.loads(re.sub(r", \.\.\. \}$", "}", line)) for line in lines]
    assert [a["id"] for a in actions] == [a["id"] for a in demo["actions"]]
    for shown, real in zip(actions, demo["actions"]):
        assert shown.items() <= real.items()

    readable = re.search(r"^```markdown\n(.*?)^```", _section(text, "File shape"), re.S | re.M)[1]
    rest = _text(DEMO / "instructions_md.md")
    parts = [part.strip("\n") for part in readable.split("\n…\n")]
    assert len(parts) == 3 and parts.pop() == ""
    for part in parts:
        assert rest.count(part) == 1, part
        rest = rest[rest.index(part) + len(part):]


# ── Paths and order ──────────────────────────────────────────────────────────


def _path_fields() -> dict[tuple[str, str], str]:
    """Every field of the schema that holds a path in the vault, with what it says of it."""
    found = {}
    for kind, definition in KINDS.items():
        for field, rule in definition["properties"].items():
            if field.endswith("path") or field in ("source", "destination", "source_inbox_item"):
                words = ["Required" if field in definition["required"] else "Optional"]
                found[kind, field] = ", ".join(words + ["nullable"] * ("null" in rule["type"]))
    return found


def test_the_path_table_holds_every_path_field():
    rows = _table(_section(_text(WIRE), PATHS), "Action kind")
    assert {(r[0].strip("`"), r[1].strip("`")): r[2] for r in rows} == _path_fields()
    assert len(rows) == len(_path_fields())


def test_the_page_names_the_kinds_whose_paths_are_not_checked():
    checked = {(kind, field) for table in (_REQUIRED_PATH_FIELDS, _OPTIONAL_PATH_FIELDS)
               for kind, fields in table.items() for field in fields}
    assert checked <= set(_path_fields())
    section = _flat(_section(_text(WIRE), "Renderer-side enforcement"))
    named = re.search(r"every path field above except those of (.*?)\.", section)[1]
    assert set(re.findall(r"`(\w+)`", named)) == {kind for kind, _ in set(_path_fields()) - checked}


def test_the_execution_order_is_the_one_of_the_check():
    listed = re.findall(r"^ *(\d+)\. (\w+)", _section(_text(WIRE), "Execution order"), re.M)
    assert listed == [(str(n), kind) for n, kind in enumerate(set_check.KIND_ORDER, 1)]


def test_the_links_have_the_form_of_the_page():
    text = _flat(_section(_text(WIRE), "Common invariants"))
    examples = re.search(r"Two exceptions: .*?\(`(\[\[.+?\]\])`\);.*?\(`(\[\[.+?\]\])`\)", text).groups()
    assert examples == (_wikilink("Dresden", "Atlas/202 Notes/Dresden.md"), _wikilink("Tea: a primer"))


def test_a_fold_sign_belongs_to_the_title_of_a_section():
    callout, title, without = re.search(r"the callout `([^`]+)` has the title `([^`]+)`, so `([^`]+)` does not name it",
                                        _flat(_section(_text(WIRE), "`update_tracker.syntax`"))).groups()
    note = f"{callout}\n> Sport:: 5\n"
    assert current_value(note, "Sport", "callout_body", title) == "5"
    assert current_value(note, "Sport", "callout_body", without) is None


# ── Two deletions of one source ──────────────────────────────────────────────


def _deletions(result) -> list[dict]:
    assert result.rc == result.audit.returncode == 0
    return [a for a in result.doc["actions"] if a["action"] == "delete_source"]


@pytest.mark.parametrize("confirmed, entries, ticked", [
    ([item()], [], [TICKED]), ([], daily(), [TICKED]), ([], [], [TICKED, {**TICKED, "id": "S03"}]),
], ids=["approved section", "daily entry", "ticked section"])
def test_a_ticked_deletion_comes_on_top(pass2, confirmed, entries, ticked):  # noqa: F811
    """Through the builder and every pass after it: none makes one of the two."""
    first, second = _deletions(pass2(confirmed, entries, ticked))
    assert first["id"] != second["id"] and first["source_path"] == second["source_path"] == NOTE
    assert first["depends_on"] == second["depends_on"]
    assert first["expected_body_sha256"] == second["expected_body_sha256"]


def test_one_deletion_waits_for_the_note_and_the_daily_entry(pass2):  # noqa: F811
    result = pass2([item()], daily())
    (deletion,) = _deletions(result)
    assert deletion["depends_on"] == [a["id"] for a in result.doc["actions"] if a is not deletion]


@pytest.mark.parametrize("ticked, count", [([], 1), ([TICKED], 2)])
def test_a_tag_handler_group_joins_the_deletions_there_are(pass2, ticked, count):  # noqa: F811
    group = {"handler": "log", "target_path": "Efforts/Log.md", "marker": "## Log", "composed_block": "- x",
             "source_paths": [NOTE], "placement": "inside"}
    result = pass2([item()], skipped=ticked, groups=[group])
    (insert,) = [a["id"] for a in result.doc["actions"] if a["action"] == "insert_under_marker"]
    found = _deletions(result)
    assert len(found) == count and all(insert in deletion["depends_on"] for deletion in found)


@pytest.mark.parametrize("confirmed, entries, ticked, count", [
    ([item(audio_peer="Sleep.m4a")], [], [], 2), ([], daily(), [], 1), ([], [], [{**TICKED, "audio_peer": "Sleep.m4a"}], 1),
], ids=["note filed", "daily entry only", "ticked"])
def test_a_recording_goes_only_with_a_transcript_that_was_filed(pass2, confirmed, entries, ticked, count):  # noqa: F811
    text = _flat(_kind(_text(WIRE), "delete_source"))
    assert "with the delete of a transcript whose approved note is filed, and in no other case." in text
    transcript, *recording = _deletions(pass2(confirmed, entries, ticked))
    assert transcript["source_path"] == NOTE and len(recording) == count - 1
    assert all(a["source_path"] == AUDIO and a["depends_on"][-1] == transcript["id"] for a in recording)


# ── Checks and routes ────────────────────────────────────────────────────────


def test_the_dry_run_answers_as_the_page_says(tmp_path):
    section = _section(_text(WIRE), "Validating a JSON payload before execution")
    script = REPO / re.search(r"^python3 (\S+instructions-dryrun\.py) ", section, re.M)[1]
    assert script.is_file(), "the command is for this repository"
    good = DEMO / "instructions_json.json"
    refused, broken = tmp_path / "refused.json", tmp_path / "broken.json"
    refused.write_text(_text(good).replace('"depends_on"', '"needs"'), encoding="utf-8")
    broken.write_text("{", encoding="utf-8")
    codes = {}
    for name, path in (("0", good), ("1", refused), ("2", broken), ("2 too", tmp_path / "none.json")):
        codes[name] = subprocess.run([sys.executable, str(script), str(path)], capture_output=True, text=True).returncode
    assert codes == {"0": 0, "1": 1, "2": 2, "2 too": 2}
    assert [row[0] for row in _table(section, "Exit code")] == ["0", "1", "2"]


def test_the_routes_are_those_of_the_triage():
    tree = ast.parse(_text(SCRIPTS / "inbox-triage.py"))
    decide = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "determine_action")
    routes = {n.value.elts[0].value for n in ast.walk(decide) if isinstance(n, ast.Return)}
    named = re.search(r"`determine_action` routes only to (.*?), and nothing", _flat(_section(_text(WIRE), "Cleanup contract")))[1]
    assert set(re.findall(r"`([^`]+)`", named)) == routes


def test_the_backlog_entry_for_the_time_format_is_there():
    number = re.search(r"See backlog (F-\d+)", _flat(_section(_text(WIRE), "Profile-driven format (post-MVP)")))[1]
    assert re.search(rf"^\| {number} \|.*entry_time_format", _text(BACKLOG), re.M)


def test_every_version_of_the_page_has_its_row_in_the_changelog():
    named = re.findall(r"\bv(\d)\b(?= renamed| made| added)", _flat(_section(_text(WIRE), "Schema and version evolution")))
    history = _section(_text(CHANGELOG), "History")
    assert named == [str(n) for n in range(2, int(SCHEMA["properties"]["schema_version"]["const"]) + 1)]
    assert [n for n in named if f'`"{int(n) - 1}"` → `"{n}"`' not in history] == []


# ── The ticks elsewhere ──────────────────────────────────────────────────────

# Hashi plans a run from the `.json` alone, and nothing in Tomo reads the boxes. Per page: what it said, what it says.
REFERENCE = DOCS / "XDD" / "reference"
APPLY, LIFECYCLE = (REFERENCE / "tier-3" / "inbox" / f"{n}.md" for n in ("instruction-set-apply", "state-tag-lifecycle"))
PROCESSING, DETECTION = (REFERENCE / "tier-2" / "workflows" / f"{n}.md" for n in ("inbox-processing", "inbox-change-detection"))
TICKS = [
    (DOCS / "faq.md", "They are your record, and Hashi's.", "Nothing in Tomo reads those boxes, and Tomo Hashi only ticks them."),
    (DOCS / "troubleshooting.md", "they are between you and Hashi", "Nothing in Tomo reads them, and Hashi only ticks them."),
    (DOCS / "usage.md", "progress is read from those checkboxes",
     "The `Applied` boxes only show you what is done: neither Tomo nor Hashi reads them."),
    (APPLY, "Only checked actions are considered applied", "The boxes are your own record: neither Tomo nor Hashi reads them."),
    (APPLY, "thinking it was done", "Nothing notices it: no part of Tomo or Hashi reads the box."),
    (APPLY, "to check which actions were applied", "Tomo doesn't re-read the instruction set after generation, and Hashi takes the actions from the `.json`."),
    (LIFECYCLE, "is the authoritative lifecycle surface", "The state of each action is `applied` or `dropped` in the `.json`."),
    (PROCESSING, None, "Nothing reads the `[x] Applied` boxes"),
    (DETECTION, "Hashi applies all actions", "instructions_pending --> instructions_applied : clean-up by Hashi (off by default)"),
]


@pytest.mark.parametrize("page, old, new", TICKS, ids=lambda value: getattr(value, "stem", ""))
def test_no_page_says_that_a_tick_steers_a_run(page, old, new):
    text = _flat(_text(page))
    assert old is None or old not in text
    assert text.count(new) == 1
