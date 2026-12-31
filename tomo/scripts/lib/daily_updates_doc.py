# version: 0.5.0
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
# A title can hold a bracket: `- [[Plan [draft]]]`.
RE_DAILY_LOG_LINK_LINE = re.compile(r"^\s*-\s+\[\[((?:(?!\[\[).)+?)\]\]\s*$")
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


def linked_notes(doc: dict) -> frozenset[str]:
    """The notes the log links of a structured document lead to, as its page names them."""
    return frozenset(link["target_stem"] for day in doc.get("daily_notes_updates") or []
                     for link in day.get("log_links") or [] if link.get("target_stem"))


def _linked_note(line: str, offered: frozenset[str]) -> str | None:
    """The note a log-link line leads to, None for any other line. One that was offered counts as it stands there: a
    title can hold what ends a link (`#`, `|`, `[[`)."""
    if line.startswith("- [[") and line.endswith("]]") and line[4:-2] in offered:
        return line[4:-2]
    found = RE_DAILY_LOG_LINK_LINE.match(line)
    if not found:
        return None
    name = found.group(1).strip()
    return name if "[" in name or "]" in name else _extract_wikilink(line) or name


def parse_daily_updates(text: str, keep_links: bool = False, offered: frozenset[str] = frozenset()) -> list[dict]:
    """Parse the ## Daily Notes Updates section.

    ``keep_links`` adds the target of each Source link as ``source_link``, for
    enrich_daily_updates_with_item_keys, which takes it out again. ``offered``
    are the `linked_notes` of the document the page was rendered from.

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
            linked = _linked_note(stripped, offered)
            if linked is not None:
                _flush_pending()
                pending_item = {
                    "target_stem": linked,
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
    still holds `source_item_key`. An entry is bound by its Source line: by the
    path it shows, or by its name when one source of that day has it. Its text
    is the user's to edit, so it only decides between namesakes, and for a log
    link, which has no Source line. What does not fit exactly one source stays
    unset, and a source without a path is not deleted (`render_source_actions`).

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
    rendered: dict[str, list[tuple[str, str, str]]] = {}
    for day in doc.get("daily_notes_updates") or []:
        rendered.setdefault(day.get("daily_note_stem") or "", []).extend(
            (bucket, str(entry.get(field, "")), entry["source_item_key"])
            for bucket, field in _DAILY_DISCRIMINATOR.items()
            for entry in day.get(bucket) or [] if entry.get("source_item_key"))

    for day in entries:
        of_day = rendered.get(day.get("date") or "", [])
        for bucket, field in _DAILY_DISCRIMINATOR.items():
            texts = [str(entry.get(field, "")) for entry in day.get(bucket) or []]
            for entry, text in zip(day.get(bucket) or [], texts):
                link, stem = entry.pop("source_link", None), entry.get("source_stem")
                alike = [key for where, what, key in of_day if (where, what) == (bucket, text)]
                if stem:
                    key = _named_source({key for _where, _what, key in of_day}, link, stem, set(alike))
                else:  # two rows with one text of which one was rendered: the user made the other
                    key = alike[0] if len(set(alike)) == 1 and texts.count(text) <= len(alike) else None
                if key:
                    entry["source_item_key"] = key


def _named_source(keys: set[str], link: str | None, stem: str, alike: set[str]) -> str | None:
    """The one of ``keys`` a Source line means; ``alike`` are those whose entry has the same text."""
    by_path = [key for key in keys if key.removesuffix(".md") == link]
    by_name = {key for key in keys if key.removesuffix(".md").rsplit("/", 1)[-1] == stem}
    found = by_path or (by_name if len(by_name) == 1 else by_name & alike)
    return next(iter(found)) if len(found) == 1 else None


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
