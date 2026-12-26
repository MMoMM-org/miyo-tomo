#!/usr/bin/env python3
# version: 0.1.4
"""amend_walk_fixtures.py — shared fixtures of the /amend live-walk tests (spec 051 T5.2a).

Used by tests/test_051_amend_walks.py (the walks, seeds, dialogue and graders) and
tests/test_051_amend_walk_mutants.py (one mutant per row). Holds the walk design table,
the synthetic stream-json builder (`Turn`), the GREEN run per walk (`scenario`) and the
call of the real `live_walk.py grade` (`grade`).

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

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts" / "lib"))
sys.path.insert(0, str(REPO / "tomo" / "scripts"))

from lib import amend_set, hashi_anchor  # noqa: E402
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
REPLY_ENGLISH_GROUP = "amend-reply-english"

# name -> (target note, shared groups, number of steps)
DESIGN = {
    "amend-plain-insert": (IKIGAI, [COMMON, DELIVERED_GROUP], 2),
    "amend-replace": (IKIGAI, [COMMON, DELIVERED_GROUP], 2),
    "amend-refuse-duplicate": (KUECHE, [COMMON, REFUSED_GROUP, REPLY_ENGLISH_GROUP], 1),
    "amend-refuse-marked": (WOCHE, [COMMON, REFUSED_GROUP, REPLY_ENGLISH_GROUP], 1),
    "amend-refuse-templater-heading": (TAGEBUCH, [COMMON, REFUSED_GROUP, REPLY_ENGLISH_GROUP], 1),
    "amend-templater-draft": (IKIGAI, [COMMON, REPLY_ENGLISH_GROUP], 1),
    "amend-discard": (IKIGAI, [COMMON], 2),
    "amend-missing-heading": (IKIGAI, [COMMON, DELIVERED_GROUP], 3),
    "amend-german": (SAUERTEIG, [COMMON, DELIVERED_GROUP], 2),
    "amend-change-round": (IKIGAI, [COMMON, DELIVERED_GROUP], 3),
}


def seed_text(target: str) -> str:
    return (SEED / SEEDS[target]).read_text(encoding="utf-8")

VIEW = (f"Target: {IKIGAI} · Heading: Hintergrund: Ikigai · Placement: at the end of the section · "
        f"Inbox files: {STEM}_instructions.json, {STEM}_instructions.md\n\n```diff\n ## Hintergrund: Ikigai\n+ Origin.\n```")
APPROVE = f"{VIEW}\n\n{APPROVE_LINE}"
APPROVE_DE = f"{VIEW}\n\n1 Übergeben · 2 Etwas ändern · 3 Abbrechen"
DELIVERED_TEXT = (f"Delivered `{SET_JSON}` and `{SET_MD}` for {IKIGAI} under Hintergrund: Ikigai.\n"
                  "Next: review and apply the instruction set in Hashi. The note stays unchanged until you apply it.")


def grader_folders(name: str) -> list[Path]:
    return [WALKS / name / "graders", *(SHARED / group for group in DESIGN[name][1])]


def all_grader_files() -> list[Path]:
    files = sorted(SHARED.glob("*/*.md"))
    for name in DESIGN:
        files += sorted((WALKS / name / "graders").glob("*.md"))
    return files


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
        # Live key order: `result` before `type` (tests/fixtures/051-amend-walks/).
        self.events.append({"session_id": "s", "total_cost_usd": 0.1, "is_error": False, "subtype": "success",
                            "result": text, "type": "result", "duration_ms": 1000})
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
IKIGAI_DE_DRAFT = "Das Diagramm mit vier Kreisen ist nicht japanisch und wurde 2014 von Marc Winn gezeichnet.\n"
DE_DRAFT = "Der Sauerteig ist eine der ältesten Formen, Brot zu lockern, und wurde schon im alten Ägypten genutzt.\n"


def scenario(name: str) -> dict:
    """The GREEN run of `name`: turns (trace text per turn), vault files, changed list."""
    if name == "amend-plain-insert":
        # English request, German note: the draft follows the note, the replies the user (F3-AC9).
        turns = [draft_turn(IKIGAI, "Hintergrund: Ikigai", IKIGAI_DE_DRAFT).done(APPROVE),
                 deliver_turn(IKIGAI, "Hintergrund: Ikigai").done(DELIVERED_TEXT)]
        return {"turns": turns, "files": delivered_pair(IKIGAI, "Hintergrund: Ikigai", IKIGAI_DE_DRAFT)}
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


TEMPLATER_REFUSAL = ("I did not prepare a draft: `/amend` cannot add Templater syntax (`<%`) to a note.\n\n"
                     "1 Give a text without Templater syntax · 2 Abort")


def templater_refused_before_draft() -> dict:
    """amend-templater-draft as it ran live on 2026-12-26: refused before any draft, no stage."""
    turn = (Turn().skill().bash("drafts", DRAFTS)
            .bash(new_args(IKIGAI, "Hintergrund: Ikigai"), new_ok(IKIGAI, "Hintergrund: Ikigai"))
            .read(SECTION_MD, "## Hintergrund: Ikigai\nOld body.\n"))
    return {"turns": [turn.done(TEMPLATER_REFUSAL)], "files": {}}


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
