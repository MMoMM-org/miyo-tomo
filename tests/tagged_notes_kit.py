#!/usr/bin/env python3
# version: 0.4.0
"""tagged_notes_kit.py — whole `/inbox` runs over notes that tag handlers take, one after the other (spec 052 T5.5).

`Inbox` holds a vault in memory and runs every script through its `main`, with the arguments of the skills. A test puts several
runs behind one another and decides their documents in any order. Played are only Kado, the analyst (one note per inbox note
without a tag) and the model that composes a group (`composed`). `Built` is one set with what the user reads about it.

Not named `test_*`: pytest does not collect it. All data is invented; every file goes to tmp_path.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import yaml

import producer_sweep_kit as kit
from producer_sweep_kit import INBOX, NOTES, Bench
from test_052_rebuild_inbox import InboxVault, audit, captured, parser, promoter, reducer, renderer, triage

from lib.item_key import to_filename  # noqa: E402
from lib.pass1_baselines import record_for_plan  # noqa: E402

stubs = kit._load("tag-handler-group")
ONE, TWO = "2026-12-28T10-00-00Z-aaaaaa", "2026-12-29T10-00-00Z-bbbbbb"
LOG, ROWS = "Efforts/Log.md", "Efforts/Rows.md"
A, B, C, WALK, SWIM = (f"{INBOX}{name}.md" for name in ("Lamp", "Stove", "Radio", "Walk", "Swim"))
TABLE = "| Day | What |\n| --- | --- |"
FIRST = {A: "log/Tomo", B: "rows/Tomo", WALK: ""}


def handler(name: str, target: str, **more) -> dict:
    return {"id": name, "enabled": True, "match": {"tag_prefix": f"MiYo/{name}/", "capture_segments": ["repo"], "read_fields": []},
            "action": "insert_under_marker", "target": {"by": "repo", "map": {"Tomo": target}}, "marker": "## Captures",
            "placement": "inside", "compose": "One update.", **more}


HANDLERS = {"log": handler("log", LOG), "rows": handler("rows", ROWS, output_format={
    "structure": "table_row", "order": "newest_first", "granularity": "per_item", "cells": [{"field": "day"}, {"synthesize": "x"}]})}


class Inbox:
    def __init__(self, bench: Bench):
        self.bench, self.root, self.stderr, self.built = bench, bench.root(), "", 0
        self.vault = InboxVault({"T/note.md": "# {{title}}\n\n{{body}}\n", LOG: "# Log\n\n## Captures\n\n- old\n",
                                 ROWS: f"# Rows\n\n## Captures\n\n{TABLE}\n| 1 | old |\n"})
        for mod in (reducer, kit.render, kit.upload, promoter, triage, captured):
            bench.monkeypatch.setattr(mod, "KadoClient", self.vault)
        self.write("config/vault-config.yaml", yaml.safe_dump({"profile": "miyo", "concepts": {"inbox": INBOX}}))
        for name, config in HANDLERS.items():
            self.write(f"config/tag-handlers/{name}.json", json.dumps(config))

    def write(self, name: str, text: str) -> None:
        (self.root / name).parent.mkdir(parents=True, exist_ok=True)
        (self.root / name).write_text(text, encoding="utf-8")

    def read(self, name: str) -> str:
        return (self.root / name).read_text(encoding="utf-8")

    def call(self, mod, *argv, code: int = 0) -> str:
        self.bench.monkeypatch.setattr("sys.argv", [mod.__name__, *map(str, argv)])
        try:
            got = mod.main()
        except SystemExit as ended:
            got = ended.code
        out, err = self.bench.capsys.readouterr()
        self.stderr += err
        assert (got or 0) == code, (mod.__name__, got, out, err)
        return out

    def plan(self) -> dict:
        assert triage.main([], client_factory=self.vault) == 0
        self.stderr += self.bench.capsys.readouterr().err
        return json.loads(self.read("tomo-tmp/routing-plan.json"))

    # ── Pass 1 ───────────────────────────────────────────────────────────────

    heading, above = "###", ""               # what the model puts above the lines of a text

    def composed(self, stub: dict, run_id: str) -> dict:
        """What the model writes for one group: other words in every run, and for a table the head it has at that time."""
        said = [f"{Path(path).stem} as told by {run_id[-6:]}" for path in stub["source_paths"]]
        group = {"schema_version": "1", **{key: stub[key] for key in (
            "handler", "target_path", "marker", "source_paths", "placement", "output_format") if stub.get(key)}}
        if not stub.get("output_format"):
            return {**group, "composed_block": f"{self.heading} {run_id[:10]}\n\n{self.above}" + "\n".join(f"- {line}" for line in said)}
        head = "\n".join(line for line in self.vault.text(ROWS).split("\n") if line.startswith("|")).split("\n")[:2]
        return {**group, "composed_block": "\n".join(f"| {run_id[8:10]} | {line} |" for line in said),
                "resolved_anchor": {"type": "block", "value": "\n".join(head), "placement": "after"}}

    def suggest(self, run_id: str, captures: dict[str, str], *, stops: bool = False) -> str:
        """One Pass 1 after ``captures`` (path: what its tag asks for) arrived. ``stops``: it ends before the document is made."""
        self.bench.monkeypatch.chdir(self.root)
        for path, asks in captures.items():
            self.vault.files[path] = (f"---\ntags: [MiYo/{asks}]\n---\n" if asks else "") + f"private-{Path(path).stem}\n"
            self.vault._bump(path)
        plan = self.plan()
        assert plan["action"] == "suggest"
        record_for_plan(run_id, self.root / "tomo-tmp/routing-plan.json", make_client=self.vault)
        state = []
        for path in (one["path"] for one in plan["fresh_sources"]):
            stem = Path(path).stem
            state.append({"item_key": path, "stem": stem, "path": path, "status": "done", "run_id": run_id})
            self.write(f"tomo-tmp/items/{to_filename(path)}", json.dumps({"stem": stem, "path": path, "actions": [{
                "kind": "create_atomic_note", "suggested_title": f"{stem} home", "template": "T/note.md", "location": NOTES,
                "candidate_mocs": [], "tags_to_add": [], "atomic_note_worthiness": 0.9, "classification": None}]}))
        self.write("tomo-tmp/inbox-state.jsonl", "".join(f"{json.dumps(line)}\n" for line in state))
        if plan.get("handled"):
            self.call(stubs)
            for n, stub in enumerate(json.loads(self.read("tomo-tmp/tag-handler-group-stubs.json"))):
                self.write(f"tomo-tmp/tag-handler-groups/{n}.json", json.dumps(self.composed(stub, run_id)))
        doc = f"{INBOX}{run_id[:10]}_{run_id[11:13]}00_suggestions.md"
        if stops:
            return doc
        self.call(reducer, "--run-id", run_id, "--profile", "miyo", "--output", "tomo-tmp/suggestions-doc.json")
        self.call(renderer, "--input", "tomo-tmp/suggestions-doc.json", "--output", "tomo-tmp/suggestions-rendered.md",
                  "--json-output", "tomo-tmp/suggestions-wire.json")
        self.vault.write_note(doc, self.read("tomo-tmp/suggestions-rendered.md"))
        self.vault.write_file(f"{doc[:-3]}.json", self.read("tomo-tmp/suggestions-wire.json").encode("utf-8"))
        self.call(captured, "--state", "tomo-tmp/inbox-state.jsonl", "--run-id", run_id)
        return doc

    # ── The user ─────────────────────────────────────────────────────────────

    def edit(self, path: str, old: str, new: str) -> None:
        text = self.vault.text(path)
        assert old in text, old
        self.vault.files[path] = text.replace(old, new, 1)
        self.vault._bump(path)

    def approve(self, doc: str, *, hashi: bool = False, keep: bool = False) -> None:
        """In the document, or in Hashi's editor: that saves the decisions in the JSON file and leaves of the text the tick."""
        if hashi:
            wire = json.loads(self.vault.text(f"{doc[:-3]}.json"))
            assert wire["suggestions"], "Hashi saves only what was changed"
            for one in wire["suggestions"]:
                one["tags"] = ["mine"]
            for group in wire["tag_handler_groups"]:
                group["keep_source"] = keep
            self.vault.files[f"{doc[:-3]}.json"] = json.dumps(wire).encode("utf-8")
            text = self.vault.text(doc)
            self.vault.files[doc] = text[:text.index("\n---\n", 4)] + "\n---\n\n- [ ] Approved\n"
        elif keep:
            self.edit(doc, "- [ ] Keep source files", "- [x] Keep source files")
        self.edit(doc, "- [ ] Approved", "- [x] Approved")

    # ── Pass 2 ───────────────────────────────────────────────────────────────

    def parse(self) -> dict:
        """The one approved document of the plan, up to the parsed file. Returns its entry in the plan."""
        plan = self.plan()
        assert plan["action"] == "synthesize", plan["action"]
        [entry] = plan["approved_suggestions"]
        wire = ["--suggestions-json", entry["wire_cache_path"]] if entry.get("wire_cache_path") else []
        self.write("tomo-tmp/parsed-suggestions.json", self.call(
            parser, "--file", entry["cache_path"], "--suggestions-doc", "tomo-tmp/suggestions-doc.json", *wire))
        return entry

    def render(self, entry: dict, *, code: int = 0) -> None:
        self.call(kit.render, "--suggestions", "tomo-tmp/parsed-suggestions.json", "--output-dir", "tomo-tmp/rendered", "--config",
                  "config/vault-config.yaml", "--upstream-type", "suggestions", "--upstream-path", entry["path"], "--upstream-body",
                  entry["cache_path"], "--run-id", f"second pass of {entry['path']}", code=code)

    def upload(self, *, code: int = 0) -> None:
        self.call(kit.upload, "--rendered-dir", "tomo-tmp/rendered", "--inbox", INBOX, "--upload-delay", "0", code=code)

    def synthesize(self) -> Built:
        entry = self.parse()
        self.render(entry)
        built = Built(self)
        built.said = self.check()
        self.upload()
        assert promoter.main(["flip", entry["path"], "suggestions", "pending-approval", "approved", "r", entry["modified"]]) == 0
        self.built += 1                      # Hashi has applied it, and two sets of one minute would want the same name
        for path in [p for p in self.vault.files if p.endswith(("_instructions.json", "_instructions.md"))]:
            self.vault.files[f"Done/{self.built}/{path}"] = self.vault.files.pop(path)
        return built

    def check(self, *, code: int = 0) -> str:
        return self.call(audit, "--suggestions", "tomo-tmp/parsed-suggestions.json", "--instructions",
                         "tomo-tmp/rendered/instructions.json", "--groups-dir", "tomo-tmp/tag-handler-groups", code=code)


class Built:
    """One set, with what the user reads about it."""

    def __init__(self, run: Inbox):
        self.parsed = json.loads(run.read("tomo-tmp/parsed-suggestions.json"))
        self.doc = json.loads(run.read("tomo-tmp/rendered/instructions.json"))
        self.md = run.read("tomo-tmp/rendered/instructions.md")
        relay = run.root / "tomo-tmp" / "withheld-deletes.md"
        self.relay = relay.read_text(encoding="utf-8").split("\n")[:-1] if relay.exists() else []

    @property
    def inserted(self) -> dict[str, str]:
        return {a["target_path"]: a["content"] for a in self.doc["actions"] if a["action"] == "insert_under_marker"}

    @property
    def deleted(self) -> list[str]:
        return [a["source_path"] for a in self.doc["actions"] if a["action"] == "delete_source"]

    @property
    def actions(self) -> str:
        """Without the minute in the names of the files, which is all two builds of one set may differ in."""
        return re.sub(r"\d{4}-\d\d-\d\d_\d{4}_", "T_", json.dumps(self.doc["actions"]))
