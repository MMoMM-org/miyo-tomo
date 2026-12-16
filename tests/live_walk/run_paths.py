#!/usr/bin/env python3
# version: 0.1.0
"""run_paths.py — prints live_walk_install.Paths(root, name) as JSON for the Node cross-check.

Why this file exists: tests/live_walk/run-paths.test.mjs compares the run paths
the Node runner expects (environment.mjs `runPaths`) with the ones the Python
installer really answers with; this prints Python's side from the real class.
Nothing is read or written: the paths need not exist.

Usage: ./venv/bin/python tests/live_walk/run_paths.py <root> <name>
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "lib"))

from live_walk_install import Paths  # noqa: E402

paths = Paths(Path(sys.argv[1]), sys.argv[2])
print(json.dumps({
    "vault": str(paths.vault),
    "instance": str(paths.instance),
    "home": str(paths.home),
    "config_file": str(paths.config_file),
}))
