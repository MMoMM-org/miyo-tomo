# left_out_notices.py — the sentence the user reads for a change that is not in the set.
# version: 0.1.0
"""Turns the records of ``left_out`` into lines for the instruction document and the shell report (spec 052),
and those of sources that were not confirmed into lines for the shell report.

The record holds a token, because it is also read by the coverage check and may reach stderr. The words
live here, once, so that both places the user reads carry the same line. No ids, no action names, no
values or note text.

Design notes: docs/tomo/scripts/lib/left_out_notices.md
"""
from __future__ import annotations

from lib import left_out
from lib.render_helpers import _stem

# Every cause a producer uses needs a line here; the fallback is true but does not help the user.
_REASONS = {
    "child-missing": "the note was not found",
    "non-markdown-asset": "the file is not a note",
    left_out.DEPENDENCY_LEFT_OUT: "it needs a note that these instructions do not file or create",
    "line-outside-body": "the line stands in a part of the note that Tomo does not change, such as a code block",
    "line-unclear": "Tomo cannot read the line with certainty",
    "line-without-link": "the line holds text but no link, so Tomo leaves it as it is",
    "no-certain-place": "the note has no such line, and no certain place for a new one",
    "note-unreadable": "Tomo could not read the note",
    "property-exists": "the note already has this property",
    "relationship-not-configured": "your vault configuration does not say how this line is written",
    "single-link-only": "the line takes only one new link, and another one was chosen",
}
_NO_WORDS = "Tomo could not make this change safely"


def _subject(entry: dict) -> str:
    note, field = f"[[{_stem(entry['note'])}]]", entry.get("field")
    kind = entry["kind"]
    if kind == "link_to_moc":
        return f"the entry for [[{field}]] in {note}" if field else f"an entry in {note}"
    if kind in ("remove_up_link", "resolve_dead_link"):
        return f"the link to `{field}` in {note}"
    if kind == "insert_under_marker":
        return f"the text for {note}"
    return f"`{field}` in {note}" if field else note


def left_out_notices(records: list[dict]) -> list[str]:
    """One line per change and cause, for the changes the user has to know about."""
    lines = [
        f"- ⚠️ **Not changed:** {_subject(entry)} — {_REASONS.get(entry['cause'], _NO_WORDS)}"
        for entry in records if left_out.concerns_user(entry)
    ]
    return list(dict.fromkeys(lines))


def dropped_source_notices(records: list[dict]) -> list[str]:
    """One line per source of which no note was made, because Kado could not confirm it."""
    lines = [
        f"- ⚠️ **Not filed:** [[{_stem(record['probed_path'])}]] — " + (
            "there is no note at its place in the inbox any more"
            if record.get("kind") == "not-found" else
            "Tomo could not reach it. It stays in the inbox; run `/inbox` again when Kado answers"
        )
        for record in records
    ]
    return list(dict.fromkeys(lines))
