# hashi_anchor.py — a filed note's headings, sections and fingerprint as Hashi 0.34.4 reads them.
# version: 0.4.0
"""The Hashi mirror /amend checks a note and a draft through (spec 051).

An /amend proposal names a heading anchor; Hashi resolves it later, so every check before Deliver
(missing or duplicate anchor, a section /review owns, a draft that breaks the structure) and the
``replace_section`` fingerprint must read the note exactly as Hashi does. Builds on
``review_hashi_text`` and ``review_md.section_end`` (imported, never changed) and adds Hashi
0.34.4's rules: one trailing ``\\r`` ignored per heading line, the leading frontmatter skipped.
``body_headings`` is ``review_hashi_text``'s heading list after the frontmatter, the list /review's
off-limits gate keys; ``mirrors_agree`` tells whether that list is Hashi's.
Lines come from ``split_lines`` only; never ``str.splitlines``.

No Kado, no clock, no file I/O.

Design notes: docs/tomo/scripts/lib/hashi_anchor.md
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Literal, Optional, Sequence, Tuple

from lib import guard_text
from lib import review_hashi_text as rht
from lib import review_md

Heading = Tuple[int, int, str]          # (line, level, hashi_text)

_FRONTMATTER = "---"
_MARKER_PREFIXES = ("%% tomo-", "%% tomo:", "%% /tomo:")


@dataclass(frozen=True)
class Located:
    """Where an anchor resolves: ``found`` (``heading``), ``missing`` or ``duplicate`` (``occurrences``)."""
    status: Literal["found", "missing", "duplicate"]
    heading: Optional[Heading] = None
    occurrences: List[Heading] = field(default_factory=list)


def _no_cr(line: str) -> str:
    return line[:-1] if line.endswith("\r") else line


def hashi_lines(text: str) -> List[str]:
    """Hashi's lines of ``text``, one trailing ``\\r`` removed per line."""
    return [_no_cr(line) for line in rht.split_lines(text)[0]]


def is_blank(line: str) -> bool:
    """Whether ``line`` holds only ECMAScript whitespace (``JS_WS``), never ``str.strip``'s set."""
    return not line.strip(rht.JS_WS)


def block_lines(content: str) -> List[str]:
    """The draft's lines without a trailing ``\\r`` and without leading/trailing blank lines."""
    found = hashi_lines(content)
    while found and is_blank(found[0]):
        found.pop(0)
    while found and is_blank(found[-1]):
        found.pop()
    return found


def frontmatter_close(lines: Sequence[str]) -> int:
    """Index of the closing ``---`` of the leading frontmatter (Hashi's ``trimEnd``), or -1."""
    if not lines or lines[0].rstrip(rht.JS_WS) != _FRONTMATTER:
        return -1
    return next((i for i in range(1, len(lines)) if lines[i].rstrip(rht.JS_WS) == _FRONTMATTER), -1)


def non_body_mask(lines: Sequence[str]) -> List[bool]:
    """Per line, whether Hashi's ``nonBodyLineMask`` marks it: the leading frontmatter, delimiters included,
    and fenced lines. The fences are read over all lines, so one opened in the frontmatter counts."""
    close = frontmatter_close(lines)
    return [index <= close or fenced for index, fenced in enumerate(rht.fenced_mask(lines))]


def body_headings(lines: Sequence[str]) -> List[Heading]:
    """``review_hashi_text.hashi_headings(lines)`` without the headings in the leading frontmatter."""
    close = frontmatter_close(lines)
    return [h for h in rht.hashi_headings(lines) if h[0] > close]


def headings(text: str) -> List[Heading]:
    """Every heading Hashi 0.34.4 parses: fenced lines and the frontmatter skipped, closing hashes kept."""
    return body_headings(hashi_lines(text))


def mirrors_agree(text: str) -> bool:
    """Whether ``body_headings`` of the raw lines equals ``headings(text)``, every heading at the same line,
    level and text; the two lists can differ only on a body line ending in ``\\r``."""
    return body_headings(rht.split_lines(text)[0]) == headings(text)


def locate(text: str, wanted: str) -> Located:
    """The heading ``wanted`` names, compared through ``bare`` (``## X`` and ``## X ##`` collide)."""
    key = rht.bare(wanted)
    hits = [h for h in headings(text) if rht.bare(h[2]) == key]
    if not hits:
        return Located("missing")
    if len(hits) > 1:
        return Located("duplicate", occurrences=hits)
    return Located("found", heading=hits[0])


def occurrences(text: str, value: str) -> int:
    """How many headings carry exactly ``value``: Hashi's ambiguous-anchor count, closing hashes kept."""
    return sum(h[2] == value for h in headings(text))


def section_span(text: str, heading: Heading) -> Tuple[int, int]:
    """``[start, end)`` line range of ``heading``'s section, heading line excluded, sub-headings included."""
    found = headings(text)
    if heading not in found:
        raise ValueError(f"heading not in note: level {heading[1]} at line {heading[0]}")
    end = review_md.section_end((found, []), found.index(heading), len(rht.split_lines(text)[0]),
                                cut_at_rule=False)
    return heading[0] + 1, end


def section_body(text: str, heading: Heading) -> str:
    """The section's raw lines joined by ``\\n``; ``""`` for an empty section."""
    start, end = section_span(text, heading)
    return "\n".join(rht.split_lines(text)[0][start:end])


def section_fingerprint(text: str, heading: Heading) -> str:
    """ADR-2: SHA-256 hex of the section lines, one trailing ``\\r`` dropped per line, joined by ``\\n``."""
    start, end = section_span(text, heading)
    # Raw lines, not hashi_lines: block_sha256 drops one `\r` itself, so a second one would go too.
    return guard_text.block_sha256(rht.split_lines(text)[0][start:end])


def has_marker(lines: Sequence[str]) -> bool:
    """Whether a line is a /review start or end marker at column 0 (fenced lines included)."""
    return any(line.startswith(_MARKER_PREFIXES) for line in lines)


def marked(text: str, heading: Heading) -> bool:
    """``has_marker`` for the lines of ``heading``'s section."""
    start, end = section_span(text, heading)
    return has_marker(hashi_lines(text)[start:end])


def block_present(text: str, content: str) -> bool:
    """Whether ``content`` already stands in the note as a consecutive run of lines, anywhere."""
    block = block_lines(content)
    note = hashi_lines(text)
    width = len(block)
    return bool(block) and any(note[i:i + width] == block for i in range(len(note) - width + 1))


def _finding(check: str, line: int, fix: str) -> dict:
    return {"check": check, "status": "FAIL", "detail": f"{check} at draft line {line}", "fix": fix}


def _closed_before(lines: Sequence[str], index: int) -> bool:
    """Whether no fence is open just before ``lines[index]``."""
    return not rht.fenced_mask([*lines[:index], ""])[-1]


def _open_fence_line(lines: Sequence[str]) -> Optional[int]:
    """1-based line of the fence left open at the end of ``lines``, or None (even toggle count): the
    last marked line with the fence closed before it, so an adjacent closed block is skipped."""
    if _closed_before(lines, len(lines)):
        return None
    mask = rht.fenced_mask(lines)
    return next(i for i in reversed(range(len(lines))) if mask[i] and _closed_before(lines, i)) + 1


def _structure_findings(lines: Sequence[str], anchor_level: int) -> List[dict]:
    found: List[dict] = []
    high = next((h for h in rht.hashi_headings(lines) if h[1] <= anchor_level), None)
    if high:
        found.append(_finding("heading-level", high[0] + 1, "Use a deeper heading level than the anchor."))
    fence = _open_fence_line(lines)
    if fence:
        found.append(_finding("open-fence", fence, "Close the code fence."))
    return found


def _templater_line(content: str, lines: Sequence[str]) -> Optional[int]:
    if "<%" not in content:
        return None
    return next(i for i, line in enumerate(lines) if "<%" in line) + 1


def draft_findings(content: str, anchor_level: int, note_text: str) -> List[dict]:
    """FAIL findings for a draft: blank, already-present, heading-level, open-fence, templater."""
    if not block_lines(content):
        return [_finding("blank", 1, "Write the text to add.")]
    draft = hashi_lines(content)
    found: List[dict] = []
    if block_present(note_text, content):
        found.append(_finding("already-present", 1, "The text is already in the note."))
    found.extend(_structure_findings(draft, anchor_level))
    templater = _templater_line(content, draft)
    if templater:
        found.append(_finding("templater", templater, "Remove the Templater syntax."))
    return found
