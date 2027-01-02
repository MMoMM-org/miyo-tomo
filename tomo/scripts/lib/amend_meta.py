# amend_meta.py — stage state of one /amend draft and the amend stage listing.
# version: 0.4.0
"""Own ``tomo-tmp/amend/<stem>/meta.json`` and the listing of amend stages.

``amend-instructions.py`` writes the stage state (new, stage, deliver, drop)
and lists it (drafts). This module holds the field set, the frozen rule, the
shape check and the listing once, apart from ``/note``'s ``tomo-tmp/note/``.

Frozen: any amend step done, or ``failed_step`` naming an amend step (its
upload may have landed); ``kado_config`` does not freeze. ``staged_sha256``:
the draft.md the last ``stage`` checked (lib/note_meta.staged_sha256).

Listing: every stage with a readable meta.json is a draft, reported as
``{stem, target, anchor, kind, created, steps_done, failed_step, frozen}``;
one whose meta.json is missing or unusable is stale. Names that are not stems
(``view.md``, stray folders) are ignored.

``create_stage`` makes the stage directory of the first free stem from the
clock, trying one second later each time for up to a minute. ``restem_stage``
moves an unfrozen draft to a new stem: it writes the new stem into meta.json
and renames the stage, so there are never two drafts; payloads.json is not
carried over. If either fails, the draft keeps its old stem. ``finish_restems``
does the rename a cut call left out; call it before the stages are listed.
``step_targets`` names the two inbox files of a draft: ``<inbox><stem>_instructions.json`` and ``.md``. ``write_payloads`` and
``read_payloads`` keep the two inbox texts of a delivery in payloads.json;
``read_payloads`` raises MetaError when the file is missing or unusable.
``fill_stage`` writes section.md and meta.json into a new stage and removes
the stage when either write fails; ``read_draft`` returns draft.md or ``""``;
``remove_view`` removes the three approval views, ``view.md`` under
``tomo-tmp/amend/``, ``tomo-tmp/note/`` and ``tomo-tmp/connect/``, and a temp
file left beside one, so only one draft is ever shown; ``utc_now`` is the
``Z``-suffixed UTC second a draft records as created and generated.

For lib/connect_meta: ``stage_under``, ``create_under``, ``stems_under``,
``remove_under``, ``move_stage`` and ``finish_moves`` do the same for stages under another root, and
``state_problem`` checks the fields both kinds of meta.json share.

meta.json holds no note text: only paths, the heading and SHA-256 hashes.
Error messages name the problem class only, never a value read from meta.json.

Stdlib only.

Design notes: docs/tomo/scripts/lib/amend_meta.md
"""
from __future__ import annotations

import json
import os
import re
import shutil
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

from lib.note_io import atomic_write_text, remove_temps, temp_sibling
from lib import note_meta
from lib.note_meta import KADO_CONFIG, VIEW_FILE, MetaError, draw_stem  # noqa: F401 (re-exported)

STAGE_ROOT = Path("tomo-tmp") / "amend"
CONNECT_ROOT = Path("tomo-tmp") / "connect"
META_FILE = "meta.json"
SECTION_FILE = "section.md"
DRAFT_FILE = "draft.md"
PAYLOADS_FILE = "payloads.json"
STEP_SUFFIXES = {"instructions_json": "_instructions.json", "instructions_md": "_instructions.md"}
AMEND_STEPS = ("instructions_json", "instructions_md")
FAILED_STEPS = (KADO_CONFIG, *AMEND_STEPS)
KINDS = ("insert", "replace")
PLACEMENTS = ("inside", "before")

_STEM_ATTEMPTS = 60
_STEM_RE = re.compile(r"\d{4}-\d{2}-\d{2}_\d{6}")
_SHA_RE = re.compile(r"[0-9a-f]{64}")
_STR_FIELDS = ("stem", "run_id", "created", "generated", "inbox", "target",
               "anchor", "kind", "note_sha256", "section_sha256", "failed_step",
               "staged_sha256")
_REQUIRED_TEXT = ("stem", "target", "anchor")


@dataclass
class AmendMeta:
    stem: str
    run_id: str
    created: str
    generated: str
    inbox: str
    target: str
    anchor: str
    anchor_level: int
    kind: str
    placement: str | None
    note_sha256: str
    section_sha256: str
    note_modified: int | None = None
    profile: str | None = None
    steps_done: list[str] = field(default_factory=list)
    failed_step: str = ""
    staged_sha256: str = ""

    def frozen(self) -> bool:
        """True once any amend step is done or a step's upload may have landed."""
        return bool(self.steps_done) or self.failed_step in AMEND_STEPS


@dataclass
class AmendListing:
    drafts: list[dict]
    stale_stages: list[str]


def stage_root(base: Path) -> Path:
    """Return ``<base>/tomo-tmp/amend``."""
    return Path(base) / STAGE_ROOT


def stage_under(root: Path, stem: str) -> Path:
    """Return the directory of ``stem`` under ``root``; ValueError on a malformed stem."""
    if not isinstance(stem, str) or not _STEM_RE.fullmatch(stem):
        raise ValueError("malformed stem (want YYYY-MM-DD_HHMMSS)")
    return root / stem


def stage_dir(base: Path, stem: str) -> Path:
    """Return the stage directory of ``stem``; ValueError on a malformed stem."""
    return stage_under(stage_root(base), stem)


def create_under(root: Path, now: datetime | None = None) -> tuple[str, Path]:
    """Create the directory of the first free stem from ``now`` on; FileExistsError after a minute."""
    start = now or datetime.now()
    for offset in range(_STEM_ATTEMPTS):
        stem = draw_stem(start + timedelta(seconds=offset))
        stage = stage_under(root, stem)
        try:
            stage.mkdir(parents=True, exist_ok=False)
        except FileExistsError:
            continue
        return stem, stage
    raise FileExistsError("no free stem within a minute of now")


def create_stage(base: Path, now: datetime | None = None) -> tuple[str, Path]:
    """Create the stage directory of the first free stem from ``now`` on."""
    return create_under(stage_root(base), now)


def utc_now() -> str:
    """The current UTC time to the second, ``Z``-suffixed: a draft's created and generated."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def fill_stage(stage: Path, context: str, meta: AmendMeta) -> None:
    """Write section.md and meta.json into a new stage; on failure remove the stage and re-raise."""
    try:
        atomic_write_text(Path(stage) / SECTION_FILE, context)
        write_meta(stage, meta)
    except OSError:
        shutil.rmtree(stage, ignore_errors=True)
        raise


def read_draft(stage: Path) -> str:
    """draft.md of a stage; ``""`` when the model has not written one."""
    path = Path(stage) / DRAFT_FILE
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def remove_view(base: Path) -> None:
    """Remove the views of /amend, /note and /connect and their temp files; no error when absent."""
    views = [root / VIEW_FILE for root in (stage_root(base), note_meta.stage_root(base), Path(base) / CONNECT_ROOT)]
    remove_temps(temp_sibling(view) for view in views)
    for view in views:
        view.unlink(missing_ok=True)


def move_stage(root: Path, meta, load: Callable[[Path], Any]) -> tuple[str, Path]:
    """Give ``meta``'s stage a new stem; cut short, one run is left, or one ``finish_moves`` completes.

    ``load``: reads a usable meta.json, whatever stem it names.
    """
    old = stage_under(root, meta.stem)
    stem, stage = create_under(root)
    old_stem, meta.stem = meta.stem, stem
    try:
        (old / PAYLOADS_FILE).unlink(missing_ok=True)
        write_meta(old, meta)                        # from here on the old stem is no run any more
        os.rename(old, stage)                        # onto the empty folder create_under reserved
    except BaseException:
        if old.is_dir():                             # not moved
            meta.stem = old_stem
            if load(old).stem != old_stem:
                write_meta(old, meta)
            shutil.rmtree(stage, ignore_errors=True)
        raise
    return stem, stage


def finish_moves(root: Path, load: Callable[[Path], Any]) -> None:
    """Rename each stage whose meta.json names another stem onto the empty folder ``move_stage`` reserved for it."""
    for stem in stems_under(root):
        old = root / stem
        try:
            meta = load(old)
            stage = stage_under(root, meta.stem)
        except (MetaError, ValueError):
            continue
        reserved = stage.is_dir() and not any(stage.iterdir())
        if reserved and not meta.frozen() and not old.is_symlink() and not stage.is_symlink():
            os.rename(old, stage)


def restem_stage(base: Path, meta: AmendMeta) -> tuple[str, Path]:
    """Move ``meta``'s stage to a new stem."""
    return move_stage(stage_root(base), meta, _load_meta)


def finish_restems(base: Path) -> None:
    """Finish a ``restem_stage`` that was cut short."""
    finish_moves(stage_root(base), _load_meta)


def step_targets(meta: AmendMeta) -> dict[str, str]:
    """The inbox path of each amend step, at the top level of the inbox recorded at new."""
    return {step: f"{meta.inbox}{meta.stem}{STEP_SUFFIXES[step]}" for step in AMEND_STEPS}


def write_payloads(stage: Path, payloads: dict[str, str]) -> None:
    """Store the inbox text of each amend step, atomically."""
    atomic_write_text(Path(stage) / PAYLOADS_FILE, json.dumps(payloads, ensure_ascii=False))


def read_payloads(stage: Path) -> dict[str, str]:
    """The stored inbox text of each amend step; MetaError when missing or unusable."""
    try:
        raw = json.loads((Path(stage) / PAYLOADS_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise MetaError(f"{PAYLOADS_FILE} unusable ({type(exc).__name__})") from exc
    if not isinstance(raw, dict) or not all(isinstance(raw.get(s), str) for s in AMEND_STEPS):
        raise MetaError(f"{PAYLOADS_FILE} unusable: not one text per step")
    return raw


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def state_problem(raw: dict) -> str | None:
    """The problem class of the profile, the steps or the staged hash; None when they are usable."""
    if raw.get("profile") is not None and not isinstance(raw["profile"], str):
        return "profile is neither a string nor null"
    if raw.get("note_modified") is not None and not _is_int(raw["note_modified"]):
        return "note_modified is neither an integer nor null"
    steps = raw.get("steps_done", [])
    if (not isinstance(steps, list)
            or not all(isinstance(s, str) and s in AMEND_STEPS for s in steps)
            or len(set(steps)) != len(steps)):
        return "steps_done is not a list of distinct known steps"
    if raw.get("failed_step") and raw["failed_step"] not in FAILED_STEPS:
        return "failed_step is not a known step"
    if not note_meta.staged_sha256_ok(raw.get("staged_sha256", "")):
        return "staged_sha256 is not a SHA-256 hex digest"
    return None


def _anchor_problem(raw: dict) -> str | None:
    if not _is_int(raw["anchor_level"]) or not 1 <= raw["anchor_level"] <= 6:
        return "anchor_level is not an integer from 1 to 6"
    if raw["kind"] not in KINDS:
        return "kind is not insert or replace"
    if raw["kind"] == "replace" and raw["placement"] is not None:
        return "a replace carries a placement"
    if raw["kind"] == "insert" and raw["placement"] not in PLACEMENTS:
        return "an insert has no known placement"
    return None


def _shape_problem(raw: dict, stem: str) -> str | None:
    """Return the problem class of a meta.json object, None when it is usable."""
    if any(not isinstance(raw.get(k, ""), str) for k in _STR_FIELDS):
        return "a text field is not a string"
    if not all(raw[k] for k in _REQUIRED_TEXT):
        return "a required text field is empty"
    problem = state_problem(raw) or _anchor_problem(raw)
    if problem:
        return problem
    if not all(_SHA_RE.fullmatch(raw[k]) for k in ("note_sha256", "section_sha256")):
        return "a fingerprint is not a SHA-256 hex digest"
    if raw["stem"] != stem:
        return "stem does not match the stage directory"
    return None


def read_meta(stage: Path) -> AmendMeta:
    """Load meta.json from a stage directory; MetaError when unusable or mistyped."""
    return _load_meta(stage, Path(stage).name)


def _load_meta(stage: Path, stem: str | None = None) -> AmendMeta:
    """``read_meta`` for a meta.json that must name ``stem``; without one, whatever stem it names."""
    try:
        raw = json.loads((Path(stage) / META_FILE).read_text(encoding="utf-8"))
        meta = AmendMeta(**raw)
    except (OSError, ValueError, TypeError) as exc:
        raise MetaError(f"{META_FILE} unusable ({type(exc).__name__})") from exc
    problem = _shape_problem(raw, meta.stem if stem is None else stem)
    if problem:
        raise MetaError(f"{META_FILE} unusable: {problem}")
    return meta


def write_meta(stage: Path, meta: AmendMeta) -> None:
    """Serialise first, then write meta.json atomically (temp file, then replace)."""
    text = json.dumps(asdict(meta), indent=2) + "\n"
    atomic_write_text(Path(stage) / META_FILE, text)


def _draft_entry(meta: AmendMeta) -> dict:
    return {
        "stem": meta.stem, "target": meta.target, "anchor": meta.anchor,
        "kind": meta.kind, "created": meta.created,
        "steps_done": list(meta.steps_done), "failed_step": meta.failed_step,
        "frozen": meta.frozen(),
    }


def stems_under(root: Path) -> list[str]:
    """The stems that have a directory under ``root``, oldest first."""
    if not root.is_dir():
        return []
    return sorted(p.name for p in root.iterdir() if p.is_dir() and _STEM_RE.fullmatch(p.name))


def list_stages(base: Path) -> AmendListing:
    """List amend stages by stem: readable ones as drafts, the rest as stale."""
    root = stage_root(base)
    drafts, stale = [], []
    for stem in stems_under(root):
        try:
            drafts.append(_draft_entry(read_meta(root / stem)))
        except MetaError:
            stale.append(stem)
    return AmendListing(drafts=drafts, stale_stages=stale)


def remove_under(root: Path, stem: str) -> bool:
    """Remove the directory of ``stem`` under ``root``; False when it did not exist."""
    stage = stage_under(root, stem)
    if not stage.is_dir():
        return False
    shutil.rmtree(stage)
    return True


def remove_stage(base: Path, stem: str) -> bool:
    """Remove the stage directory of ``stem``; False when it did not exist."""
    return remove_under(stage_root(base), stem)
