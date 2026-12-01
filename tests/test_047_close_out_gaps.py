#!/usr/bin/env python3
# version: 0.1.0
"""test_047_close_out_gaps.py — criterion parts of spec 047 that no test could fail before the close-out
(spec 047 T9.4; PRD F7-AC5).

The close-out trace (docs/XDD/specs/047-review-chunked-read/close-out.md §3) found two such parts:

- F1-AC3 "a matter found on two days that lie in different weeks of the period counts as a recurring theme; the
  two-day rule applies over the whole period, not per week": the document check's two-day rule
  (`lib/review_doc.py`, `theme-needs-two-days`) was tested on days of one week only. Pinned here on the new flow:
  a month theme on 2026-03-01 (unit 2026-W09) and 2026-03-23 (unit 2026-W13), condensed in two digests, is
  written as a theme, not rejected.

- F7-AC5 "any step other than the read has no access to Kado of its own; nothing but the document write
  writes to the inbox": `review-digest.py plan` and `check` run between the read and the write, and no test
  counted their Kado calls. The e2e failure tests assert `vault.recorded == []` after a `check` stop, which
  catches a write but not a read. Pinned here twice: at run time over the e2e walk (no call, no event and no
  write through the walk's client while `plan` and `check` run, also a second time on a condensed stage; then
  `write` writes the review document and nothing else), and in the source (`review-digest.py` names no Kado
  client, module or tool). `lib.kado_client` is still imported transitively (through `lib.review_doc` →
  `lib.review_period`); the script never builds a client from it.

All data is synthetic (the privacy fixture's vault through tests/review_e2e_walk.py).
"""
from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
if str(TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(TESTS_DIR))

from review_e2e_walk import MONTH, MONTH_DOC, MONTH_PERIOD, MONTH_STEM, SCRIPTS_DIR  # noqa: E402
from review_privacy_fixture import PRP, propose_from_inputs, proposals  # noqa: E402
from test_047_baseline_e2e import make_walk  # noqa: E402
from test_047_e2e_failures import MONTH_CASE, check, plan  # noqa: E402

__all__ = ["make_walk"]                            # the baseline's walk fixture, used by name


def test_a_theme_on_two_days_in_different_weeks_of_a_month_is_written_as_a_theme(make_walk):
    """F1-AC3: the two-day rule counts the days of the whole period, never the days of one week."""
    w = make_walk(MONTH_CASE)
    assert w.read(MONTH_PERIOD, MONTH)["status"] == "ok"
    assert w.condense(MONTH_STEM)["ready"] is True
    weeks = json.loads((w.stage(MONTH_STEM) / "weeks.json").read_text(encoding="utf-8"))["units"]
    unit_of = {day: u["unit"] for u in weeks for day in u["days"]}
    assert (unit_of["2026-03-01"], unit_of["2026-03-23"]) == ("2026-W09", "2026-W13")
    props = proposals(MONTH)
    props["groups"]["themes"] = [{"text": f"across weeks {PRP}", "sources": ["2026-03-01", "2026-03-23"]}]
    out = w.write(MONTH_STEM, MONTH, props, condense=False)
    assert out["status"] == "written" and out["rejected"] == [], out
    assert f"across weeks {PRP} ([[2026-03-01]], [[2026-03-23]])" in w.doc(MONTH_DOC)


def test_plan_and_check_make_no_kado_call_and_only_write_writes_the_document(make_walk):
    """F7-AC5: between the read and the write no step reaches Kado; the write writes the document alone."""
    w = make_walk(MONTH_CASE)
    assert w.read(MONTH_PERIOD, MONTH)["status"] == "ok"
    calls, events = w.vault.call_count, len(w.vault.events)
    assert w.vault.recorded == [], "the read writes nothing"
    answer = w.condense(MONTH_STEM, carry=1)              # plan, the agents' files, check
    assert answer["status"] == "ok" and answer["ready"] is True, answer
    assert plan(w, MONTH_STEM)["rounds"] == []            # again, on a condensed stage
    assert check(w, MONTH_STEM)["ready"] is True
    assert (w.vault.call_count, w.vault.events[events:], w.vault.recorded) == (calls, [], []), \
        "plan and check reach Kado"
    out = w.write(MONTH_STEM, MONTH, condense=False, carry=1, proposer=propose_from_inputs)
    assert out["status"] == "written", out
    assert sorted(set(w.vault.recorded)) == [MONTH_DOC], w.vault.recorded


def test_the_digest_script_names_no_kado_client_module_or_tool():
    """F7-AC5: `review-digest.py` imports and names nothing of Kado; its only inputs are stage files."""
    tree = ast.parse((SCRIPTS_DIR / "review-digest.py").read_text(encoding="utf-8"))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            names.add(node.id)
        elif isinstance(node, ast.Attribute):
            names.add(node.attr)
        elif isinstance(node, ast.alias):
            names.add(node.name)
        elif isinstance(node, ast.ImportFrom):
            names.add(node.module or "")
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value.startswith("kado-"):
            names.add(node.value)
    assert sorted(n for n in names if "kado" in n.lower() or "mcp" in n.lower()) == []
