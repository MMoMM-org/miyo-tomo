#!/usr/bin/env python3
# version: 0.1.2
"""test_052_kept_source_words.py — what the user reads when a source stays (052 T2.3).

A cause is a token until `describe_withdrawal_cause_for_user` turns it into words. A token without words, or
with those of another cause, would still print a plausible line.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TESTS_DIR.parent / "tomo" / "scripts"))

from lib import certain_deletions as cd, delete_box as box, source_baselines as sb  # noqa: E402
from lib.render_helpers import _KEPT_SOURCE_REASONS, describe_withdrawal_cause_for_user  # noqa: E402
from lib.render_md import withdrawn_delete_notices  # noqa: E402

WORDS = {
    sb.NOT_RECORDED: "no record of the text it analysed",
    sb.UNREAD_BEFORE: "could not reliably read it before the analysis",
    sb.CHANGED_BETWEEN: "analysed more than once and changed in between",
    sb.TEXT_AT_TOP: "the text between the two --- lines at its top",
    cd.UNREAD_NOW: "the new note may lack its text",
    cd.UNSEEN_NOW: "cannot tell whether you added text to it",
    cd.NO_PATH: "which note of this name the suggestion was made from",
    cd.NOT_FILED: "a note you approved from it could not be created",
    box.NOTE_ASKED: "you ticked \"Force Atomic Note\" for it as well",
    box.TEXT_BEHIND: "there is text behind the link in its Delete box",
    box.KEEP_TICKED: "you ticked \"Keep source files\" for it",
    cd.TRANSCRIPT_KEPT: "it stays together with its transcript",
    cd.CONTENT_LEFT_OUT: "a change that was to carry its content over",
}
FACT_ONLY = {cd.NOT_FILED, box.NOTE_ASKED, box.KEEP_TICKED, cd.TRANSCRIPT_KEPT, cd.CONTENT_LEFT_OUT}


def words_for(cause):
    return describe_withdrawal_cause_for_user({"missing_id": None, "guard": None, "cause": cause})


def notice(path, cause):
    return {"id": "I02", "source_path": path, "causes": [{"missing_id": None, "guard": None, "cause": cause}]}


@pytest.mark.parametrize("cause,phrase", WORDS.items())
def test_each_cause_has_words_no_other_cause_has(cause, phrase):
    assert [other for other in WORDS if phrase in words_for(other)] == [cause]


def test_every_cause_token_is_covered():
    tokens = {value for module in (sb, cd) for name, value in vars(module).items()
              if name.isupper() and not name.startswith("_") and isinstance(value, str)} | {box.NOTE_ASKED, box.TEXT_BEHIND, box.KEEP_TICKED}
    assert tokens == set(WORDS) == set(_KEPT_SOURCE_REASONS)


@pytest.mark.parametrize("cause", WORDS)
def test_the_advice_also_fits_a_source_nothing_was_filed_from(cause):
    words = words_for(cause)
    assert words.endswith(". Check it, then delete it yourself") is (cause not in FACT_ONLY)
    assert words.count("elete it yourself") == (cause not in FACT_ONLY)
    assert "is filed" not in words


def test_two_notes_kept_for_one_cause_are_both_named():
    lines = withdrawn_delete_notices([notice("100 Inbox/Sleep.md", sb.NOT_RECORDED),
                                      notice("100 Inbox/Walk.md", sb.NOT_RECORDED)])
    assert [line.split(" — ")[0] for line in lines] == [
        "- ⚠️ **Not deleted:** [[Sleep]]", "- ⚠️ **Not deleted:** [[Walk]]"]
