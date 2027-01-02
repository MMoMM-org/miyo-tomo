# connect_meta.py — the working files of one /connect run and the list of unfinished runs.
# version: 0.2.0
"""Own ``tomo-tmp/connect/<stem>/`` and ``tomo-tmp/connect/view.md`` (spec 053 T2.5).

    stem, stage = create_stage(base)                 # base: the instance root; stage: the folder of the run
    fill_stage(stage, {"note.md": text, "inventory.json": {...}}, ConnectMeta(stem=stem, ...))
    write_file(stage, name, value)                   # name from FILES; a .json takes a value, any other name a text
    read_file(stage, name, missing=...)              # ``missing`` is the answer when there is no such file
    read_items(stage)                                # items.json, {"items": [...], ...}; {"items": []} before the first
    mark_proposed(stage, meta)                       # records picks.json as the one shown, and writes meta.json
    picks_proposed(stage, meta)                      # False when picks.json changed since, or was never shown
    write_view(base, text)                           # removed by amend_meta.remove_view
    read_view(base)                                  # its text, None when there is none or it cannot be read
    list_stages(base)                                # .drafts [{stem, target, items, created, frozen}], .stale [stem]
    remove_stage(base, stem)                         # False when there was none; also for a stale one
    restem_stage(base, meta)                         # a new stem for a run that is not frozen; (stem, stage)

The state of a delivery: ``meta.frozen()`` when a file landed or may have. ``landed(meta)``: inbox paths of the files that
did. ``unsure(meta)``: the path of the one that may have, "" when none; ask Kado. ``reopen(meta)``: call it when the
unsure file is not in the inbox; True when the run is no longer frozen. It does not write meta.json.

``read_meta``, ``write_meta``, ``step_targets``, ``write_payloads`` and ``read_payloads`` work as in lib/amend_meta.
``items`` is None in the list when items.json is damaged.
A file that is missing or damaged raises MetaError with its name and the class of the problem, never with its content.
A malformed stem, a file name that is not in FILES and a new stem for a frozen run raise ValueError.

Stdlib only. Design notes: docs/tomo/scripts/lib/connect_meta.md
"""
from __future__ import annotations

import json
import shutil
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Mapping

from lib import amend_meta
from lib.amend_meta import (  # noqa: F401 (partly re-exported)
    CONNECT_ROOT, META_FILE, VIEW_FILE, MetaError, read_payloads, step_targets, utc_now, write_meta, write_payloads,
)
from lib.note_io import atomic_write_text
from lib.note_meta import staged_matches, staged_sha256
from lib.note_paths import vault_folder, vault_note

STEPS = amend_meta.AMEND_STEPS
NOTE_FILE = "note.md"
SHARED_CTX_FILE = "shared-ctx.json"
INVENTORY_FILE = "inventory.json"
MOC_NAMES_FILE = "moc-names.txt"
CANDIDATES_FILE = "candidates.md"
PICKS_FILE = "picks.json"
ITEMS_FILE = "items.json"
FILES = (NOTE_FILE, SHARED_CTX_FILE, INVENTORY_FILE, MOC_NAMES_FILE, CANDIDATES_FILE, PICKS_FILE, ITEMS_FILE)

_TEXT_FIELDS = ("stem", "run_id", "created", "generated", "inbox", "target", "failed_step", "staged_sha256")
_RAISE = object()


@dataclass
class ConnectMeta:
    stem: str
    run_id: str
    created: str
    generated: str
    inbox: str
    target: str
    profile: str | None = None
    steps_done: list[str] = field(default_factory=list)
    failed_step: str = ""
    staged_sha256: str = ""     # picks.json as last proposed

    def frozen(self) -> bool:
        """True once a file landed in the inbox or may have."""
        return bool(self.steps_done) or self.failed_step in STEPS


@dataclass
class ConnectListing:
    drafts: list[dict]
    stale: list[str]


# ── the folder ───────────────────────────────────────────────────────────


def stage_root(base: Path) -> Path:
    """Return ``<base>/tomo-tmp/connect``."""
    return Path(base) / CONNECT_ROOT


def stage_dir(base: Path, stem: str) -> Path:
    """Return the folder of ``stem``; ValueError on a malformed stem."""
    return amend_meta.stage_under(stage_root(base), stem)


def create_stage(base: Path, now: datetime | None = None) -> tuple[str, Path]:
    """Create the folder of the first free stem from ``now`` on."""
    return amend_meta.create_under(stage_root(base), now)


def fill_stage(stage: Path, files: Mapping[str, Any], meta: ConnectMeta) -> None:
    """Write ``files``, then meta.json, into a new stage; when that is cut short, remove the stage and re-raise."""
    try:
        for name, value in files.items():
            write_file(stage, name, value)
        write_meta(stage, meta)
    except BaseException:
        shutil.rmtree(stage, ignore_errors=True)
        raise


def remove_stage(base: Path, stem: str) -> bool:
    """Remove the folder of ``stem`` with every file in it; False when it did not exist."""
    return amend_meta.remove_under(stage_root(base), stem)


def restem_stage(base: Path, meta: ConnectMeta) -> tuple[str, Path]:
    """Move a run that is not frozen to a new stem, without payloads.json; the old stage goes last."""
    if meta.frozen():
        raise ValueError("a frozen run keeps its stem")
    old_stem, old = meta.stem, stage_dir(base, meta.stem)
    stem, stage = create_stage(base)
    try:
        for name in FILES:
            if (old / name).is_file():
                shutil.copyfile(old / name, stage / name)
        meta.stem = stem
        write_meta(stage, meta)
    except BaseException:
        meta.stem = old_stem
        shutil.rmtree(stage, ignore_errors=True)
        raise
    shutil.rmtree(old)
    return stem, stage


# ── the files ────────────────────────────────────────────────────────────


def _checked(name: str) -> str:
    if name not in FILES:
        raise ValueError("not a file of a connect stage")
    return name


def _load(stage: Path, name: str) -> Any:
    try:
        text = (Path(stage) / name).read_bytes().decode("utf-8")
        return json.loads(text) if name.endswith(".json") else text
    except (OSError, ValueError) as exc:
        raise MetaError(f"{name} unusable ({type(exc).__name__})") from None


def write_file(stage: Path, name: str, value: Any) -> None:
    """Replace one file of FILES: a value for a .json, a text for any other."""
    text = json.dumps(value, indent=2, ensure_ascii=False) + "\n" if _checked(name).endswith(".json") else value
    atomic_write_text(Path(stage) / name, text)


def read_file(stage: Path, name: str, *, missing: Any = _RAISE) -> Any:
    """One file of FILES as ``write_file`` took it; ``missing`` when it is not there, else MetaError."""
    if missing is not _RAISE and not (Path(stage) / _checked(name)).exists():
        return missing
    return _load(stage, _checked(name))


def read_items(stage: Path) -> dict:
    """items.json; ``{"items": []}`` before the first proposal."""
    doc = read_file(stage, ITEMS_FILE, missing={"items": []})
    items = doc.get("items") if isinstance(doc, dict) else None
    if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
        raise MetaError(f"{ITEMS_FILE} unusable: items is not a list of objects")
    return doc


def _picks_text(stage: Path) -> str:
    """picks.json as the model wrote it, also when it is not valid JSON."""
    try:
        return (Path(stage) / PICKS_FILE).read_bytes().decode("utf-8")
    except (OSError, ValueError) as exc:
        raise MetaError(f"{PICKS_FILE} unusable ({type(exc).__name__})") from None


def mark_proposed(stage: Path, meta: ConnectMeta) -> None:
    """Record picks.json as the one the user is shown."""
    meta.staged_sha256 = staged_sha256(_picks_text(stage))
    write_meta(stage, meta)


def picks_proposed(stage: Path, meta: ConnectMeta) -> bool:
    """Whether picks.json is the one last recorded; False when it is missing or damaged."""
    try:
        return staged_matches(meta, _picks_text(stage))
    except MetaError:
        return False


def write_view(base: Path, text: str) -> None:
    """Replace the list shown for the approval."""
    atomic_write_text(stage_root(base) / VIEW_FILE, text)


def read_view(base: Path) -> str | None:
    """The list shown last, of whatever run; None when there is none."""
    try:
        return (stage_root(base) / VIEW_FILE).read_bytes().decode("utf-8")
    except (OSError, ValueError):
        return None


# ── meta.json ────────────────────────────────────────────────────────────


def _problem(raw: dict, stem: str) -> str | None:
    """The problem class of a meta.json object, None when it is usable."""
    if any(not isinstance(raw.get(k, ""), str) for k in _TEXT_FIELDS):
        return "a text field is not a string"
    if not raw["created"]:
        return "a required text field is empty"
    if vault_note(raw["target"]) != raw["target"] or vault_folder(raw["inbox"]) != raw["inbox"]:
        return "target or inbox is not a vault path"
    if raw["stem"] != stem:
        return "stem does not match the stage directory"
    return amend_meta.state_problem(raw)


def read_meta(stage: Path) -> ConnectMeta:
    """Load meta.json; MetaError when it is missing, damaged or belongs to another stage."""
    raw = _load(stage, META_FILE)
    try:
        meta = ConnectMeta(**raw)
    except TypeError:
        raise MetaError(f"{META_FILE} unusable (TypeError)") from None
    problem = _problem(raw, Path(stage).name)
    if problem:
        raise MetaError(f"{META_FILE} unusable: {problem}")
    return meta


# ── the state of a delivery ──────────────────────────────────────────────


def landed(meta: ConnectMeta) -> list[str]:
    """The inbox paths of the files that were written."""
    targets = step_targets(meta)
    return [targets[step] for step in STEPS if step in meta.steps_done]


def unsure(meta: ConnectMeta) -> str:
    """The inbox path of the file that failed but may have landed; "" when there is none."""
    step = meta.failed_step
    return step_targets(meta)[step] if step in STEPS and step not in meta.steps_done else ""


def reopen(meta: ConnectMeta) -> bool:
    """Undo the freeze when only the first file was tried; the caller saw that it is not in the inbox."""
    if meta.steps_done or meta.failed_step != STEPS[0]:
        return False
    meta.failed_step = ""
    return True


# ── the list ─────────────────────────────────────────────────────────────


def _item_count(stage: Path) -> int | None:
    try:
        return len(read_items(stage)["items"])
    except MetaError:
        return None


def list_stages(base: Path) -> ConnectListing:
    """Every run by stem: readable ones as drafts, the rest as stale."""
    root = stage_root(base)
    listing = ConnectListing([], [])
    for stem in amend_meta.stems_under(root):
        try:
            meta = read_meta(root / stem)
        except MetaError:
            listing.stale.append(stem)
            continue
        listing.drafts.append({"stem": stem, "target": meta.target, "items": _item_count(root / stem),
                               "created": meta.created, "frozen": meta.frozen()})
    return listing
