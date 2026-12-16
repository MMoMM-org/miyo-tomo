# version: 0.1.0
"""tag_handler_doc.py — read the Tag-Handler Updates section of a suggestions document.

Returns the group ids the owner approved and the ones whose source they kept.

Rationale: docs/tomo/scripts/lib/tag_handler_doc.md
"""
import re

from lib.suggestion_md import (
    RE_CHECKED,
    RE_UNCHECKED,
)


# ──────────────────────────────────────────────────────────────────────────────
# Tag-Handler Updates parser  (spec 024 T4.1)
# ──────────────────────────────────────────────────────────────────────────────

# Group-id field line:  **Group:** `th-<handler>-<target-slug>`
RE_TAG_HANDLER_GROUP_ID = re.compile(
    r"\*\*Group:\*\*\s*`([^`]+)`", re.IGNORECASE
)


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
    lines = text.splitlines()
    in_section = False
    records: list[tuple[str, bool, bool]] = []
    current_id: str | None = None
    current_approved: bool = False
    current_keep_source: bool = False

    def _flush() -> None:
        nonlocal current_id, current_approved, current_keep_source
        if current_id is not None:
            records.append((current_id, current_approved, current_keep_source))
        current_id = None
        current_approved = False
        current_keep_source = False

    for line in lines:
        stripped = line.strip()

        if stripped == "## Tag-Handler Updates":
            in_section = True
            continue
        if in_section and stripped.startswith("## "):
            # Next top-level section ends Tag-Handler Updates.
            _flush()
            break
        if not in_section:
            continue

        gm = RE_TAG_HANDLER_GROUP_ID.search(stripped)
        if gm:
            # New group block — flush the previous one first.
            _flush()
            current_id = gm.group(1).strip()
            continue

        if current_id is None:
            continue

        # Decision checkboxes: Approve toggles inclusion; Keep source files suppresses
        # source deletion; Skip leaves the group out.
        cb = RE_CHECKED.match(stripped)
        if cb:
            label = cb.group(1).lower()
            if "keep source" in label:
                current_keep_source = True
                continue
            if "approve" in label:
                current_approved = True
                continue
        cb_un = RE_UNCHECKED.match(stripped)
        if cb_un:
            label = cb_un.group(1).lower()
            if "keep source" in label:
                current_keep_source = False
                continue
            if "approve" in label:
                current_approved = False
                continue

    _flush()
    return records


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
