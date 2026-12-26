"""test_live_walk_checks.py — `grade`, `validate-set`, `scan-secrets`, `hash-state` (spec 049 T2.5; PRD F6-AC4/5, F7-AC4, F2-AC5, F10-AC2).

The commands run the way the runner calls them: as a child process of
`scripts/lib/live_walk.py`, reading the one JSON object on stdout. Every vault,
results folder and owner folder is a pytest temp folder. The instruction set
that `validate-set` passes is delivered by Tomo's own review renderer against
the fake vault of the delivery tests, never written by hand. Secrets are built
at run time from fragments, so no token-shaped string sits in the repository;
each is obviously fake (zero UUIDs, `FAKE` bodies).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
LIB = REPO / "scripts" / "lib"
CLI = LIB / "live_walk.py"
FIXTURES = REPO / "tests" / "fixtures" / "049-live-walks"
GRADERS = FIXTURES / "checks" / "graders"
sys.path.insert(0, str(LIB))

import grader_eval  # noqa: E402
import live_walk_checks as checks  # noqa: E402
from review_deliver_helpers import (  # noqa: E402,F401 — ins, doc_mod, instance are fixtures
    SET_JSON, SET_MD, STEM, doc_mod, ins, instance, ready, vault,
)

PERIOD = STEM.removesuffix("_review")
TOKEN_ENV = "LIVE_WALK_TEST_CLAUDE_TOKEN"
ZERO_UUID = "-".join(("00000000", "0000", "4000", "8000", "000000000000"))
OTHER_UUID = "-".join(("00000000", "0000", "4000", "8000", "000000000001"))
MINTED = "kado" + "_" + ZERO_UUID
OTHER_KADO = "kado" + "_" + OTHER_UUID
HASHI = "hashi" + "_" + ZERO_UUID
ENV_TOKEN = "sk-ant-" + "oat01-" + "FAKE" * 10
OTHER_OAUTH = "sk-ant-" + "oat01-" + "fake" * 10
API_KEY = "sk-ant-" + "api03-" + "FAKE" * 10
SECRETS = (MINTED, OTHER_KADO, HASHI, ENV_TOKEN, OTHER_OAUTH, API_KEY)
PLACEHOLDER = "LIVE-WALK-PLACEHOLDER-NOT-A-KADO-KEY"


def run_cli(*args: str, env: dict | None = None) -> tuple[int, dict, str]:
    proc = subprocess.run([sys.executable, str(CLI), *args], capture_output=True, text=True, timeout=60,
                          env={**os.environ, **(env or {})})
    lines = proc.stdout.splitlines()
    assert len(lines) == 1, f"stdout must be one JSON line, got {proc.stdout!r} (stderr {proc.stderr!r})"
    return proc.returncode, json.loads(lines[0]), proc.stderr


def write(root: Path, rel: str, text: str) -> Path:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


# --- grade ----------------------------------------------------------------------------

@pytest.fixture
def turns(tmp_path) -> Path:
    folder = tmp_path / "turns"
    folder.mkdir()
    for n in (1, 2):
        (folder / f"turn-{n}.jsonl").write_bytes((FIXTURES / f"turn-{n}.jsonl").read_bytes())
    return folder


def by_name(out: dict) -> dict:
    return {r["name"]: r for r in out["results"]}


def test_grade_gives_grade_walk_results_through_the_subcommand(turns, tmp_path):
    vault_dir = tmp_path / "vault"
    write(vault_dir, "100 Inbox/Note A.md", "status: done\n")
    code, out, _ = run_cli("grade", "--turns", str(turns), "--graders", str(GRADERS), "--vault", str(vault_dir))
    direct = grader_eval.grade_walk(sorted(turns.glob("turn-*.jsonl")), GRADERS)
    assert code == 0
    assert out["canary"] is direct["canary"] is True
    assert out["results"][:len(direct["results"])] == direct["results"]
    transcript = by_name(direct)
    assert transcript["skill-in-turn-1"]["passed"] is True
    assert transcript["agent-in-turn-1"]["passed"] is False
    assert set(transcript) == {"skill-in-turn-1", "agent-in-turn-1"}


def test_vault_graders_pass_on_the_end_state(turns, tmp_path):
    vault_dir = tmp_path / "vault"
    write(vault_dir, "100 Inbox/Note A.md", "title\nstatus: done\n")
    code, out, _ = run_cli("grade", "--turns", str(turns), "--graders", str(GRADERS), "--vault", str(vault_dir))
    results = by_name(out)
    assert code == 0
    for name in ("note-a-exists", "note-b-absent", "note-a-done"):
        assert results[name]["passed"] is True, results[name]
        assert results[name]["turn"] is None


def test_vault_graders_read_the_vault_when_grade_runs(turns, tmp_path):
    vault_dir = tmp_path / "vault"
    note_a = write(vault_dir, "100 Inbox/Note A.md", "status: done\n")
    write(vault_dir, "100 Inbox/Note B.md", "status: open\n")
    before = by_name(run_cli("grade", "--turns", str(turns), "--graders", str(GRADERS),
                             "--vault", str(vault_dir))[1])
    assert before["note-a-exists"]["passed"] and before["note-a-done"]["passed"]
    assert before["note-b-absent"]["passed"] is False
    note_a.unlink()
    (vault_dir / "100 Inbox" / "Note B.md").unlink()
    after = by_name(run_cli("grade", "--turns", str(turns), "--graders", str(GRADERS),
                            "--vault", str(vault_dir))[1])
    assert after["note-a-exists"]["passed"] is False
    assert after["note-a-done"]["passed"] is False
    assert after["note-b-absent"]["passed"] is True


def test_vault_matches_fails_when_the_text_does_not_match(turns, tmp_path):
    vault_dir = tmp_path / "vault"
    write(vault_dir, "100 Inbox/Note A.md", "status: open\n")
    out = by_name(run_cli("grade", "--turns", str(turns), "--graders", str(GRADERS), "--vault", str(vault_dir))[1])
    assert out["note-a-exists"]["passed"] is True
    assert out["note-a-done"] == {"name": "note-a-done", "turn": None, "passed": False, "detail": "no match"}


def test_vault_grader_does_not_follow_a_link_out_of_the_vault(turns, tmp_path):
    vault_dir = tmp_path / "vault"
    outside = write(tmp_path, "outside/a.md", "status: done\n")
    (vault_dir / "100 Inbox").mkdir(parents=True)
    (vault_dir / "100 Inbox" / "Note A.md").symlink_to(outside)
    out = by_name(run_cli("grade", "--turns", str(turns), "--graders", str(GRADERS), "--vault", str(vault_dir))[1])
    assert out["note-a-exists"]["passed"] is False
    assert out["note-a-done"]["passed"] is False


@pytest.mark.parametrize("front, needle", [
    ("type: vault_exist\npath: a.md", "unknown vault grader type"),
    ("type: vault_exists\npath: ../outside.md", "inside the vault"),
    ("type: vault_exists\npath: /etc/hosts", "inside the vault"),
    ("type: vault_matches\npath: a.md", "needs a `pattern`"),
    ("type: vault_matches\npath: a.md\npattern: '('", "bad pattern"),
])
def test_grade_refuses_a_broken_vault_grader(turns, tmp_path, front, needle):
    graders = tmp_path / "graders"
    write(graders, "bad.md", f"---\n{front}\n---\n")
    (tmp_path / "vault").mkdir()
    code, out, _ = run_cli("grade", "--turns", str(turns), "--graders", str(graders), "--vault", str(tmp_path / "vault"))
    assert code == 2 and out["ok"] is False and needle in out["error"]


def test_grade_refuses_vault_graders_without_a_vault(turns):
    code, out, _ = run_cli("grade", "--turns", str(turns), "--graders", str(GRADERS))
    assert code == 2 and "need --vault" in out["error"]


def test_grade_without_vault_graders_needs_no_vault(turns, tmp_path):
    graders = tmp_path / "graders"
    graders.mkdir()
    (graders / "skill-in-turn-1.md").write_bytes((GRADERS / "skill-in-turn-1.md").read_bytes())
    code, out, _ = run_cli("grade", "--turns", str(turns), "--graders", str(graders))
    assert code == 0 and [r["passed"] for r in out["results"]] == [True]


# --- spec 051 T5.2a: vault_changed -----------------------------------------------------

PAIR = r"100 Inbox/\d{4}-\d{2}-\d{2}_\d{6}_instructions\.(json|md)"


def changed_run(tmp_path, changed: list[str], graders: dict[str, str], files: dict[str, str] | None = None):
    """grade with only `graders` (name -> frontmatter body), the changed list and the vault files given."""
    folder = tmp_path / "changed-graders"
    for name, front in graders.items():
        write(folder, f"{name}.md", f"---\n{front}\n---\n")
    vault_dir = tmp_path / "vault"
    vault_dir.mkdir(exist_ok=True)
    for rel, text in (files or {}).items():
        write(vault_dir, rel, text)
    listing = tmp_path / "changed-files.txt"
    listing.write_text("".join(f"{line}\n" for line in changed), encoding="utf-8")
    turns = tmp_path / "turns"
    turns.mkdir(exist_ok=True)
    (turns / "turn-1.jsonl").write_bytes((FIXTURES / "turn-1.jsonl").read_bytes())
    return run_cli("grade", "--turns", str(turns), "--graders", str(folder), "--vault", str(vault_dir),
                   "--changed-files", str(listing))


def test_vault_changed_counts_the_matching_changed_paths(tmp_path):
    changed = ["100 Inbox/2026-12-25_101500_instructions.json", "100 Inbox/2026-12-25_101500_instructions.md",
               "Atlas/Other.md"]
    code, out, _ = changed_run(tmp_path, changed, {
        "pair": f"type: vault_changed\npattern: '{PAIR}'\ncount: 2",
        "pair-three": f"type: vault_changed\npattern: '{PAIR}'\ncount: 3",
        "note-untouched": "type: vault_changed\npattern: 'Atlas/202 Notes/Ikigai\\.md'\ncount: 0",
        "other-touched": "type: vault_changed\npattern: 'Atlas/Other\\.md'\ncount: 0",
    })
    assert code == 0, out
    results = by_name(out)
    assert results["pair"]["passed"] is True and results["pair"]["turn"] is None
    assert results["pair-three"]["passed"] is False and "count=2" in results["pair-three"]["detail"]
    assert results["note-untouched"]["passed"] is True
    assert results["other-touched"]["passed"] is False


def test_vault_changed_pattern_matches_the_whole_path(tmp_path):
    code, out, _ = changed_run(tmp_path, ["100 Inbox/x_instructions.json.bak"], {
        "json": "type: vault_changed\npattern: '100 Inbox/.*_instructions\\.json'\ncount: 0",
    })
    assert code == 0 and by_name(out)["json"]["passed"] is True


def test_vault_changed_content_must_match_every_matching_file(tmp_path):
    files = {"100 Inbox/a_instructions.json": '{"placement": "inside"}', "100 Inbox/b_instructions.json": '{"placement": "before"}'}
    graders = {
        "inside-a": "type: vault_changed\npattern: '100 Inbox/a_instructions\\.json'\ncount: 1\ncontent: '\"placement\": \"inside\"'",
        "inside-both": "type: vault_changed\npattern: '100 Inbox/._instructions\\.json'\ncount: 2\ncontent: '\"placement\": \"inside\"'",
    }
    code, out, _ = changed_run(tmp_path, list(files), graders, files)
    assert code == 0, out
    assert by_name(out)["inside-a"]["passed"] is True
    assert by_name(out)["inside-both"]["passed"] is False


def test_vault_changed_content_fails_on_a_vanished_file(tmp_path):
    code, out, _ = changed_run(tmp_path, ["100 Inbox/gone.md"], {
        "gone": "type: vault_changed\npattern: '100 Inbox/gone\\.md'\ncount: 1\ncontent: 'x'",
    })
    assert code == 0 and by_name(out)["gone"]["passed"] is False


def test_vault_changed_content_never_reads_a_path_leaving_the_vault(tmp_path):
    outside = write(tmp_path, "outside.md", "secret x")
    code, out, _ = changed_run(tmp_path, ["../outside.md"], {
        "escape": "type: vault_changed\npattern: '.*outside\\.md'\ncount: 1\ncontent: 'x'",
    })
    assert outside.exists()
    assert code == 2 and "inside the vault" in out["error"]


@pytest.mark.parametrize("front, needle", [
    ("type: vault_changed\ncount: 0", "needs a `pattern`"),
    ("type: vault_changed\npattern: '('\ncount: 0", "`pattern` is a bad pattern"),
    ("type: vault_changed\npattern: 'a'", "needs a `count`"),
    ("type: vault_changed\npattern: 'a'\ncount: -1", "needs a `count`"),
    ("type: vault_changed\npattern: 'a'\ncount: true", "needs a `count`"),
    ("type: vault_changed\npattern: 'a'\ncount: 1\ncontent: '('", "`content` is a bad pattern"),
])
def test_grade_refuses_a_broken_vault_changed_grader(tmp_path, front, needle):
    code, out, _ = changed_run(tmp_path, [], {"bad": front})
    assert code == 2 and needle in out["error"], out


def test_vault_changed_needs_the_changed_files(turns, tmp_path):
    graders = tmp_path / "graders"
    write(graders, "c.md", "---\ntype: vault_changed\npattern: 'a'\ncount: 0\n---\n")
    (tmp_path / "vault").mkdir()
    code, out, _ = run_cli("grade", "--turns", str(turns), "--graders", str(graders), "--vault", str(tmp_path / "vault"))
    assert code == 2 and "need --changed-files" in out["error"]


# --- spec 051 T5.2a: several grader folders --------------------------------------------

def test_grade_merges_several_grader_folders_in_order(turns, tmp_path):
    own, shared = tmp_path / "own", tmp_path / "shared"
    write(own, "skill-in-turn-1.md", (GRADERS / "skill-in-turn-1.md").read_text(encoding="utf-8"))
    write(shared, "inbox-note.md", "---\ntype: vault_exists\npath: 100 Inbox/Note A.md\n---\n")
    write(shared, "compact.md", "---\ntype: regex\ntarget: trace\nmatch: contains\npattern: '\"type\":'\n---\n")
    vault_dir = tmp_path / "vault"
    write(vault_dir, "100 Inbox/Note A.md", "x\n")
    code, out, _ = run_cli("grade", "--turns", str(turns), "--graders", str(own), "--graders", str(shared), "--vault", str(vault_dir))
    assert code == 0, out
    assert [r["name"] for r in out["results"]] == ["skill-in-turn-1", "compact", "inbox-note"]
    assert all(r["passed"] for r in out["results"]), out["results"]
    direct = grader_eval.grade_walk(sorted(turns.glob("turn-*.jsonl")), own)
    assert out["canary"] == direct["canary"]


def test_grade_refuses_a_grader_name_in_two_folders(turns, tmp_path):
    for folder in ("own", "shared"):
        write(tmp_path / folder, "same.md", (GRADERS / "skill-in-turn-1.md").read_text(encoding="utf-8"))
    code, out, _ = run_cli("grade", "--turns", str(turns), "--graders", str(tmp_path / "own"), "--graders", str(tmp_path / "shared"))
    assert code == 2 and "same" in out["error"] and "twice" in out["error"], out


def test_grade_refuses_a_second_folder_that_is_missing(turns, tmp_path):
    own = tmp_path / "own"
    write(own, "skill-in-turn-1.md", (GRADERS / "skill-in-turn-1.md").read_text(encoding="utf-8"))
    code, out, _ = run_cli("grade", "--turns", str(turns), "--graders", str(own), "--graders", str(tmp_path / "gone"))
    assert code == 2 and "is not a folder" in out["error"], out


# --- validate-set ---------------------------------------------------------------------

@pytest.fixture
def delivered(doc_mod, ins, instance, monkeypatch, capsys, tmp_path) -> Path:  # noqa: F811 — fixtures
    """A vault copy holding the set Tomo's review renderer delivered for PERIOD."""
    cli, fake = ready(doc_mod, ins, instance, monkeypatch, capsys, vault())
    code, out, _ = cli("deliver", "--stem", STEM)
    assert code == 0 and out["status"] == "delivered", out
    vault_dir = tmp_path / "vault-copy"
    for rel in (SET_JSON, SET_MD):
        data = fake.files[rel]
        write(vault_dir, rel, "").write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))
    return vault_dir


def test_validate_set_passes_a_set_the_renderer_delivered(delivered):
    code, out, _ = run_cli("validate-set", "--vault", str(delivered), "--period", PERIOD)
    assert code == 0
    assert out["errors"] == [] and out["ok"] is True
    assert (out["set_json"], out["set_md"]) == (SET_JSON, SET_MD)
    assert out["schemas"][:2] == ["instructions.schema.json", "hashi-instructions.schema.json"]
    assert ("hashi-vendored" in out["schemas"]) is checks.HASHI_SCHEMA.is_file()


def test_validate_set_fails_a_broken_field(delivered):
    path = delivered / SET_JSON
    doc = json.loads(path.read_text(encoding="utf-8"))
    doc["schema_version"] = "not-a-version"
    path.write_text(json.dumps(doc), encoding="utf-8")
    code, out, _ = run_cli("validate-set", "--vault", str(delivered), "--period", PERIOD)
    assert code == 0 and out["ok"] is False
    assert any(e.startswith("instructions.schema.json: $.schema_version") for e in out["errors"]), out["errors"]
    assert any(e.startswith("hashi-instructions.schema.json: $.schema_version") for e in out["errors"])


def test_validate_set_fails_when_the_readable_file_is_missing(delivered):
    (delivered / SET_MD).unlink()
    code, out, _ = run_cli("validate-set", "--vault", str(delivered), "--period", PERIOD)
    assert code == 0 and out["ok"] is False and out["errors"] == [f"{SET_MD}: missing"]


def test_validate_set_fails_when_the_set_is_missing_or_not_json(delivered):
    path = delivered / SET_JSON
    path.write_text("{not json", encoding="utf-8")
    out = run_cli("validate-set", "--vault", str(delivered), "--period", PERIOD)[1]
    assert out["ok"] is False and out["errors"][0].startswith(f"{SET_JSON}: not valid JSON")
    path.unlink()
    out = run_cli("validate-set", "--vault", str(delivered), "--period", PERIOD)[1]
    assert out["ok"] is False and out["errors"] == [f"{SET_JSON}: missing"]


def test_validate_set_uses_hashis_vendored_schema_when_the_checkout_exists(delivered, tmp_path, monkeypatch):
    assert checks.HASHI_SCHEMA == REPO.parent / "Hashi" / "src" / "schema" / "instructions.schema.json"
    stricter = write(tmp_path, "Hashi/src/schema/instructions.schema.json", json.dumps(
        {"$schema": "https://json-schema.org/draft/2020-12/schema", "required": ["only_hashi_requires_this"]}))
    monkeypatch.setattr(checks, "HASHI_SCHEMA", stricter)
    out = checks.validate_set(delivered, PERIOD)
    assert out["schemas"][-1] == "hashi-vendored"
    assert out["ok"] is False
    assert [e for e in out["errors"] if "only_hashi_requires_this" in e] == [
        "hashi-vendored: $: 'only_hashi_requires_this' is a required property"]
    monkeypatch.setattr(checks, "HASHI_SCHEMA", tmp_path / "no-hashi" / "instructions.schema.json")
    out = checks.validate_set(delivered, PERIOD)
    assert "hashi-vendored" not in out["schemas"] and out["ok"] is True


@pytest.mark.parametrize("period", ["2026-13", "W13", "2026-W13_review", "../2026-W13"])
def test_validate_set_refuses_a_period_of_another_shape(tmp_path, period):
    code, out, _ = run_cli("validate-set", "--vault", str(tmp_path), "--period", period)
    assert code == 2 and "--period" in out["error"]


# --- spec 051 T5.2a: validate-set --kind amend -----------------------------------------

AMEND_STEM = "2026-12-25_101500"
AMEND_NOTE = "# Ikigai\n\n## Hintergrund: Ikigai\nOld body.\n\n## Kritik\nCritique.\n"
AMEND_JSON = f"100 Inbox/{AMEND_STEM}_instructions.json"
AMEND_MD = f"100 Inbox/{AMEND_STEM}_instructions.md"


def _amend_set(kind: str = "insert") -> tuple[dict, str]:
    """A set and its readable file as amend-instructions.py builds them (lib.amend_set)."""
    from lib import amend_set, hashi_anchor
    from lib.amend_meta import AmendMeta
    heading = hashi_anchor.locate(AMEND_NOTE, "Hintergrund: Ikigai").heading
    meta = AmendMeta(stem=AMEND_STEM, run_id="2026-12-25T10-15-00Z-abc123", created="2026-12-25T10:15:00Z",
                     generated="2026-12-25T10:15:00Z", inbox="100 Inbox/", target="Atlas/202 Notes/Ikigai.md",
                     anchor="Hintergrund: Ikigai", anchor_level=2, kind=kind,
                     placement="inside" if kind == "insert" else None, note_sha256="a" * 64,
                     section_sha256=hashi_anchor.section_fingerprint(AMEND_NOTE, heading), profile="miyo")
    doc = amend_set.build_set(meta, "Origin of the diagram.\n", AMEND_NOTE)
    return doc, amend_set.render_readable(meta, doc["actions"])


def amend_vault(tmp_path, changed: list[str], files: dict[str, str]):
    vault_dir = tmp_path / "vault"
    vault_dir.mkdir(exist_ok=True)
    for rel, text in files.items():
        write(vault_dir, rel, text)
    listing = tmp_path / "changed-files.txt"
    listing.write_text("".join(f"{line}\n" for line in changed), encoding="utf-8")
    return vault_dir, listing


def validate_amend(vault_dir: Path, listing: Path):
    return run_cli("validate-set", "--vault", str(vault_dir), "--kind", "amend", "--changed-files", str(listing))


@pytest.mark.parametrize("kind", ["insert", "replace"])
def test_validate_set_amend_passes_the_delivered_pair(tmp_path, kind):
    doc, readable = _amend_set(kind)
    vault_dir, listing = amend_vault(tmp_path, [AMEND_JSON, AMEND_MD, "Atlas/Other.md"],
                                     {AMEND_JSON: json.dumps(doc), AMEND_MD: readable})
    code, out, _ = validate_amend(vault_dir, listing)
    assert code == 0, out
    assert out["ok"] is True, out["errors"]
    assert (out["set_json"], out["set_md"]) == (AMEND_JSON, AMEND_MD)
    assert "instructions.schema.json" in out["schemas"] and "hashi-instructions.schema.json" in out["schemas"]


def test_validate_set_amend_fails_without_a_delivered_set(tmp_path):
    vault_dir, listing = amend_vault(tmp_path, ["Atlas/Other.md", "100 Inbox/2026-W13_review_instructions.json"], {})
    code, out, _ = validate_amend(vault_dir, listing)
    assert code == 0 and out["ok"] is False
    assert any("no changed" in e for e in out["errors"]), out["errors"]


def test_validate_set_amend_fails_on_two_delivered_sets(tmp_path):
    doc, readable = _amend_set()
    other = "100 Inbox/2026-12-25_101501_instructions.json"
    vault_dir, listing = amend_vault(tmp_path, [AMEND_JSON, other],
                                     {AMEND_JSON: json.dumps(doc), other: json.dumps(doc), AMEND_MD: readable})
    code, out, _ = validate_amend(vault_dir, listing)
    assert code == 0 and out["ok"] is False
    assert any("2 changed" in e for e in out["errors"]), out["errors"]


def test_validate_set_amend_fails_when_the_readable_file_is_missing(tmp_path):
    doc, _ = _amend_set()
    vault_dir, listing = amend_vault(tmp_path, [AMEND_JSON], {AMEND_JSON: json.dumps(doc)})
    code, out, _ = validate_amend(vault_dir, listing)
    assert code == 0 and out["ok"] is False
    assert f"{AMEND_MD}: missing" in out["errors"]


def test_validate_set_amend_fails_a_set_the_schemas_refuse(tmp_path):
    doc, readable = _amend_set()
    del doc["actions"][0]["action"]
    vault_dir, listing = amend_vault(tmp_path, [AMEND_JSON, AMEND_MD], {AMEND_JSON: json.dumps(doc), AMEND_MD: readable})
    code, out, _ = validate_amend(vault_dir, listing)
    assert code == 0 and out["ok"] is False
    assert any(e.startswith("instructions.schema.json:") for e in out["errors"]), out["errors"]


def test_validate_set_amend_fails_a_set_gone_from_the_vault(tmp_path):
    vault_dir, listing = amend_vault(tmp_path, [AMEND_JSON, AMEND_MD], {})
    code, out, _ = validate_amend(vault_dir, listing)
    assert code == 0 and out["ok"] is False
    assert f"{AMEND_JSON}: missing" in out["errors"]


def test_validate_set_amend_optional_without_a_set_answers_not_delivered(tmp_path):
    vault_dir, listing = amend_vault(tmp_path, ["Atlas/Other.md"], {})
    code, out, _ = run_cli("validate-set", "--vault", str(vault_dir), "--kind", "amend", "--changed-files", str(listing), "--optional")
    assert code == 0, out
    assert out["ok"] is True and out["delivered"] is False and out["errors"] == []


def test_validate_set_amend_optional_still_checks_a_delivered_set(tmp_path):
    doc, _ = _amend_set()
    vault_dir, listing = amend_vault(tmp_path, [AMEND_JSON], {AMEND_JSON: json.dumps(doc)})
    code, out, _ = run_cli("validate-set", "--vault", str(vault_dir), "--kind", "amend", "--changed-files", str(listing), "--optional")
    assert code == 0 and out["ok"] is False and out["delivered"] is True
    assert f"{AMEND_MD}: missing" in out["errors"]


def test_validate_set_amend_optional_still_fails_two_sets(tmp_path):
    other = "100 Inbox/2026-12-25_101501_instructions.json"
    vault_dir, listing = amend_vault(tmp_path, [AMEND_JSON, other], {})
    code, out, _ = run_cli("validate-set", "--vault", str(vault_dir), "--kind", "amend", "--changed-files", str(listing), "--optional")
    assert code == 0 and out["ok"] is False and out["delivered"] is True


def test_validate_set_amend_required_answers_delivered(tmp_path):
    doc, readable = _amend_set()
    vault_dir, listing = amend_vault(tmp_path, [AMEND_JSON, AMEND_MD], {AMEND_JSON: json.dumps(doc), AMEND_MD: readable})
    code, out, _ = validate_amend(vault_dir, listing)
    assert code == 0 and out["ok"] is True and out["delivered"] is True


@pytest.mark.parametrize("args, needle", [
    (["--kind", "amend"], "--changed-files"),
    (["--kind", "review"], "--period"),
    (["--kind", "amend", "--period", "2026-W13", "--changed-files", "x"], "--period"),
    (["--kind", "note"], "invalid choice"),
    (["--period", "2026-W13", "--optional"], "--optional"),
])
def test_validate_set_refuses_a_kind_without_its_input(tmp_path, args, needle):
    code, out, _ = run_cli("validate-set", "--vault", str(tmp_path), *args)
    assert code == 2 and needle in out["error"], out


# --- scan-secrets ---------------------------------------------------------------------

@pytest.fixture
def key_file(tmp_path) -> Path:
    return write(tmp_path, "key/minted.txt", MINTED + "\n")


def scan(folder: Path, key: Path, token: str = ENV_TOKEN) -> tuple[int, dict, str]:
    return run_cli("scan-secrets", "--dir", str(folder), "--key-file", str(key), "--token-env", TOKEN_ENV,
                   env={TOKEN_ENV: token})


PLANTED = [
    ("turns/turn-1.jsonl", f'{{"text": "key {MINTED} here"}}\n', "minted_key"),
    ("notes/kado.md", f"an old key: {OTHER_KADO}\n", "kado_key"),
    ("vault/bridge.txt", f"token={HASHI}\n", "hashi_token"),
    ("env/token.log", f"Authorization: Bearer {ENV_TOKEN}\n", "env_token"),
    ("oauth/other.txt", f"{OTHER_OAUTH}\n", "claude_token"),
    ("oauth/api.txt", f"ANTHROPIC_API_KEY={API_KEY}\n", "claude_token"),
]


@pytest.mark.parametrize("rel, text, kind", PLANTED, ids=[p[0] for p in PLANTED])
def test_scan_secrets_finds_each_planted_secret_by_file_and_kind(tmp_path, key_file, rel, text, kind):
    results = tmp_path / "results"
    write(results, rel, text)
    code, out, err = scan(results, key_file)
    assert code == 0
    assert out == {"clean": False, "hits": [{"file": rel, "kind": kind}]}


@pytest.mark.parametrize("name", checks.FORBIDDEN_NAMES)
def test_scan_secrets_names_a_forbidden_file(tmp_path, key_file, name):
    results = tmp_path / "results"
    write(results, f"copied/{name}", "{}\n")
    out = scan(results, key_file)[1]
    assert out == {"clean": False, "hits": [{"file": f"copied/{name}", "kind": "forbidden_file"}]}


def test_scan_secrets_never_prints_a_value(tmp_path, key_file):
    results = tmp_path / "results"
    for rel, text, _ in PLANTED:
        write(results, rel, text)
    proc = subprocess.run([sys.executable, str(CLI), "scan-secrets", "--dir", str(results), "--key-file",
                           str(key_file), "--token-env", TOKEN_ENV], capture_output=True, text=True,
                          env={**os.environ, TOKEN_ENV: ENV_TOKEN}, timeout=60)
    out = json.loads(proc.stdout)
    assert out["clean"] is False and len(out["hits"]) == len(PLANTED)
    for secret in SECRETS:
        assert secret not in proc.stdout and secret not in proc.stderr
    assert {p.read_text(encoding="utf-8") for p in results.rglob("*") if p.is_file()} == {t for _, t, _ in PLANTED}


def test_scan_secrets_passes_a_clean_folder(tmp_path, key_file):
    results = tmp_path / "results"
    write(results, "turns/turn-1.jsonl", '{"text": "ok"}\n')
    write(results, "notes/placeholder.md", f"apiKeys id: {PLACEHOLDER}; lib/kado_client.py; hashi_bridge on\n")
    write(results, "notes/near.md", "kado_0000 and sk-ant-short and hashi_token\n")
    outside = write(tmp_path, "outside/secret.txt", MINTED)
    (results / "linked.txt").symlink_to(outside)
    assert scan(results, key_file) == (0, {"clean": True, "hits": []}, "")


@pytest.mark.parametrize("key_text, token, needle", [
    ("", ENV_TOKEN, "--key-file"),
    (PLACEHOLDER, ENV_TOKEN, "--key-file"),
    (MINTED, "", "--token-env"),
])
def test_scan_secrets_refuses_when_a_check_cannot_run(tmp_path, key_text, token, needle):
    (tmp_path / "results").mkdir()
    key = write(tmp_path, "key.txt", key_text)
    code, out, _ = scan(tmp_path / "results", key, token)
    assert code == 2 and needle in out["error"]
    assert MINTED not in out["error"] and ENV_TOKEN not in out["error"]


def test_scan_secrets_never_echoes_a_token_passed_as_the_variable_name(tmp_path, key_file):
    (tmp_path / "results").mkdir()
    code, out, err = run_cli("scan-secrets", "--dir", str(tmp_path / "results"), "--key-file", str(key_file),
                             "--token-env", ENV_TOKEN)
    assert code == 2 and "--token-env" in out["error"]
    assert ENV_TOKEN not in json.dumps(out) and ENV_TOKEN not in err


def scan_without_token(folder: Path, key: Path) -> tuple[int, dict, str]:
    """A fallback-login run: no `--token-env`, and no token variable set either."""
    env = {k: v for k, v in os.environ.items() if k != TOKEN_ENV}
    proc = subprocess.run([sys.executable, str(CLI), "scan-secrets", "--dir", str(folder), "--key-file", str(key)],
                          capture_output=True, text=True, timeout=60, env=env)
    return proc.returncode, json.loads(proc.stdout), proc.stderr


def test_scan_secrets_without_token_env_passes_a_clean_folder(tmp_path, key_file):
    results = tmp_path / "results"
    write(results, "turns/turn-1.jsonl", '{"text": "ok"}\n')
    assert scan_without_token(results, key_file) == (0, {"clean": True, "hits": []}, "")


def test_scan_secrets_without_token_env_still_runs_every_other_kind(tmp_path, key_file):
    results = tmp_path / "results"
    for rel, text, _ in PLANTED:
        write(results, rel, text)
    write(results, "copied/.credentials.json", "{}\n")
    code, out, _ = scan_without_token(results, key_file)
    assert code == 0 and out["clean"] is False
    by_file = {hit["file"]: hit["kind"] for hit in out["hits"]}
    expected = {rel: kind for rel, _, kind in PLANTED}
    # Without a run token there is no env_token: the token in env/token.log is judged by its shape alone.
    expected["env/token.log"] = "claude_token"
    expected["copied/.credentials.json"] = "forbidden_file"
    assert by_file == expected
    assert not {"env_token", "env_token_fragment"} & {hit["kind"] for hit in out["hits"]}


def test_scan_secrets_given_token_env_still_refuses_an_unset_variable(tmp_path, key_file):
    (tmp_path / "results").mkdir()
    env = {k: v for k, v in os.environ.items() if k != TOKEN_ENV}
    proc = subprocess.run([sys.executable, str(CLI), "scan-secrets", "--dir", str(tmp_path / "results"), "--key-file",
                           str(key_file), "--token-env", TOKEN_ENV], capture_output=True, text=True, timeout=60, env=env)
    assert proc.returncode == 2 and "--token-env" in json.loads(proc.stdout)["error"]


def test_scan_secrets_refuses_a_missing_key_file(tmp_path):
    (tmp_path / "results").mkdir()
    code, out, _ = scan(tmp_path / "results", tmp_path / "absent.txt")
    assert code == 2 and "--key-file" in out["error"]


# --- hash-state -----------------------------------------------------------------------

def test_hash_state_exclusion_list_is_fixed():
    assert checks.EXCLUDED == (
        ".smart-env",
        "logs",
        ".obsidian/workspace*.json",
        ".claude/projects", ".claude/todos", ".claude/statsig", ".claude/shell-snapshots",
        "tomo-home/.claude/projects", "tomo-home/.claude/todos", "tomo-home/.claude/statsig",
        "tomo-home/.claude/shell-snapshots",
    )


@pytest.fixture
def owner(tmp_path) -> Path:
    root = tmp_path / "owner"
    write(root, "100 Inbox/Note A.md", "placeholder\n")
    write(root, ".obsidian/app.json", "{}\n")
    write(root, ".obsidian/workspace.json", "{}\n")
    write(root, ".smart-env/index.ajson", "{}\n")
    write(root, "logs/kado-audit.ndjson", "{}\n")
    write(root, "tomo-home/.claude/settings.json", "{}\n")
    for name in ("projects", "todos", "statsig", "shell-snapshots"):
        write(root, f"tomo-home/.claude/{name}/a.json", "{}\n")
        write(root, f"home/.claude/{name}/a.json", "{}\n")
    write(root, "registry.json", '{"instances": []}\n')
    return root


def hashes(*paths: Path) -> dict:
    code, out, _ = run_cli("hash-state", "--paths", *map(str, paths))
    assert code == 0
    return out


def test_hash_state_is_stable_across_two_calls(owner):
    first = hashes(owner, owner / "registry.json", owner / "home")
    assert first == hashes(owner, owner / "registry.json", owner / "home")
    assert len(set(first.values())) == 3 and all(len(v) == 64 for v in first.values())


@pytest.mark.parametrize("rel", [
    ".smart-env/index.ajson", ".smart-env/new.ajson", "logs/kado-audit.ndjson", ".obsidian/workspace.json",
    ".obsidian/workspace-mobile.json", "tomo-home/.claude/projects/a.json", "tomo-home/.claude/todos/b.json",
    "tomo-home/.claude/statsig/a.json", "tomo-home/.claude/shell-snapshots/new.sh",
])
def test_hash_state_ignores_the_excluded_paths(owner, rel):
    before = hashes(owner)
    write(owner, rel, "changed by the walk\n")
    assert hashes(owner) == before


@pytest.mark.parametrize("name", ["projects", "todos", "statsig", "shell-snapshots"])
def test_hash_state_ignores_the_session_folders_of_a_home_given_directly(owner, name):
    home = owner / "home"
    before = hashes(home)
    write(home, f".claude/{name}/a.json", "changed\n")
    assert hashes(home) == before


@pytest.mark.parametrize("rel", [
    "100 Inbox/Note A.md", "100 Inbox/New.md", ".obsidian/app.json", "tomo-home/.claude/settings.json",
    "sub/logs/kado-audit.ndjson", "sub/.obsidian/workspace.json",
])
def test_hash_state_detects_a_changed_or_added_file(owner, rel):
    before = hashes(owner)
    write(owner, rel, "changed by the walk\n")
    assert hashes(owner) != before


def test_hash_state_detects_a_removed_note_a_mode_change_and_a_registry_change(owner):
    before = hashes(owner)
    (owner / "100 Inbox" / "Note A.md").chmod(0o600)
    after_mode = hashes(owner)
    assert after_mode != before
    (owner / "100 Inbox" / "Note A.md").unlink()
    assert hashes(owner) not in (before, after_mode)
    registry = owner / "registry.json"
    reg_before = hashes(registry)
    registry.write_text('{"instances": ["live-walk"]}\n', encoding="utf-8")
    assert hashes(registry) != reg_before


def test_hash_state_ignores_modification_times(owner):
    before = hashes(owner)
    os.utime(owner / "100 Inbox" / "Note A.md", (1, 1))
    assert hashes(owner) == before


def test_hash_state_answers_missing_for_an_absent_path(tmp_path):
    out = hashes(tmp_path / "absent")
    assert out == {str(tmp_path / "absent"): checks.MISSING}
    write(tmp_path, "absent/x.md", "")
    assert hashes(tmp_path / "absent")[str(tmp_path / "absent")] != checks.MISSING


def test_hash_state_does_not_follow_links_below_the_path(owner, tmp_path):
    outside = write(tmp_path, "outside/a.md", "one\n")
    (owner / "link").symlink_to(outside.parent)
    before = hashes(owner)
    outside.write_text("two\n", encoding="utf-8")
    assert hashes(owner) == before
    (owner / "link").unlink()
    (owner / "link").symlink_to(tmp_path)
    assert hashes(owner) != before


# --- unreadable entries (review of 3cf534f2) ------------------------------------------

@pytest.fixture
def locker():
    """chmod paths to 000 and give them back their modes at teardown, so pytest can remove them."""
    locked: list = []

    def lock(path: Path) -> Path:
        locked.append((path, path.stat().st_mode))
        path.chmod(0)
        return path

    yield lock
    for path, mode in reversed(locked):
        path.chmod(mode)


def test_scan_secrets_refuses_a_folder_it_cannot_list(tmp_path, key_file, locker):
    results = tmp_path / "results"
    write(results, "ok.txt", "clean\n")
    write(results, "locked/leak.txt", MINTED)
    locker(results / "locked")
    code, out, err = scan(results, key_file)
    assert code == 2 and out["ok"] is False
    assert "cannot list locked" in out["error"] and "Traceback" not in err
    assert MINTED not in json.dumps(out)


def test_scan_secrets_refuses_a_file_it_cannot_read(tmp_path, key_file, locker):
    results = tmp_path / "results"
    locker(write(results, "turns/turn-1.jsonl", MINTED))
    code, out, err = scan(results, key_file)
    assert code == 2 and out["ok"] is False
    assert "cannot read turns/turn-1.jsonl" in out["error"] and "Traceback" not in err


def test_scan_secrets_finds_a_secret_across_a_chunk_boundary(tmp_path, monkeypatch):
    monkeypatch.setattr(checks, "CHUNK", 16)
    cases = [(MINTED, ["minted_key"]), (OTHER_KADO, ["kado_key"]), (HASHI, ["hashi_token"]),
             (ENV_TOKEN, ["env_token"]), (OTHER_OAUTH, ["claude_token"]), (API_KEY, ["claude_token"])]
    for secret, kinds in cases:
        for pad in range(40):
            path = write(tmp_path, f"chunks/{pad}.txt", "x" * pad + secret + " tail\n")
            assert checks.scan_file(path, MINTED.encode(), ENV_TOKEN.encode()) == kinds, (secret[:6], pad)


def test_hash_state_marks_a_folder_it_cannot_list(owner, monkeypatch):
    """An unlistable folder must not hash like an empty one: its listing error is part of the hash."""
    (owner / "empty").mkdir()
    listable = checks.hash_tree(owner)
    real_scandir = os.scandir

    def refusing(path=None):
        if Path(path) == owner / "empty":
            raise PermissionError(13, "Permission denied", str(path))
        return real_scandir(path)

    monkeypatch.setattr(os, "scandir", refusing)
    assert checks.hash_tree(owner) != listable


def test_hash_state_answers_across_a_locked_folder_and_a_locked_file(owner, locker):
    readable = hashes(owner)
    locker(owner / "100 Inbox" / "Note A.md")
    locker(owner / "tomo-home")
    first = hashes(owner)
    assert first == hashes(owner)
    assert first != readable and checks.MISSING not in first.values()


def test_hash_state_marks_a_file_it_cannot_read(owner, monkeypatch):
    note = owner / "100 Inbox" / "Note A.md"
    readable = checks.hash_tree(owner)
    real_open = open

    def refusing(path, *args, **kwargs):
        if Path(path) == note:
            raise PermissionError(13, "Permission denied", str(path))
        return real_open(path, *args, **kwargs)

    monkeypatch.setattr("builtins.open", refusing)
    assert checks.hash_tree(owner) != readable


# --- a missing third-party module (review of 3cf534f2) --------------------------------

BLOCKED_RUN = ("import runpy, sys\n"
               "sys.modules['jsonschema'] = None\n"
               "sys.argv = [sys.argv[1], *sys.argv[2:]]\n"
               "runpy.run_path(sys.argv[0], run_name='__main__')\n")


def run_without_jsonschema(*args: str) -> tuple[int, dict, str]:
    proc = subprocess.run([sys.executable, "-c", BLOCKED_RUN, str(CLI), *args], capture_output=True, text=True,
                          timeout=60)
    lines = proc.stdout.splitlines()
    assert len(lines) == 1, f"stdout must be one JSON line, got {proc.stdout!r} (stderr {proc.stderr!r})"
    return proc.returncode, json.loads(lines[0]), proc.stderr


def test_without_jsonschema_the_other_subcommands_still_answer(tmp_path):
    code, out, _ = run_without_jsonschema("hash-state", "--paths", str(tmp_path / "absent"))
    assert (code, out) == (0, {str(tmp_path / "absent"): checks.MISSING})
    code, out, _ = run_without_jsonschema("snapshot")
    assert code == 2 and out["ok"] is False and "required" in out["error"]


def test_without_jsonschema_validate_set_refuses_naming_the_module(tmp_path):
    code, out, err = run_without_jsonschema("validate-set", "--vault", str(tmp_path), "--period", PERIOD)
    assert code == 2 and out["ok"] is False
    assert "jsonschema" in out["error"] and "Traceback" not in err


def test_without_yaml_grade_refuses_naming_the_module(turns, monkeypatch):
    monkeypatch.delitem(sys.modules, "grader_eval")
    monkeypatch.setitem(sys.modules, "yaml", None)
    args = checks.argparse.Namespace(turns=str(turns), graders=[str(GRADERS)], vault=None)
    with pytest.raises(checks.Refusal, match="yaml"):
        checks.cmd_grade(args)


# --- a piece of the run's token (review round 2) --------------------------------------

FRAGMENT = ENV_TOKEN[:len("sk-ant-oat01-") + 25]


def test_scan_secrets_names_a_fragment_of_the_env_token(tmp_path, key_file):
    results = tmp_path / "results"
    write(results, "logs/cut.txt", f"printed: {FRAGMENT}\n")
    code, out, _ = scan(results, key_file)
    assert code == 0
    assert out == {"clean": False, "hits": [{"file": "logs/cut.txt", "kind": "env_token_fragment"}]}
    assert FRAGMENT not in json.dumps(out)


def test_scan_secrets_names_a_fragment_at_the_end_of_a_file(tmp_path):
    path = write(tmp_path, "end.txt", FRAGMENT)
    assert checks.scan_file(path, MINTED.encode(), ENV_TOKEN.encode()) == ["env_token_fragment"]


def test_scan_secrets_reports_one_kind_per_occurrence_across_chunk_edges(tmp_path, monkeypatch):
    monkeypatch.setattr(checks, "CHUNK", 16)
    for secret, kinds in ((ENV_TOKEN, ["env_token"]), (FRAGMENT, ["env_token_fragment"])):
        for pad in range(70):
            for end in ("", " tail\n"):
                path = write(tmp_path, f"edges/{pad}.txt", "x" * pad + secret + end)
                found = checks.scan_file(path, MINTED.encode(), ENV_TOKEN.encode())
                assert found == kinds, (secret[:14], pad, end, found)
