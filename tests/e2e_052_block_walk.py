#!/usr/bin/env python3
# version: 0.1.0
"""e2e_052_block_walk.py — the driver of the edited-block /review tests (spec 052 T2.5).

Lives in tests/, never a production code path; not named `test_*`, so pytest does not collect it, and not `review_*`,
like tests/e2e_046_sections_walk.py, whose walk it extends. Shared by test_052_review_block_edited.py and
test_052_review_without_place.py. All data is synthetic.
"""
from __future__ import annotations

import json
from pathlib import Path

from e2e_046_sections_walk import KINDS, SectionWalk, proposals
from review_e2e_walk import INBOX

K = KINDS["week"]
LOG = Path("state") / "review-blocks.json"


class BlockWalk(SectionWalk):
    """The week of the 046 walk, plus a target note that does not exist yet; ``mapped`` False: a
    setup without mapped sections."""

    mapped = True

    def hashi_apply(self, stem: str) -> list[str]:
        doc = self.set_json(stem)
        if doc["actions"][0]["action"] != "move_note":
            return super().hashi_apply(stem)
        [move] = doc["actions"]
        self.vault.files[move["destination"]] = self.vault.files.pop(move["source"])
        self.vault._bump(move["destination"])
        move["applied"] = True
        path = f"{INBOX}{stem}_instructions.json"
        self.vault.files[path] = json.dumps(doc).encode("utf-8")
        self.vault._bump(path)
        return ["applied"]

    # ── one review of the week, up to the approved document ──
    def review(self, version: str) -> None:
        items = proposals(K, version)
        if not self.mapped:
            del items["sections"]
        if self.pass1(K.period, K.kind, items)["status"] == "refused":
            assert self.replace(K.stem, "--confirm")["status"] == "replaced"
        self.approve(K.doc)

    def landed(self, version: str, *flags: str) -> None:
        self.review(version)
        out = self.deliver(K.stem, *flags)
        assert out["status"] == "delivered", out
        assert set(self.hashi_apply(K.stem)) == {"applied"}

    @property
    def note(self) -> str:
        return self.vault.text(K.target)

    def user_edits(self, old: str, new: str) -> None:
        assert self.note.count(old) == 1, (old, self.note)
        self.edit_document(K.target, self.note.replace(old, new))

    def log(self) -> dict | None:
        return json.loads(LOG.read_text(encoding="utf-8")) if LOG.exists() else None


def stops(out: dict) -> dict:
    return {s["key"]: (s["stop"], s.get("edit_state"), s["choices"]) for s in out["sections"] if "stop" in s}


def modes(out: dict) -> dict:
    return {s["key"]: s["mode"] for s in out["sections"]}
