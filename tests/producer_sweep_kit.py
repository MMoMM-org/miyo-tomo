#!/usr/bin/env python3
"""producer_sweep_kit.py — every way Tomo delivers an instruction set, for test_052_producer_sweep.py (052 T3.6).

`CASES` maps a name to a function that drives one producer through the scripts the runtime calls, with their real
arguments, and returns every set that then stands in the vault. Only Kado is a fake. Pass 2 cases run the parser where
it decides something (`/garden-audit`), then `instruction-render.py` and `upload-rendered.py`; `/note`, `/amend`,
`/review` and `/connect` run their own scripts.

A new producer needs a case here: the scan in the test fails until one runs the line that builds its action.
Not named `test_*`: pytest does not collect it. All data is synthetic.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import yaml

TESTS_DIR = Path(__file__).resolve().parent
SCRIPTS = TESTS_DIR.parent / "tomo" / "scripts"
sys.path[:0] = [str(SCRIPTS), str(TESTS_DIR)]

import connect_vault_kit as connect  # noqa: E402
import test_amend_instructions as amend  # noqa: E402
import test_note_instructions as note  # noqa: E402
from e2e_046_sections_walk import KINDS, SectionWalk, proposals  # noqa: E402
from note_fake_vault import NoteFakeVault  # noqa: E402
from review_e2e_walk import (  # noqa: E402
    CONFIG, INBOX, MONTH, MONTH_DOC, MONTH_PERIOD, MONTH_STEM, TICKED, Walk)
from lib.guard_text import body_sha256  # noqa: E402
from lib.kado_client import KadoNotFoundError  # noqa: E402
from lib.pass1_baselines import REGISTRY  # noqa: E402

DAY, RUN = "2026-12-27", "2026-12-27-120000-ab12"
DAILY = f"Calendar/301 Daily/{DAY}.md"
MOCS, NOTES = "Atlas/200 Maps/", "Atlas/202 Notes/"
BODY = "Slept well.\n\nWoke at six.\n"
FIELDS = {"Sleep": ("inline_field", None), "Calm": ("callout_body", "Evening"), "Walk": ("checkbox", "Habit")}


def _load(name: str):
    spec = importlib.util.spec_from_file_location(f"sweep_{name.replace('-', '_')}", SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


render, upload, garden_parser, garden_render = map(
    _load, ("instruction-render", "upload-rendered", "garden-audit-parser", "garden-audit-render"))
connect_script = _load("connect-instructions")
_spec = importlib.util.spec_from_file_location(
    "sweep_garden_example", TESTS_DIR.parent / "scripts" / "gen-garden-audit-hashi-example.py")
example = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(example)


class Vault(NoteFakeVault):
    """The fake vault with what Pass 2 also asks: names, folders and links."""

    def note_exists(self, path):
        return path in self.files

    def list_dir(self, folder, depth=1):
        inside = [p for p in self.files if p.rsplit("/", 1)[0] == folder.rstrip("/")]
        if not inside:
            raise KadoNotFoundError(f"Path not found: {folder}")
        return [{"path": p, "type": "file"} for p in inside]

    def search_by_name(self, name):
        return [{"path": p} for p in self.files if name in p.rsplit("/", 1)[-1]]

    def resolve_stem_to_path(self, stem):
        return next((p for p in self.files if p.rsplit("/", 1)[-1] in (f"{stem}.md", stem)), None)

    def graph(self, operation, path, limit=None):
        return []

    def _call_tool(self, tool, args):
        return {"items": []}


class Bench:
    """One folder per run, so that two cases can share a test."""

    def __init__(self, base: Path, monkeypatch, capsys):
        self.base, self.monkeypatch, self.capsys, self._count = base, monkeypatch, capsys, 0

    def root(self) -> Path:
        self._count += 1
        root = self.base / f"run-{self._count}"
        root.mkdir()
        self.monkeypatch.chdir(root)
        return root

    def main(self, mod, *argv) -> str:
        self.monkeypatch.setattr(sys, "argv", [mod.__name__, *map(str, argv)])
        rc = mod.main()
        out, err = self.capsys.readouterr()
        assert rc == 0, (mod.__name__, rc, err)
        return out


def sets_in(fake) -> list[dict]:
    """Every instruction set that stands in the inbox."""
    return [json.loads(fake.text(p)) for p in sorted(fake.files) if p.endswith("_instructions.json")]


# ── Pass 2 ───────────────────────────────────────────────────────────────────


def pass_2(bench: Bench, upstream: str, parsed: dict, files: dict, *, groups=(), relationships=None) -> list[dict]:
    """instruction-render.py and upload-rendered.py as synthesis-conductor.md calls them."""
    root = bench.root()
    fake = Vault({"T/note.md": "---\ntags: [{{tags}}]\n---\n# {{title}}\n\nup:: {{up}}\n\n{{body}}\n", **files})
    config = {"profile": "miyo", "concepts": {"inbox": INBOX, "asset": "Atlas/290 Assets/", "calendar": {
        "granularities": {"daily": {"path": "Calendar/301 Daily/"}}}}, "daily_log": {"section": "Daily Log"}}
    if relationships:
        config["relationships"] = relationships
    sources = {p: {RUN: {"body_sha256": body_sha256(t), "read_at": "2026-12-27T12:00:03Z"}}
               for p, t in files.items() if p.startswith(INBOX) and p.endswith(".md")}
    written = {
        "vault-config.yaml": yaml.safe_dump(config), "parsed.json": json.dumps({"source_run_ids": [RUN], **parsed}),
        "shared-ctx.json": json.dumps({"daily_notes": {"tracker_fields": [
            {"name": n, "syntax": s, "section": where} for n, (s, where) in FIELDS.items()]}}),
        str(REGISTRY): json.dumps({"version": 1, "sources": sources}),
        **{f"groups/{n}.json": json.dumps(g) for n, g in enumerate(groups)},
    }
    for name, text in written.items():
        (root / name).parent.mkdir(exist_ok=True)
        (root / name).write_text(text, encoding="utf-8")
    for mod in (render, upload):
        bench.monkeypatch.setattr(mod, "KadoClient", fake)
    bench.main(render, "--suggestions", "parsed.json", "--output-dir", "tomo-tmp/rendered", "--config",
               "vault-config.yaml", "--shared-ctx", "shared-ctx.json", "--tag-handler-groups-dir", "groups",
               "--upstream-type", upstream, "--upstream-path", f"{INBOX}doc.md", "--run-id", "2026-12-28-090000-ef56")
    bench.main(upload, "--rendered-dir", "tomo-tmp/rendered", "--inbox", INBOX, "--upload-delay", "0")
    return sets_in(fake)


def item(id_: str, title: str, source: str, **extra) -> dict:
    return {"id": id_, "action": None, "title": title, "template": "T/note.md", "source_path": source,
            "item_key": f"{INBOX}{source}.md", "tags": ["sleep"], "parent_moc": None, "parent_mocs": [],
            "candidate_mocs": [], "destination": NOTES, "summary": None, "attachments": [], "audio_peer": None,
            "keep_source": False, **extra}


def of_sleep(**fields) -> dict:
    return {"accepted": True, "source_stem": "Sleep", "source_item_key": f"{INBOX}Sleep.md", "reason": "said so", **fields}


DAY_ENTRIES = {"date": DAY, "trackers": [
    of_sleep(field="Sleep", value="6", current_value="7"), of_sleep(field="Calm", value="8"),
    of_sleep(field="Walk", value="true", current_value="")],
    "log_entries": [of_sleep(content="Slept", time="06:00", position="at_time"), of_sleep(content="Woke")],
    "log_links": [of_sleep(target_stem="Sleep log", time=None, position="after_last_line")]}
DAILY_NOTE = "# Day\nSleep:: 7\n\n> [!note] Evening\n> Calm::\n\n## Habit\n- [ ] Walk\n\n## Daily Log\n- start\n"
NIGHTS = "# Nights\n\n> [!blocks] Key\n> - [[Old]]\n"


def inbox_sources(bench):
    """A recording with its transcript, a picture, an entry in an existing and a new MOC, a new section, daily
    changes, a ticked deletion and a skip."""
    nap = item("S02", "Nap", "sub/Nap", parent_moc="Nights", parent_mocs=["Nights"], candidate_mocs=[
        {"path": f"{MOCS}Nights.md", "anchor": {"type": "callout", "value": None, "placement": "inside",
                                                "new_section": "Short sleep", "fit_confidence": 0.8}}])
    return pass_2(bench, "suggestions", {
        "confirmed_items": [
            item("S01", "Sleep log", "Sleep", audio_peer="Sleep.m4a", attachments=[f"{INBOX}bed.png"],
                 parent_moc="Nights", parent_mocs=["Nights"]),
            nap,
            {"id": "S09", "action": "create_moc", "title": "Rest", "template": "T/note.md", "parent_mocs": ["Nights"],
             "parent_moc": "Nights", "destination": MOCS, "supporting_items": "S01, S02", "tags": ["map"]}],
        "daily_updates": [DAY_ENTRIES],
        "skipped": [{"id": "S03", "source_path": "Old", "item_key": f"{INBOX}Old.md", "disposition": "delete_source"},
                    {"id": "S04", "source_path": "Later", "item_key": f"{INBOX}Later.md", "disposition": "skip"}],
    }, {f"{INBOX}Sleep.md": BODY, f"{INBOX}Sleep.m4a": b"\0", f"{INBOX}bed.png": b"\0", f"{INBOX}sub/Nap.md": "Short.\n",
        f"{INBOX}Old.md": "Old.\n", f"{INBOX}Later.md": "Later.\n", f"{MOCS}Nights.md": NIGHTS, DAILY: DAILY_NOTE})


def inbox_daily_only(bench):
    return pass_2(bench, "suggestions", {"daily_updates": [DAY_ENTRIES]},
                  {f"{INBOX}Sleep.md": BODY, DAILY: DAILY_NOTE})


def tag_handler(bench):
    """A group by its marker and one with the anchor of a table row."""
    groups = [{"handler": "log", "target_path": "Efforts/Log.md", "marker": "## Log", "composed_block": "- x",
               "source_paths": [f"{INBOX}Sleep.md"], "placement": "after"},
              {"handler": "table", "target_path": "Efforts/Table.md", "marker": "## Rows", "composed_block": "| x |",
               "source_paths": [f"{INBOX}Nap.md"], "output_format": {"type": "table_row"}, "placement": "after",
               "resolved_anchor": {"type": "block", "value": "| A |\n|---|", "placement": "after"}}]
    return pass_2(bench, "suggestions", {"approved_tag_handler_group_ids": [render.group_id(g) for g in groups]},
                  {f"{INBOX}Sleep.md": BODY, f"{INBOX}Nap.md": "Short.\n", "Efforts/Log.md": "# Log\n\n## Log\n",
                   "Efforts/Table.md": "# T\n\n| A |\n|---|\n"}, groups=groups)


def _line(marker, position):
    return {"marker": marker, "position": position, "location_type": "inline", "multi": True, "separator": ", ",
            "format": f"{marker} {{{{link}}}}"}


# The member's lines stand there, belong into the callout, or become a property; one member is not in the vault.
MEMBERS = {f"{NOTES}Walk.md": "# Walk\nup:: [[Old]]\nrelated::\n", f"{NOTES}Swim.md": "# Swim\n\n> [!connect] Way\n",
           f"{MOCS}Nights.md": NIGHTS}
CALLOUT = {"parent": _line("up::", "connect_callout"), "peer": _line("related::", "connect_callout")}
PROPERTY = {"parent": _line("up::", "frontmatter"), "peer": _line("related::", "frontmatter")}


def _moc_propose(bench, proposal):
    return [one for place in (CALLOUT, PROPERTY) for one in pass_2(
        bench, "moc-proposal", {"confirmed_items": [{**proposal, "supporting_items": ["Walk", "Swim", "Ghost"]}]},
        MEMBERS, relationships=place)]


def moc_propose_new(bench):
    return _moc_propose(bench, {
        "id": "S01", "action": "create_moc", "title": "Rest", "template": "T/note.md", "parent_mocs": ["Nights"],
        "parent_moc": "Nights", "destination": MOCS, "tags": [], "override_preserve_existing_up": False})


def moc_propose_extended(bench):
    return _moc_propose(bench, {"id": "S01", "action": "extend_moc", "target_moc": "Nights",
                                "override_preserve_existing_up": False})


def garden_audit(bench):
    """The report of the handoff example, decided by the user and read by garden-audit-parser.py."""
    doc = example._representative_doc()
    report = "\n".join(garden_render.render_frontmatter(doc)) + "\n" + garden_render.render_report(doc)
    root = bench.root()
    (root / "report.md").write_text(example._make_decisions(report), encoding="utf-8")
    (root / "wire.json").write_text(json.dumps(garden_render.build_wire_payload(doc)), encoding="utf-8")
    parsed = json.loads(bench.main(garden_parser, "--file", "report.md", "--wire", "wire.json"))
    assert len(parsed["confirmed_items"]) == 5
    return pass_2(bench, "garden-audit", parsed, {**example._ExampleNotes._TEXTS, "000 Home MOC.md": NIGHTS})


def garden_audit_every_fix(bench):
    """Each fix alone and all of them on one note, a parent in the properties included."""
    walk = {"path": f"{NOTES}Walk.md", "stem": "Walk"}
    fixes = [
        {"garden_action": "file_note", "target_moc": "Nights"},
        {"garden_action": "add_relationship", "up_line": "up:: [[Nights]]", "link": "Gone"},
        {"garden_action": "remove_up_link", "link": "Gone"},
        {"garden_action": "resolve_dead_link", "target": "Lost", "replace": ""},
        {"garden_action": "resolve_dead_link", "target": "Lost", "replace": "[[Found]]"},
        {"garden_action": "edit_note_text", "match": "[[Lost]]", "replace": ""},
        *({"garden_action": "edit_frontmatter", "up_value": value, "up_target": "Gone", "choice": choice,
           "new_target": "Nights"} for value in ("[[Gone]]", ["[[Gone]]", "[[Kept]]"]) for choice in ("remove", "repoint")),
    ]
    items = [{"id": f"G{n}", **walk, **fix} for n, fix in enumerate(fixes, 1)]
    files = {walk["path"]: "# Walk\nup:: [[Gone]], [[Kept]]\n\nSee [[Lost]].\n", f"{MOCS}Nights.md": NIGHTS}
    return [one for chosen in [*([i] for i in items), items]
            for one in pass_2(bench, "garden-audit", {"confirmed_items": chosen}, files)]


# ── The scripts that deliver on their own ────────────────────────────────────


def review(bench):
    """A mapped week, applied and reviewed again: inserts first, then blocks and the section replaced."""
    walk, k, sets = SectionWalk(bench.root(), bench.monkeypatch, bench.capsys, "sweep"), KINDS["week"], []
    walk.setup_mapped(k)
    for version in ("v1", "v2"):
        if sets:
            walk.hashi_apply(k.stem)
            assert walk.pass1(k.period, k.kind, proposals(k, version))["problems"] == ["review-exists"]
            assert walk.replace(k.stem, "--confirm")["status"] == "replaced"
        else:
            assert walk.pass1(k.period, k.kind, proposals(k, version))["status"] == "written"
        walk.edit(k, ("- [ ] Approved", TICKED))
        assert walk.deliver(k.stem)["status"] == "delivered"
        sets.append(walk.set_json(k.stem))
    return sets


def review_new_note(bench):
    walk = Walk(bench.root(), bench.monkeypatch, bench.capsys, "sweep", config=CONFIG)
    walk.vault._record = walk.vault.recorded.append     # per case only: the e2e sweeps own review_e2e_walk.WRITES
    walk.pass1(MONTH_PERIOD, MONTH)
    walk.approve(MONTH_DOC)
    assert walk.deliver(MONTH_STEM)["status"] == "delivered"
    return [walk.set_json(MONTH_STEM)]


def _note(bench, *flags, source=True):
    root = bench.root()
    (root / "config").mkdir()
    note._config(root, '    path: "Atlas/202 Notes/"')
    fake = NoteFakeVault({note.SOURCE: BODY})
    bench.monkeypatch.setattr(note.ni, "KadoClient", fake)
    stem = note._ready(root, bench.capsys, fake, note.GOOD_DRAFT, *flags, source=source)
    rc, _, out, _, err = note._deliver(bench.capsys, stem)
    assert rc == 0 and out["status"] == "delivered", err
    return sets_in(fake)


def note_drafts(bench):
    """The source deleted, kept, and none."""
    return _note(bench) + _note(bench, "--keep-source", "true") + _note(bench, source=False)


def amendments(bench):
    return [one for flags in ({"placement": "inside"}, {"placement": "before"}, {"kind": "replace"})
            for one in _amend(bench, flags)]


def _amend(bench, flags):
    root = bench.root()
    (root / "config").mkdir()
    (root / "config" / "vault-config.yaml").write_text(amend.CONFIG, encoding="utf-8")
    fake = NoteFakeVault({amend.TARGET: amend.NOTE})
    bench.monkeypatch.setattr(amend.ai, "KadoClient", fake)
    stem = amend._new(bench.capsys, **flags)[1]["stem"]
    (root / "tomo-tmp" / "amend" / stem / "draft.md").write_text("A line of its own.\n", encoding="utf-8")
    for step in ("stage", "deliver"):
        rc, out, err = amend._run([step, "--stem", stem], bench.capsys)
        assert rc == 0 and json.loads(out)["status"] in ("ok", "delivered"), (out, err)
    return sets_in(fake)


# A heading has to be named for the new lines, and a tag changes the properties.
NO_PLACE = "---\ntags: [recipe]\n---\n# Okonomiyaki\n\nA pancake.\n\n## Steps\n\nFry it.\n"
HEADINGS = {"parent": "Okonomiyaki", "peer": "Steps"}


def connections(bench):
    """A note whose parent line stands there, and one without any place for its lines."""
    return _connect(bench, {}) + _connect(bench, {connect.PATH: NO_PLACE}, place_heading=HEADINGS)


def _connect(bench, files, **picks):
    root = bench.root()
    connect.write_instance(root)
    fake = connect.Vault(connect.files(**files))
    bench.monkeypatch.setattr(connect_script, "KadoClient", fake)
    run = connect.Run(connect.Command(connect_script, fake, bench.capsys), root, **picks).shown()
    assert run.deliver()["status"] == "delivered"
    return sets_in(fake)


# Per case: what drives it, how many sets it delivers, and the kinds of action that must be in them.
CASES = {
    "/inbox with sources": (inbox_sources, 1, {
        "create_moc", "move_note", "move_asset", "link_to_moc", "update_tracker", "update_log_entry",
        "update_log_link", "delete_source", "skip"}),
    "/inbox daily only": (inbox_daily_only, 1, {
        "update_tracker", "update_log_entry", "update_log_link", "delete_source"}),
    "tag handler": (tag_handler, 1, {"insert_under_marker", "delete_source"}),
    "/moc-propose new": (moc_propose_new, 2, {
        "create_moc", "link_to_moc", "add_relationship", "insert_under_marker", "edit_frontmatter"}),
    "/moc-propose extended": (moc_propose_extended, 2, {
        "link_to_moc", "add_relationship", "insert_under_marker", "edit_frontmatter"}),
    "/garden-audit": (garden_audit, 1, {
        "resolve_dead_link", "remove_up_link", "add_relationship", "link_to_moc"}),
    "/garden-audit every fix": (garden_audit_every_fix, 11, {
        "resolve_dead_link", "remove_up_link", "add_relationship", "link_to_moc", "edit_note_text", "edit_frontmatter"}),
    "/review and again": (review, 2, {"insert_under_marker", "replace_between_markers", "replace_section"}),
    "/review new note": (review_new_note, 1, {"move_note"}),
    "/note": (note_drafts, 3, {"move_note", "delete_source"}),
    "/amend": (amendments, 3, {"insert_under_marker", "replace_section"}),
    "/connect": (connections, 2, {"link_to_moc", "add_relationship", "insert_under_marker", "edit_frontmatter"}),
}
