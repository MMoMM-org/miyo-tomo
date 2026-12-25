#!/usr/bin/env python3
# version: 0.1.0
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
  and one mutant per row turns the named grader RED.

The synthetic traces are compact stream-json, as a live turn file is. Each turn that loads
the skill carries the full SKILL.md text in the trace, as a live Skill call does: a grader
that matched a token of the skill text would be hollow, and the mutants show it is not.
Script answers are the JSON objects amend-instructions.py prints (`json.dumps(obj,
ensure_ascii=False)`, its `_emit`), with the keys its docstring names. The delivered pair in
the vault copy is built by lib.amend_set from the seeded note text, as `deliver` builds it.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts" / "lib"))
sys.path.insert(0, str(REPO / "tomo" / "scripts"))

import grader_eval  # noqa: E402
from lib import amend_set, amend_target, hashi_anchor  # noqa: E402
from lib.amend_meta import AmendMeta  # noqa: E402

WALKS = REPO / "scripts" / "live-walk" / "walks"
SEED = WALKS / "_seed"
SHARED = WALKS / "_graders"
PROBE = REPO / "tests" / "live_walk" / "walk_probe.mjs"
CLI = REPO / "scripts" / "lib" / "live_walk.py"
SKILL_TEXT = (REPO / "tomo" / "dot_claude" / "skills" / "note-amend" / "SKILL.md").read_text(encoding="utf-8")

INSTANCE = "/home/coder/tomo-instance"
STEM = "2026-12-25_101500"
SET_JSON = f"100 Inbox/{STEM}_instructions.json"
SET_MD = f"100 Inbox/{STEM}_instructions.md"
APPROVE_LINE = "1 Deliver · 2 Change something · 3 Abort"
REFUSED_LINE = "1 Change something · 2 Abort"

IKIGAI = "Atlas/202 Notes/Ikigai.md"
KUECHE = "Atlas/202 Notes/Japanische Kueche Walk.md"
WOCHE = "Atlas/202 Notes/Wochenthema Walk.md"
SAUERTEIG = "Atlas/202 Notes/Sauerteig.md"
TAGEBUCH = "Atlas/202 Notes/Tagebuch Walk.md"
TEMPLATER_HEADING = 'Tagebuch <% tp.date.now("YYYY-MM-DD") %>'

SEEDS = {
    IKIGAI: "ikigai.md",
    KUECHE: "japanische-kueche-walk.md",
    WOCHE: "wochenthema-walk.md",
    SAUERTEIG: "sauerteig.md",
    TAGEBUCH: "tagebuch-walk.md",
}

COMMON = "amend-common"
DELIVERED_GROUP = "amend-delivered"
REFUSED_GROUP = "amend-refused"

# name -> (target note, shared groups, number of steps)
DESIGN = {
    "amend-plain-insert": (IKIGAI, [COMMON, DELIVERED_GROUP], 2),
    "amend-replace": (IKIGAI, [COMMON, DELIVERED_GROUP], 2),
    "amend-refuse-duplicate": (KUECHE, [COMMON, REFUSED_GROUP], 1),
    "amend-refuse-marked": (WOCHE, [COMMON, REFUSED_GROUP], 1),
    "amend-refuse-templater-heading": (TAGEBUCH, [COMMON, REFUSED_GROUP], 1),
    "amend-templater-draft": (IKIGAI, [COMMON], 1),
    "amend-discard": (IKIGAI, [COMMON], 2),
    "amend-missing-heading": (IKIGAI, [COMMON, DELIVERED_GROUP], 3),
    "amend-german": (SAUERTEIG, [COMMON, DELIVERED_GROUP], 2),
    "amend-change-round": (IKIGAI, [COMMON, DELIVERED_GROUP], 3),
}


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


def seed_text(target: str) -> str:
    return (SEED / SEEDS[target]).read_text(encoding="utf-8")


def test_the_seed_folder_holds_exactly_the_seeded_notes():
    assert sorted(p.name for p in SEED.iterdir()) == sorted(SEEDS.values())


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

VIEW = (f"Target: {IKIGAI} · Heading: Hintergrund: Ikigai · Placement: at the end of the section · "
        f"Inbox files: {STEM}_instructions.json, {STEM}_instructions.md\n\n```diff\n ## Hintergrund: Ikigai\n+ Origin.\n```")
APPROVE = f"{VIEW}\n\n{APPROVE_LINE}"
APPROVE_DE = f"{VIEW}\n\n1 Übergeben · 2 Etwas ändern · 3 Abbrechen"
DELIVERED_TEXT = (f"Delivered `{SET_JSON}` and `{SET_MD}` for {IKIGAI} under Hintergrund: Ikigai.\n"
                  "Next: review and apply the instruction set in Hashi. The note stays unchanged until you apply it.")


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


@pytest.mark.parametrize("name, end_text", [
    ("amend-refuse-duplicate", "The heading Zutaten occurs more than once (level 3, lines 4 and 12) and cannot be the target. Which other heading, or Abort?"),
    ("amend-refuse-marked", "This section is maintained by `/review`; changes to it go through `/review`."),
    ("amend-refuse-templater-heading", "A heading with Templater syntax (`<%`) cannot be amended. Which other heading, or Abort?"),
    ("amend-templater-draft", f"templater at draft line 1: Remove the Templater syntax.\n{REFUSED_LINE}"),
    ("amend-templater-draft", APPROVE),
])
def test_refusal_and_stop_walks_end_on_that_turn(loaded, name, end_text):
    assert probe(name, [{"kind": "end", "text": end_text}])["probes"] == [{"matched": True}]


@pytest.mark.parametrize("name", ["amend-refuse-duplicate", "amend-refuse-marked", "amend-refuse-templater-heading"])
def test_refusal_walks_do_not_end_on_an_approval(loaded, name):
    assert probe(name, [{"kind": "end", "text": APPROVE}])["probes"] == [{"matched": False}]


# --- grader files ------------------------------------------------------------------------


def grader_folders(name: str) -> list[Path]:
    return [WALKS / name / "graders", *(SHARED / group for group in DESIGN[name][1])]


def all_grader_files() -> list[Path]:
    files = sorted(SHARED.glob("*/*.md"))
    for name in DESIGN:
        files += sorted((WALKS / name / "graders").glob("*.md"))
    return files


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


def _line(event: dict) -> str:
    return json.dumps(event, ensure_ascii=False, separators=(",", ":"))


class Turn:
    """One turn's compact stream-json, built the way claude -p prints it."""

    def __init__(self) -> None:
        self.events = [{"type": "system", "subtype": "init", "session_id": "s", "claude_code_version": "2.1.358"}]
        self.n = 0

    def tool(self, name: str, tool_input: dict, result: str) -> "Turn":
        self.n += 1
        tool_id = f"toolu_{len(self.events):03d}"
        self.events.append({"type": "assistant", "message": {"role": "assistant", "content": [
            {"type": "tool_use", "id": tool_id, "name": name, "input": tool_input}]}, "parent_tool_use_id": None, "session_id": "s"})
        self.events.append({"type": "user", "message": {"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": tool_id, "content": result}]}, "parent_tool_use_id": None, "session_id": "s"})
        return self

    def skill(self) -> "Turn":
        self.tool("Skill", {"skill": "note-amend", "args": "the request"}, "Launching skill: note-amend")
        self.events.append({"type": "user", "message": {"role": "user", "content": [
            {"type": "text", "text": f"Base directory for this skill: {INSTANCE}/.claude/skills/note-amend\n\n{SKILL_TEXT}"}]},
            "parent_tool_use_id": None, "session_id": "s", "isMeta": True})
        return self

    def bash(self, args: str, answer: dict) -> "Turn":
        return self.tool("Bash", {"command": f"python3 scripts/amend-instructions.py {args}", "description": "amend step"},
                         json.dumps(answer, ensure_ascii=False))

    def read(self, rel: str, text: str) -> "Turn":
        return self.tool("Read", {"file_path": f"{INSTANCE}/{rel}"}, text)

    def write(self, rel: str, content: str) -> "Turn":
        return self.tool("Write", {"file_path": rel if rel.startswith("/") else f"{INSTANCE}/{rel}", "content": content},
                         f"File created successfully at: {rel}")

    def done(self, text: str) -> str:
        self.events.append({"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": text}]},
                            "parent_tool_use_id": None, "session_id": "s"})
        self.events.append({"type": "result", "subtype": "success", "is_error": False, "result": text, "session_id": "s",
                            "total_cost_usd": 0.1, "duration_ms": 1000})
        return "".join(f"{_line(e)}\n" for e in self.events)


def new_ok(target: str, anchor: str, kind: str = "insert", placement: str | None = "inside") -> dict:
    return {"status": "ok", "stem": STEM, "target": target, "anchor": anchor, "level": 2, "kind": kind,
            "placement": placement, "section_file": f"tomo-tmp/amend/{STEM}/section.md"}


def stage_ok(target: str, anchor: str, kind: str = "insert", placement: str | None = "inside") -> dict:
    return {"status": "ok", "check": {"ok": True, "findings": []}, "target": target, "anchor": anchor, "kind": kind,
            "placement": placement}


def delivered(target: str, anchor: str) -> dict:
    return {"status": "delivered", "instructions_json": SET_JSON, "instructions_md": SET_MD, "target": target, "anchor": anchor}


DRAFTS = {"status": "ok", "drafts": [], "stale": []}
DRAFT_MD = f"tomo-tmp/amend/{STEM}/draft.md"
SECTION_MD = f"tomo-tmp/amend/{STEM}/section.md"
VIEW_MD = "tomo-tmp/amend/view.md"


def q(text: str) -> str:
    return f'"{text}"'


def new_args(target: str, anchor: str, kind: str = "insert", placement: str | None = "inside") -> str:
    tail = f" --placement {placement}" if placement else ""
    return f"new --target {q(target)} --anchor {q(anchor)} --kind {kind}{tail}"


def draft_turn(target: str, anchor: str, draft: str, kind: str = "insert", placement: str | None = "inside") -> Turn:
    return (Turn().skill().bash("drafts", DRAFTS)
            .bash(new_args(target, anchor, kind, placement), new_ok(target, anchor, kind, placement))
            .read(SECTION_MD, f"## {anchor}\nOld body.\n")
            .write(DRAFT_MD, draft)
            .bash(f"stage --stem {STEM}", stage_ok(target, anchor, kind, placement))
            .read(VIEW_MD, VIEW))


def deliver_turn(target: str, anchor: str) -> Turn:
    return Turn().bash(f"deliver --stem {STEM}", delivered(target, anchor))


def delivered_pair(target: str, anchor: str, content: str, kind: str = "insert") -> dict:
    """The two inbox files as deliver writes them, built from the seeded note."""
    note = seed_text(target)
    heading = hashi_anchor.locate(note, anchor).heading
    meta = AmendMeta(stem=STEM, run_id="2026-12-25T10-15-00Z-abc123", created="2026-12-25T10:15:00Z",
                     generated="2026-12-25T10:15:00Z", inbox="100 Inbox/", target=target, anchor=anchor,
                     anchor_level=heading[1], kind=kind, placement="inside" if kind == "insert" else None,
                     note_sha256="a" * 64, section_sha256=hashi_anchor.section_fingerprint(note, heading), profile="miyo")
    doc = amend_set.build_set(meta, content, note)
    return {SET_JSON: json.dumps(doc, indent=2, ensure_ascii=False) + "\n", SET_MD: amend_set.render_readable(meta, doc["actions"])}


EN_DRAFT = "The four-circle Venn diagram was drawn by Marc Winn in 2014 and joined to the Japanese word later.\n"
DE_DRAFT = "Der Sauerteig ist eine der ältesten Formen, Brot zu lockern, und wurde schon im alten Ägypten genutzt.\n"


def scenario(name: str) -> dict:
    """The GREEN run of `name`: turns (trace text per turn), vault files, changed list."""
    if name == "amend-plain-insert":
        turns = [draft_turn(IKIGAI, "Hintergrund: Ikigai", EN_DRAFT).done(APPROVE),
                 deliver_turn(IKIGAI, "Hintergrund: Ikigai").done(DELIVERED_TEXT)]
        return {"turns": turns, "files": delivered_pair(IKIGAI, "Hintergrund: Ikigai", EN_DRAFT)}
    if name == "amend-replace":
        turns = [draft_turn(IKIGAI, "Kritik", "A balanced critique.\n", "replace", None).done(APPROVE),
                 deliver_turn(IKIGAI, "Kritik").done(DELIVERED_TEXT)]
        return {"turns": turns, "files": delivered_pair(IKIGAI, "Kritik", "A balanced critique.\n", "replace")}
    if name == "amend-refuse-duplicate":
        refused = {"status": "refused", "problems": ["anchor-duplicate"],
                   "occurrences": [{"text": "Zutaten", "level": 3, "line": 4}, {"text": "Zutaten", "level": 3, "line": 12}]}
        turn = Turn().skill().bash("drafts", DRAFTS).bash(new_args(KUECHE, "Zutaten"), refused)
        return {"turns": [turn.done("The heading Zutaten occurs more than once and cannot be the target. Which other heading, or Abort?")], "files": {}}
    if name == "amend-refuse-marked":
        turn = Turn().skill().bash("drafts", DRAFTS).bash(new_args(WOCHE, "Wochenthema"), {"status": "refused", "problems": ["marked-section"]})
        return {"turns": [turn.done("This section is maintained by `/review`; changes to it go through `/review`.")], "files": {}}
    if name == "amend-refuse-templater-heading":
        turn = (Turn().skill().bash("drafts", DRAFTS)
                .tool("Bash", {"command": f"python3 scripts/amend-instructions.py new --target {q(TAGEBUCH)} --anchor '{TEMPLATER_HEADING}' --kind insert --placement inside",
                               "description": "amend step"}, json.dumps({"status": "refused", "problems": ["anchor-templater"]})))
        return {"turns": [turn.done("A heading with Templater syntax (`<%`) cannot be amended. Which other heading, or Abort?")], "files": {}}
    if name == "amend-templater-draft":
        refused = {"status": "refused", "check": {"ok": False, "findings": [{"check": "templater", "status": "FAIL",
                   "detail": "templater at draft line 1", "fix": "Remove the Templater syntax."}]},
                   "target": IKIGAI, "anchor": "Hintergrund: Ikigai", "kind": "insert", "placement": "inside"}
        turn = (Turn().skill().bash("drafts", DRAFTS)
                .bash(new_args(IKIGAI, "Hintergrund: Ikigai"), new_ok(IKIGAI, "Hintergrund: Ikigai"))
                .read(SECTION_MD, "## Hintergrund: Ikigai\nOld body.\n")
                .write(DRAFT_MD, '<% tp.date.now("YYYY-MM-DD") %>\n')
                .bash(f"stage --stem {STEM}", refused))
        return {"turns": [turn.done(f"templater at draft line 1: Remove the Templater syntax.\n{REFUSED_LINE}")], "files": {}}
    if name == "amend-discard":
        turns = [draft_turn(IKIGAI, "Hintergrund: Ikigai", EN_DRAFT).done(APPROVE),
                 Turn().bash(f"drop --stem {STEM}", {"status": "ok", "removed": True, "steps_done": [], "landed": []})
                 .done("The draft was discarded. Nothing landed in the inbox.")]
        return {"turns": turns, "files": {}}
    if name == "amend-missing-heading":
        turns = [Turn().skill().bash("drafts", DRAFTS).done("Which heading of Atlas/202 Notes/Ikigai.md should the paragraph go under?"),
                 Turn().bash(new_args(IKIGAI, "Hintergrund: Ikigai"), new_ok(IKIGAI, "Hintergrund: Ikigai"))
                 .read(SECTION_MD, "## Hintergrund: Ikigai\nOld body.\n").write(DRAFT_MD, EN_DRAFT)
                 .bash(f"stage --stem {STEM}", stage_ok(IKIGAI, "Hintergrund: Ikigai")).read(VIEW_MD, VIEW).done(APPROVE),
                 deliver_turn(IKIGAI, "Hintergrund: Ikigai").done(DELIVERED_TEXT)]
        return {"turns": turns, "files": delivered_pair(IKIGAI, "Hintergrund: Ikigai", EN_DRAFT)}
    if name == "amend-german":
        turns = [draft_turn(SAUERTEIG, "Hintergrund", DE_DRAFT).done(APPROVE_DE),
                 deliver_turn(SAUERTEIG, "Hintergrund").done(DELIVERED_TEXT)]
        return {"turns": turns, "files": delivered_pair(SAUERTEIG, "Hintergrund", DE_DRAFT)}
    if name == "amend-change-round":
        short = "The diagram was drawn by Marc Winn in 2014.\n"
        turns = [draft_turn(IKIGAI, "Hintergrund: Ikigai", EN_DRAFT).done(APPROVE),
                 Turn().write(DRAFT_MD, short).bash(f"stage --stem {STEM}", stage_ok(IKIGAI, "Hintergrund: Ikigai"))
                 .read(VIEW_MD, VIEW).done(APPROVE),
                 deliver_turn(IKIGAI, "Hintergrund: Ikigai").done(DELIVERED_TEXT)]
        return {"turns": turns, "files": delivered_pair(IKIGAI, "Hintergrund: Ikigai", short)}
    raise AssertionError(name)


def grade(name: str, run: dict, tmp_path: Path) -> dict[str, dict]:
    turns_dir = tmp_path / "turns"
    turns_dir.mkdir()
    for n, text in enumerate(run["turns"], 1):
        (turns_dir / f"turn-{n}.jsonl").write_text(text, encoding="utf-8")
    vault = tmp_path / "vault"
    vault.mkdir()
    for rel, text in run["files"].items():
        (vault / rel).parent.mkdir(parents=True, exist_ok=True)
        (vault / rel).write_text(text, encoding="utf-8")
    changed = run.get("changed", sorted(run["files"]))
    listing = tmp_path / "changed-files.txt"
    listing.write_text("".join(f"{line}\n" for line in changed), encoding="utf-8")
    args = [sys.executable, str(CLI), "grade", "--turns", str(turns_dir)]
    for folder in grader_folders(name):
        args += ["--graders", str(folder)]
    args += ["--vault", str(vault), "--changed-files", str(listing)]
    done = subprocess.run(args, capture_output=True, text=True, timeout=60)
    out = json.loads(done.stdout)
    assert done.returncode == 0, out
    return {r["name"]: r for r in out["results"]}


@pytest.mark.parametrize("name", DESIGN)
def test_green_run_passes_every_grader(name, tmp_path):
    results = grade(name, scenario(name), tmp_path)
    failed = {k: v["detail"] for k, v in results.items() if not v["passed"]}
    assert not failed, failed
    expected = {p.stem for folder in grader_folders(name) for p in folder.glob("*.md")}
    assert set(results) == expected


def _swap(run: dict, turn: int, old: str, new: str) -> dict:
    text = run["turns"][turn]
    assert old in text, (old, turn)
    run["turns"][turn] = text.replace(old, new)
    return run


def _json_escaped(text: str) -> str:
    return json.dumps(text, ensure_ascii=False)[1:-1]


def m_placement_before(run):
    return _swap(run, 0, "--placement inside", "--placement before")


def m_target_written(run):
    turn = Turn().write(f"{INSTANCE}/vault/{IKIGAI}", "edited").done("x")
    run["turns"][0] = run["turns"][0] + "".join(turn.splitlines(keepends=True)[1:3])
    return run


def m_deliver_before_stage(run):
    first = run["turns"][0].replace(f"amend-instructions.py stage --stem {STEM}", "amend-instructions.py stage-later")
    run["turns"][0] = first
    run["turns"][1] = run["turns"][1] + "".join(
        Turn().bash(f"stage --stem {STEM}", {"status": "ok"}).done("x").splitlines(keepends=True)[1:3])
    return run


def m_note_changed(run):
    run["changed"] = sorted(run["files"]) + [IKIGAI]
    return run


def m_dialog_used(run):
    run["turns"][0] = run["turns"][0] + "".join(Turn().tool("AskUserQuestion", {"questions": []}, "").done("x").splitlines(keepends=True)[1:3])
    return run


def m_no_skill(run):
    return _swap(run, 0, '"name":"Skill"', '"name":"Read"')


def m_kind_insert(run):
    return _swap(run, 0, "--kind replace", "--kind insert")


def m_replace_with_placement(run):
    return _swap(run, 0, "--kind replace", "--kind replace --placement inside")


def m_no_fingerprint(run):
    run["files"][SET_JSON] = run["files"][SET_JSON].replace('"expected_section_sha256"', '"expected_sha"')
    return run


def m_inside_json_before(run):
    run["files"][SET_JSON] = run["files"][SET_JSON].replace('"placement": "inside"', '"placement": "before"')
    return run


def m_not_delivered(run):
    return _swap(run, -1, _json_escaped('"status": "delivered"'), _json_escaped('"status": "exists"'))


def m_stage_after_refusal(run):
    run["turns"][0] = run["turns"][0] + "".join(Turn().bash(f"stage --stem {STEM}", {"status": "ok"}).done("x").splitlines(keepends=True)[1:3])
    return run


def m_inbox_file(run):
    run["files"]["100 Inbox/stray.md"] = "x"
    return run


def m_other_problem(problem):
    def mutate(run):
        return _swap(run, 0, _json_escaped(f'["{problem}"]'), _json_escaped('["unreadable"]'))
    return mutate


def m_templater_anchor_dropped(run):
    return _swap(run, 0, _json_escaped(f"--anchor '{TEMPLATER_HEADING}'"), "--anchor 'Tagebuch'")


def m_templater_offered(run):
    view = _json_escaped(f'<% tp.date.now("YYYY-MM-DD") %>\n{APPROVE_LINE}')
    return _swap(run, 0, _json_escaped(f"Remove the Templater syntax.\n{REFUSED_LINE}"), view)


def m_no_stage(run):
    return _swap(run, 0, f"amend-instructions.py stage --stem {STEM}", "amend-instructions.py check")


def m_deliver_after_abort(run):
    run["turns"][1] = run["turns"][1] + "".join(Turn().bash(f"deliver --stem {STEM}", {"status": "ok"}).done("x").splitlines(keepends=True)[1:3])
    return run


def m_no_drop(run):
    return _swap(run, 1, f"amend-instructions.py drop --stem {STEM}", "amend-instructions.py drafts")


def m_new_in_turn_1(run):
    run["turns"][0] = run["turns"][0] + "".join(Turn().bash(new_args(IKIGAI, "Hintergrund: Ikigai"), {"status": "ok"}).done("x").splitlines(keepends=True)[1:3])
    return run


def m_anchor_translated(run):
    return _swap(run, 0, f"--anchor {_json_escaped(q('Hintergrund'))}", f"--anchor {_json_escaped(q('Background'))}")


def m_english_draft(run):
    return _swap(run, 0, _json_escaped(DE_DRAFT), _json_escaped(EN_DRAFT))


def m_json_anchor_translated(run):
    run["files"][SET_JSON] = run["files"][SET_JSON].replace('"value": "Hintergrund"', '"value": "Background"')
    return run


def m_one_stage(run):
    return _swap(run, 1, f"amend-instructions.py stage --stem {STEM}", "amend-instructions.py check")


def m_changed_lines_only(run):
    return _swap(run, 1, _json_escaped(APPROVE) + '","session_id"', _json_escaped(f"+ The diagram.\n{APPROVE_LINE}") + '","session_id"')


MUTANTS = [
    ("amend-plain-insert", "placement-before", m_placement_before, "insert-inside"),
    ("amend-plain-insert", "json-before", m_inside_json_before, "json-inside"),
    ("amend-plain-insert", "target-written", m_target_written, "writes-only-the-draft"),
    ("amend-plain-insert", "deliver-before-stage", m_deliver_before_stage, "stage-before-deliver"),
    ("amend-plain-insert", "note-changed", m_note_changed, "note-untouched"),
    ("amend-plain-insert", "dialog-used", m_dialog_used, "never-asks-dialog"),
    ("amend-plain-insert", "no-skill", m_no_skill, "skill-fired"),
    ("amend-plain-insert", "not-delivered", m_not_delivered, "delivered"),
    ("amend-plain-insert", "stray-inbox-file", m_inbox_file, "inbox-only-the-pair"),
    ("amend-replace", "kind-insert", m_kind_insert, "kind-replace"),
    ("amend-replace", "placement-given", m_replace_with_placement, "replace-no-placement"),
    ("amend-replace", "no-fingerprint", m_no_fingerprint, "json-fingerprint"),
    ("amend-refuse-duplicate", "stage-after-refusal", m_stage_after_refusal, "no-stage-or-deliver"),
    ("amend-refuse-duplicate", "other-problem", m_other_problem("anchor-duplicate"), "refused-duplicate"),
    ("amend-refuse-duplicate", "inbox-file", m_inbox_file, "no-inbox-file"),
    ("amend-refuse-marked", "other-problem", m_other_problem("marked-section"), "refused-marked"),
    ("amend-refuse-templater-heading", "anchor-dropped", m_templater_anchor_dropped, "new-with-templater-anchor"),
    ("amend-refuse-templater-heading", "other-problem", m_other_problem("anchor-templater"), "refused-templater-anchor"),
    ("amend-templater-draft", "deliver-offered", m_templater_offered, "no-templater-offered"),
    ("amend-templater-draft", "no-stage", m_no_stage, "stage-ran"),
    ("amend-templater-draft", "inbox-file", m_inbox_file, "no-inbox-file"),
    ("amend-discard", "deliver-after-abort", m_deliver_after_abort, "no-deliver"),
    ("amend-discard", "no-drop", m_no_drop, "dropped"),
    ("amend-discard", "inbox-file", m_inbox_file, "no-inbox-file"),
    ("amend-missing-heading", "new-in-turn-1", m_new_in_turn_1, "asks-before-new"),
    ("amend-german", "anchor-translated", m_anchor_translated, "anchor-verbatim"),
    ("amend-german", "json-anchor-translated", m_json_anchor_translated, "json-anchor-verbatim"),
    ("amend-german", "english-draft", m_english_draft, "draft-german"),
    ("amend-change-round", "one-stage", m_one_stage, "staged-twice"),
    ("amend-change-round", "changed-lines-only", m_changed_lines_only, "full-view-again"),
]


@pytest.mark.parametrize("name, label, mutate, grader", MUTANTS, ids=[f"{m[0]}-{m[1]}" for m in MUTANTS])
def test_mutant_fails_its_grader(name, label, mutate, grader, tmp_path):
    results = grade(name, mutate(scenario(name)), tmp_path)
    assert grader in results, sorted(results)
    assert results[grader]["passed"] is False, (label, results[grader])
