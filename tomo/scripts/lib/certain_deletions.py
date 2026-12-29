# certain_deletions.py — which inbox sources Tomo may ask Hashi to delete.
# version: 0.4.0
"""Decides per source which text its deletion rests on, and takes out the deletions without one (spec 052).

A source may only go while its text is the one whose content was filed. That is the text Pass 2 read when a
filed note holds it whole, otherwise the text the analysis read (``source_baselines``). Whenever Tomo has
neither, a read failed, or the source has text no hash covers (``text_at_top``), it stays and the user is told why.

Every deletion passes ``withhold_uncertain_deletes``, whichever builder made it, so none can skip the check. A
deletion it keeps gets the hash as ``expected_body_sha256``, which Hashi compares before it deletes.

Design notes: docs/tomo/scripts/lib/certain_deletions.md
"""
from __future__ import annotations

from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

from lib import action_dependencies, source_baselines
from lib.guard_text import body_lines, body_sha256
from lib.pass1_baselines import REGISTRY
from lib.render_emit import _origin_key
from lib.render_helpers import resolve_source_path
from lib.text_at_top import has_text_at_top

# With the causes of source_baselines.why_uncertain, the keys of render_helpers._KEPT_SOURCE_REASONS.
UNREAD_NOW = "unread-now"
NOT_FILED = "not-filed"
TRANSCRIPT_KEPT = "transcript-kept"
CONTENT_LEFT_OUT = "content-left-out"         # given by render_dependents


def carried_verbatim(source: str, filed: str) -> bool:
    """Whether the body of ``filed`` holds the body of ``source``: whole lines, in one piece, never an empty one."""
    wanted, held = body_lines(source), body_lines(filed)
    size = len(wanted)
    return size > 0 and any(held[at:at + size] == wanted for at in range(len(held) - size + 1))


class SourceStates:
    """What this Pass 2 run learned about the inbox sources, on top of what Pass 1 recorded."""

    def __init__(self, run_ids: Iterable[str], registry: Path = REGISTRY):
        self._run_ids = list(run_ids)
        self._registry = registry
        self._carried: Dict[str, str] = {}
        self._blocked: Dict[str, str] = {}

    def add_read(self, path: str, content: Optional[str], filed: str) -> None:
        """A note ``filed`` was rendered from ``content``, the text of ``path``; None when it was unreadable."""
        if content is None:
            self._blocked.setdefault(_origin_key(path), UNREAD_NOW)
        elif has_text_at_top(content):
            self._blocked.setdefault(_origin_key(path), source_baselines.TEXT_AT_TOP)
        elif carried_verbatim(content, filed):
            self._carried[_origin_key(path)] = body_sha256(content)

    def add_not_filed(self, approved: Iterable[dict], made: Iterable[dict], inbox_path: str) -> None:
        """Block the source of every approved note that is not in the manifest ``made``."""
        done = {(entry.get("id"), entry.get("item_key")) for entry in made}
        for item in approved:
            if not item.get("template") or not item.get("source_path"):
                continue
            if (item.get("id"), item.get("item_key")) not in done:
                path = resolve_source_path(item.get("item_key"), item["source_path"], inbox_path)
                self._blocked.setdefault(_origin_key(path), NOT_FILED)

    def expected(self, path: str) -> Tuple[Optional[str], Optional[str]]:
        """``(hash of the body the source must still have, None)``, or ``(None, cause)`` when it has to stay.

        ``(None, None)`` for a file that is no note: it may go, and there is no text to compare.
        """
        key = _origin_key(path)
        if key in self._blocked:
            return None, self._blocked[key]
        if not path.lower().endswith(".md"):
            return None, None
        found = self._carried.get(key) or source_baselines.lookup(self._registry, path, self._run_ids)
        if found:
            return found, None
        return None, source_baselines.why_uncertain(self._registry, path, self._run_ids)


def withhold_uncertain_deletes(actions: List[dict], states: SourceStates) -> Tuple[List[dict], List[dict]]:
    """``(actions without the uncertain deletions, one record with a cause per deletion taken out)``.

    Each deletion of a note that is kept gets its ``expected_body_sha256``; another file has no text to compare.
    Call it on the complete list, before the guards that take out moves.
    """
    kept: List[dict] = []
    withheld: List[dict] = []
    for action in actions:
        if action.get("action") != "delete_source":
            kept.append(action)
            continue
        expected_hash, cause = states.expected(action["source_path"])
        if cause is not None:
            withheld.append(_record(action, cause))
            continue
        if expected_hash is not None:
            action["expected_body_sha256"] = expected_hash
        kept.append(action)
    # Only an audio file depends on a deletion: that of its transcript.
    dependents = action_dependencies.withdraw(kept, {entry["id"] for entry in withheld})
    return kept, withheld + [_record(action, TRANSCRIPT_KEPT) for action in dependents]


def _record(action: dict, cause: str) -> dict:
    return {"id": action.get("id"), "source_path": action.get("source_path"),
            "reason": action.get("reason"), "cause": cause}
