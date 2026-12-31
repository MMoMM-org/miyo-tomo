"""test_live_walk_kado.py — `live_walk.py probe` and `vault-action` against a fake Kado (spec 049 T2.4).

PRD F2-AC2 (the owner's Kados refuse the run's key), F4-AC6 (the tick yields an
approved review document with something to deliver), F4-AC7 (a conflict is
re-read and retried, Kado's rate limit is waited out); spec 050 F2-AC3/F2-AC4
(only a conflict a fresh read can resolve is retried; the error names the cause).

Kado is a fake: a threaded HTTP server on 127.0.0.1 and a free port that speaks
the slice of Kado's MCP surface the module uses (tools/list, kado-read note,
kado-write note with `expectedModified`, kado-delete note), answers in SSE
frames like the real one, refuses unknown keys with 401, and can be told to
answer 429 or to have "the user" edit a note just before the next write.
Every CONFLICT it answers is Kado's real body from `kado_conflict_payloads`. The
owner ports are fakes or a closed port, never 23026/23027. The review document
is rendered by Tomo's own `review_doc.render_document` and read back by
`review_doc_parse.parse_document`.
"""
from __future__ import annotations

import json
import shutil
import socket
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
LIB = REPO / "scripts" / "lib"
CLI = LIB / "live_walk.py"
sys.path.insert(0, str(LIB))
sys.path.insert(0, str(REPO / "tomo" / "scripts"))

import live_walk_kado as lwk  # noqa: E402
from live_walk_common import Refusal  # noqa: E402

from kado_conflict_payloads import KADO_MESSAGES, conflict_body  # noqa: E402

from lib import review_doc as rd  # noqa: E402
from lib import review_doc_parse as rdp  # noqa: E402
from lib import review_sections as rs  # noqa: E402

KEY = "kado_00000000-0000-4000-8000-000000000001"
OTHER_KEY = "kado_ffffffff-ffff-4fff-bfff-ffffffffffff"
DOC = "100 Inbox/2026-W13 Review.md"


# ---------------------------------------------------------------- the fake Kado

class FakeKado:
    """A Kado stand-in: notes in a dict, `modified` from a counter, faults on request."""

    def __init__(self, accepted_keys=(KEY,), port: int = 0):
        self.accepted = set(accepted_keys)
        self.notes: dict[str, dict] = {}
        self.calls: list[tuple[str, str, dict]] = []     # (rpc method, tool name or "", arguments)
        self.rate_limit_next = 0                          # answer the next n requests with 429
        self.edit_before_write = 0                        # the user edits the note before the next n writes
        self.refuse_status = 401                          # the HTTP status for a key it does not accept
        self.fail_write: tuple | None = None              # (result, lands): kado-write answers this error result
        self.conflict_every_delete = False                # "the user" edits the note before every delete
        self.conflict_writes: list = []                   # kado-write answers a CONFLICT with each reason in turn
        self.conflict_deletes: list = []                  # kado-delete answers a CONFLICT with each reason in turn
        self.search_answers: list = []                    # what the next searches find: True the document, False nothing, or an error result
        self.search_default = True                        # what every later search finds
        self._clock = 1_000
        self._lock = threading.Lock()
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
                status, headers, payload = fake.answer(self.headers.get("Authorization", ""), body)
                data = payload.encode("utf-8")
                self.send_response(status)
                for name, value in headers.items():
                    self.send_header(name, value)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        self.server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()

    def tick(self) -> int:
        self._clock += 7
        return self._clock

    def put(self, path: str, content: str) -> None:
        self.notes[path] = {"content": content, "created": self.tick(), "modified": self._clock}

    def tool_calls(self, name: str | None = None) -> list[dict]:
        return [args for method, tool, args in self.calls if method == "tools/call" and name in (None, tool)]

    # -- protocol
    def answer(self, auth: str, body: bytes):
        with self._lock:
            if self.rate_limit_next > 0:
                self.rate_limit_next -= 1
                self.calls.append(("429", "", {}))
                return 429, {"Retry-After": "0", "Content-Type": "application/json"}, '{"error":"rate limited"}'
            if not auth.startswith("Bearer ") or auth[len("Bearer "):] not in self.accepted:
                self.calls.append((str(self.refuse_status), "", {}))
                return self.refuse_status, {"Content-Type": "application/json"}, '{"error":"Unauthorized"}'
            rpc = json.loads(body)
            method = rpc.get("method", "")
            params = rpc.get("params") or {}
            tool, args = params.get("name", ""), params.get("arguments") or {}
            self.calls.append((method, tool, args))
            if method == "tools/list":
                result = {"tools": [{"name": "kado-read"}, {"name": "kado-write"}, {"name": "kado-delete"}]}
            elif method == "tools/call":
                result = self.call(tool, args)
            else:
                return 200, {"Content-Type": "text/event-stream"}, self.sse(
                    {"jsonrpc": "2.0", "id": rpc.get("id"), "error": {"code": -32601, "message": "no method"}})
            return 200, {"Content-Type": "text/event-stream"}, self.sse(
                {"jsonrpc": "2.0", "id": rpc.get("id"), "result": result})

    @staticmethod
    def sse(obj: dict) -> str:
        return f"event: message\ndata: {json.dumps(obj)}\n\n"

    @staticmethod
    def ok(obj: dict) -> dict:
        return {"content": [{"type": "text", "text": json.dumps(obj)}]}

    @staticmethod
    def error(code: str, message: str, reason: str | None = None) -> dict:
        payload = {"code": code, "message": message}
        if reason:
            payload["reason"] = reason
        return {"content": [{"type": "text", "text": json.dumps(payload)}], "isError": True}

    @staticmethod
    def conflict(reason) -> dict:
        """Kado's real CONFLICT tool result for ``reason`` (None leaves the reason out)."""
        return json.loads(conflict_body(reason))["result"]

    def call(self, tool: str, args: dict) -> dict:
        path = args.get("path", "")
        note = self.notes.get(path)
        if tool == "kado-search":
            found = self.search_answers.pop(0) if self.search_answers else self.search_default
            if isinstance(found, dict):
                return found
            return self.ok({"items": [{"path": p, "modified": n["modified"], "frontmatter": {}}
                                      for p, n in self.notes.items() if found and "doc_type: review" in n["content"]]})
        if tool == "kado-read":
            if note is None:
                return self.error("NOT_FOUND", f"Note not found: {path}")
            return self.ok({"path": path, **note, "size": len(note["content"])})
        if tool == "kado-write" and self.fail_write is not None:
            result, lands = self.fail_write
            if lands:
                self.notes[path] = {"content": args["content"], "created": self.tick(), "modified": self._clock}
            return result
        if tool == "kado-write" and self.conflict_writes:
            return self.conflict(self.conflict_writes.pop(0))
        if tool == "kado-delete" and self.conflict_deletes:
            return self.conflict(self.conflict_deletes.pop(0))
        if tool == "kado-write":
            expected = args.get("expectedModified")
            if note is not None and self.edit_before_write > 0:
                self.edit_before_write -= 1
                note["content"] += "the user typed this\n"
                note["modified"] = self.tick()
            if note is not None and expected is None:
                return self.conflict("modified-required")
            if note is not None and expected != note["modified"]:
                return self.conflict("modified-mismatch")
            if note is None and expected is not None:
                return self.error("NOT_FOUND", f"Note not found: {path}")
            created = note["created"] if note else self.tick()
            self.notes[path] = {"content": args["content"], "created": created, "modified": self.tick()}
            return self.ok({"path": path, "created": created, "modified": self._clock})
        if tool == "kado-delete" and note is not None and self.conflict_every_delete:
            note["modified"] = self.tick()
        if tool == "kado-delete":
            if note is None:
                return self.error("NOT_FOUND", f"Note not found: {path}")
            if args.get("expectedModified") != note["modified"]:
                return self.conflict("modified-mismatch")
            del self.notes[path]
            return self.ok({"path": path})
        return self.error("VALIDATION_ERROR", f"unknown tool {tool}")


@pytest.fixture
def kado():
    fake = FakeKado()
    yield fake
    fake.close()


@pytest.fixture(autouse=True)
def fast(monkeypatch):
    """No pacing between sends and a short readiness wait; the module's defaults are for the real Kado."""
    monkeypatch.setattr(lwk, "MIN_INTERVAL_S", 0.0)
    monkeypatch.setattr(lwk, "READY_TIMEOUT_S", 2.0)
    monkeypatch.setattr(lwk, "READY_POLL_S", 0.05)
    monkeypatch.setattr(lwk, "LISTED_TIMEOUT_S", 0.5)
    monkeypatch.setattr(lwk, "LISTED_POLL_S", 0.01)


class HungPort:
    """A port that accepts a connection and never answers."""

    def __init__(self):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(8)
        self.port = self.sock.getsockname()[1]

    def close(self):
        self.sock.close()


def closed_port() -> int:
    """A port nothing listens on: bound, read, closed."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


# ---------------------------------------------------------------- probe

def test_probe_is_ready_writes_in_the_inbox_and_removes_the_test_note(kado):
    owner_a, owner_b = FakeKado(accepted_keys=(OTHER_KEY,)), FakeKado(accepted_keys=(OTHER_KEY,))
    try:
        out = lwk.probe(kado.port, KEY, [owner_a.port, owner_b.port])
    finally:
        owner_a.close()
        owner_b.close()
    assert out["ok"] is True and out["ready"] is True and out["write_ok"] is True
    assert out["owner_refused"] == {str(owner_a.port): True, str(owner_b.port): True}
    writes = kado.tool_calls("kado-write")
    assert len(writes) == 1 and writes[0]["path"].startswith("100 Inbox/")
    deletes = kado.tool_calls("kado-delete")
    assert [d["path"] for d in deletes] == [writes[0]["path"]]
    assert kado.notes == {}                                       # the test note is gone


def test_probe_is_not_ready_before_the_server_answers():
    out = lwk.probe(closed_port(), KEY, [closed_port()])
    assert out["ready"] is False and out["write_ok"] is False and out["ok"] is False


def test_probe_waits_until_the_server_answers(monkeypatch):
    """The run's Kado comes up only at the third wait; probe keeps polling instead of failing on the first try."""
    port = closed_port()
    real_sleep = lwk.time.sleep
    polls: dict = {"n": 0}

    def start_on_third_wait(seconds):
        polls["n"] += 1
        if polls["n"] == 3:
            polls["fake"] = FakeKado(port=port)
        real_sleep(seconds)

    monkeypatch.setattr(lwk.time, "sleep", start_on_third_wait)
    try:
        out = lwk.probe(port, KEY, [closed_port()])
    finally:
        if "fake" in polls:
            polls["fake"].close()
    assert polls["n"] >= 3 and "fake" in polls
    assert out["ready"] is True and out["write_ok"] is True


@pytest.mark.parametrize("owner", ["401", "closed"])
def test_an_owner_port_counts_as_refused_on_401_and_on_a_refused_connection(kado, owner):
    fake = FakeKado(accepted_keys=(OTHER_KEY,)) if owner == "401" else None
    port = fake.port if fake else closed_port()
    try:
        out = lwk.probe(kado.port, KEY, [port])
    finally:
        if fake:
            fake.close()
    assert out["owner_refused"] == {str(port): True} and out["ok"] is True
    if fake:
        assert [c[0] for c in fake.calls] == ["401"]


def test_an_owner_port_that_accepts_the_key_is_not_refused_and_is_never_written(kado):
    owner = FakeKado(accepted_keys=(KEY,))
    try:
        out = lwk.probe(kado.port, KEY, [owner.port])
    finally:
        owner.close()
    assert out["owner_refused"] == {str(owner.port): False}
    assert out["ok"] is False
    assert [method for method, _, _ in owner.calls] == ["tools/list"]     # a list call, nothing written or read
    assert owner.notes == {}


def test_probe_refuses_when_the_run_port_is_an_owner_port(kado):
    with pytest.raises(Refusal):
        lwk.probe(kado.port, KEY, [kado.port])
    assert kado.calls == []


def test_probe_test_note_is_removed_even_when_the_delete_conflicts_once(kado):
    """The probe's delete re-reads on a conflict, so the test note never stays behind."""
    real_call = kado.call
    state = {"bumped": False}

    def bump_before_delete(tool, args):
        if tool == "kado-delete" and not state["bumped"]:
            state["bumped"] = True
            kado.notes[args["path"]]["modified"] = kado.tick()
        return real_call(tool, args)

    kado.call = bump_before_delete
    out = lwk.probe(kado.port, KEY, [closed_port()])
    assert out["write_ok"] is True and kado.notes == {}


# ---------------------------------------------------------------- probe failure branches

@pytest.mark.parametrize("code, result", [("FORBIDDEN", FakeKado.error("FORBIDDEN", "refused by the fake")),
                                          ("CONFLICT", FakeKado.conflict("editor-unsaved"))])
def test_a_refused_probe_write_is_reported_and_leaves_no_note(kado, code, result):
    kado.fail_write = (result, False)
    out = lwk.probe(kado.port, KEY, [closed_port()])
    assert out["ok"] is False and out["ready"] is True and out["write_ok"] is False
    assert out["error"]["step"] == "write" and out["error"]["code"] == code
    assert kado.notes == {}


def test_a_probe_write_that_lands_but_answers_an_error_is_cleaned_up(kado):
    kado.fail_write = (FakeKado.error("INTERNAL_ERROR", "wrote, then failed to answer"), True)
    out = lwk.probe(kado.port, KEY, [closed_port()])
    assert out["write_ok"] is False and out["error"]["step"] == "write"
    assert len(kado.tool_calls("kado-delete")) == 1 and kado.notes == {}


def test_a_probe_delete_that_always_conflicts_fails_after_three_attempts(kado):
    kado.conflict_every_delete = True
    out = lwk.probe(kado.port, KEY, [closed_port()])
    assert out["ok"] is False and out["write_ok"] is False
    assert out["error"] == {"step": "delete", "kind": "KadoConflictError", "code": "CONFLICT",
                            "cause": "modified-mismatch"}
    assert len(kado.tool_calls("kado-delete")) == lwk.CONFLICT_ATTEMPTS == 3


def test_an_owner_port_answering_403_counts_as_refused(kado):
    owner = FakeKado(accepted_keys=(OTHER_KEY,))
    owner.refuse_status = 403
    try:
        out = lwk.probe(kado.port, KEY, [owner.port])
    finally:
        owner.close()
    assert out["owner_refused"] == {str(owner.port): True} and out["owner_status"] == {str(owner.port): "http-403"}


def test_a_hung_owner_port_is_not_refused_and_does_not_hang_the_probe(kado, monkeypatch):
    monkeypatch.setattr(lwk, "REQUEST_TIMEOUT_S", 0.3)
    hung = HungPort()
    try:
        started = lwk.time.monotonic()
        out = lwk.probe(kado.port, KEY, [hung.port])
        elapsed = lwk.time.monotonic() - started
    finally:
        hung.close()
    assert out["owner_refused"] == {str(hung.port): False} and out["ok"] is False
    assert out["owner_status"][str(hung.port)].startswith("error-")
    assert elapsed < 5


# ---------------------------------------------------------------- the tick (F4-AC6)

def rendered_review() -> tuple[str, dict]:
    """A week review document as Tomo renders it, with every box unticked the way a user might leave it."""
    empty = rs.SectionPart(key="s1", heading="Goals", placement="end", landing=rs.Landing("Goals", 3, None), items=[])
    wins = rs.SectionPart(key="s2", heading="Wins", placement="end", landing=rs.Landing("Wins", 3, None),
                          items=[{"text": "won", "links": ["2026-03-24"]}, {"text": "also", "links": ["2026-03-25"]}])
    inp = rd.DocInput(period_name="2026-W13", kind="week", language="en", stem="2026-W13_review", run_id="r-t24",
                      target="Calendar/2026-W13.md", target_exists=True, target_found_elsewhere=None,
                      anchor="Reflections", placement="inside", not_read=[], partly_read=[], month_groups=False,
                      groups={"done": [{"text": "d", "links": ["2026-03-26"]}]}, sections=[empty, wins])
    text, counts = rd.render_document(inp)
    text = text.replace("- [x] ", "- [ ] ")
    meta = {"pass1_links": rdp.link_stems(text), "pass1_total": sum(counts.values()),
            "pass1_sections": [{"key": "s1", "count": 0, "empty": True}, {"key": "s2", "count": 2, "empty": False}]}
    return text, meta


def parsed(text: str, meta: dict) -> rdp.ParsedDoc:
    return rdp.parse_document(text, pass1_links=meta["pass1_links"], pass1_total=meta["pass1_total"],
                              pass1_sections=meta["pass1_sections"])


def test_the_unticked_fixture_is_not_approved_and_delivers_nothing():
    text, meta = rendered_review()
    doc = parsed(text, meta)
    assert doc.approved is False and doc.nothing_to_deliver()


def test_the_tick_gives_an_approved_document_with_something_to_deliver():
    text, meta = rendered_review()
    new, ticked = lwk.tick_text(text, approve=True, sections="first-with-items", items=1)
    doc = parsed(new, meta)
    assert doc.approved is True and not doc.nothing_to_deliver()
    assert doc.warnings == [] and doc.section_problems == []
    assert doc.sections["s2"] is True and doc.sections["s1"] is False       # the empty section stays unticked
    landing = [it.id for it in doc.items if doc.lands(it)]
    assert landing == ["t1"]                                                # exactly `items` items, the first
    assert ticked == {"approved": True, "sections": ["s2"], "items": 1}


def test_the_tick_by_heading_names_the_section():
    text, meta = rendered_review()
    new, ticked = lwk.tick_text(text, approve=True, sections=["Wins"], items=2)
    doc = parsed(new, meta)
    assert [it.id for it in doc.items if doc.lands(it)] == ["t1", "t2"]
    assert ticked["sections"] == ["s2"] and ticked["items"] == 2


def test_approve_without_an_approved_line_is_an_error():
    text, _ = rendered_review()
    without = "\n".join(line for line in text.split("\n") if line != "- [ ] Approved")
    with pytest.raises(lwk.TickError):
        lwk.tick_text(without, approve=True, sections="first-with-items", items=1)


def test_only_the_first_approved_line_is_ticked():
    text, meta = rendered_review()
    doubled = text.replace("- [ ] Approved\n", "- [ ] Approved\n- [ ] Approved\n", 1)
    new, _ = lwk.tick_text(doubled, approve=True, sections="first-with-items", items=1)
    assert new.count("- [x] Approved") == 1 and new.index("- [x] Approved") < new.index("- [ ] Approved")
    assert parsed(new, meta).approved is True


def test_a_crlf_document_is_ticked_and_keeps_its_line_ends():
    text, meta = rendered_review()
    crlf = text.replace("\n", "\r\n")
    new, ticked = lwk.tick_text(crlf, approve=True, sections=["Wins"], items=1)
    assert ticked == {"approved": True, "sections": ["s2"], "items": 1}
    assert new.count("\r\n") == crlf.count("\r\n") and "\n" not in new.replace("\r\n", "")
    doc = parsed(new, meta)
    assert doc.approved is True and [it.id for it in doc.items if doc.lands(it)] == ["t1"]


def test_already_ticked_items_are_skipped_and_the_next_unticked_one_is_ticked():
    text, meta = rendered_review()
    upper = text.replace("- [ ] won ", "- [X] won ", 1)
    new, ticked = lwk.tick_text(upper, approve=True, sections="first-with-items", items=1)
    assert ticked["items"] == 1 and "- [X] won " in new
    assert [it.id for it in parsed(new, meta).items if parsed(new, meta).lands(it)] == ["t1", "t2"]


def test_an_indented_box_and_a_callout_heading_are_not_structure():
    text = ("- [ ] Approved\n"
            "> ## Quoted %%s9%%\n"
            "> - [ ] quoted item %%t8%%\n"
            "- [ ] above every heading %%t7%%\n"
            "## Real %%s1%%\n"
            "- [ ] Use this section %%s1%%\n"
            "  - [ ] indented %%t1%%\n"
            "- [ ] real item %%t2%%\n")
    new, ticked = lwk.tick_text(text, approve=True, sections="first-with-items", items=5)
    assert ticked == {"approved": True, "sections": ["s1"], "items": 1}
    assert "  - [ ] indented %%t1%%" in new and "> - [ ] quoted item %%t8%%" in new
    assert "- [x] real item %%t2%%" in new and "- [ ] above every heading %%t7%%" in new
    with pytest.raises(lwk.TickError):
        lwk.tick_text(text, approve=True, sections=["Quoted"], items=1)


def test_line_separators_inside_a_line_do_not_split_it():
    text, meta = rendered_review()
    odd = text.replace("won (", "won\u2028\x0c (", 1)
    new, _ = lwk.tick_text(odd, approve=True, sections=["Wins"], items=1)
    assert "- [x] won\u2028\x0c (" in new and len(new) == len(odd)


def test_a_tick_without_approve_leaves_the_approved_line_alone():
    text, meta = rendered_review()
    new, _ = lwk.tick_text(text, approve=False, sections="first-with-items", items=1)
    assert parsed(new, meta).approved is False


@pytest.mark.parametrize("sections", ["first-with-items", ["No Such Heading"], ["Goals"]])
def test_a_tick_with_nothing_to_tick_is_an_error(sections):
    text, _ = rendered_review()
    if sections == "first-with-items":
        text = "\n".join(line for line in text.splitlines() if "%%t" not in line) + "\n"
    with pytest.raises(lwk.TickError):
        lwk.tick_text(text, approve=True, sections=sections, items=1)


def test_vault_action_tick_writes_the_ticked_document(kado):
    text, meta = rendered_review()
    kado.put(DOC, text)
    action = {"tick": {"path_from": "doc_path", "path": DOC, "approve": True, "sections": "first-with-items",
                       "items": 1}}
    out = lwk.vault_action(kado.port, KEY, action)
    assert out["ok"] is True and out["path"] == DOC and out["attempts"] == 1 and out["conflict_retries"] == 0
    doc = parsed(kado.notes[DOC]["content"], meta)
    assert doc.approved is True and not doc.nothing_to_deliver()


# ---------------------------------------------------------------- the ticked document is listed (spec 052 T5.2)

LISTED_TICK = {"tick": {"path": DOC, "approve": True, "sections": "first-with-items", "items": 1}}


def test_a_tick_waits_until_kado_lists_the_document_steadily(kado):
    """The next `/review` finds its document by a search over Obsidian's index, which lags behind a write in a vault
    that was just opened. A hit from before the write may vanish again, so one hit is not enough."""
    kado.put(DOC, rendered_review()[0])
    kado.search_answers = [False, True, False, False]
    out = lwk.vault_action(kado.port, KEY, LISTED_TICK)
    assert out["ok"] is True and "error" not in out
    assert len(kado.tool_calls("kado-search")) == 4 + lwk.LISTED_IN_A_ROW and lwk.LISTED_IN_A_ROW > 1
    assert kado.tool_calls("kado-search")[0] == {"operation": "byFrontmatter", "query": "tomo.doc_type=review",
                                                 "limit": 500, "filter": {"path": "100 Inbox"}}


def test_a_ticked_document_kado_never_lists_fails_the_step(kado):
    kado.put(DOC, rendered_review()[0])
    kado.search_default = False
    out = lwk.vault_action(kado.port, KEY, LISTED_TICK)
    assert out["ok"] is False and out["error"]["kind"] == "NotListed"
    assert len(kado.tool_calls("kado-write")) == 1


def test_another_listed_document_does_not_count(kado):
    kado.put(DOC, rendered_review()[0].replace("doc_type: review", "doc_type: other"))
    kado.put("100 Inbox/2026-W12 Review.md", rendered_review()[0])
    assert lwk.vault_action(kado.port, KEY, LISTED_TICK)["error"]["kind"] == "NotListed"


def test_a_search_kado_refuses_fails_the_step(kado):
    kado.put(DOC, rendered_review()[0])
    kado.search_answers = [kado.error("FORBIDDEN", "secret words of Kado")]
    out = lwk.vault_action(kado.port, KEY, LISTED_TICK)
    assert out["ok"] is False and out["error"] == {"kind": "KadoToolError", "code": "FORBIDDEN"}


def test_only_a_written_tick_waits_for_the_listing(kado):
    kado.put("100 Inbox/note.md", "old\n")
    lwk.vault_action(kado.port, KEY, {"replace": {"path": "100 Inbox/note.md", "find": "old", "with": "new"}})
    kado.put(DOC, rendered_review()[0])
    kado.conflict_writes = ["editor-unsaved"]
    assert lwk.vault_action(kado.port, KEY, LISTED_TICK)["ok"] is False
    assert kado.tool_calls("kado-search") == []


# ---------------------------------------------------------------- conflicts and rate limit (F4-AC7)

def test_a_conflict_is_re_read_and_the_tick_re_applied(kado):
    text, meta = rendered_review()
    kado.put(DOC, text)
    kado.edit_before_write = 2
    out = lwk.vault_action(kado.port, KEY, {"tick": {"path": DOC, "approve": True, "sections": "first-with-items",
                                                     "items": 1}})
    assert out["ok"] is True and out["attempts"] == 3 and out["conflict_retries"] == 2
    content = kado.notes[DOC]["content"]
    assert content.count("the user typed this") == 2                        # the user's edits survive
    assert parsed(content, meta).approved is True
    assert len(kado.tool_calls("kado-read")) == 3


def test_a_conflict_on_every_attempt_fails_after_three(kado):
    text, _ = rendered_review()
    kado.put(DOC, text)
    kado.edit_before_write = 10
    out = lwk.vault_action(kado.port, KEY, {"tick": {"path": DOC, "approve": True, "sections": "first-with-items",
                                                     "items": 1}})
    assert out["ok"] is False and out["attempts"] == 3 and out["conflict_retries"] == 2
    assert out["error"] == {"kind": "KadoConflictError", "code": "CONFLICT", "cause": "modified-mismatch"}
    assert len(kado.tool_calls("kado-write")) == 3


def test_a_429_is_waited_out_by_the_client(kado):
    kado.rate_limit_next = 2
    out = lwk.vault_action(kado.port, KEY, {"create": {"path": "100 Inbox/new.md", "content": "# New\n"}})
    assert out["ok"] is True
    assert [c[0] for c in kado.calls] == ["429", "429", "tools/call"]
    assert kado.notes["100 Inbox/new.md"]["content"] == "# New\n"


# ---------------------------------------------------------------- conflict causes (spec 050 F2-AC3, F2-AC4)

RETRIED = [("modified-mismatch", "modified-mismatch"), ("heading-moved", "heading-moved"),
           (None, "unknown"), ("new-thing", "unknown"), (42, "unknown")]
STOPPED = ["editor-unsaved", "already-exists", "modified-required"]
TICK = {"tick": {"path": DOC, "approve": True, "sections": "first-with-items", "items": 1}}


def conflict_error(cause: str) -> dict:
    return {"kind": "KadoConflictError", "code": "CONFLICT", "cause": cause}


def assert_no_kado_message(out: dict) -> None:
    text = json.dumps(out)
    assert "message" not in text
    assert not [m for m in KADO_MESSAGES.values() if m in text or json.dumps(m)[1:-1] in text]


@pytest.mark.parametrize("reason, cause", RETRIED)
def test_a_write_conflict_a_read_can_resolve_is_retried_at_most_three_times(kado, reason, cause):
    kado.put(DOC, rendered_review()[0])
    kado.conflict_writes = [reason] * 10
    out = lwk.vault_action(kado.port, KEY, TICK)
    assert out["ok"] is False and out["attempts"] == 3 and out["conflict_retries"] == 2
    assert out["error"] == conflict_error(cause)
    assert len(kado.tool_calls("kado-read")) == 3 and len(kado.tool_calls("kado-write")) == 3
    assert_no_kado_message(out)


@pytest.mark.parametrize("reason, cause", RETRIED)
def test_a_write_conflict_a_read_can_resolve_succeeds_on_the_retry(kado, reason, cause):
    kado.put(DOC, rendered_review()[0])
    kado.conflict_writes = [reason]
    out = lwk.vault_action(kado.port, KEY, TICK)
    assert out["ok"] is True and out["attempts"] == 2 and out["conflict_retries"] == 1 and "error" not in out


@pytest.mark.parametrize("reason", STOPPED)
@pytest.mark.parametrize("action", [TICK, {"replace": {"path": DOC, "find": "Approved", "with": "Approved"}}])
def test_a_write_conflict_a_read_cannot_resolve_stops_at_once(kado, reason, action):
    kado.put(DOC, rendered_review()[0])
    kado.conflict_writes = [reason] * 10
    out = lwk.vault_action(kado.port, KEY, action)
    assert out["ok"] is False and out["attempts"] == 1 and out["conflict_retries"] == 0
    assert out["error"] == conflict_error(reason)
    assert len(kado.tool_calls("kado-read")) == 1 and len(kado.tool_calls("kado-write")) == 1
    assert_no_kado_message(out)


@pytest.mark.parametrize("reason, cause", RETRIED)
def test_a_delete_conflict_a_read_can_resolve_is_retried_at_most_three_times(kado, reason, cause):
    kado.conflict_deletes = [reason] * 10
    out = lwk.probe(kado.port, KEY, [closed_port()])
    assert out["write_ok"] is False and out["error"] == {"step": "delete", **conflict_error(cause)}
    assert len(kado.tool_calls("kado-delete")) == 3 and len(kado.tool_calls("kado-read")) == 2
    assert_no_kado_message(out)


@pytest.mark.parametrize("reason", STOPPED)
def test_a_delete_conflict_a_read_cannot_resolve_stops_at_once(kado, reason):
    kado.conflict_deletes = [reason] * 10
    out = lwk.probe(kado.port, KEY, [closed_port()])
    assert out["write_ok"] is False and out["error"] == {"step": "delete", **conflict_error(reason)}
    assert len(kado.tool_calls("kado-delete")) == 1 and kado.tool_calls("kado-read") == []
    assert_no_kado_message(out)


# ---------------------------------------------------------------- create, replace, the inbox rule

def test_create_writes_a_new_note_in_the_inbox(kado):
    out = lwk.vault_action(kado.port, KEY, {"create": {"path": "100 Inbox/sub/extra.md", "content": "# Extra\n"}})
    assert out == {"ok": True, "path": "100 Inbox/sub/extra.md", "attempts": 1, "conflict_retries": 0}
    assert "expectedModified" not in kado.tool_calls("kado-write")[0]


def test_create_over_an_existing_note_fails_without_overwriting(kado):
    kado.put("100 Inbox/extra.md", "mine\n")
    out = lwk.vault_action(kado.port, KEY, {"create": {"path": "100 Inbox/extra.md", "content": "theirs\n"}})
    assert out["ok"] is False and kado.notes["100 Inbox/extra.md"]["content"] == "mine\n"
    assert out["error"]["cause"] == "modified-required"


def test_replace_changes_the_literal_text_in_the_inbox(kado):
    kado.put("100 Inbox/note.md", "a (old) b old\n")
    out = lwk.vault_action(kado.port, KEY, {"replace": {"path": "100 Inbox/note.md", "find": "(old)", "with": "new"}})
    assert out["ok"] is True and kado.notes["100 Inbox/note.md"]["content"] == "a new b old\n"
    assert kado.tool_calls("kado-write")[0]["expectedModified"] is not None


def test_replace_whose_text_is_missing_fails_without_writing(kado):
    kado.put("100 Inbox/note.md", "nothing here\n")
    out = lwk.vault_action(kado.port, KEY, {"replace": {"path": "100 Inbox/note.md", "find": "old", "with": "new"}})
    assert out["ok"] is False and kado.tool_calls("kado-write") == []


def test_replace_re_reads_on_a_conflict(kado):
    kado.put("100 Inbox/note.md", "old\n")
    kado.edit_before_write = 1
    out = lwk.vault_action(kado.port, KEY, {"replace": {"path": "100 Inbox/note.md", "find": "old", "with": "new"}})
    assert out["ok"] is True and out["conflict_retries"] == 1
    assert kado.notes["100 Inbox/note.md"]["content"] == "new\nthe user typed this\n"


BAD_PATHS = [
    "200 Notes/x.md", "/100 Inbox/x.md", "100 Inbox", "100 Inbox/", "100 Inbox Old/x.md",
    "100 Inbox/../200 Notes/x.md", "100 Inbox/./x.md", "100 Inbox//x.md", "100 Inbox/sub\\x.md",
    "100 Inbox/x\n.md", "100 Inbox/x\t.md", "100 Іnbox/x.md", "", "100 Inbox/../100 Inbox/x.md",
]
GOOD_PATHS = ["100 Inbox/x.md", "100 Inbox/sub folder/2026-W13 Review.md", "100 Inbox/..x.md"]


@pytest.mark.parametrize("path", BAD_PATHS)
@pytest.mark.parametrize("kind", ["create", "replace", "tick"])
def test_a_path_outside_the_inbox_is_refused_before_any_call(kado, kind, path):
    actions = {"create": {"path": path, "content": "x"}, "replace": {"path": path, "find": "a", "with": "b"},
               "tick": {"path_from": "doc_path", "path": path, "sections": "first-with-items", "items": 1}}
    with pytest.raises(Refusal):
        lwk.vault_action(kado.port, KEY, {kind: actions[kind]})
    assert kado.calls == []


@pytest.mark.parametrize("path", GOOD_PATHS)
def test_an_inbox_path_is_accepted(path):
    assert lwk.is_inbox_path(path) is True


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_the_inbox_rule_agrees_with_the_walk_definition_loader(tmp_path):
    """One rule, two languages: definition.mjs and this module give the same verdict on every case."""
    cases = BAD_PATHS + GOOD_PATHS
    script = tmp_path / "verdicts.mjs"
    loader = (REPO / "scripts" / "live-walk" / "lib" / "definition.mjs").as_uri()
    script.write_text(
        f'import {{ validateWalk }} from "{loader}";\n'
        "const cases = JSON.parse(process.argv[2]);\n"
        "const verdicts = cases.map((path) => {\n"
        "  const walk = {name: 'w', period: '2026-W13', seed: [], end: 'x',\n"
        "    limits: {max_turns: 2, max_cost_usd: 1, turn_timeout_s: 10},\n"
        "    steps: [{send: '/review'}, {vault: {create: {path, content: 'x'}}}]};\n"
        "  try { validateWalk(walk); return true; } catch (error) {\n"
        "    if (error.reason === 'vault_path_outside_inbox') return false; throw error; }\n"
        "});\n"
        "process.stdout.write(JSON.stringify(verdicts));\n", encoding="utf-8")
    proc = subprocess.run(["node", str(script), json.dumps(cases)], capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stderr
    node = json.loads(proc.stdout)
    assert node == [lwk.is_inbox_path(path) for path in cases]
    assert node == [False] * len(BAD_PATHS) + [True] * len(GOOD_PATHS)


@pytest.mark.parametrize("action", [
    {}, {"tick": {}, "create": {}}, {"delete": {"path": "100 Inbox/x.md"}},
    {"create": {"path": "100 Inbox/x.md"}}, {"replace": {"path": "100 Inbox/x.md", "find": "", "with": "b"}},
    {"tick": {"path": DOC, "sections": "first-with-items", "items": 0}},
    {"tick": {"path": DOC, "sections": [], "items": 1}},
    {"tick": {"path_from": "doc_path", "sections": "first-with-items", "items": 1}},
    {"create": {"path": "100 Inbox/x.md", "content": "x", "extra": 1}},
])
def test_a_malformed_action_is_refused(kado, action):
    with pytest.raises(Refusal):
        lwk.vault_action(kado.port, KEY, action)
    assert kado.calls == []


# ---------------------------------------------------------------- the command line

def run_cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(CLI), *args], capture_output=True, text=True, timeout=60)


def test_the_cli_runs_vault_action_and_never_prints_the_key(kado, tmp_path):
    key_file = tmp_path / "kado.key"
    key_file.write_text(KEY, encoding="utf-8")
    action = json.dumps({"create": {"path": "100 Inbox/cli.md", "content": "# CLI\n"}})
    proc = run_cli("vault-action", "--port", str(kado.port), "--key-file", str(key_file), "--action", action)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    lines = proc.stdout.splitlines()
    assert len(lines) == 1 and json.loads(lines[0])["ok"] is True
    assert KEY not in proc.stdout and KEY not in proc.stderr


def test_the_cli_probe_answers_one_json_object(kado, tmp_path):
    key_file = tmp_path / "kado.key"
    key_file.write_text(KEY, encoding="utf-8")
    owner = closed_port()
    proc = run_cli("probe", "--port", str(kado.port), "--key-file", str(key_file), "--owner-ports", str(owner))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    out = json.loads(proc.stdout)
    assert out["ok"] is True and out["owner_refused"] == {str(owner): True}
    assert KEY not in proc.stdout and KEY not in proc.stderr


@pytest.mark.parametrize("argv", [
    ["vault-action", "--port", "1", "--key-file", "/nonexistent/key", "--action", "{}"],
    ["vault-action", "--port", "70000", "--key-file", "K", "--action", "{}"],
    ["vault-action", "--port", "1", "--key-file", "K", "--action", "not json"],
    ["probe", "--port", "1", "--key-file", "K", "--owner-ports", "abc"],
    ["probe", "--port", "1", "--key-file", "K"],
])
def test_the_cli_refuses_bad_arguments_with_exit_2(argv, tmp_path):
    key_file = tmp_path / "kado.key"
    key_file.write_text(KEY, encoding="utf-8")
    argv = [str(key_file) if a == "K" else a for a in argv]
    proc = run_cli(*argv)
    assert proc.returncode == 2, proc.stdout
    out = json.loads(proc.stdout)
    assert out["ok"] is False and KEY not in proc.stdout


def test_an_empty_key_file_is_refused(tmp_path):
    key_file = tmp_path / "kado.key"
    key_file.write_text("  \n", encoding="utf-8")
    proc = run_cli("vault-action", "--port", "1", "--key-file", str(key_file), "--action", "{}")
    assert proc.returncode == 2
