# note_yaml.py — the YAML of a vault note, also when one of its values cannot be built.
# version: 0.1.0
"""``load_note_yaml(text)`` gives what ``yaml.safe_load`` gives. When a value looks like a date or a number but is
none, such as ``created: 2024-02-30``, it reads the text again with every value as it is written; only empty values
(``null``) and ``true``/``false`` keep their type. Text that cannot be read raises ``yaml.YAMLError``; only tags
written by hand (``!!bool x``) and absurd nesting can raise something else.

For text a user writes in the vault. Tomo's own config, cache and profile files have readers of their own.

Design notes: docs/tomo/scripts/lib/note_yaml.md
"""
from __future__ import annotations

import yaml

_NULL = "tag:yaml.org,2002:null"
_BOOL = "tag:yaml.org,2002:bool"


class _TextLoader(yaml.BaseLoader):
    """Every value as it is written, except the two kinds that can always be built."""

    yaml_implicit_resolvers = {
        first: [(tag, pattern) for tag, pattern in resolvers if tag in (_NULL, _BOOL)]
        for first, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
    }


_TextLoader.add_constructor(_NULL, lambda _loader, _node: None)
_TextLoader.add_constructor(_BOOL, lambda _loader, node: yaml.SafeLoader.bool_values[node.value.lower()])


def load_note_yaml(text: str) -> object:
    """``text`` as YAML; see the module docstring for a value that cannot be built."""
    try:
        return yaml.safe_load(text)
    except (ValueError, OverflowError):
        pass
    try:
        return yaml.load(text, Loader=_TextLoader)
    except (ValueError, OverflowError) as exc:      # an escape such as "\UFFFFFFFF" fails before any value is built
        raise yaml.YAMLError(f"unreadable YAML ({type(exc).__name__})") from exc
