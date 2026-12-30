# render_changed_since.py — where a user who works by hand must stop, because the note reads otherwise by now.
# version: 0.2.0
"""The readable file's words for what an action expects of its note (spec 052, ADR-1).

An action that overwrites or deletes carries what Tomo read at its place, and Hashi refuses it when the note reads
otherwise. A user who works through ``instructions.md`` by hand has nobody to refuse for them, so the file says it before
it says the change. Where the action holds a text the user can compare it; where it holds a fingerprint only the user
knows whether they have edited the place.

Pure: no Kado, no clock, no file I/O.

Design notes: docs/tomo/scripts/lib/render_changed_since.md
"""
from __future__ import annotations

from lib.render_helpers import code_span

NO_SUCH_LINE = "- **If the note has no such line**, change nothing."
_PREFIX = "A `>` or a list mark before it does not count"
# Per kind with a fingerprint: its field, and the question only the user can answer.
_QUESTIONS = {
    "replace_section": ("expected_section_sha256", "this section since Tomo read it?** Then change nothing: your edits would be lost."),
    "replace_between_markers": ("expected_block_sha256", "the lines between the markers since Tomo read them?** Then change nothing: "
                                                         "your edits would be lost."),
    "delete_source": ("expected_body_sha256", "the text of this note since Tomo read it?** Then keep the note: your edits would be lost."),
}


def changed_since(action: dict) -> list[str]:
    """The line that stops the user for an action with a fingerprint, or with a marker line that must not exist yet.
    Nothing for an action without an expectation."""
    field, question = _QUESTIONS.get(action["action"], ("", ""))
    if field and action.get(field):
        return [f"- **Have you edited {question}"]
    if absent := action.get("expected_absent_marker"):
        return [f"- **If the note has a line that begins with {code_span(absent)} by now**, change nothing. {_PREFIX}."]
    return []


def find_line(marker: str) -> str:
    """The line that says which line of the note is meant by ``marker``."""
    return f"- **Find the line:** the first one that begins with {code_span(marker)}. {_PREFIX}, and stays."


def relationship_steps(action: dict) -> list[str]:
    """The lines for one ``add_relationship``: the line Hashi finds, what it must read, and what it becomes."""
    marker = action.get("marker", "")
    steps = [f"- **Marker:** {code_span(marker)}", find_line(marker), NO_SUCH_LINE]
    if action.get("expected_line") is not None:
        steps.append(f"- **If it does not read** {code_span(action['expected_line'])}, change nothing: "
                     "it was changed after Tomo read the note.")
    return [*steps, f"- **Replace marker line with:** {code_span(action.get('line', ''))}"]
