# version: 0.1.0
"""moc_proposal_doc.py — read the MOC parts of an approved suggestions document.

Parses the `### Proposed MOC:` blocks of a suggestions document and the
`### MOCxx — …` sections of a MOC proposal document into the records
suggestion-parser.py emits. Not the standalone moc-proposal-parser.py CLI.

Rationale: docs/tomo/scripts/lib/moc_proposal_doc.md
"""
import json
import os
import re

from lib.supporting_items import union_supporting_items as _union_supporting_items
from lib.vault_paths import path_key
from lib.link_members import LINK_MEMBER_MARKER
from lib.suggestion_md import (
    RE_CHECKED,
    RE_UNCHECKED,
    RE_FIELD,
    RE_WIKILINK,
    _wikilink_or_text,
    _parse_tags,
)


# MOC proposal-doc section header: ### MOCxx — Title  (F-43 T4.1)
#   ### MOC01 — Shell & Terminal (MOC)
RE_MOC_SECTION_HEADER = re.compile(r"^###\s+(MOC\d+)\s*[—–-]+\s*(.*)", re.IGNORECASE)


# ──────────────────────────────────────────────────────────────────────────────
# Proposed MOCs parser
# ──────────────────────────────────────────────────────────────────────────────

RE_PROPOSED_MOC_HEADER = re.compile(r"^###\s+Proposed MOC:\s*(.*)", re.IGNORECASE)


def _load_json_doc(path: str) -> dict:
    """Load a structured suggestions-doc JSON, or {} on any error."""
    try:
        with open(path, encoding="utf-8") as fh:
            d = json.load(fh)
        return d if isinstance(d, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _parent_marker_from_doc(path: str) -> str:
    """Resolve the active profile's parent marker from a suggestions-doc JSON.

    The reducer writes an additive ``conventions`` block (spec 028 T2.3). Older
    artifacts without that block — and any read/parse error — fall back to the
    default ``up::`` (spec 028 ADR-3), keeping byte-identical behaviour.
    """
    conv = _load_json_doc(path).get("conventions")
    if isinstance(conv, dict):
        marker = conv.get("parent_marker")
        if isinstance(marker, str) and marker:
            return marker
    return "up::"


def _topic_member_stems(doc: dict) -> dict[str, list[str]]:
    """Map proposed-MOC topic → member source-stems from a structured doc.

    The reducer records each proposed MOC's member SNN ids in ``items``; the
    markdown render drops them (only ``note_titles`` survive). Recover them by
    resolving each ``items`` SNN id to its section ``stem``.
    """
    id_to_stem: dict[str, str] = {}
    for sec in doc.get("sections") or []:
        sid, stem = sec.get("id"), sec.get("stem")
        if sid and stem:
            id_to_stem[sid] = stem
    out: dict[str, list[str]] = {}
    for pm in doc.get("proposed_mocs") or []:
        topic = (pm.get("topic") or "").strip()
        stems = [id_to_stem[i] for i in (pm.get("items") or []) if i in id_to_stem]
        if topic and stems:
            out[topic] = stems
    return out


def parse_proposed_mocs(
    text: str, config_template: str = "", topic_members: dict | None = None
) -> list[dict]:
    """Parse the ## Proposed MOCs section and return approved MOC items.

    Each approved Proposed MOC becomes a confirmed_item with action=create_moc.

    ``topic_members`` (topic → member source-stems, from the structured doc)
    enriches each block's ``member_stems`` BEFORE the same-name merge, so a name
    merged from multiple topics keeps every topic's members.
    """
    topic_members = topic_members or {}
    mocs: list[dict] = []

    # Find the ## Proposed MOCs section
    lines = text.splitlines()
    in_section = False
    moc_blocks: list[list[str]] = []
    current_block: list[str] = []

    for line in lines:
        if line.startswith("## Proposed MOCs"):
            in_section = True
            continue
        if in_section and line.startswith("## "):
            # Next top-level section ends Proposed MOCs
            break
        if not in_section:
            continue

        m = RE_PROPOSED_MOC_HEADER.match(line)
        if m:
            if current_block:
                moc_blocks.append(current_block)
            current_block = [line]
        elif current_block:
            current_block.append(line)

    if current_block:
        moc_blocks.append(current_block)

    for idx, block in enumerate(moc_blocks, start=1):
        name = ""
        parent = ""
        items_str = ""
        approved = False
        tags: list[str] = []
        # The block's first line is the "### Proposed MOC: <topic>" header. The
        # markdown render drops the SNN members (only note_titles survive), so
        # the topic is the key used to recover members from the structured
        # suggestions-doc JSON (see _topic_member_stems / the binding pass).
        thm = RE_PROPOSED_MOC_HEADER.match(block[0]) if block else None
        topic = thm.group(1).strip() if thm else ""

        for line in block:
            stripped = line.strip()

            # Check for approve/skip checkboxes — only the checked one matters
            cb_checked = RE_CHECKED.match(stripped)
            cb_unchecked = RE_UNCHECKED.match(stripped)
            if cb_checked:
                cb_text = cb_checked.group(1).lower()
                if "approve" in cb_text:
                    approved = True
            elif cb_unchecked:
                # Only unchecked approve line can revoke approval
                cb_text = cb_unchecked.group(1).lower()
                if "approve" in cb_text:
                    approved = False

            # Parse fields
            field_line = stripped
            if field_line.startswith("- "):
                field_line = field_line[2:].strip()
            m = RE_FIELD.match(field_line)
            if m:
                key = m.group(1).strip().rstrip(":").strip().lower()
                val = m.group(2).strip()
                # Strip edit hints
                if "←" in val:
                    val = val[:val.index("←")].strip()
                if key == "name":
                    name = val
                elif key == "parent":
                    parent = _wikilink_or_text(val)
                elif key in ("supporting items", "items"):
                    items_str = val
                elif key in ("tags", "tag", "new tags", "suggested tags"):
                    tags = _parse_tags(val)

        if not approved or not name:
            continue

        # Derive MOC destination from parent path or default to Maps folder
        parent_stem = parent.rsplit("/", 1)[-1] if parent else ""
        if parent_stem.endswith(".md"):
            parent_stem = parent_stem[:-3]

        moc_id = f"MOC{idx:02d}"
        mocs.append({
            "id": moc_id,
            "source_path": None,
            "type": "moc",
            "approved": True,
            "delete_source": False,
            "action": "create_moc",
            "title": name,
            "tags": tags,
            "parent_moc": parent,
            "parent_mocs": [parent] if parent else [],
            "destination": "Atlas/200 Maps/",
            "template": config_template,
            "summary": None,
            "classification": None,
            "supporting_items": items_str,
            # Internal (stripped before output by the binding pass): the topic
            # keys structured-doc member recovery; member_stems holds the
            # recovered source-stems until they're mapped to confirmed ids.
            "topic": topic,
            "member_stems": list(topic_members.get(topic, [])),
        })

    return _merge_proposed_mocs_by_name(mocs)


def _merge_proposed_mocs_by_name(mocs: list[dict]) -> list[dict]:
    """Collapse approved Proposed MOCs that resolve to the same final Name into a
    single create_moc whose supporting_items and tags are the UNION of the group
    (#67). Decision 2026-06-17: merge on Name only — same-name proposals collapse
    regardless of parent; the first occurrence's parent is kept. Without this, two
    proposals renamed to one Name emit two create_moc at the same destination and
    the second overwrites the first on apply, silently dropping children.

    Names are compared by path_key, NFC + case (CON-6, spec 034 T6.0c, 039
    W7): `Travel (MOC)` and `travel (MOC)` are one file on this filesystem, so
    they are one proposal. Casefold, not `.lower()` — `ß` folds to `ss` and
    these are German notes.
    The key folds; the survivor keeps the spelling its author wrote. Folding
    here removes the case-only pair upstream of every consumer, so the
    downstream `by_dest` fold is the defence-in-depth its comment claims and
    `derive_expected` counts what is actually emitted.
    """
    merged: dict[str, dict] = {}
    order: list[str] = []
    for moc in mocs:
        name = path_key(moc.get("title", ""))
        head = merged.get(name)
        if head is None:
            merged[name] = moc
            order.append(name)
            continue
        head["supporting_items"] = _union_supporting_items(
            head.get("supporting_items"), moc.get("supporting_items")
        )
        for tag in moc.get("tags") or []:
            if tag not in head["tags"]:
                head["tags"].append(tag)
        # Union recovered members so a name merged from multiple topics
        # (e.g. "Gesellschaftsspiele" + "Games" → "Board Games (MOC)") keeps
        # every member's stem for the down-link binding pass.
        head_ms = head.setdefault("member_stems", [])
        for s in moc.get("member_stems") or []:
            if s not in head_ms:
                head_ms.append(s)
        # Record what was absorbed, so the run can say what it did (CON-2).
        # Internal field, same lifecycle as `member_stems` and `topic`: it rides
        # on the SURVIVOR across repeated merge calls and is lifted out at the
        # same two strip sites. The markdown path merges twice and the second
        # call has no memory of the first, so a record built per call would
        # emit a second entry for a survivor already merged in stage 1.
        # Appended, never a set: the absorbed list's order is asserted, and a
        # set would make it implementation-defined.
        head_absorbed = head.setdefault("absorbed_names", [])
        head_absorbed.append(moc.get("title", ""))
        head_absorbed.extend(moc.get("absorbed_names") or [])
    return [merged[name] for name in order]


# The merge's sibling wording lives in `render_actions._CASE_NOTE`, which says
# the same thing about a destination clash. Restated rather than imported: the
# parser has no dependency on the action builder, and buying one for a sentence
# would be the worse trade.
_MERGE_CASE_NOTE = (
    "The names differ only in case — the filesystem may treat them as one file."
)


def _lift_merged_moc_records(items: list[dict]) -> list[dict]:
    """Pop the internal absorbed-spellings carrier and return user-facing records.

    One record per SURVIVING name carrying the group it absorbed — the shape
    `validate_destinations`' clash record already uses (`dropped: [...]` inside
    one record rather than one record per claimant). A pairwise record would
    emit two entries for a three-way collapse.

    Called at the same sites that strip `member_stems` and `topic`; items that
    absorbed nothing carry no field and produce no record.
    """
    records: list[dict] = []
    for item in items:
        absorbed = item.pop("absorbed_names", None)
        if not absorbed:
            continue
        name = item.get("title", "")
        # Every absorbed spelling is casefold-equal to the survivor's by
        # construction, so an unequal one differed only in case.
        case_only = any(a != name for a in absorbed)
        count = len(absorbed) + 1
        reason = (
            f"{count} approved proposals resolve to this Name — one MOC was "
            f"created, with every proposal's tags and supporting items combined"
        )
        records.append({
            "name": name,
            "case_only": case_only,
            "absorbed": list(absorbed),
            "reason": f"{reason}. {_MERGE_CASE_NOTE}" if case_only else f"{reason}.",
        })
    return records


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
