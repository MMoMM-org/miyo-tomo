# render_steps.py — how the steps of the readable file build on each other, for a user who works by hand.
# version: 0.1.0
"""The order, the conditions and the general rules of ``instructions.md`` (spec 052 T4.5).

Hashi runs a set by kind, takes over what the set itself changes at a guarded place, counts a change that is there as
done, and withholds what depends on an action that was not carried out. A user who works by hand has the order of the
file and its words. So no step stands behind one that changes the line or the place it names, a step says which others
it needs, and the file begins with what a ticked box means.

Pure: no Kado, no clock, no file I/O.

Design notes: docs/tomo/scripts/lib/render_steps.md
"""
from __future__ import annotations

BY_HAND = ("**By hand:** take the steps from the top to the bottom, and tick the box of each one that is done. A change that is there "
           "already is done too. If its place is missing or taken, or the step says to change nothing or to keep the note, leave it "
           "undone and its box empty.")
_BOX = "- [ ] Applied"

# Hashi's kindOrder.ts, except that a relationship line comes before the fixes for one link: it names the line as Tomo
# read it, and its new text holds their result already.
_LINK_ORDER = ("link_to_moc", "insert_under_marker", "edit_note_text", "edit_frontmatter", "add_relationship",
               "remove_up_link", "resolve_dead_link")


def in_order(actions: list[dict]) -> list[dict]:
    """The actions of the section "MOC Links" in the order a user can follow. Those of one kind stay as they are."""
    return sorted(actions, key=lambda action: _LINK_ORDER.index(action["action"]))


def with_condition(entry: str, action: dict) -> str:
    """``entry`` with the steps that ``action`` depends on named right below its box."""
    needed = action.get("depends_on")
    if not needed:
        return entry
    *others, last = sorted(needed, key=lambda step: (len(step), step))
    steps = f"steps {', '.join(others)} and {last} are" if others else f"step {last} is"
    otherwise = "keep it" if action["action"] == "delete_source" else "change nothing"
    return entry.replace(f"\n{_BOX}", f"\n{_BOX}\n- **Only if {steps} done.** Otherwise {otherwise}.", 1)
