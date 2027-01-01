# source_run_ids.py — which Pass 1 runs an approved review document comes from.
# version: 0.1.1
"""Reads the run ids of the documents Pass 2 works from, so that it finds the baselines of their sources
(spec 052).

``source_baselines`` stores what Pass 1 read under the id of that run. Pass 2 has an id of its own, so the
only link back is the id Pass 1 wrote into the review document: in its frontmatter, or in the wire beside it.

Both are text the user can edit. An id is therefore a dictionary key and nothing else, and one that cannot be
read is left out: without an id there is no baseline, and without a baseline no source is deleted.

Design notes: docs/tomo/scripts/lib/source_run_ids.md
"""
from __future__ import annotations

from typing import Iterable, List, Optional

import yaml

from lib.hashi_anchor import frontmatter_close

_KEY = "run_id"


def from_markdown(*documents: str) -> List[str]:
    """The run ids in the frontmatter of ``documents``, in their order, without duplicates."""
    return _distinct(_id_in(_frontmatter(text)) for text in documents)


def from_wires(*wires: dict) -> List[str]:
    """The run ids of ``wires``, in their order, without duplicates."""
    return _distinct(_usable(wire.get(_KEY)) for wire in wires)


def _distinct(ids: Iterable[Optional[str]]) -> List[str]:
    return list(dict.fromkeys(run_id for run_id in ids if run_id is not None))


def _id_in(frontmatter: dict) -> Optional[str]:
    """Pass 1 writes the id twice, at the top level and in the ``tomo`` block; two different ones are none."""
    block = frontmatter.get("tomo")
    places = [frontmatter, block if isinstance(block, dict) else {}]
    found = {_usable(place.get(_KEY)) for place in places} - {None}
    return found.pop() if len(found) == 1 else None


def _usable(value: object) -> Optional[str]:
    """``value`` when it is one line of visible text. Half a surrogate pair is not printable either: it would
    stop the parser when it writes its output."""
    return value if isinstance(value, str) and value.strip() and value.isprintable() else None


def _frontmatter(text: str) -> dict:
    lines = text.split("\n")
    close = frontmatter_close(lines)
    if close < 0:
        return {}
    try:
        # BaseLoader keeps every scalar as the text that was written: an id of digits stays an id.
        found = yaml.load("\n".join(lines[1:close]), Loader=yaml.BaseLoader)
    except (yaml.YAMLError, ValueError, OverflowError, RecursionError):
        return {}
    return found if isinstance(found, dict) else {}
