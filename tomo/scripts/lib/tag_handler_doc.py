# version: 0.3.0
"""tag_handler_doc.py — read the Tag-Handler Updates section of a suggestions document.

Returns the group ids the owner approved, the ones whose source they kept, and what each block says about its group. Every other
reader of the document gets it without the section (`without_section`), because the text of a group can hold any line.

Rationale: docs/tomo/scripts/lib/tag_handler_doc.md
"""
import re

from lib.suggestion_md import (
    RE_CHECKED,
    RE_UNCHECKED,
    RE_WIKILINK,
)


# ──────────────────────────────────────────────────────────────────────────────
# Tag-Handler Updates parser  (spec 024 T4.1)
# ──────────────────────────────────────────────────────────────────────────────

# Group-id field line:  **Group:** `th-<handler>-<target-slug>`
RE_TAG_HANDLER_GROUP_ID = re.compile(
    r"\*\*Group:\*\*\s*`([^`]+)`", re.IGNORECASE
)
# The line above the boxes of a group, as `suggestions-reducer.render_tag_handler_group` writes it.
_DECISION = "**Decision (tag-handler update):**"
# The other fields the renderer writes below it: **Target:** [[…]], **Sources (2):** [[…]], [[…]]
_RE_FIELD = re.compile(r"\*\*(Target|Marker|Handler|Sources)\b[^*]*\*\*\s*(.*)")


def _section(lines: list[str]) -> range:
    """Which of ``lines`` are the section, its heading included: the one rule for where it ends.

    A heading with a decision of a group still to come stands in the text of a group, which can hold any line.
    """
    start = next((at for at, line in enumerate(lines) if line.strip() == "## Tag-Handler Updates"), len(lines))
    last_decision = max((at for at, line in enumerate(lines) if line.strip() == _DECISION), default=-1)
    end = next((at for at in range(max(start, last_decision) + 1, len(lines)) if lines[at].strip().startswith("## ")), len(lines))
    return range(start, end)


def without_section(text: str) -> str:
    """The document for every other reader: what the section holds is not theirs."""
    lines = text.splitlines(keepends=True)      # as `_blocks` splits it, so that both mean the same lines
    section = _section(lines)
    return "".join(lines[:section.start] + lines[section.stop:])


def _blocks(text: str) -> list[tuple[str, list[str]]]:
    """The group blocks of the section: the id of each, and the lines below it. A new id line starts a new block."""
    blocks: list[tuple[str, list[str]]] = []
    lines = text.splitlines()
    for at in _section(lines):
        stripped = lines[at].strip()
        if found := RE_TAG_HANDLER_GROUP_ID.fullmatch(stripped):
            blocks.append((found.group(1).strip(), []))
        elif blocks:
            blocks[-1][1].append(stripped)
    return blocks


def _decision(lines: list[str]) -> tuple[bool, bool]:
    """(approved, keep source), as the last box of each says. Any other box is part of the group's text."""
    approved = keep_source = False
    for line in lines:
        ticked = RE_CHECKED.match(line)
        box = ticked or RE_UNCHECKED.match(line)
        label = box.group(1).lower() if box else ""
        if "keep source" in label:
            keep_source = bool(ticked)
        elif "approve" in label:
            approved = bool(ticked)
    return approved, keep_source


def _walk_tag_handler_decisions(text: str) -> list[tuple[str, bool, bool]]:
    """Walk the ## Tag-Handler Updates section, one record per group block.

    The reducer renders one block per (handler, target_path) group, each carrying
    a ``**Group:** `<group_id>` `` field line and the decision:
        - [x] Approve
        - [ ] Keep source files (leave the captured inbox notes in place)
        - [ ] Skip
    Group blocks are delimited by the ``**Group:**`` line — a new id starts a new
    block, and the most recent checkbox state seen after that line decides it.

    Returns ``[(group_id, approved, keep_source), ...]`` in document order. Empty
    when the section is absent. Shared by the two public extractors below so the
    section is parsed identically for both decisions.
    """
    return [(gid, *_decision(lines)) for gid, lines in _blocks(text)]


def parse_tag_handler_groups(text: str) -> list[str]:
    """Return the group ids the user APPROVED in ## Tag-Handler Updates.

    A group whose Approve box is checked is included; a ``[x] Skip`` (or an
    un-ticked Approve) group is NOT. Returns ids in document order, empty when
    the section is absent or no group is approved.
    """
    return [gid for gid, approved, _ in _walk_tag_handler_decisions(text) if approved]


def parse_tag_handler_keep_source(text: str) -> list[str]:
    """Return the group ids whose "Keep source files" box is checked.

    A checked Keep source files box opts the group out of having its consolidated
    inbox sources deleted (instruction-render suppresses the paired
    delete_source). Reported independently of approval — only an approved group
    has a delete to suppress, so a stray keep-source on a skipped group is
    harmless downstream. Returns ids in document order.
    """
    return [gid for gid, _, keep in _walk_tag_handler_decisions(text) if keep]


def shown_groups(text: str) -> list[dict]:
    """Every group block in the form of the wire's ``tag_handler_groups``, without the text of the group."""
    shown = []
    for gid, lines in _blocks(text):
        approved, keep_source = _decision(lines)
        shown.append({"group_id": gid, "approved": approved, "keep_source": keep_source, **_fields(lines)})
    return shown


def _fields(lines: list[str]) -> dict:
    """The first line of each field counts: the renderer's own stand above the text, which can hold the same."""
    found: dict[str, str] = {}
    for line in lines:
        if field := _RE_FIELD.match(line):
            found.setdefault(field.group(1), field.group(2))
    paths = {name: [f"{link.strip().removesuffix('.md')}.md" for link in RE_WIKILINK.findall(found.get(name, ""))]
             for name in ("Target", "Sources")}
    return {"handler": _in_code(found.get("Handler", "")), "target_path": next(iter(paths["Target"]), None),
            "marker": _in_code(found.get("Marker", "")), "source_paths": paths["Sources"]}


def _in_code(value: str) -> str:
    return value[1:-1] if len(value) > 1 and value[0] == value[-1] == "`" else value
