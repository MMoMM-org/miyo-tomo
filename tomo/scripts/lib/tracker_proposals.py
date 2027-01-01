# tracker_proposals.py — a tracker proposal beside the value the daily note holds now.
# version: 0.3.0
"""What the suggestions document says about the value a tracker proposal would replace (spec 052, ADR-5).

The user replaces a tracker value only on purpose if the proposal shows it. The reducer calls this
module to read each daily note once, to put ``current_value`` on every tracker proposal and to take
out the proposals the note already fulfils; the document writer and its parser share the suffix that
carries the value in Markdown. Pass 2 shares the configuration and the read. Where a value stands is ``tracker_values``' business.

``current_value``: ``""`` is no value, None is unknown, an absent key is a document from before
this existed. Kado only through the client handed in; no note text in any message.

Design notes: docs/tomo/scripts/lib/tracker_proposals.md
"""
from __future__ import annotations

import json
import re
from collections.abc import Mapping
from pathlib import Path
from typing import NamedTuple, Optional

from lib import tracker_values
from lib.kado_client import KadoNotFoundError
from lib.review_hashi_text import JS_WS

# As shared-ctx-builder resolves it; a shared-ctx.json from before that still holds the alias.
_SYNTAX_ALIASES = {"task_checkbox": "checkbox"}
_DEFAULT_SYNTAX = "inline_field"
_BOX_STATES = {"true": True, "false": False}

_NO_VALUE = " (no value yet)"
_UNKNOWN = " (current value unknown)"
_CURRENTLY = " (currently "


class DailyNotes(NamedTuple):
    missing: int               # groups whose daily note does not exist
    already_there: list[dict]  # {"daily_note_stem", "tracker"} of each proposal taken out


def load_tracker_fields(shared_ctx_path) -> dict[str, dict]:
    """Read {field_name: {syntax, section}} from shared-ctx.json.

    shared-ctx's `tracker_fields` is the vault config's `trackers:` already
    flattened by shared-ctx-builder, so this reads the derived artifact rather
    than duplicating that flattening (which also computes keywords and
    descriptions nothing here needs).

    Fail-open: a missing, unreadable, or shapeless file yields {}. Pass 2 then
    emits the values it emitted before this existed, and Pass 1 shows every
    current value as unknown. Neither may become unrunnable because a derived
    cache is absent.
    """
    path = Path(shared_ctx_path) if shared_ctx_path else None
    if not path or not path.exists():
        return {}
    try:
        ctx = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError, UnicodeDecodeError):
        return {}
    daily = ctx.get("daily_notes") if isinstance(ctx, dict) else None
    fields = daily.get("tracker_fields") if isinstance(daily, dict) else None
    out: dict[str, dict] = {}
    for f in fields if isinstance(fields, list) else []:
        name = f.get("name") if isinstance(f, dict) else None
        if isinstance(name, str) and name.strip():
            out[name.strip()] = {"syntax": f.get("syntax"), "section": _section_text(f.get("section"))}
    return out


def _section_text(section):
    """The heading a number in the configuration stands for: YAML reads an unquoted `section: 2026` as one."""
    if isinstance(section, (int, float)) and not isinstance(section, bool):
        return str(section)
    return section


def tracker_place(tracker_fields: Mapping[str, dict], entry: dict) -> tuple[object, object]:
    """(syntax, section) Pass 2 writes an approved entry with: the configuration first, then the entry's own.

    Neither is checked: a value the configuration holds and the wire does not know comes back as it is.
    """
    configured = tracker_fields.get(entry.get("field", "")) or {}
    syntax = configured.get("syntax") or entry.get("syntax") or _DEFAULT_SYNTAX
    if isinstance(syntax, str):
        syntax = _SYNTAX_ALIASES.get(syntax, syntax)
    return syntax, configured.get("section") or entry.get("section") or None


# ── Reading the daily notes ──────────────────────────────────────────────────

def annotate_daily_notes(
    daily_groups: dict[str, dict],
    daily_path_by_stem: dict[str, str],
    client,
    tracker_fields: Optional[dict[str, dict]] = None,
) -> DailyNotes:
    """Set `exists` and every tracker's `current_value`; take out what the note already holds.

    One full Kado read per unique daily-note path. Fail-open: without a client, or on any error
    other than a definitive not-found, the note counts as existing and its values as unknown,
    never as missing or blank. A group left without any entry is removed. Mutates `daily_groups`.
    """
    missing = 0
    already_there: list[dict] = []
    cache: dict[str, tuple[bool, Optional[str]]] = {}
    for stem, group in list(daily_groups.items()):
        exists, content = read_daily_note(client, daily_path_by_stem.get(stem), cache)
        if not exists:
            group["exists"] = False
            missing += 1
        kept: list[dict] = []
        for tracker in group["trackers"]:
            field = tracker["field"]
            configured = (tracker_fields or {}).get(field) if isinstance(field, str) else None
            current, found = _current(exists, content, field, configured)
            tracker["current_value"] = current
            if found and _same(tracker["value"], current, _syntax(configured)):
                already_there.append({"daily_note_stem": group["daily_note_stem"], "tracker": tracker})
            else:
                kept.append(tracker)
        dropped = len(kept) < len(group["trackers"])
        group["trackers"] = kept
        if dropped and not (kept or group["log_entries"] or group["log_links"]):
            del daily_groups[stem]
    already_there.sort(key=lambda entry: entry["daily_note_stem"])
    return DailyNotes(missing, already_there)


def read_daily_note(client, path: Optional[str], cache: dict) -> tuple[bool, Optional[str]]:
    """(exists, content); content None when it could not be read. Each path is read once per `cache`."""
    if client is None or not path:
        return True, None
    # The analyst emits an extensionless daily_note_path. Kado's note read is .md-only and
    # answers VALIDATION_ERROR, not NOT_FOUND, without the extension: a missing note would
    # pass for an existing one.
    read_path = path if path.endswith(".md") else f"{path}.md"
    if read_path not in cache:
        try:
            content = client.read_note(read_path).get("content")
            cache[read_path] = (True, content if isinstance(content, str) else None)
        except KadoNotFoundError:
            cache[read_path] = (False, None)
        except Exception:  # noqa: BLE001 — transient/other error: exists, value unknown
            cache[read_path] = (True, None)
    return cache[read_path]


def _syntax(configured: Optional[dict]) -> Optional[str]:
    """The syntax Pass 2 writes with; None for a field without a usable configuration."""
    if configured is None:
        return None
    syntax = configured.get("syntax") or _DEFAULT_SYNTAX
    return _SYNTAX_ALIASES.get(syntax, syntax) if isinstance(syntax, str) else None


def _current(
    exists: bool, content: Optional[str], field: str, configured: Optional[dict]
) -> tuple[Optional[str], bool]:
    """(current_value, whether the field stands in the note)."""
    if not exists:
        return tracker_values.NO_VALUE, False
    syntax = _syntax(configured)
    if content is None or syntax is None:
        return None, False
    section = configured.get("section") or None
    if syntax == "callout_body" and not isinstance(section, (str, type(None))):
        return None, False  # a list, or the boolean YAML makes of an unquoted `section: Yes`
    try:
        value = tracker_values.current_value(content, field, syntax, section)
    except ValueError:  # a syntax the wire does not know
        return None, False
    if value is None:
        return tracker_values.NO_VALUE, False
    # A character that ends a line for the document's parser would cut the proposal in two.
    if value and value.splitlines() != [value]:
        return None, False
    return value, True


def _same(proposed, current: str, syntax: Optional[str]) -> bool:
    text = proposal_text(proposed).strip(JS_WS)
    ticked = _BOX_STATES.get(text.lower()) if syntax == "checkbox" else None
    if ticked is not None:
        text = tracker_values.TICKED if ticked else tracker_values.NO_VALUE
    return text == current


def wire_value(value, syntax):
    """An approved value as `update_tracker` carries it: a boolean for a checkbox.

    Hashi ticks the box for every truthy value, and the text "false" is one. Any other text stays as
    it is, and so does every value of a syntax that writes the value into the note.
    """
    if isinstance(value, str) and _syntax({"syntax": syntax}) == "checkbox":
        return _BOX_STATES.get(value.strip(JS_WS).lower(), value)
    return value


# ── The document ─────────────────────────────────────────────────────────────

def proposal_text(value) -> str:
    """A proposed value as the document shows it and Pass 2 writes it."""
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def _code(value: str) -> str:
    """A code span: its fence is longer than any run of backticks inside."""
    fence = "`" * (max(map(len, re.findall("`+", value)), default=0) + 1)
    pad = " " if value.startswith("`") or value.endswith("`") else ""
    return f"{fence}{pad}{value}{pad}{fence}"


def current_suffix(tracker: dict) -> str:
    """What follows the proposed value; nothing for an entry without `current_value`."""
    if "current_value" not in tracker:
        return ""
    current = tracker["current_value"]
    if current is None:
        return _UNKNOWN
    return f"{_CURRENTLY}{_code(current)})" if current else _NO_VALUE


def split_current(line: str) -> tuple[str, dict]:
    """The tracker line without its suffix, and {"current_value": …} or {} for a line without one."""
    if line.endswith(_NO_VALUE):
        return line[:-len(_NO_VALUE)], {"current_value": tracker_values.NO_VALUE}
    if line.endswith(_UNKNOWN):
        return line[:-len(_UNKNOWN)], {"current_value": None}
    closing = re.search(r"(?<!`)(`+)\)\Z", line)
    if closing:
        fence = closing.group(1)
        start = line.rfind(_CURRENTLY + fence, 0, closing.start())
        value = line[start + len(_CURRENTLY + fence):closing.start()]
        if start >= 0 and value and fence not in value:
            padded = value.startswith(" ") and value.endswith(" ")
            return line[:start], {"current_value": value[1:-1] if padded else value}
    return line, {}


def already_there_lines(already_there: list[dict], link) -> list[str]:
    """The proposals the daily notes already fulfil, told without a box to tick.

    They belong above the first `### [[day]]`: the parser reads entries only below one, so no
    value in them can pass for an entry. `link` gives the wikilink target of a tracker's source.
    """
    if not already_there:
        return []
    lines = ["**Already in the daily note (nothing to do):**"]
    for entry in already_there:
        tracker = entry["tracker"]
        value = _code(proposal_text(tracker["value"]).strip(JS_WS) or " ")
        lines.append(
            f"- [[{entry['daily_note_stem']}]]: **{tracker['field']}** is {value} (from [[{link(tracker)}]])"
        )
    return [*lines, ""]
