#!/usr/bin/env python3
# version: 0.1.0
"""tests/test_restem_cut.py — a new name for a draft that is cut short never leaves two drafts that can be delivered.

`/amend` moves the draft to a new stem (`restem_stage`). The call runs in a process of its own that ends, without any
cleanup, just before its n-th change on disk, for every n. What is listed then is delivered as the user could do it: one
change may reach the inbox once at most. `/note` keeps the stem and changes the title; the same cut is made there.
"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent
SCRIPTS_DIR = TESTS_DIR.parent / "tomo" / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))
sys.path.insert(0, str(TESTS_DIR))

import note_fake_vault as nfv  # noqa: E402
from lib import amend_meta, note_meta  # noqa: E402

CUT = 9
TARGET, ANCHOR, INBOX = "Atlas/A.md", "Kritik", "100 Inbox/"
NOTE = "# A\n\n## Kritik\nOld text.\n"
DRAFT = "New text.\n"
CONFIG = 'profile: "miyo"\nconcepts:\n  inbox: "100 Inbox/"\n  atomic_note: "Atlas/"\n'

# Ends the process before change number argv[1]; prints how many there were when it gets through.
CUTTER = f"""
import os, sys
from pathlib import Path
sys.path.insert(0, {str(SCRIPTS_DIR)!r})
%s
seen, limit = 0, int(sys.argv[1])
def hook(event, args):
    global seen
    writes = event == "open" and isinstance(args[2], int) and args[2] & (os.O_WRONLY | os.O_RDWR)
    if writes or event in ("os.mkdir", "os.rename", "os.remove", "os.rmdir"):
        seen += 1
        if seen == limit:
            os._exit({CUT})
sys.addaudithook(hook)
%s
print(seen)
"""
RESTEM = CUTTER % ("from lib import amend_meta as am\nmeta = am.read_meta(am.stage_dir(Path.cwd(), sys.argv[2]))",
                   "am.restem_stage(Path.cwd(), meta)")
RETITLE = CUTTER % ("import contextlib, importlib.util, io\n"
                    f"spec = importlib.util.spec_from_file_location('ni', {str(SCRIPTS_DIR / 'note-instructions.py')!r})\n"
                    "ni = importlib.util.module_from_spec(spec)\nspec.loader.exec_module(ni)",
                    "with contextlib.redirect_stdout(io.StringIO()):\n"
                    "    ni.main(['stage', '--stem', sys.argv[2], '--title', 'Second'])")
MAX_STEPS = 40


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


def _cut(code: str, root: Path, stem: str, step: int) -> bool:
    """Whether the call was cut before change number ``step``; False when it got through."""
    done = subprocess.run([sys.executable, "-B", "-c", code, str(step), stem], cwd=root, capture_output=True, text=True, timeout=60)
    assert done.returncode in (0, CUT), done.stderr
    return done.returncode == CUT


def _call(script, capsys, *argv):
    code = script.main(list(argv))
    return code, json.loads(capsys.readouterr().out.splitlines()[-1])


def _amend_draft(script, capsys) -> str:
    _, out = _call(script, capsys, "new", "--target", TARGET, "--anchor", ANCHOR, "--kind", "insert")
    (amend_meta.stage_dir(Path.cwd(), out["stem"]) / "draft.md").write_text(DRAFT, encoding="utf-8")
    assert _call(script, capsys, "stage", "--stem", out["stem"])[1]["status"] == "ok"
    return out["stem"]


def test_a_cut_restem_of_amend_leaves_one_draft_at_most(inst, monkeypatch, capsys):
    script, step, lost, doubled = _load("amend-instructions"), 0, [], []
    while True:
        step += 1
        assert step < MAX_STEPS
        root = inst(f"cut-{step}")
        vault = nfv.NoteFakeVault({TARGET: NOTE})
        monkeypatch.setattr(script, "KadoClient", vault)
        stem = _amend_draft(script, capsys)
        taken = f"{INBOX}{stem}_instructions.json"
        vault.files[taken] = b"{}"                                     # why the user asked for another name
        was_cut = _cut(RESTEM, root, stem, step)
        kept = {path.read_text(encoding="utf-8") for path in amend_meta.stage_root(root).glob("*/draft.md")}
        assert kept == {DRAFT}, f"step {step}: the text is still on disk"
        del vault.files[taken]                                         # and then it is free, so nothing is in the way
        drafts = _call(script, capsys, "drafts")[1]["drafts"]
        for draft in drafts:
            _call(script, capsys, "deliver", "--stem", draft["stem"])
        sets = [path for path in vault.writes if path.endswith("_instructions.json")]
        if len(drafts) > 1 or len(sets) > 1:
            doubled.append((step, len(drafts), len(sets)))
        if not sets:
            lost.append(step)
        if not was_cut:
            break
    assert step > 3, "the cuts were made"
    assert doubled == [], "(step, drafts listed, sets delivered)"
    assert len(lost) <= 1, "one move on disk cannot both end the old draft and start the new one"


def test_an_error_while_restemming_keeps_the_old_draft_complete(inst, monkeypatch, capsys):
    """Nothing but the move itself fails: the name in meta.json goes back."""
    root, script = inst("error"), _load("amend-instructions")
    monkeypatch.setattr(script, "KadoClient", nfv.NoteFakeVault({TARGET: NOTE}))
    stem = _amend_draft(script, capsys)
    stage = amend_meta.stage_dir(root, stem)
    meta, before = amend_meta.read_meta(stage), (stage / "meta.json").read_bytes()

    def fail(*_args, **_kwargs):
        raise KeyboardInterrupt

    with monkeypatch.context() as patch:
        patch.setattr(os, "rename", fail)
        with pytest.raises(KeyboardInterrupt):
            amend_meta.restem_stage(root, meta)
    assert meta.stem == stem and (stage / "meta.json").read_bytes() == before
    assert [path.name for path in amend_meta.stage_root(root).iterdir() if path.is_dir()] == [stem]


def test_a_cut_new_title_of_note_leaves_the_one_draft(inst, capsys):
    """/note has no new stem: the title changes in place, and every cut leaves the same single draft."""
    script, step = _load("note-instructions"), 0
    while True:
        step += 1
        assert step < MAX_STEPS
        root = inst(f"cut-{step}")
        stem = _call(script, capsys, "new", "--template", "X/t_note.md")[1]["stem"]
        (note_meta.stage_dir(root, stem) / "draft.md").write_text("# First\n\nText.\n", encoding="utf-8")
        _call(script, capsys, "stage", "--stem", stem, "--title", "First")
        was_cut = _cut(RETITLE, root, stem, step)
        listing = note_meta.list_stages(root)
        assert [row["stem"] for row in listing.unfinished_drafts] == [stem], f"step {step}"
        assert listing.unfinished_drafts[0]["title"] in ("First", "Second")
        assert listing.kept_drafts == [] and listing.stale_stages == []
        if not was_cut:
            break
    assert step > 3, "the cuts were made"
