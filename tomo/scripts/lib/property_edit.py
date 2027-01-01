# property_edit.py — reads one property of a note and builds the one action that changes it.
# version: 0.1.1
"""One ``edit_frontmatter`` action per property, carrying the value it was built from (spec 053 T1.2).

Three steps, so that a caller sees the current values before it decides:

    prop = read(note_text, frontmatter, "up")            # frontmatter: ``content`` of Kado's frontmatter read
    value, cause = new_value(prop, texts, multi=True)    # the wanted texts in the form the property has
    action, cause = build(prop, path, value, next_id=next_id)

``Property.state`` is ``absent``, ``empty`` (null, blank text, a list without text), ``text``, ``list``, ``other``
(holds something else than texts) or ``blocked``. The last two have a ``cause``, and then no value and no action is
made. ``value`` is Kado's value as it is, ``texts`` the texts in it in their order, ``name`` the key as the note spells
it. ``has_comment(note_text)`` tells whether the frontmatter holds a YAML comment; Obsidian drops those on a change.

``expected`` is always Kado's value, because Hashi compares with what Obsidian parsed. The note text only decides
whether the block is readable and whether both agree. A cause is a fixed identifier, never note text.
No Kado, no clock, no file I/O.

Design notes: docs/tomo/scripts/lib/property_edit.md
"""
from __future__ import annotations

import copy
import re
from dataclasses import dataclass
from typing import Any, Callable, List, Optional, Sequence, Tuple, Union

import yaml

from lib.hashi_anchor import frontmatter_close, hashi_lines

CAUSE_UNREADABLE = "frontmatter-unreadable"
CAUSE_NOT_INDEXED = "not-indexed"               # not saved, or not indexed yet
CAUSE_TWO_KEYS = "two-keys"
CAUSE_OTHER_VALUE = "other-value"
CAUSE_SINGLE_VALUE = "single-value-only"
CAUSE_NO_VALUE = "no-value"
CAUSE_NO_CHANGE = "no-change"

ABSENT, EMPTY, TEXT, LIST, OTHER, BLOCKED = "absent", "empty", "text", "list", "other", "blocked"

Value = Union[str, List[str]]

_BOM = "\ufeff"
_NULL_TAG = "tag:yaml.org,2002:null"             # PyYAML and YAML 1.2 write null the same way
_YAML_BREAK = re.compile("[\r\n\x85\u2028\u2029]")


@dataclass(frozen=True)
class Property:
    """One property as it stands in the note; see the module docstring."""
    name: str
    state: str
    value: Any = None
    texts: Tuple[str, ...] = ()
    cause: Optional[str] = None


class _Unreadable(Exception):
    """The frontmatter block is no YAML mapping with distinct keys."""


# ── Reading ──────────────────────────────────────────────────────────────────


def _block(note_text: str) -> str:
    """The lines between the fences; empty when the note has no frontmatter."""
    lines = hashi_lines(note_text.removeprefix(_BOM))
    return "".join(f"{line}\n" for line in lines[1:max(frontmatter_close(lines), 1)])


def _written(note_text: str) -> dict[str, yaml.Node]:
    """The YAML node per key in the note text. Nodes, not values: PyYAML would convert dates, numbers and yes/no."""
    try:
        root = yaml.compose(_block(note_text), Loader=yaml.SafeLoader)
    except (yaml.YAMLError, RecursionError, ValueError, OverflowError) as error:    # the last two: "\U00110000"
        raise _Unreadable from error
    if root is None:
        return {}
    if not isinstance(root, yaml.MappingNode):
        raise _Unreadable
    keys = [key.value for key, _ in root.value if isinstance(key, yaml.ScalarNode)]
    if len(set(keys)) != len(keys):
        raise _Unreadable
    return {key.value: node for key, node in root.value if isinstance(key, yaml.ScalarNode)}


def _agrees(node: yaml.Node, value: Any) -> bool:
    """Whether ``node`` spells Kado's ``value``. A value that is neither null, text nor list is not compared."""
    if value is None:
        return isinstance(node, yaml.ScalarNode) and node.tag == _NULL_TAG
    if isinstance(value, str):
        return isinstance(node, yaml.ScalarNode) and node.tag != _NULL_TAG and node.value == value
    if isinstance(value, list):
        return (isinstance(node, yaml.SequenceNode) and len(node.value) == len(value)
                and all(_agrees(*pair) for pair in zip(node.value, value)))
    return True


def _spellings(keys: Sequence[str], name: str) -> List[str]:
    return [key for key in keys if key.lower() == name.lower()]


def _classified(name: str, value: Any) -> Property:
    texts = [] if value is None else value if isinstance(value, list) else [value]
    if not all(isinstance(text, str) for text in texts):
        return Property(name, OTHER, value, cause=CAUSE_OTHER_VALUE)
    if not any(text.strip() for text in texts):
        return Property(name, EMPTY, value)
    return Property(name, LIST if isinstance(value, list) else TEXT, value, tuple(texts))


def read(note_text: str, frontmatter: Any, name: str) -> Property:
    """The property ``name``, its key found in any case, from Kado's ``frontmatter`` checked against the text."""
    try:
        written = _written(note_text)
    except _Unreadable:
        return Property(name, BLOCKED, cause=CAUSE_UNREADABLE)
    # An empty answer for a block with properties: Obsidian could not parse it, or has not read it yet.
    if not isinstance(frontmatter, dict) or (written and not frontmatter):
        return Property(name, BLOCKED, cause=CAUSE_NOT_INDEXED)
    in_text, in_kado = _spellings(list(written), name), _spellings(list(frontmatter), name)
    if max(len(in_text), len(in_kado)) > 1:
        return Property(name, BLOCKED, cause=CAUSE_TWO_KEYS)
    if in_text != in_kado:
        return Property(name, BLOCKED, cause=CAUSE_NOT_INDEXED)
    if not in_text:
        return Property(name, ABSENT)
    key = in_text[0]
    if not _agrees(written[key], frontmatter[key]):
        return Property(key, BLOCKED, cause=CAUSE_NOT_INDEXED)
    return _classified(key, frontmatter[key])


def has_comment(note_text: str) -> bool:
    """Whether the frontmatter holds a YAML comment; False when it cannot be read."""
    try:
        _written(note_text)
    except _Unreadable:
        return False
    block, end = _block(note_text), 0
    for token in yaml.scan(block, Loader=yaml.SafeLoader):
        # Between two tokens stand only white space and comments; the last token marks the end of the block.
        if "#" in block[end:token.start_mark.index] or "#" in _block_text_header(block, token):
            return True
        end = max(end, token.end_mark.index)
    return False


def _block_text_header(block: str, token: yaml.Token) -> str:
    """The first line of a ``|`` or ``>`` text, which may end in a comment; empty for any other token."""
    if not isinstance(token, yaml.ScalarToken) or token.style not in ("|", ">"):
        return ""
    return _YAML_BREAK.split(block[token.start_mark.index:token.end_mark.index], maxsplit=1)[0]


# ── Changing ─────────────────────────────────────────────────────────────────


def _filled(texts: Sequence[str]) -> int:
    """How many entries say something."""
    return sum(bool(text.strip()) for text in texts)


def new_value(prop: Property, texts: Sequence[str], *, multi: bool = True) -> Tuple[Optional[Value], Optional[str]]:
    """``(value, cause)``: all ``texts`` the property shall hold, in the form it has.

    A list stays a list, one text stays one text until a second one comes. ``multi=False`` lets no property grow
    beyond one text, or beyond what it holds already; blank entries do not count.
    """
    if prop.cause:
        return None, prop.cause
    if not _filled(texts):
        return None, CAUSE_NO_VALUE
    if not multi and _filled(texts) > max(1, _filled(prop.texts)):
        return None, CAUSE_SINGLE_VALUE
    one = len(texts) == 1 and not isinstance(prop.value, list) and (prop.state == TEXT or not multi)
    return (texts[0] if one else list(texts)), None


def _is_value(value: Any) -> bool:
    """Whether ``value`` is a text or a list of texts that says something."""
    texts = value if isinstance(value, list) else [value]
    return all(isinstance(text, str) for text in texts) and any(text.strip() for text in texts)


def build(prop: Property, path: str, value: Any, *, next_id: Callable[[], str]) -> Tuple[Optional[dict], Optional[str]]:
    """``(action, cause)``: the action that sets ``prop`` to ``value``, or None and why. Takes an id only then."""
    if prop.cause:
        return None, prop.cause
    if not _is_value(value):
        return None, CAUSE_NO_VALUE
    if value == prop.value:
        return None, CAUSE_NO_CHANGE
    expectation = {"expected_absent": True} if prop.state == ABSENT else {"expected": copy.deepcopy(prop.value)}
    return {"id": next_id(), "action": "edit_frontmatter", "path": path, "property": prop.name, "operation": "set",
            "value": copy.deepcopy(value), **expectation}, None
