# render_link_fixes.py — how a user takes out or redirects one broken link by hand, in the words of the readable file.
# version: 0.1.0
"""The sentences of ``instructions.md`` for ``remove_up_link`` and ``resolve_dead_link`` (spec 052 T4.5).

Tomo knows the name of the link only, not how the note writes it. Hashi finds every form of it (``removeUpLink.ts``,
``resolveDeadLink.ts``), so the sentences name each form with what becomes of it, and what stays.

Pure: no Kado, no clock, no file I/O.

Design notes: docs/tomo/scripts/lib/render_link_fixes.md
"""
from __future__ import annotations

from lib.garden_relationship_lines import new_target
from lib.render_changed_since import find_line
from lib.render_helpers import code_span


def up_link_steps(link: str) -> list[str]:
    """The lines for one link that leaves the ``up::`` line; Hashi's handler knows no other marker."""
    return [
        find_line("up::"),
        f"- **Link to remove:** the first {code_span(f'[[{link}]]')} on that line, also with a display text ({code_span(f'[[{link}|…]]')}), "
        "together with the comma and space between it and the link before it, or after it when it is the first. "
        "`up::` itself stays, also without a link.",
    ]


def dead_link_steps(target: str, replace: str) -> list[str]:
    """The lines for one dead link: without ``replace`` only its text stays."""
    new = new_target(replace) if replace else ""
    bare, shown = (f"[[{new}]]", f"[[{new}|words]]") if new else (target, "words")
    forms = (f"in the text of the note, every {code_span(f'[[{target}]]')} becomes {code_span(bare)}, "
             f"and every {code_span(f'[[{target}|words]]')} becomes {code_span(shown)}.")
    return [
        f"- **Repoint:** {forms}" if new else f"- **Unlink:** {forms} An embed loses its `!` too.",
        f"- **Leave as they are:** the properties, and links to a part of that note ({code_span(f'[[{target}#…]]')}).",
    ]
