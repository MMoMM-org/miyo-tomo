# connect_now.py — what picks.json and Kado say right now, as lib/connect_items takes it.
# version: 0.4.0
"""The readings behind one list of ``connect-instructions.py`` (spec 053 T3.3, T3.4).

    picks = read_picks(stage)                        # .raw; .findings as in lib/connect_picks, then raw is None; .sha256 of
                                                     # the bytes raw was read from, "" when they could not be read
    now = read_now(client, run, setup, raw, doc)     # Now, None when Kado does not show the note; doc: items.json
    now = read_now(..., delivery=True)               # the same, and it asks for what only matters before a write
    now.offer, now.note                              # for connect_items.propose, choose and deliver

``run`` and ``setup`` come from lib/connect_read. ``now.note.text`` is what the view needs. ``delivery`` looks up every related
note Tomo picked for ``Offer.gone`` (see lib/connect_picks) and counts the name of the note again; ``Offer.known`` has the
new count. Without it only the notes ``doc`` shows as gone are looked up, and the count is the stored one.

Kado calls: the note, its frontmatter and its links; two for the MOC of the picks and for each current parent that is a
MOC; one per related note the user named. ``Note.count`` asks once per name that is written. ``delivery``: one more for the
name of the note and one per related note Tomo picked; without it one per note of these that ``doc`` shows as gone. A server that does not answer, refuses the sign-in or limits the
rate raises.

Design notes: docs/tomo/scripts/lib/connect_now.md
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, List, Mapping, NamedTuple, Optional, Tuple

from lib import connect_place
from lib.connect_build import Note
from lib.connect_check import read_target
from lib.connect_items import gone_before
from lib.connect_meta import PICKS_FILE
from lib.connect_moc import Known, shown
from lib.connect_picks import Offer, finding, moc_name, related_key, tomo_paths, user_paths
from lib.connect_read import NAME, Looked, Lookups, Run, Setup

MAX_PICKS_BYTES = 200_000


@dataclass(frozen=True)
class Now:
    """What the picks may name, and the note as just read."""
    offer: Offer
    note: Note


class PicksFile(NamedTuple):
    """picks.json, read once: the value and the hash are of the same bytes."""
    raw: Any
    findings: List[dict]
    sha256: str


def read_picks(stage: Path) -> PicksFile:
    """picks.json as it is now. What the value holds is checked by ``connect_picks.check``."""
    def unusable(check: str) -> PicksFile:
        return PicksFile(None, [finding(check, PICKS_FILE)], "")

    try:
        with open(stage / PICKS_FILE, "rb") as file:
            data = file.read(MAX_PICKS_BYTES + 1)
    except FileNotFoundError:
        return unusable("picks-missing")
    if len(data) > MAX_PICKS_BYTES:
        return unusable("picks-too-large")
    try:
        return PicksFile(json.loads(data.decode("utf-8")), [], hashlib.sha256(data).hexdigest())
    except (ValueError, RecursionError):
        return unusable("picks-not-json")


def _looked(client, known: Known, raw: Any, parents: Tuple[connect_place.Link, ...]) -> Looked:
    """The MOC of the picks, then the current parents that are MOCs."""
    looked, name = Looked(known), moc_name(raw)
    if name is not None:
        looked.look(client, NAME, name)
    looked.look_parents(client, parents)
    return looked


def read_now(client, run: Run, setup: Setup, raw: Any, doc: Mapping[str, Any], *,
             delivery: bool = False) -> Optional[Now]:
    """Everything one list is built from; see the module docstring."""
    read = read_target(client, run.known.note)
    if read is None:
        return None
    text, frontmatter = read

    def there(path: str) -> bool:
        return shown(lambda: client.read_frontmatter(path)) is not None

    lookups, lost = Lookups(client, run.known.note), gone_before(doc)
    known = replace(run.known, count=lookups.count(run.known.note)) if delivery else run.known
    parents = connect_place.read(text, frontmatter, setup.relationships, "parent", resolve=lookups.resolve).links
    looked = _looked(client, known, raw, parents)
    offer = Offer(
        known=looked.known, mocs=tuple(looked.mocs),
        problems={row.get("name") or row["path"]: row["problem"] for row in looked.left_out},
        prefixes=run.prefixes, candidates=run.candidates, candidates_moc=run.candidates_moc,
        notes=[path for path in user_paths(raw) if there(path)],
        gone=[path for path in tomo_paths(raw) if (delivery or related_key(path) in lost) and not there(path)],
        from_moc=doc.get("from_moc", {}))
    return Now(offer, Note(
        text=text, frontmatter=frontmatter, relationships=setup.relationships, resolve=lookups.resolve,
        count=lookups.count, editable=setup.editable, links_unknown=lambda: lookups.links_unknown))
