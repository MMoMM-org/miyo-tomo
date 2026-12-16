# version: 0.1.0
"""Close-out gap tests of spec 049 (automated live walks, T4.4).

Why this file exists: the close-out's mutation sweep over the F7-AC4 secret check
found one branch no test could fail. `scanResults` in
`scripts/live-walk/lib/run-steps.mjs` turns a `scan-secrets` answer of
`clean: false` with no hit named into a scan error, and `decideVerdict` makes a
scan error a FAIL. With that branch removed, a scan that says "not clean" but
names nothing passed every test, and the run's verdict stayed PASS.

The test drives the two real modules under Node with a fake process runner (no
Python helper, no Docker, nothing outside the run): the scan's answer is the
only input that changes.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]

SCRIPT = """
import {{ scanResults }} from {run_steps};
import {{ decideVerdict }} from {report};
const answer = {answer};
const deps = {{
\tenv: {{}},
\trepoRoot: {repo},
\trunProcess: async () => ({{ code: 0, stdout: JSON.stringify(answer), stderr: "" }}),
}};
const secrets = await scanResults("/nonexistent/results", "/nonexistent/key", {{ mode: "fallback" }}, deps);
const verdict = decideVerdict({{
\tabort: null,
\tchecks: [{{ name: "a-check", passed: true }}],
\tsecrets,
\townerState: {{ unchanged: true, changed: [] }},
}});
process.stdout.write(JSON.stringify({{ secrets, verdict }}));
"""


def run_verdict(tmp_path: Path, answer: dict) -> dict:
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed, so the live-walk modules cannot run here")
    lib = REPO / "scripts" / "live-walk" / "lib"
    script = tmp_path / "verdict.mjs"
    script.write_text(SCRIPT.format(
        run_steps=json.dumps((lib / "run-steps.mjs").as_uri()),
        report=json.dumps((lib / "report.mjs").as_uri()),
        answer=json.dumps(answer),
        repo=json.dumps(str(REPO)),
    ), encoding="utf-8")
    done = subprocess.run([node, str(script)], capture_output=True, text=True, timeout=60, cwd=tmp_path)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_a_scan_that_says_not_clean_without_naming_a_file_fails_the_run(tmp_path):
    """F7-AC4 / F10-AC2: "not clean" with no hit is a scan error, and a scan error is a FAIL, never a PASS."""
    out = run_verdict(tmp_path, {"clean": False, "hits": []})
    assert out["secrets"]["clean"] is False
    assert "not clean without naming a file" in out["secrets"]["error"]
    assert out["verdict"]["verdict"] == "FAIL"
    assert any("secret scan could not see everything" in failure for failure in out["verdict"]["failures"])


def test_a_clean_scan_with_passing_checks_is_a_pass(tmp_path):
    """The control: the same run with a clean scan is a PASS, so the test above fails for the scan alone."""
    out = run_verdict(tmp_path, {"clean": True, "hits": []})
    assert out["secrets"] == {"clean": True, "hits": [], "error": None}
    assert out["verdict"] == {"verdict": "PASS", "failures": []}
