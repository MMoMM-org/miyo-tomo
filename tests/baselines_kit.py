#!/usr/bin/env python3
"""baselines_kit.py: "Pass 1 read every source" for the tests that drive Pass 2 (spec 052 T2.3).

Tomo deletes no source without a recorded baseline. A test about another reason for or against a deletion
calls this, so that the missing record does not answer first. Not named `test_*`: pytest does not collect it.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tomo" / "scripts"))

from lib import source_baselines  # noqa: E402

BASELINE = "0" * 64


def every_source_has_a_baseline(monkeypatch) -> None:
    monkeypatch.setattr(source_baselines, "lookup", lambda _registry, _path, _run_ids: BASELINE)
