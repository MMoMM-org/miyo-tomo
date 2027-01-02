# connect_set.py — the instruction set, its readable file and the approval list of one /connect run.
# version: 0.4.2
"""Turn a ``Proposal`` of lib/connect_items into what is delivered and what is shown (spec 053 T3.1).

    texts = payloads(meta, proposal.actions)         # on ready: {step: text} of both inbox files, for write_payloads
    instruction_set = build_set(meta, proposal.actions)     # the same set as an object
    text = render_view(meta.target, proposal.doc, note_text)    # view.md, whenever ``doc`` is shown
    texts = possible_views(meta.target, doc)         # what render_view can answer for this list, whatever the note holds

``meta`` is the ConnectMeta of the run. ``note_text`` is the whole note as just read; it is only asked for comments in
the frontmatter. Nothing is decided here: the set holds the given actions in the given order and adds the ids I01,
I02, ... An action that has an id already raises ValueError. The set is not checked: lib/staged_delivery does that
before an upload, ``check_set`` there before anything is stored.

In the view every text from a note or a model is one code span on one line, without control characters.
No Kado, no clock, no file I/O.

Design notes: docs/tomo/scripts/lib/connect_set.md
"""
from __future__ import annotations

import json
from typing import Any, Dict, Mapping, Sequence, Tuple

from lib import amend_set
from lib.connect_build import (
    BLOCKED, DONE, DROP, ENTRY, KEEP, LINKS_UNKNOWN, OPEN, PARENT, RELATED, REPLACE, TAG, changes_property,
    effective,
)
from lib.connect_meta import STEPS, ConnectMeta
from lib.connect_place import CALLOUT, HEADING, LINE, PROPERTY
from lib.note_paths import has_unsafe_char
from lib.property_edit import has_comment
from lib.render_helpers import code_span

VIEW_LINE = "This file is a view: change the list in Tomo before delivery, not here."
COMMENT_NOTICE = ("**Note:** the frontmatter of this note holds comments. Obsidian drops them when Hashi changes a "
                  "property there.")
_WITH_COMMENT = "---\n# x\n---\n"                   # any note with a comment in the frontmatter
NO_CHANGE_NOTICE = "**Nothing in this list changes anything.**"

# Causes of items and notes of a list, lib/connect_build. Each is said after the thing it is about.
WORDS = {
    "already-listed": "the MOC lists the note already",
    "already-there": "it is there already",
    "parent-fits": "the current parent fits, so no other one is proposed",
    "parent-there": "it is a parent of the note already",
    "no-moc": "no MOC was chosen, so there is no new parent",
    "related-there": "it is a related note already",
    "related-is-note": "it is the note itself",
    "related-is-parent": "it is a parent of the note",
    "related-is-chosen-moc": "it is the MOC chosen as parent",
    "related-one-only": "the configuration allows one related note only",
    "related-from-other-moc": "it came from the section of another MOC",
    "related-not-found": "no note has this path any more",
    "tag-there": "the note has this tag already",
    LINKS_UNKNOWN: "Kado does not know the links of this note, so Tomo cannot tell which notes its parents are, nor "
                   "propose an entry in the MOC of one",
    # The place in the note
    "two-places": "it stands in a line and in a property, and Tomo cannot tell which one counts",
    "two-lines": "it stands in two lines, and Hashi would change the first one only",
    "marker-unusual": "its line is written in a way Hashi does not find",
    "no-place": "there is no place where it can go",
    "needs-heading": "it needs a heading to go under",
    "property-not-only-links": "its property holds something else than links",
    "same-name": "another note of the same name is there, or it is not certain which note is meant",
    "name-not-linkable": "the name of the note cannot be written as a link",
    "link-not-there": "the link to take out is not there any more",
    "note-unreadable": "the note could not be read",
    "relationship-not-configured": "this relationship is not configured, or not in a way that can be used",
    "line-without-link": "its line holds text and no link",
    "line-unclear": "its line cannot be read for certain",
    "line-outside-body": "its line stands in code, in a comment or in the frontmatter",
    "no-certain-place": "there is no certain place for its line",
    "property-exists": "a property of this name is there already",
    "single-link-only": "the configuration allows one link only",
    "no-change": "it would change nothing",
    # Properties and tags
    "frontmatter-unreadable": "the frontmatter cannot be read",
    "not-indexed": "the frontmatter is not saved or not indexed by Obsidian yet; try again in a moment",
    "two-keys": "the property stands there twice",
    "other-value": "the property holds something else than text",
    "single-value-only": "the configuration allows one value only",
    "no-value": "there is no value to write",
    "old-tag-property": "the note uses the property tag, which Obsidian no longer reads",
    "two-tag-properties": "the note has the properties tag and tags",
    "several-tags-in-one": "the property holds several tags in one text",
    # The MOC
    "moc-unknown": "the MOC is not known any more",
    "moc-is-note": "the MOC is the note itself",
    "moc-below-note": "the MOC lies below the note",
    "moc-excluded": "the MOC is kept out by its tag",
    "moc-unreadable": "the MOC cannot be read; it may be gone, or the Kado key may lack access",
    "listing-unknown": "Kado does not know the links of the MOC, so it may list the note already",
    "place-not-named": "no section was chosen",
    "heading-unknown": "the heading is not in the MOC any more",
}
_ROLES = {PARENT: "parents", "peer": "related notes"}
_TITLES = {PARENT: "Parent", ENTRY: "Entry in", RELATED: "Related", TAG: "Tag"}
_NEIGHBOUR_LENGTH = 80
# Causes that lie in the new value. With any other one an empty ``old`` can mean that the place could not be read.
_PLACE_WAS_READ = ("needs-heading", "same-name", "name-not-linkable", "related-not-found", "single-link-only",
                   "single-value-only")


# ── The files for the inbox ──────────────────────────────────────────────────


def build_set(meta: ConnectMeta, actions: Sequence[Mapping[str, Any]]) -> dict:
    """The instruction set with these actions, numbered in their order."""
    if any(action.get("id") for action in actions):
        raise ValueError("an action has an id already")
    return amend_set.set_document(meta, [{**action, "id": f"I{number:02d}"} for number, action in enumerate(actions, 1)])


def payloads(meta: ConnectMeta, actions: Sequence[Mapping[str, Any]]) -> Dict[str, str]:
    """The text of both inbox files by delivery step."""
    instruction_set = build_set(meta, actions)
    return dict(zip(STEPS, (json.dumps(instruction_set, indent=2, ensure_ascii=False) + "\n",
                            amend_set.render_readable(meta, instruction_set["actions"], view_line=VIEW_LINE))))


# ── Texts of others ──────────────────────────────────────────────────────────


def _visible(char: str) -> str:
    if char == "\t":
        return " "
    return "\ufffd" if has_unsafe_char(char) or "\ud800" <= char <= "\udfff" else char


def _span(text: str) -> str:
    """A text from a note or a model as code, one span per line of it."""
    lines = [line.removesuffix("\r") for line in text.split("\n")]
    return " and ".join(code_span("".join(map(_visible, line))) for line in lines)


def _neighbour(line: str) -> str:
    return _span(line if len(line) <= _NEIGHBOUR_LENGTH else line[:_NEIGHBOUR_LENGTH] + "…")


def _words(cause: str) -> str:
    return WORDS.get(cause) or _span(cause)


# ── The list ─────────────────────────────────────────────────────────────────


def _choice(choice: str, item: Mapping[str, Any]) -> str:
    """One choice as the user can name it; for a replacement with the link that goes."""
    if not choice.startswith(REPLACE):
        return choice
    link = next((parent["link"] for parent in item["parents"] if f"{REPLACE}{parent['n']}" == choice), None)
    return choice if link is None else f"{choice} (takes out {_span(f'[[{link}]]')})"


def _status(item: Mapping[str, Any]) -> str:
    """What happens with the item as it stands."""
    if item["state"] == DONE:
        return "already there, nothing changes"
    if item["choice"] is None:                                   # was done before its MOC was lost
        return "not possible, nothing changes"
    choice = "dropped" if item["choice"] == DROP else _choice(item["choice"], item)
    if item["state"] == BLOCKED:
        return f"{choice} · not possible, nothing changes"
    return choice if effective(item) else f"{choice}, nothing changes"


def _now(item: Mapping[str, Any]) -> str:
    if item["kind"] == ENTRY:
        return {DONE: "listed already", OPEN: "not listed"}.get(item["state"], "")
    if item["old"]:
        return _span(item["old"])
    return "nothing" if _is_known_empty(item) else "not known"


def _is_known_empty(item: Mapping[str, Any]) -> bool:
    """Whether an empty ``old`` means that nothing is there."""
    if item["state"] != BLOCKED or item["cause"] == "no-place":
        return True
    return item["cause"] in _PLACE_WAS_READ and item["basis"]["place"] != BLOCKED


def _odd_parents(item: Mapping[str, Any], links_unknown: bool) -> str:
    """The current parents that are no MOC, that no note was found for, or that nobody knows."""
    lost = " is unknown: Kado gave no answer" if links_unknown else " leads to no note Tomo can find"
    return ", ".join(
        _span(f"[[{parent['link']}]]") + (" is no MOC Tomo knows" if parent["path"] else lost)
        for parent in item.get("parents", ()) if not parent["is_moc"])


def _new(item: Mapping[str, Any]) -> str:
    if item["new"] == item["old"]:
        return "unchanged"
    added = item["kind"] in (RELATED, TAG) and item["old"] and effective(item)
    return _span(item["new"]) + (" (added, the rest stays)" if added else "")


def _entry_place(item: Mapping[str, Any]) -> str:
    section = _span(item["section"]) if item["section"] else ""
    return ", ".join([
        "under no heading" if not section else f"new section {section}" if item["is_new"] else f"under {section}",
        f"after {_neighbour(item['above'])}" if item["above"] else "at the start of the MOC",
        f"before {_neighbour(item['below'])}" if item["below"] else "at the end of the MOC"])


def _where(item: Mapping[str, Any]) -> str:
    """Where something new goes; empty when the old value shows it, or nothing can go anywhere."""
    if item["state"] != OPEN:
        return ""
    if item["kind"] == ENTRY:
        return _entry_place(item)
    if item["old"]:
        return ""
    return {PROPERTY: "in the frontmatter", LINE: "on the line that is there and empty",
            CALLOUT: "a new line in the callout for links",
            HEADING: f"a new line directly below {_span(item.get('heading') or '')}"}.get(item["basis"]["place"], "")


def _why(item: Mapping[str, Any]) -> str:
    """Why the new value was proposed. A wish of the user is none for an item that is kept or dropped."""
    if item.get("by_user"):
        return "" if item["choice"] in (KEEP, DROP) else "you asked for it"
    about = f" (for {_span(item['moc_name'])})" if item["choice"] == KEEP else ""
    return _span(item["reason"]) + about if item["reason"] else ""


def _runners_up(rows: Sequence[Mapping[str, str]]) -> str:
    return ", ".join(_span(row["name"]) + (f" ({_span(row['reason'])})" if row["reason"] else "") for row in rows)


def _title(item: Mapping[str, Any]) -> str:
    """Kind, MOC and what happens. With ``keep`` the MOC is the one that is not taken, so it stands behind."""
    kind, moc = _TITLES[item["kind"]], _span(item["moc_name"]) if item["moc_name"] else ""
    if item["choice"] == KEEP:
        stay = "the current parents stay" if len(item["parents"]) > 1 else "the current parent stays"
        return f"{kind} · {_status(item)}: {stay}, {moc} is not taken as parent"
    return f"{kind}{f' {moc}' if moc else ''} · {_status(item)}"


def _item(item: Mapping[str, Any], runners_up: Sequence[Mapping[str, str]], links_unknown: bool) -> str:
    others = [_choice(choice, item) for choice in item["choices"] if choice != item["choice"]]
    lines = {
        "now": _now(item),
        "new" if effective(item) or item["choice"] == KEEP else "proposed": _new(item) if item["choice"] is not None else "",
        "where": _where(item),
        "because": _words(item["cause"]) if item["state"] == BLOCKED else "",
        "why": _why(item),
        "current parents": _odd_parents(item, links_unknown),
        "other choices": ", ".join(others),
        "also fitting": _runners_up(runners_up) if item["kind"] == PARENT else ""}
    return "\n".join([f"**{item['number']}.** {_title(item)}",
                      *(f"- {label}: {text}" for label, text in lines.items() if text)])


def _note(row: Mapping[str, Any]) -> str:
    """One thing that has no item, and why."""
    if "links" in row:
        links = ", ".join(_span(f"[[{link}]]") for link in row["links"])
        return f"- {_ROLES.get(row['item'], 'links')}: {_words(row['note'])}" + (f": {links}" if links else "")
    return f"- {_span(row['item'])}: {_words(row['note'])}" if row["item"] else f"- {_words(row['note'])}"


def _head(target: str, items: Sequence[Mapping[str, Any]]) -> str:
    """The note, and the MOC that gets the entry, else the one of the parent."""
    mocs = {item["kind"]: item["moc"] for item in items if item["moc"]}
    moc = mocs.get(ENTRY) or mocs.get(PARENT)
    return f"Note: {_span(target)}" + (f" · MOC: {_span(moc)}" if moc else "")


def render_view(target: str, doc: Mapping[str, Any], note_text: str) -> str:
    """The list for the approval: every item, what has no item, and what the user has to know."""
    items, runners_up = doc["items"], doc["runners_up"]
    links_unknown = any(row["note"] == LINKS_UNKNOWN for row in doc["notes"])
    parts = [_head(target, items), *(_item(item, runners_up, links_unknown) for item in items)]
    rest = [_note(row) for row in doc["notes"]]
    if runners_up and not any(item["kind"] == PARENT for item in items):
        rest.append(f"- also fitting: {_runners_up(runners_up)}")
    if rest:
        parts.append("\n".join(["**Without a number**", *rest]))
    if not any(map(effective, items)):
        parts.append(NO_CHANGE_NOTICE)
    if any(map(changes_property, items)) and has_comment(note_text):
        parts.append(COMMENT_NOTICE)
    return "\n\n".join(parts) + "\n"


def possible_views(target: str, doc: Mapping[str, Any]) -> Tuple[str, ...]:
    """Every text ``render_view`` can answer for this list: without and with the notice on comments."""
    return tuple(render_view(target, doc, note_text) for note_text in ("", _WITH_COMMENT))
