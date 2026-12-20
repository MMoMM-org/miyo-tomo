#!/usr/bin/env python3
# version: 0.1.0
"""test_strip_tomo_frontmatter.py — strip-tomo-frontmatter.py on a Kado conflict.

strip_one re-reads and retries a conflicting write once, only when
kado_conflict.retries(cause_of(exc)) says the cause is worth it; any other
conflict is an error naming the cause, never Kado's message text (spec 050,
ADR-1, CON-4). Conflicts are built by tests/kado_conflict_payloads.py through
the real parser.

The script imports the top-level ``kado_client`` / ``kado_conflict`` modules
(tomo/scripts/lib on sys.path), the helper builds ``lib.kado_client`` errors;
the fixture aliases the top-level names to the ``lib.`` modules so both sides
share one KadoConflictError class, as they do in a single production process.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TESTS_DIR.parent
SCRIPT_PATH = REPO_ROOT / "scripts" / "strip-tomo-frontmatter.py"
LIB_DIR = REPO_ROOT / "tomo" / "scripts" / "lib"

sys.path.insert(0, str(LIB_DIR.parent))
import pytest  # noqa: E402
from kado_conflict_payloads import KADO_MESSAGES, conflict_error  # noqa: E402
from lib import kado_client as lib_kado_client  # noqa: E402
from lib import kado_conflict as lib_kado_conflict  # noqa: E402
from lib.kado_client import KadoToolError  # noqa: E402

PATH = "100 Inbox/Note.md"
STAMP_1 = "2026-12-20T10:00:00.000Z"
STAMP_2 = "2026-12-20T10:00:05.000Z"


@pytest.fixture
def script(monkeypatch):
    monkeypatch.setitem(sys.modules, "kado_client", lib_kado_client)
    monkeypatch.setitem(sys.modules, "kado_conflict", lib_kado_conflict)
    spec = importlib.util.spec_from_file_location("strip_tomo_frontmatter", SCRIPT_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class FakeClient:
    """read_frontmatter / write_frontmatter with queued answers; records calls."""

    def __init__(self, write_outcomes):
        self.reads = [
            {"content": {"title": "x", "tomo": {"state": "done"}}, "modified": STAMP_1},
            {"content": {"title": "x", "tomo": {"state": "done"}}, "modified": STAMP_2},
        ]
        self.write_outcomes = list(write_outcomes)
        self.read_calls = 0
        self.write_calls: list[dict] = []

    def read_frontmatter(self, path):
        self.read_calls += 1
        return self.reads[min(self.read_calls, len(self.reads)) - 1]

    def write_frontmatter(self, path, frontmatter, mode, expected_modified):
        self.write_calls.append({"frontmatter": frontmatter, "expected": expected_modified})
        outcome = self.write_outcomes.pop(0) if self.write_outcomes else None
        if isinstance(outcome, Exception):
            raise outcome
        return {}


def test_modified_mismatch_rereads_and_retries_once(script):
    client = FakeClient([conflict_error("modified-mismatch")])

    assert script.strip_one(client, PATH, dry_run=False) == "stripped"
    assert client.read_calls == 2
    assert [c["expected"] for c in client.write_calls] == [STAMP_1, STAMP_2]
    assert client.write_calls[1]["frontmatter"] == {"title": "x"}


@pytest.mark.parametrize("reason", ["heading-moved", None])
def test_other_retrying_causes_retry_once(script, reason):
    client = FakeClient([conflict_error(reason)])

    assert script.strip_one(client, PATH, dry_run=False) == "stripped"
    assert len(client.write_calls) == 2


@pytest.mark.parametrize("reason", ["editor-unsaved", "already-exists", "modified-required"])
def test_non_retrying_cause_is_an_error_naming_it(script, reason):
    client = FakeClient([conflict_error(reason)])

    status = script.strip_one(client, PATH, dry_run=False)

    assert status.startswith("error:write_frontmatter")
    assert f"({reason})" in status
    assert "KadoConflictError" in status and "CONFLICT" in status
    assert KADO_MESSAGES[reason] not in status
    assert client.read_calls == 1
    assert len(client.write_calls) == 1


def test_conflict_on_the_retry_is_reported_by_cause_without_a_second_retry(script):
    client = FakeClient([conflict_error("modified-mismatch"), conflict_error("modified-mismatch")])

    status = script.strip_one(client, PATH, dry_run=False)

    assert status.startswith("error:retry_failed")
    assert "(modified-mismatch)" in status
    assert KADO_MESSAGES["modified-mismatch"] not in status
    assert len(client.write_calls) == 2


def test_non_conflict_tool_error_is_not_retried(script):
    client = FakeClient([KadoToolError("kado-write returned an error: boom", code="FORBIDDEN")])

    status = script.strip_one(client, PATH, dry_run=False)

    assert status.startswith("error:write_frontmatter")
    assert len(client.write_calls) == 1


def test_script_no_longer_names_the_removed_class():
    assert "KadoConcurrencyError" not in SCRIPT_PATH.read_text(encoding="utf-8")
