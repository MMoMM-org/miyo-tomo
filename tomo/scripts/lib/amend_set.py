# amend_set.py — the instruction set, readable file and approval view of one /amend draft.
# version: 0.1.1
"""Build what one /amend draft delivers from its stage state, the drafted block and the note as read.

``build_action`` returns the one action ``I01``: ``insert_under_marker`` (placement ``inside`` or
``before``) or ``replace_section`` carrying ``expected_section_sha256``; it raises ValueError on a
missing or duplicate anchor, an unknown placement, or a replace whose section fingerprint differs
from ``meta.section_sha256``. An insert's block ends in a blank line unless the note has one at
the insertion point (``needs_blank_after``). ``build_set`` wraps it in the wire envelope.
``render_readable`` returns the inbox ``.md`` (``tomo.sources`` empty, no old text, no
fingerprint). ``render_view`` returns the stage-only approval view: a header line and a ``diff``
fence.

No Kado, no clock, no file I/O.

Design notes: docs/tomo/scripts/lib/amend_set.md
"""
from __future__ import annotations

from typing import List, Sequence

from lib import hashi_anchor
from lib import review_hashi_text as rht
from lib.amend_meta import AmendMeta
from lib.doc_frontmatter import merge_tomo_block_into_markdown
from lib.render_md import render_instructions_md
from lib.staged_delivery import stable_block
from lib.wire_version import wire_schema_version

WIRE_SCHEMA = "instructions.schema.json"
WIRE_TYPE = "tomo-instructions"
ACTION_ID = "I01"
INSERT_PLACEMENTS = ("inside", "before")
VIEW_LINE = "This file is a view: change the amendment in Tomo before delivery, not here."
SUBSECTION_NOTICE = "Subsections under this heading are replaced too."
_PLACEMENT_WORDS = {"inside": "end of section", "before": "above the heading"}
_REPLACE_WORDS = "replaces the section"
_TITLE = "# Instructions\n"


def _lines(text: str) -> List[str]:
    return [line[:-1] if line.endswith("\r") else line for line in rht.split_lines(text)[0]]


def _block_lines(content: str) -> List[str]:
    """The drafted block's lines without leading and trailing blank lines."""
    lines = _lines(content)
    while lines and not lines[0].strip(rht.JS_WS):
        lines.pop(0)
    while lines and not lines[-1].strip(rht.JS_WS):
        lines.pop()
    return lines


def needs_blank_after(lines: Sequence[str], point: int) -> bool:
    """Whether an insert at ``point`` needs a blank line appended: the note has none there.

    Copied from review_section_plan's inline rule; through build_action always True (a heading or EOF)."""
    return not (point < len(lines) and not lines[point].strip(rht.JS_WS))


def _anchor_heading(meta: AmendMeta, note_text: str) -> hashi_anchor.Heading:
    located = hashi_anchor.locate(note_text, meta.anchor)
    if located.status != "found":
        raise ValueError(f"anchor heading is {located.status} in the target note")
    return located.heading


def _insert_content(meta: AmendMeta, content: str, note_text: str, heading) -> str:
    if meta.placement not in INSERT_PLACEMENTS:
        raise ValueError("an insert needs placement inside or before")
    point = hashi_anchor.section_span(note_text, heading)[1] if meta.placement == "inside" else heading[0]
    block = _block_lines(content)
    return "\n".join(block + ([""] if needs_blank_after(_lines(note_text), point) else []))


def _fingerprint(meta: AmendMeta, note_text: str, heading) -> str:
    sha = hashi_anchor.section_fingerprint(note_text, heading)
    if sha != meta.section_sha256:
        raise ValueError("section fingerprint differs from the staged one")
    return sha


def build_action(meta: AmendMeta, content: str, note_text: str) -> dict:
    """Return the one action ``I01`` of ``meta``'s amendment against ``note_text``."""
    heading = _anchor_heading(meta, note_text)
    action = {"id": ACTION_ID, "target_path": meta.target,
              "anchor": {"type": "heading", "value": heading[2]}}
    if meta.kind == "insert":
        action.update(action="insert_under_marker", placement=meta.placement,
                      content=_insert_content(meta, content, note_text, heading))
        return action
    if meta.kind != "replace":
        raise ValueError("kind is neither insert nor replace")
    action.update(action="replace_section", content="\n".join(_block_lines(content) + [""]),
                  expected_section_sha256=_fingerprint(meta, note_text, heading))
    return action


def build_set(meta: AmendMeta, content: str, note_text: str) -> dict:
    """Return the whole instruction set document; the schema version is read from the schema."""
    return {
        "schema_version": wire_schema_version(WIRE_SCHEMA),
        "type": WIRE_TYPE,
        "generated": meta.generated,
        "profile": meta.profile,
        "md_peer": f"{meta.stem}_instructions",
        "actions": [build_action(meta, content, note_text)],
    }


def render_readable(meta: AmendMeta, actions: list[dict]) -> str:
    """Return the readable instructions file: a view line, ``tomo:`` with ``sources: []``."""
    md = render_instructions_md(actions, {"generated": meta.generated, "profile": meta.profile},
                                {"templater_hint": False})
    head, sep, rest = md.partition(_TITLE)
    if not sep:
        raise ValueError("rendered instructions carry no title")
    md = f"{head}{_TITLE}\n{VIEW_LINE}\n{rest}"
    return merge_tomo_block_into_markdown(md, stable_block("instructions", "pending-apply", meta, sources=[]))


def _header(meta: AmendMeta) -> str:
    words = _PLACEMENT_WORDS[meta.placement] if meta.kind == "insert" else _REPLACE_WORDS
    files = f"{meta.stem}_instructions.json, {meta.stem}_instructions.md"
    return f"Target: {meta.target} · Heading: {meta.anchor} · Placement: {words} · Inbox files: {files}"


def _marked(prefix: str, lines: Sequence[str]) -> List[str]:
    """Each line behind ``prefix`` and a space; a blank line keeps the bare prefix ("" for context)."""
    return [f"{prefix} {line}" if line else prefix.strip() for line in lines]


def _diff_lines(meta: AmendMeta, new: List[str], note_text: str) -> List[str]:
    heading = _anchor_heading(meta, note_text)
    lines = _lines(note_text)
    start, end = hashi_anchor.section_span(note_text, heading)
    head, body, nxt = [lines[heading[0]]], lines[start:end], lines[end:end + 1]
    added = _marked("+", new)
    if meta.kind == "replace":
        return _marked(" ", head) + _marked("-", body) + added + _marked(" ", nxt)
    if meta.placement == "before":
        return added + _marked(" ", head + body + nxt)
    return _marked(" ", head + body) + added + _marked(" ", nxt)


def render_view(meta: AmendMeta, content: str, note_text: str) -> str:
    """Return the approval view: the header line, then a ``diff`` fence; a replace adds the notice."""
    new = build_action(meta, content, note_text)["content"].split("\n")
    parts = [_header(meta), "", "```diff", *_diff_lines(meta, new, note_text), "```"]
    if meta.kind == "replace":
        parts += ["", SUBSECTION_NOTICE]
    return "\n".join(parts) + "\n"
