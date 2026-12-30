# render_log_line.py — the line a user adds to a daily log by hand, and where, in the words of the readable file.
# version: 0.1.0
"""The sentences of ``instructions.md`` for a log entry and a log link (spec 052 T4.5).

The set holds the bare text; Hashi puts the bullet and the time before it (``updateLogEntry.ts``, ``updateLogLink.ts``) and
finds the place in the section (``logPosition.ts``). A user who works by hand has only these lines, so they show the
finished line. One that differs by a character is added a second time by a later run.

Pure: no Kado, no clock, no file I/O.

Design notes: docs/tomo/scripts/lib/render_log_line.md
"""
from __future__ import annotations

from lib.render_helpers import code_span

_LAST = "as the last line of that section"


def log_steps(action: dict, heading: str, level: int) -> list[str]:
    """The lines that say what to add to the section ``heading`` of the daily note, and where."""
    position, time = action.get("position"), action.get("time")
    text = f"[[{action.get('target_stem', '')}]]" if action["action"] == "update_log_link" else action.get("content", "")
    if position == "at_time" and time:
        text = f"{time}: {text}"
        where = (f"by time, right below the last entry of {time} or earlier (and its indented lines); right below the heading "
                 f"if all are later. If no entry there begins with a time, {_LAST}.")
    elif position == "before_first_line":
        where = "right below the heading."
    else:
        where = f"{_LAST}, above the next heading of the same or higher level."
    return [
        f"- **Section:** {code_span('#' * level + ' ' + heading)}",
        f"- **Position:** {where}",
        f"- **Add this line:** {code_span('- ' + text)}",
    ]
