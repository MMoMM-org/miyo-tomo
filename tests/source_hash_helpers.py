#!/usr/bin/env python3
# version: 0.1.0
"""source_hash_helpers.py — the source hashes Pass 2 puts on its deletions, for tests that build the actions themselves.

instruction-render.py passes every action list through `certain_deletions.withhold_uncertain_deletes`, which writes
`expected_body_sha256`. A test that calls `build_actions` and checks the result against the schema has to pass it
through the same function. All data is synthetic.
"""
from __future__ import annotations

import json
from pathlib import Path

from lib.certain_deletions import SourceStates, withhold_uncertain_deletes
from lib.guard_text import body_sha256

RUN = "2026-12-27-120000-ab12"


def with_source_hashes(actions: list[dict], tmp_path: Path, body: str = "Slept well.\n") -> list[dict]:
    """The actions as Pass 2 writes them, after a Pass 1 that read `body` in every note to be deleted."""
    entry = {RUN: {"body_sha256": body_sha256(body), "read_at": "2026-12-27T12:00:03Z"}}
    notes = {a["source_path"] for a in actions if a["action"] == "delete_source" and a["source_path"].endswith(".md")}
    registry = tmp_path / "source-baselines.json"
    registry.write_text(json.dumps({"version": 1, "sources": dict.fromkeys(notes, entry)}), encoding="utf-8")
    kept, withheld = withhold_uncertain_deletes(actions, SourceStates([RUN], registry))
    assert withheld == [], "a source of this test has no usable record"
    return kept
