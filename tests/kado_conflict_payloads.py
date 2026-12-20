#!/usr/bin/env python3
# version: 0.2.0
"""kado_conflict_payloads.py — the one way tests build a Kado conflict.

Every test conflict is Kado's real JSON-RPC error body (as of Kado 1.5.0) fed
through the client's real `_parse_rpc_response`, so a fake can never raise a
conflict the production parser would not. KADO_MESSAGES holds Kado's message
texts verbatim; they exist only to prove that no decision reads them.

Sources (Kado, read-only): src/mcp/response-mapper.ts mapError,
src/core/concurrency-guard.ts, src/obsidian/note-adapter.ts.

Spec: docs/XDD/specs/050-kado-conflict-reason/ (ADR-5)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tomo" / "scripts"))

from lib.kado_client import KadoConflictError, _parse_rpc_response  # noqa: E402

SAMPLE_PATH = "100 Inbox/2026-W51 Review.md"

KADO_MESSAGES = {
    "modified-mismatch": "File was updated in the background. Re-read before retrying.",
    "modified-required": (
        "expectedModified is required when updating an existing file. "
        "Read the file first to get the current modified timestamp."
    ),
    "editor-unsaved": (
        f"File {SAMPLE_PATH} is open in the editor with unsaved changes. "
        "Save or close it (Obsidian auto-saves about 2 s after the last keystroke), "
        "then re-read and retry."
    ),
    "heading-moved": 'Heading "Notes" moved since it was indexed. Re-read the note and retry.',
    "already-exists": f"Note already exists: {SAMPLE_PATH}",
}

CONFLICT_REASONS = tuple(KADO_MESSAGES)


def error_body(text: str, req_id: int = 1) -> str:
    """A JSON-RPC response whose tool result is isError with ``text`` as content[0]."""
    return json.dumps({"jsonrpc": "2.0", "id": req_id, "result": {
        "isError": True, "content": [{"type": "text", "text": text}]}})


def conflict_text(reason, message: str | None = None) -> str:
    """Kado's CONFLICT payload text; ``reason=None`` leaves the key out (Kado <= 1.4).

    ``message`` overrides Kado's text for ``reason`` (default: Kado's own, or the
    modified-mismatch text for a reason Kado does not send).
    """
    payload: dict = {"code": "CONFLICT"}
    if reason is not None:
        payload["reason"] = reason
    if message is None:
        message = KADO_MESSAGES.get(reason, KADO_MESSAGES["modified-mismatch"])
    payload["message"] = message
    payload["_hints"] = [{"why": "ignored by Tomo"}]
    return json.dumps(payload)


def conflict_body(reason, req_id: int = 1, message: str | None = None) -> str:
    """The full JSON-RPC body Kado answers a conflicting write with."""
    return error_body(conflict_text(reason, message), req_id)


def sse_frame(body: str) -> str:
    """``body`` framed the way Kado's StreamableHTTP transport sends it."""
    return f"event: message\ndata: {body}\n\n"


def conflict_error(reason, tool: str = "kado-write", message: str | None = None) -> KadoConflictError:
    """A KadoConflictError produced by the real _parse_rpc_response from Kado's payload."""
    try:
        _parse_rpc_response(conflict_body(reason, message=message), tool)
    except KadoConflictError as exc:
        return exc
    raise AssertionError("_parse_rpc_response did not raise KadoConflictError")
