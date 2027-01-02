# version: 0.4.2
"""up_parse.py — SSoT for "does this note declare a parent?"

Parses both inline `up::` (Dataview-style) and frontmatter `up:` values
from a raw note string, returning a single UpParseResult.  No extra
Kado round-trips are needed — the caller supplies the full raw content
from a single read_note() call.

Resolution priority (ADR-2):
  1. inline `up:: [[X]]`  → wins unconditionally
  2. frontmatter `up:` non-empty list/scalar with a resolvable stem
  3. absent/empty         → target=None, source=None

all_parents returns every parent a note names, in both places; the rest of this
docstring is about parse_up_from_content.

Note: parse_up_from_content does NOT emit `up_state`.  The caller derives
it: target is None → "absent"; target in moc_stem_set → "valid"; else →
"broken". (M1, SDD spec 021 Phase 1 T1.1)

Supersedes the two inline-only regex sites:
  - tomo/scripts/moc-tree-builder.py  (UP_RE, around line 49)
  - tomo/scripts/moc-discovery.py     (_UP_MARKER_RE, around line 1271)
Those sites will be retrofitted to import this module in later tasks.

Spec: docs/XDD/specs/021-moc-propose-consolidation/plan/phase-1.md T1.1
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Iterator, Optional

import yaml

from lib.profile_conventions import marker_word


# ──────────────────────────────────────────────────────────────────────────────
# Types
# ──────────────────────────────────────────────────────────────────────────────


@dataclass
class UpParseResult:
    """Result of parsing the `up` relationship from a raw note.

    `raw_value` carries the frontmatter property value verbatim, so a caller can
    guard an edit against what the note actually holds. It is None for an inline
    declaration (there is no property to guard) and also None when the property is
    absent or empty — that path falls through to the shared "absent" return rather
    than the frontmatter return site.
    """

    target: Optional[str]  # parent stem, anchor-stripped; None when absent
    source: Optional[str]  # "inline" | "frontmatter" | None
    raw_value: Any = None  # frontmatter: the property value AS PARSED (list|scalar)


# ──────────────────────────────────────────────────────────────────────────────
# Internal regex
# ──────────────────────────────────────────────────────────────────────────────

# Match `<parent_marker> [[Target]]` lines; allows leading whitespace or callout
# prefix. Scoped to wikilink-only matches (bare text after the marker is
# intentionally NOT matched — a bare marker without [[...]] is treated as absent
# per SDD Rule). The marker literal is injected from the active profile
# (spec 028 T3.1); the default preserves the historical `up::` pattern exactly.
@lru_cache(maxsize=None)
def up_marker_re(parent_marker: str) -> re.Pattern:
    """Compile the inline parent-marker regex for `parent_marker` (cached)."""
    return re.compile(rf"^[\s>\-]*{re.escape(parent_marker)}\s*\[\[(.+?)\]\]", re.MULTILINE)


# Frontmatter delimiter (replicates moc-tree-builder.py FRONTMATTER_RE).
_FRONTMATTER_RE = re.compile(r"^---\n(.*?)\n---\n?", re.DOTALL)

# A value that begins with a wikilink: [[target]] or [[target|alias]] or [[target#anchor]] etc.
# More text may follow, a second link for example.
_WIKILINK_RE = re.compile(r"^\[\[(.+?)\]\]")
_ANY_WIKILINK_RE = re.compile(r"\[\[(.+?)\]\]")
# YAML reads an unquoted `- [[X]]` as a list in a list in a list.
_LIST_DEPTH = 4
_NULL_TAG = "tag:yaml.org,2002:null"


# ──────────────────────────────────────────────────────────────────────────────
# Private helpers  (reuse parse_frontmatter / get_body pattern from
# moc-tree-builder.py — same logic, local copy keeps this module dependency-free)
# ──────────────────────────────────────────────────────────────────────────────


class _TextLoader(yaml.BaseLoader):
    """Every value as it is written, except that an empty one and `null` stay empty."""


_TextLoader.add_implicit_resolver(_NULL_TAG, re.compile(r"^(?:~|null|Null|NULL|)$"), ["~", "n", "N", ""])
_TextLoader.add_constructor(_NULL_TAG, lambda _loader, _node: None)


def _load(text: str) -> object:
    """`text` as YAML. A value PyYAML cannot build, such as the date 2024-02-30, leaves all values as text."""
    try:
        return yaml.safe_load(text)
    except ValueError:
        return yaml.load(text, Loader=_TextLoader)


def _split_frontmatter(raw_content: str) -> tuple[dict, str]:
    """Split raw note into (frontmatter_dict, body_text).

    Returns ({}, raw_content) when no YAML frontmatter block is found.
    Malformed YAML yields ({}, raw_content) with no exception raised.

    lstrip() defends against notes that arrive with a leading newline
    (e.g. from Kado read_note on some vault paths).  The match and the
    body slice must both operate on the same normalized string so that
    match.end() is a valid offset into the string being sliced.
    """
    normalized = raw_content.lstrip()
    match = _FRONTMATTER_RE.match(normalized)
    if not match:
        return {}, raw_content
    try:
        fm = _load(match.group(1))
        fm_dict = fm if isinstance(fm, dict) else {}
    except yaml.YAMLError:
        fm_dict = {}
    body = normalized[match.end():]
    return fm_dict, body


def _strip_anchor(wikilink_target: str) -> str:
    """Remove `#anchor` or `#^block-id` from a wikilink target stem."""
    return wikilink_target.split("#")[0].strip()


def _strip_alias(wikilink_target: str) -> str:
    """Remove `|Alias` from a wikilink target, keeping the stem portion."""
    return wikilink_target.split("|")[0].strip()


def _clean_target(raw: str) -> str:
    """Strip anchor then alias from a raw wikilink target string."""
    return _strip_alias(_strip_anchor(raw))


def _texts(value: object, depth: int = _LIST_DEPTH) -> Iterator[str]:
    """The non-blank entries of `value` as text, in order, however lists are nested."""
    if isinstance(value, list):
        for entry in value if depth else ():        # a list that contains itself has no end
            yield from _texts(entry, depth - 1)
    elif value is not None and str(value).strip():
        yield str(value).strip()


def _unwrapped(text: str) -> object:
    """The list a stringified list-repr holds; any other text as it is."""
    try:
        parsed = _load(text) if text.startswith("[") else None
    except yaml.YAMLError:
        parsed = None
    return parsed if isinstance(parsed, list) else text


def _first_wikilink(up_value: object) -> Optional[str]:
    """Extract a clean stem from a frontmatter `up:` value.

    Accepts:
      - list → first non-empty element; an unquoted `[[X]]` arrives as nested lists
      - str  → used directly; of several links the first one
      - None / empty / other → returns None

    Each candidate is unwrapped from [[...]] if present, then anchor- and
    alias-stripped.  An empty string after stripping → None.
    """
    # Any other type (int, bool, …) is treated as absent
    raw = next(_texts(up_value), "") if isinstance(up_value, (list, str)) else ""
    if not raw:
        return None

    # Unwrap [[...]] if present
    m = _WIKILINK_RE.match(raw)
    if m:
        inner = m.group(1)
    elif raw.startswith("["):
        # A frontmatter `up:` scalar that is a stringified Python list-repr, e.g.
        # "['020 Active MOC']" or '["a", "b"]'. Some caches persist the list this
        # way; treated as a bare stem it becomes garbage (and FALSELY marks the
        # note broken_up). Parse it back and take the first non-empty element.
        # Guarded to raw.startswith("[") and NOT a [[wikilink]] (handled above),
        # so normal stems/wikilinks are untouched.
        # NOTE: render_md.unwrap_list_repr covers the same dirty-cache case for the
        # renderers; it is INTENTIONALLY not imported here — up_parse stays free of
        # render_md/renderer deps (it is a low-level shared parser). The small
        # duplication is deliberate to preserve that dependency boundary.
        parsed = _unwrapped(raw)
        if isinstance(parsed, list):
            return _first_wikilink(parsed)  # recurse: first non-empty element
        # Not a real list (e.g. "[not yaml") — fall through as a bare stem.
        inner = raw
    else:
        # Plain stem (no wikilink brackets) — accepted directly
        inner = raw

    stem = _clean_target(inner)
    return stem if stem else None


# ──────────────────────────────────────────────────────────────────────────────
# Public API
# ──────────────────────────────────────────────────────────────────────────────


def parse_up_from_content(
    raw_content: str, parent_marker: str = "up::"
) -> UpParseResult:
    """Parse the `up` parent relationship from raw note content.

    Takes the RAW note content from a single read_note() call and splits the
    frontmatter block locally — no extra Kado round-trip needed (C1, SDD).

    `parent_marker` is the active profile's parent relationship marker
    (spec 028 T3.1); its marker word (alphanumeric core) is the frontmatter key.
    The default preserves the historical `up::` inline marker / `up:` frontmatter
    key behaviour byte-for-byte.

    Resolution order (ADR-2):
      1. inline `<marker> [[X]]` in body → target=X, source="inline"
      2. frontmatter `<key>:` non-empty list/scalar → target=first, source="frontmatter"
      3. missing / [] / null / marker without wikilink → target=None, source=None
    """
    frontmatter, body = _split_frontmatter(raw_content or "")

    # 1. Inline wins
    m = up_marker_re(parent_marker).search(body)
    if m:
        raw_target = m.group(1).strip()
        if raw_target:
            return UpParseResult(target=_clean_target(raw_target), source="inline")

    # 2. Frontmatter fallback
    fm_value = frontmatter.get(marker_word(parent_marker))
    target = _first_wikilink(fm_value)
    if target:
        return UpParseResult(target=target, source="frontmatter", raw_value=fm_value)

    # 3. Absent
    return UpParseResult(target=None, source=None)


def all_parents(raw_content: str, parent_marker: str = "up::") -> list[str]:
    """Every parent the note names: the links of all marker lines, then those of the property, its key in any case.

    Targets are cleaned as in `parse_up_from_content`. In doubt one too many: a marker line in code counts.
    A marker without a colon is looked for with `::`: a bare `up` would also match "update".
    """
    line_marker = parent_marker if ":" in parent_marker else f"{parent_marker.strip()}::"
    frontmatter, body = _split_frontmatter((raw_content or "").removeprefix("\ufeff").replace("\r\n", "\n"))
    line_re = re.compile(rf"^[\s>\-]*{re.escape(line_marker)}(.*)$", re.MULTILINE)
    links = [link for rest in line_re.findall(body) for link in _ANY_WIKILINK_RE.findall(rest)]
    key = marker_word(parent_marker).lower()
    for name, value in frontmatter.items():
        for text in _texts(value) if str(name).lower() == key else ():
            links += _ANY_WIKILINK_RE.findall(text) or _texts(_unwrapped(text))
    return [target for link in links if (target := _clean_target(link))]
