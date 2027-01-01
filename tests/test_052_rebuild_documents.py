#!/usr/bin/env python3
# version: 0.2.0
"""test_052_rebuild_documents.py — the refused set of a /moc-propose proposal and of a /garden-audit report, as
docs/release-notes.md says it (052 T4.3).

The set is built, loses what an older Tomo did not send, is deleted with its document, and the same finding is
delivered in a new document. What the commands find in the vault is given here: a model writes the proposal, and the
report is rendered from the findings of the handoff example by garden-audit-render.py. Everything from the document on
runs through the scripts, with the harness of test_052_rebuild_inbox.py. A mutation falsifies:

- a set that is not refused: `test_the_old_set_is_refused`;
- a rendered MOC that is not left over, or is read as a new note, or a new set that is refused: `test_the_steps_*`;
- a proposal that shows other words than it was made with: `test_a_proposal_shows_the_words_*`.

All data is synthetic; every file goes to tmp_path.
"""
from __future__ import annotations

import json
import re
from types import SimpleNamespace

import pytest

import producer_sweep_kit as kit
from producer_sweep_kit import INBOX, MEMBERS, Bench
from test_052_rebuild_inbox import ADDED, OLD_JSON, OLD_MD, STAMP, Instance, reducer, refused
from lib.moc_discovery_args import build_parser, route_input

NEW = "2026-12-30_1100"
PROPOSAL = """---
type: tomo-proposal
tomo:
  doc_type: moc-proposal
  state: pending-accept
---

# MOC Proposal

### MOC01 — Rest (MOC)

- [x] Accept

**Title:** `Rest (MOC)`
**Location:** `Atlas/200 Maps/`
**Template:** [[T/note.md]]

#### Parent

- [x] up:: [[Nights]] (confidence 0.72)

#### Children (1)

- [x] [[Walk]] (existing up:: [[Old]] → becomes `related::`)
"""


def proposal(instance, stamp: str) -> list[str]:
    path = f"{INBOX}{stamp}_moc-proposal.md"
    instance.vault.files[path] = PROPOSAL
    return [path]


def report(instance, stamp: str) -> list[str]:
    doc = kit.example._representative_doc()
    instance.write("tomo-tmp/garden-audit-doc.json", json.dumps(doc))
    instance.bench.main(kit.garden_render)
    path, wire = (f"{INBOX}{stamp}_garden-audit.{end}" for end in ("md", "json"))
    instance.vault.files[path] = kit.example._make_decisions(instance.read("tomo-tmp/garden-audit-report.md"))
    instance.vault.files[wire] = instance.read("tomo-tmp/garden-audit-wire.json")
    return [path, wire]


# Per command: writes the document, the files of the old set beside the pair, how many lines the set changes.
CASES = {"/moc-propose": (proposal, [f"{INBOX}{STAMP}_rest-moc.md"], 2), "/garden-audit": (report, [], 2)}


@pytest.fixture(params=CASES)
def case(request, tmp_path, monkeypatch, capsys):
    """The instance with the old set, the files of its document, and the case."""
    write, copies, lines = CASES[request.param]
    instance = Instance(Bench(tmp_path, monkeypatch, capsys))
    instance.vault.files = {"T/note.md": instance.vault.files["T/note.md"], **MEMBERS, **kit.example._ExampleNotes._TEXTS,
                            "000 Home MOC.md": kit.NIGHTS}
    documents = write(instance, STAMP)
    instance.vault.modified = dict.fromkeys(instance.vault.files, 1)
    assert instance.inbox() == "synthesize"
    instance.age()
    doc = json.loads(instance.vault.text(OLD_JSON))
    for action in doc["actions"]:
        for field in ADDED:
            action.pop(field, None)
    instance.vault.files[OLD_JSON] = json.dumps(doc)
    return instance, documents, write, copies, lines


def test_the_old_set_is_refused(case):
    instance, _, _, _, lines = case
    assert refused(json.loads(instance.vault.text(OLD_JSON))) == ["'expected_line' is a required property"] * lines


def test_the_steps_build_a_set_hashi_accepts(case):
    instance, documents, write, copies, lines = case
    vault = instance.vault
    left = [p for p in vault.files if p.startswith(INBOX) and p not in (*documents, OLD_JSON, OLD_MD)]
    assert left == copies, "the new MOC of the old set, and nothing else, is left over"
    for path in (*documents, OLD_JSON, OLD_MD):
        del vault.files[path]
    assert instance.inbox() == "idle", "the copy is not read as a new note"
    for path in copies:
        del vault.files[path]
    for path in write(instance, NEW):
        vault.modified[path] = 1
    assert instance.inbox() == "synthesize"
    [path] = instance.sets()
    doc = json.loads(vault.text(path))
    assert refused(doc) == [] and sum("expected_line" in a for a in doc["actions"]) == lines
    assert instance.inbox() == "idle"


@pytest.mark.parametrize("call, words", [
    (["--around", "Health MOC"], "around:Health MOC"), (["sleep and rest"], "sleep and rest"), ([], "")],
    ids=["with a prefix", "free text", "without words"])
def test_a_proposal_shows_the_words_it_was_made_with(call, words):
    """The user notes them before deleting it. `scan` stands for no words, and `free-text:` is not one of them."""
    mode, argument = route_input(build_parser().parse_args(call))
    report = {"mode": mode, "trigger_arg": argument, "topic_clusters": [{"title": "Rest (MOC)"}]}
    _, text = reducer.render_moc_proposal_doc(report, SimpleNamespace(max_results=5))
    [shown] = re.findall(r"^\*\*Trigger:\*\* (.*)$", text, re.M)
    assert ("" if shown == "scan" else shown.removeprefix("free-text:")) == words
