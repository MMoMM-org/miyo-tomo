# version: 0.1.0
"""Runs the live-walk harness's Node tests (`tests/live_walk/*.test.mjs`) as one pytest test (spec 049, PRD F10-AC1).

Why this file exists: the walk machinery (definitions, dialogue, limits, guards,
environment, report, the walk command) is tested in Node, and the normal suite is
pytest. This wrapper makes `./venv/bin/python -m pytest tests/` run those tests
too, so a broken harness fails the suite. It mirrors the docs-shots wrapper in
`tests/test_docs_shots.py` (`run_harness_tests`, T2.5 of spec 048): the files
are named one by one (Node 22 reads a bare folder argument as a module), sorted;
no shell; a missing `node` is a skip; no test file, a failing file or a run past
the timeout is a failure that carries the tail of node's output.
"""
from __future__ import annotations

import os
import shutil
import signal
import subprocess
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent
LIVE_WALK_TESTS_DIR = TESTS_DIR / "live_walk"
NODE_TIMEOUT = 300
OUTPUT_TAIL = 80
NODE_MISSING = "node is not installed, so the live-walk harness tests cannot run here"


def run_node_tests(tests_dir: Path, node: str | None, timeout: float = NODE_TIMEOUT) -> tuple[str, str]:
    """Run the `*.test.mjs` files of one folder under `node --test`; ("passed" | "failed" | "skipped", detail)."""
    if node is None:
        return "skipped", NODE_MISSING
    files = sorted(tests_dir.glob("*.test.mjs"))
    if not files:
        return "failed", f"no *.test.mjs file in {tests_dir}"
    command = [node, "--test", "--test-reporter=spec", *(str(file) for file in files)]
    # Its own process group: `node --test` starts one process per file, and a timeout has to end those too.
    process = subprocess.Popen(
        command, cwd=tests_dir, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace", start_new_session=True,
    )
    try:
        output, _ = process.communicate(timeout=timeout)
        problem = f"exit code {process.returncode}"
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        output, _ = process.communicate()
        problem = f"no result within {timeout} s"
    else:
        if process.returncode == 0:
            return "passed", f"{len(files)} test file{'s' if len(files) > 1 else ''}"
    tail = "\n".join(output.splitlines()[-OUTPUT_TAIL:])
    return "failed", f"node --test over {tests_dir}: {problem}\n{tail}"


def test_live_walk_node_tests():
    """PRD F10-AC1: the walk machinery is checked against fakes in the normal suite."""
    status, detail = run_node_tests(LIVE_WALK_TESTS_DIR, shutil.which("node"))
    if status == "skipped":
        pytest.skip(detail)
    if status == "failed":
        pytest.fail(detail, pytrace=False)


PASSING_TEST = 'import { test } from "node:test";\ntest("holds", () => {});\n'
FAILING_TEST = (
    'import assert from "node:assert/strict";\nimport { test } from "node:test";\n'
    'test("planted failure", () => { assert.equal(1, 2, "live-walk-planted-red"); });\n'
)


@pytest.fixture
def node() -> str:
    found = shutil.which("node")
    if found is None:
        pytest.skip(NODE_MISSING)
    return found


class TestNodeTestRunner:
    def test_a_missing_node_is_a_skip_and_runs_nothing(self, tmp_path, monkeypatch):
        (tmp_path / "a.test.mjs").write_text(FAILING_TEST, encoding="utf-8")
        monkeypatch.setattr(subprocess, "Popen", lambda *a, **k: pytest.fail("a process was started"))
        assert run_node_tests(tmp_path, None) == ("skipped", NODE_MISSING)

    def test_a_folder_without_test_files_fails(self, tmp_path, node):
        (tmp_path / "helper.mjs").write_text("export const a = 1;\n", encoding="utf-8")
        assert run_node_tests(tmp_path, node) == ("failed", f"no *.test.mjs file in {tmp_path}")

    def test_files_are_named_sorted_without_a_shell(self, tmp_path, monkeypatch):
        for name in ("b.test.mjs", "a.test.mjs", "fakes.mjs"):
            (tmp_path / name).write_text(PASSING_TEST, encoding="utf-8")
        seen = {}

        class Done:
            returncode = 0
            pid = 0

            def communicate(self, timeout=None):
                return "", None

        def fake_popen(command, **kwargs):
            seen["command"], seen["kwargs"] = command, kwargs
            return Done()

        monkeypatch.setattr(subprocess, "Popen", fake_popen)
        assert run_node_tests(tmp_path, "/fake/node") == ("passed", "2 test files")
        assert seen["command"] == ["/fake/node", "--test", "--test-reporter=spec",
                                   str(tmp_path / "a.test.mjs"), str(tmp_path / "b.test.mjs")]
        assert seen["kwargs"].get("shell", False) is False

    def test_one_failing_file_fails_with_nodes_output(self, tmp_path, node):
        (tmp_path / "a.test.mjs").write_text(PASSING_TEST, encoding="utf-8")
        (tmp_path / "b.test.mjs").write_text(FAILING_TEST, encoding="utf-8")
        status, detail = run_node_tests(tmp_path, node)
        assert status == "failed"
        assert "exit code 1" in detail
        assert "planted failure" in detail and "live-walk-planted-red" in detail

    def test_a_run_past_the_timeout_fails(self, tmp_path, node):
        (tmp_path / "a.test.mjs").write_text(
            'import { test } from "node:test";\ntest("hangs", () => new Promise((r) => setTimeout(r, 60000)));\n',
            encoding="utf-8",
        )
        status, detail = run_node_tests(tmp_path, node, timeout=1)
        assert status == "failed"
        assert "no result within 1 s" in detail


class TestWrapper:
    def test_it_fails_with_nodes_output_on_a_failing_folder(self, tmp_path, node, monkeypatch):
        (tmp_path / "a.test.mjs").write_text(PASSING_TEST, encoding="utf-8")
        (tmp_path / "zz_planted.test.mjs").write_text(FAILING_TEST, encoding="utf-8")
        monkeypatch.setitem(globals(), "LIVE_WALK_TESTS_DIR", tmp_path)
        with pytest.raises(pytest.fail.Exception, match="live-walk-planted-red"):
            test_live_walk_node_tests()

    def test_it_is_skipped_not_failed_without_node(self, monkeypatch):
        monkeypatch.setattr(shutil, "which", lambda name: None)
        with pytest.raises(pytest.skip.Exception, match=NODE_MISSING):
            test_live_walk_node_tests()

    def test_it_covers_the_live_walk_folder(self):
        assert LIVE_WALK_TESTS_DIR == TESTS_DIR / "live_walk"
        assert sorted(LIVE_WALK_TESTS_DIR.glob("*.test.mjs")), "no live-walk node tests found"
