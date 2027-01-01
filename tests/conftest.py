#!/usr/bin/env python3
# version: 0.7.0
"""conftest.py — Host-side pytest bootstrap for the Tomo test suite.

Injects /tmp/claude/py_deps onto sys.path so jsonschema (a Tomo runtime dep
that's pre-installed in the Docker image but not in the host venv) is
resolvable when tests load producer scripts that transitively import it.

Docker tests don't need this; the path is harmless if missing.

Also excludes test-kado.py from collection: it is a live Kado connectivity
script (needs a running MCP server), not a pytest module — every one of its
functions takes ordinary arguments from its own main(), which pytest would
otherwise misread as unresolvable fixture requests. It stays runnable
directly as `python3 tests/test-kado.py`.
"""
from __future__ import annotations

import atexit
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

import pytest

_DEPS = "/tmp/claude/py_deps"
if os.path.isdir(_DEPS) and _DEPS not in sys.path:
    sys.path.insert(0, _DEPS)

# Goldens freeze UTC time and scripts name files in local time (#202), so the
# suite must not depend on the zone of the machine it runs on.
os.environ["TZ"] = "UTC"
time.tzset()

collect_ignore = ["test-kado.py"]

# install-tomo.sh and update-tomo.sh register instances in ~/.tomo/instances.json, the developer's real registry
# (it lists the live instances too). A test that ran install without TOMO_REGISTRY_FILE left its entry there, and
# every later run of that test failed with "Instance ... already exists". Set at import, not in a fixture, so
# module- and session-scoped fixtures that run an install are covered as well; subprocesses inherit it. A test that
# sets its own TOMO_REGISTRY_FILE, or passes a subprocess env without it, keeps its own choice.
_REGISTRY_DIR = tempfile.mkdtemp(prefix="tomo-test-registry-")
os.environ.setdefault("TOMO_REGISTRY_FILE", str(Path(_REGISTRY_DIR) / "instances.json"))
atexit.register(shutil.rmtree, _REGISTRY_DIR, ignore_errors=True)


def _check_each_schema_once() -> None:
    """`jsonschema.validate` checks the schema itself before every instance, and Tomo's schema files are the same in
    thousands of tests: about a third of the time of spec 052's tests, which took the CI over its 20 minutes. A schema
    found valid is not checked again. The key is its whole content, so a changed one is, and a broken one always fails."""
    try:
        from jsonschema import Draft202012Validator as validator
    except ImportError:
        return
    check, valid = validator.check_schema, set()

    def once(schema, *args, **kwargs):
        key = None if args or kwargs else json.dumps(schema, sort_keys=True)
        if key is None or key not in valid:
            check(schema, *args, **kwargs)
            if key is not None:
                valid.add(key)

    validator.check_schema = once


_check_each_schema_once()

# Scripts that write to the instance's persistent state directory address it
# cwd-relative (state/moc-squelch.json, state/inbox-cost-history.jsonl) — correct
# for the instance runtime, and a trap for a host test that drives an entry point
# without redirecting the path: the run appends into the repo working tree, where
# it survives the test and shows up as an untracked file. The guard names the
# offending test instead of leaving the directory to be found by `git status`.
# The baseline is taken once, at collection, NOT per test: a module- or
# session-scoped fixture is set up before any function-scoped one, so a
# per-test baseline records the directory as pre-existing and the offending
# module passes clean. That blind spot hid three files on the first pass.
_REPO_STATE_DIR = Path(__file__).resolve().parent.parent / "state"
_REPO_STATE_DIR_EXISTED = _REPO_STATE_DIR.exists()


@pytest.fixture(autouse=True)
def _no_repo_state_writes():
    yield
    if _REPO_STATE_DIR.exists() and not _REPO_STATE_DIR_EXISTED:
        contents = sorted(p.name for p in _REPO_STATE_DIR.iterdir())
        shutil.rmtree(_REPO_STATE_DIR, ignore_errors=True)
        pytest.fail(
            f"this test wrote {contents} into the repo's own state/ directory — "
            "pass the script's state/history path under tmp_path instead of "
            "letting the cwd-relative default apply"
        )
