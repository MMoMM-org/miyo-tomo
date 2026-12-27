#!/usr/bin/env python3
# version: 0.1.0
"""test_052_review_block_edited.py — /review asks before it replaces an edited block (spec 052 T2.5).

PRD F3-AC3, F3-AC4; SDD ADR-9. The end-to-end cases run the review scripts and the reference applier of
tests/e2e_046_sections_walk.py, so a block is compared as it really lands in the note. A mutation falsifies:

- unknown treated as unedited: `test_an_unknown_block_stops_with_the_same_question`;
- the log written before the delivery ran to its end: `test_a_stopped_delivery_remembers_nothing_and_its_resume_does`;
- `keep` dropping the other sections: `test_keep_leaves_one_block_and_the_other_sections_go_on`;
- lines remembered other than they land: `test_an_unedited_block_is_replaced_without_a_question`.

All data is synthetic; every file goes to tmp_path.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TESTS_DIR))

from e2e_046_sections_walk import blocks  # noqa: E402
from e2e_052_block_walk import K, LOG, BlockWalk, modes, stops  # noqa: E402
from review_e2e_walk import INBOX  # noqa: E402
from review_skill_helpers import _section  # noqa: E402
from lib import review_actions as ra  # noqa: E402
from lib import review_block_edits as rbe  # noqa: E402
from lib import review_section_plan as rsp  # noqa: E402
from lib import review_section_report as rsr  # noqa: E402
from lib.kado_client import KadoError  # noqa: E402

SET_MD = f"{INBOX}{K.stem}_instructions.md"
KEYS = ["s1", "s2", "s3"]
REVIEW = "tomo-review"


@pytest.fixture
def walk(tmp_path, monkeypatch, capsys, request):
    w = BlockWalk(tmp_path, monkeypatch, capsys, request.node.nodeid)
    w.setup_mapped(K)
    yield w
    assert [p for p in w.vault.recorded if not p.startswith(INBOX)] == [], "Tomo wrote outside the inbox"


STOP = ("block-edited", "edited", ["keep", "replace"])
UNKNOWN = ("block-edited", "unknown", ["keep", "replace"])
EDIT = ("- Wins item v1", "- Wins item v1, and more of my own")


# ── no question about Tomo's own text ──────────────────────────────────────────────────────


@pytest.mark.parametrize("shape", ["lf", "no-final-newline", "text-below", "new-note"])
def test_an_unedited_block_is_replaced_without_a_question(walk: BlockWalk, shape: str):
    """Every way a block gets into a note: inserted, replaced and part of a new note. A lasting difference
    between what is remembered and what lands would ask on every second run."""
    if shape == "new-note":
        del walk.vault.files[K.target]
    else:
        text = K.target_text
        text = {"lf": text, "no-final-newline": text.rstrip("\n"),
                "text-below": f"{text}\n\n## Later\n\n\nmore\n"}[shape]
        walk.edit_document(K.target, text)
    walk.landed("v1")
    if shape != "new-note":
        assert "Group item v1" in walk.note and set(blocks(walk.note)) == set(KEYS)
    for version in ("v2", "v3"):
        walk.review(version)
        out = walk.preview(K.stem)
        assert out["problems"] == [] and out["mode"] == "replace", (version, out)
        assert set(modes(out).values()) == {"replace"} and set(modes(out)) == set(KEYS)
        assert walk.deliver(K.stem)["status"] == "delivered"
        assert set(walk.hashi_apply(K.stem)) == {"applied"}
        assert f"Wins item {version}" in walk.note and f"Group item {version}" in walk.note


def test_a_set_the_user_never_applied_makes_no_edit(walk: BlockWalk):
    walk.landed("v1")
    walk.review("v2")
    assert walk.deliver(K.stem)["status"] == "delivered"          # never applied: the note still holds v1
    walk.user_deletes(K.set_json, SET_MD, K.doc)
    walk.root.joinpath("tomo-tmp", "review", K.stem, "meta.json").unlink()
    walk.review("v3")
    assert walk.preview(K.stem)["problems"] == []


def test_carriage_returns_are_no_edit(tmp_path):
    """Hashi gives the lines it writes into a CRLF note a carriage return."""
    from lib import review_block_log as rbl
    log = tmp_path / "log.json"
    rbl.remember(log, "n.md", BLOCK[0], ["- old"])
    row = {"id": "s1", "heading": "A", "level": 2, "parent": None, "occurrence": 1, "placement": "under"}
    note = "## A\n" + "".join(f"{line}\r\n" for line in BLOCK)
    assert rsp.plan_section(row, note, "W", [{"text": "new"}], edited=rbe.checker(log, "n.md")).mode == "replace"


def test_blank_lines_below_tomo_review_are_no_edit(walk: BlockWalk):
    walk.landed("v1")
    walk.user_edits("\n## In my own words", "\n\n\n## In my own words")
    walk.review("v2")
    out = walk.preview(K.stem)
    assert out["problems"] == [], (stops(out), walk.note)


# ── an edited block ────────────────────────────────────────────────────────────────────────


def test_an_edited_block_stops_before_anything_is_written(walk: BlockWalk):
    walk.landed("v1")
    walk.user_edits(*EDIT)
    walk.review("v2")
    out = walk.preview(K.stem)
    assert out["problems"] == ["block-edited"] and stops(out) == {"s1": STOP}, out
    before, log = dict(walk.vault.files), walk.log()
    out = walk.deliver(K.stem)
    assert out["status"] == "refused" and out["problems"] == ["block-edited"] and stops(out) == {"s1": STOP}, out
    assert walk.vault.files == before and walk.log() == log, "a refused delivery writes and remembers nothing"


def test_keep_leaves_one_block_and_the_other_sections_go_on(walk: BlockWalk):
    walk.landed("v1")
    walk.user_edits(*EDIT)
    walk.review("v2")
    flags = ("--section-choice", "s1=keep")
    out = walk.preview(K.stem, *flags)
    assert out["problems"] == [] and modes(out) == {"s1": "keep", "s2": "replace", "s3": "replace"}, out
    assert walk.deliver(K.stem, *flags)["status"] == "delivered"
    actions = walk.set_json(K.stem)["actions"]
    assert [(a["id"], a["action"]) for a in actions] == [
        ("I01", "replace_between_markers"), ("I02", "replace_between_markers"), ("I03", "replace_section")]
    assert not any("tomo:s1 " in a.get("start_marker", "") for a in actions), "a kept block gets no action"
    assert set(walk.hashi_apply(K.stem)) == {"applied"}
    assert EDIT[1] in walk.note and "Wins item v2" not in walk.note
    assert all(f"{name} item v2" in walk.note for name in ("Lessons", "Next", "Group"))
    walk.review("v3")
    assert stops(walk.preview(K.stem)) == {"s1": STOP}, "a kept block is still the user's"


def test_replace_replaces_the_edited_block_and_the_next_run_does_not_ask(walk: BlockWalk):
    walk.landed("v1")
    walk.user_edits(*EDIT)
    walk.landed("v2", "--section-choice", "s1=replace")
    assert "Wins item v2" in walk.note and "my own\n" not in walk.note.split("%% /tomo:s1")[0].split("%% tomo:s1")[1]
    walk.review("v3")
    assert walk.preview(K.stem)["problems"] == []


def test_an_edited_tomo_review_is_kept_or_replaced_like_a_section(walk: BlockWalk):
    walk.landed("v1")
    walk.user_edits("- Group item v1", "- Group item v1, commented")
    walk.review("v2")
    out = walk.preview(K.stem)
    assert out["problems"] == ["block-edited"] and stops(out) == {REVIEW: STOP}, out
    [entry] = [s for s in out["sections"] if s["key"] == REVIEW]
    assert "lines" not in entry and "Group item v2" in out["section_md"]
    flags = ("--section-choice", f"{REVIEW}=keep")
    out = walk.preview(K.stem, *flags)
    assert out["problems"] == [] and "review-section-kept" in out["notices"] and modes(out)[REVIEW] == "keep", out
    assert walk.deliver(K.stem, *flags)["status"] == "delivered"
    assert [a["action"] for a in walk.set_json(K.stem)["actions"]] == ["replace_between_markers"] * 3
    walk.hashi_apply(K.stem)
    assert "- Group item v1, commented" in walk.note and "Wins item v2" in walk.note
    walk.landed("v3", "--section-choice", f"{REVIEW}=replace")
    assert "commented" not in walk.note and "Group item v3" in walk.note


def test_several_edited_blocks_are_one_stop_each_in_one_answer(walk: BlockWalk):
    walk.landed("v1")
    walk.user_edits(*EDIT)
    walk.user_edits("- Group item v1", "- Group item v1, commented")
    walk.review("v2")
    out = walk.preview(K.stem)
    assert out["problems"] == ["block-edited"] and stops(out) == {"s1": STOP, REVIEW: STOP}, out
    out = walk.preview(K.stem, "--section-choice", "s1=keep", "--section-choice", f"{REVIEW}=replace")
    assert out["problems"] == [] and modes(out) == {"s1": "keep", "s2": "replace", "s3": "replace",
                                                    REVIEW: "replace"}, out


def test_every_block_kept_leaves_nothing_to_deliver(walk: BlockWalk):
    walk.landed("v1")
    LOG.unlink()
    walk.review("v2")
    flags = [f for key in (*KEYS, REVIEW) for f in ("--section-choice", f"{key}=keep")]
    out = walk.deliver(K.stem, *flags)
    assert out["status"] == "refused" and out["problems"] == ["nothing-to-deliver"], out
    assert walk.log() is None


# ── an unknown block ───────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("log", ["absent", "damaged"])
def test_an_unknown_block_stops_with_the_same_question(walk: BlockWalk, log: str):
    walk.landed("v1")
    LOG.unlink() if log == "absent" else LOG.write_text("{", encoding="utf-8")
    walk.review("v2")
    plan = walk.mods["review-instructions"].load_run(walk.mods["review-instructions"].build_parser().parse_args(
        ["preview", "--stem", K.stem]))
    walk.capsys.readouterr()                                       # a damaged log warns on stderr, by path only
    assert plan.problems == ["block-edited"]
    assert {p.key: (p.stop, p.edit_state) for p in plan.plan.parts} == {
        key: UNKNOWN[:2] for key in (*KEYS, REVIEW)}


def test_a_planner_without_a_checker_asks():
    note = "## A\n%% tomo:s1 W %%\n- x\n%% /tomo:s1 W %%\n"
    row = {"id": "s1", "heading": "A", "level": 2, "parent": None, "occurrence": 1, "placement": "under"}
    assert rsp.plan_section(row, note, "W", [{"text": "y"}]).edit_state == "unknown"


# ── what a delivery remembers ──────────────────────────────────────────────────────────────


def test_a_stopped_delivery_remembers_nothing_and_its_resume_does(walk: BlockWalk):
    walk.landed("v1")
    walk.user_edits(*EDIT)
    walk.review("v2")
    log = walk.log()
    for path in (K.set_json, K.doc):                               # the first step, then the last one
        method = "write_file" if path.endswith(".json") else "write_note"
        walk.vault.fail[(method, path)] = KadoError("503")
        out = walk.deliver(K.stem, *(("--section-choice", "s1=replace") if path == K.set_json else ()))
        assert out["status"] == "stopped" and walk.log() == log, (path, out)
        del walk.vault.fail[(method, path)]
    out = walk.deliver(K.stem)                                     # no flag: the stored payloads hold the answer
    assert out["status"] == "resumed", out
    assert "Wins item v2" in walk.set_json(K.stem)["actions"][0]["content"]
    hashes = walk.log()["targets"][K.target][f"%% tomo:s1 {K.period} %%"]
    assert len(hashes) == 2 and hashes[1:] == log["targets"][K.target][f"%% tomo:s1 {K.period} %%"]


def test_the_log_holds_paths_markers_and_hashes_only(walk: BlockWalk):
    walk.landed("v1")
    targets = walk.log()["targets"]
    assert set(targets) == {K.target}
    assert set(targets[K.target]) == {*(f"%% tomo:{key} {K.period} %%" for key in KEYS), f"%% tomo-review {K.period} %%"}
    assert "item" not in json.dumps(targets)


def test_the_log_lies_beside_the_config_folder():
    assert rbe.log_path("config/vault-config.yaml") == LOG
    assert rbe.log_path("/i/config/vault-config.yaml") == Path("/i/state/review-blocks.json")


# ── edited and moved ───────────────────────────────────────────────────────────────────────

BLOCK = ["%% tomo:s1 W %%", "- old", "%% /tomo:s1 W %%"]


def _plan(lines: list, state, choice=None):
    row = {"id": "s1", "heading": "A", "level": 2, "parent": None, "occurrence": 1, "placement": "under"}
    return rsp.plan_section(row, "\n".join(lines) + "\n", "W", [{"text": "new"}], choice=choice,
                            edited=lambda marker, found: state)


@pytest.mark.parametrize("lines", [["## A", "## B", *BLOCK], ["## B", *BLOCK]], ids=["moved", "heading-gone"])
@pytest.mark.parametrize("state", [True, None], ids=["edited", "unknown"])
def test_a_moved_edited_block_is_one_question(lines, state):
    p = _plan(lines, state)
    assert p.stop == "block-edited" and p.offers == ("keep", "replace")
    assert p.block_at == {"heading": "B", "level": 2} and p.scope is None
    assert _plan(lines, state, "confirm-moved").stop == "block-edited", "a confirmed place is not a consent to the edits"
    kept = _plan(lines, state, "keep")
    assert kept.mode == "keep" and kept.stop is None and kept.offers == () and kept.action("I01", "n.md") is None
    replaced = _plan(lines, state, "replace")
    assert replaced.action("I01", "n.md")["scope"] == {"heading": "B", "level": 2}
    assert replaced.notices == ["block-replaced", "block-moved-confirmed"]


@pytest.mark.parametrize("choice", ["keep", "replace"])
def test_an_edit_choice_does_not_answer_a_moved_block_that_is_unedited(choice):
    assert _plan(["## A", "## B", *BLOCK], False, choice).stop == "section-moved"
    assert _plan(["## B", *BLOCK], False, choice).stop == "section-missing"


def test_keep_for_a_block_that_is_unedited_again_is_not_taken():
    assert _plan(["## A", *BLOCK], False, "keep").mode == "replace"
    assert rsr.untaken([_plan(["## A", *BLOCK], False, "keep")], {"s1": "keep"}) == ["s1"]


# ── the flags and the skill ────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(("value", "code"), [(f"{REVIEW}=keep", None), (f"{REVIEW}=replace", None),
                                             (f"{REVIEW}=skip", 2), (f"{REVIEW}=review", 2)])
def test_tomo_review_takes_only_the_edit_choices(walk: BlockWalk, value, code):
    parse = walk.mods["review-instructions"].build_parser().parse_args
    argv = ["preview", "--stem", K.stem, "--section-choice", value]
    if code is None:
        key, _, choice = value.partition("=")
        assert parse(argv).choices == {key: choice}
        return
    with pytest.raises(SystemExit) as stop:
        parse(argv)
    assert stop.value.code == code


PINS = (
    "- for `edit_state` `edited`: the user changed Tomo's earlier block since it was delivered, and "
    "replacing it discards these changes",
    "- for `edit_state` `unknown`: Tomo has no record of this block and cannot tell whether the user "
    "changed it, and replacing it discards any changes",
    "- for `block-edited` with `block_at`: the block sits under `block_at.heading`, and `replace` replaces it there",
    "`keep` leaves the block as it is and its new items do not land, `replace` puts the new text in its place",
    "`block-edited`, `items-without-place` or `landing-off-limits` with no other problem in `problems` →",
    "- for `items-without-place`: the items of these sections were to go into the \"Tomo Review\" section, which was to "
    "stay as it is, so they have no place; either `skip` for every such section, or `replace` for the \"Tomo Review\" "
    "section",
    "- the section `<section heading>` (step 5) of its `key`; the `key` `tomo-review` is named \"Tomo Review\"",
    "- its `placement`; the `key` `tomo-review` has none",
    "and the section choice flags of the last `preview` for every section not listed,",
    "For `mode` `keep` or `skip`, say that these lines do not land.",
    "With an entry of `key` `tomo-review` and `mode` `keep` in `sections`, say that the items in `section_md` do not land.",
    "The entry with `key` `tomo-review` is the \"Tomo Review\" section itself: name it so, with its `mode` only.",
    "With `review-section-kept` in `notices` or a `stop` in the entry `tomo-review`, leave this line out.",
    "- `nothing-to-deliver` beside `choice-invalid` → only the line of `choice-invalid` applies.",
    "- `nothing-to-deliver` after a rerun with section choices → say that every section was kept or left out, so nothing "
    "is delivered, and that the document stays open; stop.",
)


@pytest.mark.parametrize("pin", PINS)
def test_the_skill_says_it_exactly_once(pin):
    assert _section("7. Preview").count(pin) == 1


def test_the_names_in_the_skill_are_the_scripts():
    """Each sentence is built from the scripts' names and read in the skill, so a rename on either side fails."""
    skill, stop = _section("7. Preview"), rsp.STOPS
    states = [_plan(["## A", *BLOCK], state).edit_state for state in (True, None)]
    for sentence in (
        f"`{stop[rsp.EDITED]}`, `{stop[rsp.NO_PLACE]}` or `{stop[rsp.OFF_LIMITS_LANDING]}` with no other problem",
        f"- for `edit_state` `{states[0]}`: the user changed", f"- for `edit_state` `{states[1]}`: Tomo has no record",
        f"- for `{stop[rsp.EDITED]}` with `block_at`:", f"- for `{stop[rsp.NO_PLACE]}`: the items",
        f"either `{rsp.SKIP}` for every such section, or `{rsp.REPLACE}` for the",
        f"`{rsp.KEEP}` leaves the block as it is", f"`{rsp.REPLACE}` puts the new text",
        f"the `key` `{rsp.REVIEW_KEY}` is named", f"the `key` `{rsp.REVIEW_KEY}` has none",
        f"The entry with `key` `{rsp.REVIEW_KEY}` is", f"a `stop` in the entry `{rsp.REVIEW_KEY}`",
        f"entry of `key` `{rsp.REVIEW_KEY}` and `mode` `{rsp.KEEP}`", f"For `mode` `{rsp.KEEP}` or `{rsp.SKIP}`, say",
        f"With `{rsp.REVIEW_SECTION_KEPT}` in `notices`", f"- `{rsp.REVIEW_SECTION_KEPT}` →",
        f"- `{ra.NOTHING_TO_DELIVER}` beside `{rsr.CHOICE_INVALID}` → only the line of `{rsr.CHOICE_INVALID}`",
    ):
        assert skill.count(sentence) == 1, sentence
    [entry] = rsr.report([_plan(["## B", *BLOCK], True)], lines=False)
    assert {"stop", "edit_state", "block_at", "choices", "key", "placement", "mode"} <= set(entry)
