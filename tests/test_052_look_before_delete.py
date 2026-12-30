"""test_052_look_before_delete.py — no source goes into the set as deleted unseen (spec 052 T5.5).

The hash Hashi compares leaves out what stands between the first two `---` lines. Pass 2 found text there only in the
sources it reads for a new note; one that feeds the daily note or a tag handler, or whose deletion is ticked, was
deleted with it. The runs go through instruction-render.py and instructions-diff.py as in the file this one builds on.
"""
from __future__ import annotations

import pytest

import test_052_certain_deletions_pass2 as p2
from lib.kado_client import KadoConnectionError, KadoNotFoundError, KadoToolError
from test_052_certain_deletions_pass2 import (  # noqa: F401 — pass2 is a fixture
    BODY, INBOX, NOTE, SUMMARY, TICKED, assert_reported, daily, item, pass2)

WALK = f"{INBOX}Walk.md"
TYPED = f"---\nDreamt of rain.\n---\n{BODY}"
PROPERTIES = f"---\nmood: calm\n---\n{BODY}"
GROUP = {"handler": "log", "target_path": "Efforts/Log.md", "marker": "## Log", "composed_block": "- x",
         "source_paths": [NOTE], "placement": "inside"}
ROUTES = {"daily note": {"daily_updates": daily()}, "tag handler": {"groups": [GROUP]}, "ticked": {"skipped": [TICKED]}}
AT_TOP = "the text between the two --- lines at its top"
UNSEEN = "could not read it while writing the instructions, so it cannot tell whether you added text to it"


@pytest.fixture
def reads(monkeypatch):
    """The paths Pass 2 reads, in order."""
    seen, read_note = [], p2.FakeKado.read_note
    monkeypatch.setattr(p2.FakeKado, "read_note", lambda self, path: seen.append(path) or read_note(self, path))
    return seen


@pytest.mark.parametrize("route", ROUTES)
def test_text_typed_at_the_top_since_the_analysis_keeps_the_source_and_says_why(pass2, route):  # noqa: F811
    result = pass2(**ROUTES[route], note=TYPED)
    assert result.deleted == []
    assert_reported(result, ("Sleep", AT_TOP))
    assert "Dreamt" not in result.stderr + result.md + "".join(result.relay)


@pytest.mark.parametrize("note", [BODY, PROPERTIES], ids=["unchanged", "properties"])
@pytest.mark.parametrize("route", ROUTES)
def test_without_such_text_it_goes_after_one_read(pass2, reads, route, note):  # noqa: F811
    result = pass2(**ROUTES[route], note=note)
    assert result.deleted == [NOTE] and reads.count(NOTE) == 1
    assert_reported(result)


@pytest.mark.parametrize("error", [KadoConnectionError("down"), KadoToolError("private words", code="FORBIDDEN")])
@pytest.mark.parametrize("route", ROUTES)
def test_a_source_kado_does_not_show_stays(pass2, route, error):  # noqa: F811
    result = pass2(**ROUTES[route], note=error)
    assert result.deleted == []
    assert_reported(result, ("Sleep", UNSEEN))
    assert "private words" not in result.stderr + result.md


def test_a_note_that_is_gone_has_nothing_to_lose(pass2):  # noqa: F811
    """The deletion stays in the set: Hashi takes it as done, and a recording that waits for it can go."""
    result = pass2(skipped=[TICKED], notes={NOTE: KadoNotFoundError("Path not found")})
    assert result.deleted == [NOTE]
    assert_reported(result)


def test_a_source_read_for_its_note_is_not_read_again(pass2, reads):  # noqa: F811
    result = pass2([item()], daily(), template=SUMMARY)
    assert result.deleted == [NOTE] and reads.count(NOTE) == 1


def test_a_source_that_stays_anyway_is_not_read(pass2, reads):  # noqa: F811
    assert pass2(skipped=[TICKED], baseline=None).deleted == [] and NOTE not in reads


def test_two_deletions_of_one_source_take_one_read(pass2, reads):  # noqa: F811
    pass2((), daily(), [TICKED])
    assert reads.count(NOTE) == 1


def test_a_kado_that_is_down_is_asked_once_and_keeps_all(pass2, reads, monkeypatch):  # noqa: F811
    monkeypatch.setattr(p2.source_baselines, "lookup", lambda *_args: "a" * 64)
    other = {**TICKED, "id": "S03", "source_path": "Walk", "item_key": WALK}
    result = pass2(skipped=[TICKED, other], note=KadoConnectionError("down"), notes={WALK: KadoConnectionError("down")})
    assert result.deleted == [] and len(reads) == 1
    assert_reported(result, ("Sleep", UNSEEN), ("Walk", UNSEEN))


def test_without_a_client_nothing_is_deleted_and_the_run_goes_on(pass2, monkeypatch):  # noqa: F811
    def no_client(*_args):
        raise p2.ir.KadoError("KADO_URL is not set")

    monkeypatch.setattr(p2.FakeKado, "__init__", no_client)
    result = pass2(skipped=[TICKED])
    assert result.deleted == []
    assert_reported(result, ("Sleep", UNSEEN))
