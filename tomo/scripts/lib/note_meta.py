# note_meta.py — draft state of one /note draft and the stage directory listing.
# version: 0.5.1
"""Own ``tomo-tmp/note/<stem>/meta.json`` and the listing of stage directories.

``note-instructions.py`` writes the draft state (new, stage, deliver, drop);
``note-session.py start`` lists it to offer resume of started deliveries,
continue or discard of unfinished drafts, and to name stale stages. Both import
this module so the field set, the frozen rule and the kept/unfinished/stale
split exist once.

Listing: a stage with readable meta.json and failed_step set or steps_done
non-empty is a kept draft; one with neither is an unfinished draft, ``staged``
when note.md exists and the title is non-empty; one whose meta.json is missing
or unreadable is stale.

Paths are built from a base directory (the instance root, i.e. the scripts'
working directory) and a stem of the form ``YYYY-MM-DD_HHMMSS``; any other stem
raises ValueError before a path is built. Error messages name the problem
class only, never a caller-supplied value or text read from meta.json.

``staged_sha256`` is the SHA-256 of the raw draft.md the last ``stage``
checked; ``staged_matches`` compares a draft with it ("" matches nothing).
``mark_step_failed`` never replaces a recorded step with ``kado_config``.

``source_body_sha256`` is the hash of the source's body as ``new`` read it, the text the draft was made from
(``source_hash``); "" when no hash covers its whole text, and in drafts from before the field existed. Without
it the source is never deleted (``deletes_source``, ``source_stays``). ``source_stays_reason`` is ``text-at-top`` when
that is why, "" when it is not known. ``keep_uncovered`` takes the hash away when the source is looked at again.

``VIEW_FILE`` is the file name of the approval view under ``tomo-tmp/note/``,
``tomo-tmp/amend/`` and ``tomo-tmp/connect/`` alike.

Stdlib only.

Design notes: docs/tomo/scripts/lib/note_meta.md
"""
from __future__ import annotations

import hashlib
import json
import posixpath
import re
import shutil
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

from lib.guard_text import body_sha256
from lib.note_io import atomic_write_text
from lib.obsidian_filename import sanitize_stem
from lib.text_at_top import has_text_at_top

STAGE_ROOT = Path("tomo-tmp") / "note"
META_FILE = "meta.json"
NOTE_FILE = "note.md"
VIEW_FILE = "view.md"
TEXT_AT_TOP = "text-at-top"
STEPS = ("note", "instructions_json", "instructions_md", "source_mark")
# A delivery can fail before its first step: no Kado URL or token. Never a done step.
KADO_CONFIG = "kado_config"
FAILED_STEPS = (KADO_CONFIG, *STEPS)

_STEM_RE = re.compile(r"\d{4}-\d{2}-\d{2}_\d{6}")
_SHA_RE = re.compile(r"[0-9a-f]{64}")
_STR_FIELDS = ("stem", "run_id", "created", "generated", "template", "template_stem",
               "title", "inbox_file", "destination", "default_destination", "failed_step",
               "staged_sha256", "source_body_sha256", "source_stays_reason")


class MetaError(Exception):
    """meta.json is missing, unreadable or not a draft state object."""


@dataclass
class NoteDraftMeta:
    stem: str
    run_id: str
    created: str
    generated: str
    template: str
    template_stem: str
    source_path: str | None
    title: str
    inbox_file: str
    destination: str
    default_destination: str
    keep_source: bool = False
    steps_done: list[str] = field(default_factory=list)
    failed_step: str = ""
    profile: str | None = None
    staged_sha256: str = ""
    source_body_sha256: str = ""
    source_stays_reason: str = ""

    def deletes_source(self) -> bool:
        """Whether applying the set deletes the source: wanted, and Hashi can tell whether it changed since."""
        return self._deletion_wanted() and bool(self.source_body_sha256)

    def source_stays(self) -> bool:
        """Whether the source stays although the user did not ask to keep it: no hash covers its text."""
        return self._deletion_wanted() and not self.source_body_sha256

    def keep_uncovered(self, content: object) -> None:
        """Drop the deletion when no hash covers all of ``content``, the source as it is now."""
        if not source_hash(content):
            self.source_body_sha256, self.source_stays_reason = "", uncovered_reason(content)

    def _deletion_wanted(self) -> bool:
        return bool(self.source_path) and not self.keep_source

    def destination_file(self) -> str:
        """Vault path the approved note moves to."""
        return self.destination + sanitize_stem(self.title) + ".md"

    def instructions_stem(self) -> str:
        """Stem of the instruction set pair in the inbox."""
        return self.stem + "_instructions"


@dataclass
class StageListing:
    kept_drafts: list[dict]
    unfinished_drafts: list[dict]
    stale_stages: list[str]


def draw_stem(now: datetime | None = None) -> str:
    """Return a new stem from the clock: ``YYYY-MM-DD_HHMMSS``."""
    return (now or datetime.now()).strftime("%Y-%m-%d_%H%M%S")


def folder(path: str) -> str:
    """Return a vault folder path with exactly one trailing slash."""
    return path.rstrip("/") + "/"


def inbox_file_for(inbox: str, stem: str, title: str) -> str:
    """Return ``<inbox>/<stem>_<sanitized title>.md``."""
    return f"{inbox.rstrip('/')}/{stem}_{sanitize_stem(title)}.md"


def new_meta(*, stem: str, inbox: str, title: str, destination: str,
             default_destination: str, **fields) -> NoteDraftMeta:
    """Build a fresh draft state; ``fields`` carries the other identity fields."""
    return NoteDraftMeta(
        stem=stem,
        title=title,
        inbox_file=inbox_file_for(inbox, stem, title),
        destination=folder(destination),
        default_destination=folder(default_destination),
        **fields,
    )


def stage_root(base: Path) -> Path:
    """Return ``<base>/tomo-tmp/note``."""
    return Path(base) / STAGE_ROOT


def stage_dir(base: Path, stem: str) -> Path:
    """Return the stage directory of ``stem``; ValueError on a malformed stem."""
    if not isinstance(stem, str) or not _STEM_RE.fullmatch(stem):
        raise ValueError("malformed stem (want YYYY-MM-DD_HHMMSS)")
    return stage_root(base) / stem


def _steps_problem(steps: object) -> bool:
    return (not isinstance(steps, list)
            or not all(isinstance(s, str) and s in STEPS for s in steps)
            or len(set(steps)) != len(steps))


def _shape_problem(raw: dict, stem: str) -> str | None:
    """Return the problem class of a meta.json object, None when it is usable."""
    # Defaulted fields are checked only when present: absent means the dataclass default.
    if any(not isinstance(raw.get(k, ""), str) for k in _STR_FIELDS):
        return "a text field is not a string"
    # source_path, profile, keep_source and steps_done have their own shapes, so not in _STR_FIELDS.
    if raw.get("source_path") is not None and not isinstance(raw["source_path"], str):
        return "source_path is neither a string nor null"
    if raw.get("profile") is not None and not isinstance(raw["profile"], str):
        return "profile is neither a string nor null"
    if not isinstance(raw.get("keep_source", False), bool):
        return "keep_source is not a boolean"
    if _steps_problem(raw.get("steps_done", [])):
        return "steps_done is not a list of distinct known steps"
    if raw.get("failed_step") and raw["failed_step"] not in FAILED_STEPS:
        return "failed_step is not a known step"
    if not staged_sha256_ok(raw.get("staged_sha256", "")):
        return "staged_sha256 is not a SHA-256 hex digest"
    if not staged_sha256_ok(raw.get("source_body_sha256", "")):
        return "source_body_sha256 is not a SHA-256 hex digest"
    if raw["stem"] != stem:
        return "stem does not match the stage directory"
    return None


def read_meta(stage: Path) -> NoteDraftMeta:
    """Load meta.json from a stage directory; MetaError when unusable or mistyped."""
    try:
        raw = json.loads((Path(stage) / META_FILE).read_text(encoding="utf-8"))
        meta = NoteDraftMeta(**raw)
    except (OSError, ValueError, TypeError) as exc:
        raise MetaError(f"{META_FILE} unusable ({type(exc).__name__})") from exc
    problem = _shape_problem(raw, Path(stage).name)
    if problem:
        raise MetaError(f"{META_FILE} unusable: {problem}")
    return meta


def write_meta(stage: Path, meta: NoteDraftMeta) -> None:
    """Write meta.json atomically (temp file, then replace)."""
    raw = asdict(meta)
    if not meta.source_stays_reason:
        del raw["source_stays_reason"]
    atomic_write_text(Path(stage) / META_FILE, json.dumps(raw, indent=2) + "\n")


def _check_step(step: str, steps: tuple[str, ...]) -> None:
    if step not in steps:
        raise ValueError("unknown delivery step")


def mark_step_done(meta, step: str, *, steps: tuple[str, ...] = STEPS) -> None:
    """Record ``step`` (one of ``steps``) as done once, in order; clears it as the failed step."""
    _check_step(step, steps)
    if step not in meta.steps_done:
        meta.steps_done.append(step)
    if meta.failed_step == step:
        meta.failed_step = ""


def mark_step_failed(meta, step: str, *, steps: tuple[str, ...] = STEPS) -> None:
    """Record ``step`` (one of ``steps`` or KADO_CONFIG) as failed; KADO_CONFIG keeps a recorded step."""
    _check_step(step, (KADO_CONFIG, *steps))
    if step == KADO_CONFIG and meta.failed_step in steps:
        return
    meta.failed_step = step


def staged_sha256(text: str) -> str:
    """SHA-256 hex digest of a draft's text, as ``stage`` records it."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def source_hash(content: object) -> str:
    """The hash Hashi compares before it deletes the source; "" when none covers the whole text."""
    if not isinstance(content, str) or has_text_at_top(content):
        return ""
    return body_sha256(content)


def uncovered_reason(content: object) -> str:
    """Why no hash covers ``content``; "" when one does, or when there is no text at all."""
    return TEXT_AT_TOP if isinstance(content, str) and has_text_at_top(content) else ""


def staged_sha256_ok(value: object) -> bool:
    """True for "" (never staged) or a SHA-256 hex digest."""
    return value == "" or (isinstance(value, str) and bool(_SHA_RE.fullmatch(value)))


def staged_matches(meta, text: str) -> bool:
    """True when ``text`` is the draft the last ``stage`` recorded; "" matches nothing."""
    return bool(meta.staged_sha256) and meta.staged_sha256 == staged_sha256(text)


def is_frozen(meta: NoteDraftMeta) -> bool:
    """True once any delivery step is done or a step's upload may have landed."""
    return bool(meta.steps_done) or meta.failed_step in STEPS


def is_keep_source_frozen(meta: NoteDraftMeta) -> bool:
    """True once the instruction set is done or its upload may have landed."""
    return "instructions_json" in meta.steps_done or meta.failed_step == "instructions_json"


def apply_stage_update(meta: NoteDraftMeta, *, title: str | None = None,
                       destination: str | None = None,
                       keep_source: bool | None = None) -> bool:
    """Apply a stage update; return True (and change nothing) when refused as frozen."""
    new_title = meta.title if title is None else title
    new_dest = meta.destination if destination is None else folder(destination)
    new_keep = meta.keep_source if keep_source is None else keep_source
    names_change = new_title != meta.title or new_dest != meta.destination
    if names_change and is_frozen(meta):
        return True
    if new_keep != meta.keep_source and is_keep_source_frozen(meta):
        return True
    inbox = posixpath.dirname(meta.inbox_file)
    meta.title, meta.destination, meta.keep_source = new_title, new_dest, new_keep
    meta.inbox_file = inbox_file_for(inbox, meta.stem, new_title)
    return False


def _kept_entry(meta: NoteDraftMeta) -> dict:
    return {
        "stem": meta.stem, "title": meta.title, "template": meta.template,
        "created": meta.created, "failed_step": meta.failed_step,
        "steps_done": list(meta.steps_done), "frozen": is_frozen(meta),
    }


def _unfinished_entry(meta: NoteDraftMeta, stage: Path) -> dict:
    return {
        "stem": meta.stem, "title": meta.title, "template": meta.template,
        "created": meta.created, "source_path": meta.source_path,
        "staged": (stage / NOTE_FILE).is_file() and bool(meta.title),
    }


def list_stages(base: Path) -> StageListing:
    """Split stage directories into kept drafts, unfinished drafts and stale stages, by stem."""
    root = stage_root(base)
    stems = sorted(p.name for p in root.iterdir()
                   if p.is_dir() and _STEM_RE.fullmatch(p.name)) if root.is_dir() else []
    kept, unfinished, stale = [], [], []
    for stem in stems:
        try:
            meta = read_meta(root / stem)
        except MetaError:
            stale.append(stem)
            continue
        if meta.failed_step or meta.steps_done:
            kept.append(_kept_entry(meta))
        else:
            unfinished.append(_unfinished_entry(meta, root / stem))
    return StageListing(kept_drafts=kept, unfinished_drafts=unfinished, stale_stages=stale)


def remove_stage(base: Path, stem: str) -> bool:
    """Remove the stage directory of ``stem``; False when it did not exist."""
    stage = stage_dir(base, stem)
    if not stage.is_dir():
        return False
    shutil.rmtree(stage)
    return True
