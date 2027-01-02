# version: 0.19.2
"""kado_client.py — Lightweight MCP client for Kado's StreamableHTTP transport.

Communicates with the Kado MCP server via JSON-RPC 2.0 over HTTP POST /mcp.
Uses Python stdlib only (urllib.request, json) — no external dependencies.

Configuration (in priority order):
  1. Arguments to KadoClient.__init__
  2. Environment variables: KADO_URL, KADO_TOKEN
  3. .mcp.json in the current working directory

Usage:
  from lib.kado_client import KadoClient
  client = KadoClient()
  items = client.list_dir("Calendar")
  note  = client.read_note("Calendar/2026-03-31.md")

  # Verify connectivity
  python3 -m lib.kado_client --test
"""

import http.client
import json
import os
import random
import re
import sys
import time
import urllib.error
import urllib.request

# ── Constants ──────────────────────────────────────────────────────────────────

_DEFAULT_TIMEOUT = 30  # seconds
_RETRY_STATUSES = {429, 503}
_MAX_RETRIES = 4
_RETRY_BACKOFF_BASE = 0.5  # seconds
_RETRY_BACKOFF_CAP = 10.0  # seconds
_RETRY_AFTER_CAP = 60.0  # seconds — upper bound on an honored Retry-After header


# ── Exceptions ─────────────────────────────────────────────────────────────────

class KadoError(Exception):
    """Base exception for all Kado client errors."""


class KadoConnectionError(KadoError):
    """Raised when the server is unreachable."""


class KadoAuthError(KadoError):
    """Raised on 401/403 responses."""


class KadoNotFoundError(KadoError):
    """Raised when the requested resource does not exist (404 or MCP not-found)."""


class KadoToolError(KadoError):
    """Raised when the MCP tool returns isError: true; ``code`` is Kado's code or None."""

    def __init__(self, message: str, code: str | None = None):
        super().__init__(message)
        self.code = code


class KadoConflictError(KadoToolError):
    """Raised on Kado's CONFLICT; ``reason`` is Kado's cause string or None."""

    def __init__(self, message: str, reason: str | None = None):
        super().__init__(message, code="CONFLICT")
        self.reason = reason


class KadoBudgetExhausted(KadoError):
    """Raised when ``attempt_gate`` refuses a send; nothing was sent."""


class KadoRateLimitError(KadoError):
    """Raised when a 429 or 503 outlasts every retry; ``status`` is the HTTP code."""

    def __init__(self, message: str, status: int):
        super().__init__(message)
        self.status = status


# ── What may be printed of an error ───────────────────────────────────────────

_ENDPOINT_NOT_FOUND = (
    "Kado endpoint not found (HTTP 404). "
    "Check that KADO_URL points to the right server and port."
)
_CODE = re.compile(r"[A-Za-z][A-Za-z_-]{0,39}")


def error_text(exc: BaseException) -> str:
    """What a script may print or store of ``exc``: of Kado's answer the code only, never its words.

    Kado's message can hold what stands in a note, a heading for example. The
    other errors are worded by this client and stay as they are. The classes are
    known by name, because some scripts import this module under a second name.
    """
    kinds = {cls.__name__ for cls in type(exc).__mro__}
    if "KadoToolError" in kinds:
        code, reason = (_token(getattr(exc, field, None)) for field in ("code", "reason"))
        return f"{code or 'an error without a code'}{f' ({reason})' if reason else ''}"
    if "KadoNotFoundError" in kinds and str(exc) != _ENDPOINT_NOT_FOUND:
        return "NOT_FOUND"
    return str(exc)


def _token(value: object) -> str | None:
    """``value`` when it is a code such as ``FORBIDDEN`` or ``editor-unsaved`` and cannot be a sentence."""
    return value if isinstance(value, str) and _CODE.fullmatch(value) else None


# ── Call accounting ───────────────────────────────────────────────────────────

def observed_call_count(client) -> int | None:
    """Round trips ``client`` reports having made, or None if it does not count.

    Callers that record a run's real Kado cost read the number here rather than
    reaching for ``_req_id``, and degrade to an unmeasured run rather than
    failing when handed a client that keeps no count.
    """
    value = getattr(client, "call_count", None)
    return value if isinstance(value, int) else None


# ── Client ─────────────────────────────────────────────────────────────────────

class KadoClient:
    """Lightweight MCP client for the Kado vault gateway.

    Wraps the three Kado MCP tools (kado-read, kado-search, kado-write) as
    typed Python methods. Pagination is handled automatically: search methods
    follow the cursor until the result set is exhausted.
    """

    def __init__(
        self,
        base_url: str = None,
        token: str = None,
        attempt_gate=None,
        min_interval: float = 0.0,
    ):
        """Initialise the client.

        Parameters
        ----------
        base_url:
            Base URL of the Kado MCP server, e.g. ``http://host.docker.internal:37022``.
            Defaults to the ``KADO_URL`` environment variable, or falls back to
            ``.mcp.json`` discovery.
        token:
            Bearer token for the Kado API key.
            Defaults to the ``KADO_TOKEN`` environment variable, or falls back to
            ``.mcp.json`` discovery.
        attempt_gate:
            Optional ``Callable[[], bool]`` asked before every HTTP send.
        min_interval:
            Minimum seconds between sends; 0 disables pacing.
        """
        resolved_url, resolved_token = _resolve_config(base_url, token)
        if not resolved_url:
            raise KadoError(
                "Kado base URL not found. Set KADO_URL env var, pass base_url=, "
                "or add a .mcp.json with kado URL in the current directory."
            )
        if not resolved_token:
            raise KadoError(
                "Kado token not found. Set KADO_TOKEN env var, pass token=, "
                "or add a .mcp.json with kado token in the current directory."
            )

        # Normalize endpoint: tolerate URLs that already include /mcp so we don't
        # end up with /mcp/mcp. Installer writes the full URL in .mcp.json.
        normalized = resolved_url.rstrip("/")
        if not normalized.endswith("/mcp"):
            normalized += "/mcp"
        self._endpoint = normalized
        self._token = resolved_token
        self._req_id = 0
        # Round trips this client has made. Public and separate from _req_id:
        # _req_id is a JSON-RPC identifier whose meaning this client does not
        # own, so a caller keying a persistent record to it breaks the moment
        # anything else increments or resets it.
        self.call_count = 0
        # HTTP sends, retries included; call_count keeps counting logical calls.
        self.attempt_count = 0
        # Consulted before every send; False raises KadoBudgetExhausted.
        self.attempt_gate = attempt_gate
        # Minimum seconds between sends (monotonic clock).
        self.min_interval = min_interval
        self._last_send: float | None = None
        # Seconds slept before 429/503 retries (Retry-After or backoff).
        self.retry_wait_s = 0.0
        # Seconds slept by _pace to keep sends min_interval apart.
        self.pace_wait_s = 0.0

    # ── Public API ─────────────────────────────────────────────────────────────

    def read_note(self, path: str) -> dict:
        """Read note content.

        Returns
        -------
        dict with keys: content (str), created (int), modified (int), size (int)
        """
        return self._call_read("note", path)

    def note_exists(self, path: str) -> bool:
        """Cheap existence probe for a note via a 1-char partial read.

        Issues a ``kado-read operation=note`` with ``mode=firstXChars,
        limit=1`` so Kado returns at most one code point instead of the whole
        body — the response is discarded; only success vs. ``NOT_FOUND``
        matters. Kado still raises ``KadoNotFoundError`` for an absent note
        under a partial read (spec 007), so the absence signal is unchanged.

        The caller is responsible for ``.md`` normalisation and for any
        fail-open policy on transport/validation errors: a definitive absence
        returns ``False``; any other Kado error propagates.

        Returns
        -------
        bool — ``True`` if the note exists, ``False`` on ``KadoNotFoundError``.
        """
        try:
            self._call_read("note", path, mode="firstXChars", limit=1)
        except KadoNotFoundError:
            return False
        return True

    def read_file(self, path: str) -> dict:
        """Read a non-markdown file (audio, PDF, image, JSON, …) as bytes.

        Kado returns the file content base64-encoded. Callers typically want
        the raw bytes — use :meth:`read_file_bytes` for that convenience.

        Returns
        -------
        dict with keys: content (str — base64), created (int), modified (int),
        size (int)
        """
        return self._call_read("file", path)

    def read_file_bytes(self, path: str) -> bytes:
        """Read a non-markdown file and return its raw bytes (base64 decoded).

        Convenience wrapper around :meth:`read_file`. Use for audio, images,
        binaries — anywhere the caller needs the decoded payload.
        """
        import base64
        result = self.read_file(path)
        content_b64 = result.get("content") or ""
        return base64.b64decode(content_b64)

    def read_frontmatter(self, path: str) -> dict:
        """Read frontmatter as a parsed dict.

        Returns
        -------
        dict with keys: content (dict), created (int), modified (int), size (int)
        """
        result = self._call_read("frontmatter", path)
        # content is returned as a JSON string — parse it if it's still a string
        if isinstance(result.get("content"), str):
            try:
                result["content"] = json.loads(result["content"])
            except json.JSONDecodeError:
                pass  # leave as-is if not valid JSON
        return result

    def read_inline_fields(self, path: str) -> dict:
        """Read Dataview inline fields (``key:: value``) as a parsed dict.

        Calls kado-read with operation=dataview-inline-field.

        Parameters
        ----------
        path:
            Vault-relative path of the note, e.g. ``"200 Notes/some-note.md"``.

        Returns
        -------
        dict mapping inline field names to their values, e.g.
        ``{"up": ["[[MOC Root]]"], "status": ["active"]}``.
        An empty dict is returned when the note carries no inline fields.
        """
        return self._call_read("dataview-inline-field", path)

    def list_notes(
        self,
        path: str,
        *,
        fields: list[str] | None = None,
        depth: int | None = None,
        limit: int = 500,
        filter: dict | None = None,
    ) -> list[dict]:
        """List notes under a vault path via kado-search operation=listNotes.

        Returns richer per-note metadata than list_dir: links, headings, tags, etc.

        Parameters
        ----------
        path:
            Vault-relative folder path, e.g. ``"200 Notes/"``.
        fields:
            Optional subset of enrichment fields to request, e.g.
            ``["links", "headings", "tags"]``.  When ``None`` (default) the
            ``fields`` key is omitted from the request and Kado returns its
            default field set.
        depth:
            Maximum recursion depth.  ``None`` (default) recurses without limit.
        limit:
            Per-request page size for cursor-based pagination.  Defaults to 500.
            This is NOT a total-result cap — all pages are followed and merged,
            so the returned list may exceed ``limit``.
        filter:
            Optional Kado universal filter object, sent verbatim on every page,
            e.g. ``{"createdAfter": 1774828800000, "createdBefore": 1775433599999}``
            (Unix milliseconds; also ``modifiedAfter``/``modifiedBefore``,
            ``path``, ``tags``, ``frontmatter``).  ``None`` omits the key.
        """
        return self._search_all(
            "listNotes", path=path, depth=depth, limit=limit, fields=fields,
            filter=filter,
        )

    def list_dir(self, path: str = "/", *, depth: int = None, limit: int = 500) -> list:
        """List items under a vault path.

        Returns both files and folders, each carrying a ``type`` field
        (``'file'`` or ``'folder'``).  Folder items have zero-valued
        ``size``, ``created``, ``modified`` — guard on
        ``item['type'] == 'file'`` before using stat fields.

        Parameters
        ----------
        path:
            Vault-relative path, e.g. ``"Calendar"``.
            Use ``"/"`` (default) for the vault root.
        depth:
            Maximum recursion depth.  ``1`` returns direct children only.
            ``None`` (default) recurses without limit.
        limit:
            Page size for Kado's cursor-based pagination.
        """
        return self._search_all("listDir", path=path or "/", depth=depth, limit=limit)

    def search_by_tag(self, tag: str, limit: int = 500) -> list:
        """Find notes that carry the given tag.

        Returns
        -------
        list of dicts, each with at minimum: path (str)
        """
        return self._search_all("byTag", query=tag, limit=limit)

    def search_by_name(self, query: str, limit: int = 500) -> list:
        """Find notes whose filename matches the query/glob.

        Returns
        -------
        list of dicts, each with at minimum: path (str)
        """
        return self._search_all("byName", query=query, limit=limit)

    def resolve_stem_to_path(self, stem: str) -> "str | None":
        """Resolve a note stem to its vault path, or None if not found.

        The note spelled exactly so, else in another case, else a file that is
        no note but has that name, with or without its extension. Never a hit
        that only contains the name: Kado byName matches substrings.
        """
        # Imported here: some scripts load this module as top-level `kado_client`.
        from lib.vault_paths import note_named, path_named

        paths = [r["path"] for r in self.search_by_name(stem)]
        names = [(p.rsplit("/", 1)[-1], p) for p in paths if not p.lower().endswith(".md")]
        return (note_named(paths, stem) or path_named(names, stem)
                or path_named([(name.rsplit(".", 1)[0], p) for name, p in names], stem))

    def path_exists(self, path: str) -> bool:
        """Check whether a vault path exists.

        Routes the existence probe by extension: ``.md`` notes via
        :meth:`read_frontmatter` (the cheap metadata read), non-``.md`` files
        (``.base``, ``.canvas``, ``.json`` …) via :meth:`read_file`. This split
        is required because Kado's ``operation=frontmatter``/``note`` reject a
        non-``.md`` path with VALIDATION_ERROR — not NOT_FOUND — so a uniform
        ``.md`` probe makes the check error out (rather than return ``False``)
        for every non-markdown path. Returns ``False`` only on a genuine
        NOT_FOUND of the path; any other Kado error propagates to the caller,
        also an endpoint that is not there.
        """
        try:
            if path.lower().endswith(".md"):
                self.read_frontmatter(path)
            else:
                self.read_file(path)
            return True
        except KadoNotFoundError as exc:
            if str(exc) == _ENDPOINT_NOT_FOUND:
                raise
            return False

    def search_by_content(self, query: str, limit: int = 500) -> list:
        """Find notes whose body contains the query string.

        Returns
        -------
        list of dicts, each with at minimum: path (str)
        """
        return self._search_all("byContent", query=query, limit=limit)

    def list_tags(self, limit: int = 500) -> list:
        """List all tags with their note counts.

        Returns
        -------
        list of dicts, each with: tag (str), count (int)
        """
        return self._search_all("listTags", limit=limit)

    def write_note(
        self, path: str, content: str, expected_modified: int = None
    ) -> dict:
        """Write (create or overwrite) a note.

        Parameters
        ----------
        path:
            Vault-relative path, e.g. ``Inbox/new-note.md``.
        content:
            Full Markdown content to write.
        expected_modified:
            Optional optimistic-concurrency guard. Pass the ``modified`` timestamp
            from a previous read to prevent overwriting concurrent edits.

        Returns
        -------
        dict with the server response (typically: path, modified).
        """
        args: dict = {"operation": "note", "path": path, "content": content}
        if expected_modified is not None:
            args["expectedModified"] = expected_modified
        return self._call_tool("kado-write", args)

    def write_file(
        self, path: str, data: bytes, expected_modified: int = None
    ) -> dict:
        """Write (create or overwrite) a binary-or-non-markdown file.

        Kado's `kado-write` operation="note" requires a markdown file —
        attempting to write .json/.yaml/binary fails with INTERNAL_ERROR.
        operation="file" accepts any content as base64. Use this for JSON
        instruction sets, YAML configs, images, PDFs, etc.

        Parameters
        ----------
        path:
            Vault-relative path, e.g. ``Inbox/2026-04-21_1200_instructions.json``.
        data:
            File content as bytes. Will be base64-encoded for transport.
        expected_modified:
            Optional optimistic-concurrency guard (same semantics as write_note).

        Returns
        -------
        dict with the server response.
        """
        import base64
        encoded = base64.b64encode(data).decode("ascii")
        args: dict = {"operation": "file", "path": path, "content": encoded}
        if expected_modified is not None:
            args["expectedModified"] = expected_modified
        return self._call_tool("kado-write", args)

    def write_frontmatter(
        self,
        path: str,
        frontmatter: dict,
        mode: str = "merge",
        expected_modified: int | None = None,
    ) -> dict:
        """Write frontmatter via kado-write operation=frontmatter.

        Parameters
        ----------
        path:
            Vault-relative path of the note to update.
        frontmatter:
            Dict of frontmatter keys to write. mode='merge' deep-merges with
            existing frontmatter (arrays replace, scalars replace, untouched
            keys preserved). mode='replace' clears the block and writes verbatim.
        mode:
            'merge' (default) or 'replace'.
        expected_modified:
            Optimistic-concurrency guard. Pass the ``modified`` timestamp from
            a previous read to prevent overwriting concurrent edits.

        Returns
        -------
        dict with keys: path (str), modified (int).

        Raises
        ------
        KadoConflictError  — Kado refused the write (CONFLICT; ``.reason`` says why).
        KadoToolError      — other tool-level errors.
        """
        args: dict = {
            "operation": "frontmatter",
            "path": path,
            # Kado uses "content" as the universal payload slot across
            # operations (note → markdown, file → base64, frontmatter →
            # dict). Our 2026-05-20 handoff proposed "frontmatter" as the
            # field name, but Kado implemented consistent with their
            # existing convention. Field name discovered via F-47 live
            # test 2026-05-22 — VALIDATION_ERROR "missing required field
            # 'content'" was the symptom.
            "content": frontmatter,
            "mode": mode,
        }
        if expected_modified is not None:
            args["expectedModified"] = expected_modified
        return self._call_tool("kado-write", args)

    def graph(self, operation: str, path: str, limit: int | None = None) -> list[dict]:
        """Link-graph walk from one note → its ``nodes`` list.

        ``operation`` is one of backlinks | outgoing | neighbors | related |
        dangling. Nodes are ``{path, relation, via?, count?}``; ``path`` is a
        resolved vault path, except for ``dangling`` where it is the raw link
        text. Kado omits resolved nodes outside the key's scope. ``limit``
        omitted returns all nodes.
        """
        args: dict = {"operation": operation, "path": path}
        if limit is not None:
            args["limit"] = limit
        res = self._call_tool("kado-graph", args)
        return res.get("nodes", []) if isinstance(res, dict) else []

    def graph_audit(self, *, include: list | None = None, limit: int | None = None) -> dict:
        """Vault-wide link audit → {"orphans":[{path}], "deadLinks":[{source,target,count}], "total":{...}}.

        Concatenates orphans-first-then-deadLinks across cursor pages; retry/backoff
        inherited from _call_tool.

        Parameters
        ----------
        include:
            Optional list of result categories to return, e.g. ``["orphans"]``.
            Omitted from the request when ``None``.
        limit:
            Optional page size for cursor-based pagination.
            Omitted from the request when ``None``.

        Returns
        -------
        dict with keys:
            orphans   — list of {path} dicts, concatenated across all pages
            deadLinks — list of {source, target, count} dicts, concatenated across all pages
            total     — summary counts from the final page
        """
        orphans, dead_links, total, cursor = [], [], None, None
        while True:
            args: dict = {}
            if include is not None:
                args["include"] = include
            if limit is not None:
                args["limit"] = limit
            if cursor is not None:
                args["cursor"] = cursor
            res = self._call_tool("kado-graph-audit", args)
            page_orphans = res.get("orphans", [])
            page_dead_links = res.get("deadLinks", [])   # NB: camelCase
            orphans.extend(page_orphans)
            dead_links.extend(page_dead_links)
            total = res.get("total", total)
            cursor = res.get("cursor")
            if not cursor or (not page_orphans and not page_dead_links):
                break
        return {"orphans": orphans, "deadLinks": dead_links, "total": total}

    def search_by_frontmatter(
        self,
        query: str,
        *,
        path_prefix: str | None = None,
        modified_after: int | None = None,
        limit: int = 500,
    ) -> list[dict]:
        """Search via kado-search operation=byFrontmatter.

        Parameters
        ----------
        query:
            Frontmatter query string, e.g. ``"tomo.state=pending-approval"``.
        path_prefix:
            Optional vault path prefix to restrict results (passed as
            ``filter.path``).
        modified_after:
            Optional Unix-ms lower bound on ``modified`` (passed as
            ``filter.modifiedAfter``). Requires Kado 0.11.0+.
        limit:
            Maximum number of results to return. Defaults to 500.

        Returns
        -------
        list of dicts, each with: path (str), modified (int), frontmatter (dict).
        """
        base_args: dict = {
            "operation": "byFrontmatter",
            "query": query,
            "limit": limit,
        }

        filter_block: dict = {}
        if path_prefix is not None:
            filter_block["path"] = path_prefix
        if modified_after is not None:
            filter_block["modifiedAfter"] = modified_after
        if filter_block:
            base_args["filter"] = filter_block

        all_items: list = []
        cursor: str | None = None

        while True:
            args = dict(base_args)
            if cursor is not None:
                args["cursor"] = cursor

            result = self._call_tool("kado-search", args)
            page_items = result.get("items", [])
            all_items.extend(page_items)

            next_cursor = result.get("nextCursor") or result.get("cursor")
            if not next_cursor or not page_items:
                break
            cursor = next_cursor

        return all_items

    def test_connection(self) -> bool:
        """Verify connectivity by listing the vault root.

        Returns
        -------
        True if the server responds successfully, False otherwise.
        Prints a human-readable status line to stdout.
        """
        try:
            items = self.list_dir("/", depth=1, limit=1)
            print(f"[kado] Connection OK — root contains {len(items)} item(s) (page 1)")
            return True
        except KadoConnectionError as exc:
            print(f"[kado] Connection FAILED — {exc}", file=sys.stderr)
        except KadoAuthError as exc:
            print(f"[kado] Auth FAILED — {exc}", file=sys.stderr)
        except KadoError as exc:
            print(f"[kado] Error — {error_text(exc)}", file=sys.stderr)
        return False

    # ── Internal helpers ───────────────────────────────────────────────────────

    def _call_read(
        self, operation: str, path: str, *, mode: str = None, limit: int = None
    ) -> dict:
        """Call kado-read and return the parsed result dict.

        ``mode``/``limit`` drive Kado's partial-read modes (spec 007); both are
        omitted from the payload when ``None`` so a plain read is byte-for-byte
        the legacy full read.
        """
        args = {"operation": operation, "path": path}
        if mode is not None:
            args["mode"] = mode
        if limit is not None:
            args["limit"] = limit
        return self._call_tool("kado-read", args)

    def _search_all(
        self,
        operation: str,
        *,
        query: str = None,
        path: str = None,
        depth: int = None,
        limit: int = 500,
        fields: list[str] | None = None,
        filter: dict | None = None,
    ) -> list:
        """Call kado-search, following cursors until all pages are collected.

        ``filter`` (Kado's universal filter object) is repeated on every page:
        the cursor is a bare offset and carries no filter of its own.
        """
        all_items: list = []
        cursor: str = None

        while True:
            args: dict = {"operation": operation, "limit": limit}
            if query is not None:
                args["query"] = query
            if path is not None:
                args["path"] = path
            if depth is not None:
                args["depth"] = depth
            if fields is not None:
                args["fields"] = fields
            if filter is not None:
                args["filter"] = filter
            if cursor is not None:
                args["cursor"] = cursor

            result = self._call_tool("kado-search", args)
            page_items = result.get("items", [])
            all_items.extend(page_items)

            next_cursor = result.get("nextCursor") or result.get("cursor")
            if not next_cursor or not page_items:
                break
            cursor = next_cursor

        return all_items

    def _pace(self) -> None:
        """Sleep so that sends are at least ``min_interval`` apart, then stamp the send."""
        if self.min_interval > 0 and self._last_send is not None:
            wait = self._last_send + self.min_interval - time.monotonic()
            if wait > 0:
                self.pace_wait_s += wait
                time.sleep(wait)
        self._last_send = time.monotonic()

    def _call_tool(self, tool_name: str, arguments: dict) -> dict:
        """Send a JSON-RPC 2.0 tools/call request and return the parsed result.

        Raises
        ------
        KadoConnectionError  — server unreachable, or the exchange broke (timeout,
                               reset, truncated body: OSError / HTTPException)
        KadoAuthError        — 401/403 HTTP response
        KadoNotFoundError    — 404 HTTP response or tool not-found error
        KadoToolError        — MCP tool returned isError: true
        KadoRateLimitError   — 429/503 outlasted the retries; ``.status`` holds the code
        KadoError            — any other protocol/server error
        KadoBudgetExhausted  — attempt_gate refused a send; nothing was sent
        """
        self._req_id += 1
        # Before the request, not after: a call that raises still consumed a
        # round trip and must still be counted.
        self.call_count += 1
        payload = {
            "jsonrpc": "2.0",
            "id": self._req_id,
            "method": "tools/call",
            "params": {"name": tool_name, "arguments": arguments},
        }

        body = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            self._endpoint,
            data=body,
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self._token}",
                "Accept": "application/json, text/event-stream",
            },
        )

        raw = None
        for attempt in range(_MAX_RETRIES + 1):
            if self.attempt_gate is not None and not self.attempt_gate():
                raise KadoBudgetExhausted(
                    f"Kado attempt budget exhausted before {tool_name}"
                )
            self.attempt_count += 1
            self._pace()
            try:
                with urllib.request.urlopen(req, timeout=_DEFAULT_TIMEOUT) as resp:
                    raw = resp.read().decode("utf-8")
                break
            except urllib.error.HTTPError as exc:
                if exc.code in (401, 403):
                    raise KadoAuthError(
                        f"Kado rejected the request (HTTP {exc.code}). "
                        "Check that KADO_TOKEN matches the configured API key."
                    ) from exc
                if exc.code == 404:
                    raise KadoNotFoundError(_ENDPOINT_NOT_FOUND) from exc
                if exc.code in _RETRY_STATUSES and attempt < _MAX_RETRIES:
                    delay = _retry_delay(exc, attempt)
                    print(
                        f"[kado-retry] HTTP {exc.code} on {tool_name}, "
                        f"attempt {attempt + 1}/{_MAX_RETRIES}, sleeping {delay:.1f}s",
                        file=sys.stderr,
                    )
                    self.retry_wait_s += delay
                    time.sleep(delay)
                    continue
                if exc.code in _RETRY_STATUSES:
                    raise KadoRateLimitError(
                        f"HTTP {exc.code} from Kado: {exc.reason} (after {_MAX_RETRIES} retries)",
                        status=exc.code,
                    ) from exc
                raise KadoError(f"HTTP {exc.code} from Kado: {exc.reason}") from exc
            except urllib.error.URLError as exc:
                reason = str(exc.reason)
                if "refused" in reason.lower() or "timed out" in reason.lower():
                    raise KadoConnectionError(
                        f"Cannot reach Kado at {self._endpoint}. "
                        f"Is the server running? ({reason})"
                    ) from exc
                raise KadoConnectionError(
                    f"Network error reaching {self._endpoint}: {reason}"
                ) from exc
            except (OSError, http.client.HTTPException) as exc:
                raise KadoConnectionError(
                    f"Transport error talking to {self._endpoint}: {type(exc).__name__}"
                ) from exc

        # Handle SSE-framed responses (StreamableHTTP may return
        # "event: message\ndata: {…}\n\n" instead of bare JSON).
        raw = _unwrap_sse(raw)
        return _parse_rpc_response(raw, tool_name)


# ── Config resolution ──────────────────────────────────────────────────────────

def _resolve_config(base_url: str | None, token: str | None) -> tuple[str, str]:
    """Resolve base_url and token from args → env → .mcp.json fallback."""
    resolved_url = base_url or os.environ.get("KADO_URL")
    resolved_token = token or os.environ.get("KADO_TOKEN")

    if resolved_url and resolved_token:
        return resolved_url, resolved_token

    # Fall back to .mcp.json in the current directory
    mcp_json_path = os.path.join(os.getcwd(), ".mcp.json")
    if os.path.isfile(mcp_json_path):
        try:
            with open(mcp_json_path, encoding="utf-8") as fh:
                mcp_cfg = json.load(fh)
            url, tok = _extract_from_mcp_json(mcp_cfg)
            resolved_url = resolved_url or url
            resolved_token = resolved_token or tok
        except (OSError, json.JSONDecodeError, KeyError):
            pass  # best-effort

    return resolved_url, resolved_token


def _extract_from_mcp_json(cfg: dict) -> tuple[str | None, str | None]:
    """Extract Kado URL and token from a parsed .mcp.json structure.

    Supports three formats:
    1. Claude Code HTTP MCP: {mcpServers: {kado: {url, headers: {Authorization: "Bearer X"}}}}
    2. Claude Code env format: {mcpServers: {kado: {url, env: {KADO_TOKEN: X}}}}
    3. Bare format: {kado: {url, token}}
    """
    servers = cfg.get("mcpServers", {})
    kado_server = servers.get("kado") or servers.get("miyo-kado")
    if kado_server:
        url = kado_server.get("url")

        # Format 1: headers.Authorization: "Bearer <token>"
        headers = kado_server.get("headers", {})
        auth = headers.get("Authorization") or headers.get("authorization")
        if auth and isinstance(auth, str) and auth.startswith("Bearer "):
            return url, auth[len("Bearer "):].strip()

        # Format 2: env.KADO_TOKEN
        env_block = kado_server.get("env", {})
        tok = env_block.get("KADO_TOKEN") or env_block.get("token")
        if tok:
            return url, tok

        # URL found but no token in either location
        return url, None

    # Format 3: bare {kado: {url, token}}
    bare = cfg.get("kado", {})
    return bare.get("url"), bare.get("token")


# ── Retry helpers ─────────────────────────────────────────────────────────────

def _retry_delay(exc: urllib.error.HTTPError, attempt: int) -> float:
    """Compute sleep duration before next retry.

    Honors the Retry-After response header (delta-seconds form) when present
    and numeric, clamped to [0, _RETRY_AFTER_CAP] — the upper clamp guards
    against a misbehaving server stalling the pipeline for an arbitrary time.
    The HTTP-date form of Retry-After (RFC 7231) is NOT parsed; it falls back
    to exponential backoff. Backoff is capped at _RETRY_BACKOFF_CAP and given
    bounded jitter (×[0.5, 1.0]) so concurrent clients hitting a rate-limited
    Kado do not re-collide on identical retry offsets.
    """
    header_val = exc.headers.get("Retry-After") if exc.headers else None
    if header_val is not None:
        try:
            return float(min(_RETRY_AFTER_CAP, max(0, int(header_val))))
        except (ValueError, TypeError):
            pass  # HTTP-date form unsupported — fall through to backoff
    base = min(_RETRY_BACKOFF_CAP, _RETRY_BACKOFF_BASE * (2 ** attempt))
    return base * random.uniform(0.5, 1.0)


# ── Response parsing ───────────────────────────────────────────────────────────

def _unwrap_sse(raw: str) -> str:
    """Extract the JSON payload from an SSE-framed response.

    StreamableHTTP may return the JSON-RPC response wrapped as::

        event: message
        data: {"jsonrpc":"2.0", ...}

    This function extracts the ``data:`` line content.  If the response
    is already bare JSON (starts with ``{``), it is returned unchanged.
    """
    stripped = raw.strip()
    if stripped.startswith("{") or stripped.startswith("["):
        return stripped  # already bare JSON

    # Collect all "data:" lines and join them (multi-line SSE payloads)
    data_lines = []
    for line in stripped.splitlines():
        if line.startswith("data: "):
            data_lines.append(line[6:])
        elif line.startswith("data:"):
            data_lines.append(line[5:])
    if data_lines:
        return "".join(data_lines)

    # Fallback — return as-is and let the JSON parser report the error
    return raw


def _error_code_reason(text: str) -> tuple:
    """Kado's ``code`` and ``reason`` from a tool-error text; None unless a string."""
    try:
        payload = json.loads(text)
    except (json.JSONDecodeError, TypeError):
        return None, None
    fields = (payload.get("code"), payload.get("reason")) if isinstance(payload, dict) else (None, None)
    return tuple(v if isinstance(v, str) else None for v in fields)


def _tool_error(tool_name: str, code: str | None, reason: str | None) -> str:
    """The text of a tool error. Kado's message stays out: an uncaught error prints its text too."""
    told = {name: _token(value) for name, value in (("code", code), ("reason", reason)) if _token(value)}
    return f"{tool_name} returned an error" + (f": {json.dumps(told)}" if told else "")


def _parse_rpc_response(raw: str, tool_name: str) -> dict:
    """Parse a JSON-RPC 2.0 response and extract the tool result.

    MCP content format::

        result.content[0].text  →  JSON string with actual data

    Raises
    ------
    KadoToolError   — MCP tool returned isError: true (KadoConflictError on code CONFLICT)
    KadoError       — malformed response or JSON-RPC level error
    """
    try:
        rpc = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise KadoError(f"Non-JSON response from Kado ({len(raw)} characters)") from exc

    # JSON-RPC level error (e.g. method not found, invalid params)
    if "error" in rpc:
        err = rpc["error"]
        code = err.get("code") if isinstance(err, dict) else None
        raise KadoError(f"JSON-RPC error from Kado ({code if isinstance(code, int) else 'no code'})")

    result = rpc.get("result")
    if result is None:
        raise KadoError("Unexpected Kado response (no result field)")

    # MCP tool-level error
    if result.get("isError"):
        content = result.get("content", [])
        msg = content[0].get("text", "(no message)") if content else "(no message)"
        code, reason = _error_code_reason(msg)
        if code == "CONFLICT":
            raise KadoConflictError(_tool_error(tool_name, code, reason), reason=reason)
        if "not found" in msg.lower():
            what = "Path not found" if "path not found" in msg.lower() else "not found"
            raise KadoNotFoundError(f"{tool_name}: {what}")
        raise KadoToolError(_tool_error(tool_name, code, reason), code=code)

    # Extract text payload
    content = result.get("content", [])
    if not content:
        return {}

    text = content[0].get("text", "")
    if not text:
        return {}

    # Parse JSON payload if the text looks like JSON
    stripped = text.strip()
    if stripped.startswith(("{", "[")):
        try:
            return json.loads(stripped)
        except json.JSONDecodeError:
            pass

    # Plain text — return as {content: text}
    return {"content": text}


# ── CLI entry point ────────────────────────────────────────────────────────────

def _main() -> None:
    import argparse

    parser = argparse.ArgumentParser(
        description="Kado MCP client — test connectivity and basic operations."
    )
    parser.add_argument(
        "--test", action="store_true", help="Test connection to Kado (default action)"
    )
    parser.add_argument("--url", default=None, help="Override Kado base URL")
    parser.add_argument("--token", default=None, help="Override Kado bearer token")
    args = parser.parse_args()

    try:
        client = KadoClient(base_url=args.url, token=args.token)
    except KadoError as exc:
        print(f"[kado] Configuration error: {exc}", file=sys.stderr)
        sys.exit(1)

    ok = client.test_connection()
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    _main()
