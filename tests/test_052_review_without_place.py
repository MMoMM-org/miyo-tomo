#!/usr/bin/env python3
# version: 0.1.0
"""test_052_review_without_place.py — an edited "Tomo Review" and the items meant for it (spec 052 T2.5, ADR-9).

An approved item is never left out without the user being told. The end-to-end cases run the review scripts and
the reference applier of tests/e2e_046_sections_walk.py. A mutation falsifies:

- `keep` for "Tomo Review" while another section's items go there: `test_items_sent_to_a_kept_tomo_review_stop`;
- that stop having no way out: `test_the_stop_ends_with_either_answer`;
- the text a kept "Tomo Review" does not get missing in the preview: `test_items_that_go_there_by_default_are_shown_as_left_out`;
- "Tomo Review" replaced unasked in a setup without mapped sections: `test_an_edited_tomo_review_without_mapping`;
- the answer for a "Tomo Review" that gets nothing refused:
  `test_the_stop_ends_also_when_nothing_is_left_for_tomo_review`;
- that answer written into the record: `test_an_answer_that_decides_nothing_does_not_refuse_the_resume`.

tests/test_052_review_answers.py follows every offered answer through the planner.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest
import yaml

TESTS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TESTS_DIR))

from e2e_052_block_walk import K, LOG, BlockWalk, modes, stops  # noqa: E402
from review_e2e_walk import INBOX  # noqa: E402
from lib import review_actions as ra  # noqa: E402
from lib import review_block_edits as rbe  # noqa: E402
from lib import review_delivery as rdl  # noqa: E402
from lib import review_section_plan as rsp  # noqa: E402
from lib.kado_client import KadoError  # noqa: E402

REVIEW = "tomo-review"
EDITED = ("block-edited", "edited", ["keep", "replace"])
NO_PLACE = "items-without-place"


@pytest.fixture
def bare(tmp_path, monkeypatch, capsys, request):
    w = BlockWalk(tmp_path, monkeypatch, capsys, request.node.nodeid)
    yield w
    assert [p for p in w.vault.recorded if not p.startswith(INBOX)] == [], "Tomo wrote outside the inbox"


def choose(**choices: str) -> tuple:
    return tuple(f for key, choice in choices.items()
                 for f in ("--section-choice", f"{key.replace('_', '-')}={choice}"))


def drop_section(walk: BlockWalk, heading: str, key: str) -> None:
    """The user removes a heading and Tomo's block of it."""
    text = re.sub(rf"(?ms)^%% tomo:{key} .*?^%% /tomo:{key} [^\n]*\n\n?", "", walk.note)
    text = re.sub(rf"(?m)^## {heading}\n", "", text)
    assert f"tomo:{key} " not in text and f"## {heading}\n" not in text, text
    walk.edit_document(K.target, text)


@pytest.fixture
def homeless(bare):
    """Wins and Next are gone from the note, "Tomo Review" is edited; v2 waits approved."""
    bare.setup_mapped(K)
    bare.landed("v1")
    drop_section(bare, "Wins", "s1")
    drop_section(bare, "Next", "s3")
    bare.user_edits("- Group item v1", "- Group item v1, commented")
    bare.review("v2")
    return bare


# ── items without a place ──────────────────────────────────────────────────────────────────


def test_items_sent_to_a_kept_tomo_review_stop(homeless: BlockWalk):
    flags = choose(s1="review", s3="review", tomo_review="keep")
    out = homeless.preview(K.stem, *flags)
    assert out["problems"] == [NO_PLACE] and "review-section-kept" not in out["notices"], out
    assert stops(out) == {"s1": (NO_PLACE, None, ["skip", "review"]), "s3": (NO_PLACE, None, ["skip", "review"]),
                          REVIEW: (NO_PLACE, "edited", ["keep", "replace"])}
    assert "choices_invalid" not in out and "Wins item v2" in out["section_md"]
    before = dict(homeless.vault.files)
    out = homeless.deliver(K.stem, *flags)
    assert out["status"] == "refused" and out["problems"] == [NO_PLACE], out
    assert homeless.vault.files == before


def test_before_tomo_review_is_answered_only_its_own_question_is_open(homeless: BlockWalk):
    out = homeless.preview(K.stem, *choose(s1="review", s3="review"))
    assert out["problems"] == ["block-edited"] and stops(out) == {REVIEW: EDITED}, out


def test_only_the_sections_whose_items_have_no_place_are_named(homeless: BlockWalk):
    out = homeless.preview(K.stem, *choose(s1="skip", s3="review", tomo_review="keep"))
    assert set(stops(out)) == {"s3", REVIEW} and modes(out)["s1"] == "skip", out


def test_other_stops_are_named_beside_it(homeless: BlockWalk):
    homeless.user_edits("- Lessons item v1", "- Lessons item v1, mine")
    out = homeless.preview(K.stem, *choose(s1="review", s3="skip", tomo_review="keep"))
    assert sorted(out["problems"]) == ["block-edited", NO_PLACE] and set(stops(out)) == {"s1", "s2", REVIEW}, out


@pytest.mark.parametrize("answer", ["leave-out", "replace"])
def test_the_stop_ends_with_either_answer(homeless: BlockWalk, answer: str):
    flags = {"leave-out": choose(s1="skip", s3="skip", tomo_review="keep"),
             "replace": choose(s1="review", s3="review", tomo_review="replace")}[answer]
    out = homeless.preview(K.stem, *flags)
    assert out["problems"] == [] and stops(out) == {}, out
    assert homeless.deliver(K.stem, *flags)["status"] == "delivered"
    assert set(homeless.hashi_apply(K.stem)) == {"applied"} and "Lessons item v2" in homeless.note
    landed = {name: f"{name} item v2" in homeless.note for name in ("Wins", "Next", "Group")}
    assert set(landed.values()) == {answer == "replace"}, landed
    assert ("commented" in homeless.note) == (answer == "leave-out")


@pytest.fixture
def nothing_else(homeless):
    """`homeless` with every group item unticked: only what the user sends to "Tomo Review" is meant for it."""
    sections, divider, groups = homeless.doc(K.doc).partition("## Tomo Review %%review%%")
    assert "- [x] Group item v2" in groups
    homeless.edit_document(K.doc, sections + divider + groups.replace("- [x] ", "- [ ] "))
    return homeless


@pytest.mark.parametrize("answer", ["keep", "replace"])
def test_the_stop_ends_also_when_nothing_is_left_for_tomo_review(nothing_else: BlockWalk, answer: str):
    """`skip` for the section leaves "Tomo Review" without items, so its own answer decides nothing any more."""
    asked = nothing_else.preview(K.stem, *choose(s1="skip", s3="review", tomo_review="keep"))
    assert set(stops(asked)) == {"s3", REVIEW} and asked["problems"] == [NO_PLACE], asked
    flags = choose(s1="skip", s3="skip", tomo_review=answer)
    out = nothing_else.preview(K.stem, *flags)
    assert out["problems"] == [] and "choices_invalid" not in out, out
    assert "review-section-kept" in out["notices"] and out["section_md"] == "", out
    assert modes(out) == {"s1": "skip", "s2": "replace", "s3": "skip"}, "no entry for a section that gets nothing"
    assert nothing_else.deliver(K.stem, *flags)["status"] == "delivered"
    assert [a["action"] for a in nothing_else.set_json(K.stem)["actions"]] == ["replace_between_markers"]
    assert set(nothing_else.hashi_apply(K.stem)) == {"applied"}
    assert "- Group item v1, commented" in nothing_else.note and "Lessons item v2" in nothing_else.note


@pytest.mark.parametrize("answer", ["keep", "replace"])
def test_with_every_section_kept_or_left_out_there_is_nothing_to_deliver(nothing_else: BlockWalk, answer: str):
    """The skill then says that every section was kept or left out, so no name beside it may say otherwise."""
    nothing_else.user_edits("- Lessons item v1", "- Lessons item v1, mine")
    flags = choose(s1="skip", s2="keep", s3="skip", tomo_review=answer)
    for out in (nothing_else.preview(K.stem, *flags), nothing_else.deliver(K.stem, *flags)):
        assert out["problems"] == ["nothing-to-deliver"] and "choices_invalid" not in out, out
        assert modes(out) == {"s1": "skip", "s2": "keep", "s3": "skip"}, out
    assert "commented" in nothing_else.note and "Lessons item v1, mine" in nothing_else.note


def test_a_stopped_delivery_resumes_with_the_items_left_out(homeless: BlockWalk):
    path = f"{INBOX}{K.stem}_instructions.md"
    homeless.vault.fail[("write_note", path)] = KadoError("503")
    out = homeless.deliver(K.stem, *choose(s1="skip", s3="skip", tomo_review="keep"))
    assert out["status"] == "stopped", out
    actions = homeless.set_json(K.stem)["actions"]
    del homeless.vault.fail[("write_note", path)]
    assert homeless.deliver(K.stem)["status"] == "resumed"
    assert homeless.set_json(K.stem)["actions"] == actions
    assert [a["action"] for a in actions] == ["replace_between_markers"]


@pytest.mark.parametrize("again", [{"tomo_review": "keep"}, {}], ids=["the-other-answer", "not-asked"])
def test_an_answer_that_decides_nothing_does_not_refuse_the_resume(nothing_else: BlockWalk, again: dict):
    """Without the stored payloads the plan is built again and compared with the record: the set stays the same."""
    path = f"{INBOX}{K.stem}_instructions.md"
    nothing_else.vault.fail[("write_note", path)] = KadoError("503")
    out = nothing_else.deliver(K.stem, *choose(s1="skip", s3="skip", tomo_review="replace"))
    assert out["status"] == "stopped", out
    del nothing_else.vault.fail[("write_note", path)]
    (nothing_else.stage(K.stem) / "payloads.json").unlink()
    out = nothing_else.deliver(K.stem, *choose(s1="skip", s3="skip", **again))
    assert out["status"] == "resumed", out


def test_a_routed_section_that_holds_nothing_does_not_stop():
    empty = rsp.SectionPlan("s1", rsp.REVIEW, "a", "b")
    review = rsp.SectionPlan(REVIEW, rsp.KEEP, "a", "", lines=["x"])
    rsp.stop_without_place([empty], review)
    assert (empty.mode, review.mode) == (rsp.REVIEW, rsp.KEEP)


def test_items_that_go_there_by_default_are_shown_as_left_out(bare: BlockWalk):
    """An analysis row and the groups have no choice of their own: `keep` leaves them out, and the preview says so
    with the text itself."""
    bare.setup_mapped(K)
    path = Path("config") / "vault-config.yaml"
    config = yaml.safe_load(path.read_text(encoding="utf-8"))
    [row] = [s for s in config["review"]["weekly"]["sections"][K.template] if s["heading"] == "Lessons"]
    row["placement"] = "review"                 # the setup offers it only for a heading a query fills
    path.write_text(yaml.safe_dump(config), encoding="utf-8")
    bare.landed("v1")
    assert "Lessons item v1" in bare.note.split("## Tomo Review")[1]
    bare.user_edits("- Group item v1", "- Group item v1, commented")
    bare.review("v2")
    assert stops(bare.preview(K.stem)) == {REVIEW: EDITED}
    out = bare.preview(K.stem, *choose(tomo_review="keep"))
    assert out["problems"] == [] and "review-section-kept" in out["notices"], out
    assert modes(out)[REVIEW] == "keep"
    assert "Lessons item v2" in out["section_md"] and "Group item v2" in out["section_md"]


def test_choices_after_everything_was_unticked_are_named_as_invalid_too(homeless: BlockWalk):
    """`nothing-to-deliver` means "every section was kept or left out" only without `choice-invalid` beside it."""
    homeless.edit_document(K.doc, re.sub(r"(?m)^(\s*)- \[x\] (?!Approved)", r"\1- [ ] ", homeless.doc(K.doc)))
    out = homeless.preview(K.stem, *choose(s1="review", tomo_review="keep"))
    assert out["problems"] == ["nothing-to-deliver", "choice-invalid"], out


def test_the_user_page_says_tomo_asks_before_it_replaces_the_review_section():
    page = (TESTS_DIR.parent / "docs" / "workflows" / "review.md").read_text(encoding="utf-8")
    [line] = [ln for ln in page.split("\n") if ln.startswith("- When the note already holds Tomo's review section")]
    assert "asks first" in line and "you edited" in line and "cannot tell" in line and "not added to" in line


# ── the setup without mapped sections ──────────────────────────────────────────────────────


@pytest.fixture
def plain(bare):
    bare.mapped = False
    bare.setup(K.kind, sections=[])
    bare.landed("v1")
    assert "%% tomo:" not in bare.note and "Group item v1" in bare.note
    return bare


def test_an_unedited_tomo_review_without_mapping_is_replaced(plain: BlockWalk):
    plain.review("v2")
    out = plain.preview(K.stem)
    assert out["problems"] == [] and out["mode"] == "replace" and "sections" not in out, out


def test_an_edited_tomo_review_without_mapping(plain: BlockWalk):
    plain.user_edits("- Group item v1", "- Group item v1, commented")
    plain.review("v2")
    for out in (plain.preview(K.stem), plain.deliver(K.stem)):
        assert out["problems"] == ["block-edited"] and stops(out) == {REVIEW: EDITED}, out
    out = plain.deliver(K.stem, *choose(tomo_review="keep"))
    assert out["status"] == "refused" and out["problems"] == ["nothing-to-deliver"], out
    assert K.set_json not in plain.vault.files or all(a.get("applied") for a in plain.set_json(K.stem)["actions"])
    assert "commented" in plain.note
    assert plain.deliver(K.stem, *choose(tomo_review="replace"))["status"] == "delivered"
    [action] = plain.set_json(K.stem)["actions"]
    assert action["action"] == "replace_section" and "Group item v2" in action["content"]


def test_an_unknown_tomo_review_without_mapping_stops_too(plain: BlockWalk):
    LOG.unlink()
    plain.review("v2")
    plan = plain.mods["review-instructions"].load_run(
        plain.mods["review-instructions"].build_parser().parse_args(["preview", "--stem", K.stem])).plan
    assert [(p.key, p.stop, p.edit_state) for p in plan.parts] == [(REVIEW, "block-edited", "unknown")]


# ── the record of a begun delivery ─────────────────────────────────────────────────────────


def _plan(mode: str | None) -> ra.ReviewPlan:
    part = None if mode is None else rsp.SectionPlan(REVIEW, mode, "a", "", lines=["x"])
    return ra.ReviewPlan("replace", K.target, False, [], {"anchor": None, "placement": "replace", "level": 2},
                         review_part=part)


def test_the_record_holds_the_answer_for_tomo_review():
    record = rdl.plan_record(_plan("replace"), None, False, True)
    assert [(s["key"], s["mode"]) for s in record["sections"]] == [(REVIEW, "replace")]
    assert record["choices_given"] is True, "a resume without the stored payloads asks for the choices again"
    assert rdl.replan_differs(_plan("replace"), record) is False
    assert rdl.replan_differs(_plan("keep"), record) is True
    assert "sections" not in rdl.plan_record(_plan(None), None, False, False)


# ── what counts as a block ─────────────────────────────────────────────────────────────────

START, END, PART = "%% tomo:s1 W %%", "%% /tomo:s1 W %%", "%% tomo-review W %%"


@pytest.mark.parametrize(("lines", "found"), [
    ([START, "- a", END], [(START, ["- a"])]),
    ([START + "  ", "- a", END + " "], [(START, ["- a"])]),
    (["```", START, "- a", END, "```"], []),
    (["```", PART, "```"], []),
    ([START, "- a"], []),
    ([END, "- a", START], []),
    (["- a", PART, "- b"], []),
    (["## T", PART, "- b", "", "## U", "- c"], [(PART, [PART, "- b"])]),
], ids=["pair", "blanks-after", "fenced", "fenced-review", "no-end", "end-first", "no-heading", "review"])
def test_blocks_in_a_text(lines, found):
    assert list(rbe.blocks_in("\n".join(lines) + "\n")) == found
