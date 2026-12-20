#!/usr/bin/env python3
# version: 0.1.0
"""test_kado_client_conflict.py — the client raises a typed conflict from Kado's code.

A tool error whose text parses to a JSON object with code CONFLICT becomes a
KadoConflictError carrying Kado's reason, on every write method; anything else
(other codes, non-JSON text that merely mentions CONFLICT) stays a plain
KadoToolError carrying the parsed code or None.

Spec: docs/XDD/specs/050-kado-conflict-reason/ (PRD F1-AC3, F1-AC4; SDD ADR-1)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tomo" / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from kado_conflict_payloads import (  # noqa: E402
    CONFLICT_REASONS, KADO_MESSAGES, conflict_body, conflict_error, error_body, sse_frame,
)
from lib.kado_client import (  # noqa: E402
    KadoClient, KadoConflictError, KadoNotFoundError, KadoToolError, _parse_rpc_response,
)


def _raised_by(body: str, tool: str = "kado-write") -> BaseException:
    with pytest.raises(KadoToolError) as info:
        _parse_rpc_response(body, tool)
    return info.value


@pytest.mark.parametrize("reason", CONFLICT_REASONS)
def test_each_reason_gives_a_conflict_with_that_reason(reason):
    exc = conflict_error(reason)
    assert type(exc) is KadoConflictError
    assert exc.code == "CONFLICT"
    assert exc.reason == reason


@pytest.mark.parametrize("reason", [None, 42, ["editor-unsaved"], {"x": 1}],
                         ids=["missing", "int", "list", "dict"])
def test_missing_or_non_string_reason_gives_conflict_without_reason(reason):
    text = json.dumps({"code": "CONFLICT", "message": "x"} if reason is None
                      else {"code": "CONFLICT", "reason": reason, "message": "x"})
    exc = _raised_by(error_body(text))
    assert isinstance(exc, KadoConflictError)
    assert exc.code == "CONFLICT"
    assert exc.reason is None


def test_conflict_whose_message_says_not_found_is_still_a_conflict():
    text = json.dumps({"code": "CONFLICT", "reason": "modified-mismatch",
                       "message": "File was not found at its old modified time."})
    exc = _raised_by(error_body(text))
    assert isinstance(exc, KadoConflictError)
    assert not isinstance(exc, KadoNotFoundError)
    assert exc.reason == "modified-mismatch"


NON_CONFLICTS = [
    (json.dumps({"code": "VALIDATION_ERROR",
                 "message": "expectedModified mismatch in replace mode"}), "VALIDATION_ERROR"),
    (json.dumps({"code": "IO_ERROR", "message": "CONFLICT while writing"}), "IO_ERROR"),
    ('Kado said {"code":"CONFLICT","reason":"editor-unsaved"} somewhere', None),
    (json.dumps(["CONFLICT"]), None),
    (json.dumps({"code": 409, "message": "CONFLICT"}), None),
]


@pytest.mark.parametrize("text,code", NON_CONFLICTS,
                         ids=["validation-mismatch", "io-conflict-text", "non-json",
                              "json-list", "non-string-code"])
def test_non_conflict_is_a_tool_error_with_parsed_code(text, code):
    exc = _raised_by(error_body(text))
    assert type(exc) is KadoToolError
    assert exc.code == code


def test_str_keeps_the_tool_returned_an_error_form():
    exc = conflict_error("editor-unsaved", tool="kado-write")
    text = json.loads(json.loads(conflict_body("editor-unsaved"))["result"]["content"][0]["text"])
    assert str(exc) == f"kado-write returned an error: {json.dumps(text)}"
    assert KADO_MESSAGES["editor-unsaved"] in str(exc)


def test_not_found_tool_error_is_unchanged():
    body = error_body(json.dumps({"code": "NOT_FOUND", "message": "Note not found: x.md"}))
    with pytest.raises(KadoNotFoundError):
        _parse_rpc_response(body, "kado-read")


# ── every write method, through a mocked transport ──────────────────────────


def _transport_answering(raw: str) -> MagicMock:
    resp = MagicMock()
    resp.read.return_value = raw.encode("utf-8")
    ctx = MagicMock()
    ctx.__enter__.return_value = resp
    ctx.__exit__.return_value = False
    return ctx


WRITE_CALLS = {
    "write_note": lambda c: c.write_note("Inbox/x.md", "body", expected_modified=1),
    "write_file": lambda c: c.write_file("Inbox/x.png", b"\x89PNG", expected_modified=1),
    "write_frontmatter": lambda c: c.write_frontmatter("Inbox/x.md", {"a": 1}, expected_modified=1),
    "delete": lambda c: c._call_tool("kado-delete", {"path": "Inbox/x.md", "expectedModified": 1}),
}


@pytest.mark.parametrize("framing", ["sse", "bare"])
@pytest.mark.parametrize("method", list(WRITE_CALLS))
def test_every_write_method_raises_the_typed_conflict(method, framing):
    body = conflict_body("editor-unsaved")
    raw = sse_frame(body) if framing == "sse" else body
    client = KadoClient(base_url="http://localhost:23026", token="test-token")
    with patch("lib.kado_client.urllib.request.urlopen", return_value=_transport_answering(raw)):
        with pytest.raises(KadoConflictError) as info:
            WRITE_CALLS[method](client)
    assert info.value.reason == "editor-unsaved"
    assert info.value.code == "CONFLICT"
