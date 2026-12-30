#!/usr/bin/env python3
# version: 0.1.0
"""inbox_run_kit.py — one whole `/inbox`, from the untouched inbox to the set Hashi applied, for 052 T5.1.

`InboxRun` holds a vault in memory and runs the scripts through their `main` with the arguments of commands/inbox.md,
suggest-handling/SKILL.md, tag-handler-interpreter/SKILL.md and synthesis-conductor.md. Two things are no script: what the
analysts and the model return (`ANALYSED`, `BLOCK`), and Kado, a fake. The user edits between the steps:

    run.triage(); run.setup()          # Pass 1 begins: the texts are recorded
    run.edit(…)                        # while the analysts work
    run.suggest(); run.approve()       # the document, and the user's ticks
    run.edit(…)                        # between the passes
    run.synthesize()
    run.edit(…)                        # after the set
    run.apply()

Everything the scripts print is kept in `printed`. Not named `test_*`: pytest does not collect it. All data is invented.
"""
from __future__ import annotations

import functools
import json
from pathlib import Path

import yaml

import hashi_stand_in as hashi
import producer_sweep_kit as kit
from note_fake_vault import split_frontmatter
from producer_sweep_kit import DAILY, DAY, INBOX, MOCS, NOTES, SCRIPTS, Bench
from test_052_rebuild_inbox import (
    InboxVault, audit, captured, parser, promoter, reducer, renderer, triage)

from lib.attachment_index import _EMBED_RE  # noqa: E402
from lib.item_key import to_filename  # noqa: E402
from lib.kado_client import KadoToolError  # noqa: E402
from lib.pass1_baselines import record_for_plan  # noqa: E402

context, groups, writer = map(kit._load, ("shared-ctx-builder", "tag-handler-group", "kado-write-file"))

ASSETS, RUN, SECOND = "Atlas/290 Assets/", "2026-12-27T12-00-00Z-ab12cd", "2026-12-28T09-00-00Z-ef56ab"
SLEEP, NAP, DREAM, REST, DAYLOG, CAPTURE, OLD = (
    f"{INBOX}{name}.md" for name in ("Sleep", "Nap", "Dream", "sub/Rest", "Day", "Capture", "Old"))
PICTURE, MEMO, MOC, LOG = f"{INBOX}bed.png", f"{INBOX}Nap.m4a", f"{MOCS}Nights.md", "Efforts/Log.md"
DOC, WIRE = f"{INBOX}2026-12-27_1200_suggestions.md", f"{INBOX}2026-12-27_1200_suggestions.json"

# The numbers are ones that nothing else in a run is likely to be, so that a bare one shows where it does not belong.
HELD, WANTED, OTHER = 7070707, 6060606, 8080808
KADO_SAYS = "private-answer"          # in every error of the fake Kado, where the real client puts what Kado answered

VAULT = {
    "T/whole.md": "---\ntags: [{{tags}}]\n---\n# {{title}}\n\nup:: {{up}}\n\n{{body}}\n",
    "T/gist.md": "---\ntags: [{{tags}}]\n---\n# {{title}}\n\nup:: {{up}}\n\n{{summary}}\n",
    SLEEP: "---\nmood: private-mood\n---\nSlept badly in the private-attic.\n\n![[bed.png]]\n",
    PICTURE: "",
    MEMO: "",
    NAP: "A nap of twenty minutes, private-sofa.\n",
    DREAM: "Dreamt of a private-lighthouse and of stairs that went on.\n",
    REST: "Rest is not sleep, says private-doctor.\n",
    DAYLOG: "Slept six hours, calm in the evening, walked with private-friend.\n",
    CAPTURE: "---\ntags: [MiYo/Tsukai/Tomo]\ncategory: feature\n---\nShipped the private-lamp.\n",
    OLD: "An old list about private-shoes.\n",
    MOC: "# Nights\n\nup:: [[Home]]\n\n> [!blocks] Key\n> - [[Old sleep]]\n\n> [!compass] Way\n> [[Home]]\n",
    DAILY: f"# Day\nSleep:: {HELD}\n\n> [!note] Evening\n> Calm:: private-calm\n\n## Habit\n- [ ] Walk\n\n## Daily Log\n- start\n",
    LOG: "# Log\n\n## Captures\n\n- earlier\n\n## End\n",
}
BLOCK = "### Shipped\n\n- the private-lamp"
CONFIG = {
    "profile": "miyo", "tags": {"prefixes": {}}, "daily_log": {"section": "Daily Log"},
    "concepts": {"inbox": INBOX, "asset": ASSETS, "map_note": {"paths": [MOCS]},
                 "calendar": {"granularities": {"daily": {"enabled": True, "path": "Calendar/301 Daily/"}}}},
    "trackers": {
        "daily_note_trackers": {"section": "Habit", "today_fields": [
            {"name": "Sleep", "type": "integer", "syntax": "inline_field", "positive_keywords": ["slept"]},
            {"name": "Walk", "type": "boolean", "syntax": "checkbox", "positive_keywords": ["walked"]}]},
        "end_of_day_fields": {"section": "Evening", "fields": [
            {"name": "Calm", "type": "text", "syntax": "callout_body", "positive_keywords": ["calm"]}]}},
}
HANDLER = {"id": "tsukai", "enabled": True, "match": {"tag_prefix": "MiYo/Tsukai/", "capture_segments": ["repo"], "read_fields": ["category"]},
           "action": "insert_under_marker", "target": {"by": "repo", "map": {"Tomo": LOG}}, "marker": "## Captures",
           "placement": "inside", "compose": "One dated status update."}


SECTION = {"type": "callout", "value": None, "placement": "before", "new_section": "Short sleep"}
# A note without an anchor stands behind the daily-only `DAYLOG` here, and that is a case of its own: it must not get the place of
# its neighbour (`test_a_note_without_a_place_does_not_get_that_of_its_neighbour`). So the other tests name a place for each note.
CALLOUT = {"type": "callout", "value": "[!blocks] Key", "placement": "inside"}


def note(title: str, template: str = "T/whole.md", anchor: dict | None = SECTION, **more) -> dict:
    return {"kind": "create_atomic_note", "suggested_title": title, "template": template, "location": NOTES,
            "candidate_mocs": [{"path": MOC, "score": 0.9, "pre_check": True, **({"anchor": anchor} if anchor else {})}],
            "tags_to_add": ["sleep"], "atomic_note_worthiness": 0.9, "classification": None, "summary": f"About {title}.", **more}


def of_day(*updates: dict) -> dict:
    return {"kind": "update_daily", "date": DAY, "daily_note_path": DAILY[:-3],
            "updates": [{"confidence": 0.9, "reason": "said so", **one} for one in updates]}


def tracker(field: str, value, syntax: str) -> dict:
    return {"kind": "tracker", "field": field, "value": value, "syntax": syntax}


# What the analysts make of each note.
ANALYSED = {
    SLEEP: [note("Bad night", anchor=CALLOUT),
            of_day({"kind": "log_entry", "content": "Slept private-badly", "position": "after_last_line", "time": None})],
    NAP: [note("Naps", audio_peer=MEMO)],
    DREAM: [note("Stairs", "T/gist.md")],
    REST: [note("Resting")],
    DAYLOG: [of_day(tracker("Sleep", WANTED, "inline_field"), tracker("Calm", "private-very", "callout_body"), tracker("Walk", True, "checkbox"),
                    {"kind": "log_entry", "content": "Walked private-miles", "position": "after_last_line", "time": None})],
    OLD: [note("Shoes", anchor=CALLOUT)],
}

_RENDERED: dict[tuple, str] = {}


def rendered_once(render_via_script):
    """token-render.py runs once per template and tokens: a process per note is most of the time a run takes."""
    def cached(template: str, tokens: str, config: str) -> str:
        key = (Path(template).read_text(encoding="utf-8"), Path(tokens).read_text(encoding="utf-8"), Path(config).read_text(encoding="utf-8"))
        if key not in _RENDERED:
            _RENDERED[key] = render_via_script(template, tokens, config)
        return _RENDERED[key]
    return cached


def called(action: dict) -> str:
    kind = action["action"]
    what = {"move_note": "title", "create_moc": "title", "move_asset": "source", "link_to_moc": "source_note_title", "update_tracker": "field",
            "update_log_link": "target_stem", "insert_under_marker": "target_path", "delete_source": "source_path"}.get(kind)
    verb = {"move_note": "file", "move_asset": "file", "link_to_moc": "enter", "update_tracker": "set", "delete_source": "delete",
            "update_log_entry": "log the entry", "update_log_link": "log", "insert_under_marker": "insert into"}.get(kind, kind)
    return f"{verb} {action[what].rsplit('/', 1)[-1].removesuffix('.md')}" if what else verb


def refusal(tool: str) -> KadoToolError:
    """As `kado_client` raises it: with Kado's own words behind the client's."""
    return KadoToolError(f'{tool} returned an error: {{"code": "FORBIDDEN", "message": "{KADO_SAYS}"}}', code="FORBIDDEN")


class RunVault(InboxVault):
    """With the embeds of each note, as Kado takes them from Obsidian, and a listing that knows every folder."""

    def list_notes(self, path, **_kw):
        return [{"path": p, "links": [{"kind": "embed", "target": raw} for bang, raw in _EMBED_RE.findall(self.text(p)) if bang]}
                for p in sorted(self.files) if p.startswith(path) and p.endswith(".md")]

    def write_frontmatter(self, path, *args, **kw):
        """Obsidian changes no properties where text stands in their place. Without Kado's words: what is printed of those is
        asked by `test_what_kado_answers_is_not_printed`."""
        if path in self.files and not isinstance(split_frontmatter(self.text(path))[0], dict):
            raise KadoToolError("kado-write returned an error", code="INTERNAL_ERROR")
        return super().write_frontmatter(path, *args, **kw)


class InboxRun:
    def __init__(self, bench: Bench, *, without: tuple = (), files: dict | None = None):
        self.bench, self.root, self.printed = bench, bench.root(), ""
        self.analysed = {path: actions for path, actions in ANALYSED.items() if path not in without}
        self.vault = RunVault({p: t for p, t in {**VAULT, **(files or {})}.items() if p not in without})
        for mod in (context, reducer, kit.render, kit.upload, promoter, triage, captured, writer):
            bench.monkeypatch.setattr(mod, "KadoClient", self.vault)
        bench.monkeypatch.setattr(context, "record_for_plan", functools.partial(record_for_plan, make_client=self.vault))
        bench.monkeypatch.setattr(kit.render, "render_via_script", rendered_once(kit.render.render_via_script))
        self.write("config/vault-config.yaml", yaml.safe_dump(CONFIG))
        self.write("config/discovery-cache.yaml", yaml.safe_dump({"map_notes": [{"path": MOC, "title": "Nights"}]}))
        self.write("config/tag-handlers/tsukai.json", json.dumps(HANDLER))

    def write(self, name: str, text: str) -> None:
        (self.root / name).parent.mkdir(parents=True, exist_ok=True)
        (self.root / name).write_text(text, encoding="utf-8")

    def read(self, name: str) -> str:
        return (self.root / name).read_text(encoding="utf-8")

    def call(self, mod, *argv, may_fail: bool = False) -> str:
        """One script, as the skill calls it. Everything it says is kept; only its stdout comes back."""
        self.bench.monkeypatch.setattr("sys.argv", [mod.__name__, *map(str, argv)])
        try:
            code = mod.main()
        finally:
            out, err = self.bench.capsys.readouterr()
            self.printed += err if mod in (parser, triage) else out + err        # their stdout is a file or a path
        assert not code or (may_fail and code == 1), (mod.__name__, code, err)
        return out

    def unreadable(self, *paths: str, call: str = "read_note") -> None:
        """Kado gives out no text of these notes from now on, and of every other again. ``call``: another thing it refuses."""
        self.vault.fail = {(call, path): refusal("kado-write" if call.startswith("write") else "kado-read") for path in paths}

    # ── The user ─────────────────────────────────────────────────────────────

    def edit(self, path: str, change) -> None:
        """The user writes ``change`` (a text, a function of the text, or None to delete the note) into the vault."""
        text = change(self.vault.text(path)) if callable(change) else change
        assert text != self.vault.files.get(path), "the user changed nothing"
        if text is None:
            del self.vault.files[path]
        else:
            self.vault.files[path] = text
            self.vault._bump(path)

    def tick(self, *boxes: tuple[str, str]) -> None:
        """Per box the text above it and its label: the first box of that label below the text."""
        text = self.vault.text(DOC)
        for above, label in boxes:
            at = text.index(f"- [ ] {label}", text.index(above))
            text = f"{text[:at]}- [x]{text[at + 5:]}"
        self.edit(DOC, text)

    def approve(self, *, trackers: tuple = ("Sleep", "Calm", "Walk")) -> None:
        """Every proposal is accepted, but no note is made of ``OLD``: it is to be deleted."""
        def not_filed(text: str) -> str:
            head, block = text.split("Shoes\n", 1)
            return f"{head}Shoes\n" + block.replace("- [x] Approve\n", "- [ ] Approve\n- [x] Delete source\n", 1)
        if OLD in self.vault.files and OLD in self.analysed:
            self.edit(DOC, not_filed)
        self.tick(("", "Approved"), *((f"**{field}** →", "Accept") for field in trackers), ("Log Entries", "Accept"),
                  *([("Log Links", "Accept")] if SLEEP in self.analysed else []), ("", "Delete [[Day]]"))

    # ── Pass 1 ───────────────────────────────────────────────────────────────

    def triage(self, *flags: str) -> dict:
        self.call(triage, *flags)
        return json.loads(self.read("tomo-tmp/routing-plan.json"))

    def setup(self) -> None:
        self.call(context, "--cache", "config/discovery-cache.yaml", "--vault-config", "config/vault-config.yaml", "--profiles-dir",
                  SCRIPTS.parent / "profiles", "--run-id", RUN, "--output", "tomo-tmp/shared-ctx.json",
                  "--warnings-out", "tomo-tmp/setup-warnings.txt")

    def suggest(self) -> None:
        plan, state = json.loads(self.read("tomo-tmp/routing-plan.json")), []
        for path in (source["path"] for source in plan["fresh_sources"]):
            stem = Path(path).stem
            state.append({"item_key": path, "stem": stem, "path": path, "status": "done", "run_id": RUN})
            self.write(f"tomo-tmp/items/{to_filename(path)}", json.dumps({
                "schema_version": "1", "stem": stem, "item_key": path, "path": path, "type": "note", "type_confidence": 0.9,
                "actions": [{**action, "source_stem": stem} if "location" in action else action for action in self.analysed[path]]}))
        self.write("tomo-tmp/inbox-state.jsonl", "".join(f"{json.dumps(line)}\n" for line in state))
        if plan.get("handled"):
            self.call(groups)
            for n, stub in enumerate(json.loads(self.read("tomo-tmp/tag-handler-group-stubs.json"))):
                kept = {key: stub[key] for key in ("handler", "target_path", "marker", "source_paths", "placement", "compose_mode") if key in stub}
                self.write(f"tomo-tmp/tag-handler-groups/{n}.json", json.dumps({"schema_version": "1", **kept, "composed_block": BLOCK}))
        self.call(reducer, "--run-id", RUN, "--profile", "miyo", "--output", "tomo-tmp/suggestions-doc.json")
        self.call(renderer, "--input", "tomo-tmp/suggestions-doc.json", "--output", "tomo-tmp/suggestions-rendered.md",
                  "--json-output", "tomo-tmp/suggestions-wire.json")
        self.call(writer, "--local", "tomo-tmp/suggestions-rendered.md", "--vault", DOC)
        self.call(writer, "--local", "tomo-tmp/suggestions-wire.json", "--vault", WIRE)
        self.call(captured, "--state", "tomo-tmp/inbox-state.jsonl", "--run-id", RUN, may_fail=True)        # "report the error but still proceed"

    # ── Pass 2 ───────────────────────────────────────────────────────────────

    def synthesize(self, *flags: str) -> InboxRun:
        plan = self.triage(*flags)
        assert plan["action"] == "synthesize", plan["idle_reasons"]
        parsed = "tomo-tmp/parsed-suggestions.json"
        for entry in plan["approved_suggestions"]:
            wire = ["--suggestions-json", entry["wire_cache_path"]] if entry.get("wire_cache_path") else []
            self.write(parsed, self.call(parser, "--file", entry["cache_path"], "--suggestions-doc", "tomo-tmp/suggestions-doc.json", *wire))
            self.call(kit.render, "--suggestions", parsed, "--output-dir", "tomo-tmp/rendered", "--config", "config/vault-config.yaml",
                      "--upstream-type", "suggestions", "--upstream-path", entry["path"], "--upstream-body", entry["cache_path"],
                      "--run-id", SECOND, "--cost-history", "state/inbox-cost-history.jsonl", may_fail=True)      # "still upload what exists"
            self.call(audit, "--suggestions", parsed, "--instructions", "tomo-tmp/rendered/instructions.json",
                      "--groups-dir", "tomo-tmp/tag-handler-groups")
            self.call(kit.upload, "--rendered-dir", "tomo-tmp/rendered", "--inbox", INBOX.rstrip("/"), "--upload-delay", "0")
            assert promoter.main(["flip", entry["path"], "suggestions", "pending-approval", "approved", SECOND, str(entry["modified"])]) == 0
        out, err = self.bench.capsys.readouterr()
        self.printed += out + err
        return self

    # ── What stands in the vault ─────────────────────────────────────────────

    @property
    def set_path(self) -> str:
        [path] = [p for p in self.vault.files if p.endswith("_instructions.json")]
        return path

    @property
    def doc(self) -> dict:
        return json.loads(self.vault.text(self.set_path))

    @property
    def readable(self) -> str:
        return self.vault.text(f"{self.set_path[:-5]}.md")

    @property
    def relay(self) -> list[str]:
        """What step 4 of synthesis-conductor.md passes on about notes and changes."""
        return self._relayed("withheld-deletes.md")

    @property
    def attachment_relay(self) -> list[str]:
        """And about attachments."""
        return self._relayed("withheld-attachments.md")

    def _relayed(self, name: str) -> list[str]:
        path = self.root / "tomo-tmp" / name
        return path.read_text(encoding="utf-8").split("\n")[:-1] if path.exists() else []

    @property
    def files(self) -> dict[str, str]:
        return {path: self.vault.text(path) for path in self.vault.files}

    @property
    def named(self) -> dict[str, dict]:
        """The actions of the set by a short name: what it does, and to what."""
        return {called(action): action for action in self.doc["actions"]}

    def apply(self, *, relink: bool = False) -> dict[str, str]:
        """Hashi applies the set; the vault and the set are what it leaves. Returns what was not simply applied, by name."""
        names = {action["id"]: name for name, action in self.named.items()}
        self.done = hashi.apply(self.files, self.doc, relink=relink)
        self.vault.files = {**self.done.files, self.set_path: json.dumps(self.done.doc, ensure_ascii=False)}
        return {names[i]: self.done.refused.get(i, kind) for i, kind in self.done.outcomes.items() if kind != hashi.APPLIED}
