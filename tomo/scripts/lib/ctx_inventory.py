# ctx_inventory.py — the MOC list and the tag prefixes from the discovery cache and the vault configuration.
# version: 0.1.1
"""One source for the MOCs and tags that /inbox and /connect may propose (spec 053 ADR-10).

``shared-ctx-builder.py`` (/inbox) and /connect both build on it. ``cache`` is the parsed
discovery-cache.yaml, ``vault_cfg`` the parsed vault-config.yaml; neither is changed.

    build_mocs(cache, moc_folders)         the eligible MOCs, sorted by path, each with its ``name``
    build_tag_prefixes(cache, vault_cfg)   the prefixes Tomo may propose: name, wildcard, known_values
    connect_context(cache, vault_cfg)      ConnectContext: both files of a /connect stage

    TagPrefixesError                       ``tags.prefixes`` gives no list; its text tells the user what to do
      TagPrefixesMissing                   nothing is configured
      TagPrefixesMalformed                 something is configured and cannot be used

``ConnectContext.shared_ctx`` is ``{mocs, tag_prefixes}``, as ``read-shared-ctx.py`` reads it.
``ConnectContext.inventory`` is for scripts only, never for the model:

    {"mocs": {<path>: {"up_target": <bare parent name or None>, "excluded": <bool>}},
     "tag_prefixes": [{"name", "wildcard", "proposable", "known_values"}]}   every prefix with a text as name

No Kado, no clock, no file I/O.

Design notes: docs/tomo/scripts/lib/ctx_inventory.md
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

from lib.moc_folders import in_moc_folders, moc_folder_prefixes
from lib.moc_tags import is_excluded_moc
from lib.render_md import bare_stem, unwrap_list_repr
from lib.vault_paths import path_key

NO_PREFIXES = "no-prefixes"  # ConnectContext.tags_left_out

_REQUIRED_FIELDS = ("wildcard", "proposable", "known_values")


class TagPrefixesError(ValueError):
    """`tags.prefixes` of the vault configuration gives no list of prefixes."""


class TagPrefixesMissing(TagPrefixesError):
    """No tag prefixes are configured."""


class TagPrefixesMalformed(TagPrefixesError):
    """Tag prefixes are configured in a shape that cannot be used."""


@dataclass(frozen=True)
class ConnectContext:
    """What one /connect stage stores; ``tags_left_out`` is NO_PREFIXES or None."""
    shared_ctx: dict
    inventory: dict
    tags_left_out: Optional[str]


# ── MOCs ─────────────────────────────────────────────────────────────────────

DEWEY_CLASSIFICATION_RE = re.compile(r"^\d{4}\s*-\s*")


def is_classification_moc(title: str) -> bool:
    """Dewey-layer MOCs have titles like '2600 - Applied Sciences'."""
    return bool(DEWEY_CLASSIFICATION_RE.match(title or ""))


_HEADINGS_CAP = 8  # T3.2 (spec 022): max headings per MOC in shared-ctx
_CALLOUTS_CAP = 4  # M6: max editable_callouts per MOC in shared-ctx (schema maxItems)


def build_mocs(cache: dict, moc_folders: tuple[str, ...] = ()) -> list[dict]:
    """Emit the eligible MOCs, sorted by path, each with its delivered `name`.

    Eligible = a cache MOC not tagged MiYo/Tomo/exclude/moc (spec 040 ADR-5).
    `name` follows the collision rule in `assign_names` (spec 040 ADR-1);
    `moc_folders` are the `concepts.map_note` prefixes it consults.

    Topics fall back to the title when empty.

    T3.2 (spec 022): A-trimmed inventory is copied from the cache when present:
      - headings: [{text, level}], capped at _HEADINGS_CAP (8); H2-H6 only
        (H1 is the MOC title, excluded by moc_structure.parse_headings).
      - editable_callouts: [str] — callout opening lines in editable_set.
      - Classification/Dewey MOCs (is_classification==True) carry NO inventory.
      - Entries without headings/editable_callouts in the cache omit the fields.
    """
    out = []
    for entry in cache.get("map_notes") or []:
        if is_excluded_moc(entry.get("tags")):
            continue
        title = (entry.get("title") or "").strip()
        path = (entry.get("path") or "").strip()
        topics = [t.strip() for t in (entry.get("topics") or []) if t and t.strip()]
        if not topics:
            topics = [title] if title else []
        if not (title and path and topics):
            continue
        is_classification = is_classification_moc(title)
        moc: dict = {
            "path": path,
            "title": title,
            "topics": topics,
            "is_classification": is_classification,
        }
        # T3.2: copy inventory only for non-classification MOCs
        if not is_classification:
            raw_headings = entry.get("headings")
            if raw_headings:
                moc["headings"] = raw_headings[:_HEADINGS_CAP]
            raw_callouts = entry.get("editable_callouts")
            if raw_callouts:
                moc["editable_callouts"] = list(raw_callouts)[:_CALLOUTS_CAP]
            # T2.1 (spec 023): footer presence flag passthrough
            if "has_footer" in entry:
                moc["has_footer"] = entry["has_footer"]
        out.append(moc)
    out.sort(key=lambda m: m["path"])
    assign_names(out, moc_folders)
    return out


def assign_names(mocs: list[dict], moc_folders: tuple[str, ...]) -> None:
    """Set each MOC's delivered `name` in place (spec 040 ADR-1).

    The title, unless another MOC has the same title (compared by path_key).
    Among colliding MOCs, the single one inside `moc_folders` keeps the title;
    every other one — or all of them, when zero or several lie inside —
    carries its path, which is unique in the vault.
    """
    groups: dict[str, list[dict]] = {}
    for moc in mocs:
        groups.setdefault(path_key(moc["title"]), []).append(moc)
    for group in groups.values():
        if len(group) == 1:
            group[0]["name"] = group[0]["title"]
            continue
        inside = [m for m in group if in_moc_folders(m["path"], moc_folders)]
        keeper = inside[0] if len(inside) == 1 else None
        for moc in group:
            moc["name"] = moc["title"] if moc is keeper else moc["path"]


def _parent_name(raw) -> Optional[str]:
    """The bare name of the first parent in a cache `up_target`, or None."""
    value = unwrap_list_repr(raw)
    refs = value if isinstance(value, (list, tuple)) else [value]
    ref = next((str(r).strip() for r in refs if r is not None and str(r).strip()), "")
    if ref.startswith("[[") and ref.endswith("]]"):
        ref = ref[2:-2]
    return bare_stem(ref.split("|", 1)[0].split("#", 1)[0]) or None


def _moc_inventory(cache: dict) -> dict[str, dict]:
    """Every cache MOC by path, also the ones `build_mocs` leaves out."""
    out: dict[str, dict] = {}
    for entry in cache.get("map_notes") or []:
        path = (entry.get("path") or "").strip()
        if path:
            out[path] = {
                "up_target": _parent_name(entry.get("up_target")),
                "excluded": is_excluded_moc(entry.get("tags")),
            }
    return out


# ── Tag prefixes ─────────────────────────────────────────────────────────────

def _prefix_block(vault_cfg: dict) -> dict:
    """`tags.prefixes` as a mapping, or a TagPrefixesError."""
    tags_block = vault_cfg.get("tags")
    if not isinstance(tags_block, dict) or "prefixes" not in tags_block:
        missing = tags_block is None or isinstance(tags_block, dict)
        raise (TagPrefixesMissing if missing else TagPrefixesMalformed)(
            "vault-config.yaml is missing `tags.prefixes`. "
            "Run `/explore-vault --confirm` to regenerate it via "
            "scripts/vault-config-writer.py."
        )
    prefixes = tags_block["prefixes"]
    if not isinstance(prefixes, dict):
        raise TagPrefixesMalformed(
            f"`tags.prefixes` must be a dict keyed by prefix name, "
            f"got {type(prefixes).__name__}. The writer "
            f"(scripts/vault-config-writer.py tags) produces the correct shape; "
            f"do not hand-edit this section. "
            f"Run `/explore-vault --confirm` to regenerate it."
        )
    return prefixes


def _check_entry(name, data) -> None:
    """Raise TagPrefixesMalformed unless `data` is a mapping with every required field."""
    if not isinstance(data, dict):
        raise TagPrefixesMalformed(
            f"`tags.prefixes.{name}` must be a dict with fields "
            f"description/known_values/wildcard/proposable/required_for, "
            f"got {type(data).__name__}. "
            f"Run `/explore-vault --confirm` to regenerate."
        )
    for required in _REQUIRED_FIELDS:
        if required not in data:
            raise TagPrefixesMalformed(
                f"`tags.prefixes.{name}` is missing `{required}`. "
                f"The schema requires description/known_values/wildcard/"
                f"proposable/required_for. "
                f"Run `/explore-vault --confirm` to regenerate "
                f"(vault-config-writer.py enforces the current schema)."
            )


def _configured_prefixes(cache: dict, vault_cfg: dict) -> list[dict]:
    """Every configured prefix in configuration order, known values merged with the cache's.

    The cache only adds values: a prefix the user has not declared stays out.
    """
    block = _prefix_block(vault_cfg)
    for name, data in block.items():
        _check_entry(name, data)
    observed = ((cache.get("tag_taxonomy") or {}).get("prefixes") or {})
    out: list[dict] = []
    for name, data in block.items():
        known = list(data["known_values"] or [])
        seen = observed.get(name)
        if isinstance(seen, dict):
            known = list(dict.fromkeys(known + list(seen.get("known_values") or [])))
        out.append({
            "name": name,
            "wildcard": bool(data["wildcard"]),
            "proposable": bool(data["proposable"]),
            "known_values": known,
        })
    return out


def _proposable(configured: list[dict]) -> list[dict]:
    """The prefixes Tomo may propose, without the flag: it is policy, not data for the model."""
    return [{"name": p["name"], "wildcard": p["wildcard"], "known_values": p["known_values"]}
            for p in configured if p["proposable"]]


def build_tag_prefixes(cache: dict, vault_cfg: dict) -> list[dict]:
    """The prefixes with `proposable: true`; raises TagPrefixesError instead of guessing defaults.

    The entry shape is the one `vault-config-writer.py tags` writes
    (`vault-config-tags.schema.json`).
    """
    return _proposable(_configured_prefixes(cache, vault_cfg))


# ── /connect ─────────────────────────────────────────────────────────────────

def connect_context(cache: dict, vault_cfg: dict) -> ConnectContext:
    """Both files of a /connect stage. No prefixes: no tags. A malformed block raises.

    A prefix whose name YAML does not read as text (``on:`` is True) is left out of both.
    """
    try:
        configured = _configured_prefixes(cache, vault_cfg)
    except TagPrefixesMissing:
        configured = []
    named = [prefix for prefix in configured if isinstance(prefix["name"], str)]
    return ConnectContext(
        shared_ctx={"mocs": build_mocs(cache, moc_folder_prefixes(vault_cfg)),
                    "tag_prefixes": _proposable(named)},
        inventory={"mocs": _moc_inventory(cache), "tag_prefixes": named},
        tags_left_out=None if configured else NO_PREFIXES,
    )
