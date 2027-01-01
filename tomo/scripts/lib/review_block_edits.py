# review_block_edits.py — ties the blocks of a /review delivery to the log of delivered blocks.
# version: 0.1.1
"""Which blocks a ``/review`` delivery puts into the periodic note, and whether the ones there were edited since
(spec 052, ADR-9).

The planners are pure and must not know a file, so they get a question they can ask (``checker``); the
delivery remembers what it uploaded (``remember``), read back from the uploaded texts themselves, because a
resumed delivery uploads the stored texts of the first attempt and not the plan it has just rebuilt.

A mapped section is hashed over the lines between its markers. "Tomo Review" has no end marker: it is hashed
over the section under its heading, without the blank lines at the end.

No Kado, no clock; the only file is the block log.

Design notes: docs/tomo/scripts/lib/review_block_edits.md
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Callable, Iterator, List, Optional, Sequence, Tuple

from lib import hashi_anchor
from lib import review_block_log as rbl
from lib import review_hashi_text as rht

Edited = Callable[[str, Sequence[str]], Optional[bool]]      # (start marker, lines) -> review_block_log.edited
Block = Tuple[str, List[str]]                                # (start marker, lines)

_LOG = Path("state") / "review-blocks.json"
_START = re.compile(r"%% tomo:(\S+ .+) %%")
_REVIEW = re.compile(r"%% tomo-review .+ %%")


def log_path(config: str) -> Path:
    """The block log of the instance whose ``config/vault-config.yaml`` this is."""
    return Path(config).parent.parent / _LOG


def checker(log: Path, target: str) -> Edited:
    return lambda start_marker, lines: rbl.edited(log, target, start_marker, lines)


def unknown(start_marker: str, lines: Sequence[str]) -> Optional[bool]:
    """The checker of a caller without a log: it leads to the question, never to a silent replace."""
    return None


def without_blank_end(lines: Sequence[str]) -> List[str]:
    """``lines`` as "Tomo Review" is hashed."""
    out = list(lines)
    while out and hashi_anchor.is_blank(out[-1]):
        out.pop()
    return out


def review_lines(text: str, heading: hashi_anchor.Heading) -> List[str]:
    """The lines of the "Tomo Review" section under ``heading`` that count as its text."""
    start, end = hashi_anchor.section_span(text, heading)
    return without_blank_end(rht.split_lines(text)[0][start:end])


def blocks_in(text: str) -> Iterator[Block]:
    """Every whole block and "Tomo Review" section of ``text``, a note or the content of an insert."""
    lines = rht.split_lines(text)[0]
    bare = ["" if fenced else line.rstrip(rht.JS_WS) for line, fenced in zip(lines, rht.fenced_mask(lines))]
    for at, line in enumerate(bare):
        block = _START.fullmatch(line)
        if block and (end := f"%% /tomo:{block[1]} %%") in bare[at:]:
            yield line, lines[at + 1:bare.index(end, at)]
        elif _REVIEW.fullmatch(line):
            above = [h for h in hashi_anchor.headings(text) if h[0] < at]
            if above:
                yield line, review_lines(text, above[-1])


def delivered(set_doc: dict, note_text: str) -> Iterator[Tuple[str, str, List[str]]]:
    """``(target path, start marker, lines)`` per block the set lands; ``note_text`` is the new note's text."""
    for action in set_doc["actions"]:
        kind = action["action"]
        if kind == "move_note":
            blocks: List[Block] = list(blocks_in(note_text))
            target = action["destination"]
        else:
            target, content = action["target_path"], action["content"]
            if kind == "replace_between_markers":
                blocks = [(action["start_marker"], content.split("\n"))]
            elif kind == "replace_section":
                lines = content.split("\n")          # the section without its heading: the marker comes first
                blocks = [(lines[0], without_blank_end(lines))]
            else:
                blocks = list(blocks_in(content))
        for start_marker, lines in blocks:
            yield target, start_marker, lines


def remember(log: Path, set_doc: dict, note_text: str = "") -> None:
    for target, start_marker, lines in delivered(set_doc, note_text):
        rbl.remember(log, target, start_marker, lines)
