#!/usr/bin/env python3
# version: 0.1.0
"""test_052_baseline_limits.py — a bug or a silent Kado while Pass 1 records its sources (052 T2.1).

lib/pass1_baselines.py is a safety net: whatever fails in it, the run goes on, in time, and no hash counts that
this run did not read. Called in-process with a fake client, or with the real one on a fake clock.

All data is synthetic; every file goes to tmp_path.
"""
from __future__ import annotations

import io
import json
import sys
import urllib.error
from email.message import Message
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TESTS_DIR))
sys.path.insert(0, str(TESTS_DIR.parent / "tomo" / "scripts"))

from test_052_baseline_recording import (  # noqa: E402
    KEY, RUN, SECRET, SLEEP, assert_for_users, recorded, write_plan,
)

from lib import pass1_baselines as pb  # noqa: E402
from lib import source_baselines  # noqa: E402
from lib.guard_text import body_sha256  # noqa: E402
from lib.kado_client import (  # noqa: E402
    KadoClient, KadoConnectionError, KadoError, KadoNotFoundError, KadoRateLimitError,
)


@pytest.fixture
def instance(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "vault-config.yaml").touch()
    (tmp_path / "tomo-tmp").mkdir()
    return tmp_path


# ---------------------------------------------------------------- a bug stops no run

def test_a_bug_in_one_read_loses_only_that_source(instance, monkeypatch, capsys):
    stored = record_with(instance, monkeypatch, lambda: SilentKado(None, AttributeError(SECRET)))
    assert [path for path, found in stored.items() if found is None] == ["N1.md"]
    said = capsys.readouterr().err
    assert "a read failed (AttributeError)" in said and "could not read 1 inbox note (N1.md)" in said
    assert SECRET not in said


def test_after_a_bug_in_the_recording_no_older_hash_counts_for_the_run(instance, monkeypatch, capsys):
    """The script can run twice under one id; what the first call saw is not what the analysts read."""
    record_with(instance, monkeypatch, SilentKado)
    save, crashes = source_baselines.guard_state.save, [ValueError(SECRET)]

    def save_after_a_crash(*args):
        if crashes:
            raise crashes.pop()
        save(*args)

    monkeypatch.setattr(source_baselines.guard_state, "save", save_after_a_crash)
    capsys.readouterr()
    assert set(record_with(instance, monkeypatch, SilentKado).values()) == {None}
    log, line = capsys.readouterr().err.split("\n")[:-1]
    assert log == "[shared-ctx] baselines: the recording failed (ValueError)"
    assert_for_users(line)
    assert "could not save" in line and "the notes of this run" in line


def test_a_recording_that_always_fails_still_returns(instance, monkeypatch, capsys):
    def broken(*args):
        raise RuntimeError(SECRET)
    monkeypatch.setattr(source_baselines, "record", broken)
    monkeypatch.chdir(instance)
    write_plan(instance, {"action": "suggest", "fresh_sources": [{"path": SLEEP}]})
    pb.record_for_plan(RUN, Path("tomo-tmp/routing-plan.json"), SilentKado)
    said = capsys.readouterr().err
    assert "could not save" in said and SECRET not in said


def test_a_second_call_that_cannot_save_is_told_although_an_older_hash_is_there(instance, monkeypatch, capsys):
    record_with(instance, monkeypatch, SilentKado)

    def full_disk(*_):
        raise OSError(SECRET)
    monkeypatch.setattr(source_baselines.guard_state, "atomic_write_text", full_disk)
    capsys.readouterr()
    record_with(instance, monkeypatch, SilentKado)
    assert "could not save" in capsys.readouterr().err


# ---------------------------------------------------------------- a Kado that does not answer

class SilentKado:
    """``read_note`` raises the given errors in turn, then answers."""

    def __init__(self, *errors):
        self.errors, self.calls = list(errors), 0

    def read_note(self, path):
        self.calls += 1
        if self.errors:
            error = self.errors.pop(0)
            if error is not None:
                raise error
        return {"content": path, "created": 1, "modified": 2, "size": 1}


def record_with(instance, monkeypatch, make_client, count=6) -> dict:
    monkeypatch.chdir(instance)
    write_plan(instance, {"action": "suggest", "fresh_sources": [{"path": f"N{i}.md"} for i in range(count)]})
    pb.record_for_plan(RUN, Path("tomo-tmp/routing-plan.json"), make_client)
    return recorded(instance)


@pytest.mark.parametrize("error", [KadoConnectionError("timed out"), KadoRateLimitError("busy", 429)])
def test_two_unanswered_reads_in_a_row_end_the_waiting(instance, monkeypatch, error):
    client = SilentKado(*[error] * 6)
    assert set(record_with(instance, monkeypatch, lambda: client).values()) == {None}
    assert client.calls == 2


@pytest.mark.parametrize("between", [None, KadoNotFoundError("gone")])
def test_an_answer_in_between_keeps_the_reads_going(instance, monkeypatch, between):
    lost = KadoConnectionError("timed out")
    client = SilentKado(lost, between, lost, between)
    stored = record_with(instance, monkeypatch, lambda: client)
    assert client.calls == 6 and stored["N5.md"] == body_sha256("N5.md")


def test_a_client_that_cannot_be_made_counts_as_not_read(instance, monkeypatch):
    def no_config():
        raise KadoError("Kado token not found")
    assert set(record_with(instance, monkeypatch, no_config).values()) == {None}


# ---------------------------------------------------------------- how long that may take

class SlowKado:
    """``urlopen`` for the real client: time passes only here and in the client's own sleeps."""

    def __init__(self, monkeypatch, *steps):
        self.now, self.sends, self.steps = 0.0, 0, steps
        monkeypatch.setattr("lib.kado_client.time.sleep", self.wait)
        monkeypatch.setattr("lib.kado_client.urllib.request.urlopen", self.urlopen)

    def wait(self, seconds):
        self.now += seconds

    def urlopen(self, request, timeout):
        step = self.steps[self.sends % len(self.steps)]
        self.sends += 1
        if step == "timeout":
            self.wait(timeout)
            raise TimeoutError
        self.wait(1)
        if step != "answer":
            headers = Message()
            headers["Retry-After"] = str(step)
            raise urllib.error.HTTPError(request.full_url, 429, "busy", headers, None)
        result = {"content": [{"type": "text", "text": json.dumps({"content": "text", "modified": 1})}]}
        return io.BytesIO(json.dumps({"jsonrpc": "2.0", "id": 1, "result": result}).encode())


def record_slowly(instance, monkeypatch, count, *steps):
    kado = SlowKado(monkeypatch, *steps)
    monkeypatch.chdir(instance)
    write_plan(instance, {"action": "suggest", "fresh_sources": [{"path": f"N{i}.md"} for i in range(count)]})
    pb.record_for_plan(RUN, Path("tomo-tmp/routing-plan.json"),
                       lambda: KadoClient("http://kado.invalid", KEY), clock=lambda: kado.now)
    return kado, list(recorded(instance).values())


@pytest.mark.parametrize("steps, seconds, sends", [
    ((60,), 61, 1),
    ((10,), 44, 4),
    (("timeout",), 60, 2),
    (("timeout", "answer"), 61, 3),
])
def test_waiting_for_a_kado_that_does_not_answer_ends_in_time(instance, monkeypatch, steps, seconds, sends):
    kado, stored = record_slowly(instance, monkeypatch, 10, *steps)
    assert (kado.now, kado.sends) == (seconds, sends)
    assert len(stored) == 10 and None in stored


@pytest.mark.parametrize("steps", [("answer",), (5, "answer")])
def test_a_large_inbox_that_kado_answers_is_read_to_the_end(instance, monkeypatch, steps):
    kado, stored = record_slowly(instance, monkeypatch, 200, *steps)
    assert kado.now >= 200 and stored == [body_sha256("text")] * 200
