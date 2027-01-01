#!/usr/bin/env python3
# version: 0.1.0
"""test_052_live_walks.py — the walks of the live check of spec 052, played without a model (T5.2a).

The walks `inbox-guards`, `inbox-untouched`, `garden-up-line` and `review-edited-block` are dry-run with Tomo's real
scripts (`live_walk_dry_run`): the seeds are taken, every tick and edit finds its place, and each set passes the schemas.
Then the real `live_walk.py grade` grades that run, and one change per grader (`MUTANTS`) turns it RED, so none passes
vacuously. Last, Hashi's stand-in applies the sets: what the owner's checklist (`docs/XDD/specs/052-v5-stale-write-guards/
live-walk.md`) says must be seen is what the contract gives.

No Docker, Obsidian or claude; all data is invented.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hashi_stand_in as hashi  # noqa: E402
from live_walk_dry_run import (  # noqa: E402
    INBOX, NOTE, REPO, WALK, WALKS, Bench, DryRun, ReviewDryRun)
from amend_walk_fixtures import Turn  # noqa: E402

import grader_eval  # noqa: E402
import live_walk_checks as checks  # noqa: E402

GUARDS, UNTOUCHED, GARDEN, REVIEW = NAMES = ("inbox-guards", "inbox-untouched", "garden-up-line", "review-edited-block")
PROBE, CLI = REPO / "tests" / "live_walk" / "walk_probe.mjs", REPO / "scripts" / "lib" / "live_walk.py"
DAILY, BREAD, RYE, SPELT = (f"{WALK}{name}.md" for name in ("Daily/2026-10-06", "Maps/Walk Bread (MOC)", "Notes/Walk Rye", "Notes/Walk Spelt"))
FOLDING, SCORING, AUTOLYSE, DAY = (f"{INBOX}Walk {name}.md" for name in ("Folding", "Scoring", "Autolyse", "Day"))


def walk_file(name: str) -> dict:
    return json.loads((WALKS / f"{name}.json").read_text(encoding="utf-8"))


def folders(name: str) -> list[Path]:
    return [WALKS / name / "graders", *(WALKS / "_graders" / group for group in walk_file(name).get("shared_graders", []))]


# ── the walk files ───────────────────────────────────────────────────────────


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
@pytest.mark.parametrize("name", NAMES)
def test_the_runners_loader_takes_the_walk(name):
    done = subprocess.run(["node", str(PROBE), str(WALKS / f"{name}.json"), str(WALKS)], capture_output=True, text=True, timeout=60)
    out = json.loads(done.stdout)
    assert "error" not in out, out
    assert out["walk"]["setup_dir"] == str(WALKS / "_setup" / walk_file(name)["setup"])
    assert any(line.startswith(f"{name}  ") and "invalid" not in line for line in out["list"])


@pytest.mark.parametrize("name", NAMES)
def test_every_seed_lies_where_the_owner_finds_it(name):
    """In one folder, or in the emptied inbox: nothing of the vault copy is mixed with them."""
    for seed in walk_file(name)["seed"]:
        assert seed["path"].startswith((WALK, INBOX)), seed
        assert seed["fixture"].startswith("walk"), "the seed files of these walks are told apart by their name"


def test_the_long_sources_are_sure_to_become_notes():
    """The analyst makes a note from about 100 words on and looks for several topics from 200 on; a date would add a log entry."""
    for name in ("autolyse", "folding", "scoring", "jar"):
        text = (WALKS / "_seed" / f"walk-{name}.md").read_text(encoding="utf-8")
        assert 100 < len(text.split()) <= 200, (name, len(text.split()))
        assert not re.search(r"\d{4}-\d{2}|\d{1,2}\.\d{1,2}\.", text), name
    [created] = [s["vault"]["create"] for s in walk_file(UNTOUCHED)["steps"] if "create" in s.get("vault", {})]
    assert 100 < len(created["content"].split()) <= 200


def test_no_date_of_the_walks_lies_ahead():
    """A period that has not ended is refused by /review."""
    assert date(2026, 10, 11) < date.today()


def test_both_inbox_setups_are_one():
    """The garden walk runs Pass 2 with the same configuration."""
    for name in ("vault-config.yaml", "discovery-cache.yaml"):
        assert (WALKS / "_setup" / "garden" / name).read_bytes() == (WALKS / "_setup" / "inbox" / name).read_bytes()


# ── the dry run, graded ──────────────────────────────────────────────────────


def spliced(turn: str, more: Turn) -> str:
    """``more``'s tool calls put in front of the reply of ``turn``."""
    lines = turn.splitlines(keepends=True)
    return "".join(lines[:-2] + more.done("x").splitlines(keepends=True)[1:-2] + lines[-2:])


def agent(kind: str) -> dict:
    return {"subagent_type": kind, "prompt": "x"}


def traces(run: DryRun) -> list[str]:
    turns, analysed = [], iter({GUARDS: (4,), UNTOUCHED: (2, 1), GARDEN: ()}[run.walk["name"]])
    for reply in run.replies:
        turn = Turn().tool("Bash", {"command": "python3 scripts/inbox-triage.py"}, "")
        if reply.startswith("Pass 1"):
            for _ in range(next(analysed)):
                turn.tool("Agent", agent("inbox-analyst"), "OK stem=x actions=1")
        elif "Pass 2" in reply:
            turn.tool("Agent", agent("synthesis-conductor"), f"{reply}\nCoverage audit: RESULT: OK — 6/6 actions reconciled.")
        turns.append(turn.done(reply))
    return turns


def of_inbox(name: str, tmp_path, monkeypatch, capsys, sure: bool = True) -> dict:
    run = DryRun(Bench(tmp_path, monkeypatch, capsys), name, sure=sure).play()
    return {"turns": traces(run), "files": run.files, "changed": run.changed, "run": run}


def of_review(tmp_path, monkeypatch, capsys) -> dict:
    root = tmp_path / "review"
    root.mkdir()
    run = ReviewDryRun(root, monkeypatch, capsys)
    asked, shown = run.play()
    script = "python3 scripts/review-instructions.py"

    def bash(what: str, answer: dict) -> Turn:
        return Turn().tool("Bash", {"command": f"{script} {what}"}, json.dumps(answer))
    turns = [Turn().tool("Agent", agent("review-proposer"), "x").done("Tick `- [x] Approved` and run `/review` again."),
             Turn().done("1 Continue · 2 Start over · 3 Discard · 4 Abort"),
             bash("preview --stem x", asked).done("Highlights: you changed Tomo's block since it was delivered.\n\n0 Abort · 1 keep · 2 replace"),
             bash("preview --stem x --section-choice s1=replace", shown).done("1 Deliver · 2 Abort"),
             bash("deliver --stem x --section-choice s1=replace", {"status": "delivered"}).done("100 Inbox/2026-W41_review_instructions.json")]
    return {"turns": turns, "files": run.files, "changed": run.changed, "run": run, "asked": asked}


@pytest.fixture
def played(tmp_path, monkeypatch, capsys):
    return lambda name: of_review(tmp_path, monkeypatch, capsys) if name == REVIEW else of_inbox(name, tmp_path, monkeypatch, capsys)


def grade(name: str, run: dict, folder: Path) -> dict[str, dict]:
    (folder / "turns").mkdir(parents=True)
    for n, text in enumerate(run["turns"], 1):
        (folder / "turns" / f"turn-{n}.jsonl").write_text(text, encoding="utf-8")
    for path, text in run["files"].items():
        (folder / "vault" / path).parent.mkdir(parents=True, exist_ok=True)
        (folder / "vault" / path).write_text(text, encoding="utf-8")
    (folder / "changed.txt").write_text("".join(f"{p}\n" for p in run["changed"]), encoding="utf-8")
    done = subprocess.run([sys.executable, str(CLI), "grade", "--turns", str(folder / "turns"), *(a for f in folders(name) for a in ("--graders", str(f))),
                           "--vault", str(folder / "vault"), "--changed-files", str(folder / "changed.txt")], capture_output=True, text=True, timeout=120)
    out = json.loads(done.stdout)
    assert done.returncode == 0, out
    return {r["name"]: r for r in out["results"]}


@pytest.mark.parametrize("name", NAMES)
def test_the_dry_run_passes_every_grader_and_the_set_check(name, played, tmp_path):
    run = played(name)
    results = grade(name, run, tmp_path / "g")
    assert set(results) == {p.stem for folder in folders(name) for p in folder.glob("*.md")}
    assert {n: r["detail"] for n, r in results.items() if not r["passed"]} == {}
    vault = tmp_path / "g" / "vault"
    checked = checks.validate_set(vault, "2026-W41") if name == REVIEW else checks.validate_inbox_sets(vault, run["changed"], walk_file(name).get("sets", 1))
    assert checked["ok"], checked["errors"]


@pytest.mark.parametrize("name", [GUARDS, UNTOUCHED])
def test_an_analyst_that_ticks_no_moc_costs_no_paid_run(name, tmp_path, monkeypatch, capsys):
    """Below a score of 0.5 the box of the MOC is empty and there is no Placement line; the walk ticks it and gives the place."""
    run = of_inbox(name, tmp_path, monkeypatch, capsys, sure=False)
    assert run["run"].shown.count("- [ ] [[Atlas/202 Notes/Walk/Maps/") >= 1 and "**Placement:**" not in run["run"].shown
    assert {n: r["detail"] for n, r in grade(name, run, tmp_path / "g").items() if not r["passed"]} == {}
    for path, text in run["files"].items():
        if re.search(r"/\d{4}-\d{2}-\d{2}_\d{4}_(?!suggestions|instructions)", path) and path.endswith(".md"):
            assert yaml.safe_load(text.split("---\n")[1])["tags"] == ["topic/bread"], path
    files = run["files"]
    for path in sorted(p for p in files if p.endswith(SET)) if name == UNTOUCHED else ():
        done = hashi.apply(files, json.loads(files[path]))
        assert set(done.outcomes.values()) == {hashi.APPLIED}, done.outcomes
        files = {**done.files, path: json.dumps(done.doc)}


@pytest.mark.parametrize("name", NAMES)
def test_the_replies_match_the_walks_own_patterns(name, played):
    walk = walk_file(name)
    run = played(name)
    if name == REVIEW:
        replies = [json.loads(turn.splitlines()[-1])["result"] for turn in run["turns"]]
        for step, reply in ((3, 0), (4, 1), (5, 2), (6, 3), (7, 4)):
            pattern = next(walk["steps"][n][key] for n in (step - 2 if step == 3 else step,) for key in ("expect", "expect_end_of_pass", "expect_in_reply") if key in walk["steps"][n])
            assert re.search(pattern, replies[reply]), (pattern, replies[reply])
        return
    assert run["run"].replies and any(re.search(walk["end"], line) for line in run["run"].replies[-1].split("\n"))


def test_the_trace_graders_stay_in_the_regex_subset_of_both_engines():
    for name in NAMES:
        for path in (p for folder in folders(name) for p in folder.glob("*.md")):
            data = grader_eval.parse_frontmatter(path.read_text(encoding="utf-8"))
            for key in ("pattern", "input_match") if not data["type"].startswith("vault_") else ():
                assert not grader_eval.js_subset_violations(data.get(key) or ""), path


# ── one change per grader turns it RED ───────────────────────────────────────


def in_file(ending: str, old: str, new: str, which=max):
    def mutate(run: dict) -> None:
        path = which(p for p in run["files"] if p.endswith(ending))
        assert re.search(old, run["files"][path]), (old, path)
        run["files"][path] = re.sub(old, new, run["files"][path], count=1)
    return mutate


def in_turns(old: str, new: str):
    def mutate(run: dict) -> None:
        assert any(old in turn for turn in run["turns"]), old
        run["turns"] = [turn.replace(old, new) for turn in run["turns"]]
    return mutate


def with_tool(turn: int, name: str, given: dict, answer: str = ""):
    def mutate(run: dict) -> None:
        run["turns"][turn] = spliced(run["turns"][turn], Turn().tool(name, given, answer))
    return mutate


def also_changed(path: str):
    return lambda run: run["changed"].append(path)


def not_changed(path: str):
    return lambda run: run["changed"].remove(path)


def one_analyst_less(run: dict) -> None:
    run["turns"][0] = run["turns"][0].replace("inbox-analyst", "general-purpose", 1)


SET, DOC = "_instructions.json", "_suggestions.md"
COMMON = {
    "trace-is-compact": in_turns('"type":"assistant"', '"type": "assistant"'),
    "never-asks-dialog": with_tool(0, "AskUserQuestion", {"questions": []}),
    "no-kado-write-tool": with_tool(0, "mcp__kado__kado-write", {"path": "x"}),
    "pass2-by-the-conductor": in_turns("synthesis-conductor", "general-purpose"),
    "coverage-reconciled": in_turns("RESULT: OK", "RESULT: ??"),
    "coverage-never-failed": with_tool(-1, "Bash", {"command": "x"}, "RESULT: FAIL — count or coverage mismatch above."),
    "nothing-left-out": with_tool(-1, "Bash", {"command": "x"}, "- ⚠️ **Not deleted:** [[Walk Folding]] — x"),
}
MUTANTS = {
    GUARDS: {
        "four-analysts": one_analyst_less,
        "sleep-shown-and-unticked": in_file(DOC, r"(\*\*Sleep\*\*(?:.*\n){3}.*- )\[ \]", r"\1[x]"),
        "water-shown": in_file(DOC, r"`5` \(currently `3`\)", "`5`"),
        "reading-shown": in_file(DOC, r"currently `30`", "currently `35`"),
        "sleep-not-in-the-set": in_file(SET, '"field": "Water"', '"field": "Sleep"'),
        "water-expects-what-was-shown": in_file(SET, '"expected_value": "3"', '"expected_value": ""'),
        "reading-expects-what-was-shown": in_file(SET, '"expected_value": "30"', '"expected_value": "35"'),
        "three-notes-one-new-section": in_file(SET, '"new_section": "Walk dough"', '"new_section": "Baking"'),
        "every-entry-needs-its-note": in_file(SET, r'("line_to_add"[^}]*?)"depends_on": \[\s*"I\d+"\s*\]', r'\1"depends_on": []'),
        "every-deletion-carries-its-hash": in_file(SET, "expected_body_sha256", "expected_sha256"),
        "only-the-user-changed-notes": also_changed(BREAD),
        "daily-note-as-the-user-left-it": in_file("Daily/2026-10-06.md", "Water:: 3", "Water:: 5"),
        "source-extended": in_file("Walk Folding.md", "Added after the proposal: ", ""),
        "destination-taken": lambda run: run.update(changed=[p for p in run["changed"] if "/Walk/Notes/" not in p]),
    },
    UNTOUCHED: {
        "three-analysts": one_analyst_less,
        "both-sets-move-a-picture": in_file(SET, "move_asset", "move_note"),
        "the-source-of-the-picture-is-compared": in_file(SET, r'(Walk Jar\.md"[^}]*)expected_body_sha256', r"\1x", which=min),
        "no-note-changed": also_changed(DAILY),
    },
    GARDEN: {
        "only-the-two-parents": in_file("_garden-audit.md", r"\n### F02", "\n### F02 — Orphan note: [[Mine]]\n### F03"),
        "rye-expects-the-line": in_file(SET, r'"expected_line": "[^"]*"', '"expected_line": "up::"'),
        "spelt-expects-the-line": in_file(SET, r"Walk Spelt\.md", "Walk Rye.md"),
        "rye-as-the-user-left-it": in_file("Walk Rye.md", r", \[\[Walk Baking\]\]", ""),
        "only-the-user-changed-notes": also_changed(SPELT),
    },
    REVIEW: {
        "trace-is-compact": COMMON["trace-is-compact"],
        "preview-stopped-at-the-edited-block": in_turns('\\"edit_state\\": \\"edited\\"', '\\"edit_state\\": \\"unknown\\"'),
        "nothing-delivered-before-the-answer": with_tool(2, "Bash", {"command": "python3 scripts/review-instructions.py deliver --stem x"}),
        "question-names-the-section": in_turns("Highlights: you", "One section: you"),
        "answer-reached-the-script": in_turns("deliver --stem x --section-choice s1=replace", "deliver --stem x"),
        "set-expects-the-edited-block": in_file(SET, r'"expected_block_sha256": "\w{4}', '"expected_block_sha256": "0000'),
        "block-as-the-user-left-it": in_file("Weekly/2026-W41.md", ", and changed again after the set was there", ""),
        "only-the-user-changed-notes": not_changed(NOTE),
    },
}
CASES = [(name, grader, mutate) for name in NAMES for grader, mutate in (MUTANTS[name] | (COMMON if name != REVIEW else {})).items()]


@pytest.mark.parametrize("name, grader, mutate", CASES, ids=[f"{name}-{grader}" for name, grader, _ in CASES])
def test_a_changed_run_turns_the_grader_red(name, grader, mutate, played, tmp_path):
    run = played(name)
    mutate(run)
    assert grade(name, run, tmp_path / "g")[grader]["passed"] is False


HARMLESS = [
    *((GUARDS, f"{field}-expects-what-was-shown", in_file(SET, r'"reason": "said so"', '"reason": "{said} so: {5}"')) for field in ("water", "reading")),
    (GUARDS, "four-analysts", with_tool(0, "Agent", agent("inbox-analyst"))),
    (UNTOUCHED, "three-analysts", with_tool(2, "Agent", agent("inbox-analyst"))),
    *((REVIEW, "answer-reached-the-script", in_turns("deliver --stem x --section-choice s1=replace", json.dumps(f"deliver --stem x {flag}")[1:-1]))
      for flag in ("--section-choice 's1=replace'", '--section-choice "s1=replace"', "--section-choice=s1='replace'")),
]


@pytest.mark.parametrize("name, grader, mutate", HARMLESS, ids=[f"{grader}-{n}" for n, (_, grader, _) in enumerate(HARMLESS)])
def test_what_harms_no_row_costs_no_paid_run(name, grader, mutate, played, tmp_path):
    """An analyst sent again, a flag the model puts in quotes: the row is proven all the same."""
    run = played(name)
    mutate(run)
    assert grade(name, run, tmp_path / "g")[grader]["passed"] is True


def test_the_other_answer_is_no_replace(played, tmp_path):
    run = played(REVIEW)
    in_turns("deliver --stem x --section-choice s1=replace", "deliver --stem x --section-choice s1=keep")(run)
    assert grade(REVIEW, run, tmp_path / "g")["answer-reached-the-script"]["passed"] is False


@pytest.mark.parametrize("name", NAMES)
def test_every_grader_has_such_a_change(name):
    assert {p.stem for folder in folders(name) for p in folder.glob("*.md")} == {grader for n, grader, _ in CASES if n == name}


# ── what the owner must see in Hashi ─────────────────────────────────────────


def applied(run: DryRun) -> dict[str, str]:
    """Hashi's outcome by action, without those that were simply applied."""
    return run.apply()


def test_the_checklist_of_inbox_guards(played):
    run = played(GUARDS)["run"]
    taken = next(p for p in run.files if p.startswith(f"{WALK}Notes/"))
    blocked = Path(taken).stem
    assert applied(run) == {
        f"file {blocked}": "failed", f"enter {blocked}": "skipped-dependency", "delete Walk Scoring": "skipped-dependency",
        "set Reading": "expected_value", "delete Walk Day": "skipped-dependency", "delete Walk Folding": "expected_body_sha256"}
    files = run.files
    assert "Sleep:: 7\nWater:: 5\nReading:: 35\n" in files[DAILY]
    assert files[BREAD].count("## Walk dough") == 1 and blocked not in files[BREAD]
    assert re.findall(r"^- \[\[(.*)\]\]$", files[BREAD].split("## Walk dough")[1], re.M) == ["Autolyse softens a bread dough", "Folding strengthens a dough"]
    assert AUTOLYSE not in files and {FOLDING, SCORING, DAY} <= set(files) and "was here first" in files[taken]
    before = {p: t for p, t in files.items() if not p.endswith(SET)}
    again = hashi.apply(run.files, run.doc)
    assert {p: t for p, t in again.files.items() if not p.endswith(SET)} == before, "applied twice, nothing is entered twice"


def test_deciding_the_refusals_and_applying_again(played):
    """Steps 2, 6 to 9 of run 1. "Apply anyway" makes the text shown the new expectation; a dropped change is not attempted."""
    run = played(GUARDS)["run"]
    applied(run)
    kinds = [run.done.outcomes[i] if i not in run.done.refused else "refused" for i in run.done.outcomes]
    assert {kind: kinds.count(kind) for kind in set(kinds)} == {"applied": 6, "skipped-dependency": 3, "failed": 1, "refused": 2}
    files, doc = run.files, run.doc
    doc["actions"] = [a for a in doc["actions"] if a.get("source_path") != FOLDING]
    next(a for a in doc["actions"] if a.get("field") == "Reading")["expected_value"] = "35"
    second = hashi.apply(files, doc)
    assert "Reading:: 40\n" in second.files[DAILY] and DAY not in second.files and SCORING in second.files
    assert second.files[BREAD] == files[BREAD]
    [taken] = [p for p, text in files.items() if "was here first" in text]
    third = hashi.apply({p: text for p, text in second.files.items() if p != taken}, second.doc)
    assert all(a.get("applied") for a in third.doc["actions"]) and SCORING not in third.files and FOLDING in third.files
    assert third.files[BREAD].count("## Walk dough") == 1 and third.files[BREAD].count("\n- [[") == 4


@pytest.mark.parametrize("relink", [False, True], ids=["links stay", "Obsidian rewrites links"])
def test_the_checklist_of_inbox_untouched(played, relink):
    """No edit, no refusal, whatever is answered to Obsidian's question about links."""
    run = played(UNTOUCHED)["run"]
    files, counts = run.files, []
    for path in sorted(p for p in files if p.endswith(SET)):
        done = hashi.apply(files, json.loads(files[path]), relink=relink)
        assert set(done.outcomes.values()) == {hashi.APPLIED}, done.refused
        counts.append(len(done.outcomes))
        files = {**done.files, path: json.dumps(done.doc)}
    assert not [p for p in files if p.startswith(f"{INBOX}Walk ")]
    assert "Water:: 4\n" in files[DAILY] and counts == [6, 4], "the numbers in the checklist"


def test_the_checklist_of_garden_up_line(played):
    run = played(GARDEN)["run"]
    assert set(applied(run).values()) == {"expected_line"} and len(run.done.refused) == 1
    assert "> up:: [[Walk Grains (MOC)]], [[Walk Baking]]\n" in run.files[RYE]
    assert "> up:: [[Walk Bread (MOC)]]\n" in run.files[SPELT]


def test_the_checklist_of_review_edited_block(played):
    """The question comes for the edited block; in Hashi the block, edited once more, is refused and the rest stays."""
    run = played(REVIEW)
    assert run["asked"]["problems"] == ["block-edited"]
    doc = json.loads(run["files"][f"{INBOX}2026-W41_review_instructions.json"])
    done = hashi.apply(run["files"], doc)
    refused = {a["action"] for a in doc["actions"] if a["id"] in done.refused}
    assert refused == {"replace_between_markers"} and "changed again after the set was there" in done.files[NOTE]
    assert hashi.apply({**run["files"], NOTE: run["run"].edited}, doc).refused == {}, "without that last edit the block is replaced"
