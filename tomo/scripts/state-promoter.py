#!/usr/bin/env python3
# version: 0.3.1
"""state-promoter.py — Detect approval ticks and flip tomo.state via Kado.

Two public functions:
  check_tick(body, doc_type) -> bool
      Detect whether the user has ticked the approval/accept box in a
      Tomo-produced workflow doc body.

  flip_state(client, path, doc_type, from_state, to_state, run_id, ...) -> bool
      Validate the transition, then write_frontmatter with a merge-mode payload.
      On a Kado conflict whose cause retries: re-read, no-op if already at
      to_state, else write once more; a second refusal is PersistentConflictError.
      Any other conflict cause propagates as KadoConflictError without a retry.

CLI mode:
  python3 state-promoter.py check-tick <path> <doc_type>
      exits 0 ticked, 10 not ticked, 11 malformed/unreadable

  python3 state-promoter.py flip <path> <doc_type> <from_state> <to_state> <run_id> [<expected_modified>]
      exits 0 success (or a retried conflict found the state already flipped),
            1 error (transition rejected, or a conflict whose cause is not retried;
              stderr: "state-promoter: conflict (<cause>) on <path>"),
            2 a retried conflict refused again (persistent)

ADR-3 (SDD §Architecture Decisions): orchestrator-embedded logic; this script is
imported by tests AND invoked from the orchestrator via shell.

Spec: docs/XDD/specs/017-tomo-lifecycle-tags/solution.md §Implementation Examples
AC:   AC-3.1, AC-3.2, AC-3.3, AC-3.4, AC-3.5
Conflict recovery by cause: docs/XDD/specs/050-kado-conflict-reason/ (F2-AC1, F2-AC2)
Design notes: docs/tomo/scripts/state-promoter.md
"""
from __future__ import annotations

import datetime
import re
import sys
from datetime import timezone

from lib.kado_client import KadoClient, KadoConflictError, error_text
from lib.kado_conflict import cause_of, retries
from lib.tomo_lifecycle import validate_transition


class PersistentConflictError(KadoConflictError):
    """A retried conflict refused again; ``reason`` is the second refusal's cause."""

    def __init__(self, cause: str):
        super().__init__(f"persistent conflict ({cause})", reason=cause)


# ---------------------------------------------------------------------------
# Patterns
# ---------------------------------------------------------------------------

# suggestions / suggestions-fan: top-level header approval box
_RE_APPROVED = re.compile(r"^\s*-\s+\[x\]\s+Approved", re.MULTILINE | re.IGNORECASE)

# moc-proposal: any cluster's Accept checkbox
_RE_ACCEPT = re.compile(r"^\s*-\s+\[x\]\s+Accept", re.MULTILINE | re.IGNORECASE)


# ---------------------------------------------------------------------------
# check_tick
# ---------------------------------------------------------------------------

def check_tick(body: str, doc_type: str) -> bool:
    """Detect whether the user has ticked the approval/accept box.

    - suggestions, suggestions-fan: looks for "- [x] Approved" line.
    - garden-audit: looks for the top-level "- [x] Approved" line (ADR-1 revised —
      garden-audit now gates on an explicit approve box like suggestions).
    - moc-proposal: looks for ANY "- [x] Accept" line.

    Returns False (not True) on empty body with a warning on stderr.
    """
    if not body or not body.strip():
        print(
            f"state-promoter.check_tick: empty body for doc_type={doc_type!r}; "
            "lifecycle.check_tick_warning: body empty",
            file=sys.stderr,
        )
        return False

    if doc_type in ("suggestions", "suggestions-fan", "garden-audit"):
        return bool(_RE_APPROVED.search(body))
    if doc_type == "moc-proposal":
        return bool(_RE_ACCEPT.search(body))
    # Unknown doc_type: log and return False
    print(
        f"state-promoter.check_tick: unknown doc_type={doc_type!r}; returning False",
        file=sys.stderr,
    )
    return False


# ---------------------------------------------------------------------------
# flip_state
# ---------------------------------------------------------------------------

def flip_state(
    client: KadoClient,
    path: str,
    doc_type: str,
    from_state: str,
    to_state: str,
    run_id: str,
    expected_modified: int | None = None,
) -> bool:
    """Validate transition, then write_frontmatter with merge-mode payload.

    Only `state` and `updated_at` are included in the merge payload — all other
    existing frontmatter keys (doc_type, run_id, source_*, user tags) are
    preserved automatically by Kado's merge mode.

    Returns True on successful transition, False if transition is invalid.

    On a KadoConflictError whose cause retries:
      - Re-read frontmatter; if current state == to_state → idempotent no-op.
      - Else: write once more with the new modified value; a second conflict
        raises PersistentConflictError.
    A conflict whose cause does not retry propagates unchanged.
    """
    if not validate_transition(doc_type, from_state, to_state):
        print(
            f"state-promoter.flip_state: lifecycle.transition_rejected "
            f"doc_type={doc_type!r} {from_state!r}→{to_state!r}",
            file=sys.stderr,
        )
        return False

    try:
        _write_state(client, path, to_state, expected_modified)
    except KadoConflictError as exc:
        if not retries(cause_of(exc)):
            raise
        _retry_after_conflict(client, path, to_state)
    return True


def _write_state(
    client: KadoClient, path: str, to_state: str, expected_modified: int | None,
) -> None:
    """Merge-write ``tomo.state`` and ``tomo.updated_at`` only."""
    tomo_block = {
        "state": to_state,
        "updated_at": datetime.datetime.now(timezone.utc).isoformat(),
    }
    client.write_frontmatter(
        path,
        frontmatter={"tomo": tomo_block},
        mode="merge",
        expected_modified=expected_modified,
    )


def _retry_after_conflict(client: KadoClient, path: str, to_state: str) -> None:
    """Re-read; no-op if already at ``to_state``, else write once more."""
    latest = client.read_frontmatter(path)
    current_state = (latest.get("content") or {}).get("tomo", {}).get("state")
    if current_state == to_state:
        return  # already flipped by someone else; idempotent no-op
    try:
        _write_state(client, path, to_state, latest.get("modified"))
    except KadoConflictError as exc:
        raise PersistentConflictError(cause_of(exc)) from None


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _cli_check_tick(argv: list[str]) -> int:
    """check-tick <path> <doc_type> — exit 0 ticked, 10 not, 11 malformed."""
    if len(argv) < 2:
        print("Usage: state-promoter.py check-tick <path> <doc_type>", file=sys.stderr)
        return 11
    path, doc_type = argv[0], argv[1]
    try:
        client = KadoClient()
        note = client.read_note(path)
        body = note.get("content", "")
    except Exception as exc:
        print(f"state-promoter: failed to read {path!r}: {error_text(exc)}", file=sys.stderr)
        return 11
    result = check_tick(body, doc_type)
    return 0 if result else 10


def _cli_flip(argv: list[str]) -> int:
    """flip <path> <doc_type> <from_state> <to_state> <run_id> [expected_modified]."""
    if len(argv) < 5:
        print(
            "Usage: state-promoter.py flip <path> <doc_type> <from_state> <to_state> "
            "<run_id> [expected_modified]",
            file=sys.stderr,
        )
        return 1
    path, doc_type, from_state, to_state, run_id = argv[:5]
    expected_modified: int | None = None
    if len(argv) >= 6:
        try:
            expected_modified = int(argv[5])
        except ValueError:
            print(
                f"state-promoter: expected_modified must be an integer, got {argv[5]!r}",
                file=sys.stderr,
            )
            return 1

    client = KadoClient()
    try:
        success = flip_state(
            client, path, doc_type, from_state, to_state, run_id,
            expected_modified=expected_modified,
        )
    except PersistentConflictError as exc:
        print(f"state-promoter: persistent conflict ({exc.reason}) on {path}", file=sys.stderr)
        return 2
    except KadoConflictError as exc:
        print(f"state-promoter: conflict ({cause_of(exc)}) on {path}", file=sys.stderr)
        return 1
    return 0 if success else 1


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    if not args:
        print("Usage: state-promoter.py <check-tick|flip> ...", file=sys.stderr)
        return 1
    cmd, rest = args[0], args[1:]
    if cmd == "check-tick":
        return _cli_check_tick(rest)
    if cmd == "flip":
        return _cli_flip(rest)
    print(f"state-promoter: unknown command {cmd!r}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
