# version: 0.4.0
"""suggestion_md.py — line primitives shared by the suggestions-document walkers.

Checkbox, bold-field and wikilink patterns plus the helpers that read them,
and the tag-list reader. suggestion-parser.py and the walker modules in lib/
read the rendered markdown through these, so every walker agrees on what a
ticked box, a field line and a link are.

Rationale: docs/tomo/scripts/lib/suggestion_md.md
"""
import re




# Checkbox lines
RE_CHECKED = re.compile(r"^\s*-\s+\[x\]\s*(.*)", re.IGNORECASE)
RE_UNCHECKED = re.compile(r"^\s*-\s+\[\s\]\s*(.*)", re.IGNORECASE)

# Bold field: **Name:** value
RE_FIELD = re.compile(r"^\s*\*\*([^*]+)\*\*[:\s]*(.*)")

# Wikilink: [[Note Name]]  or  [[Note Name#anchor]]
RE_WIKILINK = re.compile(r"\[\[([^\]#|]+)(?:[#|][^\]]*)?\]\]")

# The placeholder the document writes for a field the user has not filled in.
RE_EMPTY_WIKILINK = re.compile(r"\[\[\s*\]\]")

# The same link, with its alias kept: group 1 = target, group 2 = alias or None.
RE_WIKILINK_ALIASED = re.compile(
    r"\[\[([^\]#|]+)(?:#[^\]|]*)?(?:\|([^\]]*))?\]\]"
)


# The box at the top of a suggestions document or a garden audit, in whatever state. A note goes on after the word.
_RE_APPROVED = re.compile(r"^\s*-\s+\[(.)\]\s+Approved(?P<goes_on>[ \t]*(?:\w|\[\[))?", re.MULTILINE | re.IGNORECASE)


def is_approved(document: str) -> bool:
    """Whether the user has ticked the box of the document. A text below it can hold a line like it, so the first one decides.

    `Approved the budget` is a note, unless there is no other: the user can have written into the label of the box.
    """
    boxes = list(_RE_APPROVED.finditer(document))
    box = next((one for one in boxes if not one["goes_on"]), next(iter(boxes), None))
    return box is not None and box.group(1) in "xX"


# The parts of a suggestions document, as `suggestions-render.py` heads them. Any other heading is a line of the user's.
_PARTS = frozenset({"## Summary", "## Daily Notes Updates", "## Tag-Handler Updates", "## Attachment Conflicts", "## Suggestions",
                    "## Proposed MOCs", "## Needs Attention"})


def begins_part(line: str) -> bool:
    """Whether the next part of the document begins here, which is where the one before it ends."""
    return line.strip() in _PARTS


# The words of a label, up to the first sign: `Approve (create this MOC …)`, `Approve ✅ 2026-12-30`.
_RE_LABEL = re.compile(r"[\w \t]*")
# What a label can end with beside its bare words: `Keep source files`, `Approved`.
_RE_ENDING = re.compile(r"(?<=source|atomic) (?:files?|note)$|(?<=^approve)d$|(?<=^accept)ed$")
# Bold, italic and highlighted: `**Approve**` is `Approve`. A text that is crossed out stays what it is.
_RE_EMPHASIS = re.compile(r"[*_=]+")


def decision_of(text: str) -> str | None:
    """Which decision the box with this text is about; None for a box that is none of the document's.

    With another word or a link behind the label it is a task of the user's: `Approve the budget`, `Delete [[Old photos]]`.
    `Approved` alone is the box of a suggestion too; the one of the whole document is read by `is_approved`.
    """
    # Plain comparisons with `label`: the decision inventory (spec 038) is checked against the ones it finds in the code.
    plain = _RE_EMPHASIS.sub("", text).strip()
    words = _RE_LABEL.match(plain).group()
    if plain.startswith("[[", len(words)):
        return None
    label = _RE_ENDING.sub("", words.strip().lower())
    if label == "approve" or label == "accept":
        return "approve"
    if label == "keep source":
        return "keep source"
    if label == "delete source" or label == "delete":
        return "delete source"
    if label == "force atomic":
        return "force atomic"
    return None


def _is_checked(line: str) -> bool:
    return bool(RE_CHECKED.match(line))


def _checkbox_text(line: str) -> str:
    """Return the text after the checkbox marker."""
    m = RE_CHECKED.match(line) or RE_UNCHECKED.match(line)
    return m.group(1).strip() if m else ""


def _extract_wikilink(text: str) -> str | None:
    """Return the first wikilink target found, or None."""
    m = RE_WIKILINK.search(text)
    return m.group(1).strip() if m else None


def _wikilink_or_text(text: str) -> str:
    """Return the wikilink target, else the raw text — but never a bare `[[]]`.

    The document renders an unset field as an empty wikilink for the user to
    fill in (`- **Parent:** [[]]`). `RE_WIKILINK` needs a character inside the
    brackets, so that placeholder never matches, and the plain `wl or text`
    fallback keeps it as if it were a real value. Downstream it is a path: the
    renderer looks for a MOC named `[[]]`, and the note template wraps it into
    `up:: [[[[]]]]`.

    An empty pair of brackets means the user left the field blank. Return "",
    which every caller already treats as absent.
    """
    wl = _extract_wikilink(text)
    if wl:
        return wl
    return "" if RE_EMPTY_WIKILINK.fullmatch(text.strip()) else text


def _wikilink_display(text: str) -> str | None:
    """Return the first wikilink's DISPLAY text — its alias, else its target.

    A source link is path-qualified with an alias only when two items in the
    run share a filename (spec 034 T5.1): `[[100 Inbox/Places/Dresden|Dresden]]`.
    The path is the vault's way of saying WHICH note; the alias is the bare
    filename the document shows. Identity comes from `item_key`, so the parsed
    display value stays the bare stem on both parser paths (ADR-2) — the wire
    path records `stem` in the same field, and the two must agree.

    An unaliased link is returned verbatim, so every pre-T5.1 document parses
    exactly as it did.
    """
    m = RE_WIKILINK_ALIASED.search(text)
    if not m:
        return None
    alias = m.group(2)
    return alias.strip() if alias and alias.strip() else m.group(1).strip()


def _parse_tags(value: str) -> list[str]:
    """
    Parse tags from a variety of formats:
      - Comma-separated:   topic/knowledge, type/note/normal
      - Hash-prefixed:     #topic/knowledge, #type/note/normal
      - YAML list:         ['topic/knowledge', 'type/note/normal']
      - Space-separated hash tags on one line
    Returns a list of clean tag strings (no leading #).
    """
    # Strip surrounding brackets/quotes that look like YAML inline list
    stripped = value.strip()
    if stripped.startswith("[") and stripped.endswith("]"):
        stripped = stripped[1:-1]

    # Split on commas or spaces (if comma-separated, prefer comma)
    if "," in stripped:
        parts = [p.strip().strip("'\"") for p in stripped.split(",")]
    else:
        parts = [p.strip().strip("'\"") for p in stripped.split()]

    # Remove leading # and empty strings
    tags = [p.lstrip("#") for p in parts if p and p != "#"]
    return tags
