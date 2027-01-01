#!/usr/bin/env python3
# version: 0.1.0
"""live_walk_dry_run.py — plays a walk of kind inbox or garden-audit with Tomo's real scripts and no model (052 T5.2a).

A live walk costs model time and the owner's attention, so what can go wrong without a model must go wrong here first: a
seed Tomo's scripts do not take, a setup that lacks a key, a tick that finds no box, a document whose wording changed.
`DryRun(bench, name)` puts the walk file's seeds and setup into the in-memory vault of `inbox_run_kit`, plays its steps in
their order, and leaves the vault as the graders read it:

- `/inbox` and `/garden-audit audit` run the scripts of both passes as the agents' files call them. What the analysts
  return is given (`ANALYSED`); no other thing is made up;
- the vault steps run through the functions of `live_walk_user.py` on the texts, `user-edit` on files;
- `replies` holds what the model would report, for the walk's own patterns.

`ReviewDryRun` does the same for the walk `review-edited-block` with the review scripts.

Not named `test_*`: pytest does not collect it. All data is invented.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import yaml

TESTS_DIR = Path(__file__).resolve().parent
REPO = TESTS_DIR.parent
WALKS = REPO / "scripts" / "live-walk" / "walks"
sys.path[:0] = [str(REPO / "scripts" / "lib"), str(TESTS_DIR)]

import inbox_run_kit as kit  # noqa: E402
import live_walk_install as install  # noqa: E402
import live_walk_kado as lwk  # noqa: E402
import live_walk_user as user  # noqa: E402
import producer_sweep_kit as sweep  # noqa: E402
import review_e2e_walk as review  # noqa: E402
from producer_sweep_kit import Bench  # noqa: E402
from test_052_rebuild_inbox import audit, promoter  # noqa: E402

scan = sweep._load("garden-audit")

INBOX, WALK = "100 Inbox/", "Atlas/202 Notes/Walk/"
MOC, DAY, DAILY = f"{WALK}Maps/Walk Bread (MOC).md", "2026-10-06", f"{WALK}Daily/2026-10-06"


def note(title: str, section: str) -> dict:
    """What an analyst returns for one of the long sources. Each names the new section otherwise, as a model may."""
    return {"kind": "create_atomic_note", "suggested_title": title, "template": "walk_note_template.md", "location": f"{WALK}Notes/",
            "candidate_mocs": [{"path": MOC, "score": 0.8, "pre_check": True, "anchor": {
                "type": "callout", "value": None, "placement": "before", "new_section": section, "alt_headings": ["Ovens"]}}],
            "tags_to_add": [], "atomic_note_worthiness": 0.8, "classification": None, "summary": f"About {title}."}


def of_day(**values: int) -> dict:
    return {"kind": "update_daily", "date": DAY, "daily_note_stem": DAY, "daily_note_path": DAILY, "updates": [
        *({"kind": "tracker", "field": f, "value": v, "syntax": "inline_field", "section": "Habit", "confidence": 0.5, "reason": "said so"}
          for f, v in values.items()),
        {"kind": "log_entry", "content": "A short day", "position": "after_last_line", "time": None, "confidence": 0.5, "reason": "short"}]}


ANALYSED = {
    "Walk Autolyse": [note("Autolyse softens a bread dough", "Dough handling")],
    "Walk Folding": [note("Folding strengthens a dough", "Folding")],
    "Walk Scoring": [note("Scoring decides where a loaf opens", "Baking")],
    "Walk Jar": [note("A straight jar shows when a starter is ready", "Starter")],
    "Walk Crumb": [note("The crumb tells how a dough was treated", "Baking")],
}
DAYS = {"inbox-guards": of_day(Sleep=6, Water=5, Reading=40), "inbox-untouched": of_day(Water=4)}


def unsure(action: dict) -> dict:
    """The same note from an analyst that rates the MOC below 0.5: not ticked, and so without a place. Its title and tag are
    ones a careless template turns into broken properties."""
    [moc] = action["candidate_mocs"]
    return {**action, "suggested_title": f"{action['suggested_title']} - \"at once\"", "tags_to_add": ["topic/bread"],
            "candidate_mocs": [{"path": moc["path"], "score": 0.4, "pre_check": False}]}


class DryRun(kit.InboxRun):
    def __init__(self, bench: Bench, name: str, *, sure: bool = True):
        self.walk = json.loads((WALKS / f"{name}.json").read_text(encoding="utf-8"))
        seeds = {}
        for seed in self.walk["seed"]:
            data = (WALKS / "_seed" / seed["fixture"]).read_bytes()
            seeds[seed["path"]] = data.decode("utf-8") if seed["path"].endswith(".md") else ""
        super().__init__(bench, without=tuple(kit.VAULT), files=seeds)
        bench.monkeypatch.setattr(scan, "KadoClient", self.vault, raising=False)
        bench.monkeypatch.setattr("lib.kado_client.KadoClient", self.vault)
        self.vault.graph_audit = lambda **_kw: {"orphans": [], "deadLinks": [{"source": "Private/Mine.md", "target": "Gone", "count": 1}], "total": {}}
        self.analysed = {f"{INBOX}{stem}.md": actions for stem, actions in {**ANALYSED, "Walk Day": [DAYS.get(name)]}.items()}
        if not sure:
            self.analysed = {path: [unsure(a) if a and "location" in a else a for a in actions] for path, actions in self.analysed.items()}
        (self.root / "config" / "tag-handlers" / "tsukai.json").unlink()
        for text, place in ((t, install.SETUP_FILES[n]) for n, t in install.read_setup(str(WALKS / "_setup" / self.walk["setup"])).items()):
            self.write(str(place), text)
        self.seeded, self.minute, self.passes, self.replies = dict(self.files), 0, 0, []

    # ── the turns ────────────────────────────────────────────────────────────

    def stamp(self) -> str:
        self.minute += 1
        return f"2026-12-30_10{self.minute:02}"

    def send(self, text: str) -> None:
        self.passes += 1
        self.replies.append(self.garden() if text.startswith("/garden-audit") else self.inbox())

    def inbox(self) -> str:
        plan = self.triage()
        if plan["action"] == "suggest":
            run_id = f"2026-12-30T10-0{self.passes}-00Z-ab12cd"
            self.setup(run_id)
            assert "WARN" not in self.read("tomo-tmp/setup-warnings.txt"), self.read("tomo-tmp/setup-warnings.txt")
            doc = f"{INBOX}{self.stamp()}_suggestions.md"
            self.suggest(run_id, doc)
            return f"Pass 1 complete: {len(plan['fresh_sources'])} items analysed, suggestions written to [[{doc[len(INBOX):-3]}]]."
        assert plan["action"] == "synthesize", (plan["action"], plan["idle_reasons"])
        entries = [(e, "suggestions") for e in plan["approved_suggestions"]] + [(e, "garden-audit") for e in plan["approved_garden_audits"]]
        for entry, doc_type in entries:
            self.build(entry, doc_type)
        return f"> Pass 2 complete — instructions rendered for {len(entries)} source doc(s)."

    def build(self, entry: dict, doc_type: str) -> None:
        parsed = "tomo-tmp/parsed-suggestions.json"
        wire = ["--suggestions-json", entry["wire_cache_path"]] if entry.get("wire_cache_path") else []
        self.write(parsed, self.call(kit.parser, "--file", entry["cache_path"], "--suggestions-doc", "tomo-tmp/suggestions-doc.json", *wire)
                   if doc_type == "suggestions" else
                   self.call(sweep.garden_parser, "--file", entry["cache_path"], "--wire", entry["wire_cache_path"], "--stamp-pushback"))
        self.call(sweep.render, "--suggestions", parsed, "--output-dir", "tomo-tmp/rendered", "--config", "config/vault-config.yaml",
                  "--upstream-type", doc_type, "--upstream-path", entry["path"], "--upstream-body", entry["cache_path"],
                  "--run-id", f"2026-12-30T11-0{self.passes}-00Z-ef56ab", "--cost-history", "state/inbox-cost-history.jsonl")
        self.call(audit, "--suggestions", parsed, "--instructions", "tomo-tmp/rendered/instructions.json", "--groups-dir", "tomo-tmp/tag-handler-groups")
        before = set(self.vault.files)
        self.call(sweep.upload, "--rendered-dir", "tomo-tmp/rendered", "--inbox", INBOX.rstrip("/"), "--upload-delay", "0")
        stamp = self.stamp()
        for path in [p for p in set(self.vault.files) - before if p.endswith(("_instructions.md", "_instructions.json"))]:
            self.vault.files[f"{INBOX}{stamp}_instructions{Path(path).suffix}"] = self.vault.files.pop(path)
            self.vault._bump(f"{INBOX}{stamp}_instructions{Path(path).suffix}")
        states = ("pending-approval", "approved") if doc_type == "suggestions" else ("pending-accept", "accepted")
        self.call(promoter, "flip", entry["path"], doc_type, *states, "r", entry["modified"])

    def garden(self) -> str:
        self.call(scan)
        self.call(sweep.garden_render)
        doc = f"{INBOX}{self.stamp()}_garden-audit.md"
        self.call(kit.writer, "--local", "tomo-tmp/garden-audit-report.md", "--vault", doc)
        self.call(kit.writer, "--local", "tomo-tmp/garden-audit-wire.json", "--vault", f"{doc[:-3]}.json")
        return f"Mode: audit\nReport: {doc}\nErrors/notes: none"

    # ── the vault steps ──────────────────────────────────────────────────────

    def vault_step(self, action: dict) -> None:
        [(name, body)] = action.items()
        if name == "create":
            self.edit(body["path"], body["content"])
        elif name == "edit_seed":
            self.edit(body["path"], lambda text: text.replace(body["find"], body["with"], 1))
        elif name == "occupy_destination":
            newest = json.loads(self.vault.text(max(p for p in self.vault.files if p.endswith("_instructions.json"))))
            [to] = [a["destination"] for a in newest["actions"] if a.get("source_inbox_item") == body["source"] and a["action"] == "move_note"]
            self.edit(to, user.OCCUPIED)
        else:
            path = max(p for p in self.vault.files if re.fullmatch(body["file"], p.removeprefix(INBOX)))
            text = self.vault.text(path)
            new = (user.tick_box(text, label=body["label"], below=body.get("below")) if name == "tick_box"
                   else user.replace_lines(text, body["find"], body["with"], body.get("count")))
            if new != text:                                                 # a box Tomo ticked itself stays so
                self.edit(path, new)

    def play(self, upto: int | None = None) -> "DryRun":
        for step in self.walk["steps"][:upto]:
            if "send" in step:
                self.send(step["send"])
            elif "vault" in step:
                self.vault_step(step["vault"])
            else:
                assert any(re.search(step["expect_in_reply"], line) for line in self.replies[-1].split("\n")), (step, self.replies[-1])
        return self

    # ── what the graders read ────────────────────────────────────────────────

    @property
    def changed(self) -> list[str]:
        now = self.files
        return sorted(p for p in {*now, *self.seeded} if now.get(p) != self.seeded.get(p))

    def newest(self, ending: str) -> str:
        return max(p for p in self.vault.files if p.endswith(ending))

    def leave(self, folder: Path) -> tuple[Path, Path]:
        """The vault and its changed list on disk, as the runner has them at the end."""
        vault = folder / "vault"
        for path, text in self.files.items():
            (vault / path).parent.mkdir(parents=True, exist_ok=True)
            (vault / path).write_text(text, encoding="utf-8")
        listed = folder / "changed-files.txt"
        listed.write_text("".join(f"{p}\n" for p in self.changed), encoding="utf-8")
        return vault, listed


# ── `/review` over an edited block ───────────────────────────────────────────

WEEK, STEM, NOTE = "2026-W41", "2026-W41_review", f"{WALK}Weekly/2026-W41.md"


class ReviewDryRun(review.Walk):
    """The walk `review-edited-block`: its seeds and its setup under the four review scripts, with the proposals given."""

    def __init__(self, root: Path, monkeypatch, capsys):
        self.walk = json.loads((WALKS / "review-edited-block.json").read_text(encoding="utf-8"))
        texts = install.read_setup(str(WALKS / "_setup" / self.walk["setup"]))
        super().__init__(root, monkeypatch, capsys, "live-walk", config=yaml.safe_load(texts[install.SETUP_CONFIG]))
        seeds = {s["path"]: (WALKS / "_seed" / s["fixture"]).read_text(encoding="utf-8") for s in self.walk["seed"]}
        self.vault = review.RecordingVault(seeds, folders=(INBOX, *{f"{p.rsplit('/', 1)[0]}/" for p in seeds}))
        self.vault._record = self.vault.recorded.append
        for mod in self.mods.values():
            monkeypatch.setattr(mod, "KadoClient", self.vault, raising=False)
        for name, text in texts.items():
            place = root / install.SETUP_FILES[name]
            place.parent.mkdir(exist_ok=True)
            place.write_text(text, encoding="utf-8")
        self.seeded = {p: self.vault.text(p) for p in self.vault.files}

    def play(self) -> list[dict]:
        """Up to the delivery with the walk's answer, and the user's edit after it; the previews before and after the answer."""
        props = {"language": "en", "groups": {}, "sections": [{"key": "s1", "items": [{"text": "Rye bread worked at once", "sources": ["2026-10-08"]}]}]}
        assert self.pass1(WEEK, "week", props)["status"] == "written"
        doc, tick = f"{INBOX}{WEEK} Review.md", self.walk["steps"][2]["vault"]["tick"]
        self.edit_document(doc, lwk.tick_text(self.doc(doc), approve=tick["approve"], sections=tick["sections"], items=tick["items"])[0])
        asked = self.preview(STEM)
        choice = ("--section-choice", f"s1={self.walk['steps'][5]['answer']['free']}")
        shown = self.preview(STEM, *choice)
        assert self.deliver(STEM, *choice)["status"] == "delivered"
        self.edited = self.vault.text(NOTE)
        change = self.walk["steps"][-1]["vault"]["edit_seed"]
        assert change["find"] in self.edited
        self.edit_document(change["path"], self.edited.replace(change["find"], change["with"], 1))
        return [asked, shown]

    @property
    def files(self) -> dict[str, str]:
        return {p: self.vault.text(p) for p in self.vault.files}

    changed, leave = DryRun.changed, DryRun.leave
