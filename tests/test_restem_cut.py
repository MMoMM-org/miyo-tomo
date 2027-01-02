#!/usr/bin/env python3
# version: 0.3.0
"""tests/test_restem_cut.py — a new name for a draft that is cut short never leaves two drafts that can be delivered.

`/amend` moves the draft to a new stem (`restem_stage`). The call runs in a process of its own that ends, without any
cleanup, just before its n-th change on disk, for every n. The next `drafts` finishes the move, and is cut the same way.
What is listed then is delivered as the user could do it: the change reaches the inbox once, never twice and never not at
all. `/note` keeps the stem and changes the title; the same cut is made there. `/connect`: test_connect_restem_cut.py.
"""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import sys
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent
SCRIPTS_DIR = TESTS_DIR.parent / "tomo" / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))
sys.path.insert(0, str(TESTS_DIR))

import note_fake_vault as nfv  # noqa: E402
import restem_cut_kit as kit  # noqa: E402
from lib import amend_meta, note_meta  # noqa: E402

TARGET, ANCHOR, INBOX = "Atlas/A.md", "Kritik", "100 Inbox/"
NOTE = "# A\n\n## Kritik\nOld text.\n"
DRAFT = "New text.\n"
CONFIG = 'profile: "miyo"\nconcepts:\n  inbox: "100 Inbox/"\n  atomic_note: "Atlas/"\n'

DRAFTS = kit.call_code("amend-instructions.py", "['drafts']")
RETITLE = kit.call_code("note-instructions.py", "['stage', '--stem', sys.argv[2], '--title', 'Second']")


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), SCRIPTS_DIR / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def inst(tmp_path, monkeypatch):
    """Makes an instance root on demand, one for each cut."""
    def make(name: str) -> Path:
        root = tmp_path / name
        (root / "config").mkdir(parents=True)
        (root / "config" / "vault-config.yaml").write_text(CONFIG, encoding="utf-8")
        monkeypatch.chdir(root)
        return root
    return make


def _call(script, capsys, *argv):
    code = script.main(list(argv))
    return code, json.loads(capsys.readouterr().out.splitlines()[-1])


def _amend_draft(script, capsys) -> str:
    _, out = _call(script, capsys, "new", "--target", TARGET, "--anchor", ANCHOR, "--kind", "insert")
    (amend_meta.stage_dir(Path.cwd(), out["stem"]) / "draft.md").write_text(DRAFT, encoding="utf-8")
    assert _call(script, capsys, "stage", "--stem", out["stem"])[1]["status"] == "ok"
    return out["stem"]


def _deliver_what_is_left(script, vault, capsys) -> tuple:
    """Step 1 of the skill, which drops what is stale, then every draft delivered: (texts of the drafts, sets)."""
    listing = _call(script, capsys, "drafts")[1]
    for stem in listing["stale"]:
        _call(script, capsys, "drop", "--stem", stem)
    texts = [amend_meta.read_draft(amend_meta.stage_dir(Path.cwd(), draft["stem"])) for draft in listing["drafts"]]
    for draft in listing["drafts"]:
        _call(script, capsys, "deliver", "--stem", draft["stem"])
    return texts, len([path for path in vault.writes if path.endswith("_instructions.json")])


@pytest.mark.parametrize("refused, unfinished", [(False, 1), (True, 2)], ids=["moved", "undone"])
def test_a_cut_restem_of_amend_leaves_the_one_draft(inst, monkeypatch, capsys, refused, unfinished):
    """Every cut of the move, or of its undoing when the rename fails, and after it every cut of the next `drafts`."""
    script, vaults = _load("amend-instructions"), []

    def start(name):
        root = inst(name)
        vaults.append(nfv.NoteFakeVault({TARGET: NOTE}))
        monkeypatch.setattr(script, "KadoClient", vaults[-1])
        return root, _amend_draft(script, capsys), ([DRAFT], 1)

    wrong, finished = kit.every_cut(kit.move_code("amend_meta", refused=refused), DRAFTS, start,
                                    lambda: _deliver_what_is_left(script, vaults[-1], capsys))
    assert wrong == [], "(cut of the move, cut of drafts, (drafts listed, sets delivered))"
    assert finished == unfinished


def _fail(*_args, **_kwargs):
    raise KeyboardInterrupt


@pytest.fixture
def drafted(inst, monkeypatch, capsys):
    """One approved draft: (script, root, its stage)."""
    root, script = inst("one"), _load("amend-instructions")
    monkeypatch.setattr(script, "KadoClient", nfv.NoteFakeVault({TARGET: NOTE}))
    return script, root, amend_meta.stage_dir(root, _amend_draft(script, capsys))


def _folders(root: Path) -> dict:
    return {path.name: sorted(file.name for file in path.iterdir()) for path in amend_meta.stage_root(root).iterdir() if path.is_dir()}


def test_an_error_while_restemming_keeps_the_old_draft_complete(drafted, monkeypatch):
    """Nothing but the move itself fails: the name in meta.json goes back."""
    _, root, stage = drafted
    meta, before = amend_meta.read_meta(stage), (stage / "meta.json").read_bytes()
    with monkeypatch.context() as patch:
        patch.setattr(os, "rename", _fail)
        with pytest.raises(KeyboardInterrupt):
            amend_meta.restem_stage(root, meta)
    assert meta.stem == stage.name and (stage / "meta.json").read_bytes() == before
    assert list(_folders(root)) == [stage.name]


def test_when_the_old_name_cannot_go_back_drafts_finishes_the_move(drafted, monkeypatch, capsys):
    script, root, stage = drafted
    meta, real, written = amend_meta.read_meta(stage), amend_meta.write_meta, []

    def once(*args):
        if written:
            raise OSError("disk full")
        written.append(args)
        real(*args)

    with monkeypatch.context() as patch:
        patch.setattr(os, "rename", _fail)
        patch.setattr(amend_meta, "write_meta", once)
        with pytest.raises(OSError):
            amend_meta.restem_stage(root, meta)
    listing = _call(script, capsys, "drafts")[1]
    assert len(listing["drafts"]) == 1 and listing["stale"] == [] and listing["drafts"][0]["stem"] != stage.name


def test_a_move_that_cannot_be_finished_stops_drafts_and_drops_nothing(drafted, monkeypatch, capsys):
    """Listed as stale the skill would drop it. Exit 2 makes it stop."""
    script, root, stage = drafted
    _rename_in_meta(stage, LATER)
    amend_meta.stage_dir(root, LATER).mkdir()

    def denied(*_args):
        raise PermissionError("denied")

    monkeypatch.setattr(os, "rename", denied)
    assert script.main(["drafts"]) == 2
    out, err = capsys.readouterr()
    assert out == "" and err == "amend-instructions: local I/O failed (PermissionError)\n"
    assert _folders(root)[stage.name] == ["draft.md", "meta.json", "section.md"]


LATER = "2030-01-01_000000"


def _rename_in_meta(stage: Path, stem: str, **more) -> None:
    raw = json.loads((stage / "meta.json").read_text(encoding="utf-8"))
    (stage / "meta.json").write_text(json.dumps({**raw, "stem": stem, **more}), encoding="utf-8")


def _copied_by_hand(root, stage):
    shutil.copytree(stage, amend_meta.stage_dir(root, LATER))


def _copied_and_the_first_is_gone(root, stage):
    """Its change was delivered under the first name; a second draft would deliver it again."""
    _copied_by_hand(root, stage)
    shutil.rmtree(stage)


def _names_a_folder_in_use(root, stage):
    _rename_in_meta(stage, LATER)
    amend_meta.stage_dir(root, LATER).mkdir()
    (amend_meta.stage_dir(root, LATER) / "draft.md").write_text("Other.\n", encoding="utf-8")


def _names_no_stem(root, stage):
    _rename_in_meta(stage, "../elsewhere")
    (amend_meta.stage_root(root).parent / "elsewhere").mkdir()


def _is_frozen(root, stage):
    _rename_in_meta(stage, LATER, failed_step="instructions_json")
    amend_meta.stage_dir(root, LATER).mkdir()


def _is_damaged(root, stage):
    _rename_in_meta(stage, LATER, kind="other")
    amend_meta.stage_dir(root, LATER).mkdir()


def _is_a_link(root, stage):
    _rename_in_meta(stage, LATER)
    stage.rename(root / "kept-elsewhere")
    stage.symlink_to(root / "kept-elsewhere")
    amend_meta.stage_dir(root, LATER).mkdir()


def _names_a_link(root, stage):
    _rename_in_meta(stage, LATER)
    (root / "empty").mkdir()
    amend_meta.stage_dir(root, LATER).symlink_to(root / "empty")


@pytest.mark.parametrize("make", [_copied_by_hand, _copied_and_the_first_is_gone, _names_a_folder_in_use, _names_no_stem,
                                  _is_frozen, _is_damaged, _is_a_link, _names_a_link])
def test_a_folder_that_is_no_cut_move_keeps_its_name(drafted, capsys, make):
    script, root, stage = drafted
    make(root, stage)
    before = _folders(root)
    assert script.main(["drafts"]) == 0
    listing = json.loads(capsys.readouterr().out)
    assert _folders(root) == before
    assert [draft["stem"] for draft in listing["drafts"]] == ([stage.name] if make is _copied_by_hand else [])


def test_a_cut_new_title_of_note_leaves_the_one_draft(inst, capsys):
    """/note has no new stem: the title changes in place, and every cut leaves the same single draft."""
    script, step = _load("note-instructions"), 0
    while True:
        step += 1
        assert step < kit.MAX_STEPS
        root = inst(f"cut-{step}")
        stem = _call(script, capsys, "new", "--template", "X/t_note.md")[1]["stem"]
        (note_meta.stage_dir(root, stem) / "draft.md").write_text("# First\n\nText.\n", encoding="utf-8")
        _call(script, capsys, "stage", "--stem", stem, "--title", "First")
        was_cut = kit.cut(RETITLE, root, stem, step)
        listing = note_meta.list_stages(root)
        assert [row["stem"] for row in listing.unfinished_drafts] == [stem], f"step {step}"
        assert listing.unfinished_drafts[0]["title"] in ("First", "Second")
        assert listing.kept_drafts == [] and listing.stale_stages == []
        if not was_cut:
            break
    assert step > 3, "the cuts were made"
