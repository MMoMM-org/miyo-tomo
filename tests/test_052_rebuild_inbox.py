#!/usr/bin/env python3
# version: 0.2.0
"""test_052_rebuild_inbox.py — how a refused /inbox set is built again, as docs/release-notes.md says it (052 T4.3).

The steps in the release notes are only written down because they work here. A vault holds what a run from before the
update left: the suggestions document, its set without the new fields, the rendered note, no record of the texts read.
Every script runs through its `main` with the arguments of commands/inbox.md, suggest-handling/SKILL.md and
synthesis-conductor.md; only Kado is a fake. A mutation falsifies:

- the set is not refused, so there is nothing to rebuild: `test_hashi_refuses_the_set_from_before_the_update`;
- a step of the release notes that is not needed: `test_a_step_left_out_builds_nothing`, and for the finished documents
  `test_a_finished_document_without_its_set_is_built_again_too`;
- a set refused although it holds nothing that must be compared: `test_an_old_set_is_refused_only_for_a_field_*`;
- the new set refused as well, a source deleted that is filed nowhere, or kept and not named; the note copies of the old
  set read as new notes: `test_the_steps_build_a_set_hashi_accepts`;
- a report or proposal that `/inbox --pass2` would build again: `test_a_report_or_proposal_is_not_built_again`.

All data is synthetic; every file goes to tmp_path.
"""
from __future__ import annotations

import json
from pathlib import Path

import jsonschema
import pytest
import yaml

import producer_sweep_kit as kit
from producer_sweep_kit import DAILY, DAY, INBOX, MOCS, NIGHTS, NOTES, SCRIPTS, Bench, Vault

from lib import set_check  # noqa: E402
from lib.item_key import to_filename  # noqa: E402

HASHI = json.loads((SCRIPTS.parent / "schemas" / "hashi-instructions.schema.json").read_text(encoding="utf-8"))
SLEEP, IDEA = f"{INBOX}Sleep.md", f"{INBOX}Idea.md"
STAMP = "2026-12-20_0900"
DOC, OLD_JSON, OLD_MD = (f"{INBOX}{STAMP}_{name}" for name in (
    "suggestions.md", "instructions.json", "instructions.md"))
ADDED = ("expected_line", "expected_value", "expected_block_sha256", "expected_body_sha256")
RUN = "2026-12-20-090000-ab12"
COPY = f"{INBOX}{STAMP}_dimming-lamp.md"

reducer, renderer, parser, triage, promoter, audit, captured, moc_parser = map(kit._load, (
    "suggestions-reducer", "suggestions-render", "suggestion-parser", "inbox-triage", "state-promoter",
    "instructions-diff", "mark-captured", "moc-proposal-parser"))
BUCKETS = {"approved_suggestions": "suggestions", "approved_moc_proposals": "moc-proposal",
           "approved_garden_audits": "garden-audit"}


class InboxVault(Vault):
    """The kit's vault as triage asks it: a listing of all levels, and `modified` on every hit."""

    def list_dir(self, folder, depth=1, limit=500):
        if folder.rstrip("/") != INBOX.rstrip("/"):
            return super().list_dir(folder, depth)
        return [{"path": p, "type": "file", "modified": self.modified[p]} for p in sorted(self.files) if p.startswith(INBOX)]

    def list_notes(self, path, **_kw):
        return []

    def search_by_frontmatter(self, query, path_prefix=None, **_kw):
        return [{**hit, "modified": self.modified[hit["path"]]}
                for hit in super().search_by_frontmatter(query, path_prefix)]


class Instance:
    def __init__(self, bench: Bench):
        self.bench, self.root = bench, bench.root()
        self.vault = InboxVault({
            "T/note.md": "---\ntags: [{{tags}}]\n---\n# {{title}}\n\n{{body}}\n", f"{MOCS}Nights.md": NIGHTS,
            SLEEP: "Slept six hours.\n", IDEA: "A lamp that dims.\n", DAILY: "# Day\n\n## Habit\nSleep:: 7\n"})
        for mod in (reducer, kit.render, kit.upload, promoter, triage, captured):
            bench.monkeypatch.setattr(mod, "KadoClient", self.vault)
        config = {"profile": "miyo", "concepts": {"inbox": INBOX, "calendar": {"granularities": {"daily": {
            "path": "Calendar/301 Daily/"}}}}, "daily_log": {"section": "Daily Log"}}
        self.write("config/vault-config.yaml", yaml.safe_dump(config))
        self.write("tomo-tmp/shared-ctx.json", json.dumps({"daily_notes": {"tracker_fields": [
            {"name": "Sleep", "syntax": "inline_field", "section": "Habit"}]}}))

    def write(self, name: str, text: str) -> None:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def read(self, name: str) -> str:
        return (self.root / name).read_text(encoding="utf-8")

    def pass_1(self) -> None:
        """The document as the reducer and the renderer write it, approved by the user."""
        atomic = {"kind": "create_atomic_note", "source_stem": "Idea", "suggested_title": "Dimming lamp",
                  "template": "T/note.md", "location": NOTES, "candidate_mocs": [], "tags_to_add": ["home"],
                  "atomic_note_worthiness": 0.9, "classification": None}
        daily = {"kind": "update_daily", "date": DAY, "daily_note_path": DAILY[:-3], "updates": [
            {"kind": "tracker", "field": "Sleep", "value": 6, "syntax": "inline_field", "confidence": 0.9, "reason": "said so"}]}
        state = []
        for path, action in ((IDEA, atomic), (SLEEP, daily)):
            stem = Path(path).stem
            state.append({"item_key": path, "stem": stem, "path": path, "status": "done", "run_id": RUN})
            self.write(f"tomo-tmp/items/{to_filename(path)}", json.dumps(
                {"stem": stem, "item_key": path, "path": path, "actions": [action]}))
        self.write("tomo-tmp/inbox-state.jsonl", "".join(json.dumps(s) + "\n" for s in state))
        self.bench.main(reducer, "--run-id", RUN, "--profile", "miyo", "--output", "tomo-tmp/suggestions-doc.json")
        self.bench.main(renderer, "--input", "tomo-tmp/suggestions-doc.json", "--output",
                        "tomo-tmp/suggestions-rendered.md", "--json-output", "tomo-tmp/suggestions-wire.json")
        text = self.read("tomo-tmp/suggestions-rendered.md")
        self.vault.write_note(DOC, text)
        self.bench.main(captured, "--state", "tomo-tmp/inbox-state.jsonl", "--run-id", RUN)

    def plan(self, *flags: str) -> dict:
        """What triage decides for one /inbox."""
        assert triage.main(list(flags), client_factory=self.vault) == 0
        return json.loads(self.read("tomo-tmp/routing-plan.json"))

    def inbox(self, *flags: str) -> str:
        """One /inbox: triage, and Pass 2 when triage says so. Returns what triage decided."""
        plan = self.plan(*flags)
        for bucket, doc_type in BUCKETS.items() if plan["action"] == "synthesize" else []:
            for entry in plan[bucket]:
                self.synthesize(entry, doc_type)
        self.bench.capsys.readouterr()
        return plan["action"]

    def synthesize(self, entry: dict, doc_type: str) -> None:
        main, parsed = self.bench.main, "tomo-tmp/parsed-suggestions.json"
        mod, more = {"suggestions": (parser, ["--suggestions-doc", "tomo-tmp/suggestions-doc.json"]),
                     "moc-proposal": (moc_parser, []),
                     "garden-audit": (kit.garden_parser, ["--wire", entry.get("wire_cache_path"), "--stamp-pushback"])}[doc_type]
        self.write(parsed, main(mod, "--file", entry["cache_path"], *more))
        main(kit.render, "--suggestions", parsed, "--output-dir", "tomo-tmp/rendered", "--config",
             "config/vault-config.yaml", "--upstream-type", doc_type, "--upstream-path", entry["path"],
             "--upstream-body", entry["cache_path"], "--run-id", "2026-12-30-090000-cd34",
             "--cost-history", "state/inbox-cost-history.jsonl")
        main(audit, "--suggestions", parsed, "--instructions", "tomo-tmp/rendered/instructions.json",
             "--groups-dir", "tomo-tmp/tag-handler-groups")
        main(kit.upload, "--rendered-dir", "tomo-tmp/rendered", "--inbox", INBOX, "--upload-delay", "0")
        states = ("pending-approval", "approved") if doc_type == "suggestions" else ("pending-accept", "accepted")
        assert promoter.main(["flip", entry["path"], doc_type, *states, "r", entry["modified"]]) == 0

    def from_before_the_update(self) -> None:
        """What an older Tomo left: no value read in the document, no new field in the set, both of an earlier day."""
        self.pass_1()
        text = self.vault.text(DOC)
        for old, new in ((" (currently `7`)", ""), ("- [ ] Approved", "- [x] Approved"), ("- [ ] Accept", "- [x] Accept"),
                         ("- [ ] Delete [[Sleep]]", "- [x] Delete [[Sleep]]")):
            assert text.count(old) == 1, old
            text = text.replace(old, new)
        self.vault.files[DOC] = text
        self.vault.files[DAILY] = "# Day\n\n## Habit\nSleep::\n"      # the user fills it in later
        assert self.inbox() == "synthesize"
        self.age()
        doc = json.loads(self.vault.text(OLD_JSON))
        [tracker] = [a for a in doc["actions"] if a["action"] == "update_tracker"]
        doc["actions"].append({"id": "I09", "action": "delete_source", "source_path": SLEEP, "applied": False,
                               "reason": "Content fully captured in daily note.", "depends_on": [tracker["id"]]})
        for action in doc["actions"]:
            for field in ADDED:
                action.pop(field, None)
        self.vault.files[OLD_JSON] = json.dumps(doc)

    def age(self) -> None:
        """The files of the set just built, as if it was built at ``STAMP``."""
        stamp = next(p for p in self.vault.files if p.endswith("_instructions.json"))[len(INBOX):][:len(STAMP)]
        for path in [p for p in self.vault.files if p.startswith(f"{INBOX}{stamp}")]:
            self.vault.files[path.replace(stamp, STAMP)] = self.vault.text(path).replace(stamp, STAMP)
            del self.vault.files[path]
        self.vault.modified = dict.fromkeys(self.vault.files, 1)

    def sets(self) -> list[str]:
        return [p for p in self.vault.files if p.endswith("_instructions.json")]


@pytest.fixture
def old(tmp_path, monkeypatch, capsys):
    instance = Instance(Bench(tmp_path, monkeypatch, capsys))
    instance.from_before_the_update()
    return instance


def refused(doc: dict) -> list[str]:
    return sorted(e.message for e in jsonschema.Draft202012Validator(HASHI).iter_errors(doc))


def test_hashi_refuses_the_set_from_before_the_update(old):
    assert old.sets() == [OLD_JSON] and {OLD_MD, COPY} <= set(old.vault.files)
    errors = refused(json.loads(old.vault.text(OLD_JSON)))
    assert errors == ["'expected_body_sha256' is a required property"] * 2 + ["'expected_value' is a required property"]
    with pytest.raises(set_check.SetRefused):
        set_check.require_deliverable(json.loads(old.vault.text(OLD_JSON)), "test")


TRACKER = {"action": "update_tracker", "daily_note_path": DAILY, "date": DAY, "field": "Walk", "value": True}
DELETION = {"action": "delete_source", "reason": "x", "depends_on": []}
PROPERTY = {"action": "edit_frontmatter", "path": SLEEP, "property": "up", "operation": "remove"}


@pytest.mark.parametrize("version, action, is_refused", [
    ("5", {**TRACKER, "syntax": "inline_field"}, True), ("5", {**TRACKER, "syntax": "checkbox"}, False),
    ("5", {**DELETION, "source_path": SLEEP}, True), ("5", {**DELETION, "source_path": f"{INBOX}Sleep.m4a"}, False),
    ("4", {**TRACKER, "syntax": "inline_field"}, False), ("4", PROPERTY, True), ("4", {**PROPERTY, "expected": "x"}, False),
], ids=["tracker", "checkbox", "note", "recording", "tracker in v4", "property in v4", "property in v4 with its value"])
def test_an_old_set_is_refused_only_for_a_field_it_must_carry(version, action, is_refused):
    """A checkbox and a file that is no note need none. A property names what it expects in every version."""
    doc = {"schema_version": version, "type": "tomo-instructions", "generated": "2026-12-20T09:00:00Z", "profile": "miyo",
           "actions": [{"id": "I01", **action}]}
    assert bool(refused(doc)) == is_refused


def test_the_steps_build_a_set_hashi_accepts(old):
    del old.vault.files[OLD_JSON], old.vault.files[OLD_MD]
    assert old.inbox("--pass2") == "synthesize"
    [path] = old.sets()
    doc, readable = json.loads(old.vault.text(path)), old.vault.text(path[:-5] + ".md")
    assert refused(doc) == []
    assert [(a["action"], a.get("source_path")) for a in doc["actions"]] == [
        ("move_note", None), ("update_tracker", None), ("delete_source", IDEA)], "only the note that is filed whole goes"
    assert doc["actions"][1]["expected_value"] == ""
    assert "- ⚠️ **Not deleted:** [[Sleep]] — Tomo has no record of the text it analysed" in readable
    assert "**Not deleted:** [[Idea]]" not in readable
    assert COPY in old.vault.files, "the old copy is left over, and the release notes say so"
    assert old.inbox() == "idle", "neither the old copy nor a note that stays is read as new"


def test_a_value_the_document_did_not_show_is_left_out_and_named(old):
    del old.vault.files[OLD_JSON], old.vault.files[OLD_MD]
    old.vault.files[DAILY] = "# Day\n\n## Habit\nSleep:: 7\n"
    assert old.inbox("--pass2") == "synthesize"
    [path] = old.sets()
    assert "update_tracker" not in old.vault.text(path).split('"tomo"')[0]
    assert "- ⚠️ **Not changed:** `Sleep` in [[2026-12-27]] (from [[Sleep]]) — " in old.vault.text(path[:-5] + ".md")


@pytest.mark.parametrize("deleted, flags", [
    ((), ["--pass2"]), ((OLD_JSON,), ["--pass2"]), ((OLD_JSON, OLD_MD), [])],
    ids=["the set stays", "its readable file stays", "without --pass2"])
def test_a_step_left_out_builds_nothing(old, deleted, flags):
    for path in deleted:
        del old.vault.files[path]
    before = dict(old.vault.files)
    assert old.inbox(*flags) == "idle"
    assert old.vault.files == before


def test_a_finished_document_without_its_set_is_built_again_too(old):
    """So the user deletes it before `--pass2`."""
    finished = f"{INBOX}2026-12-10_0800_suggestions.md"
    del old.vault.files[OLD_JSON], old.vault.files[OLD_MD]
    old.vault.files[finished], old.vault.modified[finished] = old.vault.text(DOC), 1
    plan = old.plan("--pass2")
    assert (plan["action"], [d["path"] for d in plan["approved_suggestions"]]) == ("synthesize", [finished, DOC])
    del old.vault.files[finished]
    assert [d["path"] for d in old.plan("--pass2")["approved_suggestions"]] == [DOC]


@pytest.mark.parametrize("doc_type", ["garden-audit", "moc-proposal"])
def test_a_report_or_proposal_is_not_built_again(old, doc_type):
    """Once its set was built it is `accepted`, and triage reads no document in that state again."""
    path = f"{INBOX}{STAMP}_{doc_type}.md"
    old.vault.files = {path: f"---\ntomo:\n  doc_type: {doc_type}\n  state: accepted\n---\n\n- [x] Approved\n- [x] Accept\n"}
    old.vault.modified = {path: 1}
    for flags in ([], ["--pass2"], ["--force"]):
        assert old.inbox(*flags) == "idle"
        plan = json.loads(old.read("tomo-tmp/routing-plan.json"))
        assert plan["approved_garden_audits"] == plan["approved_moc_proposals"] == []
