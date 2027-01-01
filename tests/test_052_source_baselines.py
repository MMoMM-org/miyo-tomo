#!/usr/bin/env python3
# version: 0.2.0
"""test_052_source_baselines.py — lib/source_baselines.py, what a run read of each inbox source (052 T1.5).

PRD F4-AC7; SDD Data Storage Changes, Error Handling, ADR-2. The rule under test: a hash comes back only when
it is certain, because a hash permits a deletion. The fake client has the shape of KadoClient.read_note and
raises its real exceptions.

All data is synthetic; every file goes to tmp_path.
"""
from __future__ import annotations

import errno
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TESTS_DIR.parent / "tomo" / "scripts"))

from lib import source_baselines as sb  # noqa: E402
from lib.guard_text import body_sha256  # noqa: E402
from lib.kado_client import (  # noqa: E402
    KadoAuthError, KadoBudgetExhausted, KadoConnectionError, KadoNotFoundError, KadoRateLimitError, KadoToolError,
)

NOTE, OTHER = "100 Inbox/Sleep.md", "100 Inbox/Walk.md"
R1, R2 = "2026-12-27-120000-ab12", "2026-12-28-080000-cd34"
SECRET = "SECRET-NOTE-TEXT"
OLD, NEW = f"{SECRET} first\n", f"{SECRET} second\n"
H1, H2 = body_sha256(OLD), body_sha256(NEW)
LONE_SURROGATE = f"{SECRET} \ud800"
NOON = datetime(2026, 12, 27, 12, 0, 3, tzinfo=timezone.utc)


class FakeKado:
    """``read_note`` as KadoClient has it. A dict value is returned as is, an exception is raised."""

    def __init__(self, notes):
        self.notes, self.calls = notes, []

    def read_note(self, path):
        self.calls.append(path)
        value = self.notes[path]
        if isinstance(value, BaseException):
            raise value
        if isinstance(value, str):
            return {"content": value, "created": 1, "modified": 2, "size": len(value)}
        return value


@pytest.fixture(autouse=True)
def clock(monkeypatch):
    now = {"value": NOON}
    monkeypatch.setattr(sb, "_utc_now", lambda: now["value"])
    return now


@pytest.fixture
def registry(tmp_path):
    return tmp_path / "state" / "source-baselines.json"


@pytest.fixture
def refuse_reading(monkeypatch):
    """Makes every read of one file fail; it still exists and could be replaced."""
    real = Path.read_text

    def start(target, error):
        def read_text(self, *args, **kwargs):
            if self == target:
                raise error
            return real(self, *args, **kwargs)
        monkeypatch.setattr(Path, "read_text", read_text)
    return start


def record(registry, notes, run=R1):
    return sb.record(FakeKado(notes), run, list(notes), registry)


def stored(registry):
    return json.loads(registry.read_text(encoding="utf-8"))


def put(registry, sources, version=1):
    registry.parent.mkdir(parents=True, exist_ok=True)
    registry.write_text(json.dumps({"version": version, "sources": sources}), encoding="utf-8")


def entry(value, read_at="2026-12-27T12:00:03Z"):
    return {"body_sha256": value, "read_at": read_at}


# ── record ──────────────────────────────────────────────────────────────────

def test_record_writes_the_form_of_the_design(registry):
    assert record(registry, {NOTE: OLD}) == []
    assert stored(registry) == {"version": 1, "sources": {NOTE: {R1: entry(H1)}}}


def test_record_reads_each_path_once_in_order(registry):
    client = FakeKado({NOTE: OLD, OTHER: NEW})
    assert sb.record(client, R1, iter([NOTE, OTHER, NOTE]), registry) == []
    assert client.calls == [NOTE, OTHER]


@pytest.mark.parametrize("failure", [
    KadoNotFoundError("gone"), KadoToolError("denied", code="FORBIDDEN"), KadoConnectionError("down"),
    KadoAuthError("401"), KadoRateLimitError("429", status=429), KadoBudgetExhausted("spent"),
    UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid start byte"),
    {}, {"content": None}, [], LONE_SURROGATE,
], ids=lambda value: type(value).__name__)
def test_an_unreadable_source_is_null_and_the_others_are_recorded(registry, failure):
    assert record(registry, {NOTE: failure, OTHER: NEW}) == [NOTE]
    assert stored(registry)["sources"] == {NOTE: {R1: entry(None)}, OTHER: {R1: entry(H2)}}
    assert sb.lookup(registry, NOTE, [R1]) is None


def test_an_empty_note_was_read(registry):
    assert record(registry, {NOTE: ""}) == []
    assert sb.lookup(registry, NOTE, [R1]) == body_sha256("")


def test_a_programming_error_is_not_swallowed(registry):
    with pytest.raises(AttributeError):
        record(registry, {NOTE: AttributeError("bug")})


@pytest.mark.parametrize("first, second, baseline, unread", [
    (OLD, OLD, H1, []),
    (OLD, NEW, None, []),
    (KadoConnectionError("down"), OLD, None, []),
    (OLD, KadoConnectionError("down"), None, [NOTE]),
], ids=["same text", "different text", "retry succeeds", "second read fails"])
def test_a_second_record_by_the_same_run_can_only_lose_certainty(registry, first, second, baseline, unread):
    record(registry, {NOTE: first})
    assert record(registry, {NOTE: second}) == unread, "only what this call could not read"
    assert sb.lookup(registry, NOTE, [R1]) == baseline
    record(registry, {NOTE: second})
    assert sb.lookup(registry, NOTE, [R1]) == baseline, "a third read must not restore it"


AT_TOP = f"---\n{SECRET} first\n---\n{OLD}"


def test_text_at_the_top_is_stored_as_null_with_its_reason(registry):
    """The hash of the body does not cover that text, so no hash may come back for it."""
    assert record(registry, {NOTE: AT_TOP, OTHER: OLD}) == [], "it was read"
    runs = json.loads(registry.read_text(encoding="utf-8"))["sources"]
    assert runs[NOTE][R1] == {"body_sha256": None, "read_at": "2026-12-27T12:00:03Z", "why": "text-at-top"}
    assert set(runs[OTHER][R1]) == {"body_sha256", "read_at"}
    assert sb.lookup(registry, NOTE, [R1]) is None
    assert sb.why_uncertain(registry, NOTE, [R1]) == sb.TEXT_AT_TOP
    assert SECRET not in registry.read_text(encoding="utf-8")


@pytest.mark.parametrize("first, second", [(AT_TOP, OLD), (OLD, AT_TOP), (AT_TOP, AT_TOP), (AT_TOP, KadoConnectionError("x"))])
def test_text_at_the_top_in_either_read_of_a_run_stays_the_reason(registry, first, second):
    record(registry, {NOTE: first})
    record(registry, {NOTE: second})
    assert (sb.lookup(registry, NOTE, [R1]), sb.why_uncertain(registry, NOTE, [R1])) == (None, sb.TEXT_AT_TOP)


def test_text_at_the_top_in_one_of_two_runs_leaves_no_baseline(registry):
    record(registry, {NOTE: AT_TOP}, R1)
    record(registry, {NOTE: OLD}, R2)
    assert sb.lookup(registry, NOTE, [R1, R2]) is None
    assert sb.why_uncertain(registry, NOTE, iter([R1, R2])) == sb.TEXT_AT_TOP
    assert sb.why_uncertain(registry, NOTE, [R2, R1]) == sb.TEXT_AT_TOP
    assert sb.why_uncertain(registry, NOTE, [R2]) is None


def test_a_malformed_entry_of_the_same_run_is_not_replaced_by_a_hash(registry):
    put(registry, {NOTE: {R1: entry("not a hash")}})
    record(registry, {NOTE: OLD})
    assert sb.lookup(registry, NOTE, [R1]) is None


def test_a_path_with_a_lone_surrogate_is_recorded_and_found(registry):
    odd = "100 Inbox/a\udc80.md"
    assert record(registry, {odd: OLD, OTHER: NEW}) == []
    assert sb.lookup(registry, odd, [R1]) == H1
    assert sb.lookup(registry, OTHER, [R1]) == H2


def test_runs_and_paths_are_kept_side_by_side(registry):
    record(registry, {NOTE: OLD})
    record(registry, {OTHER: OLD})
    record(registry, {NOTE: NEW}, run=R2)
    assert stored(registry)["sources"] == {NOTE: {R1: entry(H1), R2: entry(H2)}, OTHER: {R1: entry(H1)}}


def test_runs_older_than_180_days_go_on_write(registry, clock):
    record(registry, {NOTE: OLD, OTHER: OLD})
    clock["value"] = NOON + timedelta(days=180)
    record(registry, {NOTE: NEW}, run=R2)
    assert set(stored(registry)["sources"][NOTE]) == {R1, R2}, "exactly 180 days is not older"
    clock["value"] = NOON + timedelta(days=180, seconds=1)
    record(registry, {NOTE: NEW}, run=R2)
    assert set(stored(registry)["sources"]) == {NOTE}, "a path without runs goes too"
    assert set(stored(registry)["sources"][NOTE]) == {R2}


@pytest.mark.parametrize("read_at", [None, 5, "yesterday"])
def test_an_entry_without_a_usable_time_goes_on_write(registry, read_at):
    put(registry, {NOTE: {R1: entry(H1, read_at)}})
    record(registry, {OTHER: OLD}, run=R2)
    assert set(stored(registry)["sources"]) == {OTHER}


def test_a_state_folder_that_is_a_file_gives_one_warning(tmp_path, capsys):
    (tmp_path / "state").write_text("a file where the folder should be", encoding="utf-8")
    registry = tmp_path / "state" / "source-baselines.json"
    assert record(registry, {NOTE: OLD, OTHER: KadoNotFoundError("gone")}) == [OTHER]
    err = capsys.readouterr().err
    assert err.count("WARN") == 1 and "cannot be read (NotADirectoryError)" in err
    assert sb.lookup(registry, NOTE, [R1]) is None


@pytest.mark.parametrize("error", [
    PermissionError(errno.EACCES, SECRET), OSError(errno.EIO, SECRET), OSError(errno.EMFILE, SECRET),
], ids=["no permission", "input/output error", "too many open files"])
def test_a_registry_that_cannot_be_read_is_left_alone(registry, refuse_reading, capsys, error):
    record(registry, {NOTE: OLD, OTHER: OLD})
    before = registry.read_bytes()
    refuse_reading(registry, error)
    assert record(registry, {NOTE: NEW, OTHER: KadoNotFoundError("gone")}) == [OTHER]
    assert registry.read_bytes() == before
    err = capsys.readouterr().err
    assert err.count("WARN") == 1 and "cannot be read" in err and SECRET not in err
    assert sb.lookup(registry, NOTE, [R1]) is None


def test_a_failed_replace_keeps_the_old_registry_and_no_temp_file(registry, monkeypatch, capsys):
    record(registry, {NOTE: OLD})
    before = registry.read_bytes()

    def refuse(*_args):
        raise PermissionError("no")

    monkeypatch.setattr("os.replace", refuse)
    assert record(registry, {NOTE: NEW}, run=R2) == []
    assert "not written" in capsys.readouterr().err
    assert registry.read_bytes() == before
    assert [p.name for p in registry.parent.iterdir()] == [registry.name]


# ── lookup ──────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("runs, asked, expected", [
    ({R1: entry(H1)}, [R1], H1),
    ({R1: entry(H1), R2: entry(H1)}, [R1, R2], H1),
    ({R1: entry(H1), R2: entry(H2)}, [R1, R2], None),
    ({R1: entry(H1), R2: entry(H2)}, [R2], H2),
    ({R1: entry(H1)}, [R1, R2], H1),
    ({R1: entry(H1)}, [R2], None),
    ({R1: entry(H1)}, [], None),
    ({R1: entry(None)}, [R1], None),
    ({R1: entry(H1), R2: entry(None)}, [R1, R2], None),
    ({R1: entry(H1), R2: entry("x")}, [R1, R2], None),
    ({R1: entry(H1), R2: "x"}, [R1, R2], None),
    ({R1: entry(H1), R2: None}, [R1, R2], None),
], ids=["one run", "two equal", "two different", "only the asked run", "a run without an entry", "no entry",
        "no run", "null", "null beside a hash", "malformed beside a hash", "entry is text", "entry is null"])
def test_lookup(registry, runs, asked, expected):
    put(registry, {NOTE: runs})
    assert sb.lookup(registry, NOTE, iter(asked)) == expected


@pytest.mark.parametrize("value", [
    "", "a" * 63, "a" * 65, "g" * 64, H1.upper(), H1 + "\n", " " + H1, 5, True, [H1], {"a": 1},
], ids=repr)
def test_a_malformed_hash_is_no_baseline(registry, value):
    put(registry, {NOTE: {R1: entry(value)}})
    assert sb.lookup(registry, NOTE, [R1]) is None


def test_no_file_is_no_baseline_and_no_warning(registry, capsys):
    assert sb.lookup(registry, NOTE, [R1]) is None
    assert capsys.readouterr().err == ""


DAMAGED = {
    "cut off": b'{"version": 1, "sources": {"' + SECRET.encode(),
    "empty": b"",
    "not UTF-8": b"\xff\xfe",
    "a list": b"[]",
    "nested too deep": b"[" * 200_000,
    "sources is a list": b'{"version": 1, "sources": []}',
    "no sources": b'{"version": 1}',
    "another version": json.dumps({"version": 2, "sources": {NOTE: {R1: entry(H1)}}}).encode(),
}


@pytest.mark.parametrize("raw", DAMAGED.values(), ids=DAMAGED.keys())
def test_a_damaged_file_counts_as_empty_and_the_next_record_repairs_it(registry, raw, capsys):
    registry.parent.mkdir()
    registry.write_bytes(raw)
    assert sb.lookup(registry, NOTE, [R1]) is None
    err = capsys.readouterr().err
    assert "damaged" in err and SECRET not in err
    assert record(registry, {NOTE: OLD}) == []
    assert sb.lookup(registry, NOTE, [R1]) == H1


def test_a_path_whose_runs_are_not_a_mapping_is_no_baseline(registry):
    put(registry, {NOTE: [H1], OTHER: {R1: entry(H1)}})
    assert sb.lookup(registry, NOTE, [R1]) is None
    assert sb.lookup(registry, OTHER, [R1]) == H1


# ── privacy ─────────────────────────────────────────────────────────────────

def test_no_note_text_reaches_the_file_or_the_output(registry, capsys):
    failure = KadoToolError(f"kado-read returned an error: {SECRET}")
    record(registry, {NOTE: OLD, OTHER: LONE_SURROGATE, "100 Inbox/Third.md": failure})
    record(registry, {NOTE: NEW})
    sb.lookup(registry, NOTE, [R1])
    out = capsys.readouterr()
    assert SECRET not in registry.read_text(encoding="utf-8") + out.out + out.err
    for runs in stored(registry)["sources"].values():
        for item in runs.values():
            assert set(item) == {"body_sha256", "read_at"}
