#!/usr/bin/env python3
# version: 0.5.0
"""live_walk_kado.py — `probe` and `vault-action`: the live walk's calls to the run's own Kado (spec 049 T2.4).

Why this file exists: before a walk starts, the runner must know that the run's
Kado answers, that the run's key may write in the inbox, and that the owner's
Kados refuse that key (PRD F2-AC2). During a walk, a `vault` step edits a note
the way the user would — tick the review document, create or replace a note —
through Kado, never through the file system (F4-AC6, F4-AC7). Both talk to
Kado through Tomo's own client, `tomo/scripts/lib/kado_client.py`, which waits
out a 429.

probe --port P --key-file F --owner-ports 23026,23027 [--read-paths '["<note>", …]']
  -> {ok, ready, write_ok, owner_refused: {"<port>": bool}, owner_status: {"<port>": str}, error?}
  ready    the run's Kado on 127.0.0.1:P answered an MCP `tools/list` with the
           key accepted, polled for at most READY_TIMEOUT_S (each poll waits
           REQUEST_TIMEOUT_S).
  write_ok a uniquely named note was written in `100 Inbox/` and deleted again
           (kado-delete with the `modified` of the write; a conflicting delete
           re-reads and retries when a fresh read can resolve the cause).
           The probe tries the delete whenever the
           write may have landed.
  owner_refused  per owner port: one POST of the MCP `tools/list` method with
           the run's key — it reads no note and writes nothing. HTTP 401/403
           or a refused connection is refused (true); any other answer,
           a 2xx included, is not (false). `owner_status` names what came back.
  unreadable  with `--read-paths` (spec 052) only: `[{path, error}]` for each of
           these notes the run's key cannot read. A walk with a setup of its own
           rests on its seeded notes; one Kado hides would only show as a wrong
           result after paid turns.
  ok       ready and write_ok, every owner port refused and no note unreadable.
  A run port that is one of the owner ports is refused (exit 2).

vault-action --port P --key-file F --action '<json>'
  -> {ok, path, attempts, conflict_retries, ticked?, error?}
  The action is the walk definition's `vault` step object, exactly one of:
    {"tick": {"path": "<vault path>", "path_from"?: "doc_path", "approve"?: bool,
              "sections": "first-with-items" | [heading, ...], "items": n >= 1}}
        The runner resolves `path_from` from the run's trace and adds the
        concrete `path`; this command only uses `path`.
        Ticks, at column 0 only: the first `- [ ] Approved` line when approve
        is true (absent or false leaves that line as it is; no Approved line
        is `ok: false`); in each chosen `## ` section its section box (the
        checkbox carrying the heading's `%%sN%%`) and the first `items` Tomo
        items (checkbox lines carrying `%%tN%%`) that are still unticked —
        `[x]` and `[X]` count as ticked. Lines split on LF only; a CRLF
        line keeps its CR.
        "first-with-items" is the first `## ` section holding a Tomo item; a
        heading is matched on its text without `%%…%%` ids and closing hashes.
        Nothing to tick is `ok: false`.
        After the write it waits until Kado's search for review documents has
        listed this one LISTED_IN_A_ROW times in a row, at most
        LISTED_TIMEOUT_S; else `ok: false`, kind `NotListed`. Tomo finds the
        document by that search, which asks Obsidian's index, and the index
        lags behind in a vault that was just opened (spec 052 T5.2: `/review`
        saw no document 5 s after it was written and read the week again).
    {"create": {"path", "content"}}   a new note; an existing one is not overwritten.
    {"replace": {"path", "find", "with"}}  `find` is literal text; its first
        occurrence is replaced; absent text is `ok: false`.
    {"tick_box": {"file", "label", "below"?}} and
    {"replace_lines": {"file", "find", "with", "count"?}}  (spec 052; what they
        change says `live_walk_user.py`). `file` is a regex on the whole name of
        a file directly in the inbox, because a document of `/inbox` carries the
        time in its name; of several the last by name is meant, the newest. No
        such file is `ok: false`.
  Every action but create reads the note, writes with `expectedModified`, and on a
  CONFLICT whose cause `kado_conflict.retries` accepts (modified-mismatch,
  heading-moved, unknown) re-reads and re-applies, CONFLICT_ATTEMPTS writes in all.
  Any other cause (editor-unsaved, already-exists, modified-required) stops at
  once, with no further read and conflict_retries 0.
  error is {kind, code?, cause?}: the class name, Kado's code, and for a
  KadoConflictError the cause name; never Kado's message.
  Every path must lie strictly below `100 Inbox/` (is_inbox_path, the same rule
  as `scripts/live-walk/lib/definition.mjs`, pinned by a test that runs both);
  a tick's path comes from the model's trace, so it is checked here too.

Duration: a send through KadoClient waits at most 30 s; a 429/503 is retried
4 times with Retry-After honoured up to 60 s. A Kado that hangs from the start
fails `ready` after READY_TIMEOUT_S + REQUEST_TIMEOUT_S (65 s); one that hangs
after `ready` costs the probe two 30 s sends (the write, then the read of the
clean-up); each owner port adds REQUEST_TIMEOUT_S: about 135 s in all with
two owner ports. A Kado that answers 429 with Retry-After 60 to every send
stretches each of the probe's at most 7 sends to 270 s (about 32 min); a
vault-action makes at most 6 sends (about 27 min), a tick the searches of its
wait on top. The caller's subprocess
timeout must sit above the bound it is prepared to wait for.

Both: Kado is 127.0.0.1 only; the key is read from --key-file and never
printed. Exit 0 for a result (ok true or false), exit 2 for wrong arguments
or a refused path (live_walk_common.Refusal).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from typing import Callable, List, Optional, Tuple, Union

from live_walk_common import REPO_ROOT, Refusal
from live_walk_user import EditError, replace_lines, tick_box

_TOMO_SCRIPTS = str(REPO_ROOT / "tomo" / "scripts")
if _TOMO_SCRIPTS not in sys.path:
    sys.path.insert(0, _TOMO_SCRIPTS)

from lib.kado_client import KadoClient, KadoConflictError, KadoError  # noqa: E402
from lib.kado_conflict import cause_of, retries  # noqa: E402
from lib.review_kado_conflict import error_of  # noqa: E402
from lib.review_vault import REVIEW_DOC_QUERY  # noqa: E402

COMMANDS = ("probe", "vault-action")
HOST = "127.0.0.1"
INBOX_FOLDER = "100 Inbox"
PROBE_PREFIX = "live-walk-probe-"
MIN_INTERVAL_S = 0.3            # Kado allows 20 requests per 5 s per IP; stay below it
READY_TIMEOUT_S = 60.0
READY_POLL_S = 0.5
REQUEST_TIMEOUT_S = 5.0        # one tools/list POST, to the run's Kado or an owner's
CONFLICT_ATTEMPTS = 3
LISTED_TIMEOUT_S = 120.0
LISTED_POLL_S = 1.0
LISTED_IN_A_ROW = 3             # a hit from before the write can vanish while Obsidian reads the note again
ACTION_FIELDS = {
    "tick": ({"path", "sections", "items"}, {"path_from", "approve"}),
    "create": ({"path", "content"}, set()),
    "replace": ({"path", "find", "with"}, set()),
    "tick_box": ({"file", "label"}, {"below"}),
    "replace_lines": ({"file", "find", "with"}, {"count"}),
}
BY_NAME = ("tick_box", "replace_lines")      # they name their file by a pattern, not by its path

_CONTROL = re.compile(r"[\x00-\x1f]")
_HEADING = re.compile(r"^## (.*)$")
_BOX = re.compile(r"^- \[([ xX])\] ")
_OPEN_BOX = re.compile(r"^- \[ \] ")
_APPROVED = re.compile(r"^- \[([ xX])\] Approved\s*$")
_SECTION_ID = re.compile(r"%%(s\d{1,3})%%")
_ITEM_ID = re.compile(r"%%t\d+%%")
_IDS = re.compile(r"%%[^%]*%%")


class TickError(Exception):
    """The document holds nothing the tick asked for."""


# ---------------------------------------------------------------- the inbox rule

def is_inbox_path(path: object) -> bool:
    """Strictly below `100 Inbox/`: relative, no backslash, no control character, no `..`/`.`/empty segment."""
    if not isinstance(path, str) or not path:
        return False
    if "\\" in path or _CONTROL.search(path):
        return False
    segments = path.split("/")
    if any(segment in ("..", ".", "") for segment in segments):
        return False
    return len(segments) > 1 and segments[0] == INBOX_FOLDER


def _require_inbox(path: object) -> str:
    if not is_inbox_path(path):
        raise Refusal(f"vault path {json.dumps(path)} does not lie below {INBOX_FOLDER}/")
    return path  # type: ignore[return-value]


# ---------------------------------------------------------------- the tick

def _tick_line(line: str) -> str:
    return _OPEN_BOX.sub("- [x] ", line, count=1)


def _heading_text(text: str) -> str:
    return _IDS.sub("", text).rstrip().rstrip("#").strip()


def _blocks(lines: List[str]) -> List[Tuple[int, int]]:
    """(heading index, end index) of every column-0 `## ` section."""
    starts = [i for i, line in enumerate(lines) if _HEADING.match(line.rstrip("\r"))]
    return [(start, starts[n + 1] if n + 1 < len(starts) else len(lines)) for n, start in enumerate(starts)]


def _items_in(lines: List[str], start: int, end: int) -> List[int]:
    return [i for i in range(start + 1, end)
            if _BOX.match(lines[i]) and _ITEM_ID.search(lines[i]) and not _SECTION_ID.search(lines[i])]


def tick_text(text: str, *, approve: bool, sections: Union[str, List[str]], items: int) -> Tuple[str, dict]:
    """The document with the approval line, the chosen sections' boxes and their first `items` unticked items ticked."""
    lines = text.split("\n")
    blocks = _blocks(lines)
    if sections == "first-with-items":
        chosen = [next((b for b in blocks if _items_in(lines, *b)), None)]
        if chosen[0] is None:
            raise TickError("no section holds a Tomo item")
    else:
        chosen = []
        for heading in sections:
            block = next((b for b in blocks if _heading_text(_HEADING.match(lines[b[0]].rstrip("\r")).group(1))
                          == heading.strip()), None)
            if block is None:
                raise TickError(f"no section is headed {json.dumps(heading)}")
            chosen.append(block)
    keys: List[str] = []
    ticked_items = 0
    for start, end in chosen:
        found = _items_in(lines, start, end)
        if not found:
            raise TickError("a chosen section holds no Tomo item")
        key = _SECTION_ID.search(lines[start])
        if key:
            box = next((i for i in range(start + 1, end)
                        if _BOX.match(lines[i]) and f"%%{key.group(1)}%%" in lines[i]), None)
            if box is not None:
                lines[box] = _tick_line(lines[box])
                keys.append(key.group(1))
        for i in [i for i in found if _OPEN_BOX.match(lines[i])][:items]:
            lines[i] = _tick_line(lines[i])
            ticked_items += 1
    approved = False
    if approve:
        gate = next((i for i, line in enumerate(lines) if _APPROVED.match(line.rstrip("\r"))), None)
        if gate is None:
            raise TickError("the document has no Approved line")
        lines[gate] = _tick_line(lines[gate])
        approved = True
    return "\n".join(lines), {"approved": approved, "sections": keys, "items": ticked_items}


# ---------------------------------------------------------------- Kado

def _client(port: int, key: str) -> KadoClient:
    return KadoClient(base_url=f"http://{HOST}:{port}", token=key, min_interval=MIN_INTERVAL_S)


def _list_tools(port: int, key: str, timeout: float) -> str:
    """One authenticated `tools/list` POST: "ok" for a 2xx, "http-<code>", "connection-refused" or "error-<kind>"."""
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}).encode("utf-8")
    request = urllib.request.Request(
        f"http://{HOST}:{port}/mcp", data=body, method="POST",
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}",
                 "Accept": "application/json, text/event-stream"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            response.read()
            return "ok" if 200 <= response.status < 300 else f"http-{response.status}"
    except urllib.error.HTTPError as error:
        return f"http-{error.code}"
    except urllib.error.URLError as error:
        if isinstance(error.reason, ConnectionRefusedError):
            return "connection-refused"
        return f"error-{type(error.reason).__name__}"
    except ConnectionRefusedError:
        return "connection-refused"
    except OSError as error:
        return f"error-{type(error).__name__}"


def _owner_refused(status: str) -> bool:
    return status in ("http-401", "http-403", "connection-refused")


def _wait_ready(port: int, key: str) -> bool:
    deadline = time.monotonic() + READY_TIMEOUT_S
    while True:
        if _list_tools(port, key, timeout=REQUEST_TIMEOUT_S) == "ok":
            return True
        if time.monotonic() >= deadline:
            return False
        time.sleep(READY_POLL_S)


def _error_of(error: KadoError) -> dict:
    """`error_of`, plus the cause name for a KadoConflictError."""
    out = error_of(error)
    if isinstance(error, KadoConflictError):
        out["cause"] = cause_of(error)
    return out


def _retries(error: KadoError) -> bool:
    """A conflict whose cause a fresh read can resolve."""
    return isinstance(error, KadoConflictError) and retries(cause_of(error))


def _delete_note(client: KadoClient, path: str, modified: Optional[int]) -> None:
    """kado-delete with `expectedModified`; a retryable conflict re-reads the note and tries again."""
    for attempt in range(CONFLICT_ATTEMPTS):
        if modified is None or attempt > 0:
            modified = client.read_note(path)["modified"]
        try:
            # KadoClient has no delete method; its _call_tool is the one way to send kado-delete through it.
            client._call_tool("kado-delete", {"operation": "note", "path": path, "expectedModified": modified})
            return
        except KadoError as error:
            if not _retries(error) or attempt == CONFLICT_ATTEMPTS - 1:
                raise


def _probe_write(port: int, key: str) -> Tuple[bool, Optional[dict]]:
    client = _client(port, key)
    path = f"{INBOX_FOLDER}/{PROBE_PREFIX}{uuid.uuid4().hex}.md"
    written: Optional[dict] = None
    try:
        written = client.write_note(path, "live walk probe: removed right away\n")
    except KadoError as error:
        _remove_if_present(client, path)
        return False, {"step": "write", **_error_of(error)}
    try:
        _delete_note(client, path, written.get("modified") if isinstance(written, dict) else None)
    except KadoError as error:
        return False, {"step": "delete", **_error_of(error)}
    return True, None


def _remove_if_present(client: KadoClient, path: str) -> None:
    """A write that failed may still have landed (a timeout after Kado wrote): never leave the note behind."""
    try:
        _delete_note(client, path, None)
    except KadoError:
        pass


def _unreadable(port: int, key: str, paths: List[str]) -> List[dict]:
    client, found = _client(port, key), []
    for path in paths:
        try:
            client.read_note(path)
        except KadoError as error:
            found.append({"path": path, "error": _error_of(error)})
    return found


def probe(port: int, key: str, owner_ports: List[int], read_paths: Optional[List[str]] = None) -> dict:
    if port in owner_ports:
        raise Refusal(f"the run port {port} is one of the owner ports")
    ready = _wait_ready(port, key)
    write_ok, error = _probe_write(port, key) if ready else (False, {"step": "ready"})
    statuses = {str(owner): _list_tools(owner, key, timeout=REQUEST_TIMEOUT_S) for owner in owner_ports}
    refused = {owner: _owner_refused(status) for owner, status in statuses.items()}
    out = {"ok": ready and write_ok and all(refused.values()), "ready": ready, "write_ok": write_ok,
           "owner_refused": refused, "owner_status": statuses}
    if error is not None:
        out["error"] = error
    if read_paths and ready:
        out["unreadable"] = _unreadable(port, key, read_paths)
        out["ok"] = out["ok"] and not out["unreadable"]
    return out


# ---------------------------------------------------------------- vault-action

def _check_action(action: object) -> Tuple[str, dict]:
    if not isinstance(action, dict) or len(action) != 1:
        raise Refusal(f"an action holds exactly one of {', '.join(ACTION_FIELDS)}")
    name, body = next(iter(action.items()))
    if name not in ACTION_FIELDS or not isinstance(body, dict):
        raise Refusal(f"unknown vault action {json.dumps(name)}")
    required, optional = ACTION_FIELDS[name]
    missing, unknown = required - body.keys(), body.keys() - required - optional
    if missing or unknown:
        raise Refusal(f"{name}: missing {sorted(missing)}, unknown {sorted(unknown)}")
    if name in BY_NAME:
        _check_by_name(name, body)
        return name, body
    _require_inbox(body["path"])
    if name == "tick":
        sections, items = body["sections"], body["items"]
        if not (sections == "first-with-items" or (isinstance(sections, list) and sections
                                                     and all(isinstance(s, str) and s.strip() for s in sections))):
            raise Refusal('tick: sections must be "first-with-items" or a list of headings')
        if not isinstance(items, int) or isinstance(items, bool) or items < 1:
            raise Refusal("tick: items must be an integer >= 1")
        if "approve" in body and not isinstance(body["approve"], bool):
            raise Refusal("tick: approve must be true or false")
        if "path_from" in body and body["path_from"] != "doc_path":
            raise Refusal('tick: path_from must be "doc_path"')
    elif name == "create":
        if not isinstance(body["content"], str):
            raise Refusal("create: content must be text")
    elif not isinstance(body["find"], str) or not isinstance(body["with"], str) or not body["find"]:
        raise Refusal("replace: find must be non-empty text and with must be text")
    return name, body


def _check_by_name(name: str, body: dict) -> None:
    texts = [key for key in body if key not in ("with", "count")]
    if not all(isinstance(body[key], str) and body[key] for key in texts) or not isinstance(body.get("with", ""), str):
        raise Refusal(f"{name}: {', '.join(sorted(texts))} must be non-empty text")
    count = body.get("count", 1)
    if not isinstance(count, int) or isinstance(count, bool) or count < 1:
        raise Refusal(f"{name}: count must be an integer >= 1")
    for key in ("file", "find"):
        try:
            re.compile(body.get(key, ""))
        except re.error as error:
            raise Refusal(f"{name}: {key} is a bad pattern: {error}") from None


def _find_file(client: KadoClient, pattern: str) -> str:
    """The last by name of the files directly in the inbox whose whole name matches ``pattern``."""
    wanted = re.compile(pattern)
    found = [item["path"] for item in client.list_dir(INBOX_FOLDER, depth=1) if item.get("type") == "file"
             and is_inbox_path(item.get("path")) and item["path"].count("/") == 1 and wanted.fullmatch(item["path"].split("/")[1])]
    if not found:
        raise EditError("no inbox file has a name of that pattern")
    return max(found)


def _edit(name: str, body: dict) -> Callable[[str], Tuple[str, dict]]:
    if name == "tick_box":
        return lambda text: (tick_box(text, label=body["label"], below=body.get("below")), {})
    if name == "replace_lines":
        return lambda text: (replace_lines(text, body["find"], body["with"], body.get("count")), {})
    if name == "tick":
        return lambda text: tick_text(text, approve=body.get("approve", False), sections=body["sections"],
                                      items=body["items"])

    def replace(text: str) -> Tuple[str, dict]:
        if body["find"] not in text:
            raise TickError("the text to replace is not in the note")
        return text.replace(body["find"], body["with"], 1), {}
    return replace


def _update(client: KadoClient, path: str, edit: Callable[[str], Tuple[str, dict]]) -> dict:
    """Read, edit, write with `expectedModified`; a retryable CONFLICT re-reads and re-applies the edit."""
    out: dict = {"ok": False, "path": path, "attempts": 0, "conflict_retries": 0}
    for attempt in range(CONFLICT_ATTEMPTS):
        try:
            note = client.read_note(path)
            new, detail = edit(note["content"])
        except (TickError, EditError) as error:
            return {**out, "error": {"kind": type(error).__name__, "message": str(error)}}
        except KadoError as error:
            return {**out, "error": _error_of(error)}
        out["attempts"] = attempt + 1
        try:
            client.write_note(path, new, expected_modified=note["modified"])
        except KadoError as error:
            out["error"] = _error_of(error)
            if _retries(error) and attempt < CONFLICT_ATTEMPTS - 1:
                out["conflict_retries"] += 1
                continue
            return out
        out.pop("error", None)
        return {**out, "ok": True, **({"ticked": detail} if detail else {})}
    return out


def _await_listed(client: KadoClient, path: str) -> Optional[dict]:
    """None once Kado's search lists the review document steadily, else the error of the step."""
    deadline, in_a_row = time.monotonic() + LISTED_TIMEOUT_S, 0
    while True:
        try:
            hits = client.search_by_frontmatter(REVIEW_DOC_QUERY, path_prefix=INBOX_FOLDER)
        except KadoError as error:
            return _error_of(error)
        in_a_row = in_a_row + 1 if any(hit.get("path") == path for hit in hits) else 0
        if in_a_row == LISTED_IN_A_ROW:
            return None
        if time.monotonic() >= deadline:
            return {"kind": "NotListed", "message": f"Kado's search did not list the document within {LISTED_TIMEOUT_S:g} s"}
        time.sleep(LISTED_POLL_S)


def vault_action(port: int, key: str, action: object) -> dict:
    name, body = _check_action(action)
    client = _client(port, key)
    if name in BY_NAME:
        try:
            return _update(client, _find_file(client, body["file"]), _edit(name, body))
        except EditError as error:
            return {"ok": False, "path": None, "attempts": 0, "conflict_retries": 0, "error": {"kind": type(error).__name__, "message": str(error)}}
        except KadoError as error:
            return {"ok": False, "path": None, "attempts": 0, "conflict_retries": 0, "error": _error_of(error)}
    path = body["path"]
    if name == "create":
        out = {"ok": False, "path": path, "attempts": 1, "conflict_retries": 0}
        try:
            client.write_note(path, body["content"])
        except KadoError as error:
            return {**out, "error": _error_of(error)}
        return {**out, "ok": True}
    out = _update(client, path, _edit(name, body))
    if name == "tick" and out["ok"]:
        error = _await_listed(client, path)
        if error is not None:
            return {**out, "ok": False, "error": error}
    return out


# ---------------------------------------------------------------- command line

def _port(text: str) -> int:
    try:
        port = int(text)
    except ValueError:
        raise Refusal(f"port {json.dumps(text)} is not a number") from None
    if not 1 <= port <= 65535:
        raise Refusal(f"port {port} is out of range")
    return port


def _read_key(path: str) -> str:
    try:
        key = Path(path).read_text(encoding="utf-8").strip()
    except OSError as error:
        raise Refusal(f"cannot read the key file: {type(error).__name__}") from None
    if not key or any(ch.isspace() for ch in key):
        raise Refusal("the key file holds no single key")
    return key


def _run_probe(args: argparse.Namespace) -> dict:
    owners = [_port(part.strip()) for part in args.owner_ports.split(",") if part.strip()]
    if not owners:
        raise Refusal("--owner-ports names no port")
    try:
        read = json.loads(args.read_paths)
    except ValueError:
        read = None
    if not isinstance(read, list) or not all(isinstance(path, str) and path for path in read):
        raise Refusal("--read-paths is not a JSON list of paths")
    return probe(_port(args.port), _read_key(args.key_file), owners, read)


def _run_vault_action(args: argparse.Namespace) -> dict:
    port = _port(args.port)
    try:
        action = json.loads(args.action)
    except ValueError:
        raise Refusal("--action is not JSON") from None
    return vault_action(port, _read_key(args.key_file), action)


def register(subparsers) -> None:
    doc = __doc__ or ""
    probe_parser = subparsers.add_parser(
        "probe", help="the run's Kado answers and writes in the inbox; the owner's Kados refuse the key",
        description=doc, formatter_class=argparse.RawDescriptionHelpFormatter)
    probe_parser.add_argument("--port", required=True)
    probe_parser.add_argument("--key-file", required=True)
    probe_parser.add_argument("--owner-ports", required=True, help="comma-separated, e.g. 23026,23027")
    probe_parser.add_argument("--read-paths", default="[]", help="JSON list of notes the run's key must be able to read")
    probe_parser.set_defaults(func=_run_probe)

    action_parser = subparsers.add_parser(
        "vault-action", help="tick, create or edit a note in the inbox through the run's Kado",
        description=doc, formatter_class=argparse.RawDescriptionHelpFormatter)
    action_parser.add_argument("--port", required=True)
    action_parser.add_argument("--key-file", required=True)
    action_parser.add_argument("--action", required=True, help="the walk's vault step object as JSON")
    action_parser.set_defaults(func=_run_vault_action)
