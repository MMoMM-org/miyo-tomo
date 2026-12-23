# amend_meta.py — stage state of one /amend draft and the amend stage listing.
# version: 0.1.2
"""Own ``tomo-tmp/amend/<stem>/meta.json`` and the listing of amend stages.

``amend-instructions.py`` writes the stage state (new, stage, deliver, drop)
and lists it (drafts). This module holds the field set, the frozen rule, the
shape check and the listing once, apart from ``/note``'s ``tomo-tmp/note/``.

Frozen: any amend step done, or ``failed_step`` naming an amend step (its
upload may have landed); ``kado_config`` does not freeze.

Listing: every stage with a readable meta.json is a draft, reported as
``{stem, target, anchor, kind, created, steps_done, failed_step, frozen}``;
one whose meta.json is missing or unusable is stale. Names that are not stems
(``view.md``, stray folders) are ignored.

``create_stage`` makes the stage directory of the first free stem from the
clock, trying one second later each time for up to a minute.

meta.json holds no note text: only paths, the heading and SHA-256 hashes.
Error messages name the problem class only, never a value read from meta.json.

Stdlib only.

Design notes: docs/tomo/scripts/lib/amend_meta.md
"""
from __future__ import annotations

import json
import re
import shutil
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

from lib.note_io import atomic_write_text
from lib.note_meta import KADO_CONFIG, MetaError, draw_stem  # noqa: F401 (MetaError re-exported)

STAGE_ROOT = Path("tomo-tmp") / "amend"
META_FILE = "meta.json"
AMEND_STEPS = ("instructions_json", "instructions_md")
FAILED_STEPS = (KADO_CONFIG, *AMEND_STEPS)
KINDS = ("insert", "replace")
PLACEMENTS = ("inside", "before")

_STEM_ATTEMPTS = 60
_STEM_RE = re.compile(r"\d{4}-\d{2}-\d{2}_\d{6}")
_SHA_RE = re.compile(r"[0-9a-f]{64}")
_STR_FIELDS = ("stem", "run_id", "created", "generated", "inbox", "target",
               "anchor", "kind", "note_sha256", "section_sha256", "failed_step")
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


def stage_dir(base: Path, stem: str) -> Path:
    """Return the stage directory of ``stem``; ValueError on a malformed stem."""
    if not isinstance(stem, str) or not _STEM_RE.fullmatch(stem):
        raise ValueError("malformed stem (want YYYY-MM-DD_HHMMSS)")
    return stage_root(base) / stem


def create_stage(base: Path, now: datetime | None = None) -> tuple[str, Path]:
    """Create the stage directory of the first free stem from ``now`` on; FileExistsError after a minute."""
    start = now or datetime.now()
    for offset in range(_STEM_ATTEMPTS):
        stem = draw_stem(start + timedelta(seconds=offset))
        stage = stage_dir(base, stem)
        try:
            stage.mkdir(parents=True, exist_ok=False)
        except FileExistsError:
            continue
        return stem, stage
    raise FileExistsError("no free stem within a minute of now")


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _optional_problem(raw: dict) -> str | None:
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
    problem = _optional_problem(raw) or _anchor_problem(raw)
    if problem:
        return problem
    if not all(_SHA_RE.fullmatch(raw[k]) for k in ("note_sha256", "section_sha256")):
        return "a fingerprint is not a SHA-256 hex digest"
    if raw["stem"] != stem:
        return "stem does not match the stage directory"
    return None


def read_meta(stage: Path) -> AmendMeta:
    """Load meta.json from a stage directory; MetaError when unusable or mistyped."""
    try:
        raw = json.loads((Path(stage) / META_FILE).read_text(encoding="utf-8"))
        meta = AmendMeta(**raw)
    except (OSError, ValueError, TypeError) as exc:
        raise MetaError(f"{META_FILE} unusable ({type(exc).__name__})") from exc
    problem = _shape_problem(raw, Path(stage).name)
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


def list_stages(base: Path) -> AmendListing:
    """List amend stages by stem: readable ones as drafts, the rest as stale."""
    root = stage_root(base)
    stems = sorted(p.name for p in root.iterdir()
                   if p.is_dir() and _STEM_RE.fullmatch(p.name)) if root.is_dir() else []
    drafts, stale = [], []
    for stem in stems:
        try:
            drafts.append(_draft_entry(read_meta(root / stem)))
        except MetaError:
            stale.append(stem)
    return AmendListing(drafts=drafts, stale_stages=stale)


def remove_stage(base: Path, stem: str) -> bool:
    """Remove the stage directory of ``stem``; False when it did not exist."""
    stage = stage_dir(base, stem)
    if not stage.is_dir():
        return False
    shutil.rmtree(stage)
    return True
