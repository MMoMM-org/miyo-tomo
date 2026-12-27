#!/usr/bin/env python3
# version: 0.1.0
"""test_052_withdrawal_and_coverage.py — a deliberate gap passes, an accidental one stops the run (052 T2.4).

PRD F1-AC4, F2-AC8, F5-AC2, F5-AC3; SDD "Coverage check". Every set is written by the real renderer
(`instruction-render.py`, only Kado is a fake) and checked by the real `instructions-diff.py`. No builder
leaves a change out yet, so `producer` stands in for it: it takes the built action out and appends a record to
`left_out_changes`, the list the builders are given for this.

All data is synthetic; every file goes to tmp_path.
"""
from __future__ import annotations

import copy
import json
import subprocess
import sys

import pytest
from jsonschema import validate

from baselines_kit import every_source_has_a_baseline
import test_052_certain_deletions_pass2 as kit
from test_052_certain_deletions_pass2 import AUDIO, INBOX, NOTE, SCRIPTS_DIR, TICKED, daily, ir, item, pass2  # noqa: F401

from lib import action_dependencies, left_out, relationship_lines  # noqa: E402
from lib.left_out_notices import _NO_WORDS, _REASONS, left_out_notices  # noqa: E402
from lib.render_dependents import withdraw_dependents  # noqa: E402

FILED = "Atlas/202 Notes/Sleep log.md"
MOC, WALK = "Atlas/200 Maps/Nights.md", "Atlas/202 Notes/Walk.md"
TAKEN = {FILED: "# another note\n"}
MOC_ITEM = {"id": "S09", "action": "create_moc", "title": "Rest", "template": "T/note.md", "parent_mocs": [],
            "destination": "Atlas/200 Maps/", "supporting_items": "S01", "tags": []}


class VaultKado(kit.FakeKado):
    """The fake of the kit, which also lists folders and finds notes by name."""

    def list_dir(self, folder, depth=1):
        inside = [p for p in self.notes if p.rsplit("/", 1)[0] == folder.rstrip("/")]
        return [{"path": p, "type": "file"} for p in inside] or super().list_dir(folder, depth)

    def search_by_name(self, name):
        return [{"path": p} for p in self.notes if name in p.rsplit("/", 1)[-1]]

    def resolve_stem_to_path(self, stem):
        return next((p for p in self.notes if p.rsplit("/", 1)[-1] == f"{stem}.md"), None)

    def graph(self, operation, path, limit=None):
        return []


@pytest.fixture(autouse=True)
def vault(monkeypatch):
    monkeypatch.setattr(kit, "FakeKado", VaultKado)


@pytest.fixture
def producer(monkeypatch):
    """`change(actions, left_out_changes)` runs right behind the real builder, as part of it."""
    def install(change, builder="build_actions"):
        real = getattr(ir, builder)

        def build(*args, left_out_changes, **kwargs):
            result = real(*args, left_out_changes=left_out_changes, **kwargs)
            change(result[0] if isinstance(result, tuple) else result, left_out_changes)
            return result
        monkeypatch.setattr(ir, builder, build)
    return install


def leaves_out(kind, cause, *, field=None, replacement=None):
    """A producer that leaves out the first action of ``kind`` (with ``field``), or makes it another way."""
    def change(actions, records):
        gone = next(a for a in actions if a["action"] == kind and (field is None or a.get("field") == field))
        at = actions.index(gone)
        actions[at:at + 1] = [{"id": gone["id"], "applied": False, **replacement}] if replacement else []
        records.append(left_out.from_action(gone, cause, replacement and replacement["action"]))
    return change


def trackers(*values, date="2026-12-27"):
    return [{"date": date, "trackers": [
        {"accepted": True, "field": field, "value": value, "source_stem": "Sleep", "source_item_key": NOTE}
        for field, value in values]}]


def audit(tmp_path, doc):
    """The exit code and output of the real script for a changed set."""
    path = tmp_path / "changed.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    found = subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / "instructions-diff.py"), "--suggestions", str(tmp_path / "parsed.json"),
         "--instructions", str(path), "--groups-dir", str(tmp_path / "groups")],
        capture_output=True, text=True)
    assert found.returncode in (0, 1), found.stderr
    return found.returncode, found.stdout


def assert_only_the_record_lets_it_pass(tmp_path, result, key="left_out"):
    """The set passes as written. Without any one record, or with one that names something else, it does not."""
    assert result.audit.returncode == 0, result.audit.stdout
    schema = json.loads((SCRIPTS_DIR.parent / "schemas" / "hashi-instructions.schema.json").read_text(encoding="utf-8"))
    on_the_wire = copy.deepcopy(result.doc)
    for action in on_the_wire["actions"]:
        action.pop("expected_absent_marker", None)  # a field of phase 3
    validate(on_the_wire, schema)
    records = result.doc["tomo"][key]
    assert records
    for index in range(len(records)):
        doc = copy.deepcopy(result.doc)
        del doc["tomo"][key][index]
        assert audit(tmp_path, doc)[0] == 1, f"passes without {records[index]}"
        names = ("kind", "note", "field") if key == "left_out" else ("id", "item_key")
        for name in names:
            doc = copy.deepcopy(result.doc)
            doc["tomo"][key][index][name] = "add_relationship" if name == "kind" and \
                records[index]["kind"] != "add_relationship" else "link_to_moc" if name == "kind" else "Other"
            assert audit(tmp_path, doc)[0] == 1, f"passes with another {name} in {records[index]}"
    doc = copy.deepcopy(result.doc)
    doc["tomo"][key].append(copy.deepcopy(records[0]))
    assert audit(tmp_path, doc)[0] == 1, "one record twice"


def kinds(result):
    return [a["action"] for a in result.doc["actions"]]


def assert_told(result, *lines):
    """The same lines, once each, in the document and in the relay; nothing internal in them."""
    for line in lines:
        assert result.relay.count(line) == 1, result.relay
        assert result.md.split("\n").count(line) == 1, line
    for line in result.relay:
        assert line.startswith("- ⚠️ **")
        assert not any(word in line for word in ("_", "I0", "depends", "left-out"))


# ── A producer leaves a change out ───────────────────────────────────────────


def test_a_left_out_tracker_keeps_its_source_and_the_run_goes_on(pass2, producer, tmp_path):  # noqa: F811
    producer(leaves_out("update_tracker", "value-since-entered", field="Sleep"))
    result = pass2([item()], trackers(("Sleep", "6"), ("Steps", "9000")))
    assert kinds(result) == ["move_note", "update_tracker"]
    assert result.doc["tomo"]["left_out"] == [
        {"id": "I02", "kind": "update_tracker", "note": kit.DAILY, "field": "Sleep", "cause": "value-since-entered"}]
    assert_told(
        result,
        f"- ⚠️ **Not changed:** `Sleep` in [[2026-12-27]] — {_NO_WORDS}",
        "- ⚠️ **Not deleted:** [[Sleep]] — a change that was to carry its content over is not in these instructions")
    assert_only_the_record_lets_it_pass(tmp_path, result)


def test_two_values_for_one_tracker_are_both_left_out(pass2, producer, tmp_path):  # noqa: F811
    change = leaves_out("update_tracker", "two-values")
    producer(lambda actions, records: (change(actions, records), change(actions, records)))
    result = pass2([], trackers(("Sleep", "6"), ("Sleep", "7")))
    assert kinds(result) == []
    assert len(result.doc["tomo"]["left_out"]) == 2
    assert_only_the_record_lets_it_pass(tmp_path, result)


def test_a_record_for_one_tracker_does_not_cover_another(pass2, producer, tmp_path):  # noqa: F811
    producer(leaves_out("update_tracker", "two-values", field="Sleep"))
    result = pass2([], trackers(("Sleep", "6"), ("Steps", "9000")))
    result.doc["tomo"]["left_out"][0]["field"] = "Steps"
    rc, out = audit(tmp_path, result.doc)
    assert rc == 1
    assert "update_tracker 2026-12-27 Sleep [MISSING]" in out


def test_a_day_without_a_note_does_not_use_up_the_record_of_another_day(pass2, producer):  # noqa: F811
    producer(leaves_out("update_tracker", "two-values", field="Sleep"))
    result = pass2([item()], trackers(("Steps", "1"), date="2026-12-26") + trackers(("Sleep", "6")))
    assert kinds(result) == ["move_note"] and len(result.doc["tomo"]["skipped_daily"]) == 1
    assert result.audit.returncode == 0, result.audit.stdout


def test_a_day_without_a_note_takes_only_its_own_trackers_out(pass2):  # noqa: F811
    result = pass2([item()], trackers(("Steps", "1")) + trackers(("Steps", "2"), date="2026-12-26"))
    assert kinds(result) == ["move_note", "update_tracker"]
    assert result.audit.returncode == 0, result.audit.stdout


def test_equal_trackers_can_become_one_action(pass2, producer, tmp_path):  # noqa: F811
    def merge(actions, records):
        first, second = [a for a in actions if a["action"] == "update_tracker"]
        actions.remove(second)
        records.append(left_out.from_action(second, left_out.MERGED, merged_into=first["id"]))
    producer(merge)
    result = pass2([], trackers(("Sleep", "6"), ("Sleep", "6")))
    assert kinds(result) == ["update_tracker", "delete_source"]
    assert result.relay == [] and "Changes left out" not in result.md
    assert_only_the_record_lets_it_pass(tmp_path, result)
    result.doc["actions"] = [a for a in result.doc["actions"] if a["action"] != "update_tracker"]
    result.doc["action_count"] = 1
    assert "no update_tracker in the set makes this change" in audit(tmp_path, result.doc)[1]


def test_a_record_of_an_action_that_is_in_the_set_is_refused(pass2, tmp_path):  # noqa: F811
    result = pass2([], trackers(("Sleep", "6"), ("Steps", "1")))
    doc = result.doc
    tracker = doc["actions"][0]
    doc["tomo"]["left_out"] = [left_out.from_action(tracker, "two-values")]
    doc["actions"][1] = {**tracker, "id": "I09"}
    assert audit(tmp_path, doc)[0] == 1


# ── Relationship lines ───────────────────────────────────────────────────────

EXTENSION = {"id": "S05", "action": "extend_moc", "target_moc": "Nights", "supporting_items": ["Walk"],
             "override_preserve_existing_up": False}
INSERT = {"action": "insert_under_marker", "target_path": WALK, "placement": "inside", "content": "up:: [[Nights]]",
          "anchor": {"type": "callout", "value": "[!connect] Links"}, "expected_absent_marker": "up::"}
VAULT = {MOC: "# Nights\n", WALK: "# Walk\n"}


def test_an_extension_line_left_out(pass2, producer, tmp_path):  # noqa: F811
    producer(leaves_out("add_relationship", relationship_lines.CAUSE_NO_CERTAIN_PLACE))
    result = pass2([EXTENSION], notes=VAULT)
    assert kinds(result) == ["link_to_moc"]
    assert_told(result, "- ⚠️ **Not changed:** `up::` in [[Walk]] — the note has no such line, and no certain "
                        "place for a new one")
    assert_only_the_record_lets_it_pass(tmp_path, result)


def test_an_extension_line_made_another_way(pass2, producer, tmp_path):  # noqa: F811
    producer(leaves_out("add_relationship", "line-missing", replacement=INSERT))
    result = pass2([EXTENSION], notes=VAULT)
    assert kinds(result) == ["insert_under_marker", "link_to_moc"]
    assert result.relay == []
    assert_only_the_record_lets_it_pass(tmp_path, result)
    result.doc["actions"].pop(0)
    rc, out = audit(tmp_path, result.doc)
    assert rc == 1 and "its replacement insert_under_marker is not in the set" in out


def test_a_member_that_is_not_there_is_recorded_too(pass2):  # noqa: F811
    result = pass2([EXTENSION], notes={MOC: "# Nights\n"})
    (record,) = result.doc["tomo"]["left_out"]
    assert (record["note"], record["field"], record["cause"]) == ("Walk", "up::", "child-missing")
    assert result.relay == ["- ⚠️ **Not changed:** `up::` in [[Walk]] — the note was not found"]
    assert "Up-link child not found" in result.md and "Changes left out" not in result.md
    assert result.audit.returncode == 0, result.audit.stdout


def test_a_line_of_a_new_mocs_member_left_out(pass2, producer, tmp_path):  # noqa: F811
    producer(leaves_out("add_relationship", relationship_lines.CAUSE_NOTE_UNREADABLE))
    moc = {**MOC_ITEM, "supporting_items": ["Walk"], "override_preserve_existing_up": False}
    result = pass2([moc], notes=VAULT)
    assert "add_relationship" not in kinds(result)
    assert result.audit.returncode == 0, result.audit.stdout
    for change in ({"note": "Other"}, {"field": "x::"}, {"kind": "edit_frontmatter"}):
        doc = copy.deepcopy(result.doc)
        doc["tomo"]["left_out"][0].update(change)
        assert "was never expected" in audit(tmp_path, doc)[1]


# ── /garden-audit ────────────────────────────────────────────────────────────

GARDEN = [
    {"id": "G1", "garden_action": "remove_up_link", "path": WALK, "stem": "Walk", "link": "Gone"},
    {"id": "G2", "garden_action": "file_note", "path": WALK, "stem": "Walk", "target_moc": "Nights"},
    {"id": "G3", "garden_action": "resolve_dead_link", "path": WALK, "stem": "Walk", "target": "Lost", "replace": ""},
]


def test_garden_fixes_of_one_line_become_one_action(pass2, producer, tmp_path):  # noqa: F811
    def one_line(actions, records):
        line = next(a for a in actions if a["action"] == "add_relationship")
        for kind in ("remove_up_link", "resolve_dead_link"):
            gone = next(a for a in actions if a["action"] == kind)
            actions.remove(gone)
            records.append(left_out.from_action(gone, left_out.MERGED, "add_relationship", line["id"]))
    producer(one_line, "build_garden_audit_actions")
    result = pass2(GARDEN, notes=VAULT, upstream="garden-audit")
    assert kinds(result) == ["link_to_moc", "add_relationship"]
    assert_only_the_record_lets_it_pass(tmp_path, result)


def test_a_garden_line_that_is_inserted_instead(pass2, producer, tmp_path):  # noqa: F811
    producer(leaves_out("add_relationship", "line-missing", replacement=INSERT), "build_garden_audit_actions")
    result = pass2(GARDEN, notes=VAULT, upstream="garden-audit")
    assert "insert_under_marker" in kinds(result) and "add_relationship" not in kinds(result)
    assert_only_the_record_lets_it_pass(tmp_path, result)


def test_a_garden_line_that_could_not_be_read(pass2, producer, tmp_path):  # noqa: F811
    producer(leaves_out("add_relationship", relationship_lines.CAUSE_NOTE_UNREADABLE), "build_garden_audit_actions")
    result = pass2(GARDEN, notes=VAULT, upstream="garden-audit")
    assert_told(result, "- ⚠️ **Not changed:** `up::` in [[Walk]] — Tomo could not read the note")
    assert_only_the_record_lets_it_pass(tmp_path, result)


def test_two_garden_fixes_do_not_share_one_action(pass2, tmp_path):  # noqa: F811
    twice = [GARDEN[0], {**GARDEN[0], "id": "G4", "link": "Lost"}]
    result = pass2(twice, notes=VAULT, upstream="garden-audit")
    assert result.audit.returncode == 0, result.audit.stdout
    parsed = json.loads((tmp_path / "parsed.json").read_text(encoding="utf-8"))
    parsed["confirmed_items"][1]["link"] = "Gone"
    (tmp_path / "parsed.json").write_text(json.dumps(parsed), encoding="utf-8")
    assert audit(tmp_path, result.doc)[0] == 1


# ── What depends on a dropped action goes with it ────────────────────────────

PARENT = {"parent_moc": "Nights", "parent_mocs": ["Nights"]}
GROUP = {"handler": "log", "target_path": FILED, "marker": "## Log", "composed_block": "- x",
         "source_paths": [f"{INBOX}Other.md"], "placement": "inside"}


def test_a_withdrawn_move_takes_its_entry_and_its_deletion_with_it(pass2, tmp_path):  # noqa: F811
    result = pass2([item(**PARENT)], notes={MOC: "# Nights\n", **TAKEN})
    assert kinds(result) == []
    (clash,) = result.doc["tomo"]["destination_clashes"]
    assert clash["withdrawn_moc_links"] == [{"source_note_title": "Sleep log", "target_moc": "Nights"}]
    assert_told(result, "- ⚠️ **Not deleted:** [[Sleep]] — the destination note was claimed by another approved item")
    assert result.audit.returncode == 0, result.audit.stdout
    del result.doc["tomo"]["destination_clashes"]
    assert audit(tmp_path, result.doc)[0] == 1


def test_what_writes_into_the_unfiled_note_goes_too(pass2, producer, tmp_path):  # noqa: F811
    """`annotate` stands in for T3.5, which runs it in the renderer."""
    producer(lambda actions, _records: action_dependencies.annotate(actions))
    result = pass2([item(**PARENT)], notes={MOC: "# Nights\n", f"{INBOX}Other.md": kit.BODY, **TAKEN},
                   groups=[GROUP], baseline=None)
    assert kinds(result) == []
    (record,) = result.doc["tomo"]["left_out"]
    assert (record["kind"], record["note"], record["field"], record["cause"]) == (
        "insert_under_marker", FILED, "Log", left_out.DEPENDENCY_LEFT_OUT)
    assert_told(result, "- ⚠️ **Not changed:** the text for [[Sleep log]] — it needs a note that these instructions "
                        "do not file or create")
    assert_only_the_record_lets_it_pass(tmp_path, result)


def test_an_entry_of_a_namesake_goes_by_its_own_dependency(pass2, producer):  # noqa: F811
    """Two notes of one title, one entry each (T3.5): only the entry of the unfiled one goes."""
    def own_entries(actions, _records):
        moves = [a for a in actions if a["action"] == "move_note"]
        entry = next(a for a in actions if a["action"] == "link_to_moc")
        entry["depends_on"] = [moves[0]["id"]]
        actions.insert(actions.index(entry) + 1, {**entry, "id": "I90", "anchor": dict(entry["anchor"]),
                                                  "depends_on": [moves[1]["id"]]})
    producer(own_entries)
    twin = item("S02", destination="Atlas/Other/", **PARENT)
    result = pass2([item(**PARENT), twin], notes={MOC: "# Nights\n", **TAKEN})
    assert [a["id"] for a in result.doc["actions"] if a["action"] == "link_to_moc"] == ["I90"]
    assert result.audit.returncode == 0, result.audit.stdout


def test_a_recording_stays_when_only_its_transcripts_deletion_is_withdrawn(pass2, producer):  # noqa: F811
    producer(leaves_out("insert_under_marker", "value-since-entered"))
    group = {**GROUP, "target_path": WALK, "source_paths": [NOTE]}
    result = pass2([item(audio_peer="Sleep.m4a")], groups=[group], notes=VAULT)
    assert result.deleted == [] and AUDIO not in str(result.doc["actions"][-1])
    assert "[[Sleep.m4a]] — it stays together with its transcript" in "\n".join(result.relay)
    assert result.audit.returncode == 0, result.audit.stdout


def test_dependents_go_until_nothing_changes():
    actions = [
        {"id": "I05", "action": "delete_source", "source_path": AUDIO, "depends_on": ["I04"]},
        {"id": "I04", "action": "delete_source", "source_path": NOTE, "depends_on": ["I03"]},
        {"id": "I03", "action": "edit_frontmatter", "path": WALK, "property": "up", "depends_on": ["I02"]},
        {"id": "I02", "action": "insert_under_marker", "target_path": FILED, "depends_on": ["I01"]},
        {"id": "I06", "action": "add_relationship", "target_moc_path": WALK, "marker": "up::"},
    ]
    before, records = copy.deepcopy(actions), []
    kept, deletions, causes = withdraw_dependents(actions, ["I01"], records)
    assert [a["id"] for a in kept] == ["I06"]
    assert [r["id"] for r in records] == ["I02", "I03"]
    assert [d["id"] for d in deletions] == ["I04", "I05"]
    assert causes == {"I02": "content-left-out", "I03": "content-left-out",
                      "I04": "transcript-kept", "I05": "transcript-kept"}
    assert actions == before


def test_what_needs_a_replaced_change_stays():
    insert = {"id": "I01", "action": "insert_under_marker", "target_path": WALK}
    deletion = {"id": "I02", "action": "delete_source", "source_path": NOTE, "depends_on": ["I01"]}
    records = [left_out.record("add_relationship", WALK, "up::", "line-missing", "I01", "insert_under_marker")]
    assert withdraw_dependents([insert, deletion], [], records) == ([insert, deletion], [], {})
    assert len(records) == 1


def test_an_unreported_gap_stops_the_run(pass2, producer, monkeypatch, tmp_path):  # noqa: F811
    """An action needs one that no guard and no producer reported: nothing is written."""
    producer(lambda actions, _records: actions[0].update(depends_on=["I77"]))
    monkeypatch.setattr(kit, "Result", lambda _path, rc, capsys: (rc, capsys.readouterr().err))
    rc, stderr = pass2([], trackers(("Sleep", "6")))
    assert rc == 2 and "names unknown id(s) ['I77']" in stderr
    assert not (tmp_path / "tomo-tmp" / "rendered" / "instructions.json").exists()


# ── Reported drops of today that stopped a correct run ───────────────────────


def test_a_new_moc_that_is_not_created_takes_the_entries_into_it(pass2, tmp_path):  # noqa: F811
    result = pass2([MOC_ITEM, item()], notes={"Atlas/200 Maps/Rest.md": "# Rest\n"})
    assert kinds(result) == ["move_note", "delete_source"]
    assert result.audit.returncode == 0, result.audit.stdout
    del result.doc["tomo"]["destination_clashes"]
    assert audit(tmp_path, result.doc)[0] == 1


@pytest.mark.parametrize("daily_updates,skipped", [([], []), (daily(), []), (daily(), [TICKED])])
def test_a_source_kado_could_not_confirm_does_not_stop_the_run(pass2, tmp_path, daily_updates, skipped):  # noqa: F811
    result = pass2([item(**PARENT)], daily_updates, skipped, notes={NOTE: None, MOC: "# Nights\n"})
    assert result.rc == 0 and "move_note" not in kinds(result)
    assert "Source note not read" in result.md
    assert "- ⚠️ **Not filed:** [[Sleep]] — there is no note at its place in the inbox any more" in result.relay
    assert_only_the_record_lets_it_pass(tmp_path, result, "dropped_sources")


def test_a_source_kado_did_not_answer_for_is_named(pass2, monkeypatch):  # noqa: F811
    monkeypatch.setattr(VaultKado, "note_exists", lambda *_args: 1 / 0)
    result = pass2([item()])
    assert result.relay == ["- ⚠️ **Not filed:** [[Sleep]] — Tomo could not reach it. It stays in the inbox; run "
                            "`/inbox` again when Kado answers"]
    assert result.audit.returncode == 0, result.audit.stdout


def test_a_source_with_two_deletions_and_a_clash_does_not_stop_the_run(pass2):  # noqa: F811
    result = pass2([item()], skipped=[TICKED], notes=TAKEN)
    assert len(result.doc["tomo"]["delete_withdrawals"]) == 2
    assert result.audit.returncode == 0, result.audit.stdout


def test_a_clash_does_not_use_up_the_deletion_of_a_namesake(pass2, monkeypatch):  # noqa: F811
    every_source_has_a_baseline(monkeypatch)
    namesake = {**TICKED, "item_key": f"{INBOX}Old/Sleep.md"}
    result = pass2([item()], skipped=[namesake], notes={f"{INBOX}Old/Sleep.md": kit.BODY, **TAKEN})
    assert result.deleted == [f"{INBOX}Old/Sleep.md"]
    assert result.audit.returncode == 0, result.audit.stdout


# ── Words ────────────────────────────────────────────────────────────────────


def test_every_relationship_cause_has_its_own_words():
    causes = {v for k, v in vars(relationship_lines).items() if k.startswith("CAUSE_")} - {left_out.NO_CHANGE}
    assert causes | {left_out.DEPENDENCY_LEFT_OUT, left_out.PART_LEFT_OUT, "child-missing", "non-markdown-asset"} == set(_REASONS)
    assert len(set(_REASONS.values())) == len(_REASONS)


def test_each_kind_names_what_was_not_changed():
    def line(kind, field):
        (found,) = left_out_notices([left_out.record(kind, WALK, field, "note-unreadable", "I07")])
        return found.removeprefix("- ⚠️ **Not changed:** ").split(" — ")[0]
    assert {kind: line(kind, "X") for kind in left_out.KINDS} == {
        "link_to_moc": "the entry for [[X]] in [[Walk]]", "remove_up_link": "the link to `X` in [[Walk]]",
        "resolve_dead_link": "the link to `X` in [[Walk]]", "insert_under_marker": "the text for [[Walk]]",
        "add_relationship": "`X` in [[Walk]]", "edit_frontmatter": "`X` in [[Walk]]",
        "update_tracker": "`X` in [[Walk]]"}


def test_a_change_that_is_made_is_not_reported():
    records = [left_out.record("add_relationship", WALK, "up::", cause, None, other, survivor)
               for cause, other, survivor in ((left_out.NO_CHANGE, None, None), (left_out.MERGED, None, "I01"),
                                              ("line-missing", "insert_under_marker", None))]
    assert left_out_notices(records) == []
