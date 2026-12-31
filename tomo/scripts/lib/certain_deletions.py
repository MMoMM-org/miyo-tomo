# certain_deletions.py — which inbox sources Tomo may ask Hashi to delete.
# version: 0.7.0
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
from typing import Callable, Dict, Iterable, List, Optional, Set, Tuple

from lib import action_dependencies, source_baselines
from lib.delete_box import AWAITS_NOTE as _AWAITS_NOTE
from lib.guard_text import body_lines, body_sha256
from lib.kado_client import KadoConnectionError, KadoError, KadoNotFoundError
from lib.pass1_baselines import REGISTRY
from lib.render_emit import _origin_key
from lib.render_helpers import resolve_source_path
from lib.render_source_actions import GUESSED_PATH as _GUESSED_PATH
from lib.text_at_top import has_text_at_top

# With the causes of source_baselines.why_uncertain, the keys of render_helpers._KEPT_SOURCE_REASONS.
UNREAD_NOW = "unread-now"
UNSEEN_NOW = "unseen-now"                     # the same for a source no note is made of
NOT_FILED = "not-filed"
NOTE_ASKED = "note-asked"                     # the user wants a note of it that is not made yet
NO_PATH = "no-path"                           # only its display name is known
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
        self._read: Set[str] = set()

    def add_read(self, path: str, content: Optional[str], filed: str) -> None:
        """A note ``filed`` was rendered from ``content``, the text of ``path``; None when it was unreadable."""
        if self._is_covered(path, content) and carried_verbatim(content, filed):
            self._carried[_origin_key(path)] = body_sha256(content)

    def add_look(self, path: str, content: Optional[str]) -> None:
        """No note is made of ``path``; ``content`` is its text now, None when it was unreadable."""
        if content is None:
            self._blocked.setdefault(_origin_key(path), UNSEEN_NOW)
        self._is_covered(path, content)

    def needs_look(self, path: str) -> bool:
        """Whether the deletion of ``path`` would go into the set although this run has not seen the note."""
        return (path.lower().endswith(".md") and _origin_key(path) not in self._read
                and self.expected(path)[0] is not None)

    def _is_covered(self, path: str, content: Optional[str]) -> bool:
        """Whether a hash covers all of ``content``; a source for which none does is blocked."""
        key = _origin_key(path)
        self._read.add(key)
        if content is None:
            self._blocked.setdefault(key, UNREAD_NOW)
        elif has_text_at_top(content):
            self._blocked.setdefault(key, source_baselines.TEXT_AT_TOP)
        return key not in self._blocked

    def add_not_filed(self, approved: Iterable[dict], made: Iterable[dict], inbox_path: str) -> None:
        """Block the source of every approved note that is not in the manifest ``made``."""
        done = {(entry.get("id"), entry.get("item_key")) for entry in made}
        for item in approved:
            if not item.get("template") or not item.get("source_path"):
                continue
            if (item.get("id"), item.get("item_key")) not in done:
                path = resolve_source_path(item.get("item_key"), item["source_path"], inbox_path)
                self._blocked.setdefault(_origin_key(path), NOT_FILED)

    def add_note_asked(self, skipped: Iterable[dict], inbox_path: str) -> None:
        """Block every source to be deleted of which the user also asked for a note that is not made."""
        for record in skipped:
            if record.get(_AWAITS_NOTE):
                path = resolve_source_path(record.get("item_key"), record.get("source_path"), inbox_path)
                self._blocked.setdefault(_origin_key(path), NOTE_ASKED)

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


def look_at_unread(actions: List[dict], states: SourceStates, get_client: Callable[[], object]) -> None:
    """Read every source that is to be deleted and that this run has not read, once each.

    The hash Hashi compares leaves out what stands between the first two ``---`` lines, so only a look at the note
    finds text the user has written there since the analysis. A note that is gone has nothing left to lose.
    """
    silent = False
    for action in actions:
        path = action.get("source_path") or ""
        if action.get("action") != "delete_source" or _GUESSED_PATH in action or not states.needs_look(path):
            continue
        content = None
        try:
            note = None if silent else get_client().read_note(path)
            content = note.get("content") if isinstance(note, dict) else None
        except KadoNotFoundError:
            continue
        except KadoConnectionError:
            silent = True  # each further read would wait for its own timeout
        except (KadoError, UnicodeError):
            pass
        states.add_look(path, content if isinstance(content, str) else None)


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
        guessed = action.pop(_GUESSED_PATH, False)
        expected_hash, cause = (None, NO_PATH) if guessed else states.expected(action["source_path"])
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
