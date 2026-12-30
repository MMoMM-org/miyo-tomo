#!/usr/bin/env python3
# version: 0.1.0
"""hashi_stand_in_text.py — where Hashi 0.36.0 finds a text in a note, and what it compares an expectation with (052 T5.1).

The reading half of ``hashi_stand_in``: headings, callouts, relationship lines, trackers, blocks and bodies, with rules of its
own and not with Tomo's libraries. ``seen`` answers for one action what stands at its place now. The shared vectors in
``fixtures/052-guard-vectors`` prove it (``test_052_hashi_stand_in.py``). Not named `test_*`: pytest does not collect it.
"""
from __future__ import annotations

import hashlib
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tomo" / "scripts"))

from lib.review_hashi_text import JS_WS  # noqa: E402

FAILED = "failed"
S = f"[{re.escape(JS_WS)}]"
FENCE, HEADING = re.compile(rf"{S}*(?:```|~~~)"), re.compile(rf"(#{{1,6}}){S}+([^\n\r\u2028\u2029]*)")
CALLOUT = re.compile(rf">{S}*\[!([A-Za-z0-9_]+)\]{S}*([^\n\r\u2028\u2029]*)")
TYPED = re.compile(rf"\[!([A-Za-z0-9_]+)\]{S}*([^\n\r\u2028\u2029]*)")
BULLET, TIMED = re.compile(rf"([-*+]|[0-9]+\.){S}+"), re.compile(rf"-{S}+(\d\d:\d\d):")


class Outcome(Exception):
    """What an action came to when it wrote nothing. ``field``: the expectation that did not hold."""

    def __init__(self, kind: str, reason: str = "", field: str | None = None):
        super().__init__(reason)
        self.kind, self.reason, self.field = kind, reason, field


def lf(text: str) -> str:
    """The text a handler sees: a note with Windows line ends throughout is read without them."""
    return text.replace("\r\n", "\n") if "\r\n" in text and not re.search(r"(?:\A|[^\r])\n|\r\r\n", text) else text


# ── Where a text stands in a note ────────────────────────────────────────────


def bare(line: str) -> str:
    return line.removesuffix("\r")


def _hidden(lines: list[str]) -> list[bool]:
    """Per line: inside the properties or a code block, where no heading and no callout is found."""
    hidden, inside = [], False
    for line in lines:
        fence = FENCE.match(line) is not None
        hidden.append(inside or fence)
        inside ^= fence
    if lines[0].rstrip(JS_WS) == "---":
        close = next((i for i, line in enumerate(lines) if i and line.rstrip(JS_WS) == "---"), -1)
        hidden[:close + 1] = [True] * (close + 1)
    return hidden


def headings(lines: list[str]) -> list[tuple[int, int, str]]:
    hidden = _hidden(lines)
    found = [(i, HEADING.fullmatch(bare(line))) for i, line in enumerate(lines) if not hidden[i]]
    return [(i, len(m.group(1)), m.group(2).strip(JS_WS)) for i, m in found if m]


def callout(lines: list[str], kind: str | None, title: str) -> tuple[int, int] | None:
    """The opener, and the line after the last one that begins with `>`."""
    hidden = _hidden(lines)
    for i, line in enumerate(lines):
        found = None if hidden[i] else CALLOUT.fullmatch(bare(line))
        if (found and found.group(2).strip(JS_WS).lower() == title.strip(JS_WS).lower()
                and (kind is None or found.group(1).lower() == kind.lower())):
            return i, next((n for n in range(i + 1, len(lines)) if not lines[n].startswith(">")), len(lines))
    return None


def section_span(lines: list[str], name: str, callouts: bool = True) -> tuple[int, int] | None:
    """The lines ``[from, to)`` below a heading or, when there is none of that name, in a callout."""
    typed = TYPED.fullmatch(name)
    heads = [] if typed else headings(lines)
    for at, (line, level, text) in enumerate(heads):
        if text == name:
            return line + 1, next((n for n, other, _ in heads[at + 1:] if other <= level), len(lines))
    span = callout(lines, *(typed.groups() if typed else (None, name))) if callouts else None
    return (span[0] + 1, span[1]) if span else None


def marker_line(lines: list[str], marker: str) -> tuple[int, str, str] | None:
    """The first line of a relationship: its number, what stands before it as Hashi writes it back, and its text."""
    for i, line in enumerate(lines):
        quoted = re.match(rf">{S}*", line)
        rest = line[quoted.end() if quoted else 0:].lstrip(JS_WS)
        bullet = BULLET.match(rest)
        text = rest[bullet.end():] if bullet else rest
        if text.startswith(marker):
            return i, ("> " if quoted else "") + (f"{bullet.group(1)} " if bullet else ""), text.rstrip(JS_WS)
    return None


def tracker(lines: list[str], action: dict) -> tuple[int, str, str, str] | None:
    """A tracker that is not a checkbox: line number, text before the value, value, text behind it."""
    field = re.escape(action["field"])
    if action["syntax"] == "callout_body":
        section = section_span(lines, action["field"] if action.get("section") is None else action["section"])
        if section is None:
            raise Outcome(FAILED, "Section not found")
        begin = f"> {action['field']}::"
        at = next((i for i in range(*section) if lines[i].startswith(begin)), None)
        return None if at is None else (at, begin, lines[at][len(begin):].strip(JS_WS), "")
    for pattern in (rf"^({S}*(?:[-*]{S}+)?(?:>{S}+)?{field}::){S}*([^\n\r\u2028\u2029]*)()\Z", rf"(\[{field}::){S}*([^\]]*)(\])",
                    rf"(\({field}::){S}*([^)]*)(\))"):
        for i, line in enumerate(lines):
            if found := re.search(pattern, bare(line)):
                return i, bare(line)[:found.end(1)], found.group(2).strip(JS_WS), bare(line)[found.start(3):]
    return None


# ── What an expectation is compared with ─────────────────────────────────────


def _sha256(lines) -> str:
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


def body(content: str) -> list[str]:
    lines = content.removeprefix("\ufeff").replace("\r\n", "\n").split("\n")
    if lines[0] == "---" and "---" in lines[1:]:
        lines = lines[lines.index("---", 1) + 1:]
    text = re.sub(r"[ \t\r]+$", "", "\n".join(lines), flags=re.M).strip("\n")
    return text.split("\n") if text else []


def between(lines: list[str], action: dict) -> tuple[int, int]:
    code, fence = [], False
    for line in lines:
        code.append(fence or FENCE.match(line) is not None)
        fence ^= FENCE.match(line) is not None
    starts, ends = ([i for i, line in enumerate(lines) if not code[i] and line.rstrip(JS_WS) == action[mark]]
                    for mark in ("start_marker", "end_marker"))
    if len(starts) != 1 or len(ends) != 1 or ends[0] < starts[0]:
        raise Outcome(FAILED, "markers missing, duplicated or out of order")
    return starts[0] + 1, ends[0]


def heading_body(lines: list[str], action: dict) -> tuple[int, int]:
    span = section_span(lines, action["anchor"]["value"], callouts=False)
    if span is None or sum(text == action["anchor"]["value"] for *_, text in headings(lines)) > 1:
        raise Outcome(FAILED, "anchor not found or ambiguous")
    return span[0], min(span[1], len(lines) - (lines[-1] == ""))


def seen(content: str, action: dict) -> tuple[str, str, str] | None:
    """The field that holds the expectation of ``action``, the text it is about, and the value to compare. None: it has
    none, or its place is gone."""
    lines, kind = content.split("\n"), action["action"]
    try:
        if kind == "add_relationship" and (line := marker_line(lines, action["marker"])):
            return "expected_line", line[2], line[2]
        if kind == "update_tracker" and action["syntax"] != "checkbox" and (there := tracker(lines, action)):
            return "expected_value", there[2], there[2]
        if kind in ("replace_between_markers", "replace_section"):
            field = "expected_block_sha256" if kind == "replace_between_markers" else "expected_section_sha256"
            start, end = (between if kind == "replace_between_markers" else heading_body)(lines, action)
            block = [bare(line) for line in lines[start:end]]
            return field, "\n".join(block), _sha256(block)
    except Outcome:
        return None
    if kind == "delete_source" and action["source_path"].lower().endswith(".md"):
        return "expected_body_sha256", "\n".join(body(content)), _sha256(body(content))
    return None
