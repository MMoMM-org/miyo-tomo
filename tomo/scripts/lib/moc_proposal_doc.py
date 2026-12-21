# version: 0.2.0
"""moc_proposal_doc.py — read an approved MOC proposal document.

Parses the `### MOCxx — …` sections of a MOC proposal document into the
records suggestion-parser.py emits, and enumerates them for the squelch
registry. Not the standalone moc-proposal-parser.py CLI.

Rationale: docs/tomo/scripts/lib/moc_proposal_doc.md
"""
import os
import re

from lib.link_members import LINK_MEMBER_MARKER
from lib.suggestion_md import (
    RE_CHECKED,
    RE_FIELD,
    RE_WIKILINK,
    _wikilink_or_text,
)


# MOC proposal-doc section header: ### MOCxx — Title  (F-43 T4.1)
#   ### MOC01 — Shell & Terminal (MOC)
RE_MOC_SECTION_HEADER = re.compile(r"^###\s+(MOC\d+)\s*[—–-]+\s*(.*)", re.IGNORECASE)


# ──────────────────────────────────────────────────────────────────────────────
# MOC proposal-doc parser  (F-43 T4.1)
# ──────────────────────────────────────────────────────────────────────────────

# Frontmatter YAML block extractor
RE_FRONTMATTER = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)


def _extract_frontmatter(text: str) -> dict[str, str]:
    """Extract key→value pairs from a YAML frontmatter block.

    Returns a flat dict of string values.  No full YAML parse — just
    simple `key: value` lines (sufficient for frontmatter dispatch).
    """
    m = RE_FRONTMATTER.match(text)
    if not m:
        return {}
    result: dict[str, str] = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, _, v = line.partition(":")
            result[k.strip()] = v.strip()
    return result


def _parse_children_list(section_text: str) -> list[str]:
    """Return all `[x]`-ticked wikilink stems from a Children section.

    Handles lines like:
        - [x] `[[note-stem]]` (annotation text)
        - [x] [[note-stem]]

    Only checked items are extracted; unchecked `[ ]` lines are ignored.
    """
    stems: list[str] = []
    for line in section_text.splitlines():
        if not RE_CHECKED.match(line.strip()):
            continue
        wl = RE_WIKILINK.search(line)
        if wl:
            stems.append(wl.group(1).strip())
    return stems


def _extract_tomo_doc_type(text: str) -> str | None:
    """Return the value of ``tomo.doc_type`` from a nested YAML frontmatter block.

    The ``tomo:`` key introduces an indented sub-block; standard flat-key
    parsing misses nested values.  This helper scans within the frontmatter
    for a ``tomo:`` section and reads the first ``doc_type:`` line indented
    under it.
    """
    m = RE_FRONTMATTER.match(text)
    if not m:
        return None
    in_tomo = False
    for line in m.group(1).splitlines():
        stripped = line.lstrip()
        indent = len(line) - len(stripped)
        if not in_tomo:
            if stripped.startswith("tomo:"):
                in_tomo = True
            continue
        # Inside the tomo: sub-block — exit when a non-indented key appears
        if indent == 0 and stripped and not stripped.startswith("#"):
            break
        if stripped.startswith("doc_type:"):
            _, _, v = stripped.partition(":")
            return v.strip()
    return None


def _is_moc_proposal_doc(text: str, filename: str = "") -> bool:
    """Return True when the document is a MOC proposal-doc.

    Dispatch criteria (first match wins, in priority order):
    1. (PRIMARY) frontmatter ``tomo.doc_type: moc-proposal``
    2. (FALLBACK) filename matches either of the two known patterns:
       - new: ``<YYYY-MM-DD>_<HHMM>_moc-proposal-<slug>.md``
       - old: ``tomo-moc-proposal-<YYYYMMDD>-<HHMM>-<slug>.md``
       Both are accepted so that files produced before the convention
       alignment (suggestions-reducer.py L558-561) still match.
    3. (FALLBACK) frontmatter ``type: tomo-proposal``
    """
    if _extract_tomo_doc_type(text) == "moc-proposal":
        return True
    basename = os.path.basename(filename)
    if basename.startswith("tomo-moc-proposal-"):  # old pattern
        return True
    if "_moc-proposal-" in basename and basename.endswith(".md"):  # new pattern
        return True
    fm = _extract_frontmatter(text)
    return fm.get("type") == "tomo-proposal"


# RE for the Cluster field:  **Cluster:** N Notes — kw1, kw2, kw3
RE_CLUSTER_LINE = re.compile(
    r"\*\*Cluster:\*\*\s*\d+\s+Notes\s*[—–-]+\s*(.*)", re.IGNORECASE
)

# RE for children wikilinks: - [x] `[[stem]]` or - [ ] `[[stem]]`
RE_CHILD_WIKILINK = re.compile(r"`?\[\[([^\]]+)\]\]`?")


# Must match the reducer's `{mode}:{trigger_arg}` Trigger rendering (`trigger_field` in suggestions-reducer.py).
RE_AROUND_TRIGGER = re.compile(r"^\*\*Trigger:\*\*\s*around:", re.IGNORECASE)


def _is_around_block(block_lines: list[str]) -> bool:
    """True when the section's `**Trigger:**` line names an `around:` proposal."""
    return any(RE_AROUND_TRIGGER.match(bl.strip()) for bl in block_lines)


# Must match the reducer's extension section (`**Extends:** [[X]]`); moc-proposal-parser.py reads it into extend_moc.
RE_EXTENDS = re.compile(r"^\*\*Extends:\*\*", re.IGNORECASE)


def _is_extension_block(block_lines: list[str]) -> bool:
    """True when the section header (lines before the first `#### `) has an `**Extends:**` line."""
    for bl in block_lines:
        stripped = bl.strip()
        if stripped.startswith("#### "):
            return False
        if RE_EXTENDS.match(stripped):
            return True
    return False


def _split_moc_blocks(lines: list[str]) -> list[tuple[str, str, list[str]]]:
    """Split document lines into ``### MOCxx`` blocks.

    Returns a list of ``(moc_id, title, block_lines)`` tuples — one per
    ``### MOCxx — Title`` header found.  A block ends when the next MOC header
    or an h1/h2 section boundary is encountered.
    """
    moc_blocks: list[tuple[str, str, list[str]]] = []
    current_moc_id: str | None = None
    current_moc_title: str = ""
    current_moc_lines: list[str] = []

    for line in lines:
        m = RE_MOC_SECTION_HEADER.match(line)
        if m:
            if current_moc_id is not None:
                moc_blocks.append((current_moc_id, current_moc_title, current_moc_lines))
            current_moc_id = m.group(1).upper()
            current_moc_title = m.group(2).strip()
            current_moc_lines = []
        elif current_moc_id is not None:
            if line.startswith("## ") or line.startswith("# "):
                moc_blocks.append((current_moc_id, current_moc_title, current_moc_lines))
                current_moc_id = None
                current_moc_lines = []
            else:
                current_moc_lines.append(line)

    if current_moc_id is not None:
        moc_blocks.append((current_moc_id, current_moc_title, current_moc_lines))

    return moc_blocks


def enumerate_all_moc_sections(
    content: str,
) -> list[tuple[str, str, list[str], list[str]]]:
    """Return ALL ``### MOCxx`` sections from a proposal-doc, accepted or not.

    Each tuple is ``(moc_id, title, candidate_stems, topic_keywords)`` extracted
    from the rendered body.  Used by the squelch-persist helper (T5.2) to identify
    rejected clusters (enumerate_all − accepted).

    Extraction strategy:
    - ``candidate_stems``  — wikilinks from ``#### Children`` items, excluding LINK_MEMBER_MARKER lines (signature input)
    - ``topic_keywords``   — comma-separated list from ``**Cluster:** N Notes — kw1, kw2``
    """
    lines = content.splitlines()
    results: list[tuple[str, str, list[str], list[str]]] = []

    moc_blocks = _split_moc_blocks(lines)

    # ── Extract stems + keywords from each block ─────────────────────────────
    for moc_id, title, block_lines in moc_blocks:
        if _is_around_block(block_lines) or _is_extension_block(block_lines):
            continue
        topic_keywords: list[str] = []
        candidate_stems: list[str] = []
        in_children_section = False

        for bl in block_lines:
            stripped = bl.strip()

            # **Cluster:** N Notes — kw1, kw2, kw3
            cm = RE_CLUSTER_LINE.search(stripped)
            if cm:
                raw_kws = cm.group(1).strip()
                topic_keywords = [k.strip() for k in raw_kws.split(",") if k.strip()]
                continue

            # #### Children section
            if re.match(r"^####\s+Children", stripped, re.IGNORECASE):
                in_children_section = True
                continue
            if in_children_section and stripped.startswith("####"):
                in_children_section = False
                continue
            if in_children_section:
                wl = RE_CHILD_WIKILINK.search(bl)
                if wl and LINK_MEMBER_MARKER not in bl:
                    candidate_stems.append(wl.group(1).strip())

        results.append((moc_id, title, candidate_stems, topic_keywords))

    return results


def enumerate_moc_sections_split(
    content: str,
) -> tuple[list[dict], list[dict]]:
    """Split a proposal-doc's MOC sections into ticked and unticked clusters.

    Each returned cluster dict contains:
        moc_id          — e.g. "MOC01"
        title           — heading title string
        children        — list of wikilink stem strings from #### Children
        candidate_stems — children minus link member lines (LINK_MEMBER_MARKER); signature input
        topic_keywords  — list from **Cluster:** N Notes — kw1, kw2 line
        topic_signature — 16-char hex from topic_signature.compute_topic_signature

    Returns ``(ticked, unticked)`` where each element is a list of such dicts.
    A cluster is ticked when its block contains ``- [x] Accept`` (case-insensitive).

    Used by the F-47 MOC-consumption branch to dispatch instruction-builder
    and persist unticked clusters to squelch (AC-5.2).
    """
    # Lazy-import to avoid mandatory dependency for callers that don't need it.
    try:
        from lib.topic_signature import compute_topic_signature
    except ImportError:
        # Fallback for direct-module-load outside the scripts/ sys.path context.
        import sys as _sys
        import os as _os
        _lib_path = _os.path.join(_os.path.dirname(__file__), "lib")
        _sys.path.insert(0, _lib_path)
        from topic_signature import compute_topic_signature  # type: ignore[no-redef]

    lines = content.splitlines()
    moc_blocks = _split_moc_blocks(lines)

    ticked: list[dict] = []
    unticked: list[dict] = []

    for moc_id, title, block_lines in moc_blocks:
        if _is_extension_block(block_lines):
            continue
        # ── Accept check ─────────────────────────────────────────────────────
        is_ticked = any(
            RE_CHECKED.match(bl.strip()) and
            RE_CHECKED.match(bl.strip()).group(1).strip().lower() == "accept"
            for bl in block_lines
        )

        # ── Extract topic_keywords ────────────────────────────────────────────
        topic_keywords: list[str] = []
        for bl in block_lines:
            cm = RE_CLUSTER_LINE.search(bl.strip())
            if cm:
                raw_kws = cm.group(1).strip()
                topic_keywords = [k.strip() for k in raw_kws.split(",") if k.strip()]
                break

        # ── Extract children from #### Children section ───────────────────────
        children: list[str] = []
        topic_stems: list[str] = []  # children minus link members: signature input
        in_children = False
        for bl in block_lines:
            stripped = bl.strip()
            if re.match(r"^####\s+Children", stripped, re.IGNORECASE):
                in_children = True
                continue
            if in_children and stripped.startswith("####"):
                break
            if in_children:
                wl = RE_CHILD_WIKILINK.search(bl)
                if wl:
                    children.append(wl.group(1).strip())
                    if LINK_MEMBER_MARKER not in bl:
                        topic_stems.append(wl.group(1).strip())

        # ── Build cluster dict ────────────────────────────────────────────────
        cluster: dict = {
            "moc_id": moc_id,
            "title": title,
            "children": children,
            "candidate_stems": topic_stems,  # topic members only (ADR-7)
            "topic_keywords": topic_keywords,
        }
        cluster["topic_signature"] = compute_topic_signature(cluster)

        if is_ticked:
            ticked.append(cluster)
        elif not _is_around_block(block_lines):
            unticked.append(cluster)

    return ticked, unticked


def parse_moc_proposal_doc(
    content: str, filename: str = "", parent_marker: str = "up::"
) -> list[dict]:
    """Parse a MOC proposal-doc and return a list of ConfirmedMOCProposal dicts.

    Each accepted cluster (``- [x] Accept``) produces one entry:
    {
        "moc_id":                       str,   # e.g. "MOC01"
        "title":                        str,
        "location":                     str,
        "template":                     str,
        "parent":                       str | None,
        "children":                     list[str],
        "override_preserve_existing_up": bool,
    }

    Skips clusters whose ``- [ ] Accept`` is unchecked.
    Returns [] when no clusters are accepted.
    """
    lines = content.splitlines()
    proposals: list[dict] = []

    # ── Split into ### MOCxx sections ────────────────────────────────────────
    moc_blocks = _split_moc_blocks(lines)

    # parent_marker is constant for the call — compile the override header regex
    # once here rather than per block.
    _override_header_re = re.compile(
        rf"^####\s+{re.escape(parent_marker)}.*Override", re.IGNORECASE
    )

    # ── Parse each block ────────────────────────────────────────────────────
    for moc_id, heading_title, block_lines in moc_blocks:
        if _is_extension_block(block_lines):
            continue
        # ── Accept gate ──────────────────────────────────────────────────────
        accepted = False
        for bl in block_lines:
            cb = RE_CHECKED.match(bl.strip())
            if cb and cb.group(1).strip().lower() == "accept":
                accepted = True
                break
        if not accepted:
            continue

        # ── Title field (may be edited inline) ───────────────────────────────
        title = heading_title  # fallback
        for bl in block_lines:
            stripped = bl.strip()
            field_line = stripped[2:].strip() if stripped.startswith("- ") else stripped
            fm = RE_FIELD.match(field_line)
            if fm:
                key = fm.group(1).strip().rstrip(":").strip().lower()
                val = fm.group(2).strip()
                if key == "title":
                    # Strip backticks
                    title = val.strip("`")
                    break

        # ── Location field ────────────────────────────────────────────────────
        location: str = "Atlas/200 Maps/"
        for bl in block_lines:
            stripped = bl.strip()
            field_line = stripped[2:].strip() if stripped.startswith("- ") else stripped
            fm = RE_FIELD.match(field_line)
            if fm:
                key = fm.group(1).strip().rstrip(":").strip().lower()
                val = fm.group(2).strip()
                if key in ("location", "destination"):
                    location = val.strip("`")
                    break

        # ── Template field ────────────────────────────────────────────────────
        template: str = ""
        for bl in block_lines:
            stripped = bl.strip()
            field_line = stripped[2:].strip() if stripped.startswith("- ") else stripped
            fm = RE_FIELD.match(field_line)
            if fm:
                key = fm.group(1).strip().rstrip(":").strip().lower()
                val = fm.group(2).strip()
                if key == "template":
                    # Strip wikilink brackets and backticks
                    template = _wikilink_or_text(val).strip("`").strip()
                    break

        # ── Parent section (#### Parent) — first [x] wins ────────────────────
        parent: str | None = None
        in_parent_section = False
        for bl in block_lines:
            stripped = bl.strip()
            if stripped.startswith("#### Parent"):
                in_parent_section = True
                continue
            if in_parent_section and stripped.startswith("####"):
                # Next sub-section ends Parent block
                in_parent_section = False
                continue
            if in_parent_section:
                cb = RE_CHECKED.match(stripped)
                if cb:
                    cb_text = cb.group(1).strip()
                    # Skip "kein parent" option
                    if "kein parent" not in cb_text.lower():
                        wl = RE_WIKILINK.search(cb_text)
                        if wl:
                            parent = wl.group(1).strip()
                        else:
                            # up:: `[[stem]]` pattern: extract from backtick wikilink
                            bk = re.search(r"`\[\[([^\]]+)\]\]`", cb_text)
                            if bk:
                                parent = bk.group(1).strip()
                        if parent:
                            break  # first checked wins

        # ── Children section (#### Children) — all [x] ───────────────────────
        children: list[str] = []
        in_children_section = False
        children_lines: list[str] = []
        for bl in block_lines:
            stripped = bl.strip()
            if re.match(r"^####\s+Children", stripped, re.IGNORECASE):
                in_children_section = True
                continue
            if in_children_section and stripped.startswith("####"):
                in_children_section = False
                continue
            if in_children_section:
                children_lines.append(bl)
        children = _parse_children_list("\n".join(children_lines))

        # ── Override toggle (#### <parent_marker>-Handling Override) ──────────
        override_preserve = False
        in_override_section = False
        for bl in block_lines:
            stripped = bl.strip()
            if _override_header_re.match(stripped):
                in_override_section = True
                continue
            if in_override_section and stripped.startswith("####"):
                in_override_section = False
                continue
            if in_override_section:
                cb = RE_CHECKED.match(stripped)
                if cb:
                    cb_text = cb.group(1).lower()
                    if ("behalten" in cb_text or "keep" in cb_text
                            or "preserve" in cb_text or "related" in cb_text):
                        override_preserve = True
                        break

        proposals.append({
            "moc_id": moc_id,
            "title": title,
            "location": location,
            "template": template,
            "parent": parent,
            "children": children,
            "override_preserve_existing_up": override_preserve,
        })

    return proposals
