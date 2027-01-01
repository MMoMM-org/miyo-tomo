# day_entries.py — what the suggestions document says about an inbox note that also has entries for the day.
# version: 0.1.0
"""Says that an accepted entry for the day deletes its inbox note, also when the note's suggestion is declined (spec 052).

That is the owner's decision. The words of a weak suggestion ("kept in inbox") are only true for a note without such an
entry, and nothing told the user about the deletion before they accepted one. Which entries are left to accept is known
only after the daily notes were read, so the finished suggestions are changed here.

Design notes: docs/tomo/scripts/lib/day_entries.md
"""
from __future__ import annotations

DELETES = ("An accepted entry deletes the inbox note it comes from, also when you decline the suggestion of that note below. "
           "To keep the note, tick `Keep source files` at its suggestion.")
LINK = "A link among these entries leads nowhere when no note is made from the suggestion it names."

WEAK_KEPT = "below the 0.5 threshold; kept in inbox."
WEAK_NO_NOTE = "below the 0.5 threshold; no note is made of it."
WEAK_STAYS = ("Tomo did not promote this to an atomic note. Tick **Force Atomic Note** to create one anyway; "
              "otherwise it stays in the inbox.")
WEAK_DELETES = ("Tomo did not promote this to an atomic note. Tick **Force Atomic Note** to create one anyway. An accepted entry of it under "
                "**Daily Notes Updates** deletes the inbox note, unless you tick **Keep source files**; without one it stays in the inbox.")
_KEEP = "- [ ] Keep source files"


def tell_deletion(sections: list[dict], days: list[dict]) -> list[str]:
    """The lines for the top of the daily entries, [] when no note of ``sections`` has an entry in ``days``.

    Changes the weak suggestions among them in place: they say what an accepted entry does, and offer `Keep source files`
    as the others do.
    """
    entries = [(bucket, entry) for day in days for bucket in ("trackers", "log_entries", "log_links") for entry in day.get(bucket) or []]
    feeding = {entry.get("source_item_key") for _bucket, entry in entries}
    told = [action for section in sections if section.get("item_key") in feeding
            for action in section["actions"] if action.get("kind") == "create_atomic_note"]
    for action in told:
        action["rendered_md"] = _weak(action["rendered_md"])
    if not told:
        return []
    offered = {(action.get("item") or {}).get("title") for action in told}
    linked = any(bucket == "log_links" and entry.get("target_stem") in offered for bucket, entry in entries)
    return [DELETES, "", *([LINK, ""] if linked else [])]


def _weak(text: str) -> str:
    """``text`` with the words for a note that has entries, when it is a weak suggestion; any other as it is."""
    lines = text.split("\n")
    if WEAK_STAYS not in lines:
        return text
    return "\n".join([
        *(WEAK_DELETES if line == WEAK_STAYS else
          line.replace(WEAK_KEPT, WEAK_NO_NOTE) if line.startswith("**Atomic-worthiness:**") else line for line in lines),
        _KEEP])
