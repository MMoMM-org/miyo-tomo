#!/usr/bin/env python3
# version: 0.1.0
"""test_amend_instructions.py — amend-instructions.py `new` and `drafts` (spec 051 T2.1).

Runs in tmp_path against tests/note_fake_vault.NoteFakeVault; never a live vault.

Covers:
- in-inbox, anchor-templater and replace-unavailable before any Kado call
- unreadable for NOT_FOUND and a FORBIDDEN tool error; exit 1 for transport,
  auth, rate limit, budget, conflict and an unconfigured Kado
- usage errors (non-.md / absolute / hidden target, placement on a replace)
- CRLF located like LF; anchor-missing + headings, anchor-duplicate +
  occurrences, marked-section (start and end marker, both kinds)
- ok: meta.json with both SHA-256 values, section.md = section plus neighbours
- no stage and no inbox write after any refusal; exactly one Kado call per new
- drafts lists amend stages only (never /note stages), stale meta as stale
- amend_target.section_context directly
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent
SCRIPTS_DIR = TESTS_DIR.parent / "tomo" / "scripts"
SCHEMAS_DIR = TESTS_DIR.parent / "tomo" / "schemas"
SCRIPT_PATH = SCRIPTS_DIR / "amend-instructions.py"
sys.path.insert(0, str(SCRIPTS_DIR))
sys.path.insert(0, str(TESTS_DIR))

from lib import amend_meta, amend_target, hashi_anchor, kado_client  # noqa: E402
from lib.kado_client import (  # noqa: E402
    KadoAuthError, KadoBudgetExhausted, KadoConnectionError, KadoRateLimitError,
    KadoToolError,
)
import note_fake_vault as nfv  # noqa: E402
from kado_conflict_payloads import conflict_error  # noqa: E402


def _load():
    spec = importlib.util.spec_from_file_location("amend_instructions", SCRIPT_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ai = _load()

MARKER = "AMEND-PRIVATE-MARKER-9c1e"
TARGET = "Atlas/Books/Ikigai.md"
ANCHOR = "Hintergrund: Ikigai"
INBOX = "100 Inbox/"
NOTE = f"""---
title: Ikigai
# not a heading
---
# Ikigai

Intro text {MARKER}.

## Zusammenfassung
Summary body.

## Hintergrund: Ikigai
Background body.

### Diagramm
Diagram body.

## Kritik
Critique body.

## Quellen
Sources body.
"""
CONTEXT = ("## Zusammenfassung\nSummary body.\n\n## Hintergrund: Ikigai\nBackground body.\n\n"
           "### Diagramm\nDiagram body.\n\n## Kritik\nCritique body.\n\n")
CONFIG = 'profile: "miyo"\nconcepts:\n  inbox: "100 Inbox/"\n'
ALL_PROBLEMS = ("in-inbox", "unreadable", "anchor-missing", "anchor-duplicate",
                "anchor-templater", "marked-section", "replace-unavailable")


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@pytest.fixture
def inst(tmp_path, monkeypatch):
    """An instance root with a vault-config."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "vault-config.yaml").write_text(CONFIG, encoding="utf-8")
    return tmp_path


@pytest.fixture
def vault(inst, monkeypatch):
    """A fake vault holding the target; amend-instructions.py talks only to it."""
    fake = nfv.NoteFakeVault({TARGET: NOTE})
    monkeypatch.setattr(ai, "KadoClient", fake)
    return fake


@pytest.fixture
def v5_schema(tmp_path, monkeypatch):
    """A schema dir whose replace_section declares expected_section_sha256 (Phase 3's wire)."""
    schema = json.loads((SCHEMAS_DIR / "instructions.schema.json").read_text(encoding="utf-8"))
    schema["$defs"]["replace_section"]["properties"]["expected_section_sha256"] = {
        "type": "string", "pattern": "^[0-9a-f]{64}$"}
    fixture = tmp_path / "schemas-v5"
    fixture.mkdir()
    (fixture / "instructions.schema.json").write_text(json.dumps(schema), encoding="utf-8")
    monkeypatch.setattr(amend_target, "_schemas_dir", lambda: fixture)
    return fixture


def _run(argv, capsys):
    try:
        rc = ai.main(argv)
    except SystemExit as exc:
        rc = exc.code
    out, err = capsys.readouterr()
    return rc, out, err


def _new(capsys, target=TARGET, anchor=ANCHOR, kind="insert", placement=None):
    argv = ["new", "--target", target, "--anchor", anchor, "--kind", kind]
    if placement is not None:
        argv += ["--placement", placement]
    rc, out, err = _run(argv, capsys)
    return rc, (json.loads(out) if out.strip() else None), err


def _stages(root: Path) -> list[str]:
    stage_root = amend_meta.stage_root(root)
    return sorted(p.name for p in stage_root.iterdir() if p.is_dir()) if stage_root.is_dir() else []


def _assert_clean_stderr(err: str, *texts: str) -> None:
    for text in (MARKER, TARGET, ANCHOR, *texts):
        assert text not in err


# ── pre-read refusals: no Kado call ──────────────────────────────────────


def test_inbox_target_is_refused_before_any_kado_call(inst, vault, capsys):
    rc, out, _ = _new(capsys, target="100 Inbox/Raw.md")
    assert rc == 0
    assert out == {"status": "refused", "problems": ["in-inbox"]}
    assert vault.events == []
    assert _stages(inst) == []


def test_inbox_check_is_case_folded(inst, vault, capsys):
    rc, out, _ = _new(capsys, target="100 inbox/Sub/Raw.md")
    assert out["problems"] == ["in-inbox"] and vault.events == []


def test_templater_anchor_is_refused_before_any_kado_call(inst, vault, capsys):
    rc, out, _ = _new(capsys, anchor="Plan <% tp.date.now() %>")
    assert rc == 0 and out == {"status": "refused", "problems": ["anchor-templater"]}
    assert vault.events == []


def test_replace_is_unavailable_on_the_shipped_schema(inst, vault, capsys):
    """Phase 3 (v5 wire) flips this test: the real schema then declares the fingerprint."""
    rc, out, _ = _new(capsys, kind="replace")
    assert rc == 0 and out == {"status": "refused", "problems": ["replace-unavailable"]}
    assert vault.events == []
    assert _stages(inst) == []


def test_pre_read_problems_are_reported_together(inst, vault, capsys):
    rc, out, _ = _new(capsys, target="100 Inbox/Raw.md", anchor="A <%", kind="replace")
    assert out["problems"] == ["in-inbox", "anchor-templater", "replace-unavailable"]
    assert vault.events == []


def test_replace_available_reads_the_schema_property(v5_schema):
    assert amend_target.replace_available() is True


def test_replace_available_is_false_without_the_property(tmp_path, monkeypatch):
    schema = json.loads((SCHEMAS_DIR / "instructions.schema.json").read_text(encoding="utf-8"))
    schema["$defs"]["replace_section"]["properties"].pop("expected_section_sha256", None)
    (tmp_path / "instructions.schema.json").write_text(json.dumps(schema), encoding="utf-8")
    monkeypatch.setattr(amend_target, "_schemas_dir", lambda: tmp_path)
    assert amend_target.replace_available() is False


def test_missing_schema_exits_2(inst, vault, capsys, tmp_path, monkeypatch):
    monkeypatch.setattr(amend_target, "_schemas_dir", lambda: tmp_path / "nowhere")
    rc, out, err = _new(capsys, kind="replace")
    assert rc == 2 and out is None and vault.events == []
    _assert_clean_stderr(err)


# ── Kado read: unreadable vs exit 1 ──────────────────────────────────────


def test_absent_note_is_unreadable(inst, vault, capsys):
    rc, out, err = _new(capsys, target="Atlas/Gone.md")
    assert rc == 0 and out == {"status": "refused", "problems": ["unreadable"]}
    assert vault.events == [("read_note", "Atlas/Gone.md")]
    assert _stages(inst) == []
    _assert_clean_stderr(err, "Atlas/Gone.md")


def test_forbidden_tool_error_is_unreadable(inst, vault, capsys):
    vault.fail[("read_note", TARGET)] = KadoToolError(
        "kado-read returned an error: FORBIDDEN", code="FORBIDDEN")
    rc, out, _ = _new(capsys)
    assert rc == 0 and out == {"status": "refused", "problems": ["unreadable"]}
    assert _stages(inst) == []


@pytest.mark.parametrize("error", [
    KadoConnectionError("unreachable"),
    KadoAuthError("401"),
    KadoRateLimitError("429 after retries", 429),
    KadoBudgetExhausted("budget"),
    conflict_error("modified-mismatch"),
], ids=["transport", "auth", "rate-limit", "budget", "conflict"])
def test_kado_failure_exits_1_and_writes_nothing(inst, vault, capsys, error):
    vault.fail[("read_note", TARGET)] = error
    rc, out, err = _new(capsys)
    assert rc == 1 and out is None
    assert _stages(inst) == [] and vault.writes == []
    assert type(error).__name__ in err
    _assert_clean_stderr(err)


def test_unconfigured_kado_exits_1(inst, capsys, monkeypatch):
    monkeypatch.setattr(kado_client, "_resolve_config", lambda url, token: (None, None))
    monkeypatch.setattr(ai, "KadoClient", kado_client.KadoClient)
    rc, out, err = _new(capsys)
    assert rc == 1 and out is None and _stages(inst) == []
    _assert_clean_stderr(err)


# ── usage errors: exit 2, no Kado ────────────────────────────────────────


@pytest.mark.parametrize("target", [
    "Atlas/Books/Ikigai.txt", "Atlas/Books/Ikigai", "/Atlas/Ikigai.md",
    "Atlas/../Ikigai.md", ".obsidian/x.md",
])
def test_target_that_is_not_a_relative_note_exits_2(inst, vault, capsys, target):
    rc, out, err = _new(capsys, target=target)
    assert rc == 2 and out is None and vault.events == []
    _assert_clean_stderr(err, target)


def test_placement_on_a_replace_exits_2(inst, vault, capsys, v5_schema):
    rc, out, _ = _new(capsys, kind="replace", placement="inside")
    assert rc == 2 and out is None and vault.events == []


def test_config_without_inbox_exits_2(inst, vault, capsys):
    (inst / "config" / "vault-config.yaml").write_text('profile: "miyo"\n', encoding="utf-8")
    rc, out, _ = _new(capsys)
    assert rc == 2 and out is None and vault.events == []


def test_missing_config_exits_2(inst, vault, capsys):
    (inst / "config" / "vault-config.yaml").unlink()
    rc, out, _ = _new(capsys)
    assert rc == 2 and out is None and vault.events == []


# ── anchor checks ────────────────────────────────────────────────────────


def test_missing_anchor_lists_hashi_headings(inst, vault, capsys):
    note = ("---\n# fm comment\n---\n# Top\n```\n## In Fence\n```\n"
            "> ## Quoted\n## Real ##\n### Deep\n")
    vault.files[TARGET] = note
    rc, out, _ = _new(capsys, anchor="Nope")
    assert rc == 0
    assert out == {"status": "refused", "problems": ["anchor-missing"],
                   "headings": [{"text": "Top", "level": 1}, {"text": "Real ##", "level": 2},
                                {"text": "Deep", "level": 3}]}
    assert _stages(inst) == []


@pytest.mark.parametrize("anchor", ["In Fence", "fm comment", "Quoted"])
def test_hashi_only_lookalikes_are_not_anchors(inst, vault, capsys, anchor):
    vault.files[TARGET] = "---\n# fm comment\n---\n```\n## In Fence\n```\n> ## Quoted\n## Real\n"
    rc, out, _ = _new(capsys, anchor=anchor)
    assert out["problems"] == ["anchor-missing"]


def test_duplicate_anchor_lists_occurrences(inst, vault, capsys):
    vault.files[TARGET] = "## X\na\n### X ##\nb\n"
    rc, out, _ = _new(capsys, anchor="X")
    assert rc == 0
    assert out == {"status": "refused", "problems": ["anchor-duplicate"],
                   "occurrences": [{"text": "X", "level": 2, "line": 1},
                                   {"text": "X ##", "level": 3, "line": 3}]}
    assert _stages(inst) == []


@pytest.mark.parametrize("marker", ["%% tomo:review-week start %%", "%% /tomo:review-week %%",
                                    "%% tomo-callout %%"])
@pytest.mark.parametrize("kind", ["insert", "replace"])
def test_marked_section_is_refused(inst, vault, capsys, v5_schema, marker, kind):
    vault.files[TARGET] = f"## R\nx\n{marker}\ny\n## S\nz\n"
    rc, out, _ = _new(capsys, anchor="R", kind=kind)
    assert rc == 0 and out == {"status": "refused", "problems": ["marked-section"]}
    assert _stages(inst) == []


def test_marker_in_another_section_does_not_refuse(inst, vault, capsys):
    vault.files[TARGET] = "## R\nx\n## S\n%% tomo:review %%\n"
    rc, out, _ = _new(capsys, anchor="R")
    assert out["status"] == "ok"


def test_crlf_note_is_located_like_its_lf_twin(inst, vault, capsys):
    rc, lf, _ = _new(capsys)
    lf_meta = amend_meta.read_meta(amend_meta.stage_dir(inst, lf["stem"]))
    lf_section = (amend_meta.stage_dir(inst, lf["stem"]) / "section.md").read_text(encoding="utf-8")
    crlf = NOTE.replace("\n", "\r\n")
    vault.files[TARGET] = crlf
    rc, cr, _ = _new(capsys)
    assert rc == 0 and cr["status"] == "ok" and cr["stem"] != lf["stem"]
    cr_meta = amend_meta.read_meta(amend_meta.stage_dir(inst, cr["stem"]))
    cr_section = (amend_meta.stage_dir(inst, cr["stem"]) / "section.md").read_text(encoding="utf-8")
    assert (cr["anchor"], cr["level"]) == (lf["anchor"], lf["level"]) == (ANCHOR, 2)
    assert cr_meta.section_sha256 == lf_meta.section_sha256
    assert cr_section == lf_section == CONTEXT
    assert cr_meta.note_sha256 == _sha(crlf) != lf_meta.note_sha256


# ── ok ───────────────────────────────────────────────────────────────────


def test_ok_writes_meta_and_section_with_one_kado_call(inst, vault, capsys):
    rc, out, err = _new(capsys)
    assert rc == 0
    stage = amend_meta.stage_dir(inst, out["stem"])
    assert out == {"status": "ok", "stem": out["stem"], "target": TARGET, "anchor": ANCHOR,
                   "level": 2, "kind": "insert", "placement": "inside",
                   "section_file": str(Path("tomo-tmp") / "amend" / out["stem"] / "section.md")}
    assert vault.events == [("read_note", TARGET)]
    assert vault.writes == []
    meta = amend_meta.read_meta(stage)
    heading = hashi_anchor.locate(NOTE, ANCHOR).heading
    assert meta.note_sha256 == _sha(NOTE)
    assert meta.section_sha256 == hashi_anchor.section_fingerprint(NOTE, heading)
    assert (meta.target, meta.anchor, meta.anchor_level, meta.kind, meta.placement) == (
        TARGET, ANCHOR, 2, "insert", "inside")
    assert (meta.inbox, meta.profile, meta.note_modified) == (INBOX, "miyo", 1)
    assert meta.steps_done == [] and meta.failed_step == ""
    assert sorted(p.name for p in stage.iterdir()) == ["meta.json", "section.md"]
    assert err == ""


def test_section_file_is_section_plus_neighbours_never_the_full_note(inst, vault, capsys):
    rc, out, _ = _new(capsys)
    section = (inst / out["section_file"]).read_text(encoding="utf-8")
    assert section == CONTEXT
    assert section != NOTE
    for absent in ("title: Ikigai", MARKER, "Sources body.", "# Ikigai\n"):
        assert absent not in section


def test_meta_json_holds_no_note_text(inst, vault, capsys):
    rc, out, _ = _new(capsys)
    raw = (amend_meta.stage_dir(inst, out["stem"]) / "meta.json").read_text(encoding="utf-8")
    for text in (MARKER, "Background body.", "Summary body."):
        assert text not in raw


def test_before_placement_is_kept(inst, vault, capsys):
    rc, out, _ = _new(capsys, placement="before")
    assert out["placement"] == "before"
    assert amend_meta.read_meta(amend_meta.stage_dir(inst, out["stem"])).placement == "before"


def test_anchor_is_the_notes_hashi_text(inst, vault, capsys):
    vault.files[TARGET] = "# T\n## Plan ##\nbody\n"
    rc, out, _ = _new(capsys, anchor="Plan")
    assert out["status"] == "ok" and out["anchor"] == "Plan ##"


def test_replace_ok_with_the_fingerprint_wire(inst, vault, capsys, v5_schema):
    rc, out, _ = _new(capsys, kind="replace")
    assert rc == 0 and out["status"] == "ok"
    assert out["kind"] == "replace" and out["placement"] is None
    meta = amend_meta.read_meta(amend_meta.stage_dir(inst, out["stem"]))
    assert meta.kind == "replace" and meta.placement is None
    assert vault.events == [("read_note", TARGET)]


def test_one_kado_call_on_an_anchor_refusal(inst, vault, capsys):
    rc, out, _ = _new(capsys, anchor="Nope")
    assert out["problems"] == ["anchor-missing"]
    assert vault.events == [("read_note", TARGET)]


@pytest.mark.parametrize("problem", ALL_PROBLEMS)
def test_no_stage_and_no_inbox_write_after_any_refusal(inst, vault, capsys, problem):
    args = {"target": TARGET, "anchor": ANCHOR, "kind": "insert"}
    if problem == "in-inbox":
        args["target"] = "100 Inbox/Raw.md"
    elif problem == "unreadable":
        args["target"] = "Atlas/Gone.md"
    elif problem == "anchor-missing":
        args["anchor"] = "Nope"
    elif problem == "anchor-duplicate":
        vault.files[TARGET] = "## X\n## X\n"
        args["anchor"] = "X"
    elif problem == "anchor-templater":
        args["anchor"] = "<% x %>"
    elif problem == "marked-section":
        vault.files[TARGET] = "## R\n%% tomo:r %%\n"
        args["anchor"] = "R"
    else:
        args["kind"] = "replace"
    rc, out, _ = _new(capsys, **args)
    assert rc == 0 and out["status"] == "refused" and out["problems"] == [problem]
    assert _stages(inst) == []
    assert vault.writes == []
    assert not any(method.startswith("write") for method, _ in vault.events)


def test_stage_write_failure_removes_the_stage_and_exits_2(inst, vault, capsys, monkeypatch):
    def fail(*_a, **_k):
        raise OSError("disk full")

    monkeypatch.setattr(ai, "write_meta", fail)
    rc, out, err = _new(capsys)
    assert rc == 2 and out is None
    assert _stages(inst) == []
    _assert_clean_stderr(err)


def test_new_and_drafts_remove_a_stale_view(inst, vault, capsys):
    view = amend_meta.stage_root(inst) / "view.md"
    for argv in (["drafts"], ["new", "--target", TARGET, "--anchor", "Nope", "--kind", "insert"]):
        view.parent.mkdir(parents=True, exist_ok=True)
        view.write_text("old view", encoding="utf-8")
        _run(argv, capsys)
        assert not view.exists()


# ── drafts ───────────────────────────────────────────────────────────────


def test_drafts_empty(inst, capsys):
    rc, out, _ = _run(["drafts"], capsys)
    assert rc == 0 and json.loads(out) == {"status": "ok", "drafts": [], "stale": []}


def test_drafts_lists_amend_stages_never_note_stages(inst, vault, capsys):
    _, first, _ = _new(capsys)
    vault.files["Atlas/Other.md"] = "## Notes\nx\n"
    _, second, _ = _new(capsys, target="Atlas/Other.md", anchor="Notes", placement="before")
    note_stage = inst / "tomo-tmp" / "note" / "2026-12-22_090000"
    note_stage.mkdir(parents=True)
    (note_stage / "meta.json").write_text("{}", encoding="utf-8")
    stale = amend_meta.stage_root(inst) / "2026-12-22_080000"
    stale.mkdir()
    (stale / "meta.json").write_text("{", encoding="utf-8")

    rc, out, _ = _run(["drafts"], capsys)
    listing = json.loads(out)
    assert rc == 0 and listing["status"] == "ok"
    assert listing["stale"] == ["2026-12-22_080000"]
    assert [d["stem"] for d in listing["drafts"]] == sorted([first["stem"], second["stem"]])
    by_stem = {d["stem"]: d for d in listing["drafts"]}
    one = by_stem[first["stem"]]
    assert set(one) == {"stem", "target", "anchor", "kind", "created",
                        "steps_done", "failed_step", "frozen"}
    assert (one["target"], one["anchor"], one["kind"], one["steps_done"], one["frozen"]) == (
        TARGET, ANCHOR, "insert", [], False)
    assert one["created"].endswith("Z")
    assert by_stem[second["stem"]]["target"] == "Atlas/Other.md"
    assert "2026-12-22_090000" not in out


def test_drafts_reports_a_frozen_stage(inst, vault, capsys):
    _, out, _ = _new(capsys)
    stage = amend_meta.stage_dir(inst, out["stem"])
    meta = amend_meta.read_meta(stage)
    meta.steps_done = ["instructions_json"]
    amend_meta.write_meta(stage, meta)
    _, listing, _ = _run(["drafts"], capsys)
    draft = json.loads(listing)["drafts"][0]
    assert draft["frozen"] is True and draft["steps_done"] == ["instructions_json"]


# ── amend_target.section_context ─────────────────────────────────────────


def _context(text: str, anchor: str) -> str:
    return amend_target.section_context(text, hashi_anchor.locate(text, anchor).heading)


def test_context_without_a_previous_heading_starts_at_the_anchor():
    assert _context("pre\n## A\na\n## B\nb\n## C\nc\n", "A") == "## A\na\n## B\nb\n"


def test_context_without_a_next_heading_ends_at_the_section_end():
    assert _context("## A\na\n## B\nb\n", "B") == "## A\na\n## B\nb\n"


def test_context_of_a_subsection_takes_its_parent_and_next_block():
    text = "# T\n## A\nintro\n### A1\nx\n### A2\ny\n## B\nb\n"
    assert _context(text, "A1") == "## A\nintro\n### A1\nx\n### A2\ny\n"


def test_context_never_includes_frontmatter():
    text = "---\nsecret: 1\n---\n## A\na\n## B\nb\n"
    assert "secret" not in _context(text, "A")


def test_context_drops_carriage_returns():
    assert _context("## A\r\na\r\n## B\r\nb\r\n", "A") == "## A\na\n## B\nb\n"


def test_script_is_within_the_size_cap():
    assert len(SCRIPT_PATH.read_text(encoding="utf-8").splitlines()) <= 400
