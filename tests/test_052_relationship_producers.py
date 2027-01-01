#!/usr/bin/env python3
# version: 0.1.0
"""test_052_relationship_producers.py — every relationship line is built from the line that was read (052 T3.2).

PRD F1-AC1 to F1-AC5; SDD "One action per note and marker", ADR-7. The three producers (new MOC, extended MOC,
/garden-audit) run inside the real `instruction-render.py`; only Kado is a fake. Every set is checked against both
schemas and by the real `instructions-diff.py`.

All data is synthetic; every file goes to tmp_path.
"""
from __future__ import annotations

import json
import unicodedata

import pytest
from jsonschema import validate

import test_052_certain_deletions_pass2 as kit
from test_052_certain_deletions_pass2 import SCRIPTS_DIR, ir, pass2  # noqa: F401
from test_052_withdrawal_and_coverage import MOC, WALK, VaultKado, audit, vault  # noqa: F401

from lib import relationship_lines as rl  # noqa: E402
from lib.kado_client import KadoConnectionError  # noqa: E402
from lib.relationship_producers import relationships_of  # noqa: E402

SCHEMAS = [json.loads((SCRIPTS_DIR.parent / "schemas" / f"{name}instructions.schema.json").read_text(encoding="utf-8"))
           for name in ("", "hashi-")]
CONNECT = "> [!connect] Way\n"


def entry(marker, **changes):
    return {"marker": marker, "format": f"{marker} {{{{link}}}}", "position": "connect_callout",
            "location_type": "inline", "multi": True, "separator": ", ", **changes}


BLOCK = {"parent": entry("up::"), "peer": entry("related::")}


def new_moc(title="Rest", beside=False, members=("Walk",), id_="S09"):
    return {"id": id_, "action": "create_moc", "title": title, "template": "T/note.md", "parent_mocs": [],
            "destination": "Atlas/200 Maps/", "supporting_items": list(members), "tags": [],
            "override_preserve_existing_up": beside}


def extension(beside=False):
    return {"id": "S05", "action": "extend_moc", "target_moc": "Nights", "supporting_items": ["Walk"],
            "override_preserve_existing_up": beside}


def garden(action, id_="G1", **fields):
    return {"id": id_, "garden_action": action, "path": WALK, "stem": "Walk", **fields}


FILE = garden("file_note", target_moc="Nights")
REPOINT = garden("add_relationship", "G2", up_line="up:: [[Harbour]]", link="Gone")
REMOVE = garden("remove_up_link", "G3", link="Gone")
UNLINK = garden("resolve_dead_link", "G4", target="Lost", replace="")
REPLACE = garden("resolve_dead_link", "G5", target="Lost", replace="[[Found]]")


@pytest.fixture
def configured(monkeypatch):
    def use(**changes):
        monkeypatch.setitem(kit.CFG, "relationships", {**BLOCK, **changes})
    return use


@pytest.fixture
def run(pass2):  # noqa: F811
    """Pass 2 over the note Walk with ``text``; the set must be valid and pass the coverage check."""
    def go(items, text, **notes):
        upstream = "garden-audit" if "garden_action" in items[0] else "moc-proposal"
        result = pass2(items, notes={MOC: "# Nights\n", WALK: text, **notes}, upstream=upstream)
        for schema in SCHEMAS:
            validate(result.doc, schema)
        assert result.rc == 0 and result.audit.returncode == 0, result.audit.stdout
        return result
    return go


def changes(result):
    """What the set writes into Walk, without ids and what an action waits for."""
    return [{k: v for k, v in a.items() if k not in ("id", "applied", "depends_on")} for a in result.doc["actions"]
            if WALK in (a.get("target_moc_path"), a.get("target_path"), a.get("path"))]


def line(marker, before, after):
    return {"action": "add_relationship", "target_moc_path": WALK, "marker": marker, "line": after,
            "expected_line": before, "source_note_title": None}


def insert(marker, content):
    return {"action": "insert_under_marker", "target_path": WALK, "anchor": {"type": "callout", "value": "[!connect] Way"},
            "placement": "inside", "content": content, "expected_absent_marker": marker}


def causes(result):
    return [(r["kind"], r["field"], r["cause"]) for r in (result.doc.get("tomo") or {}).get("left_out") or []]


# ── Line present, empty, missing, unreadable: each producer ──────────────────

PRODUCERS = {"new": (new_moc(), "Rest"), "extended": (extension(), "Nights"), "garden": (FILE, "Nights")}


@pytest.mark.parametrize("name", PRODUCERS)
@pytest.mark.parametrize("empty", ["up::", "up:: "])
def test_an_empty_line_is_filled(run, name, empty):
    item, moc = PRODUCERS[name]
    assert changes(run([item], f"# Walk\n> - {empty}\n")) == [line("up::", "up::", f"up:: [[{moc}]]")]


@pytest.mark.parametrize("name", ["new", "extended"])
def test_the_new_parent_takes_the_place_of_all_old_ones(run, name):
    item, moc = PRODUCERS[name]
    result = run([item], "> up:: see [[Old|o]], [[Maps/Older]]\n> related:: [[Kept]] ^r\n")
    assert changes(result) == [
        line("related::", "related:: [[Kept]] ^r", "related:: [[Kept]], [[Old|o]], [[Maps/Older]] ^r"),
        line("up::", "up:: see [[Old|o]], [[Maps/Older]]", f"up:: see [[{moc}]]")]


@pytest.mark.parametrize("item,moc", [(new_moc(beside=True), "Rest"), (extension(True), "Nights")])
def test_beside_the_parent_only_the_peer_line_changes(run, item, moc):
    assert changes(run([item], "up:: [[Old]]\nrelated:: [[Kept]]\n")) == [
        line("related::", "related:: [[Kept]]", f"related:: [[Kept]], [[{moc}]]")]


def test_garden_files_a_note_beside_its_parents(run):
    assert changes(run([FILE], "up:: [[Old]]\n")) == [line("up::", "up:: [[Old]]", "up:: [[Old]], [[Nights]]")]


@pytest.mark.parametrize("name", PRODUCERS)
def test_a_missing_line_is_inserted_where_the_place_is_certain(run, configured, name):
    configured()
    item, moc = PRODUCERS[name]
    result = run([item], CONNECT)
    assert changes(result) == [insert("up::", f"up:: [[{moc}]]")]
    assert causes(result) == [("add_relationship", "up::", "line-missing")] and result.relay == []


@pytest.mark.parametrize("name", PRODUCERS)
def test_a_missing_line_becomes_a_property_where_that_is_configured(run, configured, name):
    configured(parent=entry("up::", position="frontmatter"))
    item, moc = PRODUCERS[name]
    result = run([item], "# Walk\n")
    assert changes(result) == [{"action": "edit_frontmatter", "path": WALK, "property": "up", "operation": "set",
                                "value": [f"[[{moc}]]"], "expected_absent": True}]


@pytest.mark.parametrize("name", PRODUCERS)
@pytest.mark.parametrize("known", [True, False])
def test_a_missing_line_without_a_certain_place_is_told(run, configured, name, known):
    if known:
        configured()
    result = run([PRODUCERS[name][0]], "# Walk\n" if known else CONNECT)
    assert changes(result) == [] and causes(result) == [("add_relationship", "up::", rl.CAUSE_NO_CERTAIN_PLACE)]
    assert result.relay == ["- ⚠️ **Not changed:** `up::` in [[Walk]] — the note has no such line, and no certain "
                            "place for a new one"]


@pytest.mark.parametrize("name", PRODUCERS)
def test_a_failed_read_leaves_the_change_out(run, configured, name):
    configured(parent=entry("up::", position="frontmatter"))         # an assumed empty text would become an action here
    result = run([PRODUCERS[name][0]], KadoConnectionError("up:: [[Secret]]"))
    assert changes(result) == [] and causes(result) == [("add_relationship", "up::", rl.CAUSE_NOTE_UNREADABLE)]
    assert result.relay == ["- ⚠️ **Not changed:** `up::` in [[Walk]] — Tomo could not read the note"]
    assert "Secret" not in result.stderr


def test_without_a_client_nothing_is_guessed():
    records = []
    actions = ir.build_garden_audit_actions([FILE, REMOVE], left_out_changes=records)
    assert [a["action"] for a in actions] == ["link_to_moc", "remove_up_link"]
    assert [r["cause"] for r in records] == [rl.CAUSE_NOTE_UNREADABLE]


# ── The old parent is never lost ─────────────────────────────────────────────


@pytest.mark.parametrize("text", ["up:: [[Old]]\n", "up:: [[Old]]\nrelated:: words\n"])
def test_the_parent_stays_when_the_old_one_cannot_move(run, text):
    result = run([new_moc()], text)
    assert changes(result) == []
    assert causes(result)[0] == ("add_relationship", "up::", "parent-cannot-move")
    assert result.relay[0] == ("- ⚠️ **Not changed:** `up::` in [[Walk]] — its present link would be lost, because "
                               "Tomo cannot move it to another line")


def test_the_parent_stays_when_only_one_of_two_can_move(run, configured):
    configured(peer=entry("related::", multi=False))
    result = run([new_moc()], "up:: [[Old]], [[Older]]\nrelated::\n")
    assert changes(result) == []
    assert causes(result) == [("add_relationship", "up::", "parent-cannot-move"),
                              ("add_relationship", "related::", rl.CAUSE_SINGLE_LINK_ONLY)]


def test_an_old_parent_that_is_a_peer_already_needs_no_second_action(run):
    result = run([new_moc()], "up:: [[Old]]\nrelated:: [[Old|o]]\n")
    assert changes(result) == [line("up::", "up:: [[Old]]", "up:: [[Rest]]")]
    assert causes(result) == [("add_relationship", "related::", rl.CAUSE_NO_CHANGE)] and result.relay == []


# ── One action per note and marker ───────────────────────────────────────────


@pytest.mark.parametrize("second", [new_moc("Runs", id_="S08"), extension()])
def test_two_mocs_for_one_note_make_one_line(run, second):
    other = second.get("title") or "Nights"
    assert changes(run([new_moc(), second], "up:: [[Old]]\nrelated::\n")) == [
        line("related::", "related::", "related:: [[Old]]"), line("up::", "up:: [[Old]]", f"up:: [[Rest]], [[{other}]]")]


@pytest.mark.parametrize("second", [new_moc("Runs", id_="S08"), extension()])
def test_one_parent_allowed_writes_the_first_and_tells_the_other(run, configured, second):
    configured(parent=entry("up::", multi=False))
    result = run([new_moc(), second], "up::\n")
    assert changes(result) == [line("up::", "up::", "up:: [[Rest]]")]
    assert causes(result) == [("add_relationship", "up::", rl.CAUSE_SINGLE_LINK_ONLY)]
    assert result.relay == ["- ⚠️ **Not changed:** `up::` in [[Walk]] — the line takes only one new link, and another "
                            "one was chosen"]


def test_one_parent_allowed_keeps_the_approved_one_that_is_there(run, configured):
    configured(parent=entry("up::", multi=False))
    result = run([new_moc(), extension()], "up:: [[Nights]]\nrelated::\n")
    assert changes(result) == []
    assert sorted(c for _k, _f, c in causes(result)) == [rl.CAUSE_NO_CHANGE, rl.CAUSE_SINGLE_LINK_ONLY]


def test_a_moc_that_is_the_parent_already_stays_beside_the_new_one(run):
    result = run([new_moc(), extension()], "up:: [[Nights]]\nrelated::\n")
    assert changes(result) == [line("up::", "up:: [[Nights]]", "up:: [[Nights]], [[Rest]]")]


@pytest.mark.parametrize("second", [new_moc("Runs", id_="S08"), extension()])
def test_two_mocs_for_one_missing_line_make_one_insert(run, configured, second):
    configured()
    other = second.get("title") or "Nights"
    result = run([new_moc(), second], CONNECT)
    assert changes(result) == [insert("up::", f"up:: [[Rest]], [[{other}]]")] and result.relay == []


def test_a_parent_that_is_there_already_changes_nothing(run):
    for item in (new_moc(), extension(), FILE):
        moc = item.get("title") or "Nights"
        result = run([item], f"up:: [[{moc}]]\n")
        assert changes(result) == [] and causes(result) == [("add_relationship", "up::", rl.CAUSE_NO_CHANGE)]
        assert result.relay == []


def test_a_line_of_a_new_moc_that_went_missing_stops_the_run(run, tmp_path):
    for text in ("up::\n", "up:: [[Rest]]\n", "# Walk\n"):
        doc = run([new_moc()], text).doc
        doc["actions"] = [a for a in doc["actions"] if a["action"] != "add_relationship"]
        doc["action_count"] = len(doc["actions"])
        doc["tomo"].pop("left_out", None)
        rc, out = audit(tmp_path, doc)
        assert rc == 1 and "add_relationship Walk for [[Rest]] [MISSING]" in out


def test_one_read_per_note(run, monkeypatch):
    read, real = [], VaultKado.read_note
    monkeypatch.setattr(VaultKado, "read_note", lambda self, path: read.append(path) or real(self, path))
    run([new_moc(), new_moc("Runs", id_="S08"), extension()], "up:: [[Old]]\nrelated::\n")
    assert read.count(WALK) == 1
    run([FILE, REPOINT, REMOVE, UNLINK], "up:: [[Gone]], [[Lost]]\n")
    assert read.count(WALK) == 2


# ── A MOC that is not created takes only its own part along ──────────────────

REST_TAKEN = {"Atlas/200 Maps/Rest.md": "# another note\n"}


@pytest.mark.parametrize("missing_first", [True, False])
@pytest.mark.parametrize("text,config,expected", [
    ("up::\n", {}, line("up::", "up::", "up:: [[Runs]]")),
    ("up::\n", {"parent": entry("up::", multi=False)}, line("up::", "up::", "up:: [[Runs]]")),
    (CONNECT, {}, insert("up::", "up:: [[Runs]]")),
])
def test_the_line_is_built_again_without_the_missing_moc(run, configured, text, config, expected, missing_first):
    configured(**config)
    mocs = [new_moc(), new_moc("Runs", id_="S08")]
    result = run(mocs if missing_first else mocs[::-1], text, **REST_TAKEN)
    assert changes(result) == [expected]
    assert any("Not created" in told for told in result.relay)


def test_a_note_keeps_its_parents_when_no_moc_is_created(run, configured):
    configured()
    result = run([new_moc()], "up:: [[Old]]\n" + CONNECT, **REST_TAKEN)
    assert changes(result) == []


# ── /garden-audit: several findings on one line ──────────────────────────────


def merged(result):
    ids = {a["id"]: a["action"] for a in result.doc["actions"]}
    return [(r["kind"], ids[r["merged_into"]]) for r in result.doc["tomo"]["left_out"] if r["cause"] == "merged"]


def test_an_orphan_with_a_broken_parent(run):
    result = run([REMOVE, FILE], "up:: [[Alpha]], [[Gone]]\n")
    assert changes(result) == [line("up::", "up:: [[Alpha]], [[Gone]]", "up:: [[Alpha]], [[Nights]]")]
    assert merged(result) == [("remove_up_link", "add_relationship")] and result.relay == []


def test_a_repointed_parent_and_a_filing(run):
    result = run([REPOINT, FILE], "up:: [[Gone]], [[Alpha]]\n")
    assert changes(result) == [line("up::", "up:: [[Gone]], [[Alpha]]", "up:: [[Alpha]], [[Harbour]], [[Nights]]")]
    assert merged(result) == [("add_relationship", "add_relationship")]


def test_a_repoint_replaces_only_the_broken_link(run):
    text = "up:: see [[Gone|g]], [[Alpha]] %% [[Gone]] %%"
    assert changes(run([REPOINT], text + "\n")) == [
        line("up::", text, "up:: see [[Alpha]], [[Harbour]] %% [[Gone]] %%")]


@pytest.mark.parametrize("dead,before,after", [
    (UNLINK, "up:: [[Lost]], [[Alpha]]", "up:: Lost, [[Alpha]], [[Nights]]"),
    (UNLINK, "up:: [[Lost|the old one]]", "up:: the old one, [[Nights]]"),
    (UNLINK, "up:: [[Lost]], [[Lost|x]]", "up:: Lost, x, [[Nights]]"),
    (REPLACE, "up:: [[Lost|l]], [[Alpha]]", "up:: [[Found|l]], [[Alpha]], [[Nights]]"),
])
def test_a_dead_link_on_the_line_is_resolved_as_the_report_says(run, dead, before, after):
    """The report: "Unlink every [[Lost]] (removes the [[ ]] brackets, keeps the text)"."""
    result = run([dead, FILE], before + "\n")
    assert changes(result) == [line("up::", before, after)]
    assert merged(result) == [("resolve_dead_link", "add_relationship")] and result.relay == []


@pytest.mark.parametrize("dead,after", [(UNLINK, "up:: Lost, [[Nights]]"), (REPLACE, "up:: [[Found]], [[Nights]]")])
def test_a_dead_link_that_stands_elsewhere_too_keeps_its_own_action(run, dead, after):
    result = run([dead, FILE], "up:: [[Lost]]\n\nSee ![[Lost|l]].\n")
    assert changes(result) == [
        {"action": "resolve_dead_link", "path": WALK, "target": "Lost", "replace": dead["replace"]},
        line("up::", "up:: [[Lost]]", after)]
    assert causes(result) == []


@pytest.mark.parametrize("body", ["", "\n[[Lost]]\n"])
def test_a_link_to_a_namesake_of_the_dead_note_stays(run, body):
    result = run([UNLINK, FILE], f"up:: [[Maps/Lost]]\n{body}")
    assert [c["action"] for c in changes(result)] == ["resolve_dead_link", "add_relationship"]
    assert changes(result)[1]["line"] == "up:: [[Maps/Lost]], [[Nights]]"


def test_a_broken_parent_that_is_reported_as_dead_too_goes(run):
    dead = {**UNLINK, "target": "Gone"}
    result = run([REMOVE, dead, FILE], "up:: [[Gone]], [[Alpha]]\n")
    assert changes(result) == [line("up::", "up:: [[Gone]], [[Alpha]]", "up:: [[Alpha]], [[Nights]]")]


@pytest.mark.parametrize("before", ["up:: [[Alpha]] ![[Lost]]", "up:: [[Alpha]] %% [[Lost]] %%"])
def test_a_dead_link_tomo_cannot_edit_on_the_line_is_not_written_back(run, before):
    """Hashi resolves it first; the line built from the text before that would bring it back."""
    result = run([UNLINK, FILE], before + "\n")
    assert [c["action"] for c in changes(result)] == ["resolve_dead_link"]
    assert causes(result) == [("add_relationship", "up::", rl.CAUSE_LINE_UNCLEAR)]


def test_what_needs_no_line_stays_when_the_line_is_left_out(run):
    result = run([REMOVE, UNLINK, FILE], "up:: somewhere\n")
    assert [c["action"] for c in changes(result)] == ["remove_up_link", "resolve_dead_link"]
    assert causes(result) == [("add_relationship", "up::", rl.CAUSE_LINE_WITHOUT_LINK)]


def test_fixes_that_only_remove_need_no_line(run, monkeypatch):
    monkeypatch.setattr(VaultKado, "read_note", lambda self, path: pytest.fail(path))
    assert [c["action"] for c in changes(run([REMOVE, UNLINK], "up:: [[Gone]]\n"))] == [
        "remove_up_link", "resolve_dead_link"]


def test_one_parent_allowed_tells_the_second_garden_fix(run, configured):
    configured(parent=entry("up::", multi=False))
    result = run([REPOINT, FILE], "up:: [[Gone]]\n")
    assert changes(result) == [line("up::", "up:: [[Gone]]", "up:: [[Harbour]]")]
    assert causes(result) == [("add_relationship", "up::", rl.CAUSE_SINGLE_LINK_ONLY)]


# ── Markers ──────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("name", PRODUCERS)
def test_the_marker_of_the_vault_configuration_counts(run, configured, name, tmp_path):
    configured(parent=entry("belongs to::", separator=" | "))
    item, moc = PRODUCERS[name]
    result = run([item], "up:: [[Alpha]]\nbelongs to::\n")
    assert changes(result) == [line("belongs to::", "belongs to::", f"belongs to:: [[{moc}]]")]
    assert result.doc["tomo"]["relationship_markers"] == {"parent": "belongs to::", "peer": "related::"}
    left_out_run = run([item], "# Walk\n")
    assert causes(left_out_run) == [("add_relationship", "belongs to::", rl.CAUSE_NO_CERTAIN_PLACE)]


def test_a_broken_parent_under_another_marker_is_removed_there(run, configured):
    """Hashi's remove_up_link knows `up::` only and would report the change as done."""
    configured(parent=entry("belongs to::"))
    result = run([REMOVE], "belongs to:: [[Gone]], [[Alpha]]\n")
    assert changes(result) == [line("belongs to::", "belongs to:: [[Gone]], [[Alpha]]", "belongs to:: [[Alpha]]")]


@pytest.mark.parametrize("name", PRODUCERS)
@pytest.mark.parametrize("blank", ["", " ", None])
def test_a_blank_marker_is_not_configured(run, configured, name, blank):
    configured(parent={**entry("up::"), "marker": blank})
    result = run([PRODUCERS[name][0]], " [[First]] line\nup:: [[Old]]\nrelated::\n")
    assert changes(result) == [] and causes(result) == [("add_relationship", "up::", rl.CAUSE_NOT_CONFIGURED)]


@pytest.mark.parametrize("blank", ["", " ", "\u00a0"])
def test_build_refuses_a_blank_marker(blank):
    found = rl.build(f"{blank}[[First]] line\n", WALK, blank, add=["New"], config={"parent": entry(blank)},
                     next_id=lambda: "I01")
    assert found == (None, rl.CAUSE_NOT_CONFIGURED)


@pytest.mark.parametrize("block", [None, {}, [], {"parent": None}, {"other": entry("x::")}])
def test_the_profile_stands_in_for_a_missing_block(block):
    found = relationships_of(block, "above::", "beside::")
    assert (found.parent_marker, found.peer_marker) == ("above::", "beside::")
    action, cause = rl.build("above:: [[A]]\n", WALK, "above::", add=["B"], config=found.config, next_id=lambda: "I01")
    assert (action["line"], cause) == ("above:: [[A]], [[B]]", None)


def test_the_renderer_reads_the_block_from_the_file(tmp_path):
    path = tmp_path / "vault-config.yaml"
    path.write_text(json.dumps({"relationships": BLOCK}), encoding="utf-8")
    assert ir.load_config(str(path))["relationships"] == BLOCK


# ── Names in another Unicode form ────────────────────────────────────────────


def test_names_compare_in_one_unicode_form_and_stay_as_written():
    nfc, nfd = "Übung", unicodedata.normalize("NFD", "Übung")
    def built(text, **asked):
        return rl.build(text, WALK, "up::", config={"parent": entry("up::")}, next_id=lambda: "I01", **asked)
    assert built(f"up:: [[{nfd}]]", add=[nfc]) == (None, rl.CAUSE_NO_CHANGE)
    assert built(f"up:: [[{nfd}|x]], [[A]]", remove=[nfc])[0]["line"] == "up:: [[A]]"
    action, _cause = built(f"up:: [[{nfd}]]", add=["B"])
    assert action["line"] == f"up:: [[{nfd}]], [[B]]" and action["expected_line"] == f"up:: [[{nfd}]]"
    assert built("up:: [[übung]]", add=[nfc])[0]["line"] == f"up:: [[übung]], [[{nfc}]]"
