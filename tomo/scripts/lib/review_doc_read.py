# review_doc_read.py — the one reader of the /review document for Pass 2: path, note read, parse with pass1_links.
# version: 0.2.1
"""Read the edited review document back for ``parse``, ``preview`` and ``deliver`` (spec 045).

``doc_path_of(meta, override)`` is the path a Pass 2 command reads: the
caller's ``--doc-path`` or ``meta.json``'s ``doc_path``; None when neither
names one. ``read_document(vault, doc_path, meta)`` reads the note through
Kado and parses it with ``review_doc_parse.parse_document``, handing it the
``pass1_links`` map and the ``pass1_counts`` total of ``meta`` (every integer
value: group and section keys alike) and its ``pass1_sections`` list (the
section grammar, spec 046 T4.3) so ``edited``, ``deleted`` and the sections
are read one way for every command. It returns a
``DocRead`` — the path, the text, Kado's ``modified`` stamp (the guard for
the delivered mark) and the ``ParsedDoc`` — or None when nothing is at the
path. A refused key or a dead connection raises ``review_vault.Stopped``
with the SDD's error kinds; any other read failure stops the same way
(``review_vault.kado_stops``, shared with the script's own reads).

``read_review(vault, stem, meta, override)`` is what the commands call: the document with its record. An
``override`` that is not the recorded path is only taken when the document there is the review ``stem``. Without a
record (a cleaned ``tomo-tmp``) one is made from the document (``_record_from``): an approved document was
delivered, because the mark is the delivery's last step.

Design notes: docs/tomo/scripts/lib/review_doc_read.md
"""
from __future__ import annotations

import re
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from typing import Optional, Tuple

from lib import review_delivery as rdl
from lib import review_doc as rd
from lib import review_doc_parse as rdp
from lib import review_sections as rse
from lib.kado_client import KadoNotFoundError
from lib.review_vault import kado_stops

_SECTION_LINE = re.compile(r"^(?:## |- \[[ xX]\] ).*?%%(s\d{1,3})%%", re.M)


@dataclass
class DocRead:
    doc_path: str
    text: str
    modified: Optional[int]
    parsed: rdp.ParsedDoc


def doc_path_of(meta: Optional[dict], override: Optional[str] = None) -> Optional[str]:
    """The document's vault path: ``override`` first, else ``meta.json``'s ``doc_path``."""
    path = override or (meta or {}).get("doc_path")
    return path if isinstance(path, str) and path else None


def read_document(vault, doc_path: str, meta: Optional[dict]) -> Optional[DocRead]:
    """The document at ``doc_path`` parsed with ``meta``'s Pass 1 map; None when nothing is there."""
    with kado_stops():
        try:
            note = vault.client.read_note(doc_path)
        except KadoNotFoundError:
            return None
    text = note.get("content")
    if not isinstance(text, str):
        return None
    modified = note.get("modified")
    return DocRead(doc_path, text, modified if isinstance(modified, int) else None, _parsed(text, meta or {}))


def _parsed(text: str, meta: dict) -> rdp.ParsedDoc:
    pass1 = meta.get("pass1_links") if isinstance(meta.get("pass1_links"), dict) else None
    counts = meta.get("pass1_counts") if isinstance(meta.get("pass1_counts"), dict) else {}
    total = sum(n for n in counts.values() if isinstance(n, int))
    return rdp.parse_document(text, pass1_links=pass1, pass1_total=total, pass1_sections=meta.get("pass1_sections"))


# ---------------------------------------------------------------- the document with its record

def read_review(vault, stem: str, meta: Optional[dict], override: Optional[str] = None, *,
                foreign: bool = False) -> Tuple[dict, Optional[DocRead]]:
    """``(meta, document)`` of the review ``stem``; the document is None when nothing usable is at the path. With
    ``foreign`` a document that does not name the review is returned all the same, for a caller that only reports."""
    meta = dict(meta or {})
    recorded, path = doc_path_of(meta), doc_path_of(meta, override)
    read = read_document(vault, path, meta) if path is not None else None
    if read is None or path == recorded:
        return meta, read
    if not _is_review_of(read.parsed.frontmatter, stem):
        return meta, read if foreign else None
    if recorded is not None:
        meta["doc_path"] = path                       # the user renamed or moved the document
        return meta, read
    made = _record_from(stem, read)                   # wins: a record without a path is the one `start` made to say "reported"
    return {**meta, **made}, replace(read, parsed=_parsed(read.text, made))


def _is_review_of(front: dict, stem: str) -> bool:
    tomo = front.get("tomo")
    own = front.get("review_stem") or f"{front.get('review_period')}_review"
    return isinstance(tomo, dict) and tomo.get("doc_type") == rd.DOC_TYPE and own == stem


def _record_from(stem: str, read: DocRead) -> dict:
    """What ``review-doc.py write`` and a delivery would have recorded, as far as the document says it."""
    front = read.parsed.frontmatter
    tomo = front["tomo"]
    record = {"stem": stem, "period": front.get("review_period"), "kind": front.get("review_kind"),
              "doc_path": read.doc_path, "target": front.get("review_target"),
              "mode": "insert" if front.get("review_target_exists") else "new-note",
              "run_id": str(tomo.get("run_id") or stem),
              "generated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
              "steps_done": [rdl.DOC_MARK] if tomo.get("state") == "approved" else [], "failed_step": ""}
    keys = list(dict.fromkeys(_SECTION_LINE.findall(read.text)))
    if keys or rse.REVIEW_ID in read.text:
        record["pass1_sections"] = [{"key": key, "count": 0, "empty": False} for key in keys]
    return record
