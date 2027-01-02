# connect_shape.py — whether the discovery cache and vault-config.yaml have the shape /connect reads.
# version: 0.1.0
"""Checks of two parsed YAML files, before the libraries that expect their shape read them (spec 053 T3.2).

    cache_fits(cache)            # False when a value /connect reads has another type
    config_problem(config)       # "<key> must be …" for the first setting of a wrong type, else None

Values that are missing or null fit. A problem names the key, never the value. No I/O.

Design notes: docs/tomo/scripts/lib/connect_shape.md
"""
from __future__ import annotations

from typing import Any, Mapping, Optional

_PATH_LISTS = (("concepts", "map_note", "paths"), ("concepts", "atomic_note", "paths"),
               ("concepts", "atomic_note", "subdirectories"), ("tomo", "moc_structure_cache", "exclude_paths"))


def _is(value: Any, kind: type) -> bool:
    return value is None or isinstance(value, kind)


def _is_values(value: Any) -> bool:
    """A list of single values: they are compared and used as keys."""
    return value is None or isinstance(value, list) and not any(isinstance(one, (list, dict)) for one in value)


def _moc_fits(entry: Any) -> bool:
    return (isinstance(entry, dict)
            and all(_is(entry.get(key), str) for key in ("path", "title"))
            and all(_is(entry.get(key), list) for key in ("topics", "tags", "headings", "editable_callouts"))
            and all(_is(topic, str) for topic in entry.get("topics") or ()))


def _taxonomy_fits(taxonomy: Any) -> bool:
    if not _is(taxonomy, dict):
        return False
    prefixes = (taxonomy or {}).get("prefixes")
    return _is(prefixes, dict) and all(
        _is_values(prefix.get("known_values")) for prefix in (prefixes or {}).values() if isinstance(prefix, dict))


def cache_fits(cache: Mapping[str, Any]) -> bool:
    """Whether the MOCs and the tags of the discovery cache can be read."""
    mocs = cache.get("map_notes")
    return _is(mocs, list) and all(map(_moc_fits, mocs or ())) and _taxonomy_fits(cache.get("tag_taxonomy"))


def _at(config: Any, keys: tuple) -> Any:
    for key in keys:
        config = config.get(key) if isinstance(config, dict) else None
    return config


def config_problem(config: Mapping[str, Any]) -> Optional[str]:
    """What is wrong with the first setting of a type /connect cannot read."""
    for keys in _PATH_LISTS:
        if not _is(_at(config, keys), list):
            return f"{'.'.join(keys)} must be a list"
    prefixes = _at(config, ("tags", "prefixes"))
    for name, prefix in prefixes.items() if isinstance(prefixes, dict) else ():
        if not isinstance(name, str):
            return "tags.prefixes must have texts as names"
        if isinstance(prefix, dict) and not _is_values(prefix.get("known_values")):
            return f"tags.prefixes.{name}.known_values must be a list of values"
    return None
