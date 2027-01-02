# amend_target.py — the target checks of `amend-instructions.py new`.
# version: 0.2.1
"""Decide whether one /amend target and heading may be drafted against (spec 051).

``check_new`` runs the checks in order:

1. Without Kado, collected together: ``in-inbox`` (target under
   concepts.inbox), ``anchor-templater`` (``<%`` in the heading argument),
   ``replace-unavailable`` (a replace while ``instructions.schema.json``
   declares no ``expected_section_sha256`` on ``replace_section``).
2. One full ``read_note`` of the target. NOT_FOUND and any non-conflict tool
   error give ``unreadable``; every other KadoError propagates (exit 1).
3. ``hashi_anchor.locate``: ``anchor-missing`` with ``headings``,
   ``anchor-duplicate`` with ``occurrences`` (1-based lines).
4. ``hashi_anchor.marked``: ``marked-section``.

After step 1 the first failing check wins. ``section_context`` is the text
``section.md`` holds: the heading block before the anchor, the anchor's
section with its subsections, and the heading block after it; never the
frontmatter, never the full note.

No file writes. Errors name the problem class only.

Design notes: docs/tomo/scripts/lib/amend_target.md
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, List, Optional, TypeVar

from lib import hashi_anchor
from lib.kado_client import KadoConflictError, KadoNotFoundError, KadoToolError
from lib.note_io import ConfigError, load_vault_config
from lib.note_paths import is_inside, vault_folder

CONFIG_PATH = Path("config") / "vault-config.yaml"
WIRE_SCHEMA = "instructions.schema.json"
FINGERPRINT_FIELD = "expected_section_sha256"

T = TypeVar("T")


@dataclass(frozen=True)
class TargetRead:
    content: str
    modified: Optional[int]


@dataclass
class NewCheck:
    """``problems`` empty means ok; then the remaining fields describe the located section."""
    problems: List[str] = field(default_factory=list)
    headings: Optional[List[dict]] = None
    occurrences: Optional[List[dict]] = None
    content: str = ""
    modified: Optional[int] = None
    heading: Optional[hashi_anchor.Heading] = None
    note_sha256: str = ""
    section_sha256: str = ""
    context: str = ""


def amend_config(cfg: dict) -> dict:
    """``{inbox, profile}`` of a parsed vault-config.yaml; ConfigError when the inbox is unusable."""
    concepts = cfg.get("concepts") if isinstance(cfg.get("concepts"), dict) else {}
    inbox = vault_folder(concepts.get("inbox"))
    if inbox is None:
        raise ConfigError("vault-config.yaml concepts.inbox is not a relative vault folder",
                          "InboxMissing")
    profile = cfg.get("profile")
    return {"inbox": inbox, "profile": profile if isinstance(profile, str) else None}


def read_amend_config(path: Path = CONFIG_PATH) -> dict:
    """``amend_config`` of the file at ``path``; ConfigError when it cannot be read either."""
    return amend_config(load_vault_config(path))


def _schemas_dir() -> Path:
    """tomo/schemas/ (instance: schemas/), resolved per call so tests can redirect it."""
    return Path(__file__).resolve().parents[2] / "schemas"


def replace_available() -> bool:
    """ADR-5: whether the shipped wire declares the replace fingerprint; ConfigError when unreadable."""
    path = _schemas_dir() / WIRE_SCHEMA
    try:
        schema = json.loads(path.read_text(encoding="utf-8"))
        props = schema["$defs"]["replace_section"]["properties"]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise ConfigError(f"{WIRE_SCHEMA} unusable ({type(exc).__name__})",
                          type(exc).__name__) from exc
    return isinstance(props, dict) and FINGERPRINT_FIELD in props


def pre_read_problems(target: str, anchor: str, kind: str, inbox: str) -> List[str]:
    """The problems told from the arguments alone, in contract order."""
    problems = []
    if is_inside(target, inbox):
        problems.append("in-inbox")
    if "<%" in anchor:
        problems.append("anchor-templater")
    if kind == "replace" and not replace_available():
        problems.append("replace-unavailable")
    return problems


def visible(read: Callable[[str], T], path: str) -> Optional[T]:
    """``read(path)``; None when Kado cannot show it (NOT_FOUND, non-conflict tool error)."""
    try:
        return read(path)
    except KadoConflictError:
        raise
    except (KadoNotFoundError, KadoToolError):
        return None


def read_target(client, target: str) -> Optional[TargetRead]:
    """One full read of ``target``; None when Kado cannot show it."""
    result = visible(client.read_note, target)
    if result is None:
        return None
    modified = result.get("modified")
    return TargetRead(content=result.get("content") or "",
                      modified=modified if isinstance(modified, int) else None)


def _heading_entry(heading: hashi_anchor.Heading) -> dict:
    return {"text": heading[2], "level": heading[1]}


def check_anchor(text: str, anchor: str) -> NewCheck:
    """Locate ``anchor`` as Hashi does and refuse a missing, duplicate or marked one."""
    located = hashi_anchor.locate(text, anchor)
    if located.status == "missing":
        return NewCheck(problems=["anchor-missing"],
                        headings=[_heading_entry(h) for h in hashi_anchor.headings(text)])
    if located.status == "duplicate":
        return NewCheck(problems=["anchor-duplicate"],
                        occurrences=[{**_heading_entry(h), "line": h[0] + 1}
                                     for h in located.occurrences])
    if hashi_anchor.marked(text, located.heading):
        return NewCheck(problems=["marked-section"])
    return NewCheck(heading=located.heading)


def section_context(text: str, heading: hashi_anchor.Heading) -> str:
    """The heading block before ``heading``, its section, and the heading block after it."""
    found = hashi_anchor.headings(text)
    lines = hashi_anchor.hashi_lines(text)
    _, span_end = hashi_anchor.section_span(text, heading)
    before = [h[0] for h in found if h[0] < heading[0]]
    start = before[-1] if before else heading[0]
    after = [h[0] for h in found if h[0] >= span_end]
    end = (after[1] if len(after) > 1 else len(lines)) if after else span_end
    return "\n".join(lines[start:end]) + "\n"


def check_new(client_factory: Callable[[], object], target: str, anchor: str, kind: str,
              inbox: str) -> NewCheck:
    """Run every check of ``new`` in order; Kado is contacted only after the pre-read checks pass."""
    problems = pre_read_problems(target, anchor, kind, inbox)
    if problems:
        return NewCheck(problems=problems)
    read = read_target(client_factory(), target)
    if read is None:
        return NewCheck(problems=["unreadable"])
    check = check_anchor(read.content, anchor)
    if check.problems:
        return check
    check.content, check.modified = read.content, read.modified
    check.note_sha256 = hashlib.sha256(read.content.encode("utf-8")).hexdigest()
    check.section_sha256 = hashi_anchor.section_fingerprint(read.content, check.heading)
    check.context = section_context(read.content, check.heading)
    return check
