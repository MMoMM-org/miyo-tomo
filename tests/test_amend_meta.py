#!/usr/bin/env python3
# version: 0.1.4
"""test_amend_meta.py — Behavioural tests for lib.amend_meta (spec 051 T1.2).

Covers the stage state owner for tomo-tmp/amend/<stem>/meta.json:
- meta.json round trip of every AmendMeta field
- frozen(): any step done, or failed_step naming an amend step (kado_config
  does not freeze)
- stage root tomo-tmp/amend/, never listing tomo-tmp/note/ stages
- listing: drafts in the CLI `drafts` shape, unusable meta.json as stale
- read_meta rejects mistyped fields and a broken kind/placement pairing
- meta.json carries no note text
- remove_stage on a missing directory is a no-op
- a failing write_meta leaves no partial meta.json
- create_stage draws the next free stem from the clock (T2.1)
"""
from __future__ import annotations

import hashlib
import json
import sys
from dataclasses import asdict, fields
from datetime import datetime, timedelta
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).parent.parent / "tomo" / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from lib import amend_meta, note_meta  # noqa: E402
from lib.amend_meta import AmendMeta, MetaError  # noqa: E402

STEM = "2026-12-22_101500"
OTHER_STEM = "2026-12-22_111500"
MARKER = "AMEND-PRIVACY-MARKER-7f3a"
DRAFT_KEYS = {"stem", "target", "anchor", "kind", "created",
              "steps_done", "failed_step", "frozen"}


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _meta(**overrides) -> AmendMeta:
    values = dict(
        stem=STEM,
        run_id="2026-12-22T10-15-00Z-abc123",
        created="2026-12-22T10:15:00Z",
        generated="2026-12-22T10:16:00Z",
        profile="miyo",
        inbox="100 Inbox/",
        target="Atlas/Books/Ikigai.md",
        anchor="Hintergrund: Ikigai",
        anchor_level=2,
        kind="insert",
        placement="inside",
        note_sha256=_sha("note"),
        section_sha256=_sha("section"),
        note_modified=1766398500000,
    )
    values.update(overrides)
    return AmendMeta(**values)


def _write(tmp_path: Path, meta: AmendMeta) -> Path:
    stage = amend_meta.stage_dir(tmp_path, meta.stem)
    stage.mkdir(parents=True)
    amend_meta.write_meta(stage, meta)
    return stage


def _write_raw(tmp_path: Path, stem: str, raw) -> Path:
    stage = amend_meta.stage_dir(tmp_path, stem)
    stage.mkdir(parents=True)
    text = raw if isinstance(raw, str) else json.dumps(raw)
    (stage / "meta.json").write_text(text, encoding="utf-8")
    return stage


# --- round trip ---------------------------------------------------------


def test_round_trip_keeps_every_field(tmp_path):
    meta = _meta(kind="replace", placement=None, anchor_level=6,
                 steps_done=["instructions_json"], failed_step="instructions_md",
                 profile=None, note_modified=None)
    stage = _write(tmp_path, meta)
    assert amend_meta.read_meta(stage) == meta


def test_round_trip_insert_before(tmp_path):
    meta = _meta(placement="before", anchor_level=1)
    assert amend_meta.read_meta(_write(tmp_path, meta)) == meta


# --- frozen -------------------------------------------------------------


def test_fresh_meta_is_not_frozen():
    assert _meta().frozen() is False


@pytest.mark.parametrize("step", amend_meta.AMEND_STEPS)
def test_frozen_after_any_step_done(step):
    meta = _meta()
    note_meta.mark_step_done(meta, step, steps=amend_meta.AMEND_STEPS)
    assert meta.frozen() is True


@pytest.mark.parametrize("step", amend_meta.AMEND_STEPS)
def test_frozen_after_recorded_failed_step(step):
    meta = _meta()
    note_meta.mark_step_failed(meta, step, steps=amend_meta.AMEND_STEPS)
    assert meta.frozen() is True


def test_kado_config_failure_does_not_freeze():
    meta = _meta()
    note_meta.mark_step_failed(meta, note_meta.KADO_CONFIG, steps=amend_meta.AMEND_STEPS)
    assert meta.frozen() is False


def test_amend_steps_are_the_two_instruction_files():
    assert amend_meta.AMEND_STEPS == ("instructions_json", "instructions_md")


# --- stage root and listing ---------------------------------------------


def test_stage_root_is_tomo_tmp_amend(tmp_path):
    assert amend_meta.stage_root(tmp_path) == tmp_path / "tomo-tmp" / "amend"
    assert amend_meta.stage_dir(tmp_path, STEM) == tmp_path / "tomo-tmp" / "amend" / STEM


def test_listing_never_includes_note_stages(tmp_path):
    note_stage = note_meta.stage_dir(tmp_path, OTHER_STEM)
    note_stage.mkdir(parents=True)
    (note_stage / "meta.json").write_text("{}", encoding="utf-8")
    _write(tmp_path, _meta())
    listing = amend_meta.list_stages(tmp_path)
    assert [d["stem"] for d in listing.drafts] == [STEM]
    assert listing.stale_stages == []


def test_listing_without_stage_root_is_empty(tmp_path):
    listing = amend_meta.list_stages(tmp_path)
    assert listing.drafts == [] and listing.stale_stages == []


def test_listing_entry_has_cli_drafts_shape(tmp_path):
    meta = _meta(steps_done=["instructions_json"])
    _write(tmp_path, meta)
    (entry,) = amend_meta.list_stages(tmp_path).drafts
    assert set(entry) == DRAFT_KEYS
    assert entry == {
        "stem": STEM, "target": meta.target, "anchor": meta.anchor,
        "kind": "insert", "created": meta.created,
        "steps_done": ["instructions_json"], "failed_step": "", "frozen": True,
    }


def test_listing_sorts_by_stem_and_lists_two_drafts_on_one_target(tmp_path):
    _write(tmp_path, _meta(stem=OTHER_STEM, anchor="Second"))
    _write(tmp_path, _meta(anchor="First"))
    drafts = amend_meta.list_stages(tmp_path).drafts
    assert [(d["stem"], d["anchor"]) for d in drafts] == [(STEM, "First"), (OTHER_STEM, "Second")]


def test_listing_ignores_view_file_and_non_stem_dirs(tmp_path):
    root = amend_meta.stage_root(tmp_path)
    (root / "not-a-stem").mkdir(parents=True)
    (root / "view.md").write_text("view", encoding="utf-8")
    listing = amend_meta.list_stages(tmp_path)
    assert listing.drafts == [] and listing.stale_stages == []


@pytest.mark.parametrize("raw", [None, "{not json", {"stem": STEM}])
def test_listing_reports_unreadable_meta_as_stale(tmp_path, raw):
    if raw is None:
        amend_meta.stage_dir(tmp_path, STEM).mkdir(parents=True)
    else:
        _write_raw(tmp_path, STEM, raw)
    _write(tmp_path, _meta(stem=OTHER_STEM))
    listing = amend_meta.list_stages(tmp_path)
    assert listing.stale_stages == [STEM]
    assert [d["stem"] for d in listing.drafts] == [OTHER_STEM]


# --- read_meta validation ----------------------------------------------


def test_malformed_stem_raises_value_error(tmp_path):
    with pytest.raises(ValueError):
        amend_meta.stage_dir(tmp_path, "../escape")


def test_stem_mismatch_is_meta_error(tmp_path):
    raw = asdict(_meta(stem=OTHER_STEM))
    stage = _write_raw(tmp_path, STEM, raw)
    with pytest.raises(MetaError):
        amend_meta.read_meta(stage)


BAD_FIELDS = [
    {"target": 5},
    {"anchor": None},
    {"target": ""},
    {"anchor": ""},
    {"note_modified": True},
    {"anchor_level": 2.0},
    {"note_sha256": "A" * 64},
    {"section_sha256": "A" * 64},
    {"anchor_level": 0},
    {"anchor_level": 7},
    {"anchor_level": "2"},
    {"anchor_level": True},
    {"kind": "append"},
    {"placement": "after"},
    {"kind": "insert", "placement": None},
    {"kind": "replace", "placement": "inside"},
    {"note_sha256": "abc"},
    {"section_sha256": "Z" * 64},
    {"note_modified": "1766"},
    {"profile": 3},
    {"steps_done": ["note"]},
    {"steps_done": ["instructions_json", "instructions_json"]},
    {"steps_done": "instructions_json"},
    {"failed_step": "source_mark"},
]


@pytest.mark.parametrize("bad", BAD_FIELDS, ids=lambda b: "-".join(f"{k}={v}" for k, v in b.items()))
def test_read_meta_rejects_mistyped_or_inconsistent_fields(tmp_path, bad):
    raw = asdict(_meta())
    raw.update(bad)
    stage = _write_raw(tmp_path, STEM, raw)
    with pytest.raises(MetaError):
        amend_meta.read_meta(stage)


def test_read_meta_rejects_empty_stem_with_class_only_message(tmp_path):
    # An empty stem cannot name a stage directory; read it from a valid one.
    raw = asdict(_meta(stem=""))
    stage = _write_raw(tmp_path, STEM, raw)
    with pytest.raises(MetaError) as err:
        amend_meta.read_meta(stage)
    assert str(err.value) == "meta.json unusable: a required text field is empty"


@pytest.mark.parametrize("key", ["target", "anchor"])
def test_empty_required_text_message_names_class_only(tmp_path, key):
    raw = asdict(_meta())
    raw[key] = ""
    stage = _write_raw(tmp_path, STEM, raw)
    with pytest.raises(MetaError) as err:
        amend_meta.read_meta(stage)
    assert str(err.value) == "meta.json unusable: a required text field is empty"


def test_read_meta_fills_defaults_for_absent_defaulted_keys(tmp_path):
    raw = asdict(_meta())
    for key in ("steps_done", "failed_step", "profile", "note_modified"):
        del raw[key]
    meta = amend_meta.read_meta(_write_raw(tmp_path, STEM, raw))
    assert (meta.steps_done, meta.failed_step, meta.profile, meta.note_modified) == ([], "", None, None)


def test_read_meta_accepts_kado_config_failed_step(tmp_path):
    meta = _meta(failed_step=note_meta.KADO_CONFIG)
    assert amend_meta.read_meta(_write(tmp_path, meta)) == meta


def test_meta_error_never_echoes_a_value(tmp_path):
    raw = asdict(_meta())
    raw["kind"] = MARKER
    stage = _write_raw(tmp_path, STEM, raw)
    with pytest.raises(MetaError) as err:
        amend_meta.read_meta(stage)
    assert MARKER not in str(err.value)


# --- privacy ------------------------------------------------------------


def test_amend_meta_field_set_is_pinned():
    """meta.json holds no note text: the field set carries only identity,
    paths, the heading, fingerprints and step state. A new field that could
    carry note or section text (e.g. ``section_text``) breaks this pin."""
    assert {f.name for f in fields(AmendMeta)} == {
        "stem", "run_id", "created", "generated", "profile", "inbox", "target",
        "anchor", "anchor_level", "kind", "placement", "note_sha256",
        "section_sha256", "note_modified", "steps_done", "failed_step", "staged_sha256",
    }


# --- remove_stage --------------------------------------------------------


def test_remove_stage_on_missing_directory_is_noop(tmp_path):
    assert amend_meta.remove_stage(tmp_path, STEM) is False


def test_remove_stage_removes_directory(tmp_path):
    stage = _write(tmp_path, _meta())
    (stage / "draft.md").write_text("draft", encoding="utf-8")
    assert amend_meta.remove_stage(tmp_path, STEM) is True
    assert not stage.exists()


# --- atomic write ----------------------------------------------------------


def test_failing_replace_keeps_previous_meta_and_no_temp(tmp_path, monkeypatch):
    stage = _write(tmp_path, _meta())
    before = (stage / "meta.json").read_bytes()

    def boom(*_a, **_k):
        raise OSError("disk full")

    monkeypatch.setattr("lib.note_io.os.replace", boom)
    with pytest.raises(OSError):
        amend_meta.write_meta(stage, _meta(steps_done=["instructions_json"]))
    assert (stage / "meta.json").read_bytes() == before
    assert sorted(p.name for p in stage.iterdir()) == ["meta.json"]


def test_unserialisable_meta_writes_nothing(tmp_path):
    stage = amend_meta.stage_dir(tmp_path, STEM)
    stage.mkdir(parents=True)
    with pytest.raises(TypeError):
        amend_meta.write_meta(stage, _meta(note_modified=object()))
    assert list(stage.iterdir()) == []


# ── create_stage (T2.1) ──────────────────────────────────────────────────

NOW = datetime(2026, 12, 22, 10, 15, 0)


def test_create_stage_makes_the_stem_of_now(tmp_path):
    stem, stage = amend_meta.create_stage(tmp_path, now=NOW)
    assert stem == STEM
    assert stage == amend_meta.stage_dir(tmp_path, STEM) and stage.is_dir()


def test_create_stage_skips_a_taken_second(tmp_path):
    amend_meta.stage_dir(tmp_path, STEM).mkdir(parents=True)
    stem, stage = amend_meta.create_stage(tmp_path, now=NOW)
    assert stem == "2026-12-22_101501" and stage.is_dir()
    assert sorted(p.name for p in amend_meta.stage_root(tmp_path).iterdir()) == [
        STEM, "2026-12-22_101501"]


def test_create_stage_gives_up_after_a_minute_of_taken_stems(tmp_path):
    for offset in range(60):
        amend_meta.stage_dir(tmp_path, note_meta.draw_stem(
            NOW + timedelta(seconds=offset))).mkdir(parents=True)
    with pytest.raises(FileExistsError):
        amend_meta.create_stage(tmp_path, now=NOW)
    assert len(list(amend_meta.stage_root(tmp_path).iterdir())) == 60


# --- remove_view: the two approval views are exclusive ------------------


def test_remove_view_removes_the_amend_and_the_note_view(tmp_path):
    views = [amend_meta.stage_root(tmp_path) / "view.md", note_meta.stage_root(tmp_path) / "view.md"]
    for view in views:
        view.parent.mkdir(parents=True, exist_ok=True)
        view.write_text("view", encoding="utf-8")
    amend_meta.remove_view(tmp_path)
    assert [view.exists() for view in views] == [False, False]


def test_remove_view_without_any_view_is_no_error(tmp_path):
    amend_meta.remove_view(tmp_path)
    assert not amend_meta.stage_root(tmp_path).exists()


# --- T4.6: kado_config never unfreezes; the staged draft's hash ---------


@pytest.mark.parametrize("step", amend_meta.AMEND_STEPS)
def test_kado_config_never_replaces_an_amend_step_whose_upload_may_have_landed(step):
    """kado_config never replaces a recorded amend step: the draft stays frozen."""
    meta = _meta()
    note_meta.mark_step_failed(meta, step, steps=amend_meta.AMEND_STEPS)
    note_meta.mark_step_failed(meta, note_meta.KADO_CONFIG, steps=amend_meta.AMEND_STEPS)
    assert meta.failed_step == step and meta.frozen() is True


def test_staged_sha256_round_trips_and_a_non_digest_is_unusable(tmp_path):
    """staged_sha256 round-trips; a value that is not a SHA-256 digest is unusable."""
    stage = _write(tmp_path, _meta(staged_sha256=_sha("draft\n")))
    assert amend_meta.read_meta(stage).staged_sha256 == _sha("draft\n")
    raw = json.loads((stage / "meta.json").read_text(encoding="utf-8"))
    raw["staged_sha256"] = "not-a-digest"
    (stage / "meta.json").write_text(json.dumps(raw), encoding="utf-8")
    with pytest.raises(MetaError):
        amend_meta.read_meta(stage)
