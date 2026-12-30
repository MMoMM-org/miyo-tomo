#!/usr/bin/env python3
# version: 0.1.0
"""hashi_stand_in.py — applies a delivered instruction set to notes in memory, as Hashi 0.36.0 does (052 T5.1).

Tomo cannot run Hashi in its suite, and "nothing the user wrote is lost" is only visible after a set was applied. This is
the consumer contract of spec 052 (SDD "Consumer contract (Hashi)", points 1 to 5) on a dict of texts: schema gate, kind
order, dependencies, one outcome per action, and the ledger that carries an expectation over the set's own changes.

Every compared text is read with rules of its own (``hashi_stand_in_text``), so that a fault in Tomo is not repeated here;
MOC entries come from ``lib/hashi_link``, which has to give Hashi's recorded results itself. ``test_052_hashi_stand_in.py``
proves it against the shared vectors and against whole sets recorded from Hashi's own executor. It knows no hooks, no
clean-up, no `scope` of a block and no decision about a refusal; an action it does not know fails the test. Not named `test_*`: pytest does not collect it.
"""
from __future__ import annotations

import copy
import json
import re
import sys
from pathlib import Path
from typing import NamedTuple

import jsonschema
import yaml

SCRIPTS = Path(__file__).resolve().parent.parent / "tomo" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from hashi_stand_in_text import (  # noqa: E402, F401
    FAILED, S, TIMED, TYPED, Outcome, body, callout, heading_body, between, headings, lf, marker_line, section_span, seen, tracker)
from lib import hashi_link  # noqa: E402
from lib.review_hashi_text import JS_WS  # noqa: E402

SCHEMA = jsonschema.Draft202012Validator(
    json.loads((SCRIPTS.parent / "schemas" / "hashi-instructions.schema.json").read_text(encoding="utf-8")))
ORDER = ("create_moc", "move_note", "move_asset", "link_to_moc", "insert_under_marker", "replace_section",
         "replace_between_markers", "edit_note_text", "edit_frontmatter", "remove_up_link", "resolve_dead_link",
         "add_relationship", "update_tracker", "update_log_entry", "update_log_link", "delete_source", "skip")
MOVES = ("create_moc", "move_note", "move_asset")
APPLIED, DONE, WITHHELD = "applied", "skipped-already", "skipped-dependency"


class SetRefused(Exception):
    """Hashi applies nothing of this set."""


class Run(NamedTuple):
    files: dict[str, str]          # the vault afterwards
    outcomes: dict[str, str]       # action id -> kind of outcome
    refused: dict[str, str]        # action id -> the expectation that did not hold
    log: list[str]                 # what Hashi writes into its run log and its report
    doc: dict                      # the set as Hashi saves it: applied flags and carried expectations


def _compare(content: str, action: dict) -> None:
    field, _text, value = seen(content, action)
    if action[field] != value:
        raise Outcome(FAILED, _refusal(action, field), field)


def _path(action: dict) -> str:
    return next(action[key] for key in ("target_moc_path", "target_path", "path", "daily_note_path", "source_path") if action.get(key))


def _refusal(action: dict, field: str) -> str:
    return f"{action['action']} refused: {field} in {_path(action)} changed since Tomo read it"


# ── What each kind does to the text of its note ──────────────────────────────


def _put(lines: list[str], at: int, new: list[str]) -> str:
    end = [""] if lines[-1] == "" else []
    kept = lines[:-1] if end else lines
    return "\n".join([*kept[:at], *new, *kept[at:], *end])


def _present(lines: list[str], new: list[str], start: int, end: int) -> bool:
    return any(lines[i:i + len(new)] == new for i in range(start, min(end, len(lines)) - len(new) + 1))


def _link(text: str, action: dict) -> str:
    made = hashi_link.apply(text, action)
    if made.kind != APPLIED:
        raise Outcome(made.kind, "anchor not found")
    return made.text


def _insert(text: str, action: dict) -> str:
    lines, new, anchor, placement = text.split("\n"), action["content"].split("\n"), action["anchor"], action["placement"]
    value, found = anchor["value"], headings(lines)
    if anchor["type"] == "heading":
        start, end = heading_body(lines, action)
        at = {"inside": end, "before": start - 1, "after": start}[placement]
    elif anchor["type"] == "callout" and TYPED.fullmatch(value) and (span := callout(lines, *TYPED.fullmatch(value).groups())):
        at = span[0] if placement == "before" else span[1]
        new = [f"> {line}" for line in new] if placement == "inside" else new
    else:
        wanted = [line.rstrip() for line in value.split("\n")]
        at = next((i for i in range(len(lines)) if (value in lines[i] if anchor["type"] == "line" else
                                                    [line.rstrip() for line in lines[i:i + len(wanted)]] == wanted)), None)
        if at is None or placement == "inside" or anchor["type"] == "callout":
            raise Outcome(FAILED, "anchor not found")
        at += 0 if placement == "before" else len(wanted)
    around = ((start, at) if anchor["type"] == "heading" and placement == "inside" else
              (max([line + 1 for line, *_ in found if line < at], default=0), min([line for line, *_ in found if line >= at], default=len(lines))))
    if _present(lines, new, *around):
        raise Outcome(DONE)
    if (absent := action.get("expected_absent_marker")) and marker_line(lines, absent):
        raise Outcome(FAILED, _refusal(action, "expected_absent_marker"), "expected_absent_marker")
    return _put(lines, at, new)


def _replace(text: str, action: dict) -> str:
    lines, section = text.split("\n"), action["action"] == "replace_section"
    start, end = (heading_body if section else between)(lines, action)
    new = action["content"].split("\n") if section or action["content"] else []
    if lines[start:end] == new:
        raise Outcome(DONE)
    _compare(text, action)
    return "\n".join([*lines[:start], *new, *lines[end:]])


def _relationship(text: str, action: dict) -> str:
    lines = text.split("\n")
    if (there := marker_line(lines, action["marker"])) is None:
        raise Outcome(FAILED, "Marker not found")
    if there[2] == action["line"].rstrip(JS_WS):
        raise Outcome(DONE)
    _compare(text, action)
    lines[there[0]] = there[1] + action["line"]
    return "\n".join(lines)


def _up_link(text: str, action: dict) -> str:
    lines = text.split("\n")
    at = marker_line(lines, "up::")
    link = rf"\[\[{S}*{re.escape(action['link'])}{S}*(?:\|[^\]]*)?\]\]"
    head, value = (lines[at[0]].split("up::", 1)) if at else ("", "")
    if not (found := re.search(rf"{S}*,{S}*{link}|{link}{S}*,{S}*|{link}", value)):
        raise Outcome(DONE)
    rest = value[:found.start()] + value[found.end():]
    lines[at[0]] = f"{head}up::{rest.rstrip(JS_WS) or ' '}"
    return "\n".join(lines)


def _dead_link(text: str, action: dict) -> str:
    split = re.match(r"---\n[^\0]*?\n---[^\n]*\n", text)
    head, rest = (split.group(0), text[split.end():]) if split else ("", text)
    new = re.sub(r"^!?\[\[([^\]|]+)(?:\|[^\]]*)?\]\]$", r"\1", action["replace"])
    made = re.sub(rf"!?\[\[{re.escape(action['target'])}(\|([^\]]*))?\]\]", lambda m: (
        (m.group(2) if m.group(1) else action["target"]) if not new else f"[[{new}{m.group(1) or ''}]]"), rest)
    if made == rest:
        raise Outcome(FAILED if action["target"] in head else DONE, "found in the properties only")
    return head + made


def properties(text: str) -> tuple[dict, str]:
    found = re.match(r"---\n((?:.*\n)*?)---(?:\n|\Z)", text)
    return ((yaml.safe_load(found.group(1)) or {}), text[found.end():]) if found else ({}, text)


def with_properties(values: dict, rest: str) -> str:
    return f"---\n{yaml.safe_dump(values, sort_keys=False, allow_unicode=True) if values else ''}---\n{rest}"


def _property(text: str, action: dict) -> str:
    (values, rest), name = properties(text), action["property"]
    absent = action.get("expected_absent") is True
    if (name in values) if absent else name not in values or values[name] != action.get("expected"):
        field = "expected_absent" if absent else "expected"
        raise Outcome(FAILED, _refusal(action, field), field)
    if action["operation"] == "remove":
        del values[name]
    elif name in values and values[name] == action["value"]:
        raise Outcome(DONE)
    else:
        values[name] = action["value"]
    return with_properties(values, rest)


def _js_text(value) -> str:
    return str(value).lower() if isinstance(value, bool) else str(value)


def _tracker(text: str, action: dict) -> str:
    lines, field = text.split("\n"), action["field"]
    if action["syntax"] == "checkbox":
        ticked, open_ = ([i for i, line in enumerate(lines) if line == f"- [{mark}] {field}"] for mark in "x ")
        if not ticked and not open_:
            raise Outcome(FAILED, "Tracker field not found")
        wanted = bool(action["value"])
        if bool(ticked) == wanted:
            raise Outcome(DONE)
        for i in open_[:1] if wanted else ticked:
            lines[i] = f"- [{'x' if wanted else ' '}] {field}"
        return "\n".join(lines)
    if (there := tracker(lines, action)) is None:
        raise Outcome(FAILED, "Tracker field not found")
    at, before, value, behind = there
    if value == _js_text(action["value"]):
        raise Outcome(DONE)
    _compare(text, action)
    lines[at] = f"{before} {_js_text(action['value'])}{behind}"
    return "\n".join(lines)


def _log(text: str, action: dict) -> str:
    lines, time = text.split("\n"), action.get("time") if action["position"] == "at_time" else None
    new = f"- {time + ': ' if time else ''}" + (action["content"] if action["action"] == "update_log_entry" else f"[[{action['target_stem']}]]")
    if (span := section_span(lines, action["section"])) is None:
        raise Outcome(FAILED, "Section not found")
    if new in lines[span[0]:span[1]]:
        raise Outcome(DONE)
    # One blank line at the end of the section goes, but not when it is all there is and the entry has a time.
    part = "\n".join(lines[span[0]:span[1]])
    inside = part.removesuffix("\n").split("\n") if part or time else []
    timed = [(i, found.group(1)) for i, line in enumerate(inside) if (found := TIMED.match(line))]
    earlier = [i for i, at in timed if at <= (time or "")]
    at = 0 if action["position"] == "before_first_line" else len(inside) if not time or not timed else earlier[-1] + 1 if earlier else 0
    made = "\n".join([*lines[:span[0]], *inside[:at], new, *inside[at:], *lines[span[1]:]])
    return made if made.endswith("\n") else f"{made}\n"


EDITS = {"link_to_moc": _link, "insert_under_marker": _insert, "replace_section": _replace, "replace_between_markers": _replace,
         "edit_frontmatter": _property, "remove_up_link": _up_link, "resolve_dead_link": _dead_link, "add_relationship": _relationship,
         "update_tracker": _tracker, "update_log_entry": _log, "update_log_link": _log}


# ── The run ──────────────────────────────────────────────────────────────────


def _move(files: dict, action: dict, relink: bool) -> None:
    source, place = action["source"], action["destination"]
    if place in files or source not in files:
        raise Outcome(DONE if source not in files and place in files else FAILED, "the place is taken, or the source is missing")
    text = files.pop(source)
    if action["action"] != "move_asset":
        values, rest = properties(text)
        if values.pop("tomo", None) is not None:
            text = with_properties(values, rest)
    files[place] = text
    if relink:                                                          # "Automatically update internal links"
        (old, new), stem = (path.rsplit("/", 1)[-1] for path in (source, place)), lambda name: name.removesuffix(".md")
        for path, note in files.items():
            files[path] = re.sub(rf"\[\[(?:{re.escape(source)}|{re.escape(stem(old))})(?=[\]|#])", lambda _: f"[[{stem(new)}", note)


def _do(files: dict, action: dict, relink: bool) -> None:
    kind = action["action"]
    if kind in MOVES:
        return _move(files, action, relink)
    if kind == "skip":
        raise Outcome(DONE)
    path = _path(action)
    if path not in files:
        raise Outcome(DONE if kind == "delete_source" else FAILED, "note missing")
    if kind == "delete_source":
        if seen(files[path], action):
            _compare(files[path], action)
        del files[path]
        return None
    view = files[path] if kind == "link_to_moc" else lf(files[path])         # hashi_link does that itself
    made = EDITS[kind](view, action)
    files[path] = made if view == files[path] else re.sub(r"\r?\n", "\r\n", made)
    return None


def _targets_gone(text: str) -> str:
    return re.sub(r"\]\(.*?\)", "](§)", re.sub(r"\[\[.*?\]\]", "[[§]]", text))


def _held(files: dict, pending: list[dict]) -> dict[str, str]:
    """Per action whose expectation holds now: the text it is about."""
    held = {}
    for action in pending:
        found = seen(lf(files[_path(action)]), action) if action["action"] in GUARDED and _path(action) in files else None
        if found and action.get(found[0]) == found[2]:
            held[action["id"]] = found[1]
    return held


GUARDED = ("add_relationship", "update_tracker", "replace_between_markers", "replace_section", "delete_source")


def check(doc: dict) -> None:
    """Hashi's schema gate, and no `depends_on` on an action that runs later."""
    if errors := [e.message for e in SCHEMA.iter_errors(doc)]:
        raise SetRefused(errors)
    ranks = {a["id"]: rank for rank, a in enumerate(_in_order(doc["actions"]))}
    if any(ranks.get(needed, -1) > ranks[a["id"]] for a in doc["actions"] for needed in a.get("depends_on") or []):
        raise SetRefused("depends_on names an action that runs later")


def _in_order(actions: list[dict]) -> list[dict]:
    return sorted(actions, key=lambda a: (ORDER.index(a["action"]), int(a["id"].lstrip("I"))))


def apply(files: dict[str, str], doc: dict, *, relink: bool = False) -> Run:
    """One run of the whole set. ``relink``: Obsidian rewrites the links to a renamed file."""
    check(doc)
    files, doc = dict(files), copy.deepcopy(doc)
    ids = {a["id"] for a in doc["actions"]}
    created = {a["destination"]: a["id"] for a in doc["actions"] if a["action"] == "create_moc"}
    pending = [a for a in _in_order(doc["actions"]) if not a.get("applied") and not a.get("dropped")]
    outcomes, refused, log = {}, {}, []
    absent = {n for a in doc["actions"] for n in a.get("depends_on") or [] if n not in ids} | {a["id"] for a in doc["actions"] if a.get("dropped")}
    while pending:
        action = pending.pop(0)
        needs = [*(action.get("depends_on") or []),
                 *([created[_path(action)]] if action["action"] in ("link_to_moc", "add_relationship") and _path(action) in created else [])]
        before = _held(files, pending)
        try:
            if blocked := next((n for n in needs if n in absent), None):
                raise Outcome(WITHHELD, f"needs {blocked}")
            _do(files, action, relink)
            kind, reason, field = APPLIED, "", None
        except Outcome as outcome:
            kind, reason, field = outcome.kind, outcome.reason, outcome.field
        outcomes[action["id"]] = kind
        log.append(f"{action['id']} {action['action']} {kind} {reason}".rstrip())
        if field:
            refused[action["id"]] = field
        if kind in (APPLIED, DONE):
            action["applied"] = True
        else:
            absent.add(action["id"])
        if kind != APPLIED:
            continue
        for later in (a for a in pending if a["id"] in before and _path(a) in files):
            found = seen(lf(files[_path(later)]), later)
            own = action["action"] not in MOVES or (found and _targets_gone(found[1]) == _targets_gone(before[later["id"]]))
            if found and own:
                later[found[0]] = found[2]
    return Run(files, outcomes, refused, log, doc)
