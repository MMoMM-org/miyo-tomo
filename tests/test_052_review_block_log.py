#!/usr/bin/env python3
# version: 0.1.0
"""test_052_review_block_log.py — lib/review_block_log.py, the blocks /review delivered (052 T1.5).

PRD F3-AC4; SDD Data Storage Changes, ADR-9. "Not edited" (False) lets /review replace a block without asking,
so it may only come back for a block Tomo delivered; everything uncertain is None.

All data is synthetic; every file goes to tmp_path.
"""
from __future__ import annotations

import errno
import json
import sys
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TESTS_DIR.parent / "tomo" / "scripts"))

from lib import review_block_log as rbl  # noqa: E402
from lib.guard_text import block_sha256  # noqa: E402

WEEK, MONTH = "Calendar/2026-W52.md", "Calendar/2026-12.md"
WINS, HABITS = "%% tomo:wins:start %%", "%% tomo:habits:start %%"
SECRET = "SECRET-BLOCK-TEXT"
FIRST, SECOND = [f"- {SECRET} one", ""], [f"- {SECRET} two"]


@pytest.fixture
def log(tmp_path):
    return tmp_path / "state" / "review-blocks.json"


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


def stored(log):
    return json.loads(log.read_text(encoding="utf-8"))


def put(log, targets):
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text(json.dumps({"version": 1, "targets": targets}), encoding="utf-8")


def test_remember_writes_target_marker_hashes(log):
    rbl.remember(log, WEEK, WINS, FIRST)
    rbl.remember(log, WEEK, WINS, SECOND)
    assert stored(log) == {
        "version": 1, "targets": {WEEK: {WINS: [block_sha256(SECOND), block_sha256(FIRST)]}},
    }


def test_unedited_edited_and_an_older_delivery(log):
    rbl.remember(log, WEEK, WINS, FIRST)
    rbl.remember(log, WEEK, WINS, SECOND)
    assert rbl.edited(log, WEEK, WINS, SECOND) is False
    assert rbl.edited(log, WEEK, WINS, FIRST) is False, "the newer set was never applied"
    assert rbl.edited(log, WEEK, WINS, [*SECOND, "- mine"]) is True


def test_the_block_text_is_the_canonical_one(log):
    rbl.remember(log, WEEK, WINS, FIRST)
    assert rbl.edited(log, WEEK, WINS, [line + "\r" for line in FIRST]) is False


def test_another_marker_or_target_is_unknown(log):
    rbl.remember(log, WEEK, WINS, FIRST)
    assert rbl.edited(log, WEEK, HABITS, FIRST) is None
    assert rbl.edited(log, MONTH, WINS, FIRST) is None


def test_markers_and_targets_are_kept_side_by_side(log):
    for target, marker in ((WEEK, WINS), (WEEK, HABITS), (MONTH, WINS)):
        rbl.remember(log, target, marker, FIRST)
    assert stored(log)["targets"] == {
        WEEK: {WINS: [block_sha256(FIRST)], HABITS: [block_sha256(FIRST)]}, MONTH: {WINS: [block_sha256(FIRST)]},
    }


def test_the_five_newest_hashes_are_kept(log):
    blocks = [[f"- item {n}"] for n in range(6)]
    for block in blocks:
        rbl.remember(log, WEEK, WINS, block)
    assert stored(log)["targets"][WEEK][WINS] == [block_sha256(b) for b in reversed(blocks[1:])]
    assert rbl.edited(log, WEEK, WINS, blocks[0]) is True


def test_a_repeated_delivery_moves_to_the_front_without_a_duplicate(log):
    for block in (FIRST, SECOND, FIRST):
        rbl.remember(log, WEEK, WINS, block)
    assert stored(log)["targets"][WEEK][WINS] == [block_sha256(FIRST), block_sha256(SECOND)]


def test_no_file_is_unknown_without_a_warning(log, capsys):
    assert rbl.edited(log, WEEK, WINS, FIRST) is None
    assert capsys.readouterr().err == ""


@pytest.mark.parametrize("raw", [
    b"{", b"", b"\xff", b"[]", b'{"version": 1}', b'{"version": 1, "targets": []}', b'{"version": 2, "targets": {}}',
])
def test_a_damaged_file_is_unknown_and_the_next_delivery_repairs_it(log, raw, capsys):
    log.parent.mkdir()
    log.write_bytes(raw)
    assert rbl.edited(log, WEEK, WINS, FIRST) is None
    assert "damaged" in capsys.readouterr().err
    rbl.remember(log, WEEK, WINS, FIRST)
    assert rbl.edited(log, WEEK, WINS, FIRST) is False


@pytest.mark.parametrize("hashes", [
    None, "x", block_sha256(FIRST), {}, [], [None], [5], ["x"], [[block_sha256(FIRST)]], [block_sha256(FIRST).upper()],
], ids=repr)
def test_malformed_hashes_are_unknown_never_a_match(log, hashes):
    put(log, {WEEK: {WINS: hashes}})
    assert rbl.edited(log, WEEK, WINS, FIRST) is None
    rbl.remember(log, WEEK, WINS, SECOND)
    assert stored(log)["targets"][WEEK][WINS] == [block_sha256(SECOND)]


def test_a_target_that_is_not_a_mapping_is_unknown_and_replaced(log):
    put(log, {WEEK: [block_sha256(FIRST)]})
    assert rbl.edited(log, WEEK, WINS, FIRST) is None
    rbl.remember(log, WEEK, WINS, FIRST)
    assert rbl.edited(log, WEEK, WINS, FIRST) is False


def test_a_state_folder_that_is_a_file_gives_one_warning(tmp_path, capsys):
    (tmp_path / "state").write_text("a file where the folder should be", encoding="utf-8")
    log = tmp_path / "state" / "review-blocks.json"
    rbl.remember(log, WEEK, WINS, FIRST)
    err = capsys.readouterr().err
    assert err.count("WARN") == 1 and "cannot be read (NotADirectoryError)" in err
    assert rbl.edited(log, WEEK, WINS, FIRST) is None


@pytest.mark.parametrize("error", [
    PermissionError(errno.EACCES, SECRET), OSError(errno.EIO, SECRET), OSError(errno.EMFILE, SECRET),
], ids=["no permission", "input/output error", "too many open files"])
def test_a_log_that_cannot_be_read_is_left_alone(log, refuse_reading, capsys, error):
    rbl.remember(log, WEEK, WINS, FIRST)
    before = log.read_bytes()
    refuse_reading(log, error)
    rbl.remember(log, WEEK, WINS, SECOND)
    assert log.read_bytes() == before
    err = capsys.readouterr().err
    assert err.count("WARN") == 1 and "cannot be read" in err and SECRET not in err
    assert rbl.edited(log, WEEK, WINS, FIRST) is None


def test_a_log_that_cannot_be_written_does_not_stop_the_run(log, monkeypatch, capsys):
    rbl.remember(log, WEEK, WINS, FIRST)
    before = log.read_bytes()

    def refuse(*_args):
        raise PermissionError("no")

    monkeypatch.setattr("os.replace", refuse)
    rbl.remember(log, WEEK, WINS, SECOND)
    assert "not written" in capsys.readouterr().err
    assert log.read_bytes() == before


def test_text_without_a_hash_is_unknown_and_not_remembered(log, capsys):
    broken = [f"{SECRET} \ud800"]
    rbl.remember(log, WEEK, WINS, FIRST)
    rbl.remember(log, WEEK, WINS, broken)
    assert stored(log)["targets"][WEEK][WINS] == [block_sha256(FIRST)]
    assert rbl.edited(log, WEEK, WINS, broken) is None
    err = capsys.readouterr().err
    assert "not remembered" in err and SECRET not in err


def test_no_note_text_reaches_the_file_or_the_output(log, capsys):
    rbl.remember(log, WEEK, WINS, FIRST)
    rbl.edited(log, WEEK, WINS, SECOND)
    out = capsys.readouterr()
    assert SECRET not in log.read_text(encoding="utf-8") + out.out + out.err
