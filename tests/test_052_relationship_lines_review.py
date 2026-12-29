#!/usr/bin/env python3
# version: 0.1.0
"""test_052_relationship_lines_review.py — what the review of the relationship producers found (052 T3.2).

PRD F1-AC1, F1-AC4, F1-AC5, F5-AC3; SDD "Coverage check", ADR-4, ADR-7. The sets come from the real
`instruction-render.py` (only Kado is a fake), and the real `instructions-diff.py` and `instructions-dryrun.py`
check them.

All data is synthetic; every file goes to tmp_path.
"""
from __future__ import annotations

import json
import subprocess
import sys

import pytest

from test_052_certain_deletions_pass2 import SCRIPTS_DIR, pass2  # noqa: F401
from test_052_relationship_producers import (  # noqa: F401
    CONNECT, FILE, REMOVE, REPLACE, REPOINT, REST_TAKEN, UNLINK, WALK, causes, changes, configured, entry, extension,
    line, new_moc, run,
)
from test_052_withdrawal_and_coverage import audit, producer, vault  # noqa: F401

from lib import action_dependencies, left_out  # noqa: E402
from lib import relationship_lines as rl  # noqa: E402
from lib.relationship_producers import relationships_of  # noqa: E402

RUNS = new_moc("Runs", beside=True, id_="S08")
SPELLINGS = ["[[Rest|r]]", "[[Maps/Rest]]", "[[Rest#x]]", "[[Rest.md]]"]


def on_walk(result):
    """The actions that write into Walk, by the marker or property they change."""
    return {a.get("marker") or a.get("expected_absent_marker") or a["property"]: a for a in result.doc["actions"]
            if WALK in (a.get("target_moc_path"), a.get("target_path"), a.get("path"))}


def dryrun(tmp_path, doc):
    path = tmp_path / "set.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    return subprocess.run([sys.executable, str(SCRIPTS_DIR / "instructions-dryrun.py"), str(path)],
                          capture_output=True, text=True)


# ── The coverage check compares links as `build` does ────────────────────────


@pytest.mark.parametrize("link", SPELLINGS)
def test_a_new_parent_in_the_users_spelling_is_found(run, link):  # noqa: F811
    result = run([new_moc()], f"up:: [[Old]], {link}\nrelated::\n")
    assert [c["line"] for c in changes(result)] == ["related:: [[Old]]", f"up:: {link}"]


@pytest.mark.parametrize("link", SPELLINGS)
def test_a_new_peer_in_the_users_spelling_is_found(run, link):  # noqa: F811
    result = run([new_moc(beside=True), RUNS], f"up:: [[Old]]\nrelated:: {link}\n")
    assert [c["line"] for c in changes(result)] == [f"related:: {link}, [[Runs]]"]


@pytest.mark.parametrize("beside,marker,text", [
    (False, "up::", "up:: [[Old]], [[Rest|r]]\nrelated::\n"),
    (True, "related::", "up:: [[Old]]\nrelated:: [[Rest|x]]\n"),
])
@pytest.mark.parametrize("instead", ["[[Other]]", "[[Restful]]", "%% [[Rest]] %% [[Other]]", "Rest"])
def test_a_moc_that_is_really_missing_is_reported(run, tmp_path, beside, marker, text, instead):  # noqa: F811
    doc = run([new_moc(beside=beside), RUNS], text).doc
    changed = next(a for a in doc["actions"] if a.get("marker") == marker)
    changed["line"] = f"{marker} {instead}"
    rc, out = audit(tmp_path, doc)
    assert rc == 1 and "add_relationship Walk for [[Rest]]" in out and "[MISSING]" in out


def test_a_moc_on_the_other_line_is_missing_too(run, tmp_path):  # noqa: F811
    doc = run([new_moc()], "up:: [[Old]]\nrelated::\n").doc
    for action in doc["actions"]:
        if action["action"] == "add_relationship":
            action["line"] = f"{action['marker']} [[{'Old' if action['marker'] == 'up::' else 'Rest'}]]"
    rc, out = audit(tmp_path, doc)
    assert rc == 1 and "add_relationship Walk for [[Rest]] [MISSING]" in out
