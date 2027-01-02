# connect_picks.py — reads picks.json, which the model writes, and says what has to be corrected in it.
# version: 0.3.0
"""The picks of one /connect run, checked (spec 053 T2.4, ADR-2).

    name = moc_name(raw)                             # the MOC to look at; None when the picks name none
    paths = user_paths(raw)                          # notes the user named as related; look them up, see Offer.notes
    paths = tomo_paths(raw)                          # those Tomo picked; look them up again, see Offer.gone
    picks, findings = check(raw, offer)              # raw: whatever picks.json holds

``Offer`` is what the picks may name, all of it from this run:

    known       connect_moc.Known
    mocs        every Moc that was looked at: the one of the picks and the current parents that are MOCs
    problems    {name or path as it was asked for: problem} for those ``connect_moc.look`` refused
    prefixes    inventory["tag_prefixes"]
    candidates  connect_related.Candidate, all that candidates.md shows
    candidates_moc  the path of the MOC whose section they come from, None when only tags counted
    notes       the paths of ``user_paths`` that are notes in the vault, as Kado spells them
    gone        the paths of ``tomo_paths`` Kado no longer shows. They were read for candidates.md, but may have been
                deleted since: fill this in before ``deliver`` at least. What is not in here counts as there
    from_moc    ``from_moc`` of the last items.json: {key: MOC path} for picks from a section

A finding is ``{check, item, detail}``: what is wrong, where (a place in the file such as ``related[1]``, counted from 0,
or the name of a MOC), and what to correct, a fixed text. The checks, a closed list:

    picks-missing, picks-not-json, picks-too-large                                      the file, connect_now.read_picks
    wrong-type, missing-key, unknown-key, duplicate, reason-missing                     the form
    moc-unknown, moc-is-note, moc-below-note, moc-excluded, moc-unreadable              as connect_moc.look
    parent-fits-with-moc, no-parent-to-fit, runners-up-too-many, replaces-unknown, replaces-missing
    section-place, section-missing, heading-unknown, place-heading-unknown
    related-too-many, related-not-candidate, related-not-found
    tag-invalid, tag-not-proposable, tag-unknown                                        as connect_tags.check
    choice-malformed, number-unknown, number-twice, choice-unknown                      connect_items.choose

Those that need the note are made by ``connect_build``. ``MAY_CHANGE`` are the ones of ``check`` that can come up without a
change of the file. Whatever ``raw`` is, ``check`` does not raise, and ``Picks`` holds the rows that could be read.
No Kado, no clock, no file I/O.

Design notes: docs/tomo/scripts/lib/connect_picks.md
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Collection, Dict, List, Mapping, Optional, Sequence, Tuple

from lib import connect_tags
from lib.connect_moc import (
    MOC_BELOW_NOTE, MOC_EXCLUDED, MOC_IS_NOTE, MOC_UNKNOWN, MOC_UNREADABLE, Known, Moc, _is_below, _place_of, _stem,
)
from lib.connect_related import SECTION, Candidate
from lib.note_paths import has_unsafe_char, vault_note
from lib.vault_paths import nfc_lower, path_named

TOMO, USER = "tomo", "user"
MAX_RELATED = 3
MAX_RUNNERS_UP = 2

RELATED_NOT_FOUND = "related-not-found"
MAY_CHANGE = frozenset({MOC_UNKNOWN, MOC_IS_NOTE, MOC_BELOW_NOTE, MOC_EXCLUDED, MOC_UNREADABLE, RELATED_NOT_FOUND})

DETAILS = {
    "picks-missing": "write picks.json into the folder of this run",
    "picks-not-json": "the file is not valid JSON in UTF-8; write it again as one JSON object, without comments",
    "picks-too-large": "the file is far too large; write only the keys of the picks, with short reasons",
    "missing-key": "add this key",
    "duplicate": "name it once",
    "reason-missing": "give a short reason",
    MOC_UNKNOWN: "name a MOC of the list, spelled as there, or look at it by its path first",
    MOC_IS_NOTE: "the MOC is the note itself; choose another one",
    MOC_BELOW_NOTE: "the MOC lies below the note; choose another one",
    MOC_EXCLUDED: "the user keeps this MOC out; choose another one",
    MOC_UNREADABLE: "Kado does not show this MOC; choose another one",
    "parent-fits-with-moc": "either current_parent_fits is true and moc is null, or moc names another MOC and it is false",
    "no-parent-to-fit": "the note has no parent; set current_parent_fits to false",
    "runners-up-too-many": f"name at most {MAX_RUNNERS_UP}",
    "replaces-unknown": "give the number of a current parent, as new lists them, or null",
    "replaces-missing": "only one parent is allowed and the note has several: give the number of the one to replace",
    "section-place": "give exactly one of heading, new_section and auto: true",
    "section-missing": "the entry can go into this MOC; add a row for it to sections",
    "heading-unknown": "the MOC has no such heading; take one that look lists, or use new_section",
    "place-heading-unknown": "the note has no such heading, or has it twice; ask the user again, or use none",
    "related-too-many": f"Tomo proposes at most {MAX_RELATED}; take the others out",
    "related-not-candidate": "take a path from candidates.md, or leave it out",
    RELATED_NOT_FOUND: "no note has this path; by tomo: leave it out; by user: ask which note is meant",
    connect_tags.CAUSE_INVALID: "Obsidian does not read this as one tag; correct it or leave it out",
    connect_tags.CAUSE_NOT_PROPOSABLE: "Tomo may not propose this prefix; leave the tag out",
    connect_tags.CAUSE_UNKNOWN: "the fixed list does not hold this value; by tomo: leave it out; by user: ask once, then "
                                "set confirmed to true",
    "choice-malformed": "write <number>=<choice>",
    "number-unknown": "no item has this number",
    "number-twice": "give one choice per number",
    "choice-unknown": "this item does not offer that choice",
}


@dataclass(frozen=True)
class Offer:
    """What the picks may name; see the module docstring."""
    known: Known
    mocs: Sequence[Moc] = ()
    problems: Mapping[str, str] = field(default_factory=dict)
    prefixes: Sequence[dict] = ()
    candidates: Sequence[Candidate] = ()
    candidates_moc: Optional[str] = None
    notes: Collection[str] = ()
    gone: Collection[str] = ()
    from_moc: Mapping[str, str] = field(default_factory=dict)

    def problem_of(self, *names: str) -> Optional[str]:
        """What ``look`` answered for a MOC asked for by one of these names or paths."""
        wanted = {nfc_lower(name) for name in names}
        return next((problem for asked, problem in self.problems.items() if nfc_lower(asked) in wanted), None)


@dataclass(frozen=True)
class Related:
    """One related note. ``offered`` is False for one that an earlier candidates.md had. ``found``: it is in the vault,
    as far as ``Offer.notes`` and ``Offer.gone`` tell."""
    at: str
    path: str
    reason: str
    by_user: bool
    from_moc: Optional[str] = None
    offered: bool = True
    found: bool = True


@dataclass(frozen=True)
class Tag:
    """One tag as it is written, without ``#``."""
    tag: str
    reason: str
    by_user: bool


@dataclass(frozen=True)
class Picks:
    """The picks that could be read. ``sections`` are rows by ``nfc_lower`` of the MOC's path, each with its ``at``."""
    moc: Optional[Moc] = None
    moc_problem: Optional[str] = None
    reason: str = ""
    by_user: bool = False
    runners_up: Tuple[dict, ...] = ()
    parent_fits: bool = False
    replaces: Optional[int] = None
    sections: Mapping[str, dict] = field(default_factory=dict)
    related: Tuple[Related, ...] = ()
    tags: Tuple[Tag, ...] = ()
    place_heading: Mapping[str, str] = field(default_factory=dict)


def finding(check: str, item: str, detail: str = "") -> dict:
    """One finding with the fixed text of its check."""
    return {"check": check, "item": item, "detail": detail or DETAILS[check]}


def related_key(path: str) -> str:
    """The key of the item for this note."""
    return f"related:{nfc_lower(path)}"


# ── The form ─────────────────────────────────────────────────────────────────


def _is_text(value: Any) -> bool:
    """A text that says something and can be written to a file."""
    if not isinstance(value, str) or not value.strip():
        return False
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def _one_line(text: str) -> str:
    """``text`` without control and other invisible characters; the user reads it in a terminal."""
    return " ".join("".join(char for char in text if char.isspace() or not has_unsafe_char(char)).split())


_KINDS: Dict[str, Tuple[Callable[[Any], bool], str]] = {
    "text": (_is_text, "must be a text that is not empty"),
    "flag": (lambda value: isinstance(value, bool), "must be true or false"),
    "number": (lambda value: isinstance(value, int) and not isinstance(value, bool), "must be a whole number or null"),
    "who": (lambda value: value in (TOMO, USER), "must be tomo or user"),
    "list": (lambda value: isinstance(value, list), "must be a list"),
    "object": (lambda value: isinstance(value, dict), "must be an object"),
}

# Per object of the file: {key: (kind, required)}.
_ROOT = {"moc": ("object", False), "moc_by": ("who", False), "runners_up": ("list", False),
         "current_parent_fits": ("flag", False), "replaces": ("number", False), "sections": ("list", False),
         "related": ("list", False), "tags": ("list", False), "place_heading": ("object", False)}
_MOC = {"name": ("text", True), "reason": ("text", False)}
_SECTION = {"moc": ("text", True), "heading": ("text", False), "new_section": ("text", False), "auto": ("flag", False)}
_RELATED = {"path": ("text", True), "reason": ("text", False), "by": ("who", True)}
_TAG = {"tag": ("text", True), "reason": ("text", False), "by": ("who", True), "confirmed": ("flag", False)}
_PLACE = {"parent": ("text", False), "peer": ("text", False)}


class _Form:
    """Reads objects by their description and collects the findings."""

    def __init__(self) -> None:
        self.findings: List[dict] = []

    def add(self, check: str, item: str, detail: str = "") -> None:
        self.findings.append(finding(check, item, detail))

    def names(self, item: str) -> bool:
        """Whether this place has a finding already."""
        return any(found["item"] == item for found in self.findings)

    def object(self, value: Any, at: str, keys: Mapping[str, Tuple[str, bool]]) -> Optional[dict]:
        """The usable keys of ``value``; None when it is no object or a required key cannot be used.
        An optional key that is null counts as left out."""
        if not isinstance(value, dict):
            self.add("wrong-type", at, _KINDS["object"][1])
            return None
        if any(key not in keys for key in value):
            self.add("unknown-key", at, f"use only these keys: {', '.join(keys)}")
        out, usable = {}, True
        for key, (kind, required) in keys.items():
            where = key if at == "picks" else f"{at}.{key}"
            fits, detail = _KINDS[kind]
            if key not in value and required:
                self.add("missing-key", where)
            elif value.get(key) is None and not required:
                continue
            elif fits(value[key]):
                out[key] = value[key]
                continue
            else:
                self.add("wrong-type", where, detail)
            usable = usable and not required
        return out if usable else None

    def rows(self, root: dict, name: str, keys: Mapping[str, Tuple[str, bool]]) -> List[Tuple[str, dict]]:
        """``(place in the file, row)`` for every usable row of a list."""
        read = [(f"{name}[{i}]", self.object(row, f"{name}[{i}]", keys)) for i, row in enumerate(root.get(name, ()))]
        return [(at, row) for at, row in read if row is not None]

    def reason(self, row: dict, at: str, by_user: bool) -> str:
        """The reason in one line; Tomo has to give one."""
        reason = _one_line(row.get("reason", ""))
        if not reason and not by_user and not self.names(f"{at}.reason"):
            self.add("reason-missing", at)
        return reason


# ── What the caller has to look up ───────────────────────────────────────────


def moc_name(raw: Any) -> Optional[str]:
    """The name of the MOC in the picks, None when they name none."""
    moc = raw.get("moc") if isinstance(raw, dict) else None
    name = moc.get("name") if isinstance(moc, dict) else None
    return name if _is_text(name) else None


def user_paths(raw: Any) -> List[str]:
    """The vault paths of the related notes the user named, each once."""
    return _paths(raw, USER)


def tomo_paths(raw: Any) -> List[str]:
    """The vault paths of the related notes Tomo picked, each once."""
    return _paths(raw, TOMO)


def _paths(raw: Any, who: str) -> List[str]:
    rows = raw.get("related") if isinstance(raw, dict) else None
    paths = [vault_note(row.get("path")) for row in rows if isinstance(row, dict) and row.get("by") == who] \
        if isinstance(rows, list) else []
    return list(dict.fromkeys(path for path in paths if path))


# ── The check ────────────────────────────────────────────────────────────────


def _moc(form: _Form, root: dict, offer: Offer) -> dict:
    """The fields of ``Picks`` for the chosen MOC."""
    if "moc" not in root:
        return {}
    row = form.object(root["moc"], "moc", _MOC)
    if "moc_by" not in root and not form.names("moc_by"):
        form.add("missing-key", "moc_by")
    if row is None:
        return {}
    by_user = root.get("moc_by") == USER
    fields = {"by_user": by_user, "reason": form.reason(row, "moc", by_user)}
    path = path_named([(name, moc.path) for moc in offer.mocs for name in (moc.name, moc.path)], row["name"])
    problem = offer.problem_of(row["name"]) or (None if path else MOC_UNKNOWN)
    if problem:
        form.add(problem, "moc")
        return {**fields, "moc_problem": problem}
    return {**fields, "moc": next(moc for moc in offer.mocs if moc.path == path)}


def _names(offer: Offer) -> List[Tuple[str, str]]:
    """``(name, path)`` of every MOC the picks may speak of."""
    return [*((moc.name, moc.path) for moc in offer.mocs), *((moc["name"], moc["path"]) for moc in offer.known.mocs),
            *((name, path) for path in offer.known.named for name in (_stem(path), path))]


def _runners_up(form: _Form, root: dict, offer: Offer) -> Tuple[dict, ...]:
    rows = form.rows(root, "runners_up", _MOC)
    if len(root.get("runners_up", ())) > MAX_RUNNERS_UP:
        form.add("runners-up-too-many", "runners_up")
    out = []
    for at, row in rows:
        path = path_named(_names(offer), row["name"])
        # Is a note whose parent is this MOC below the note?
        if path is None:
            form.add(MOC_UNKNOWN, at)
        elif _is_below(offer.known, f"{offer.known.parent_marker} [[{path.removesuffix('.md')}]]"):
            form.add(MOC_BELOW_NOTE, at)
        else:
            out.append({"name": row["name"], "reason": _one_line(row.get("reason", ""))})
    return tuple(out)


def _sections(form: _Form, root: dict, offer: Offer) -> Dict[str, dict]:
    found: Dict[str, dict] = {}
    for at, row in form.rows(root, "sections", _SECTION):
        path = path_named(_names(offer), row["moc"])
        if not _place_of(row)[0]:
            form.add("section-place", at)
        elif path is None:
            if offer.problem_of(row["moc"]) is None:                      # else the MOC has its finding already
                form.add(MOC_UNKNOWN, at)
        elif nfc_lower(path) in found:
            form.add("duplicate", at)
        else:
            found[nfc_lower(path)] = {**row, "at": at}
    return found


def _related(form: _Form, root: dict, offer: Offer) -> Tuple[Related, ...]:
    rows = form.rows(root, "related", _RELATED)
    if sum(row["by"] == TOMO for _, row in rows) > MAX_RELATED:
        form.add("related-too-many", "related")
    candidates = {candidate.path: candidate for candidate in offer.candidates}
    gone = {nfc_lower(path) for path in offer.gone}
    seen, out = set(), []
    for at, row in rows:
        by_user, key = row["by"] == USER, related_key(row["path"].strip())
        if key in seen:
            form.add("duplicate", at)
            continue
        seen.add(key)
        fields = {"at": at, "reason": form.reason(row, at, by_user), "by_user": by_user}
        path = path_named(((path, path) for path in (offer.notes if by_user else candidates)), row["path"].strip())
        if path is not None:
            from_section = not by_user and candidates[path].origin == SECTION
            there = by_user or nfc_lower(path) not in gone
            if not there:
                form.add(RELATED_NOT_FOUND, at)
            out.append(Related(path=path, from_moc=offer.candidates_moc if from_section else None, found=there, **fields))
        elif by_user:
            form.add(RELATED_NOT_FOUND, at)
            out.append(Related(path=row["path"].strip(), found=False, **fields))
        elif key in offer.from_moc:
            out.append(Related(path=row["path"].strip(), from_moc=offer.from_moc[key], offered=False, **fields))
        else:
            form.add("related-not-candidate", at)
    return tuple(out)


def _tags(form: _Form, root: dict, offer: Offer) -> Tuple[Tag, ...]:
    seen, out = set(), []
    for at, row in form.rows(root, "tags", _TAG):
        by_user, key = row["by"] == USER, connect_tags.tag_key(row["tag"])
        if key in seen:
            form.add("duplicate", at)
            continue
        seen.add(key)
        reason = form.reason(row, at, by_user)
        tag, cause = connect_tags.check(row["tag"], offer.prefixes, by=row["by"], confirmed=row.get("confirmed", False))
        if cause:
            form.add(cause, at)
        else:
            out.append(Tag(tag, reason, by_user))
    return tuple(out)


def check(raw: Any, offer: Offer) -> Tuple[Picks, List[dict]]:
    """``(picks, findings)``; see the module docstring."""
    form = _Form()
    root = form.object(raw, "picks", _ROOT)
    if root is None:
        return Picks(), form.findings
    if "moc" not in raw:                                         # required, but null is an answer
        form.add("missing-key", "moc")
    picks = Picks(
        **_moc(form, root, offer), runners_up=_runners_up(form, root, offer),
        parent_fits=root.get("current_parent_fits", False), replaces=root.get("replaces"),
        sections=_sections(form, root, offer), related=_related(form, root, offer), tags=_tags(form, root, offer),
        place_heading=form.object(root.get("place_heading", {}), "place_heading", _PLACE) or {})
    return picks, form.findings
