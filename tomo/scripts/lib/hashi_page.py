# hashi_page.py — whether Tomo Hashi wrote a suggestions page itself.
# version: 0.1.0
"""The mark Hashi 0.37.0 and later sets in the properties of a ``_suggestions.md`` it saved.

The body of such a page is Hashi's summary. Nothing in it can be read as a decision, so the JSON beside it counts, also
when it equals the one Tomo wrote. A page without the mark is Tomo's own, or was saved by an older Hashi.

Design notes: docs/tomo/scripts/lib/hashi_page.md
"""
from __future__ import annotations

import re

from lib.hashi_anchor import frontmatter_close, hashi_lines

_MARK_RE = re.compile(r"tomo-hashi-rendered:\s*([\"']?)true\1\s*\Z", re.IGNORECASE)


def rendered_by_hashi(page: str) -> bool:
    """Whether the properties of ``page`` carry ``tomo-hashi-rendered: true``, in any spelling a linter leaves."""
    lines = hashi_lines(page)
    return any(_MARK_RE.match(line) for line in lines[1:max(1, frontmatter_close(lines))])
