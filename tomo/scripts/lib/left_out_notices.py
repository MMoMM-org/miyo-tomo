# left_out_notices.py — the sentence the user reads for a change that is not in the set.
# version: 0.5.0
"""Turns the records of ``left_out`` into lines for the instruction document and the shell report (spec 052),
and the reports of the guards into lines for the shell report: the document has a section of its own for each.

A run that passes the coverage check shows the user nothing of the document. So every guard that takes out an
approved change needs its line here.

The record holds a token, because it is also read by the coverage check and may reach stderr. The words
live here, once, so that both places the user reads carry the same line. No ids, no action names, no
values or note text.

Design notes: docs/tomo/scripts/lib/left_out_notices.md
"""
from __future__ import annotations

from collections.abc import Callable

from lib import left_out
from lib.render_helpers import _stem

# Every cause a producer uses needs a line here; the fallback is true but does not help the user.
_REASONS = {
    "child-missing": "the note was not found",
    "non-markdown-asset": "the file is not a note",
    left_out.DEPENDENCY_LEFT_OUT: "it needs a note that these instructions do not file or create",
    left_out.PART_LEFT_OUT: "it belongs to a note that these instructions do not file or create; the rest of the line "
                            "is in them",
    "line-outside-body": "the line stands in a part of the note that Tomo does not change, such as a code block",
    "line-unclear": "Tomo cannot read the line with certainty",
    "line-without-link": "the line holds text but no link, so Tomo leaves it as it is",
    "member-unclear": "several notes were made from its source, and Tomo cannot tell which one belongs there",
    "no-certain-place": "the note has no such line, and no certain place for a new one",
    "no-usable-link": "the name of the new parent cannot be linked, for example because it has brackets or starts "
                      "with `#`",
    "note-unreadable": "Tomo could not read the note",
    "parent-cannot-move": "its present link would be lost, because Tomo cannot move it to another line",
    "property-exists": "the note already has this property",
    "relationship-not-configured": "your vault configuration does not say clearly how this line is written",
    "single-link-only": "the line takes only one new link, and another one was chosen",
    "source-unclear": "several notes in the inbox have that name, and Tomo cannot tell for which one you ticked it",
    "text-not-found": "Tomo cannot find the text of this suggestion any more. As long as its notes are in the inbox, `/inbox` "
                      "suggests it again",
    "tracker-has-value": "the daily note has a value there that the suggestions did not show",
    "tracker-not-configured": "your vault configuration does not say how this tracker is written",
    "tracker-two-values": "another approved entry sets it to a different value",
    "tracker-value-unusable": "the approved value is not a text, a number or a yes or no",
}
_NO_WORDS = "Tomo could not make this change safely"


def _subject(entry: dict) -> str:
    note, field = f"[[{_stem(entry['note'])}]]", entry.get("field")
    kind = entry["kind"]
    if kind == left_out.FORCE_ATOMIC:
        return f"no note of its own was made from {note}"
    if kind == "link_to_moc":
        return f"the entry for [[{field}]] in {note}" if field else f"an entry in {note}"
    if kind in ("remove_up_link", "resolve_dead_link"):
        return f"the link to `{field}` in {note}"
    if kind == "insert_under_marker":
        return f"the text for {note}" if entry["note"] else "the text of a tag handler"
    if entry["cause"] == left_out.PART_LEFT_OUT:
        return f"a part of `{field}` in {note}"
    origin = f" (from [[{entry['source']}]])" if entry.get("source") else ""
    return (f"`{field}` in {note}" if field else note) + origin


def left_out_notices(records: list[dict]) -> list[str]:
    """One line per change and cause, for the changes the user has to know about."""
    lines = [
        f"- ⚠️ **Not changed:** {_subject(entry)} — {_REASONS.get(entry['cause'], _NO_WORDS)}"
        for entry in records if left_out.concerns_user(entry)
    ]
    return list(dict.fromkeys(lines))


def dropped_source_notices(records: list[dict]) -> list[str]:
    """One line per source of which no note was made, because Kado could not confirm it."""
    def reason(record: dict) -> str:
        if record.get("kind") != "not-found":
            return "Tomo could not reach it. It stays in the inbox; run `/inbox` again when Kado answers"
        if record.get("item_key") or "/" in (record.get("source_path") or ""):
            return "there is no note at its place in the inbox any more"
        # An older document names the note without its folder.
        return ("Tomo looked for it only at the top of the inbox, not in its subfolders, and there is no note of "
                "that name")
    lines = [f"- ⚠️ **Not filed:** [[{_stem(record['probed_path'])}]] — {reason(record)}" for record in records]
    return list(dict.fromkeys(lines))


def _withheld_notes(reports: list[dict], reason_of: Callable[[dict], str]) -> list[str]:
    """One line per note or new MOC that a guard left out, with its entries in MOCs."""
    links = [link for report in reports for link in report.get("withdrawn_moc_links") or []]
    lines = []
    for report in reports:
        for dropped in report.get("dropped") or []:
            title = dropped.get("title")
            is_moc = dropped.get("action") == "create_moc"
            line = f"- ⚠️ **{'Not created' if is_moc else 'Not filed'}:** [[{title}]] — {reason_of(report)}"
            if is_moc:
                line += ". Its entries and the links to it are left out too"
            mocs = list(dict.fromkeys(f"[[{link['target_moc']}]]" for link in links
                                      if link.get("source_note_title") == title))
            if mocs:
                line += f". Its entry in {', '.join(mocs)} is left out too"
            lines.append(line)
    return lines


def _missing_day(action: dict) -> str:
    day = f"[[{_stem(action.get('daily_note_path')) or action.get('date')}]]"
    what = {
        "update_tracker": f"`{action.get('field')}` in",
        "update_log_entry": "the log entry in",
        "update_log_link": f"the link to [[{action.get('target_stem')}]] in the log of",
    }[action["action"]]
    return f"- ⚠️ **Not changed:** {what} {day} — there is no daily note for this day"


_MOC_NOT_FOUND = {"absent": "there is no note of that name"}
_NOT_EXTENDED = {"absent": "there is no note of that name", "ambiguous": "several notes have that name"}
_MOC_UNCHECKED = "Tomo could not check whether that MOC is there"


def guard_notices(
    *, destination_clashes: list[dict], attachment_suppressions: list[dict], skipped_daily: list[dict],
    unresolvable_links: list[dict], withheld_extensions: list[dict],
) -> list[str]:
    """One line per approved change that a guard took out, from the reports the guards return."""
    lines = _withheld_notes(destination_clashes, lambda clash: (
        "there is already a note at its place" if clash.get("kind") == "vault_collision"
        else "another approved note claims the same place"))
    lines += _withheld_notes(attachment_suppressions, lambda _report: "a file it embeds could not be filed")
    lines += [_missing_day(action) for action in skipped_daily]
    lines += [
        f"- ⚠️ **Not changed:** the entry for [[{r.get('source_note_title')}]] in [[{r.get('target_moc')}]] — "
        f"{_MOC_NOT_FOUND.get(r.get('cause'), _MOC_UNCHECKED)}" for r in unresolvable_links
    ]
    lines += [
        f"- ⚠️ **Not extended:** [[{w.get('target_moc')}]] — {_NOT_EXTENDED.get(w.get('kind'), _MOC_UNCHECKED)}. "
        "Nothing was changed for its notes" for w in withheld_extensions
    ]
    return list(dict.fromkeys(lines))
