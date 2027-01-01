# guard_text.py — the canonical texts of a block and a note body, and their SHA-256.
# version: 0.2.1
"""One definition of "unchanged since Tomo read it" for the stale-write guards (spec 052).

Tomo writes these hashes into an instruction set (``expected_block_sha256``, ``expected_body_sha256``)
and into its own state; Hashi computes them again right before it writes. Every producer hashes through
this module, so the rule exists once in Tomo and is pinned by the vectors both repos run
(``tests/fixtures/052-guard-vectors/texts.json``).

Lines end at ``\\n`` only, and only space, tab and ``\\r`` are ever stripped: Python's and JavaScript's own
line and whitespace functions disagree on several characters.

No Kado, no clock, no file I/O.

Design notes: docs/tomo/scripts/lib/guard_text.md
"""
from __future__ import annotations

import hashlib
from typing import List, Sequence

_BOM = "\ufeff"
_FENCE = "---"
_TRAILING = " \t\r"


def _sha256(lines: Sequence[str]) -> str:
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


def after_frontmatter(content: str) -> str:
    """``content`` behind the closing fence, line ends untouched; all of it when the first line is no fence
    or none closes it. One leading U+FEFF is dropped either way."""
    text = content.removeprefix(_BOM)
    # Fences are matched before any stripping: `--- ` is text to Obsidian, not a fence.
    lines = text.replace("\r\n", "\n").split("\n")
    if lines[0] != _FENCE or _FENCE not in lines[1:]:
        return text
    # The replacement keeps every `\n`, so the line numbers hold for the raw text too.
    return "\n".join(text.split("\n")[lines.index(_FENCE, 1) + 1:])


def body_lines(content: str) -> List[str]:
    """The lines of a note's canonical body; empty when it has no text."""
    stripped = [line.rstrip(_TRAILING) for line in after_frontmatter(content).split("\n")]
    filled = [index for index, line in enumerate(stripped) if line]
    return stripped[filled[0]:filled[-1] + 1] if filled else []


def block_sha256(lines: Sequence[str]) -> str:
    """Hash of the lines between two markers, one trailing ``\\r`` dropped per line: the same text as
    ``expected_section_sha256``."""
    return _sha256([line.removesuffix("\r") for line in lines])


def body_sha256(content: str) -> str:
    """Hash of a note's canonical body: without frontmatter, trailing spaces and blank lines at the ends."""
    return _sha256(body_lines(content))
