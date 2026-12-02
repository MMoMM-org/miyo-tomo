# version: 0.1.0
"""tomo_doc_class_helpers.py — the #275 `cssclasses: [miyo-tomo-doc]` line as a declared golden exception.

Issue #275 made every Tomo working document carry `cssclasses` with the single
value `miyo-tomo-doc`. Golden and no-regression tests compare today's render against
renders frozen at older commits, which never had it. Those tests strip the class
from the NEW render with `without_tomo_doc_class` before comparing, so the
frozen goldens keep their provenance. The helper fails when the class is absent
or doubled, so the exception cannot go hollow.
"""
from __future__ import annotations

_INLINE = "cssclasses: [miyo-tomo-doc]"
_BLOCK = ("cssclasses:", "- miyo-tomo-doc")


def without_tomo_doc_class(text: str) -> str:
    """Return `text` with its one #275 class entry removed from the frontmatter.

    Accepts either form a producer emits: the line `cssclasses: [miyo-tomo-doc]`, or
    the two lines `cssclasses:` + `- miyo-tomo-doc`. Raises AssertionError unless the
    frontmatter carries exactly one of them.
    """
    lines = text.split("\n")
    assert lines and lines[0] == "---", "#275: document has no frontmatter to carry the miyo-tomo-doc class"
    try:
        end = lines.index("---", 1)
    except ValueError as exc:
        raise AssertionError("#275: document frontmatter is not closed") from exc

    hits: list[tuple[int, int]] = []
    for i in range(1, end):
        if lines[i] == _INLINE:
            hits.append((i, 1))
        elif lines[i] == _BLOCK[0] and i + 1 < end and lines[i + 1] == _BLOCK[1]:
            hits.append((i, 2))
    assert len(hits) == 1, (
        f"#275: expected the miyo-tomo-doc class exactly once in the frontmatter, found {len(hits)}"
    )
    start, length = hits[0]
    return "\n".join(lines[:start] + lines[start + length:])
