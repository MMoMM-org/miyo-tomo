# connect_build.py — makes the items of one /connect list, and their actions, from the picks and fresh readings.
# version: 0.5.1
"""What can be done for one note, item by item (spec 053 T2.4, ADR-3, ADR-5, ADR-6).

    built = build(picks, offer, note, former)        # picks, offer: lib/connect_picks; former: {key: item} as last shown

``Note`` is the note as just read: ``text``, ``frontmatter`` (``content`` of Kado's frontmatter read), ``relationships``
of ``relationships_of``, ``editable`` (callout types of the configuration), and three lookups: ``resolve(target)`` gives the
path a link means or None, ``count(path)`` how many notes carry the name of that note, None when unknown, and
``links_unknown()`` whether ``resolve`` had no answer of Kado to go by. Its path and the count of its own name are in
``offer.known``.

An item is a dict:

    kind        parent, entry, related, tag
    key         the same for the same item in every list of a run
    state       open, done (it is there already), blocked (nothing can be done, see ``cause``)
    cause       of blocked and done: a fixed identifier; else None
    choices     parent: add, replace:<n>, keep, or take and drop when there is no parent; all others: take, drop. None
                when done. A blocked item has them too: another choice may work
    choice      one of them, None when done
    old, new    the place as it stands, and the line, link or tag to come. For keep both are the same
    reason      from the picks, one line; by_user: the user asked for it
    heading     parent, related: the heading a new line goes below, else None
    basis       {place, sha256}: differs when the place of this item does
    moc, moc_name   parent and entry: the MOC the choice was made for; else None
    parents     parent: [{n, link, path, is_moc}], the current ones, ``path`` None when there is no such note; <n> of replace counts here, from 1, in the order of the place
    section, is_new, above, below   entry: as connect_moc.Entry

``Built`` has the ``items`` without numbers, ``findings`` as in lib/connect_picks, ``needs`` (``(relationship, headings)``
when the user has to name a heading), ``from_moc`` (``{key: MOC path}`` of related picks from a section), ``actions``
of everything taken that is possible, each with an empty ``id``, in the order the ids have to have, and ``notes``
``[{note, item}]`` on what has no item:

    parent-fits, parent-there, no-moc, already-listed       item: the MOC or ""
    related-there, related-is-note, related-is-parent       item: the path
    related-is-chosen-moc           item: the path; it is the MOC of the picks, whatever is chosen for the parent
    related-one-only                one link is allowed there
    related-from-other-moc          it came from the section of another MOC
    tag-there                       item: the tag
    links-unknown                   no link of the note has a path, because Kado gave no answer: a parent without one is
                                    unknown, neither "no MOC" nor "no note"
    a cause of connect_place        this place is blocked and no item says so; item: parent or peer, and ``links`` has the
                                    links that stand there
    a problem of connect_moc.look   a current parent cannot get the entry; item: its path

``effective(item)`` tells whether an item changes something, ``changes_property(item)`` whether that is in the frontmatter. ``numbered_parents(links, known)`` makes the rows of
``parents``, for every caller that shows their numbers; ``is_moc(path, known)`` is the rule in them.
Causes come from connect_place, connect_moc, connect_tags and property_edit; here there are ``already-there`` and
``related-not-found`` too. No Kado except through the lookups, no clock, no file I/O.

Design notes: docs/tomo/scripts/lib/connect_build.md
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Any, Callable, Collection, Dict, List, Mapping, Optional, Sequence, Tuple

from lib import connect_moc as cm
from lib import connect_place as cp
from lib import connect_tags as ct
from lib.connect_picks import RELATED_NOT_FOUND, Offer, Picks, Related, finding, related_key
from lib.relationship_producers import Relationships
from lib.vault_paths import nfc_lower

PARENT, ENTRY, RELATED, TAG = "parent", "entry", "related", "tag"
OPEN, DONE, BLOCKED = "open", "done", "blocked"
ADD, REPLACE, KEEP, TAKE, DROP = "add", "replace:", "keep", "take", "drop"

CAUSE_THERE = "already-there"
LINKS_UNKNOWN = "links-unknown"
# Key of a former entry whose choice is for another MOC than the one it shows: the path of that MOC, or KEPT_PARENT.
NAMED = "named"
KEPT_PARENT = ""                                # the MOC of a parent that stays, as long as nobody knows which one

Result = Tuple[Optional[dict], Optional[str]]


@dataclass(frozen=True)
class Note:
    """The note as just read; see the module docstring."""
    text: str = field(repr=False)
    frontmatter: Any = field(repr=False)
    relationships: Relationships
    resolve: Callable[[str], Optional[str]]
    count: Callable[[str], Optional[int]]
    editable: Collection[str] = ()
    links_unknown: Callable[[], bool] = lambda: False


@dataclass
class Built:
    """Everything one list consists of; see the module docstring."""
    items: List[dict] = field(default_factory=list)
    notes: List[dict] = field(default_factory=list)
    findings: List[dict] = field(default_factory=list)
    needs: Optional[Tuple[str, Tuple[str, ...]]] = None
    from_moc: Dict[str, str] = field(default_factory=dict)
    actions: List[dict] = field(default_factory=list)


def effective(item: Mapping[str, Any]) -> bool:
    """Whether the item changes something as it stands."""
    return item["state"] == OPEN and (item["choice"] in (ADD, TAKE) or item["choice"].startswith(REPLACE))


def changes_property(item: Mapping[str, Any]) -> bool:
    """Whether the item changes the frontmatter as it stands."""
    return effective(item) and item["basis"]["place"] == cp.PROPERTY


def is_moc(path: Optional[str], known: cm.Known) -> bool:
    """Whether the note at ``path`` is a MOC of the list, an excluded one, or one the user named."""
    mocs = (*known.inventory, *(moc["path"] for moc in known.mocs), *known.named)
    return nfc_lower(path or "") in map(nfc_lower, mocs)


def numbered_parents(links: Sequence[cp.Link], known: cm.Known) -> List[dict]:
    """The current parents as the list counts them: <n> of ``replace:<n>``."""
    return [{"n": n, "link": link.inner, "path": link.path, "is_moc": is_moc(link.path, known)}
            for n, link in enumerate(links, 1)]


def _no_id() -> str:
    return ""


def _basis(place: str, text: str) -> dict:
    return {"place": place, "sha256": hashlib.sha256(text.encode("utf-8", "surrogatepass")).hexdigest()}


# ── Choices ──────────────────────────────────────────────────────────────────


def _renumbered(choice: str, before: Sequence[Mapping], parents: Sequence[Mapping]) -> str:
    """``replace:<n>`` with the number the same link has now; ``add`` when it is gone."""
    old = next((parent for parent in before if f"{REPLACE}{parent['n']}" == choice), None)
    if old is None:
        return ADD
    same = [parent for parent in parents if parent["link"] == old["link"]] or [
        parent for parent in parents if parent["path"] and old["path"]
        and nfc_lower(parent["path"]) == nfc_lower(old["path"])]
    if not same:
        return ADD
    return f"{REPLACE}{next((p['n'] for p in same if p['n'] == old['n']), same[0]['n'])}"


def _kept(old: Optional[Mapping], moc: Optional[str], choices: Sequence[str], parents: Sequence[Mapping] = (), *,
          is_chosen: bool = True) -> Optional[str]:
    """The earlier choice among today's ``choices``; None when there is none for this item and this MOC.
    ``is_chosen``: the MOC is the one of the picks, and not that of a parent that stays."""
    if old is None or old["choice"] is None:
        return None
    given = old.get(NAMED, old["moc"]) or ""
    fits = not is_chosen if NAMED in old and given == KEPT_PARENT else nfc_lower(given) == nfc_lower(moc or "")
    if not fits:
        return None
    choice = old["choice"]
    if choice.startswith(REPLACE):
        choice = _renumbered(choice, old["parents"], parents)
    if choice in choices:
        return choice
    wish = {ADD: TAKE, TAKE: ADD}.get(choice)
    if wish in choices:
        return wish
    return KEEP if KEEP in choices else DROP


# ── The list ─────────────────────────────────────────────────────────────────


class _List:
    """One pass over the picks. The order matters: the entry follows from the parent's choice."""

    def __init__(self, picks: Picks, offer: Offer, note: Note, former: Mapping[str, dict]) -> None:
        self.picks, self.offer, self.note, self.former = picks, offer, note, former
        self.path = offer.known.note
        self.out = Built()
        self.parent_place, self.peer_place = (self._place(role) for role in ("parent", "peer"))
        self.parents = numbered_parents(self.parent_place.links, offer.known)
        self.mocs = {nfc_lower(moc.path): moc for moc in offer.mocs}
        self.is_parent = picks.moc is not None and self._is_on(self.parent_place, self._link(picks.moc.path))
        self.parent_action: Optional[dict] = None
        self.peer_action: Optional[dict] = None
        self.tag_action: Optional[dict] = None
        self.entry_action: Optional[dict] = None

    def _place(self, role: str) -> cp.Place:
        return cp.read(self.note.text, self.note.frontmatter, self.note.relationships, role, resolve=self.note.resolve,
                       heading=self.picks.place_heading.get(role))

    def _link(self, path: str) -> cp.Link:
        return cp.link_to(path, self.note.count(path))

    @staticmethod
    def _is_on(place: cp.Place, link: cp.Link) -> bool:
        return any(cp._same_note(there, link) for there in place.links)

    def _say(self, note: str, item: str = "") -> None:
        self.out.notes.append({"note": note, "item": item})

    def _find(self, check: str, item: str) -> None:
        self.out.findings.append(finding(check, item))

    def _item(self, kind: str, key: str, basis: dict, **fields) -> dict:
        item = {"kind": kind, "key": key, "state": OPEN, "cause": None, "choices": [TAKE, DROP], "choice": TAKE,
                "old": "", "new": "", "reason": "", "by_user": False, "heading": None, "basis": basis, "moc": None,
                "moc_name": None, **fields}
        if item["state"] == DONE:
            item.update(choices=[], choice=None)
        self.out.items.append(item)
        return item

    def _ask(self, role: str, place: cp.Place) -> None:
        """A heading is needed for a new line: an answer that does not fit is a finding, no answer a question."""
        if place.form != cp.ASK:
            return
        if self.picks.place_heading.get(role):
            self._find("place-heading-unknown", f"place_heading.{role}")
        elif self.out.needs is None:
            self.out.needs = (role, place.headings)

    def _blocked_as(self, old: Mapping, cause: str) -> None:
        """The earlier item, its MOC cannot be used any more."""
        self.out.items.append({**old, "state": BLOCKED, "cause": cause, "basis": _basis("moc", cause)})

    def blocked_places(self) -> None:
        """Says what is wrong with a place when no item does. ``no-place`` is nothing wrong: no line was wanted."""
        for role, kind, place in (("parent", PARENT, self.parent_place), ("peer", RELATED, self.peer_place)):
            said = any(item["kind"] == kind and item["cause"] == place.cause for item in self.out.items)
            if place.form == cp.BLOCKED and place.cause != cp.CAUSE_NO_PLACE and not said:
                self.out.notes.append({"note": place.cause, "item": role, "links": [link.inner for link in place.links]})

    # ── Parent ──

    def parent(self) -> Optional[str]:
        """Adds the parent item. Answers its choice, None without one."""
        picks, old = self.picks, self.former.get(PARENT)
        if picks.parent_fits and not self.parents:
            self._find("no-parent-to-fit", "current_parent_fits")
        if picks.parent_fits and (picks.moc or picks.moc_problem) and not self.is_parent:
            self._find("parent-fits-with-moc", "current_parent_fits")
        if picks.moc_problem:
            if old is not None:
                self._blocked_as(old, picks.moc_problem)
            return old["choice"] if old else None
        if picks.moc is None:
            self._say("parent-fits" if picks.parent_fits else "no-moc")
            return None
        moc, place = picks.moc, self.parent_place
        fields = {"moc": moc.path, "moc_name": moc.name, "parents": self.parents, "old": place.text,
                  "reason": picks.reason, "by_user": picks.by_user, "heading": place.heading}
        basis = _basis(place.form, place.basis)
        if self.is_parent:
            if old is None or nfc_lower(old["moc"]) != nfc_lower(moc.path):
                self._say("parent-there", moc.name)
            else:
                self._item(PARENT, PARENT, basis, state=DONE, cause=CAUSE_THERE, new=place.text, **fields)
            return None
        choices, choice = self._parent_choice(old)
        if choice != DROP:
            self._ask("parent", place)
        link = self._link(moc.path)
        new, cause = place.text, place.cause
        if choice != KEEP:
            self.parent_action, cause = self._parent_change(choice, link)
            new = cp.text_after(self.parent_action) if self.parent_action else f"[[{link.inner}]]"
        item = self._item(PARENT, PARENT, basis, state=BLOCKED if cause else OPEN, cause=cause, choices=choices,
                          choice=choice, new=new, **fields)
        if not effective(item):
            self.parent_action = None
        return choice

    def _parent_change(self, choice: str, link: cp.Link) -> Result:
        if choice.startswith(REPLACE):
            inner = self.parents[int(choice.removeprefix(REPLACE)) - 1]["link"]
            return cp.replace(self.parent_place, self.path, inner, link, next_id=_no_id)
        return cp.add(self.parent_place, self.path, [link], next_id=_no_id)

    def _parent_choice(self, old: Optional[Mapping]) -> Tuple[List[str], str]:
        """``(choices, choice)``: the earlier choice for this MOC, else the preset."""
        several = self.parent_place.entry.get("multi", True)
        replace = [f"{REPLACE}{parent['n']}" for parent in self.parents]
        choices = [*([ADD] if several else []), *replace, KEEP] if self.parents else [TAKE, DROP]
        kept = _kept(old, self.picks.moc.path, choices, self.parents)
        if kept:
            return choices, kept
        number = self.picks.replaces
        if number is not None and f"{REPLACE}{number}" not in replace:
            self._find("replaces-unknown", "replaces")
            return choices, KEEP if self.parents else TAKE
        if not self.parents or several:
            return choices, choices[0]
        if not self.picks.by_user:
            return choices, KEEP
        if number is None and len(self.parents) > 1:
            self._find("replaces-missing", "replaces")
            return choices, KEEP
        return choices, f"{REPLACE}{number or 1}"

    # ── Entry ──

    def _parent_moc(self) -> Optional[cm.Moc]:
        """The current parent the entry can go into: the one of the earlier entry, else the first without the note."""
        mocs = [self.mocs[key] for key in (nfc_lower(parent["path"] or "") for parent in self.parents)
                if key in self.mocs]
        old = nfc_lower((self.former.get(ENTRY) or {}).get("moc") or "")
        return next((moc for moc in mocs if nfc_lower(moc.path) == old), None) or next(
            (moc for listed in (False, None) for moc in mocs if moc.listed is listed), None)

    def entry(self, choice: Optional[str]) -> None:
        """Adds the entry; ``choice`` is that of the parent."""
        chosen, old = self.picks.moc, self.former.get(ENTRY)
        if self.picks.moc_problem and choice != KEEP:
            if old is not None:
                self._blocked_as(old, self.picks.moc_problem)
            return
        fallback = None if self.is_parent else self._parent_moc()
        target = chosen if chosen is not None and choice != KEEP else fallback
        for moc in (chosen, fallback):                           # where a later choice can bring it
            if moc is not None and moc is not target:
                self._place_in(moc)
        if target is None:
            self._no_entry(old)
            return
        entry = self._place_in(target)
        listed = entry.cause == cm.CAUSE_LISTED
        item = self._item(
            ENTRY, ENTRY, _basis("moc", entry.basis), state=DONE if listed else BLOCKED if entry.cause else OPEN,
            cause=entry.cause, choice=_kept(old, target.path, [TAKE, DROP], is_chosen=target is chosen) or TAKE,
            new=entry.line, moc=target.path, moc_name=target.name, section=entry.section,
            is_new=entry.is_new, above=entry.above, below=entry.below)
        if effective(item):
            self.entry_action = entry.action

    def _place_in(self, moc: cm.Moc) -> cm.Entry:
        """The entry in ``moc``, with a finding when the picks name no usable section for it."""
        row = self.picks.sections.get(nfc_lower(moc.path), {})
        entry = cm.entry(moc, self.offer.known, row, editable=self.note.editable, next_id=_no_id)
        if entry.cause == cm.CAUSE_NOT_NAMED:
            self._find("section-missing", moc.name)
        elif entry.cause == cm.CAUSE_HEADING_UNKNOWN:
            self._find("heading-unknown", row["at"])
        return entry

    def _no_entry(self, old: Optional[Mapping]) -> None:
        """Says why no parent gets the entry. An earlier item stays when its MOC is a parent that cannot be read."""
        for parent in self.parents:
            path = parent["path"] or ""
            problem = self.offer.problem_of(path, cm._stem(path)) if path else None
            if problem and old is not None and nfc_lower(old["moc"]) == nfc_lower(path):
                self._blocked_as(old, problem)
                return
            if problem:
                self._say(problem, path)
            elif nfc_lower(path) in self.mocs:
                self._say(cm.CAUSE_LISTED, self.mocs[nfc_lower(path)].name)

    # ── Related notes and tags ──

    def _joined(self, item: dict, value: Any, accepted: List[Any], make: Callable[[List[Any]], Result]) -> Optional[dict]:
        """Blocks ``item`` when ``value`` cannot be written, alone or with those ``accepted``. Else, if it is taken, the
        one action for all of them."""
        action, cause = make([value])
        if cause is None and item["choice"] == TAKE:
            action, cause = make([*accepted, value])
        if cause:
            item.update(state=BLOCKED, cause=cause)
        if cause or item["choice"] != TAKE:
            return None
        accepted.append(value)
        return action

    def _wanted(self) -> List[Related]:
        """The related picks that can become an item: not from another MOC's section, and from this run's candidates."""
        mocs = [self.picks.moc.path] if self.picks.moc else [parent["path"] for parent in self.parents if parent["path"]]
        usable = {nfc_lower(path) for path in mocs}
        wanted = []
        for pick in self.picks.related:
            if pick.from_moc is not None:
                self.out.from_moc[related_key(pick.path)] = pick.from_moc
            if pick.from_moc is not None and nfc_lower(pick.from_moc) not in usable and not self.picks.moc_problem:
                self._say("related-from-other-moc", pick.path)
            elif not pick.offered:
                self._find("related-not-candidate", pick.at)
            else:
                wanted.append(pick)
        return sorted(wanted, key=lambda pick: not pick.by_user)

    def related(self) -> None:
        """Adds one item per related note."""
        place = self.peer_place
        basis = _basis(place.form, place.basis)
        room = place.entry.get("multi", True) or not place.links
        accepted: List[cp.Link] = []
        chosen = nfc_lower(self.picks.moc.path) if self.picks.moc else None
        for pick in self._wanted():
            if nfc_lower(pick.path) == chosen:                   # also one that was shown before: never both
                self._say("related-is-chosen-moc", pick.path)
                continue
            key, link = related_key(pick.path), self._link(pick.path)
            old = self.former.get(key)
            fields = {"old": place.text, "new": f"[[{link.inner}]]", "reason": pick.reason, "by_user": pick.by_user,
                      "heading": place.heading}
            there = self._is_on(place, link)
            if old is None and (note := self._left_out(pick, link, there, room)):
                self._say(note, pick.path)
                continue
            if there:
                self._item(RELATED, key, basis, state=DONE, cause=CAUSE_THERE, **fields)
                continue
            item = self._item(RELATED, key, basis, choice=_kept(old, None, [TAKE, DROP]) or TAKE, **fields)
            if not pick.found:
                item.update(state=BLOCKED, cause=RELATED_NOT_FOUND)
                continue
            if item["choice"] == TAKE:
                self._ask("peer", place)
            self.peer_action = self._joined(
                item, link, accepted, lambda links: cp.add(place, self.path, links, next_id=_no_id)) or self.peer_action
            # Only a fault of this note leaves the one place to the next; a fault of the place would meet that one too.
            own_fault = item["state"] == BLOCKED and place.form not in (cp.BLOCKED, cp.ASK)
            room = room and (own_fault or place.entry.get("multi", True))

    def _left_out(self, pick: Related, link: cp.Link, there: bool, room: bool) -> Optional[str]:
        """Why a pick that was not shown before gets no item."""
        if nfc_lower(pick.path) == nfc_lower(self.path):
            return "related-is-note"
        if self._is_on(self.parent_place, link):
            return "related-is-parent"
        if there:
            return "related-there"
        return None if room else "related-one-only"

    def tags(self) -> None:
        """Adds one item per tag."""
        prop = ct.read(self.note.text, self.note.frontmatter)
        in_text = {ct.tag_key(tag) for tag in ct.in_text(self.note.text)}
        basis = _basis("property", ct.basis_text(prop))
        shown = cp._shown(prop.name, prop.value) if prop.value not in (None, "", []) else ""
        accepted: List[str] = []
        for pick in self.picks.tags:
            key = f"tag:{ct.tag_key(pick.tag)}"
            old = self.former.get(key)
            fields = {"old": shown, "new": pick.tag, "reason": pick.reason, "by_user": pick.by_user}
            # What a property holds that is not certain does not count: the cause has to be told.
            if ct.tag_key(pick.tag) in in_text or not (prop.cause or ct.missing([pick.tag], prop)):
                if old is None:
                    self._say("tag-there", pick.tag)
                else:
                    self._item(TAG, key, basis, state=DONE, cause=CAUSE_THERE, **fields)
                continue
            item = self._item(TAG, key, basis, choice=_kept(old, None, [TAKE, DROP]) or TAKE, **fields)
            self.tag_action = self._joined(
                item, pick.tag, accepted, lambda tags: ct.build(prop, self.path, tags, next_id=_no_id)) or self.tag_action

    def actions(self) -> List[dict]:
        """Relationships, tags, entry. Of two lines below one heading the last one written stands on top."""
        both = [self.parent_action, self.peer_action]
        if self.parent_place.form == cp.HEADING == self.peer_place.form and (
                self.parent_place.heading == self.peer_place.heading):
            both.reverse()
        return [action for action in (*both, self.tag_action, self.entry_action) if action]


def build(picks: Picks, offer: Offer, note: Note, former: Mapping[str, dict]) -> Built:
    """The items of the list; see the module docstring."""
    run = _List(picks, offer, note, former)
    run.entry(run.parent())
    run.related()
    run.tags()
    run.blocked_places()
    if note.links_unknown():
        run._say(LINKS_UNKNOWN)
    run.out.actions = run.actions()
    return run.out
