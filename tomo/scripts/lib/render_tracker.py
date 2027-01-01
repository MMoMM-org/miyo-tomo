# render_tracker.py — how a user changes a daily note's tracker by hand, in the words of the readable file.
# version: 0.2.1
"""Tells the user of ``instructions.md`` which line of the daily note to change, and to what (spec 052).

Hashi finds a tracker by its syntax and changes that one place; it never adds a line. A user who works by hand has only
these sentences, so they name the place Hashi's ``guards/locators.ts`` finds (mirrored in ``tracker_values``) and the
line ``updateTracker.ts`` writes there.

Pure: no Kado, no clock, no file I/O.

Design notes: docs/tomo/scripts/lib/render_tracker.md
"""
from __future__ import annotations

from lib.render_changed_since import NO_SUCH_LINE
from lib.render_helpers import code_span
from lib.tracker_proposals import proposal_text
from lib.tracker_values import names_a_callout

_CHECKBOXES = ("checkbox", "task_checkbox")


def tracker_steps(action: dict) -> list[str]:
    """The lines that say what to do for one ``update_tracker`` action."""
    if action.get("syntax") in _CHECKBOXES:
        return [_box(action), NO_SUCH_LINE]
    begin = "> " if action.get("syntax") == "callout_body" else ""
    field = f"{begin}{action.get('field', '')}::"
    old = action.get("expected_value")
    if old:
        stop = f"- **If its value is not** {code_span(old)}, change nothing: it was changed after Tomo read the note."
    else:
        stop = "- **If it has a value already**, change nothing (spaces are no value): it was entered after Tomo read the note."
    return [
        f"- **Find the tracker:** {_callout_line(action, field) if begin else _inline_field(field)}",
        NO_SUCH_LINE,
        stop,
        f"- **{'Replace' if old else 'Add'} the value.** The tracker then reads:",
        f"  {code_span(field + ' ' + proposal_text(action.get('value', '')))}",
    ]


def _box(action: dict) -> str:
    empty, ticked = (code_span(f"- [{mark}] {action.get('field', '')}") for mark in " x")
    if action.get("value"):          # Hashi ticks for every value JavaScript takes for true; these are the same ones
        return (f"- **Tick the box:** change the first line that is exactly {empty} to {ticked}, wherever it stands in the note. "
                f"If a line {ticked} is there already, nothing is left to do.")
    return f"- **Untick the box:** change every line that is exactly {ticked} to {empty}, wherever it stands in the note."


def _inline_field(field: str) -> str:
    return (f"the first line in the note that begins with {code_span(field)}; before it may stand a `-` or `*`, then a `>`, each with a space behind it. "
            f"Its value is all that follows. Without one, the first {code_span(f'[{field} …]')} in a line, and without that the first {code_span(f'({field} …)')}: "
            "keep the brackets and everything around them.")


def _callout_line(action: dict, field: str) -> str:
    section = action.get("section")
    section = action.get("field", "") if section is None else section
    if names_a_callout(section):
        return f"the first line that begins with {code_span(field)} in the callout {code_span(section)}. Its value is all that follows."
    return (f"the first line that begins with {code_span(field)} under the heading {code_span(section)}. "
            "Without that heading, look in the callout that has this title right after its `[!…]`. Its value is all that follows.")
