# connect_tags.py — decides which tags a note may get and builds the one action that adds them.
# version: 0.1.0
"""The tags of one note: what may be added, why not, and the change (spec 053 T1.4).

    tag, cause = check(tag, prefixes, by="user", confirmed=False)    # one tag alone; prefixes: inventory["tag_prefixes"]
    prop = read(note_text, frontmatter)                              # a property_edit.Property: ``tags``, or ``tag``
    open_tags = missing(tags, prop, text_tags)                       # without those the note has; text_tags: Kado's ``inline``
    value, cause = new_value(prop, tags)                             # the old entries as they are, then the new tags
    action, cause = build(prop, path, tags, next_id=next_id)         # one ``edit_frontmatter`` for all of them
    basis_text(prop)                                                 # differs as soon as the property does

``check`` returns the tag as it is written, without ``#``. ``by="user"`` opens every prefix, any other value is Tomo.
``prop.cause`` is set when the property is not certain; then no tag can be added. Besides the causes below it has those of
``property_edit``. ``tag_key(tag)`` is equal for what Obsidian treats as one tag.
``new_value`` and ``build`` take checked tags and know the property only: leave out tags of the text with ``missing``.
A cause is a fixed identifier, never a tag. No Kado, no clock, no file I/O.

Design notes: docs/tomo/scripts/lib/connect_tags.md
"""
from __future__ import annotations

import json
import re
from dataclasses import replace
from typing import Any, Callable, List, Optional, Sequence, Tuple

from lib import property_edit

CAUSE_INVALID = "tag-invalid"                   # Obsidian would not read it as one tag
CAUSE_NOT_PROPOSABLE = "tag-not-proposable"     # Tomo only
CAUSE_UNKNOWN = "tag-unknown"                   # not in a fixed list; the user may confirm it
CAUSE_TWO_PROPERTIES = "two-tag-properties"
CAUSE_SEVERAL_IN_ONE = "several-tags-in-one"

BY_USER = "user"

# The characters of Obsidian's own tag parser, plus U+FEFF, which is white space in JavaScript only.
_TAG = re.compile(r"""[^\u2000-\u206F\u2E00-\u2E7F'!"#$%&()*+,.:;<=>?@^`{|}~\[\]\\\s\uFEFF]+""")
_DIGITS = re.compile(r"[0-9]+")
_SEPARATOR = re.compile(r"[\s,]")


def _bare(tag: str) -> str:
    """``tag`` without white space around it and without one leading ``#``."""
    return tag.strip().removeprefix("#").strip()


def tag_key(tag: str) -> str:
    """Equal for two spellings of one tag."""
    return _bare(tag).lower()


# ── One tag ──────────────────────────────────────────────────────────────────


def _is_valid(tag: str) -> bool:
    return bool(_TAG.fullmatch(tag)) and not _DIGITS.fullmatch(tag) and all(tag.split("/"))


def _prefix_of(name: str, prefixes: Sequence[dict]) -> Optional[dict]:
    """The configured prefix ``name``: in this spelling, else in any case."""
    same = [prefix for prefix in prefixes if prefix["name"].lower() == name.lower()]
    return next((prefix for prefix in same if prefix["name"] == name), same[0] if same else None)


def check(tag: Any, prefixes: Sequence[dict], *, by: Any, confirmed: Any = False) -> Tuple[Optional[str], Optional[str]]:
    """``(tag, cause)``: the tag as it is written, or None and why it may not be added."""
    bare = _bare(tag) if isinstance(tag, str) else ""
    if not _is_valid(bare):
        return None, CAUSE_INVALID
    user = by == BY_USER
    name, _, value = bare.partition("/")
    prefix = _prefix_of(name, prefixes)
    if prefix is None or not prefix["proposable"]:
        if not user:
            return None, CAUSE_NOT_PROPOSABLE
        if prefix is None:
            return bare, None
    known = next((str(entry) for entry in prefix["known_values"] if str(entry).lower() == value.lower()), None)
    if user:
        accepted = known is not None or prefix["wildcard"] or confirmed is True
        return (bare, None) if accepted else (None, CAUSE_UNKNOWN)
    if known is None and not (prefix["wildcard"] and value):
        return None, CAUSE_UNKNOWN
    return f"{prefix['name']}/{known or value}", None


# ── The property ─────────────────────────────────────────────────────────────


def read(note_text: str, frontmatter: Any) -> property_edit.Property:
    """The tag property of the note: ``tags``, or ``tag`` when only that one is there."""
    tags, tag = (property_edit.read(note_text, frontmatter, name) for name in ("tags", "tag"))
    if tag.state == property_edit.ABSENT:
        prop = tags
    elif tags.state in (property_edit.ABSENT, property_edit.BLOCKED):
        prop = tags if tags.cause else tag
    elif tag.state == property_edit.BLOCKED:
        prop = tag
    else:
        return _uncertain(tags, CAUSE_TWO_PROPERTIES)
    if prop.state == property_edit.TEXT and _SEPARATOR.search(prop.value):
        return _uncertain(prop, CAUSE_SEVERAL_IN_ONE)
    return prop


def _uncertain(prop: property_edit.Property, cause: str) -> property_edit.Property:
    return replace(prop, state=property_edit.BLOCKED, cause=cause)


def missing(tags: Sequence[str], prop: property_edit.Property, text_tags: Sequence[str] = ()) -> List[str]:
    """The ``tags`` that neither the property nor the text has, each once, without ``#``."""
    there = {tag_key(tag) for tag in (*prop.texts, *text_tags)}
    out: List[str] = []
    for tag in tags:
        if tag_key(tag) not in there:
            there.add(tag_key(tag))
            out.append(_bare(tag))
    return out


def basis_text(prop: property_edit.Property) -> str:
    """Name, state and value as one text, to compare the property with a later reading."""
    return json.dumps([prop.name, prop.state, prop.value], sort_keys=True)


# ── The change ───────────────────────────────────────────────────────────────


def new_value(prop: property_edit.Property,
              tags: Sequence[str]) -> Tuple[Optional[property_edit.Value], Optional[str]]:
    """``(value, cause)``: every entry of the property as it is, then the ``tags`` it does not have."""
    return property_edit.new_value(prop, [*prop.texts, *missing(tags, prop)])


def build(prop: property_edit.Property, path: str, tags: Sequence[str], *,
          next_id: Callable[[], str]) -> Tuple[Optional[dict], Optional[str]]:
    """``(action, cause)``: the one action that adds ``tags``, or None and why. Takes an id only then."""
    value, cause = new_value(prop, tags)
    if cause:
        return None, cause
    return property_edit.build(prop, path, value, next_id=next_id)
