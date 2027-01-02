#!/usr/bin/env python3
# version: 0.1.0
"""tests/test_connect_restem_cut.py — a new name for a /connect run that is cut short leaves the one run, complete (spec 053 ADR-11).

The move, its undoing and the next `drafts`, which finishes it, are ended before every change on disk. What is listed then
is delivered as the user could do it: one set reaches the inbox, with the picks and the choices of the approved list.
"""
from __future__ import annotations

import json
import os
import shutil

import pytest

import connect_vault_kit as kit
import restem_cut_kit as cuts
from connect_items_kit import PLAIN

from lib import connect_meta as cm  # noqa: E402

DRAFTS = cuts.call_code("connect-instructions.py", "['drafts']")
LATER = "2030-01-01_000000"
OF_THE_MOVE = ("meta.json", "meta.json.tmp", "payloads.json")        # the temp file of a cut write; the next write replaces it


@pytest.fixture
def start(tmp_path, monkeypatch, capsys):
    """Makes an instance with one approved run, in which the user left out item 3."""
    module = kit.load_script()

    def make(name: str) -> kit.Run:
        root = tmp_path / name
        root.mkdir()
        monkeypatch.chdir(root)
        kit.write_instance(root)
        vault = kit.Vault(kit.files(**{PLAIN: "Plain.\n"}))
        monkeypatch.setattr(module, "KadoClient", vault)
        run = kit.Run(kit.Command(module, vault, capsys), root).shown()
        assert run.choose("3=drop")["status"] == "ok"
        return run
    return make


def _kept(stage) -> dict:
    """What the model picked and the user chose, and every other file a run needs."""
    return {path.name: path.read_bytes() for path in stage.iterdir() if path.name not in OF_THE_MOVE}


def _delivered(run) -> tuple:
    """Step 1 of the skill, which drops what is stale, then every run delivered: (files of the runs, numbers in the sets)."""
    listing = run.cli.ok("drafts")
    for stem in listing["stale"]:
        run.cli.ok("drop", "--stem", stem)
    files = [_kept(cm.stage_dir(run.root, draft["stem"])) for draft in listing["drafts"]]
    answers = [run.cli.ok("deliver", "--stem", draft["stem"]) for draft in listing["drafts"]]
    sets = [path for path in run.cli.vault.writes if path.endswith("_instructions.json")]
    return files, [[change["number"] for change in answer["changes"]] for answer in answers], len(sets)


@pytest.mark.parametrize("refused, unfinished", [(False, 1), (True, 2)], ids=["moved", "undone"])
def test_a_cut_restem_leaves_the_one_run_with_its_choices(start, refused, unfinished):
    runs = []

    def begin(name):
        runs.append(start(name))
        return runs[-1].root, runs[-1].stem, ([_kept(runs[-1].stage)], [[1, 2, 4, 5]], 1)

    wrong, finished = cuts.every_cut(cuts.move_code("connect_meta", refused=refused), DRAFTS, begin, lambda: _delivered(runs[-1]))
    assert [(step, again, len(files), sets) for step, again, (files, _, sets) in wrong] == [], "(cut, cut of drafts, runs, sets)"
    assert finished == unfinished


def _name(stage, stem: str, **more) -> None:
    raw = json.loads((stage / "meta.json").read_text(encoding="utf-8"))
    (stage / "meta.json").write_text(json.dumps({**raw, "stem": stem, **more}), encoding="utf-8")


def test_a_move_that_cannot_be_finished_drops_nothing(start, monkeypatch):
    run = start("one")
    _name(run.stage, LATER)
    cm.stage_dir(run.root, LATER).mkdir()
    before = run.files()
    monkeypatch.setattr(os, "rename", lambda *_: (_ for _ in ()).throw(PermissionError("x")))
    assert run.cli.run("drafts") == (2, "", "connect-instructions: local I/O failed (PermissionError)\n")
    assert run.files() == before


@pytest.mark.parametrize("more, reserved", [({}, False), ({"failed_step": "instructions_json"}, True), ({"target": "../A.md"}, True)],
                         ids=["copied by hand", "frozen", "damaged"])
def test_a_folder_that_is_no_cut_move_keeps_its_name(start, more, reserved):
    run = start("one")
    _name(run.stage, LATER, **more)
    if reserved:
        cm.stage_dir(run.root, LATER).mkdir()
    before = run.files()
    listing = run.cli.ok("drafts")
    assert listing["drafts"] == [] and run.stem in listing["stale"] and run.files() == before


def test_a_copy_beside_its_run_is_no_second_run(start):
    run = start("one")
    shutil.copytree(run.stage, cm.stage_dir(run.root, LATER))
    listing = run.cli.ok("drafts")
    assert [draft["stem"] for draft in listing["drafts"]] == [run.stem] and listing["stale"] == [LATER]
