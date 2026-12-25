#!/usr/bin/env python3
# version: 0.2.0
"""test_amend_e2e.py — /amend end to end on the fake vault, driven the way the skill drives it
(spec 051 T5.1; PRD F4-AC1, F4-AC2, F4-AC3, F4-AC4).

Every `new`, `stage` and `deliver` runs amend-instructions.py as its own process, with the
argv the note-amend skill passes, from an instance root in tmp_path. A subprocess cannot see an
in-process monkeypatch, so each test writes SHIM into tmp_path: it rebuilds
tests/note_fake_vault.NoteFakeVault from a state file, puts it in place of
lib.kado_client.KadoClient, runs the script through runpy and writes the vault state back.

Covers, for an insert inside, an insert before and a replace:
- the delivered set validates against both wire schemas, passes instructions-dryrun.py, has
  one action, and the readable file carries `tomo.sources: []` with the target in no sources
- a resume after a Kado failure at the json write or the md write writes each file once, and
  the files equal the frozen payloads.json and a clean run with NORMALISED fields swapped in
  (F4-AC4); a draft.md rewritten after the freeze is ignored: payloads.json is delivered
- the replace fingerprint equals a SHA-256 computed here on the section text the fake served
  (LF and CRLF), independently of lib.hashi_anchor
"""
from __future__ import annotations

import base64
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import jsonschema
import pytest
import yaml

TESTS_DIR = Path(__file__).resolve().parent
REPO = TESTS_DIR.parent
SCRIPTS_DIR = REPO / "tomo" / "scripts"
SCHEMAS_DIR = REPO / "tomo" / "schemas"
SCRIPT_PATH = SCRIPTS_DIR / "amend-instructions.py"
DRYRUN_PATH = SCRIPTS_DIR / "instructions-dryrun.py"
SCHEMAS = ("instructions.schema.json", "hashi-instructions.schema.json")

TARGET = "Atlas/Books/Ikigai.md"
ANCHOR = "Hintergrund: Ikigai"
INBOX = "100 Inbox/"
CONFIG = 'profile: "miyo"\nconcepts:\n  inbox: "100 Inbox/"\n'
NOTE = """---
title: Ikigai
# not a heading
---
# Ikigai

Intro text.

## Zusammenfassung
Summary body.

## Hintergrund: Ikigai
Background body.

### Diagramm
Diagram body.

## Kritik
Critique body.

## Quellen
Sources body.
"""
# The lines between "## Hintergrund: Ikigai" and "## Kritik", joined by "\n" (ADR-2).
SECTION_LINES = ["Background body.", "", "### Diagramm", "Diagram body.", ""]
DRAFT = "Origin of the diagram, first told in 2010.\n"

FLOWS = {
    "insert-inside": ["--kind", "insert", "--placement", "inside"],
    "insert-before": ["--kind", "insert", "--placement", "before"],
    "replace": ["--kind", "replace"],
}
EXPECTED_ACTION = {
    "insert-inside": ("insert_under_marker", "inside"),
    "insert-before": ("insert_under_marker", "before"),
    "replace": ("replace_section", None),
}
# meta.json fields that differ between two runs of the same flow; nothing else may.
NORMALISED = ("stem", "run_id", "generated")
FAULTS = {
    "json-write": ("write_file", "_instructions.json", "instructions_json"),
    "md-write": ("write_note", "_instructions.md", "instructions_md"),
}

SHIM = '''
import base64, json, runpy, sys
state_path, script, tests_dir, scripts_dir = sys.argv[1:5]
sys.path[:0] = [scripts_dir, tests_dir]
from lib import kado_client
import note_fake_vault

with open(state_path, encoding="utf-8") as fh:
    state = json.load(fh)
fake = note_fake_vault.NoteFakeVault()
fake.files = {p: (base64.b64decode(v["b"]) if "b" in v else v["t"]) for p, v in state["files"].items()}
fake.modified = dict(state["modified"])
for key, name in state["fail"].items():
    method, path = key.split("|", 1)
    fake.fail[(method, path)] = getattr(kado_client, name)("injected")
kado_client.KadoClient = fake
sys.argv = [script, *sys.argv[5:]]
try:
    runpy.run_path(script, run_name="__main__")
finally:
    state["files"] = {p: ({"b": base64.b64encode(v).decode("ascii")} if isinstance(v, bytes)
                          else {"t": v}) for p, v in fake.files.items()}
    state["modified"] = fake.modified
    state["writes"] = state["writes"] + fake.writes
    state["events"] = state["events"] + [list(e) for e in fake.events]
    with open(state_path, "w", encoding="utf-8") as fh:
        json.dump(state, fh)
'''


class Instance:
    """An instance root in tmp_path with a fake vault that every script process talks to."""

    def __init__(self, root: Path, note: str = NOTE):
        self.root = root
        (root / "config").mkdir(parents=True)
        (root / "config" / "vault-config.yaml").write_text(CONFIG, encoding="utf-8")
        self.shim = root / "kado_shim.py"
        self.shim.write_text(SHIM, encoding="utf-8")
        self.state_path = root / "kado_state.json"
        self.save({"files": {TARGET: {"t": note}}, "modified": {TARGET: 1}, "fail": {},
                   "writes": [], "events": []})

    def state(self) -> dict:
        return json.loads(self.state_path.read_text(encoding="utf-8"))

    def save(self, state: dict) -> None:
        self.state_path.write_text(json.dumps(state), encoding="utf-8")

    def raw(self, path: str) -> bytes:
        entry = self.state()["files"][path]
        return base64.b64decode(entry["b"]) if "b" in entry else entry["t"].encode("utf-8")

    def run(self, *argv: str) -> tuple[int, dict | None, str]:
        """`python3 scripts/amend-instructions.py <argv>` as the skill runs it, from the instance root."""
        proc = subprocess.run(
            [sys.executable, str(self.shim), str(self.state_path), str(SCRIPT_PATH),
             str(TESTS_DIR), str(SCRIPTS_DIR), *argv],
            cwd=self.root, capture_output=True, text=True, check=False, timeout=60)
        out = json.loads(proc.stdout) if proc.stdout.strip() else None
        return proc.returncode, out, proc.stderr

    def stage_dir(self, stem: str) -> Path:
        return self.root / "tomo-tmp" / "amend" / stem

    def meta(self, stem: str) -> dict:
        return json.loads((self.stage_dir(stem) / "meta.json").read_text(encoding="utf-8"))

    def stages(self) -> list[str]:
        root = self.root / "tomo-tmp" / "amend"
        return sorted(p.name for p in root.iterdir() if p.is_dir()) if root.is_dir() else []

    def drafted(self, flow: str) -> tuple[str, dict]:
        """`new` then the skill's draft.md then `stage`; returns the stem and meta.json."""
        rc, out, err = self.run("new", "--target", TARGET, "--anchor", ANCHOR, *FLOWS[flow])
        assert rc == 0 and out["status"] == "ok", (out, err)
        assert out["level"] == 2 and (self.root / out["section_file"]).is_file()
        stem = out["stem"]
        (self.stage_dir(stem) / "draft.md").write_text(DRAFT, encoding="utf-8")
        rc, staged, err = self.run("stage", "--stem", stem)
        assert rc == 0 and staged["status"] == "ok", (staged, err)
        assert (self.root / "tomo-tmp" / "amend" / "view.md").is_file()
        return stem, self.meta(stem)


def _paths(stem: str) -> tuple[str, str]:
    return f"{INBOX}{stem}_instructions.json", f"{INBOX}{stem}_instructions.md"


def _frontmatter(text: str) -> dict:
    lines = text.splitlines()
    assert lines[0] == "---"
    return yaml.safe_load("\n".join(lines[1:lines.index("---", 1)]))


def _sources_values(node) -> list:
    """Every value stored under a `sources` key anywhere in ``node``."""
    if isinstance(node, dict):
        found = [v for k, v in node.items() if k == "sources"]
        return found + [x for v in node.values() for x in _sources_values(v)]
    if isinstance(node, list):
        return [x for v in node for x in _sources_values(v)]
    return []


def _delivered(inst: Instance, flow: str) -> tuple[str, dict]:
    stem, meta = inst.drafted(flow)
    rc, out, err = inst.run("deliver", "--stem", stem)
    json_path, md_path = _paths(stem)
    assert rc == 0 and out == {"status": "delivered", "instructions_json": json_path,
                               "instructions_md": md_path, "target": TARGET,
                               "anchor": ANCHOR}, (out, err)
    return stem, meta


def _normalised(text: str, meta: dict, into: dict) -> str:
    for field in NORMALISED:
        text = text.replace(meta[field], into[field])
    return text


# ── one valid set per flow (F4-AC1, F4-AC2, F4-AC3) ──────────────────────


@pytest.mark.parametrize("flow", sorted(FLOWS))
def test_flow_delivers_one_valid_action_set(tmp_path, flow):
    inst = Instance(tmp_path)
    stem, _ = _delivered(inst, flow)
    json_path, md_path = _paths(stem)
    state = inst.state()
    assert state["writes"] == [json_path, md_path]
    assert sorted(state["files"]) == sorted([TARGET, json_path, md_path])
    assert inst.raw(TARGET) == NOTE.encode("utf-8")
    assert inst.stages() == []

    doc = json.loads(inst.raw(json_path))
    for schema in SCHEMAS:
        validator = jsonschema.Draft202012Validator(
            json.loads((SCHEMAS_DIR / schema).read_text(encoding="utf-8")))
        assert [e.message for e in validator.iter_errors(doc)] == [], schema
    wire = tmp_path / "delivered.json"
    wire.write_bytes(inst.raw(json_path))
    dry = subprocess.run([sys.executable, str(DRYRUN_PATH), str(wire)],
                         capture_output=True, text=True, check=False, timeout=60)
    assert dry.returncode == 0, dry.stdout + dry.stderr

    assert len(doc["actions"]) == 1
    action = doc["actions"][0]
    kind, placement = EXPECTED_ACTION[flow]
    assert (action["action"], action.get("placement")) == (kind, placement)
    assert action["target_path"] == TARGET
    assert action["anchor"] == {"type": "heading", "value": ANCHOR}

    front = _frontmatter(inst.raw(md_path).decode("utf-8"))
    assert front["tomo"]["sources"] == []
    assert _sources_values(front)
    assert all(TARGET not in json.dumps(v) for v in _sources_values(front) + _sources_values(doc))


# ── resume after an injected failure (F4-AC4 path, byte-identical) ───────


@pytest.mark.parametrize("fault", sorted(FAULTS))
@pytest.mark.parametrize("flow", sorted(FLOWS))
def test_resume_after_injected_failure_gives_byte_identical_files(tmp_path, flow, fault):
    reference = Instance(tmp_path / "clean")
    ref_stem, ref_meta = _delivered(reference, flow)

    inst = Instance(tmp_path / "resumed")
    stem, meta = inst.drafted(flow)
    json_path, md_path = _paths(stem)
    method, suffix, step = FAULTS[fault]
    state = inst.state()
    state["fail"] = {f"{method}|{INBOX}{stem}{suffix}": "KadoConnectionError"}
    inst.save(state)

    rc, out, _ = inst.run("deliver", "--stem", stem)
    assert rc == 1 and out == {"status": "failed", "step": step, "stem": stem}
    payloads = json.loads((inst.stage_dir(stem) / "payloads.json").read_text(encoding="utf-8"))

    state = inst.state()
    state["fail"] = {}
    inst.save(state)
    rc, out, _ = inst.run("deliver", "--stem", stem)
    assert rc == 0 and out["status"] == "delivered", out

    writes = inst.state()["writes"]
    assert sorted(writes) == sorted([json_path, md_path]) and len(writes) == 2
    assert inst.raw(json_path) == payloads["instructions_json"].encode("utf-8")
    assert inst.raw(md_path) == payloads["instructions_md"].encode("utf-8")
    ref_json, ref_md = _paths(ref_stem)
    for mine, theirs in ((json_path, ref_json), (md_path, ref_md)):
        expected = _normalised(reference.raw(theirs).decode("utf-8"), ref_meta, meta)
        assert inst.raw(mine) == expected.encode("utf-8"), mine
    assert inst.stages() == []


# ── replace fingerprint on the served text (ADR-2) ───────────────────────


@pytest.mark.parametrize("eol", ["\n", "\r\n"], ids=["lf", "crlf"])
def test_replace_fingerprint_equals_the_vector_of_the_served_text(tmp_path, eol):
    served = NOTE.replace("\n", eol)
    assert served.count(eol.join(SECTION_LINES[:-1]) + eol + eol + "## Kritik") == 1
    vector = hashlib.sha256("\n".join(SECTION_LINES).encode("utf-8")).hexdigest()

    inst = Instance(tmp_path, note=served)
    stem, meta = inst.drafted("replace")
    rc, out, _ = inst.run("deliver", "--stem", stem)
    assert rc == 0 and out["status"] == "delivered", out
    doc = json.loads(inst.raw(_paths(stem)[0]))
    assert doc["actions"][0]["expected_section_sha256"] == vector
    assert meta["section_sha256"] == vector
    assert inst.raw(TARGET) == served.encode("utf-8")


def test_frozen_resume_delivers_payloads_json_not_a_rewritten_draft(tmp_path):
    inst = Instance(tmp_path)
    stem, _ = inst.drafted("insert-inside")
    json_path, md_path = _paths(stem)
    state = inst.state()
    state["fail"] = {f"write_note|{md_path}": "KadoConnectionError"}
    inst.save(state)
    rc, out, _ = inst.run("deliver", "--stem", stem)
    assert rc == 1 and out == {"status": "failed", "step": "instructions_md", "stem": stem}
    payloads = json.loads((inst.stage_dir(stem) / "payloads.json").read_text(encoding="utf-8"))

    rewritten = "A different paragraph, written after the freeze.\n"
    (inst.stage_dir(stem) / "draft.md").write_text(rewritten, encoding="utf-8")
    state = inst.state()
    state["fail"] = {}
    inst.save(state)
    rc, out, err = inst.run("deliver", "--stem", stem)
    assert rc == 0 and out["status"] == "delivered", (out, err)

    assert inst.state()["writes"] == [json_path, md_path]
    assert inst.raw(json_path) == payloads["instructions_json"].encode("utf-8")
    assert inst.raw(md_path) == payloads["instructions_md"].encode("utf-8")
    assert rewritten.strip() not in inst.raw(md_path).decode("utf-8")
    assert DRAFT.strip() in inst.raw(md_path).decode("utf-8")
