# version: 0.3.0
"""daily_updates_doc.py — read the Daily Notes Updates section of a suggestions document.

Turns the owner's ticked tracker, log and log-link lines into daily-update
entries, and restores each entry's `source_item_key` from the structured doc.

Rationale: docs/tomo/scripts/lib/daily_updates_doc.md
"""
import re

from lib.suggestion_md import (
    RE_WIKILINK_ALIASED,
    RE_CHECKED,
    RE_UNCHECKED,
    _extract_wikilink,
    _wikilink_display,
)
from lib.tracker_proposals import split_current


# ──────────────────────────────────────────────────────────────────────────────
# Daily Notes Updates parser
# ──────────────────────────────────────────────────────────────────────────────

RE_DAILY_DATE_HEADER = re.compile(r"^###\s+\[\[([^\]]+)\]\]")
RE_DAILY_TRACKER_LINE = re.compile(r"^\s*-\s+\*\*([^*]+)\*\*\s*→\s*`?([^`\n]+)`?")
RE_DAILY_LOG_LINE = re.compile(r"^\s*-\s+(.+?)\s+—\s+(.*)")
# A log-link entry's own line is a bare wikilink — `render_daily_notes_updates_block`
# emits `- [[{target_stem}]]` with its time/position on a separate "- Position:"
# sub-field line, unlike a log-entry's single `- {time} — {content}` line. Matching
# RE_DAILY_LOG_LINE here would never fire (no em dash on this line at all).
RE_DAILY_LOG_LINK_LINE = re.compile(r"^\s*-\s+\[\[[^\]]+\]\]\s*$")
RE_TIME_HH_MM = re.compile(r"^\d{1,2}:\d{2}$")

POSITION_TOKENS = {"after_last_line", "before_first_line"}


def _parse_time_position(raw: str) -> tuple[str | None, str]:
    """Parse a time/position string into (time, position).

    Returns:
        (time, position) where:
        - "10:00" → ("10:00", "at_time")
        - "after_last_line" → (None, "after_last_line")
        - "before_first_line" → (None, "before_first_line")
        - "end of day" (legacy) → (None, "after_last_line")
        - anything else → (None, "after_last_line")
    """
    if RE_TIME_HH_MM.match(raw):
        return raw, "at_time"
    if raw in POSITION_TOKENS:
        return None, raw
    # Legacy fallback: "end of day" or any unrecognized string
    return None, "after_last_line"


def parse_daily_updates(text: str, keep_links: bool = False) -> list[dict]:
    """Parse the ## Daily Notes Updates section.

    ``keep_links`` adds the target of each Source link as ``source_link``, for
    enrich_daily_updates_with_item_keys, which takes it out again.

    Returns a list of daily update entries:
    [{date, trackers: [{field, value, reason, source_stem, accepted, current_value?}],
      log_entries: [{time, content, reason, source_stem, accepted}]}]

    F9 (spec 035) fix: log_links entries were previously never recovered —
    their own line is a bare wikilink (`- [[target]]`, no em dash), so
    matching them against RE_DAILY_LOG_LINE (built for the `- time — content`
    shape log_entries and trackers use) never fired, and the block's
    "- Position:" sub-field line had no handler either. See
    RE_DAILY_LOG_LINK_LINE.
    """
    lines = text.splitlines()
    in_section = False
    entries: list[dict] = []
    current_date: str | None = None
    current_entry: dict | None = None
    block_type: str | None = None  # "trackers", "log_entries", "log_links"
    pending_item: dict | None = None

    def _flush_pending():
        nonlocal pending_item
        if pending_item and current_entry:
            if block_type and block_type in current_entry:
                current_entry[block_type].append(pending_item)
        pending_item = None

    for line in lines:
        stripped = line.strip()

        if stripped == "## Daily Notes Updates":
            in_section = True
            continue
        if in_section and stripped.startswith("## "):
            _flush_pending()
            break
        if not in_section:
            continue

        # Date header: ### [[2026-03-26]]
        dm = RE_DAILY_DATE_HEADER.match(stripped)
        if dm:
            _flush_pending()
            current_date = dm.group(1)
            # Reuse existing entry for this date (same date can appear
            # with trackers first, then log entries in a later block)
            existing = next((e for e in entries if e["date"] == current_date), None)
            if existing:
                current_entry = existing
            else:
                current_entry = {
                    "date": current_date,
                    "trackers": [],
                    "log_entries": [],
                    "log_links": [],
                }
                entries.append(current_entry)
            block_type = None
            continue

        if not current_entry:
            continue

        # Block type headers
        if stripped.startswith("**Possible Trackers:**"):
            _flush_pending()
            block_type = "trackers"
            continue
        if stripped.startswith("**Possible Log Entries"):
            _flush_pending()
            block_type = "log_entries"
            continue
        if stripped.startswith("**Possible Log Links"):
            _flush_pending()
            block_type = "log_links"
            continue

        # Accept checkbox for the current pending item
        cb = RE_CHECKED.match(stripped)
        if cb and "accept" in cb.group(1).lower():
            if pending_item:
                pending_item["accepted"] = True
            continue
        cb_un = RE_UNCHECKED.match(stripped)
        if cb_un and "accept" in cb_un.group(1).lower():
            if pending_item:
                pending_item["accepted"] = False
            continue

        # Force Atomic Note checkbox — log_entry only. When checked, the
        # source note gets promoted to a confirmed create_atomic_note even
        # if the per-item section's own Approve box is empty. Captured
        # here as a hint; the main() function reconciles against the
        # per-item sections at the end.
        if cb and "force atomic note" in cb.group(1).lower():
            if pending_item and block_type == "log_entries":
                pending_item["force_atomic_note"] = True
            continue
        if cb_un and "force atomic note" in cb_un.group(1).lower():
            if pending_item and block_type == "log_entries":
                pending_item["force_atomic_note"] = False
            continue

        # Sub-fields: Reason, Source, Time
        if stripped.startswith("- Reason:") and pending_item:
            pending_item["reason"] = stripped.split(":", 1)[1].strip()
            continue
        if stripped.startswith("- Source:") and pending_item:
            wl = _wikilink_display(stripped)
            if wl:
                pending_item["source_stem"] = wl
                if keep_links:
                    pending_item["source_link"] = RE_WIKILINK_ALIASED.search(stripped).group(1).strip()
            continue
        if stripped.startswith("- Time:") and pending_item:
            pending_item["time"] = stripped.split(":", 1)[1].strip()
            continue
        # log_links carry their time/position on their own sub-field line
        # (the entry line itself is a bare wikilink) — see RE_DAILY_LOG_LINK_LINE.
        if stripped.startswith("- Position:") and pending_item and block_type == "log_links":
            raw_pos = stripped.split(":", 1)[1].strip()
            pending_item["time"], pending_item["position"] = _parse_time_position(raw_pos)
            continue

        # Tracker line: - **Sport** → `true` (no value yet)
        if block_type == "trackers":
            proposal, current = split_current(stripped)
            tm = RE_DAILY_TRACKER_LINE.match(proposal)
            if tm:
                _flush_pending()
                pending_item = {
                    "field": tm.group(1).strip(),
                    "value": tm.group(2).strip(),
                    "reason": "",
                    "source_stem": "",
                    "accepted": False,
                    **current,
                }
                continue

        # Log entry line: - after_last_line — content  OR  - 10:00 — content
        if block_type == "log_entries":
            lm = RE_DAILY_LOG_LINE.match(stripped)
            if lm:
                _flush_pending()
                raw_time = lm.group(1).strip()
                time_val, position_val = _parse_time_position(raw_time)
                pending_item = {
                    "time": time_val,
                    "position": position_val,
                    "content": lm.group(2).strip(),
                    "reason": "",
                    "source_stem": "",
                    "accepted": False,
                    # Populated when the user ticks the per-entry
                    # "Force Atomic Note" checkbox — default off.
                    "force_atomic_note": False,
                }
                continue

        # Log link line: - [[target_stem]] — a bare wikilink, no em dash (see
        # RE_DAILY_LOG_LINK_LINE); time/position arrive on the "- Position:"
        # sub-field line that follows and default here until that line lands.
        if block_type == "log_links":
            lm = RE_DAILY_LOG_LINK_LINE.match(stripped)
            if lm:
                _flush_pending()
                pending_item = {
                    "target_stem": _extract_wikilink(stripped) or "",
                    "time": None,
                    "position": "after_last_line",
                    "reason": "",
                    "accepted": False,
                }
                continue

    _flush_pending()
    return entries


_DAILY_DISCRIMINATOR = {
    "trackers": "field",
    "log_entries": "content",
    "log_links": "target_stem",
}


def enrich_daily_updates_with_item_keys(entries: list[dict], doc: dict) -> None:
    """Restore each daily entry's `source_item_key` from the structured doc.

    A daily-only item — one whose content is fully captured in a daily note —
    gets no per-item section, so the rendered document is the only place it
    appears, and there it carries a bare display stem. Pass 2 nonetheless emits
    a `delete_source` for it (`render_actions._build_delete_source_actions`),
    which is why its identity has to survive the round trip through markdown.

    The structured `daily_notes_updates` block the markdown was rendered from
    still holds `source_item_key`, so the key is recovered by matching on the
    daily-note stem, the bucket, and the entry's own discriminating field
    (tracker name / log content / link target). Two notes can say the same
    about a day; then the Source line decides, by its path when it shows one
    and by the name otherwise. What still fits more than one distinct key is
    ambiguous and is left unset rather than guessed — an absent key falls back
    to the inbox-root reconstruction, a wrong one names the wrong note.

    Mutates `entries` in place. A document without the field is untouched.

    F9 (spec 035): the WIRE path no longer needs this — `source_item_key`
    travels on the wire itself now (by construction, positionally, never
    ambiguous — see suggestions-render.py's `_join_daily_source_item_keys`).
    This function's only remaining caller is the plain-markdown parse path
    (`main()` below), whose rendered text still cannot carry the field, so
    the discriminator-match recovery — and its documented ambiguity gap —
    stays live there.
    """
    if not entries or not isinstance(doc, dict):
        return
    lookup: dict[tuple[str, str, str], list[str]] = {}
    for day in doc.get("daily_notes_updates") or []:
        day_stem = day.get("daily_note_stem") or ""
        for bucket, field in _DAILY_DISCRIMINATOR.items():
            for entry in day.get(bucket) or []:
                key = entry.get("source_item_key")
                if not key:
                    continue
                keys = lookup.setdefault((day_stem, bucket, str(entry.get(field, ""))), [])
                if key not in keys:
                    keys.append(key)

    for day in entries:
        day_stem = day.get("date") or ""
        for bucket, field in _DAILY_DISCRIMINATOR.items():
            for entry in day.get(bucket) or []:
                keys = lookup.get((day_stem, bucket, str(entry.get(field, "")))) or []
                key = _the_one_meant(keys, entry.pop("source_link", None), entry.get("source_stem"))
                if key:
                    entry["source_item_key"] = key


def _the_one_meant(keys: list[str], link: str | None, stem: str | None) -> str | None:
    """The key a daily entry was rendered from; None when more than one still fits."""
    if len(keys) < 2:
        return keys[0] if keys else None
    paths = {key: key.removesuffix(".md") for key in keys}
    by_path = [key for key, path in paths.items() if path == link]
    by_name = [key for key, path in paths.items() if path.rsplit("/", 1)[-1] == stem]
    return next((found[0] for found in (by_path, by_name) if len(found) == 1), None)


# `_restore_daily_item_keys` (the wire-built-output recovery that used to sit
# here) was retired by spec 035 F9: the wire now carries `source_item_key` on
# every daily entry directly (populated by construction in
# suggestions-render.py, from the structured `daily_notes_updates` block —
# never a guess), so `build_from_wire`'s verbatim passthrough already
# reproduces it and there is nothing left to restore after the fact. Its
# absence is checked by name in the F9 tests as a cheap tripwire; the real
# guard against a re-derived key sneaking back in under a different name is
# the ambiguous-discriminator fixture those same tests exercise against
# `build_wire_payload` — see `enrich_daily_updates_with_item_keys`'s docstring.
