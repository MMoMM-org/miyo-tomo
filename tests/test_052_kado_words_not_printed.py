"""test_052_kado_words_not_printed.py — what the scripts say when Kado refuses, and what Pass 1 says it will delete (spec 052 T5.5).

Kado's own error text can hold what stands in a note. So every script runs here as the skills call it, against a Kado
that answers each call with such a text, and none of it may reach the terminal or a file. The second part is the
warning about sources Pass 1 could not read: it promised that they stay, while one that is filed whole is deleted.
"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

TESTS_DIR = Path(__file__).resolve().parent
SCRIPTS = TESTS_DIR.parent / "tomo" / "scripts"
sys.path.insert(0, str(TESTS_DIR))
sys.path.insert(0, str(SCRIPTS))

import test_052_baseline_recording as recording  # noqa: E402
from lib import certain_deletions, moc_cache_loader, render_io  # noqa: E402
from lib.guard_text import body_sha256  # noqa: E402
from lib.kado_client import (  # noqa: E402
    KadoAuthError, KadoClient, KadoConflictError, KadoError, KadoNotFoundError, KadoToolError, error_text)
from lib.moc_discovery_common import Candidate  # noqa: E402
from lib.moc_discovery_existing_up import phase65_validate_existing_up  # noqa: E402
from lib.moc_discovery_phase1_io import _write_phase1_emit  # noqa: E402
from test_052_baseline_recording import INBOX, SLEEP, instance, kado  # noqa: E402, F401 — fixtures

PRIVATE = "private words"
REFUSED = json.dumps({"code": "FORBIDDEN", "message": f"Heading not allowed: {PRIVATE}"})
MISSING = json.dumps({"code": "NOT_FOUND", "message": f"Section not found: {PRIVATE}"})
CONFLICT = json.dumps({"code": "CONFLICT", "reason": "editor-unsaved", "message": PRIVATE})
WORDS = f"Input validation error: {PRIVATE}"


def tool_error(text: str) -> str:
    return json.dumps({"jsonrpc": "2.0", "id": 1, "result": {"isError": True, "content": [{"type": "text", "text": text}]}})


BODIES = {
    "refused": tool_error(REFUSED), "missing": tool_error(MISSING), "conflict": tool_error(CONFLICT), "words": tool_error(WORDS),
    "private-code": tool_error(json.dumps({"code": PRIVATE, "message": PRIVATE})),
    "rpc": json.dumps({"jsonrpc": "2.0", "id": 1, "error": {"code": -32602, "message": PRIVATE}}),
    "rpc-code": json.dumps({"jsonrpc": "2.0", "id": 1, "error": {"code": PRIVATE, "message": PRIVATE}}),
    "no-result": json.dumps({"jsonrpc": "2.0", "id": 1, "note": PRIVATE}), "no-json": f"{PRIVATE} and more",
}


@pytest.fixture
def answering():
    """A Kado that gives every call the same answer."""
    servers = []

    def start(body: str) -> str:
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):  # noqa: N802
                self.rfile.read(int(self.headers["Content-Length"]))
                self.send_response(200)
                self.send_header("Content-Length", str(len(body.encode())))
                self.end_headers()
                self.wfile.write(body.encode())

            def log_message(self, *_args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        servers.append(server)
        return f"http://127.0.0.1:{server.server_port}"

    yield start
    for server in servers:
        server.shutdown()
        server.server_close()


@pytest.fixture
def root(instance):  # noqa: F811
    """An instance with what the scripts below read from disk."""
    tmp = instance / "tomo-tmp"
    (tmp / "rendered").mkdir()
    (tmp / "note.md").write_text("Text\n", encoding="utf-8")
    (tmp / "note.json").write_text("{}", encoding="utf-8")
    (tmp / "rendered" / "a.md").write_text("Text\n", encoding="utf-8")
    (tmp / "rendered" / "manifest.json").write_text(json.dumps([{"rendered_file": "a.md"}]), encoding="utf-8")
    (tmp / "rendered" / "instructions.md").write_text("Set\n", encoding="utf-8")
    (tmp / "rendered" / "instructions.json").write_text(json.dumps({"generated": "2026-12-30T10:00:00Z"}), encoding="utf-8")
    (tmp / "inbox-state.jsonl").write_text(
        json.dumps({"item_key": SLEEP, "stem": "Sleep", "path": SLEEP, "status": "done", "run_id": "r"}) + "\n", encoding="utf-8")
    (tmp / "parsed.json").write_text(json.dumps({"confirmed_items": [{
        "id": "S01", "source_path": "Sleep", "item_key": SLEEP, "title": "Sleep", "template": "T/note", "destination": "Notes/",
        "approved": True, "action": None, "tags": [], "parent_moc": None, "parent_mocs": [], "candidate_mocs": [],
        "delete_source": False, "keep_source": False}], "daily_updates": [], "skipped": []}), encoding="utf-8")
    (instance / "config" / "discovery-cache.yaml").write_text(
        'map_notes:\n- {path: "Atlas/Nights.md", title: Nights}\n', encoding="utf-8")
    (instance / "config" / "vault-config.yaml").write_text(
        "profile: miyo\ntags: {prefixes: {}}\nconcepts: {inbox: 100 Inbox/, map_note: {paths: [Atlas/]}}\n"
        "templates: {base_path: T/, mapping: {}}\n", encoding="utf-8")
    return instance


# The client keeps Kado's words out of its errors. Here it does not, so what holds them back is the script alone.
TALKATIVE = """
import runpy, sys
sys.path[:0] = [{scripts!r}, {scripts!r} + "/lib"]
import kado_client, lib.kado_client
def refuse(self, tool="kado", args=None, **_kw):
    if args and args.get("operation") in {answers!r}:
        return {answers!r}[args["operation"]]
    raise sys.modules[type(self).__module__].KadoToolError(tool + " returned an error: " + {words!r}, code="FORBIDDEN")
for module in (kado_client, lib.kado_client):
    setattr(module.KadoClient, {method!r}, refuse)
sys.argv = {argv!r}
runpy.run_path({program!r}, run_name="__main__")
"""


def script(root: Path, url: str, name: str, *argv: str, talkative: str = "", answers: dict | None = None) -> subprocess.CompletedProcess:
    program = str(SCRIPTS / f"{name}.py")
    call = ["-c", TALKATIVE.format(scripts=str(SCRIPTS), words=REFUSED, argv=[program, *argv], program=program,
                                   method=talkative, answers=answers or {})] if talkative else [program, *argv]
    env = {k: v for k, v in os.environ.items() if not k.startswith("KADO_")}
    env.update(KADO_URL=url, KADO_TOKEN="key", PYTHONDONTWRITEBYTECODE="1")
    return subprocess.run([sys.executable, *call], cwd=root, env=env,
                          capture_output=True, text=True, timeout=60)


# Script, its arguments, and what must still be said beside the code: which note or folder it is about. None: it gives no
# cause (render), or it stops with the error itself, which only the client keeps clean (flip).
CALLS = {
    "read a file": ("kado-read-file", ["--vault", SLEEP, "--local", "tomo-tmp/x.md"], SLEEP),
    "write a note": ("kado-write-file", ["--local", "tomo-tmp/note.md", "--vault", SLEEP], "concurrency guard"),
    "write a file": ("kado-write-file", ["--local", "tomo-tmp/note.json", "--vault", f"{INBOX}a.json", "--expected-modified", "1"], "operation=file"),
    "write once": ("kado-write-file", ["--local", "tomo-tmp/note.md", "--vault", SLEEP, "--no-overwrite"], "vault path"),
    "render": ("instruction-render", ["--suggestions", "tomo-tmp/parsed.json", "--output-dir", "tomo-tmp/out",
                                      "--config", "config/vault-config.yaml", "--run-id", "r"], None),
    "upload": ("upload-rendered", ["--rendered-dir", "tomo-tmp/rendered", "--inbox", "100 Inbox", "--upload-delay", "0"], f"{INBOX}a.md"),
    "triage": ("inbox-triage", ["--inbox-path", INBOX, "--output-dir", "tomo-tmp"], f"Triage of {INBOX!r} failed"),
    "check a tick": ("state-promoter", ["check-tick", SLEEP, "suggestions"], SLEEP),
    "flip the state": ("state-promoter", ["flip", SLEEP, "suggestions", "pending-approval", "approved", "r"], None),
    "mark as captured": ("mark-captured", ["--state", "tomo-tmp/inbox-state.jsonl", "--run-id", "r"], SLEEP),
    "build the context": ("shared-ctx-builder", ["--cache", "config/discovery-cache.yaml", "--vault-config", "config/vault-config.yaml",
                                                 "--profiles-dir", str(SCRIPTS.parent / "profiles"), "--run-id", "r",
                                                 "--output", "tomo-tmp/shared-ctx.json"], "'Atlas'"),
    "scan the vault": ("vault-scan", ["--config", "config/vault-config.yaml"], "vault root"),
    "build the MOC tree": ("moc-tree-builder", ["--config", "config/vault-config.yaml", "--output", "tomo-tmp/moc.yaml"], "'Atlas/'"),
    "list the templates": ("note-session", ["match", "--globs=*"], ""),
    "outline a template": ("template-outline", ["--template", "T/note.md"], "T/note.md"),
    "detect an audit": ("garden-audit-detect-suggest", [], "no detection"),
}


@pytest.mark.parametrize("answer", ["refused", "missing", "no-json"])
@pytest.mark.parametrize("name", CALLS)
def test_nothing_of_kados_words_is_printed_or_kept(root, answering, name, answer):
    program, argv, _named = CALLS[name]
    assert_kept_back(root, script(root, answering(BODIES[answer]), program, *argv))


@pytest.mark.parametrize("name", [name for name, call in CALLS.items() if call[2] is not None])
def test_each_script_tells_the_place_and_the_code_and_no_more(root, name):
    program, argv, named = CALLS[name]
    done = script(root, "http://127.0.0.1:1", program, *argv, talkative="_call_tool")
    assert_kept_back(root, done)
    assert named in done.stdout + done.stderr and "FORBIDDEN" in done.stdout + done.stderr, done.stderr


PROPOSAL, AUDIT = f"{INBOX}2026-12-30_1000_moc-proposal-x.md", f"{INBOX}2026-12-30_1000_garden-audit"
AFTER_SOME_ANSWERS = {
    "the proposal cannot be read": ("mark-captured", ["--state", "tomo-tmp/proposal.jsonl", "--run-id", "r"],
                                    {"frontmatter": {"content": {}, "modified": 1}}, 1),
    "the audit cannot be read": ("garden-audit-detect-suggest", [], {"byName": {"items": [{"path": f"{AUDIT}.json", "modified": 1}]}}, 2),
    "a MOC cannot be read": ("moc-tree-builder", ["--config", "config/vault-config.yaml", "--output", "tomo-tmp/moc.yaml"],
                             {"byTag": {"items": [{"path": "Atlas/Nights.md"}]}}, 2),
}


@pytest.mark.parametrize("name", AFTER_SOME_ANSWERS)
def test_a_refusal_after_other_answers_is_told_the_same(root, name):
    (root / "tomo-tmp" / "proposal.jsonl").write_text(json.dumps(
        {"item_key": PROPOSAL, "stem": "x", "path": PROPOSAL, "status": "done", "run_id": "r"}) + "\n", encoding="utf-8")
    program, argv, answers, told = AFTER_SOME_ANSWERS[name]
    done = script(root, "http://127.0.0.1:1", program, *argv, talkative="_call_tool", answers=answers)
    assert_kept_back(root, done)
    assert done.stderr.count("FORBIDDEN") == told, done.stderr


@pytest.mark.parametrize("name", ["read a file", "write a file", "render", "upload", "triage", "mark as captured", "scan the vault",
                                  "build the MOC tree"])
def test_a_client_that_cannot_start_is_told_the_same(root, name):
    program, argv, _named = CALLS[name]
    done = script(root, "http://127.0.0.1:1", program, *argv, talkative="__init__")
    assert_kept_back(root, done)
    assert "FORBIDDEN" in done.stderr and "Traceback" not in done.stderr


def test_daily_entries_alone_go_on_without_a_client(root):
    entry = {"field": "Sleep", "value": "6", "current_value": "7", "accepted": True, "source_stem": "Sleep", "source_item_key": SLEEP}
    (root / "tomo-tmp" / "parsed.json").write_text(json.dumps({
        "confirmed_items": [], "skipped": [], "daily_updates": [{"date": "2026-12-29", "trackers": [entry]}]}), encoding="utf-8")
    done = script(root, "http://127.0.0.1:1", "instruction-render", *CALLS["render"][1], talkative="__init__")
    assert_kept_back(root, done)
    assert "[warn] Cannot connect to Kado: FORBIDDEN" in done.stderr


def _module(name: str):
    spec = importlib.util.spec_from_file_location(f"t55_{name.replace('-', '_')}", SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_the_audit_document_and_the_moc_cache_say_the_code_only(tmp_path, capsys):
    def refused(*_args, **_kw):
        raise KadoToolError(f"kado-graph returned an error: {REFUSED}", code="FORBIDDEN")

    moc = {"path": "Atlas/Nights.md", "stem": "Nights", "kind": "moc", "up_state": "valid", "up_target": None, "topics": [], "tags": []}
    reason = _module("garden-audit").run_scan([moc], graph_audit_fn=refused, list_dir_fn=refused)["skipped_checks_reason"]
    assert reason.count("FORBIDDEN") == 2 and PRIVATE not in reason
    moc_cache_loader.load_moc_cache(str(tmp_path / "none.yaml"), "none.yaml", rebuilder=refused)
    err = capsys.readouterr().err
    assert "rebuild raised: FORBIDDEN" in err and PRIVATE not in err


def test_moc_discovery_says_the_code_only(tmp_path, capsys):
    class Refusing:
        def read_note(self, _path):
            raise KadoToolError(f"kado-read returned an error: {REFUSED}", code="FORBIDDEN")

    note = Candidate(stem="Sleep", path=SLEEP)
    phase65_validate_existing_up([{"items": ["Sleep"]}], [note], Refusing(), {})
    _write_phase1_emit(tmp_path / "phase1.json", "scan", "", "miyo", [note], {}, SimpleNamespace(), Refusing())
    err = capsys.readouterr().err
    assert err.count("FORBIDDEN") == 2 and PRIVATE not in err + (tmp_path / "phase1.json").read_text(encoding="utf-8")


def assert_kept_back(root: Path, done: subprocess.CompletedProcess) -> None:
    assert "usage:" not in done.stderr and "ImportError" not in done.stderr, done.stderr
    assert PRIVATE not in done.stdout + done.stderr, done.stderr
    for path in root.rglob("*"):
        assert not path.is_file() or PRIVATE.encode() not in path.read_bytes(), path


DOCUMENT, A_SET = f"{INBOX}2026-12-27_1200_suggestions.md", f"{INBOX}2026-12-27_1300_instructions.md"
# What Kado finds by property, which of the reads it refuses, and whose reason the plan then stores.
TRIAGE = {
    "the approved document": ("state=pending-approval", "suggestions", DOCUMENT, "read_note", True),
    "its wire": ("state=pending-approval", "suggestions", DOCUMENT, "read_file", True),
    "a document of an earlier run": ("state=approved", "suggestions", DOCUMENT, "read_note", True),
    "a set": ("doc_type=instructions", "instructions", A_SET, "read_frontmatter", False),
    "every embed": ("state=none", "", SLEEP, "list_notes", False),
    "a capture": ("state=none", "", recording.CAPTURE, "read_frontmatter", False),
}


@pytest.mark.parametrize("what", TRIAGE)
def test_the_routing_plan_does_not_hold_them(instance, monkeypatch, capsys, what):  # noqa: F811
    """The runbook shows the drift indicators of the plan to the user."""
    triage = recording.triage
    query, kind, path, read, stored = TRIAGE[what]
    refusal = KadoToolError(f"kado-read returned an error: {REFUSED}", code="FORBIDDEN")
    refused = path[:-3] + ".json" if read == "read_file" else path
    client = triage.FakeKadoClient(
        listdir_items=[triage._listdir_item(p) for p in (SLEEP, path)],
        frontmatter_responses={f"tomo.{query}": [triage._fm_hit(path, kind, query.partition("=")[2])]} if kind else {},
        read_note_responses={DOCUMENT: {"content": triage._suggestions_body(approved=True), "modified": 0}},
        **({f"{read}_errors": {refused: refusal}} if read != "list_notes" else {}))
    if read == "list_notes":
        monkeypatch.setattr(client, read, Mock(side_effect=refusal))
    if what == "a document of an earlier run":
        main = triage._load_module().main
        monkeypatch.setattr(triage, "_load_module", lambda: SimpleNamespace(main=lambda argv, **kw: main([*argv, "--force-pass2"], **kw)))
    plan = recording.triage_plan(instance, client)
    said = capsys.readouterr().err
    assert "FORBIDDEN" in said and PRIVATE not in said + json.dumps(plan)
    assert [d["detail"] for d in plan["drift_indicators"] if d["path"] == path] == ["FORBIDDEN"] * stored


@pytest.mark.parametrize("answer", BODIES)
def test_the_error_itself_does_not_hold_them(answering, answer):
    with pytest.raises(KadoError) as caught:
        KadoClient(answering(BODIES[answer]), "key").read_note(SLEEP)
    assert PRIVATE not in str(caught.value) and PRIVATE not in error_text(caught.value)


@pytest.mark.parametrize("exc, told", [
    (KadoToolError(f"kado-read returned an error: {REFUSED}", code="FORBIDDEN"), "FORBIDDEN"),
    (KadoToolError(f"kado-read returned an error: {WORDS}"), "an error without a code"),
    (KadoToolError(PRIVATE, code=PRIVATE), "an error without a code"),
    (KadoConflictError(PRIVATE, reason="editor-unsaved"), "CONFLICT (editor-unsaved)"),
    (KadoConflictError(PRIVATE, reason=PRIVATE), "CONFLICT"),
    (KadoNotFoundError(PRIVATE), "NOT_FOUND"),
    (KadoAuthError("Check the key."), "Check the key."),
    (OSError("disk full"), "disk full"),
])
def test_what_is_told_of_an_error(exc, told):
    assert error_text(exc) == told


def test_a_wrong_address_still_says_what_to_check(monkeypatch):
    import urllib.error
    import urllib.request

    def not_there(*_args, **_kw):
        raise urllib.error.HTTPError("http://127.0.0.1", 404, PRIVATE, {}, None)

    monkeypatch.setattr(urllib.request, "urlopen", not_there)
    with pytest.raises(KadoNotFoundError) as caught:
        KadoClient("http://127.0.0.1:1", "key").read_note(SLEEP)
    assert "KADO_URL" in error_text(caught.value)


def test_a_reader_with_an_older_error_prints_the_code_only(capsys):
    """The read helpers do not rely on what the client put into the error."""
    class Refusing:
        def read_note(self, _path):
            raise KadoToolError(f"kado-read returned an error: {REFUSED}", code="FORBIDDEN")

        search_by_name = read_note

    assert render_io.read_source(Refusing(), SLEEP) is None
    assert render_io.read_template(Refusing(), "T/note.md") is None and render_io.read_template(Refusing(), "note") is None
    err = capsys.readouterr().err
    assert PRIVATE not in err and err.count(": FORBIDDEN\n") == 3 and SLEEP in err and "T/note.md" in err


# ── What Pass 1 says about a source it could not read ────────────────────────

def unread(root: Path, fake, *gone: str) -> list[str]:
    for path in gone:
        fake.notes.pop(path)
    done = recording.build(root, recording.url_of(fake))
    assert done.returncode == 0, done.stderr
    return recording.warnings(root)


def test_the_warning_does_not_promise_what_pass_2_does_not_keep(instance, kado, tmp_path):  # noqa: F811
    recording.suggest_plan(instance)
    (line,) = unread(instance, kado, SLEEP)
    recording.assert_for_users(line)
    assert SLEEP in line and "will not delete" not in line
    assert "only when a filed note holds the whole text" in line and '"Not deleted"' in line
    # The two things it says, as Pass 2 decides them.
    states = certain_deletions.SourceStates([recording.RUN], instance / "state" / "source-baselines.json")
    assert states.expected(SLEEP)[1] is not None, "kept: its text was not read and is not filed"
    states.add_read(SLEEP, "All of it.\n", "# Sleep\n\nAll of it.\n")
    assert states.expected(SLEEP) == (body_sha256("All of it.\n"), None), "deleted: the filed note holds all of it"
