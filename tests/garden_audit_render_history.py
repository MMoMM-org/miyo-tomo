#!/usr/bin/env python3
# version: 0.1.0
"""garden_audit_render_history.py — old versions of tomo/scripts/garden-audit-render.py for the byte-identity tests.

The CON-3 (spec 033) and CON-7 (spec 032) tests render one document through an earlier renderer and the current
one and compare the blocks that must not change. They used to read the earlier renderer with `git show <commit>:`,
but those commits lived on feature branches that were squash-merged and deleted, so a clone does not hold them and
the tests broke. The three versions are frozen as fixtures under tests/fixtures/garden-audit-render-history/, one
file per commit, each byte-identical to the blob GitHub serves for that commit (README there). Not named `test_*`,
so pytest does not collect it; never a production code path.
"""
from __future__ import annotations

from pathlib import Path

HISTORY_DIR = Path(__file__).resolve().parent / "fixtures" / "garden-audit-render-history"


def old_renderer_source(commit: str) -> str:
    """The source of garden-audit-render.py as it stood at `commit` (a short id the fixtures are named by)."""
    return (HISTORY_DIR / f"garden-audit-render.{commit}.py.txt").read_text(encoding="utf-8")
