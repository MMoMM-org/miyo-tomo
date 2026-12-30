#!/usr/bin/env python3
# version: 0.1.0
"""test_052_files_of_another_run.py — the files another run left in tomo-tmp/ decide nothing (spec 052 T5.5).

Every run writes its files under the names of the last one. What a document is about, and what is delivered for it, may only come
from its own. The text of a tag-handler group has a file of its own, `test_052_approved_groups.py`.
"""
from __future__ import annotations

import pytest

from inbox_run_checks import settled, swap
from inbox_run_kit import ASSETS, DOC, PICTURE, InboxRun, note
from producer_sweep_kit import INBOX, NOTES, Bench

# ── An attachment whose name is taken ────────────────────────────────────────

RENAME, FOLDER = f"- [x] Rename to `{ASSETS}bed (2).png`", f"  - Folder: `{ASSETS[:-1]}`"
PICKS = {
    "as offered": (None, "bed (2).png"),
    "another name": (swap(RENAME, f"- [x] Rename to `{ASSETS}mine.png`"), "mine.png"),
    "another folder": (swap(FOLDER, f"  - Folder: `{ASSETS}deep`"), "deep/bed (2).png"),
}


@pytest.mark.parametrize("later", [False, True], ids=["alone", "after a later run"])
@pytest.mark.parametrize("change, place", PICKS.values(), ids=PICKS)
def test_a_picture_goes_where_its_document_says(tmp_path, monkeypatch, capsys, change, place, later):
    """The free name stands in the structured document, and that belongs to the last run. The picture stayed in the inbox with its
    note, and the user read that the name was not available any more."""
    run = InboxRun(Bench(tmp_path, monkeypatch, capsys), files={f"{ASSETS}bed.png": "taken"})
    run.triage()
    run.setup()
    run.recorded = run.files
    run.suggest()
    if later:
        run.pass_1_again(f"{INBOX}Brook.md", "A brook.\n", [note("By the brook")])
    run.approve()
    if change:
        run.edit(DOC, change)
    run.synthesize()
    run.built = run.files
    assert run.attachment_relay == [] and run.named["file bed.png"]["destination"] == f"{ASSETS}{place}"
    assert settled(run) == {} and PICTURE not in run.files
    assert f"![[{place.rsplit('/', 1)[-1]}]]" in run.files[f"{NOTES}Bad night.md"]
