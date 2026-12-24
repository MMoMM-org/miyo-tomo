#!/usr/bin/env python3
# version: 0.3.3
"""test_amend_instructions.py — amend-instructions.py subcommands (spec 051 T2.1, T2.2, T3.4).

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
- stage: each finding refused with no view, no Kado call, placement rules,
  frozen refused; every subcommand removes view.md and a leftover /note
  view.md; a resumed stage writes the amend view again
- deliver: re-read (unreadable, changed, also when frozen), the full-note
  draft check, json then md at the inbox top level, stop on failure, resume
  without a second write (also after a kill), payloads.json once frozen,
  identical text done, exists exit 3 with frozen, --restem (moved only after
  the re-read and checks pass; failed and exists name the stem) and its refusal,
  kado_config, at most 5 Kado calls (6 per amend), contract-only fields
- deliver: changed and refused carry frozen and stem; a stage left by a
  failed removal still answers delivered, and a re-deliver writes nothing
- drafts: two kept drafts on one note under different headings
- drop: removed, steps_done, landed; unknown and stale stems
- amend_meta.step_targets and restem_stage
- replace on the shipped v5 wire: available, and the delivered set validates
  against both schemas and passes the dry-run CLI; a pre-v5 wire refuses it
- T4.6: stage records the draft's hash; an unfrozen deliver refuses a changed
  or never-staged draft.md (draft-changed) before any Kado call; a frozen one
  delivers payloads.json; kado_config keeps an upload in flight frozen
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import jsonschema
import pytest

TESTS_DIR = Path(__file__).resolve().parent
SCRIPTS_DIR = TESTS_DIR.parent / "tomo" / "scripts"
SCHEMAS_DIR = TESTS_DIR.parent / "tomo" / "schemas"
SCRIPT_PATH = SCRIPTS_DIR / "amend-instructions.py"
sys.path.insert(0, str(SCRIPTS_DIR))
sys.path.insert(0, str(TESTS_DIR))

from lib import amend_meta, amend_target, hashi_anchor, kado_client, note_meta  # noqa: E402
from lib.kado_client import (  # noqa: E402
    KadoAuthError, KadoBudgetExhausted, KadoConnectionError, KadoRateLimitError,
    KadoToolError,
)
import note_fake_vault as nfv  # noqa: E402
from kado_conflict_payloads import conflict_error  # noqa: E402
from wire_v5_fixture import FIELD, redirect_to_pre_v5_wire  # noqa: E402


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
def v4_schema(tmp_path, monkeypatch):
    """The wire before v5: replace_section lacks the section fingerprint."""
    return redirect_to_pre_v5_wire(monkeypatch, tmp_path)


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


def test_replace_is_unavailable_without_the_fingerprint(inst, vault, capsys, v4_schema):
    """A wire without the fingerprint (before v5) refuses a replace before any Kado call."""
    rc, out, _ = _new(capsys, kind="replace")
    assert rc == 0 and out == {"status": "refused", "problems": ["replace-unavailable"]}
    assert vault.events == []
    assert _stages(inst) == []


def test_pre_read_problems_are_reported_together(inst, vault, capsys, v4_schema):
    rc, out, _ = _new(capsys, target="100 Inbox/Raw.md", anchor="A <%", kind="replace")
    assert out["problems"] == ["in-inbox", "anchor-templater", "replace-unavailable"]
    assert vault.events == []


def test_replace_is_available_on_the_shipped_wire():
    assert amend_target.replace_available() is True


def test_replace_available_is_false_without_the_property(v4_schema):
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


def test_placement_on_a_replace_exits_2(inst, vault, capsys):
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
def test_marked_section_is_refused(inst, vault, capsys, marker, kind):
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


def test_replace_ok_with_the_fingerprint_wire(inst, vault, capsys):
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
def test_no_stage_and_no_inbox_write_after_any_refusal(inst, vault, capsys, problem, request):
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
        request.getfixturevalue("v4_schema")
        args["kind"] = "replace"
    rc, out, _ = _new(capsys, **args)
    assert rc == 0 and out["status"] == "refused" and out["problems"] == [problem]
    assert _stages(inst) == []
    assert vault.writes == []
    assert not any(method.startswith("write") for method, _ in vault.events)


def test_stage_write_failure_removes_the_stage_and_exits_2(inst, vault, capsys, monkeypatch):
    def fail(*_a, **_k):
        raise OSError("disk full")

    monkeypatch.setattr(amend_meta, "write_meta", fail)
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


# ── stage, deliver, drop (T2.2) ──────────────────────────────────────────

DRAFT = "Origin of the diagram, first told in 2010.\n"
FINDING_DRAFTS = {
    "blank": "   \n",
    "already-present": "Background body.\n",
    "heading-level": "## Too high\ntext\n",
    "open-fence": "```\ncode\n",
    "templater": "Date <% tp.date.now() %>\n",
}
KEYS_BY_STATUS = {
    "delivered": {"status", "instructions_json", "instructions_md", "target", "anchor"},
    "failed": {"status", "step", "stem"},
    "exists": {"status", "step", "exists_path", "frozen", "stem"},
    "changed": {"status", "frozen", "stem"},
    "unreadable": {"status", "problems", "frozen", "stem"},
    "check": {"status", "check", "target", "anchor", "kind", "placement", "frozen", "stem"},
}


def _paths(stem: str) -> tuple[str, str]:
    return f"{INBOX}{stem}_instructions.json", f"{INBOX}{stem}_instructions.md"


def _calls(vault) -> list[tuple[str, str]]:
    """Kado requests: the fake's path_exists wraps one read, so it is not a request itself."""
    return [e for e in vault.events if e[0] != "path_exists"]


def _drafted(inst, capsys, draft=DRAFT, **new_args) -> tuple[str, Path]:
    """A new draft with draft.md written and its hash recorded as stage records it."""
    _, out, _ = _new(capsys, **new_args)
    stage = amend_meta.stage_dir(inst, out["stem"])
    if draft is not None:
        (stage / "draft.md").write_text(draft, encoding="utf-8")
        meta = amend_meta.read_meta(stage)
        meta.staged_sha256 = note_meta.staged_sha256(draft)
        amend_meta.write_meta(stage, meta)
    return out["stem"], stage


def _cmd(capsys, *argv):
    rc, out, err = _run(list(argv), capsys)
    return rc, (json.loads(out) if out.strip() else None), err


def _deliver(capsys, stem, restem=False):
    return _cmd(capsys, "deliver", "--stem", stem, *(["--restem"] if restem else []))


def _view(inst) -> Path:
    return amend_meta.stage_root(inst) / "view.md"


def _freeze(stage, steps_done=(), failed_step=""):
    meta = amend_meta.read_meta(stage)
    meta.steps_done, meta.failed_step = list(steps_done), failed_step
    amend_meta.write_meta(stage, meta)


@pytest.mark.parametrize("check", sorted(FINDING_DRAFTS))
def test_stage_refuses_each_finding_and_writes_no_view(inst, vault, capsys, check):
    stem, _ = _drafted(inst, capsys, draft=FINDING_DRAFTS[check])
    rc, out, err = _cmd(capsys, "stage", "--stem", stem)
    assert rc == 0 and out["status"] == "refused"
    assert out["check"]["ok"] is False
    assert check in [f["check"] for f in out["check"]["findings"]]
    assert all(f["status"] == "FAIL" for f in out["check"]["findings"])
    assert (out["target"], out["anchor"], out["kind"], out["placement"]) == (
        TARGET, ANCHOR, "insert", "inside")
    assert not _view(inst).exists()
    _assert_clean_stderr(err)


def test_stage_without_a_draft_is_blank(inst, vault, capsys):
    stem, _ = _drafted(inst, capsys, draft=None)
    rc, out, _ = _cmd(capsys, "stage", "--stem", stem)
    assert rc == 0 and out["status"] == "refused"
    assert [f["check"] for f in out["check"]["findings"]] == ["blank"]
    assert not _view(inst).exists()


def test_stage_clean_draft_writes_the_view_without_kado(inst, vault, capsys):
    stem, _ = _drafted(inst, capsys)
    before = list(vault.events)
    rc, out, _ = _cmd(capsys, "stage", "--stem", stem)
    assert rc == 0 and out == {"status": "ok", "check": {"ok": True, "findings": []},
                               "target": TARGET, "anchor": ANCHOR, "kind": "insert",
                               "placement": "inside"}
    assert vault.events == before
    view = _view(inst).read_text(encoding="utf-8")
    assert f"Target: {TARGET}" in view and "+ Origin of the diagram" in view


def test_stage_keeps_a_new_placement(inst, vault, capsys):
    stem, stage = _drafted(inst, capsys)
    rc, out, _ = _cmd(capsys, "stage", "--stem", stem, "--placement", "before")
    assert rc == 0 and out["placement"] == "before"
    assert amend_meta.read_meta(stage).placement == "before"
    assert "above the heading" in _view(inst).read_text(encoding="utf-8")


def test_stage_placement_on_a_replace_exits_2(inst, vault, capsys):
    stem, stage = _drafted(inst, capsys, kind="replace")
    rc, out, err = _cmd(capsys, "stage", "--stem", stem, "--placement", "inside")
    assert rc == 2 and out is None
    assert amend_meta.read_meta(stage).placement is None
    _assert_clean_stderr(err)


def test_stage_on_a_frozen_draft_exits_2(inst, vault, capsys):
    stem, stage = _drafted(inst, capsys)
    _freeze(stage, steps_done=["instructions_json"])
    rc, out, err = _cmd(capsys, "stage", "--stem", stem)
    assert rc == 2 and out is None and not _view(inst).exists()
    _assert_clean_stderr(err)


@pytest.mark.parametrize("command", ["stage", "deliver", "drop"])
def test_stage_deliver_and_drop_remove_a_stale_view(inst, vault, capsys, command):
    stem, _ = _drafted(inst, capsys, draft=FINDING_DRAFTS["blank"])
    _view(inst).write_text("old view", encoding="utf-8")
    _cmd(capsys, command, "--stem", stem)
    assert not _view(inst).exists()


def test_deliver_writes_json_then_md_at_the_inbox_top_level(inst, vault, capsys):
    stem, _ = _drafted(inst, capsys)
    _cmd(capsys, "stage", "--stem", stem)
    vault.events.clear()
    rc, out, err = _deliver(capsys, stem)
    json_path, md_path = _paths(stem)
    assert rc == 0 and out == {"status": "delivered", "instructions_json": json_path,
                               "instructions_md": md_path, "target": TARGET, "anchor": ANCHOR}
    assert vault.writes == [json_path, md_path]
    assert _calls(vault) == [("read_note", TARGET), ("read_file", json_path),
                             ("write_file", json_path), ("read_frontmatter", md_path),
                             ("write_note", md_path)]
    doc = json.loads(vault.text(json_path))
    assert doc["actions"][0]["target_path"] == TARGET and doc["md_peer"] == f"{stem}_instructions"
    md_front, _ = nfv.split_frontmatter(vault.text(md_path))
    assert md_front["tomo"]["sources"] == []
    assert vault.text(TARGET) == NOTE
    assert _stages(inst) == []
    _assert_clean_stderr(err, DRAFT.strip())


def test_shipped_replace_set_validates_against_both_schemas_and_dry_runs(inst, vault, capsys,
                                                                       tmp_path):
    """The shipped wire is v5: a delivered replace set is what both schemas and the dry-run accept."""
    stem, stage = _drafted(inst, capsys, kind="replace")
    assert _cmd(capsys, "stage", "--stem", stem)[1]["status"] == "ok"
    read_fingerprint = amend_meta.read_meta(stage).section_sha256
    rc, out, _ = _deliver(capsys, stem)
    assert rc == 0 and out["status"] == "delivered", out
    json_path, _ = _paths(stem)
    doc = json.loads(vault.text(json_path))
    action = doc["actions"][0]
    assert doc["schema_version"] == "5" and action["action"] == "replace_section"
    assert action[FIELD] == read_fingerprint
    for schema in ("instructions.schema.json", "hashi-instructions.schema.json"):
        validator = jsonschema.Draft202012Validator(
            json.loads((SCHEMAS_DIR / schema).read_text(encoding="utf-8")))
        assert [e.message for e in validator.iter_errors(doc)] == [], schema
    wire = tmp_path / "delivered.json"
    wire.write_text(json.dumps(doc), encoding="utf-8")
    dry = subprocess.run([sys.executable, str(SCRIPTS_DIR / "instructions-dryrun.py"), str(wire)],
                         capture_output=True, text=True, check=False)
    assert dry.returncode == 0, dry.stderr


def test_full_amend_costs_at_most_six_kado_calls(inst, vault, capsys):
    stem, _ = _drafted(inst, capsys)
    _cmd(capsys, "stage", "--stem", stem)
    _deliver(capsys, stem)
    assert len(_calls(vault)) <= 6


def test_deliver_on_a_changed_note_writes_nothing(inst, vault, capsys):
    stem, stage = _drafted(inst, capsys)
    vault.files[TARGET] = NOTE.replace("Critique body.", "Critique body, edited.")
    rc, out, err = _deliver(capsys, stem)
    assert rc == 0 and out == {"status": "changed", "frozen": False, "stem": stem}
    assert vault.writes == [] and stage.is_dir()
    assert not (stage / "payloads.json").exists()
    _assert_clean_stderr(err)


@pytest.mark.parametrize("how", ["deleted", "forbidden"])
def test_deliver_on_a_moved_or_deleted_note_is_unreadable(inst, vault, capsys, how):
    stem, stage = _drafted(inst, capsys)
    if how == "deleted":
        del vault.files[TARGET]
    else:
        vault.fail[("read_note", TARGET)] = KadoToolError(
            "kado-read returned an error: FORBIDDEN", code="FORBIDDEN")
    rc, out, err = _deliver(capsys, stem)
    assert rc == 0 and out == {"status": "refused", "problems": ["unreadable"],
                               "frozen": False, "stem": stem}
    assert vault.writes == [] and stage.is_dir()
    assert amend_meta.read_meta(stage).steps_done == []
    _assert_clean_stderr(err)


def test_deliver_refuses_a_draft_present_elsewhere_in_the_note(inst, vault, capsys):
    stem, stage = _drafted(inst, capsys, draft="Sources body.\n")
    _, staged, _ = _cmd(capsys, "stage", "--stem", stem)
    assert staged["status"] == "ok"
    rc, out, _ = _deliver(capsys, stem)
    assert rc == 0 and out["status"] == "refused" and out["check"]["ok"] is False
    assert [f["check"] for f in out["check"]["findings"]] == ["already-present"]
    assert (out["target"], out["anchor"], out["kind"], out["placement"]) == (
        TARGET, ANCHOR, "insert", "inside")
    assert vault.writes == [] and stage.is_dir()


def test_deliver_refuses_a_draft_edited_after_stage(inst, vault, capsys):
    stem, stage = _drafted(inst, capsys)
    _cmd(capsys, "stage", "--stem", stem)
    (stage / "draft.md").write_text("## Too high\n", encoding="utf-8")
    rc, out, _ = _deliver(capsys, stem)
    assert rc == 0 and out["status"] == "refused"
    assert vault.writes == []


def test_failure_at_md_stops_and_keeps_the_stage(inst, vault, capsys):
    stem, stage = _drafted(inst, capsys)
    json_path, md_path = _paths(stem)
    vault.fail[("write_note", md_path)] = KadoConnectionError("unreachable")
    rc, out, err = _deliver(capsys, stem)
    assert rc == 1 and out == {"status": "failed", "step": "instructions_md", "stem": stem}
    meta = amend_meta.read_meta(stage)
    assert meta.steps_done == ["instructions_json"] and meta.failed_step == "instructions_md"
    assert vault.writes == [json_path]
    assert (stage / "payloads.json").is_file()
    _assert_clean_stderr(err, json_path, md_path)


def test_resume_after_a_failure_writes_nothing_twice(inst, vault, capsys):
    stem, stage = _drafted(inst, capsys)
    json_path, md_path = _paths(stem)
    vault.fail[("write_note", md_path)] = KadoConnectionError("unreachable")
    _deliver(capsys, stem)
    del vault.fail[("write_note", md_path)]
    vault.events.clear()
    rc, out, _ = _deliver(capsys, stem)
    assert rc == 0 and out["status"] == "delivered"
    assert vault.writes == [json_path, md_path]
    assert len(_calls(vault)) <= 5
    assert _stages(inst) == []


def test_resume_after_a_kill_between_upload_and_record(inst, vault, capsys, monkeypatch):
    stem, stage = _drafted(inst, capsys)
    json_path, md_path = _paths(stem)
    real = vault.write_file

    def write_then_die(path, data, expected_modified=None):
        real(path, data, expected_modified)
        raise nfv.Killed()

    monkeypatch.setattr(vault, "write_file", write_then_die)
    with pytest.raises(nfv.Killed):
        ai.main(["deliver", "--stem", stem])
    capsys.readouterr()
    meta = amend_meta.read_meta(stage)
    assert meta.steps_done == [] and meta.failed_step == "instructions_json" and meta.frozen()
    monkeypatch.setattr(vault, "write_file", real)
    rc, out, _ = _deliver(capsys, stem)
    assert rc == 0 and out["status"] == "delivered"
    assert vault.writes == [json_path, md_path]


def test_resume_delivers_the_stored_payloads_even_if_the_draft_changed(inst, vault, capsys):
    stem, stage = _drafted(inst, capsys)
    json_path, md_path = _paths(stem)
    vault.fail[("write_note", md_path)] = KadoConnectionError("unreachable")
    _deliver(capsys, stem)
    del vault.fail[("write_note", md_path)]
    (stage / "draft.md").write_text("A different paragraph.\n", encoding="utf-8")
    rc, out, _ = _deliver(capsys, stem)
    assert rc == 0 and out["status"] == "delivered"
    assert "A different paragraph" not in vault.text(md_path)
    assert "Origin of the diagram" in vault.text(md_path)


def test_frozen_draft_without_payloads_exits_2(inst, vault, capsys):
    stem, stage = _drafted(inst, capsys)
    _freeze(stage, steps_done=["instructions_json"])
    rc, out, err = _deliver(capsys, stem)
    assert rc == 2 and out is None and vault.writes == []
    _assert_clean_stderr(err)


def test_frozen_draft_still_answers_changed(inst, vault, capsys):
    stem, stage = _drafted(inst, capsys)
    _, md_path = _paths(stem)
    vault.fail[("write_note", md_path)] = KadoConnectionError("unreachable")
    _deliver(capsys, stem)
    del vault.fail[("write_note", md_path)]
    vault.files[TARGET] = NOTE + "\nAppended.\n"
    rc, out, _ = _deliver(capsys, stem)
    assert rc == 0 and out == {"status": "changed", "frozen": True, "stem": stem}
    assert md_path not in vault.files and stage.is_dir()


def test_identical_files_already_present_count_as_done(inst, vault, capsys):
    stem, _ = _drafted(inst, capsys)
    json_path, md_path = _paths(stem)
    vault.fail[("write_note", md_path)] = KadoConnectionError("unreachable")
    _deliver(capsys, stem)
    del vault.fail[("write_note", md_path)]
    landed = vault.text(json_path)
    vault.writes.clear()
    rc, out, _ = _deliver(capsys, stem)
    assert rc == 0 and out["status"] == "delivered"
    assert vault.writes == [md_path] and vault.text(json_path) == landed


def test_other_text_at_the_name_is_exists_exit_3(inst, vault, capsys):
    stem, stage = _drafted(inst, capsys)
    json_path, _ = _paths(stem)
    vault.files[json_path] = b"{}"
    rc, out, err = _deliver(capsys, stem)
    assert rc == 3 and out == {"status": "exists", "step": "instructions_json",
                               "exists_path": json_path, "frozen": False, "stem": stem}
    assert vault.writes == [] and vault.files[json_path] == b"{}" and stage.is_dir()
    _assert_clean_stderr(err, json_path)


def test_exists_at_md_after_json_landed_is_frozen(inst, vault, capsys):
    stem, _ = _drafted(inst, capsys)
    json_path, md_path = _paths(stem)
    vault.files[md_path] = "someone else's note\n"
    rc, out, _ = _deliver(capsys, stem)
    assert rc == 3 and out == {"status": "exists", "step": "instructions_md",
                               "exists_path": md_path, "frozen": True, "stem": stem}
    assert vault.writes == [json_path]


def test_restem_draws_a_new_stem_and_delivers(inst, vault, capsys):
    stem, stage = _drafted(inst, capsys)
    old_json, _ = _paths(stem)
    vault.files[old_json] = b"{}"
    _deliver(capsys, stem)
    rc, out, _ = _deliver(capsys, stem, restem=True)
    assert rc == 0 and out["status"] == "delivered"
    new_json, new_md = out["instructions_json"], out["instructions_md"]
    assert new_json != old_json and vault.writes == [new_json, new_md]
    new_stem = new_json[len(INBOX):-len("_instructions.json")]
    assert json.loads(vault.text(new_json))["md_peer"] == f"{new_stem}_instructions"
    assert vault.files[old_json] == b"{}"
    assert not stage.exists() and _stages(inst) == []


@pytest.mark.parametrize("frozen_by", ["failed_step", "steps_done"])
def test_restem_on_a_frozen_draft_exits_2(inst, vault, capsys, frozen_by):
    stem, stage = _drafted(inst, capsys)
    if frozen_by == "failed_step":
        _freeze(stage, failed_step="instructions_json")
    else:
        _freeze(stage, steps_done=["instructions_json"])
    events = list(vault.events)
    rc, out, err = _deliver(capsys, stem, restem=True)
    assert rc == 2 and out is None
    assert vault.events == events and vault.writes == []
    assert _stages(inst) == [stem]
    _assert_clean_stderr(err)


def test_unconfigured_kado_fails_at_kado_config(inst, capsys, monkeypatch):
    nfv_vault = nfv.NoteFakeVault({TARGET: NOTE})
    monkeypatch.setattr(ai, "KadoClient", nfv_vault)
    stem, stage = _drafted(inst, capsys)
    monkeypatch.setattr(kado_client, "_resolve_config", lambda url, token: (None, None))
    monkeypatch.setattr(ai, "KadoClient", kado_client.KadoClient)
    rc, out, err = _deliver(capsys, stem)
    assert rc == 1 and out == {"status": "failed", "step": "kado_config", "stem": stem}
    meta = amend_meta.read_meta(stage)
    assert meta.failed_step == "kado_config" and not meta.frozen()
    _assert_clean_stderr(err)


def test_kado_transport_failure_at_the_read_is_exit_1(inst, vault, capsys):
    stem, stage = _drafted(inst, capsys)
    vault.fail[("read_note", TARGET)] = KadoConnectionError("unreachable")
    rc, out, err = _deliver(capsys, stem)
    assert rc == 1 and out is None and vault.writes == [] and stage.is_dir()
    _assert_clean_stderr(err)


@pytest.mark.parametrize("command", ["stage", "deliver"])
def test_unknown_stem_exits_2(inst, vault, capsys, command):
    rc, out, err = _cmd(capsys, command, "--stem", "2026-01-01_000000")
    assert rc == 2 and out is None


def test_drop_reports_steps_done_and_landed(inst, vault, capsys):
    stem, stage = _drafted(inst, capsys)
    json_path, md_path = _paths(stem)
    vault.fail[("write_note", md_path)] = KadoConnectionError("unreachable")
    _deliver(capsys, stem)
    rc, out, err = _cmd(capsys, "drop", "--stem", stem)
    assert rc == 0 and out == {"status": "ok", "removed": True,
                               "steps_done": ["instructions_json"], "landed": [json_path]}
    assert not stage.exists()
    _assert_clean_stderr(err, json_path)


def test_abort_before_deliver_leaves_no_inbox_file(inst, vault, capsys):
    stem, stage = _drafted(inst, capsys)
    _cmd(capsys, "stage", "--stem", stem)
    rc, out, _ = _cmd(capsys, "drop", "--stem", stem)
    assert rc == 0 and out == {"status": "ok", "removed": True, "steps_done": [], "landed": []}
    assert vault.writes == [] and not stage.exists() and _stages(inst) == []


def test_drop_unknown_stem_is_ok_not_removed(inst, capsys):
    rc, out, _ = _cmd(capsys, "drop", "--stem", "2026-01-01_000000")
    assert rc == 0 and out == {"status": "ok", "removed": False, "steps_done": [], "landed": []}


def test_drop_removes_a_stale_stage(inst, capsys):
    stale = amend_meta.stage_root(inst) / "2026-12-22_080000"
    stale.mkdir(parents=True)
    (stale / "meta.json").write_text("{", encoding="utf-8")
    rc, out, _ = _cmd(capsys, "drop", "--stem", "2026-12-22_080000")
    assert rc == 0 and out == {"status": "ok", "removed": True, "steps_done": [], "landed": []}
    assert not stale.exists()


def test_drop_malformed_stem_exits_2(inst, capsys):
    rc, out, _ = _cmd(capsys, "drop", "--stem", "../x")
    assert rc == 2 and out is None


def test_failed_and_exists_carry_only_contract_fields(inst, vault, capsys):
    stem, _ = _drafted(inst, capsys)
    json_path, md_path = _paths(stem)
    vault.fail[("write_note", md_path)] = KadoConnectionError("unreachable")
    _, failed, _ = _deliver(capsys, stem)
    assert set(failed) == KEYS_BY_STATUS["failed"] and failed["stem"] == stem
    del vault.fail[("write_note", md_path)]
    vault.files[md_path] = "someone else's\n"
    _, exists, _ = _deliver(capsys, stem)
    assert set(exists) == KEYS_BY_STATUS["exists"] and exists["stem"] == stem
    del vault.files[md_path]
    _, delivered, _ = _deliver(capsys, stem)
    assert set(delivered) == KEYS_BY_STATUS["delivered"]


def test_changed_and_refused_carry_frozen_and_stem(inst, vault, capsys):
    stem, stage = _drafted(inst, capsys, draft="Sources body.\n")
    _, check, _ = _deliver(capsys, stem)
    assert set(check) == KEYS_BY_STATUS["check"] and check["stem"] == stem
    assert check["frozen"] is False
    vault.files[TARGET] = NOTE + "\nAppended.\n"
    _, changed, _ = _deliver(capsys, stem)
    assert set(changed) == KEYS_BY_STATUS["changed"] and changed["stem"] == stem
    assert changed["frozen"] is False
    del vault.files[TARGET]
    _freeze(stage, failed_step="instructions_json")
    (stage / "payloads.json").write_text(
        json.dumps({"instructions_json": "{}", "instructions_md": "x"}), encoding="utf-8")
    _, unreadable, _ = _deliver(capsys, stem)
    assert set(unreadable) == KEYS_BY_STATUS["unreadable"]
    assert unreadable["frozen"] is True and unreadable["stem"] == stem


def test_amend_meta_step_targets_name_the_inbox_top_level(inst, vault, capsys):
    stem, stage = _drafted(inst, capsys)
    targets = amend_meta.step_targets(amend_meta.read_meta(stage))
    assert targets == dict(zip(amend_meta.AMEND_STEPS, _paths(stem)))


def test_amend_meta_restem_copies_and_drops_payloads(inst, vault, capsys):
    stem, stage = _drafted(inst, capsys)
    (stage / "section.md").write_text("ctx\n", encoding="utf-8")
    (stage / "payloads.json").write_text("{}", encoding="utf-8")
    meta = amend_meta.read_meta(stage)
    new_stem, new_stage = amend_meta.restem_stage(inst, meta)
    assert new_stem != stem and meta.stem == new_stem and not stage.exists()
    assert amend_meta.read_meta(new_stage).stem == new_stem
    assert (new_stage / "draft.md").read_text(encoding="utf-8") == DRAFT
    assert (new_stage / "section.md").read_text(encoding="utf-8") == "ctx\n"
    assert not (new_stage / "payloads.json").exists()


@pytest.mark.parametrize("stop", ["changed", "unreadable", "refused-check", "kado-config"])
def test_restem_that_stops_before_delivery_keeps_the_old_stem(inst, vault, capsys,
                                                              monkeypatch, stop):
    stem, stage = _drafted(inst, capsys)
    if stop == "changed":
        vault.files[TARGET] = NOTE + "\nAppended.\n"
    elif stop == "unreadable":
        del vault.files[TARGET]
    elif stop == "refused-check":
        (stage / "draft.md").write_text("Sources body.\n", encoding="utf-8")
    else:
        monkeypatch.setattr(kado_client, "_resolve_config", lambda url, token: (None, None))
        monkeypatch.setattr(ai, "KadoClient", kado_client.KadoClient)
    _deliver(capsys, stem, restem=True)
    assert _stages(inst) == [stem]
    assert amend_meta.read_meta(stage).stem == stem
    assert (stage / "draft.md").is_file() and (stage / "section.md").is_file()
    assert vault.writes == []


def _restemmed_stop(inst, vault, capsys, monkeypatch, stop):
    """Take the old stem's json name, then deliver --restem into a stop at the new names."""
    stem, stage = _drafted(inst, capsys)
    vault.files[_paths(stem)[0]] = b"{}"
    real = ai.restem_stage

    def restem_then_block(base, meta):
        new_stem, new_stage = real(base, meta)
        json_path, md_path = _paths(new_stem)
        if stop == "failed":
            vault.fail[("write_note", md_path)] = KadoConnectionError("unreachable")
        else:
            vault.files[json_path] = b"{}"
        return new_stem, new_stage

    monkeypatch.setattr(ai, "restem_stage", restem_then_block)
    rc, out, err = _deliver(capsys, stem, restem=True)
    return stem, stage, rc, out, err


def test_restem_then_md_failure_names_the_new_stem_and_resumes(inst, vault, capsys, monkeypatch):
    old, old_stage, rc, out, err = _restemmed_stop(inst, vault, capsys, monkeypatch, "failed")
    assert rc == 1 and out["status"] == "failed" and out["step"] == "instructions_md"
    assert not old_stage.exists() and _stages(inst) == [out["stem"]] and out["stem"] != old
    vault.fail.clear()
    rc, done, _ = _deliver(capsys, out["stem"])
    assert rc == 0 and done["status"] == "delivered"
    assert done["instructions_md"] == _paths(out["stem"])[1] and _stages(inst) == []
    _assert_clean_stderr(err)


def test_restem_then_exists_names_the_new_stem_and_resumes(inst, vault, capsys, monkeypatch):
    old, old_stage, rc, out, _ = _restemmed_stop(inst, vault, capsys, monkeypatch, "exists")
    new_json, _ = _paths(out["stem"])
    assert rc == 3 and out == {"status": "exists", "step": "instructions_json",
                               "exists_path": new_json, "frozen": False, "stem": out["stem"]}
    assert not old_stage.exists() and _stages(inst) == [out["stem"]] and out["stem"] != old
    del vault.files[new_json]
    rc, done, _ = _deliver(capsys, out["stem"])
    assert rc == 0 and done["status"] == "delivered" and done["instructions_json"] == new_json


def test_restem_stage_failure_removes_the_new_stage(inst, vault, capsys, monkeypatch):
    stem, stage = _drafted(inst, capsys)
    meta = amend_meta.read_meta(stage)

    def fail(*_a, **_k):
        raise OSError("disk full")

    monkeypatch.setattr(amend_meta, "write_meta", fail)
    with pytest.raises(OSError):
        amend_meta.restem_stage(inst, meta)
    assert _stages(inst) == [stem] and meta.stem == stem
    assert (stage / "draft.md").is_file() and amend_meta.read_meta(stage).stem == stem


def test_delivered_even_when_the_stage_cannot_be_removed(inst, vault, capsys, monkeypatch):
    stem, stage = _drafted(inst, capsys)
    json_path, md_path = _paths(stem)

    def busy(*_a, **_k):
        raise OSError(16, f"busy {MARKER}", f"tomo-tmp/amend/{TARGET}")

    monkeypatch.setattr(ai, "remove_stage", busy)
    rc, out, err = _deliver(capsys, stem)
    assert rc == 0 and out["status"] == "delivered" and out["instructions_md"] == md_path
    assert vault.writes == [json_path, md_path] and stage.is_dir()
    assert err.strip() == "amend-instructions: delivered; stage not removed (OSError)"
    monkeypatch.undo()
    monkeypatch.chdir(inst)
    monkeypatch.setattr(ai, "KadoClient", vault)
    rc, listing, _ = _cmd(capsys, "drafts")
    assert [d["stem"] for d in listing["drafts"]] == [stem]
    vault.writes.clear()
    rc, again, _ = _deliver(capsys, stem)
    assert rc == 0 and again["status"] == "delivered"
    assert vault.writes == [] and _stages(inst) == []


def test_drafts_lists_two_drafts_on_one_note_under_different_headings(inst, vault, capsys):
    first, _ = _drafted(inst, capsys)
    second, _ = _drafted(inst, capsys, anchor="Kritik")
    rc, out, _ = _cmd(capsys, "drafts")
    assert rc == 0 and out["stale"] == []
    listed = {(d["stem"], d["target"], d["anchor"]) for d in out["drafts"]}
    assert listed == {(first, TARGET, ANCHOR), (second, TARGET, "Kritik")}


# ── the two approval views are exclusive ─────────────────────────────────


def _note_view(inst) -> Path:
    return note_meta.stage_root(inst) / "view.md"


def _leave_note_view(inst) -> None:
    """The view a /note interrupted at its approval question leaves behind."""
    path = _note_view(inst)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("Template: t_meeting · Final name: Atlas/Design review.md\n", encoding="utf-8")


@pytest.mark.parametrize("command", ["drafts", "new", "stage", "deliver", "drop"])
def test_every_subcommand_removes_a_leftover_note_view(inst, vault, capsys, command):
    stem, _ = _drafted(inst, capsys, draft=FINDING_DRAFTS["blank"])
    _leave_note_view(inst)
    if command == "drafts":
        _run(["drafts"], capsys)
    elif command == "new":
        _run(["new", "--target", TARGET, "--anchor", "Nope", "--kind", "insert"], capsys)
    else:
        _cmd(capsys, command, "--stem", stem)
    assert not _note_view(inst).exists()


def test_resumed_stage_writes_the_amend_view_and_removes_a_leftover_note_view(inst, vault, capsys):
    stem, _ = _drafted(inst, capsys)
    _leave_note_view(inst)
    rc, out, err = _cmd(capsys, "stage", "--stem", stem)
    assert rc == 0 and out["status"] == "ok", err
    assert _view(inst).read_text(encoding="utf-8").startswith(f"Target: {TARGET} · ")
    assert not _note_view(inst).exists()


# ── T4.6: what the user approved is what is delivered ────────────────────

EDITED_DRAFT = "Origin of the diagram, first told in 2012.\n"
DRAFT_CHANGED = {"check": "draft-changed", "status": "FAIL",
                 "detail": "draft-changed since the last stage",
                 "fix": "Run stage again and approve the new view."}


def _refused_draft_changed(stem: str) -> dict:
    return {"status": "refused", "check": {"ok": False, "findings": [DRAFT_CHANGED]},
            "target": TARGET, "anchor": ANCHOR, "kind": "insert", "placement": "inside",
            "frozen": False, "stem": stem}


def test_stage_records_the_hash_of_the_staged_draft(inst, vault, capsys):
    """RED at HEAD: stage records nothing about the draft it checked."""
    stem, stage = _drafted(inst, capsys)
    assert _cmd(capsys, "stage", "--stem", stem)[1]["status"] == "ok"
    assert amend_meta.read_meta(stage).staged_sha256 == _sha(DRAFT)


def test_deliver_refuses_a_valid_draft_changed_after_an_ok_stage(inst, vault, capsys):
    """RED at HEAD: the edited draft passed the full-note check and was delivered unseen."""
    stem, stage = _drafted(inst, capsys)
    assert _cmd(capsys, "stage", "--stem", stem)[1]["status"] == "ok"
    (stage / "draft.md").write_text(EDITED_DRAFT, encoding="utf-8")
    meta_before = (stage / "meta.json").read_text(encoding="utf-8")
    vault.events.clear()
    rc, out, err = _deliver(capsys, stem)
    assert rc == 0 and out == _refused_draft_changed(stem)
    assert vault.events == [] and vault.writes == []
    assert (stage / "meta.json").read_text(encoding="utf-8") == meta_before
    assert not (stage / "payloads.json").exists() and _stages(inst) == [stem]
    _assert_clean_stderr(err, EDITED_DRAFT.strip())


def test_deliver_without_a_stage_is_refused_and_a_stage_cures_it(inst, vault, capsys):
    """RED at HEAD (first deliver delivered); the cure is a guard (mutation: never record)."""
    stem, stage = _drafted(inst, capsys, draft=None)
    (stage / "draft.md").write_text(DRAFT, encoding="utf-8")
    rc, out, _ = _deliver(capsys, stem)
    assert rc == 0 and out == _refused_draft_changed(stem) and vault.writes == []
    assert _cmd(capsys, "stage", "--stem", stem)[1]["status"] == "ok"
    rc, out, err = _deliver(capsys, stem)
    assert rc == 0 and out["status"] == "delivered", err


def test_frozen_deliver_sends_the_stored_payloads_whatever_draft_md_says(inst, vault, capsys):
    """Guard (mutation: check the draft also when frozen): payloads.json is the frozen truth."""
    stem, stage = _drafted(inst, capsys)
    assert _cmd(capsys, "stage", "--stem", stem)[1]["status"] == "ok"
    json_path, md_path = _paths(stem)
    vault.fail[("write_note", md_path)] = KadoConnectionError("unreachable")
    assert _deliver(capsys, stem)[1]["status"] == "failed"
    stored = json.loads((stage / "payloads.json").read_text(encoding="utf-8"))
    (stage / "draft.md").write_text(EDITED_DRAFT, encoding="utf-8")
    del vault.fail[("write_note", md_path)]
    rc, out, err = _deliver(capsys, stem)
    assert rc == 0 and out["status"] == "delivered", err
    assert vault.text(md_path) == stored["instructions_md"]
    assert EDITED_DRAFT.strip() not in vault.text(json_path)


def test_kado_config_failure_keeps_a_draft_frozen_by_an_upload_in_flight(
        inst, vault, capsys, monkeypatch):
    """RED at HEAD: kado_config replaced failed_step instructions_json and unfroze the draft."""
    stem, stage = _drafted(inst, capsys)
    assert _cmd(capsys, "stage", "--stem", stem)[1]["status"] == "ok"
    json_path, _ = _paths(stem)
    vault.fail[("write_file", json_path)] = KadoConnectionError("unreachable")
    assert _deliver(capsys, stem)[1] == {"status": "failed", "step": "instructions_json",
                                         "stem": stem}
    monkeypatch.setattr(kado_client, "_resolve_config", lambda url, token: (None, None))
    monkeypatch.setattr(ai, "KadoClient", kado_client.KadoClient)
    rc, out, _ = _deliver(capsys, stem)
    assert rc == 1 and out == {"status": "failed", "step": "kado_config", "stem": stem}
    meta = amend_meta.read_meta(stage)
    assert meta.failed_step == "instructions_json" and meta.frozen() is True
    assert [d["frozen"] for d in _cmd(capsys, "drafts")[1]["drafts"]] == [True]
    assert _cmd(capsys, "stage", "--stem", stem)[0] == 2
