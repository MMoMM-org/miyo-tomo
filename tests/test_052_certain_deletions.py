#!/usr/bin/env python3
# version: 0.2.1
"""test_052_certain_deletions.py — lib/certain_deletions.py and the delete builder (052 T2.3).

PRD F4-AC5 to AC7, F5-AC2; SDD "which state counts for a source", ADR-2, ADR-8. The rule under test: a
deletion leaves Tomo only with the hash of a text whose content is known to be safe. The way through the
whole of Pass 2 is in test_052_certain_deletions_pass2.py.

All data is synthetic; every file goes to tmp_path.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TESTS_DIR.parent / "tomo" / "scripts"))

from lib import render_actions, source_baselines  # noqa: E402
from lib.certain_deletions import SourceStates, carried_verbatim, withhold_uncertain_deletes  # noqa: E402
from lib.guard_text import body_sha256  # noqa: E402
from lib.kado_client import KadoConnectionError  # noqa: E402
from lib.render_io import note_body, read_source  # noqa: E402

INBOX = "100 Inbox/"
NOTE = "100 Inbox/Sleep.md"
R1, R2 = "2026-12-27-120000-ab12", "2026-12-28-080000-cd34"
OLD, NEW = "Slept well.\n\nWoke at six.\n", "Slept well.\n\nWoke at six.\nDreamt of rain.\n"
H1, H2 = body_sha256(OLD), body_sha256(NEW)
SUMMARY = "---\ntitle: Sleep\n---\n# Sleep\n\nA short night.\n"


def note_with(body: str) -> str:
    return f"---\ntitle: Sleep\n---\n# Sleep\n\n{body}\n\n## Links\n"


def registry_with(tmp_path, runs: dict, path: str = NOTE) -> Path:
    registry = tmp_path / "source-baselines.json"
    entries = {run: {"body_sha256": h, "read_at": "2026-12-27T12:00:03Z"} for run, h in runs.items()}
    registry.write_text(json.dumps({"version": 1, "sources": {path: entries}}), encoding="utf-8")
    return registry


# ── Carried verbatim ─────────────────────────────────────────────────────────


@pytest.mark.parametrize("name,source,filed,expected", [
    ("whole body between other text", OLD, note_with(OLD), True),
    ("only part of a line", "Milch", note_with("Milchkaffee"), False),
    ("line with more text behind it", "Buy milk", note_with("Buy milk today"), False),
    ("all lines but not in one piece", "a\nb", note_with("a\nx\nb"), False),
    ("lines in another order", "a\nb", note_with("b\na"), False),
    ("a second start after a partial match", "a\na\nb", note_with("a\na\na\nb"), True),
    ("empty source", "", note_with(""), False),
    ("source with frontmatter only", "---\ntags: [x]\n---\n\n  \n", note_with(""), False),
    ("text only in the filed frontmatter", "title: Sleep", SUMMARY, False),
    ("rewritten embed", "See ![[map.png]]", note_with("See ![[Assets/map.png|map.png]]"), False),
    ("line ends and trailing spaces differ", "a  \r\nb\t\r\n", note_with("a\nb"), True),
    ("indentation differs", "    code", note_with("code"), False),
    ("a line separator is no line end", "a\u2028b", note_with("a\nb"), False),
])
def test_carried_verbatim(name, source, filed, expected):
    assert carried_verbatim(source, filed) is expected, name


# ── Which state counts ───────────────────────────────────────────────────────


@pytest.mark.parametrize("name,runs,read,filed,expected", [
    ("nothing edited, summary", {R1: H1}, OLD, SUMMARY, (H1, None)),
    ("nothing edited, whole body", {R1: H1}, OLD, note_with(OLD), (H1, None)),
    ("edited between the passes, whole body", {R1: H1}, NEW, note_with(NEW), (H2, None)),
    ("edited between the passes, summary", {R1: H1}, NEW, SUMMARY, (H1, None)),
    ("plugin wrote frontmatter", {R1: H1}, f"---\nseen: 1\n---\n{OLD}", SUMMARY, (H1, None)),
    ("no entry, summary", {}, OLD, SUMMARY, (None, "not-recorded")),
    ("entry of another run only", {R2: H1}, OLD, SUMMARY, (None, "not-recorded")),
    ("no entry, whole body", {}, OLD, note_with(OLD), (H1, None)),
    ("unread in Pass 1, summary", {R1: None}, OLD, SUMMARY, (None, "unread-before")),
    ("unread in Pass 2", {R1: H1}, None, SUMMARY, (None, "unread-now")),
    ("text at the top in Pass 2", {R1: H1}, f"---\nDreamt.\n---\n{OLD}", note_with(OLD), (None, "text-at-top")),
    ("empty in Pass 2, never carried", {R1: H1}, "", note_with(""), (H1, None)),
    ("empty in Pass 2 without an entry", {}, "", note_with(""), (None, "not-recorded")),
])
def test_which_state_counts(tmp_path, name, runs, read, filed, expected):
    states = SourceStates([R1], registry_with(tmp_path, runs))
    states.add_read(NOTE, read, filed)
    assert states.expected(NOTE) == expected, name


def test_a_source_pass_2_does_not_read_has_its_baseline(tmp_path):
    states = SourceStates([R1], registry_with(tmp_path, {R1: H1}))
    assert states.expected(NOTE) == (H1, None)


def test_two_runs_that_read_different_texts_leave_no_certain_one(tmp_path):
    states = SourceStates([R1, R2], registry_with(tmp_path, {R1: H1, R2: H2}))
    assert states.expected(NOTE) == (None, "changed-between")


@pytest.mark.parametrize("text", [None, "{", "[]"])
def test_a_missing_or_damaged_registry_records_nothing(tmp_path, text, capsys):
    registry = tmp_path / "source-baselines.json"
    if text is not None:
        registry.write_text(text, encoding="utf-8")
    assert SourceStates([R1], registry).expected(NOTE) == (None, "not-recorded")


def test_the_last_carried_text_counts_when_several_notes_came_from_one_source(tmp_path):
    states = SourceStates([R1], registry_with(tmp_path, {R1: H1}))
    states.add_read(NOTE, OLD, note_with(OLD))
    states.add_read(NOTE, NEW, note_with(NEW))
    states.add_read(NOTE, NEW, SUMMARY)
    assert states.expected(NOTE) == (H2, None)


def test_one_failed_read_of_several_keeps_the_source(tmp_path):
    states = SourceStates([R1], registry_with(tmp_path, {R1: H1}))
    states.add_read(NOTE, None, note_with(""))
    states.add_read(NOTE, OLD, note_with(OLD))
    assert states.expected(NOTE) == (None, "unread-now")


def test_text_at_the_top_in_one_of_several_reads_keeps_the_source(tmp_path):
    states = SourceStates([R1], registry_with(tmp_path, {R1: H1}))
    states.add_read(NOTE, f"---\nDreamt.\n---\n{OLD}", note_with(OLD))
    states.add_read(NOTE, OLD, note_with(OLD))
    assert states.expected(NOTE) == (None, "text-at-top")


def test_a_note_that_was_not_made_keeps_the_source(tmp_path):
    states = SourceStates([R1], registry_with(tmp_path, {R1: H1}))
    states.add_read(NOTE, OLD, note_with(OLD))
    states.add_not_filed([item("S01"), item("S02")], [item("S01")], INBOX)
    assert states.expected(NOTE) == (None, "not-filed")


def test_why_uncertain_agrees_with_lookup(tmp_path):
    for runs in ({}, {R1: None}, {R1: H1}, {R1: H1, R2: H1}, {R1: H1, R2: H2}, {R1: None, R2: H1}):
        registry = registry_with(tmp_path, runs)
        certain = source_baselines.lookup(registry, NOTE, [R1, R2]) is not None
        assert (source_baselines.why_uncertain(registry, NOTE, [R1, R2]) is None) is certain, runs


def test_each_deletion_is_decided_by_one_lookup(monkeypatch, tmp_path):
    asked = []
    states = SourceStates([R1], registry_with(tmp_path, {R1: H1}))
    real = states.expected
    monkeypatch.setattr(states, "expected", lambda path: asked.append(path) or real(path))
    withhold_uncertain_deletes([{"id": "I01", "action": "move_note"}, delete("I02", NOTE)], states)
    assert asked == [NOTE]


# ── Reading in Pass 2 ────────────────────────────────────────────────────────


class Kado:
    def __init__(self, reply):
        self.reply = reply

    def read_note(self, path):
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply


@pytest.mark.parametrize("reply", [KadoConnectionError("down"), {}, {"content": None}])
def test_a_source_that_could_not_be_read_is_not_an_empty_one(reply):
    assert read_source(Kado(reply), NOTE) is None


def test_an_empty_note_is_read(capsys):
    assert read_source(Kado({"content": ""}), NOTE) == ""
    assert capsys.readouterr().err == ""


@pytest.mark.parametrize("content,body", [
    (None, ""), ("", ""), ("---\na: 1\n---\n\nText\n", "Text"), ("\nText\n", "Text"), ("---\nopen", "---\nopen"),
])
def test_note_body_is_what_the_template_gets(content, body):
    assert note_body(content) == body


# ── The one place every deletion passes ──────────────────────────────────────


def delete(id_, path, depends_on=()):
    return {"id": id_, "action": "delete_source", "source_path": path, "reason": "r", "depends_on": list(depends_on)}


def test_an_uncertain_deletion_is_taken_out_and_reported(tmp_path):
    move = {"id": "I01", "action": "move_note"}
    actions = [move, delete("I02", NOTE, ["I01"])]
    kept, withheld = withhold_uncertain_deletes(actions, SourceStates([R1], tmp_path / "none.json"))
    assert kept == [move]
    assert withheld == [{"id": "I02", "source_path": NOTE, "reason": "r", "cause": "not-recorded"}]
    assert len(actions) == 2, "the caller's list is left alone"


def test_a_certain_deletion_stays_and_carries_its_hash(tmp_path):
    action = delete("I02", NOTE)
    kept, withheld = withhold_uncertain_deletes([action], SourceStates([R1], registry_with(tmp_path, {R1: H1})))
    assert (kept, withheld) == ([{**delete("I02", NOTE), "expected_body_sha256": H1}], [])


def test_the_audio_file_stays_with_its_transcript(tmp_path):
    actions = [delete("I02", NOTE), delete("I03", "100 Inbox/Sleep.m4a", ["I02"])]
    kept, withheld = withhold_uncertain_deletes(actions, SourceStates([R1], tmp_path / "none.json"))
    assert kept == []
    assert [(w["id"], w["cause"]) for w in withheld] == [("I02", "not-recorded"), ("I03", "transcript-kept")]


def test_a_file_that_is_no_note_needs_no_text(tmp_path):
    audio = delete("I02", "100 Inbox/Alone.m4a")
    assert withhold_uncertain_deletes([audio], SourceStates([], tmp_path / "none.json")) == ([audio], [])


# ── What each deletion waits for ─────────────────────────────────────────────

CFG = {
    "concepts.inbox": INBOX, "concepts.calendar.granularities.daily.path": "Calendar/301 Daily/",
    "daily_log.heading": "Daily Log", "daily_log.heading_level": 2,
}


def item(id_="S01", **extra):
    base = {"id": id_, "source_path": "Sleep", "item_key": NOTE, "title": f"Sleep {id_}", "template": "t",
            "rendered_file": f"{id_}.md", "destination": "Atlas/202 Notes/", "parent_mocs": [], "tags": []}
    return {**base, **extra}


def daily(*dates):
    entry = {"accepted": True, "content": "Slept", "source_stem": "Sleep", "source_item_key": NOTE}
    return [{"date": d, "log_entries": [dict(entry)]} for d in dates]


def build(confirmed=(), daily_updates=(), skipped=(), **groups):
    actions, _ = render_actions.build_actions(
        [i for i in confirmed if i.get("rendered_file")], list(confirmed), list(daily_updates), list(skipped), CFG,
        **groups)
    return actions


def ids(actions, *kinds):
    return [a["id"] for a in actions if a["action"] in kinds]


def test_a_source_with_a_note_and_a_daily_entry_waits_for_both():
    actions = build([item()], daily("2026-12-26", "2026-12-27"))
    (deletion,) = [a for a in actions if a["action"] == "delete_source"]
    assert deletion["depends_on"] == ids(actions, "move_note") + ids(actions, "update_log_entry")
    assert len(deletion["depends_on"]) == 3


def test_the_audio_file_waits_for_everything_its_transcript_waits_for_and_for_its_deletion():
    actions = build([item(audio_peer="Sleep.m4a")], daily("2026-12-27"))
    transcript, audio = [a for a in actions if a["action"] == "delete_source"]
    assert audio["source_path"] == "100 Inbox/Sleep.m4a"
    assert audio["depends_on"] == transcript["depends_on"] + [transcript["id"]]
    assert int(audio["id"][1:]) > int(transcript["id"][1:]), "Hashi deletes in the order of the ids"


def test_a_ticked_delete_waits_for_what_else_was_made_from_the_source():
    ticked = {"id": "S02", "source_path": "Sleep", "item_key": NOTE, "disposition": "delete_source"}
    actions = build([item(keep_source=True)], daily("2026-12-27"), [ticked])
    (deletion,) = [a for a in actions if a["action"] == "delete_source"]
    assert deletion["depends_on"] == ids(actions, "move_note", "update_log_entry")


def test_a_ticked_delete_of_a_source_nothing_was_made_from_waits_for_nothing():
    ticked = {"id": "S02", "source_path": "Sleep", "item_key": NOTE, "disposition": "delete_source"}
    (deletion,) = [a for a in build(skipped=[ticked]) if a["action"] == "delete_source"]
    assert deletion["depends_on"] == []


def test_a_source_of_two_groups_waits_for_both_inserts():
    groups = [{"handler": h, "target_path": f"Efforts/{h}.md", "marker": "## Log", "composed_block": "- x",
               "source_paths": [NOTE], "placement": "inside"} for h in ("one", "two")]
    actions = build(tag_handler_groups=groups,
                    approved_tag_handler_group_ids=[render_actions.group_id(g) for g in groups])
    (deletion,) = [a for a in actions if a["action"] == "delete_source"]
    assert deletion["depends_on"] == ids(actions, "insert_under_marker")
    assert len(deletion["depends_on"]) == 2


def test_two_deletions_of_a_source_a_group_used_both_wait_for_the_insert():
    ticked = {"id": "S02", "source_path": "Sleep", "item_key": NOTE, "disposition": "delete_source"}
    group = {"handler": "log", "target_path": "Efforts/Log.md", "marker": "## Log", "composed_block": "- x",
             "source_paths": [NOTE], "placement": "inside"}
    actions = build(daily_updates=daily("2026-12-27"), skipped=[ticked], tag_handler_groups=[group],
                    approved_tag_handler_group_ids=[render_actions.group_id(group)])
    (insert,) = ids(actions, "insert_under_marker")
    waiting = [a["depends_on"] for a in actions if a["action"] == "delete_source"]
    assert waiting == [ids(actions, "update_log_entry") + [insert]] * 2


def test_proposed_mocs_delete_no_source():
    moc = item("MOC01", action="create_moc", source_path=None, item_key=None)
    assert ids(build([moc]), "create_moc") and not ids(build([moc]), "delete_source")
