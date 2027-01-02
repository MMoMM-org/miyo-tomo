#!/usr/bin/env python3
# version: 0.1.3
"""tests/test_connect_meta.py — the working files of one /connect run and the three approval views (spec 053 T2.5)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from dataclasses import asdict, fields
from datetime import datetime
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "tomo" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from lib import amend_meta, note_io, note_meta  # noqa: E402
from lib import connect_meta as cm  # noqa: E402

STEM = "2027-01-02_101500"
OTHER = "2027-01-02_111500"
MARKER = "CONNECT-PRIVATE-MARKER-4d2b"
TARGET = "Recipes/Okonomiyaki.md"
JSON_PATH = f"100 Inbox/{STEM}_instructions.json"
MD_PATH = f"100 Inbox/{STEM}_instructions.md"
ITEMS = {"next_number": 9, "items": [{"number": 1, "kind": "parent"}, {"number": 2, "kind": "entry"}]}


def _meta(**changes) -> cm.ConnectMeta:
    values = dict(stem=STEM, run_id="run-1", created="2027-01-02T10:15:00Z", generated="2027-01-02T10:15:00Z",
                  inbox="100 Inbox/", target=TARGET, profile="miyo")
    return cm.ConnectMeta(**{**values, **changes})


def _run(base: Path, files: dict | None = None, **changes) -> Path:
    meta = _meta(**changes)
    stage = cm.stage_dir(base, meta.stem)
    stage.mkdir(parents=True)
    cm.fill_stage(stage, files or {}, meta)
    return stage


def _damage(stage: Path, **changes) -> None:
    (stage / "meta.json").write_text(json.dumps({**asdict(_meta()), **changes}), encoding="utf-8")


# ── create, write, read ──────────────────────────────────────────────────


def test_create_takes_the_next_free_stem_under_its_own_root(tmp_path):
    now = datetime(2027, 1, 2, 10, 15, 0)
    assert cm.create_stage(tmp_path, now) == (STEM, tmp_path / "tomo-tmp" / "connect" / STEM)
    stem, stage = cm.create_stage(tmp_path, now)
    assert stem == "2027-01-02_101501" and stage.is_dir()


@pytest.mark.parametrize("stem", ["../escape", "", "..", f"{STEM}/..", f"{STEM}\n", None, "2027-01-02"])
def test_a_malformed_stem_never_becomes_a_path(tmp_path, stem):
    victim = tmp_path / "tomo-tmp" / "escape"
    victim.mkdir(parents=True)
    for call in (cm.stage_dir, cm.remove_stage):
        with pytest.raises(ValueError):
            call(tmp_path, stem)
    assert victim.is_dir()


def test_meta_round_trip(tmp_path):
    meta = _meta(profile=None, steps_done=["instructions_json"], failed_step="instructions_md")
    stage = _run(tmp_path, profile=None, steps_done=["instructions_json"], failed_step="instructions_md")
    assert cm.read_meta(stage) == meta


def test_meta_has_no_field_for_note_text():
    assert {f.name for f in fields(cm.ConnectMeta)} == {
        "stem", "run_id", "created", "generated", "inbox", "target", "profile", "steps_done", "failed_step",
        "staged_sha256"}


def test_text_comes_back_as_written_also_with_crlf(tmp_path):
    text = "---\r\nup: x\r\n---\r\nKüche\u2028\n"
    stage = _run(tmp_path, {"note.md": text})
    assert cm.read_file(stage, "note.md") == text


def test_json_comes_back_as_the_value(tmp_path):
    stage = _run(tmp_path, {"inventory.json": {"up_target": {"Küche.md": "Food"}}})
    assert cm.read_file(stage, "inventory.json") == {"up_target": {"Küche.md": "Food"}}


@pytest.mark.parametrize("name", ["../view.md", "/etc/x", "other.md", "meta.json", "payloads.json", ""])
def test_only_the_files_of_the_design_can_be_named(tmp_path, name):
    stage = _run(tmp_path)
    before = (stage / "meta.json").read_bytes()
    with pytest.raises(ValueError):
        cm.write_file(stage, name, "x")
    with pytest.raises(ValueError):
        cm.read_file(stage, name)
    assert [p.name for p in stage.iterdir()] == ["meta.json"] and (stage / "meta.json").read_bytes() == before


def test_a_missing_file_is_an_error_unless_the_caller_says_what_it_means(tmp_path):
    stage = _run(tmp_path)
    with pytest.raises(cm.MetaError) as err:
        cm.read_file(stage, "picks.json")
    assert str(err.value) == "picks.json unusable (FileNotFoundError)"
    assert cm.read_file(stage, "moc-names.txt", missing="") == ""


def test_missing_does_not_cover_a_damaged_file(tmp_path):
    stage = _run(tmp_path)
    (stage / "picks.json").write_text("{", encoding="utf-8")
    with pytest.raises(cm.MetaError):
        cm.read_file(stage, "picks.json", missing=None)


# ── a damaged file names its class, never its content ───────────────────


@pytest.mark.parametrize("raw, error", [(f'{{"{MARKER}"'.encode(), "JSONDecodeError"),
                                        (MARKER.encode() + b"\xff", "UnicodeDecodeError")])
def test_a_damaged_file_names_file_and_class_only(tmp_path, raw, error):
    stage = _run(tmp_path)
    for name, read in (("picks.json", lambda: cm.read_file(stage, "picks.json")),
                       ("items.json", lambda: cm.read_items(stage)),
                       ("meta.json", lambda: cm.read_meta(stage))):
        (stage / name).write_bytes(raw)
        with pytest.raises(cm.MetaError) as err:
            read()
        assert str(err.value) == f"{name} unusable ({error})"
        assert err.value.__suppress_context__ and err.value.__cause__ is None


@pytest.mark.parametrize("bad", [
    {"target": ""}, {"target": "../secret.md"}, {"target": "Recipes/x.txt"}, {"target": 5},
    {"inbox": ""}, {"inbox": "100 Inbox"}, {"inbox": "../x/"}, {"created": 3}, {"created": ""}, {"run_id": None},
    {"generated": []}, {"stem": OTHER}, {"profile": 3}, {"steps_done": ["note"]}, {"steps_done": "instructions_json"},
    {"steps_done": ["instructions_json"] * 2}, {"failed_step": "note"}, {"failed_step": None},
    {"staged_sha256": "x"}, {"unknown": MARKER},
], ids=str)
def test_a_mistyped_meta_is_unusable(tmp_path, bad):
    stage = _run(tmp_path)
    _damage(stage)
    assert cm.read_meta(stage) == _meta()
    _damage(stage, **bad)
    with pytest.raises(cm.MetaError) as err:
        cm.read_meta(stage)
    assert str(err.value).startswith("meta.json unusable")
    assert not any(text in str(err.value) for text in (MARKER, "secret", OTHER))


@pytest.mark.parametrize("raw", ["[]", "3", "null", "{}"])
def test_meta_that_is_no_run_is_unusable(tmp_path, raw):
    stage = _run(tmp_path)
    (stage / "meta.json").write_text(raw, encoding="utf-8")
    with pytest.raises(cm.MetaError):
        cm.read_meta(stage)


# ── items and picks ──────────────────────────────────────────────────────


def test_items_keep_everything_beside_them(tmp_path):
    stage = _run(tmp_path)
    assert cm.read_items(stage) == {"items": []}
    cm.write_file(stage, "items.json", ITEMS)
    assert cm.read_items(stage) == ITEMS


@pytest.mark.parametrize("raw", [[], {}, {"items": {}}, {"items": [1]}])
def test_items_of_another_shape_are_unusable(tmp_path, raw):
    stage = _run(tmp_path, {"items.json": raw})
    with pytest.raises(cm.MetaError) as err:
        cm.read_items(stage)
    assert str(err.value) == "items.json unusable: items is not a list of objects"


def test_picks_match_only_what_was_proposed(tmp_path):
    stage = _run(tmp_path)
    assert cm.picks_proposed(cm.read_meta(stage), "") is False, "nothing was proposed, and nothing could be read"
    cm.mark_proposed(stage, cm.read_meta(stage), "a" * 64)
    assert cm.picks_proposed(cm.read_meta(stage), "a" * 64) is True
    assert cm.picks_proposed(cm.read_meta(stage), "b" * 64) is False
    assert cm.picks_proposed(cm.read_meta(stage), "") is False
    cm.mark_proposed(stage, cm.read_meta(stage), "")
    assert cm.picks_proposed(cm.read_meta(stage), "a" * 64) is False


# ── frozen, landed, unsure, reopen ───────────────────────────────────────

STATES = [  # steps_done, failed_step, frozen, landed, unsure, reopened
    ([], "", False, [], "", False),
    ([], "kado_config", False, [], "", False),
    ([], "instructions_json", True, [], JSON_PATH, True),
    ([], "instructions_md", True, [], MD_PATH, False),
    (["instructions_json"], "", True, [JSON_PATH], "", False),
    (["instructions_json"], "kado_config", True, [JSON_PATH], "", False),
    (["instructions_json"], "instructions_md", True, [JSON_PATH], MD_PATH, False),
    (["instructions_json"], "instructions_json", True, [JSON_PATH], "", False),
    (["instructions_json", "instructions_md"], "", True, [JSON_PATH, MD_PATH], "", False),
]


@pytest.mark.parametrize("done, failed, frozen, landed, unsure, reopened", STATES)
def test_what_a_state_says_about_the_inbox(done, failed, frozen, landed, unsure, reopened):
    meta = _meta(steps_done=list(done), failed_step=failed)
    assert (meta.frozen(), cm.landed(meta), cm.unsure(meta)) == (frozen, landed, unsure)
    assert cm.reopen(meta) is reopened
    assert meta.frozen() is (frozen and not reopened)
    assert (meta.steps_done, meta.failed_step) == (done, "" if reopened else failed)


# ── list ─────────────────────────────────────────────────────────────────


def test_list_gives_note_number_of_items_and_time(tmp_path):
    _run(tmp_path, stem=OTHER, target="Recipes/Ramen.md", steps_done=["instructions_json"])
    _run(tmp_path, {"items.json": ITEMS})
    listing = cm.list_stages(tmp_path)
    created = "2027-01-02T10:15:00Z"
    assert listing.drafts == [
        {"stem": STEM, "target": TARGET, "items": 2, "created": created, "frozen": False},
        {"stem": OTHER, "target": "Recipes/Ramen.md", "items": 0, "created": created, "frozen": True}]
    assert listing.stale == []


def test_a_damaged_run_is_stale_and_other_names_are_ignored(tmp_path):
    assert cm.list_stages(tmp_path) == cm.ConnectListing([], [])
    stage = _run(tmp_path)
    (stage / "meta.json").write_text("{", encoding="utf-8")
    cm.stage_dir(tmp_path, OTHER).mkdir()
    (cm.stage_root(tmp_path) / "stray").mkdir()
    cm.write_view(tmp_path, "list")
    amend_meta.stage_dir(tmp_path, "2027-01-02_121500").mkdir(parents=True)
    assert cm.list_stages(tmp_path) == cm.ConnectListing([], [STEM, OTHER])


@pytest.mark.parametrize("backwards", [False, True])
def test_the_list_is_in_the_order_of_time(tmp_path, monkeypatch, backwards):
    for stem in (OTHER, STEM):
        _run(tmp_path, stem=stem)
    real = Path.iterdir
    monkeypatch.setattr(Path, "iterdir", lambda self: iter(sorted(real(self), reverse=backwards)))
    assert [d["stem"] for d in cm.list_stages(tmp_path).drafts] == [STEM, OTHER]


def test_damaged_items_keep_the_run_in_the_list(tmp_path):
    stage = _run(tmp_path, steps_done=["instructions_json"])
    (stage / "items.json").write_text("{", encoding="utf-8")
    (entry,) = cm.list_stages(tmp_path).drafts
    assert entry["items"] is None and entry["frozen"] is True


# ── remove ───────────────────────────────────────────────────────────────


def test_remove_leaves_no_file_of_the_run(tmp_path):
    stage = _run(tmp_path, {"note.md": MARKER, "candidates.md": MARKER, "items.json": ITEMS})
    cm.write_payloads(stage, {"instructions_json": MARKER, "instructions_md": MARKER})
    other = _run(tmp_path, stem=OTHER)
    assert cm.remove_stage(tmp_path, STEM) is True
    assert not stage.exists() and other.is_dir()
    assert cm.remove_stage(tmp_path, STEM) is False
    (other / "meta.json").unlink()
    assert cm.remove_stage(tmp_path, OTHER) is True


# ── a crash in the middle ────────────────────────────────────────────────


def _fail_on(monkeypatch, name: str, error: type[BaseException]) -> None:
    real = os.replace

    def replace(src, dst):
        if Path(dst).name == name:
            raise error("stopped")
        real(src, dst)

    monkeypatch.setattr(note_io.os, "replace", replace)


@pytest.mark.parametrize("name", ["note.md", "inventory.json", "meta.json"])
@pytest.mark.parametrize("error", [OSError, KeyboardInterrupt])
def test_a_new_stage_that_cannot_be_filled_is_gone(tmp_path, monkeypatch, name, error):
    _fail_on(monkeypatch, name, error)
    with pytest.raises(error):
        _run(tmp_path, {"note.md": MARKER, "inventory.json": {}})
    assert list(cm.stage_root(tmp_path).iterdir()) == []


def test_text_that_is_no_unicode_leaves_no_stage(tmp_path):
    with pytest.raises(ValueError):
        _run(tmp_path, {"note.md": f"{MARKER} \ud800"})
    assert list(cm.stage_root(tmp_path).iterdir()) == []


def test_meta_is_written_after_every_other_file(tmp_path, monkeypatch):
    order, real = [], os.replace
    monkeypatch.setattr(note_io.os, "replace", lambda s, d: (order.append(Path(d).name), real(s, d)))
    _run(tmp_path, {"note.md": "x", "inventory.json": {}})
    assert order == ["note.md", "inventory.json", "meta.json"]


def test_a_failed_write_keeps_the_old_file(tmp_path, monkeypatch):
    stage = _run(tmp_path, {"items.json": ITEMS})
    _fail_on(monkeypatch, "items.json", OSError)
    with pytest.raises(OSError):
        cm.write_file(stage, "items.json", {"items": []})
    assert cm.read_items(stage) == ITEMS
    assert sorted(p.name for p in stage.iterdir()) == ["items.json", "meta.json"]


# ── a new stem ───────────────────────────────────────────────────────────

FILES = {"note.md": "n\r\n", "shared-ctx.json": {"mocs": []}, "inventory.json": {"a": 1}, "moc-names.txt": "A\n",
         "candidates.md": "c", "picks.json": {"moc": None}, "items.json": ITEMS}


def test_restem_moves_every_file_but_the_payloads(tmp_path):
    old = _run(tmp_path, FILES)
    cm.write_payloads(old, {"instructions_json": "{}", "instructions_md": "x"})
    meta = cm.read_meta(old)
    cm.mark_proposed(old, meta, "a" * 64)
    stem, new = cm.restem_stage(tmp_path, meta)
    assert stem != STEM and meta.stem == stem and cm.read_meta(new) == meta
    assert {name: cm.read_file(new, name) for name in FILES} == FILES
    assert cm.picks_proposed(meta, "a" * 64) and not (new / "payloads.json").exists() and not old.exists()


@pytest.mark.parametrize("state", [{"steps_done": ["instructions_json"]}, {"failed_step": "instructions_json"}])
def test_a_frozen_run_gets_no_new_stem(tmp_path, state):
    old = _run(tmp_path, **state)
    with pytest.raises(ValueError):
        cm.restem_stage(tmp_path, cm.read_meta(old))
    assert [p.name for p in cm.stage_root(tmp_path).iterdir()] == [STEM]


@pytest.mark.parametrize("error", [OSError, KeyboardInterrupt])
def test_a_failed_restem_leaves_the_old_run_alone(tmp_path, monkeypatch, error):
    old = _run(tmp_path, FILES)
    meta = cm.read_meta(old)
    _fail_on(monkeypatch, "meta.json", error)
    with pytest.raises(error):
        cm.restem_stage(tmp_path, meta)
    assert meta.stem == STEM and cm.read_meta(old) == meta
    assert [p.name for p in cm.stage_root(tmp_path).iterdir()] == [STEM]


def test_restem_writes_meta_when_the_files_are_there(tmp_path, monkeypatch):
    old = _run(tmp_path, FILES)
    seen, real = [], os.replace

    def replace(src, dst):
        if Path(dst).name == "meta.json":
            seen.append({p.name for p in Path(dst).parent.iterdir()} - {"meta.json.tmp"})
        real(src, dst)

    monkeypatch.setattr(note_io.os, "replace", replace)
    cm.restem_stage(tmp_path, cm.read_meta(old))
    assert seen == [set(FILES)]


@pytest.mark.parametrize("error", [OSError, KeyboardInterrupt])
def test_an_old_stage_that_cannot_be_removed_is_stale(tmp_path, monkeypatch, error):
    """Two runs that can both be delivered would write two sets for the same changes."""
    meta = cm.read_meta(_run(tmp_path, FILES))

    def refuse(*_args, **_kw):
        raise error("x")
    monkeypatch.setattr(cm.shutil, "rmtree", refuse)
    with pytest.raises(error):
        cm.restem_stage(tmp_path, meta)
    listing = cm.list_stages(tmp_path)
    assert meta.stem != STEM and [draft["stem"] for draft in listing.drafts] == [meta.stem]
    assert listing.stale == [STEM]


@pytest.mark.parametrize("removed", [False, True], ids=["before", "after"])
@pytest.mark.parametrize("error", [OSError, KeyboardInterrupt])
def test_a_restem_that_stops_at_the_old_meta_leaves_one_run(tmp_path, monkeypatch, error, removed):
    """Whichever run has its meta.json is the one that stays, with every file."""
    meta = cm.read_meta(_run(tmp_path, FILES))
    unlink = Path.unlink

    def stop(path, *args, **kw):
        if path.parent.name == STEM and path.name == "meta.json":
            if removed:
                unlink(path, *args, **kw)
            raise error("x")
        unlink(path, *args, **kw)
    monkeypatch.setattr(Path, "unlink", stop)
    with pytest.raises(error):
        cm.restem_stage(tmp_path, meta)
    (draft,) = cm.list_stages(tmp_path).drafts
    assert draft["stem"] == meta.stem and (meta.stem == STEM) is not removed
    assert {name: cm.read_file(cm.stage_dir(tmp_path, meta.stem), name) for name in FILES} == FILES


# ── the three views ──────────────────────────────────────────────────────


def _leave_views(base: Path) -> list[Path]:
    """A view of each command, and what a killed write leaves beside it."""
    views = [base / "tomo-tmp" / command / name for command in ("amend", "note", "connect")
             for name in ("view.md", "view.md.tmp")]
    for view in views:
        view.parent.mkdir(parents=True, exist_ok=True)
        view.write_text(MARKER, encoding="utf-8")
    return views


def test_write_view_writes_the_view_of_the_design(tmp_path):
    _run(tmp_path)
    cm.write_view(tmp_path, "list\n")
    assert (tmp_path / "tomo-tmp" / "connect" / "view.md").read_text(encoding="utf-8") == "list\n"


def test_remove_view_removes_all_three_and_no_stage(tmp_path):
    stage = _run(tmp_path)
    views = _leave_views(tmp_path)
    amend_meta.remove_view(tmp_path)
    assert [v for v in views if v.exists()] == [] and stage.is_dir()
    amend_meta.remove_view(tmp_path)


CALLS = [("amend-instructions.py", ["drafts"])] + [
    (script, [command, "--stem", STEM]) for script in ("amend-instructions.py", "note-instructions.py")
    for command in ("stage", "deliver", "drop")] + [
    ("amend-instructions.py", ["new", "--target", "x.md", "--anchor", "A", "--kind", "insert"]),
    ("note-instructions.py", ["new", "--template", "t_note_tomo"]),
    *(("connect-instructions.py", argv) for argv in (
        ["drafts"], ["find", "--name", "x"], ["new", "--target", "x.md"], ["look", "--stem", STEM],
        ["candidates", "--stem", STEM], ["propose", "--stem", STEM], ["choose", "--stem", STEM, "1=drop"],
        ["deliver", "--stem", STEM], ["drop", "--stem", STEM]))]


@pytest.mark.parametrize("script, argv", CALLS, ids=lambda v: v if isinstance(v, str) else v[0])
def test_each_call_of_the_three_scripts_removes_all_three_views(tmp_path, script, argv):
    views = _leave_views(tmp_path)
    done = subprocess.run([sys.executable, str(SCRIPTS / script), *argv], cwd=tmp_path, capture_output=True,
                          text=True, timeout=60)
    assert "Traceback" not in done.stderr
    assert [v for v in views if v.exists()] == [], done.stderr


def test_shared_names_are_the_ones_of_the_neighbours():
    assert cm.STEPS == amend_meta.AMEND_STEPS and cm.VIEW_FILE == note_meta.VIEW_FILE
