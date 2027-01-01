#!/usr/bin/env python3
# version: 0.1.0
"""test_hashi_rendered_page.py — a page Hashi saved is a summary, so the JSON beside it counts (miyo-tomo-hashi#255).

Hashi 0.37.0 marks such a page with `tomo-hashi-rendered: true`. Saved without a change, the JSON equals the one Tomo
wrote, and Tomo used to read the summary: every decision was lost. Runs the real scripts; only Kado is a fake. All data
is synthetic.
"""
from __future__ import annotations

import json
import subprocess
import sys

import pytest

import test_inbox_triage_wire_cache as triage_kit
import test_suggestion_parser_json_precedence as parser_kit
from lib.hashi_page import rendered_by_hashi
from lib.kado_client import KadoNotFoundError

MARK = "tomo-hashi-rendered: true"


def _page(mark: str | None = MARK, eol: str = "\n") -> str:
    """What Hashi's `composeCourtesyMarkdown` writes for the document of `parser_kit`."""
    lines = ["---", "type: tomo-suggestions", "run_id: 2026-07-03-1000-prec", *([mark] if mark else []), "---", "",
             "# Inbox Suggestions — 2026-07-03-1000-prec", "", "- [x] Approved", "", "## Summary", "", "- Suggestions: 1 (1 approve / 0 skip)",
             "", "## Suggestions", "", "- S01 · My Note · approve · MOCs: (none selected)", ""]
    return eol.join(lines)


@pytest.mark.parametrize("page,expected", [
    (_page(), True), (_page(eol="\r\n"), True), (_page('tomo-hashi-rendered: "true"'), True), (_page("tomo-hashi-rendered:  True "), True),
    (_page(None), False), (_page("tomo-hashi-rendered: false"), False), (_page("tomo-hashi-rendered: true-ish"), False),
    (_page("tomo:\n  tomo-hashi-rendered: true"), False), (_page(None) + MARK, False), (MARK, False), (f"---\n{MARK}\n", False), ("", False)])
def test_the_mark_is_read_from_the_properties_only(page, expected):
    assert rendered_by_hashi(page) is expected


def _parse(tmp_path, page: str, wire: dict, *more: str) -> tuple[dict, str]:
    (tmp_path / "p.md").write_text(page, encoding="utf-8")
    (tmp_path / "p.json").write_text(json.dumps(wire), encoding="utf-8")
    done = subprocess.run([sys.executable, str(parser_kit.PARSER), "--file", "p.md", "--suggestions-json", "p.json", *more],
                          capture_output=True, text=True, check=True, cwd=tmp_path)
    return json.loads(done.stdout), done.stderr


def test_a_page_saved_without_a_change_keeps_every_decision(tmp_path):
    wire = parser_kit._MOD.build_wire_payload(parser_kit._doc())
    approved = [s["item_key"] for s in wire["suggestions"] if s["decision"] == "approve"]
    out, err = _parse(tmp_path, _page(), wire)
    assert approved and [i["item_key"] for i in out["confirmed_items"]] == approved
    assert "JSON-only path" in err
    # An older Hashi sets no mark. Its page is read as before.
    assert _parse(tmp_path, _page(None), wire)[0]["confirmed_items"] == []


def test_two_pages_saved_without_a_change_are_merged_from_their_json(tmp_path):
    wire = parser_kit._MOD.build_wire_payload(parser_kit._doc())
    (tmp_path / "f.json").write_text(json.dumps(wire), encoding="utf-8")
    fan = ("--fan-resolve-file", "f.md", "--fan-resolve-json", "f.json")
    (tmp_path / "f.md").write_text(_page(), encoding="utf-8")
    out, err = _parse(tmp_path, _page(), wire, *fan)
    assert "both wires edited" in err and [i["id"] for i in out["confirmed_items"]] == ["F-S01"]
    (tmp_path / "f.md").write_text(_page(None), encoding="utf-8")
    assert "only ONE edited wire" in _parse(tmp_path, _page(), wire, *fan)[1]


def _wire() -> dict:
    wire = parser_kit._MOD.build_wire_payload(parser_kit._doc())
    wire["suggestions"][0].update(suppressed=True, force_atomic=True)
    wire["emit_digest"] = parser_kit._MOD.compute_payload_digest(wire)
    return wire


def _triage(tmp_path, page: str, wire: bytes | None, doc_type: str = "suggestions", forced: bool = False) -> dict:
    client = triage_kit._FakeClient(note_body=page, wire_bytes=wire, wire_error=None if wire else KadoNotFoundError("gone"))
    hit = {"path": triage_kit.DOC_PATH, "modified": 1, "frontmatter": {"tomo": {"doc_type": doc_type}}}
    found = triage_kit._triage.read_approval_state(client, [] if forced else [hit], [], str(tmp_path),
                                                   **({"force_pass2": True, "terminal_approved_hits": [hit]} if forced else {}))
    return dict(zip(triage_kit._STATE_KEYS, found))


def test_triage_reads_a_saved_page_from_its_json(tmp_path):
    wire = json.dumps(_wire()).encode()
    assert len(_triage(tmp_path, _page(), wire)["force_atomic_items"]) == 1
    assert _triage(tmp_path, _page(None), wire)["force_atomic_items"] == []


@pytest.mark.parametrize("forced", [False, True])
@pytest.mark.parametrize("doc_type,bucket", [("suggestions", "approved_suggestions"), ("suggestions-fan", "approved_fan")])
@pytest.mark.parametrize("wire", [None, b"{ no json", b'{"schema_version": "1"}'])
def test_a_saved_page_without_usable_json_is_reported_and_left_alone(tmp_path, wire, doc_type, bucket, forced, capsys):
    state = _triage(tmp_path, _page(), wire, doc_type, forced)
    assert state[bucket] == [] and [d["type"] for d in state["drift_indicators"]] == ["wire_sibling_unreadable"]
    assert "Hashi saved this page" in capsys.readouterr().err
    # Without the mark the page is Tomo's own and can be read alone.
    state = _triage(tmp_path, _page(None), wire, doc_type, forced)
    assert len(state[bucket]) == 1 and state["drift_indicators"] == []


@pytest.mark.parametrize("doc_type,bucket", [("suggestions", "approved_suggestions"), ("suggestions-fan", "approved_fan")])
def test_a_forced_run_hands_over_the_json_of_both_kinds(tmp_path, doc_type, bucket):
    state = _triage(tmp_path, _page(), json.dumps(_wire()).encode(), doc_type, forced=True)
    assert state[bucket][0]["wire_cache_path"]
