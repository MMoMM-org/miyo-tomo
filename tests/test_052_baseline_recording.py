#!/usr/bin/env python3
# version: 0.1.0
"""test_052_baseline_recording.py — shared-ctx-builder.py records what Pass 1 read of each source (052 T2.1).

PRD F4-AC5; SDD Primary Flow "Which sources", ADR-2. The builder runs as the Pass 1 skills call it: a process
with their argv, in an instance folder, against a fake Kado on 127.0.0.1. The routing plans come from the real
inbox-triage.py. The limits of a silent Kado are checked on lib/pass1_baselines.py itself, without waiting.

All data is synthetic; every file goes to tmp_path.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

TESTS_DIR = Path(__file__).resolve().parent
REPO = TESTS_DIR.parent
SCRIPTS = REPO / "tomo" / "scripts"
sys.path.insert(0, str(TESTS_DIR))
sys.path.insert(0, str(SCRIPTS))

import test_inbox_triage as triage  # noqa: E402
from test_live_walk_kado import KEY, FakeKado  # noqa: E402

from lib import pass1_baselines as pb  # noqa: E402
from lib import source_baselines  # noqa: E402
from lib.guard_text import body_sha256  # noqa: E402
from lib.kado_client import (  # noqa: E402
    KadoClient, KadoConnectionError, KadoError, KadoNotFoundError, KadoRateLimitError,
)

INBOX = "100 Inbox/"
SLEEP, DRESDEN = INBOX + "Sleep.md", INBOX + "Places/Dresden.md"
CAPTURE, TRANSCRIPT, MEMO = INBOX + "Capture.md", INBOX + "Memo.md", INBOX + "Memo.m4a"
SUGGESTIONS = INBOX + "2026-12-27_1200_suggestions.md"
RUN = "2026-12-27T12-00-00Z-ab12cd"
SECRET = "SECRET-NOTE-TEXT"
INTERNAL_WORDS = ("Error", "state/", "baseline", "json", "registry", "hash", "Kado")


def text_of(path: str) -> str:
    return f"---\nmood: {SECRET}\n---\n{SECRET} about {path}\n"


@pytest.fixture
def kado():
    fake = FakeKado()
    for path in (SLEEP, DRESDEN, CAPTURE, TRANSCRIPT, MEMO):
        fake.put(path, text_of(path))
    yield fake
    fake.close()


@pytest.fixture
def instance(tmp_path):
    """An instance folder as the installer leaves it: no state folder yet."""
    root = tmp_path / "instance"
    (root / "config").mkdir(parents=True)
    (root / "tomo-tmp").mkdir()
    config = {"profile": "miyo", "tags": {"prefixes": {}}, "concepts": {"map_note": {"paths": ["Atlas/"]}}}
    (root / "config" / "vault-config.yaml").write_text(yaml.safe_dump(config), encoding="utf-8")
    (root / "config" / "discovery-cache.yaml").write_text(yaml.safe_dump({"map_notes": []}), encoding="utf-8")
    return root


def build(root: Path, url: str, *extra: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if not k.startswith("KADO_")}
    env.update(KADO_URL=url, KADO_TOKEN=KEY, PYTHONDONTWRITEBYTECODE="1")
    where = "" if cwd is None else f"{root}/"
    return subprocess.run(
        [sys.executable, str(SCRIPTS / "shared-ctx-builder.py"),
         "--cache", f"{where}config/discovery-cache.yaml", "--vault-config", f"{where}config/vault-config.yaml",
         "--profiles-dir", str(REPO / "tomo" / "profiles"), "--run-id", RUN,
         "--output", f"{where}tomo-tmp/shared-ctx.json",
         "--warnings-out", f"{where}tomo-tmp/setup-warnings.txt", *extra],
        cwd=cwd or root, env=env, capture_output=True, text=True, timeout=60,
    )


def url_of(fake: FakeKado) -> str:
    return f"http://127.0.0.1:{fake.port}"


def triage_plan(root: Path, client) -> dict:
    """routing-plan.json as inbox-triage.py itself writes it."""
    registry = triage._write_registry(root / "config", triage._tsukai_handler())
    assert triage._load_module().main(
        ["--inbox-path", INBOX, "--output-dir", str(root / "tomo-tmp"), "--registry-dir", str(registry),
         "--cost-history", str(root / "cost.jsonl"), "--discovery-cache", str(root / "none.yaml")],
        client_factory=lambda: client,
    ) == 0
    return json.loads((root / "tomo-tmp" / "routing-plan.json").read_text(encoding="utf-8"))


def suggest_plan(root: Path) -> dict:
    # Memo.m4a has its transcript Memo.md beside it, so triage goes on to suggest.
    return triage_plan(root, triage.FakeKadoClient(
        listdir_items=[triage._listdir_item(p) for p in (SLEEP, DRESDEN, CAPTURE, TRANSCRIPT, MEMO)],
        read_frontmatter_responses={CAPTURE: triage._fm_content(tags=["MiYo/Tsukai/Tomo"], category="feature")},
    ))


def write_plan(root: Path, plan) -> None:
    text = plan if isinstance(plan, str) else json.dumps(plan)
    (root / "tomo-tmp" / "routing-plan.json").write_text(text, encoding="utf-8")


def recorded(root: Path) -> dict:
    data = json.loads((root / "state" / "source-baselines.json").read_text(encoding="utf-8"))
    return {path: runs[RUN]["body_sha256"] for path, runs in data["sources"].items() if RUN in runs}


def warnings(root: Path) -> list[str]:
    return (root / "tomo-tmp" / "setup-warnings.txt").read_text(encoding="utf-8").split("\n")[:-1]


def assert_for_users(line: str) -> None:
    assert line.startswith("WARN: ") and not [word for word in INTERNAL_WORDS if word in line], line


# ---------------------------------------------------------------- which sources

def test_suggest_records_every_fresh_and_handled_source_and_no_audio(instance, kado):
    plan = suggest_plan(instance)
    assert plan["action"] == "suggest" and [h["path"] for h in plan["handled"]] == [CAPTURE]
    done = build(instance, url_of(kado))
    assert done.returncode == 0, done.stderr
    assert recorded(instance) == {p: body_sha256(text_of(p)) for p in (SLEEP, DRESDEN, TRANSCRIPT, CAPTURE)}
    reads = [(c["operation"], c["path"]) for c in kado.tool_calls()]
    assert sorted(reads) == sorted(("note", p) for p in (SLEEP, DRESDEN, TRANSCRIPT, CAPTURE))


def test_fan_records_every_item_key_and_nothing_else(instance, kado):
    plan = triage_plan(instance, triage.FakeKadoClient(
        listdir_items=[triage._listdir_item(p) for p in (SUGGESTIONS, SLEEP, DRESDEN, CAPTURE)],
        frontmatter_responses={
            "tomo.state=pending-approval": [triage._fm_hit(SUGGESTIONS, "suggestions", "pending-approval")]},
        read_note_responses={SUGGESTIONS: {
            "content": triage._suggestions_body(approved=True, fan_items=["Sleep", "Dresden"]), "modified": 0}},
    ))
    assert plan["action"] == "fan-resolve" and plan["fresh_sources"], "the untouched note is in the plan as well"
    assert build(instance, url_of(kado)).returncode == 0
    assert set(recorded(instance)) == {SLEEP, DRESDEN}


def test_only_notes_are_read():
    plan = {"action": "suggest",
            "fresh_sources": [{"path": p} for p in (MEMO, SLEEP, INBOX + "photo.png", INBOX + "UPPER.MD", "")],
            "handled": [{"path": INBOX + "board.canvas"}, {"path": CAPTURE}, {"path": None}, {}, "x"]}
    assert pb.source_paths(plan) == [SLEEP, INBOX + "UPPER.MD", CAPTURE]


def test_an_action_without_analysts_names_no_source():
    plan = {"fresh_sources": [{"path": SLEEP}], "force_atomic_items": [{"item_key": SLEEP}]}
    assert [pb.source_paths({**plan, "action": a}) for a in ("idle", "synthesize", "transcribe", None)] == [[]] * 4


def test_a_later_run_keeps_the_entries_of_an_earlier_one(instance, kado):
    suggest_plan(instance)
    source_baselines.record(_client(kado), "earlier", [SLEEP], instance / pb.REGISTRY)
    assert build(instance, url_of(kado)).returncode == 0
    assert source_baselines.lookup(instance / pb.REGISTRY, SLEEP, ["earlier"]) == body_sha256(text_of(SLEEP))


def _client(kado):
    return KadoClient(url_of(kado), KEY)


# ---------------------------------------------------------------- the normal output stays as it was

def test_a_normal_run_prints_and_builds_what_it_did_before(instance, kado):
    without = build(instance, url_of(kado), "--skip-reconcile")
    context = (instance / "tomo-tmp" / "shared-ctx.json").read_bytes()
    suggest_plan(instance)
    done = build(instance, url_of(kado))
    assert (instance / "tomo-tmp" / "shared-ctx.json").read_bytes() == context
    assert done.stdout == "" and warnings(instance) == []
    # The reconcile line and the summary line, as before; nothing is said about a baseline that worked.
    assert [line.split("=")[0] for line in done.stderr.split("\n")[:-1]] == [
        "[shared-ctx] reconcile: cache clean (0 MOC(s) verified)", "mocs_total"]
    assert without.stderr.split("\n")[-2] == done.stderr.split("\n")[-2]
    assert SECRET not in done.stderr + (instance / "state" / "source-baselines.json").read_text(encoding="utf-8")


# ---------------------------------------------------------------- when something is missing

def test_an_unreadable_source_is_stored_as_null_and_named(instance, kado):
    suggest_plan(instance)
    del kado.notes[DRESDEN]
    done = build(instance, url_of(kado))
    assert done.returncode == 0
    stored = recorded(instance)
    assert stored[DRESDEN] is None and stored[SLEEP] == body_sha256(text_of(SLEEP))
    (line,) = warnings(instance)
    assert_for_users(line)
    assert DRESDEN in line and SLEEP not in line
    assert SECRET not in done.stderr


def test_many_unreadable_sources_are_counted_not_all_listed(instance, kado):
    paths = [f"{INBOX}N{i:02d}.md" for i in range(12)]
    write_plan(instance, {"action": "suggest", "fresh_sources": [{"path": p} for p in paths]})
    build(instance, url_of(kado))
    (line,) = warnings(instance)
    assert_for_users(line)
    assert "12 inbox notes" in line and paths[4] in line and paths[5] not in line and "7 more" in line


def test_a_kado_that_is_down_stops_nothing(instance, kado):
    suggest_plan(instance)
    url = url_of(kado)
    kado.close()
    done = build(instance, url)
    assert done.returncode == 0 and (instance / "tomo-tmp" / "shared-ctx.json").exists()
    assert recorded(instance) == dict.fromkeys((SLEEP, DRESDEN, TRANSCRIPT, CAPTURE))
    (line,) = warnings(instance)
    assert_for_users(line)


@pytest.mark.parametrize("plan", [None, "{", "[]", '{"action": "suggest", "fresh_sources": 5}'])
def test_without_a_usable_plan_nothing_is_recorded_and_the_log_says_so(instance, kado, plan):
    if plan is not None:
        write_plan(instance, plan)
    done = build(instance, url_of(kado))
    assert done.returncode == 0
    assert kado.tool_calls() == [] and not (instance / "state").exists()
    (line,) = [ln for ln in done.stderr.split("\n") if "baselines" in ln]
    assert line.startswith("[shared-ctx] baselines: ") and "nothing recorded" in line
    assert warnings(instance) == []


def test_an_offline_run_reads_nothing(instance, kado):
    suggest_plan(instance)
    assert build(instance, url_of(kado), "--skip-reconcile").returncode == 0
    assert kado.tool_calls() == [] and not (instance / "state").exists()


def test_outside_an_instance_nothing_is_written(instance, kado, tmp_path):
    suggest_plan(instance)
    elsewhere = tmp_path / "checkout"
    elsewhere.mkdir()
    done = build(instance, url_of(kado), cwd=elsewhere)
    assert done.returncode == 0 and "not run in a Tomo instance" in done.stderr
    assert list(elsewhere.iterdir()) == [] and not (instance / "state").exists()
    assert kado.tool_calls() == [] and warnings(instance) == []


def test_a_damaged_record_is_replaced_and_told_in_plain_words(instance, kado):
    suggest_plan(instance)
    (instance / "state").mkdir()
    (instance / pb.REGISTRY).write_text("{", encoding="utf-8")
    done = build(instance, url_of(kado))
    assert recorded(instance)[SLEEP] == body_sha256(text_of(SLEEP))
    (line,) = warnings(instance)
    assert_for_users(line)
    assert "earlier" in line
    assert "[shared-ctx] baselines: state/source-baselines.json is damaged" in done.stderr


def test_a_record_that_cannot_be_saved_is_told_in_plain_words(instance, kado):
    suggest_plan(instance)
    (instance / "state").write_text("a file in the way", encoding="utf-8")
    done = build(instance, url_of(kado))
    assert done.returncode == 0
    (line,) = warnings(instance)
    assert_for_users(line)
    assert "this run" in line
    assert "[shared-ctx] baselines: state/source-baselines.json " in done.stderr


def test_when_no_source_was_read_only_that_is_told(instance, kado):
    suggest_plan(instance)
    (instance / "state").write_text("a file in the way", encoding="utf-8")
    kado.notes.clear()
    build(instance, url_of(kado))
    (line,) = warnings(instance)
    assert "could not read 4 inbox notes" in line


# ---------------------------------------------------------------- a Kado that does not answer

class SilentKado:
    """``read_note`` raises the given errors in turn, then answers."""

    def __init__(self, *errors):
        self.errors, self.calls = list(errors), 0

    def read_note(self, path):
        self.calls += 1
        if self.errors:
            error = self.errors.pop(0)
            if error is not None:
                raise error
        return {"content": path, "created": 1, "modified": 2, "size": 1}


def record_with(instance, monkeypatch, make_client, count=6) -> dict:
    monkeypatch.chdir(instance)
    write_plan(instance, {"action": "suggest", "fresh_sources": [{"path": f"N{i}.md"} for i in range(count)]})
    pb.record_for_plan(RUN, Path("tomo-tmp/routing-plan.json"), make_client)
    return recorded(instance)


@pytest.mark.parametrize("error", [KadoConnectionError("timed out"), KadoRateLimitError("busy", 429)])
def test_two_unanswered_reads_in_a_row_end_the_waiting(instance, monkeypatch, error):
    client = SilentKado(*[error] * 6)
    assert set(record_with(instance, monkeypatch, lambda: client).values()) == {None}
    assert client.calls == 2


@pytest.mark.parametrize("between", [None, KadoNotFoundError("gone")])
def test_an_answer_in_between_keeps_the_reads_going(instance, monkeypatch, between):
    lost = KadoConnectionError("timed out")
    client = SilentKado(lost, between, lost, between)
    stored = record_with(instance, monkeypatch, lambda: client)
    assert client.calls == 6 and stored["N5.md"] == body_sha256("N5.md")


def test_a_client_that_cannot_be_made_counts_as_not_read(instance, monkeypatch):
    def no_config():
        raise KadoError("Kado token not found")
    assert set(record_with(instance, monkeypatch, no_config).values()) == {None}
