# one_line.py — a text of the analysis on one line, as the suggestions document needs it.
# version: 0.1.0
"""The document has one line for each text the analysis wrote, and is read back line by line. The rest of a text with a line
break began a line of its own, and could be a heading, a ticked box or an entry there (spec 052).

Design notes: docs/tomo/scripts/lib/one_line.md
"""
from __future__ import annotations

import re

# Where `str.splitlines` ends a line, because every reader of the document uses that; with the blanks around it.
_BREAK = re.compile(r"\s*[\n\r\v\f\x1c-\x1e\x85\u2028\u2029]\s*")


def on_one_line(value):
    """``value`` with every text in it, at any depth, on one line. A text without a line break stays as it is."""
    if isinstance(value, str):
        return _BREAK.sub(" ", value.strip()) if _BREAK.search(value) else value
    if isinstance(value, list):
        return [on_one_line(one) for one in value]
    if isinstance(value, dict):
        return {key: on_one_line(one) for key, one in value.items()}
    return value
