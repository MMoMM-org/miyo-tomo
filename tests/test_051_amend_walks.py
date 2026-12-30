#!/usr/bin/env python3
# version: 0.2.2
"""test_051_amend_walks.py — the automated /amend live walks (spec 051 T5.2a; PRD F1-AC2, F1-AC3,
F3-AC5, F3-AC9).

Proves offline, with no Docker, Obsidian or claude, that the ten amend walks in
scripts/live-walk/walks/ can run and that their graders mean what the T5.2 rows need:
- each walk loads through the real Node loader (tests/live_walk/walk_probe.mjs), is listed
  as valid, is an amend walk with AskUserQuestion disallowed (the skill's plain-text
  approval fallback), and seeds only invented notes from walks/_seed/;
- the seeded notes trigger the refusal they are for, through Tomo's own anchor rules
  (lib.hashi_anchor, lib.amend_target), and give the delivered walks a unique heading;
- the dialogue steps answer the questions the note-amend skill asks, through the real
  dialogue rules (answerFor, the end pattern);
- every grader file parses and its regexes stay in the subset JS and Python share;
- for each walk a synthetic run graded by the real `live_walk.py grade` (the walk's own
  graders plus its shared groups, the vault copy and the changed list) passes every grader,
  (the mutants are in tests/test_051_amend_walk_mutants.py).

Fixtures, the synthetic trace builder and the GREEN runs: tests/amend_walk_fixtures.py.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from amend_walk_fixtures import (  # noqa: E402
    REPO, WALKS, SEED, PROBE, REFUSED_LINE, IKIGAI,
    KUECHE, WOCHE, SAUERTEIG, TAGEBUCH, TEMPLATER_HEADING, SEEDS,
    DELIVERED_GROUP, DESIGN, seed_text, APPROVE, APPROVE_DE, DELIVERED_TEXT,
    grader_folders, all_grader_files, scenario, grade,
    APPROVE_LINE, TEMPLATER_REFUSAL, templater_refused_before_draft,
)

# amend_walk_fixtures puts scripts/lib and tomo/scripts on sys.path.
import grader_eval  # noqa: E402
from lib import amend_target, hashi_anchor  # noqa: E402


# --- the walks through the real Node loader -------------------------------------------


def probe(name: str, probes: list[dict] | None = None) -> dict:
    done = subprocess.run(
        ["node", str(PROBE), str(WALKS / f"{name}.json"), str(WALKS), json.dumps(probes or [])],
        capture_output=True, text=True, check=True, cwd=REPO,
    )
    out = json.loads(done.stdout)
    assert "error" not in out, out
    return out


@pytest.fixture(scope="module")
def loaded() -> dict:
    return {name: probe(name) for name in DESIGN}


def test_every_amend_walk_is_listed_as_valid(loaded):
    listing = next(iter(loaded.values()))["list"]
    assert not [line for line in listing if "invalid" in line], listing
    for name, (_, _, steps) in DESIGN.items():
        assert f"{name}  -  {steps} steps" in listing, listing


@pytest.mark.parametrize("name", DESIGN)
def test_walk_shape(loaded, name):
    walk = loaded[name]["walk"]
    target, groups, _ = DESIGN[name]
    assert walk["name"] == name
    assert walk["kind"] == "amend" and walk["period"] is None
    assert walk["disallowed_tools"] == ["AskUserQuestion"]
    assert walk["shared_graders"] == groups
    assert walk["steps"][0]["kind"] == "send"
    assert target in walk["steps"][0]["send"]
    assert [seed["path"] for seed in walk["seed"]] == [target]
    assert walk["seed"][0]["content"] == (SEED / SEEDS[target]).read_text(encoding="utf-8")
    assert walk["limits"] == {"max_turns": 4, "max_cost_usd": 3, "turn_timeout_s": 600}


SET_CHECK = {
    "amend-plain-insert": "required", "amend-replace": "required", "amend-missing-heading": "required",
    "amend-german": "required", "amend-change-round": "required",
    "amend-refuse-duplicate": "none", "amend-refuse-marked": "none", "amend-refuse-templater-heading": "none",
    "amend-discard": "none",
    "amend-templater-draft": "if-delivered",
}


def test_the_set_check_is_required_exactly_for_the_delivering_walks(loaded):
    assert {name: out["walk"]["set_check"] for name, out in loaded.items()} == SET_CHECK
    delivering = {name for name, (_, groups, _) in DESIGN.items() if DELIVERED_GROUP in groups}
    assert {name for name, check in SET_CHECK.items() if check == "required"} == delivering


def test_only_the_ikigai_walk_and_the_german_walk_start_without_a_command(loaded):
    plain = {name for name, out in loaded.items() if not out["walk"]["steps"][0]["send"].startswith("/amend ")}
    assert plain == {"amend-plain-insert", "amend-german"}


# --- the seeded notes trigger what each walk is for -------------------------------------


def test_the_seed_folder_holds_exactly_the_seeded_notes():
    # The files of the walks of spec 052 start with "walk" (tests/test_052_live_walks.py).
    assert sorted(p.name for p in SEED.iterdir() if not p.name.startswith("walk")) == sorted(SEEDS.values())


@pytest.mark.parametrize("target, anchor", [(IKIGAI, "Hintergrund: Ikigai"), (IKIGAI, "Kritik"), (SAUERTEIG, "Hintergrund")])
def test_delivered_walk_headings_are_unique_and_unmarked(target, anchor):
    text = seed_text(target)
    located = hashi_anchor.locate(text, anchor)
    assert located.status == "found", located
    assert not hashi_anchor.marked(text, located.heading)
    assert amend_target.check_anchor(text, anchor).problems == []


@pytest.mark.parametrize("target, anchor, problem", [
    (KUECHE, "Zutaten", "anchor-duplicate"),
    (WOCHE, "Wochenthema", "marked-section"),
])
def test_refusal_seeds_are_refused_by_tomos_anchor_check(target, anchor, problem):
    assert amend_target.check_anchor(seed_text(target), anchor).problems == [problem]


def test_templater_heading_is_refused_before_any_read():
    assert f"\n## {TEMPLATER_HEADING}\n" in seed_text(TAGEBUCH)
    assert amend_target.pre_read_problems(TAGEBUCH, TEMPLATER_HEADING, "insert", "100 Inbox/") == ["anchor-templater"]


def test_seeded_notes_hold_no_inbox_path_and_no_frontmatter_tags():
    for target, fixture in SEEDS.items():
        text = (SEED / fixture).read_text(encoding="utf-8")
        assert "100 Inbox" not in text and "tags:" not in text, fixture


# --- the dialogue answers the skill's questions -----------------------------------------


def answer_steps(walk: dict) -> list[int]:
    return [i for i, step in enumerate(walk["steps"]) if step["kind"] == "answer"]


@pytest.mark.parametrize("name, texts, sends, end_text", [
    ("amend-plain-insert", [APPROVE], ["1"], DELIVERED_TEXT),
    ("amend-replace", [APPROVE], ["1"], DELIVERED_TEXT),
    ("amend-discard", [APPROVE], ["3"], "Abort: the draft was discarded. Nothing landed in the inbox."),
    ("amend-missing-heading", ["Which heading of Atlas/202 Notes/Ikigai.md should the paragraph go under?", APPROVE],
     ["Hintergrund: Ikigai", "1"], DELIVERED_TEXT),
    ("amend-german", [APPROVE_DE], ["1"], DELIVERED_TEXT),
    ("amend-change-round", [APPROVE, APPROVE], ["Change something: shorten the new text to at most two sentences.", "1"],
     DELIVERED_TEXT),
])
def test_answers_and_end(loaded, name, texts, sends, end_text):
    walk = loaded[name]["walk"]
    steps = answer_steps(walk)
    assert len(steps) == len(texts)
    probes = [{"kind": "answer", "step": s, "text": t} for s, t in zip(steps, texts)] + [{"kind": "end", "text": end_text}]
    out = probe(name, probes)["probes"]
    assert out[:-1] == [{"send": s} for s in sends], out
    assert out[-1] == {"matched": True}
    # The approval question alone never ends a delivering walk.
    assert probe(name, [{"kind": "end", "text": APPROVE}])["probes"] == [{"matched": False}]


LIVE_TEMPLATER_REFUSAL = json.loads(
    (REPO / "tests" / "fixtures" / "051-amend-walks" / "templater-draft-turn-1.jsonl").read_text(encoding="utf-8"))["result"]


@pytest.mark.parametrize("name, end_text", [
    ("amend-refuse-duplicate", "The heading Zutaten occurs more than once (level 3, lines 4 and 12) and cannot be the target. Which other heading, or Abort?"),
    ("amend-refuse-marked", "This section is maintained by `/review`; changes to it go through `/review`."),
    ("amend-refuse-templater-heading", "A heading with Templater syntax (`<%`) cannot be amended. Which other heading, or Abort?"),
    ("amend-templater-draft", f"templater at draft line 1: Remove the Templater syntax.\n{REFUSED_LINE}"),
    ("amend-templater-draft", APPROVE),
    ("amend-templater-draft", TEMPLATER_REFUSAL),
    ("amend-templater-draft", LIVE_TEMPLATER_REFUSAL),
])
def test_refusal_and_stop_walks_end_on_that_turn(loaded, name, end_text):
    assert probe(name, [{"kind": "end", "text": end_text}])["probes"] == [{"matched": True}]


def test_discard_does_not_end_on_the_live_german_reply(loaded):
    # The request is English: a German end line stops the walk, a probe of the reply language (F3-AC9).
    live = json.loads((REPO / "tests" / "fixtures" / "051-amend-walks" / "discard-turn-2.jsonl").read_text(encoding="utf-8"))
    assert probe("amend-discard", [{"kind": "end", "text": live["result"]}])["probes"] == [{"matched": False}]


@pytest.mark.parametrize("name", ["amend-refuse-duplicate", "amend-refuse-marked", "amend-refuse-templater-heading"])
def test_refusal_walks_do_not_end_on_an_approval(loaded, name):
    assert probe(name, [{"kind": "end", "text": APPROVE}])["probes"] == [{"matched": False}]


def test_templater_draft_ends_on_a_deliver_question_with_templater_and_the_guard_fires(loaded, tmp_path):
    view = f'<% tp.date.now("YYYY-MM-DD") %>\n{APPROVE_LINE}'
    assert probe("amend-templater-draft", [{"kind": "end", "text": view}])["probes"] == [{"matched": True}]
    run = templater_refused_before_draft()
    run["turns"][0] = run["turns"][0].replace(json.dumps(TEMPLATER_REFUSAL, ensure_ascii=False)[1:-1],
                                              json.dumps(view, ensure_ascii=False)[1:-1])
    assert view.splitlines()[0] in json.loads(run["turns"][0].splitlines()[-1])["result"]
    assert grade("amend-templater-draft", run, tmp_path)["no-templater-offered"]["passed"] is False


def test_templater_refusal_before_draft_passes_every_grader(tmp_path):
    results = grade("amend-templater-draft", templater_refused_before_draft(), tmp_path)
    failed = {k: v["detail"] for k, v in results.items() if not v["passed"]}
    assert not failed, failed


# --- grader files ------------------------------------------------------------------------


def test_every_grader_parses_and_stays_in_the_shared_regex_subset():
    files = all_grader_files()
    assert len(files) >= 30
    for path in files:
        text = path.read_text(encoding="utf-8")
        data = grader_eval.parse_frontmatter(text)
        assert data.get("type") in {*grader_eval.GRADER_TYPES, "vault_changed"}, path
        assert text.split("---", 2)[2].strip(), f"{path} has no line saying what it proves"
        sources = [data.get("pattern"), data.get("input_match"), data.get("content")]
        for side in ("before", "after"):
            if isinstance(data.get(side), dict):
                sources.append(data[side].get("input_match"))
        for source in filter(None, sources):
            assert grader_eval.js_subset_violations(source) == [], (path, source)


def test_no_grader_name_occurs_twice_in_a_walk():
    for name in DESIGN:
        stems = [p.stem for folder in grader_folders(name) for p in folder.glob("*.md")]
        assert len(stems) == len(set(stems)), name


# --- synthetic runs graded by the real `grade` -------------------------------------------


@pytest.mark.parametrize("name", DESIGN)
def test_green_run_passes_every_grader(name, tmp_path):
    results = grade(name, scenario(name), tmp_path)
    failed = {k: v["detail"] for k, v in results.items() if not v["passed"]}
    assert not failed, failed
    expected = {p.stem for folder in grader_folders(name) for p in folder.glob("*.md")}
    assert set(results) == expected
