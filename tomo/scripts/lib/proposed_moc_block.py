# version: 0.3.1
"""proposed_moc_block.py — read the Proposed MOCs block of an approved suggestions document.

Parses the `### Proposed MOC:` blocks into create_moc records, merges
same-name proposals, and loads the structured suggestions-doc JSON that
supplies their members and the parent marker.

Rationale: docs/tomo/scripts/lib/proposed_moc_block.md
"""
import json
import re

from lib import section_ids
from lib.obsidian_filename import REPLACEMENT
from lib.supporting_items import union_supporting_items as _union_supporting_items
from lib.vault_paths import path_key
from lib.suggestion_md import (
    RE_CHECKED,
    RE_UNCHECKED,
    RE_FIELD,
    _wikilink_or_text,
    _parse_tags,
)


# ──────────────────────────────────────────────────────────────────────────────
# Proposed MOCs parser
# ──────────────────────────────────────────────────────────────────────────────

RE_PROPOSED_MOC_HEADER = re.compile(r"^###\s+Proposed MOC:\s*(.*)", re.IGNORECASE)


def moc_title(name: str) -> str:
    """The name a new MOC gets. It is a name, but the links to it are read like paths, and would be cut at a slash."""
    return name.replace("/", REPLACEMENT)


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


def _topic_member_stems(doc: dict, from_resolve: bool = False) -> dict[str, list[dict]]:
    """Map proposed-MOC topic → its members ``{from_resolve, id, stem, item_key, title}`` from a structured doc.

    The reducer records each proposed MOC's members in ``items``; the
    markdown render drops them (only ``note_titles`` survive). ``from_resolve``
    says which document the id belongs to: both begin at S01.
    """
    members = section_ids.by_cluster_key(doc)
    out: dict[str, list[dict]] = {}
    for pm in doc.get("proposed_mocs") or []:
        topic = (pm.get("topic") or "").strip()
        found = [{"from_resolve": from_resolve, **members[i]} for i in (pm.get("items") or []) if i in members]
        if topic and found:
            out[topic] = found
    return out


def bind_members(confirmed_items: list[dict], main_doc: dict | None = None, resolve_doc: dict | None = None) -> list[dict]:
    """Turn each new MOC's ``member_stems`` into ``supporting_items``, the ids of the notes that are made.

    A member is the suggestion the MOC was proposed for, so another note of the same source does not stand in for
    it. Only a note that comes from the other document does: it is the same proposal, made anew under Force Atomic Note.
    Returns ``{moc, note}`` for each member of which it is not clear which of several notes there is meant.
    """
    made: dict[tuple, str] = {}
    taken: dict[bool, list[dict]] = {False: [], True: []}
    for item in confirmed_items:
        shown = item.pop("resolve_id", None)
        if item.get("source_path") and item.get("id"):
            made[(shown is not None, shown or item["id"])] = item["id"]
            taken[shown is not None].append({"id": shown or item["id"], "stem": item["source_path"],
                                             "item_key": item.get("item_key"), "title": item.get("title")})
    offered = {False: _suggestions(main_doc) or taken[False], True: _suggestions(resolve_doc) or taken[True]}
    unclear: list[dict] = []
    for item in confirmed_items:
        if item.get("action") == "create_moc":
            found: list[str] = []
            for member in item.get("member_stems") or []:
                own, other = member["from_resolve"], not member["from_resolve"]
                if (own, member["id"]) in made:
                    found.append(made[(own, member["id"])])
                    continue
                alike = [one for one in offered[other] if _same_source(one, member)]
                if len(alike) > 1:
                    by_title = [one for one in alike if one["title"] and one["title"] == member["title"]]
                    if len(by_title) != 1 and any((other, one["id"]) in made for one in alike):
                        unclear.append({"moc": item.get("title"), "note": member["title"] or member["stem"]})
                    alike = by_title
                if len(alike) == 1 and (other, alike[0]["id"]) in made:
                    found.append(made[(other, alike[0]["id"])])
            if found:
                item["supporting_items"] = ", ".join(dict.fromkeys(found))
        item.pop("member_stems", None)
        item.pop("topic", None)
    return unclear


def _suggestions(doc: dict | None) -> list[dict]:
    return list(section_ids.by_cluster_key(doc or {}).values())


def _same_source(one: dict, other: dict) -> bool:
    if one.get("item_key") and other.get("item_key"):
        return one["item_key"] == other["item_key"]
    return bool(one.get("stem")) and one["stem"] == other.get("stem")


def parse_proposed_mocs(
    text: str, config_template: str = "", topic_members: dict | None = None
) -> list[dict]:
    """Parse the ## Proposed MOCs section and return approved MOC items.

    Each approved Proposed MOC becomes a confirmed_item with action=create_moc.

    ``topic_members`` (topic → members, from the structured doc)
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
            "title": moc_title(name),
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
            # recovered members until bind_members maps them to confirmed ids.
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
