#!/usr/bin/env python3
# version: 0.2.0
"""live_walk_vault.py — `live_walk.py prepare-vault`: one walk's own vault copy, Kado key and port (spec 049 T2.2, PRD F2-AC1, F4-AC9).

Why this file exists: every live walk runs against a fresh copy of the golden
folder, never the golden folder or the test vault. That copy gets its own Kado
key and its own port, so the walk can never reach the owner's Kado, and the
walk's seed notes land in the copy before Obsidian starts.

Usage:
  ./venv/bin/python scripts/lib/live_walk.py prepare-vault \
      --golden ~/.tomo/live-walk/golden --dest <root>/vault --port 41234 \
      --seeds '[{"kind": "dailies", "from": "2026-09-13", "to": "2026-09-15"}]'
  stdout: {"ok": true, "vault", "key_ref", "port", "seeded": [...], "seed_skipped": [...]}

`<root>` is the run's temp root: a `tomo-live-walk-*` folder directly under the
real system temp folder (`live_walk_common.tmp_base()`, the same folder the Node
runner uses: the first non-empty of TMPDIR, TMP, TEMP, else /tmp, symbolic links
resolved). It must exist;
`--dest` must be exactly `<root>/vault` and must not exist yet.

What it does, in this order:
  1. copies the golden folder to `--dest` (the golden folder is only read);
  2. writes the seeds into the copy;
  3. in the copy's `.obsidian/plugins/miyo-kado/data.json` sets `apiKeys[0].id`
     to a new key `kado_<uuid4>`, `server.port` to `--port` and `server.host`
     to `127.0.0.1`; every other field (key ref, label, paths, ACLs, the other
     keys) stays as it is;
  4. writes the key to `<root>/key` (mode 0600, the key alone, no trailing
     newline).
`key_ref` in the result is the path of `<root>/key`. The key itself is never
printed.

Seeds (`--seeds`, a JSON list, default `[]`). Two kinds:
  `{"kind": "dailies", "from": "YYYY-MM-DD", "to": "YYYY-MM-DD"}` writes one
  neutral daily note per day from `from` to `to` (both included, at most
  `MAX_SEED_DAYS` days). The daily folder is the `folder` of
  `.obsidian/daily-notes.json` when that file names one, otherwise the folder
  of the copy holding the most `YYYY-MM-DD.md` notes (dot folders not
  searched). The note copies the structure of the newest daily note there: its
  frontmatter keys (a value equal to that note's date becomes the new date,
  every other value is empty) and its heading lines (that note's date replaced
  by the new date). No other text is written. A day whose note already exists
  is left as it is and listed in `seed_skipped`; written notes are listed in
  `seeded` (vault-relative paths).
  `{"kind": "note", "path": "<vault path>.md", "content": "<text>"}` (spec 051)
  writes one filed note with exactly `content` at `path`, creating its
  folders. The path is vault-relative, ends in `.md`, lies outside
  `100 Inbox/` and has no empty segment and none starting with `.`. The note
  is listed in `seeded`. A note path the copy already holds is refused, never
  overwritten.

Refused with exit 2, before anything is written:
  - a port outside 1024–65535, or 23026, 23027 or 23030 (the owner's Kado,
    the second Kado and the Hashi bridge);
  - seeds that are not a JSON list of known entries (unknown kinds and unknown
    fields are refused), dates that are not `YYYY-MM-DD`, `from` after `to`;
  - a golden folder without readable Kado settings with at least one API key;
  - a destination that is not `<root>/vault` as above, that exists, or a
    `<root>/key` that exists; a golden folder overlapping the run root;
  - dailies seeds when no daily folder can be found, or two folders hold the
    same, highest number of daily notes;
  - dailies seeds when `daily-notes.json` names an absolute folder or one with
    a `..` segment, or when the daily folder (through a symbolic link) lies
    outside the copy;
  - a note seed whose path is refused as above or seeded twice, whose file
    already exists in the copy, or whose folder (through a symbolic link)
    lies outside the copy.
If any step fails, from the copy on, the copy is removed again; a file this
command opened and could not finish writing (the key file included) is
removed.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import uuid
from datetime import date, timedelta
from pathlib import Path, PurePosixPath
from typing import Dict, List, Optional, Tuple

import yaml

from live_walk_common import Refusal, is_under, real, refuse_overlap, tmp_base

RUN_ROOT_PREFIX = "tomo-live-walk-"
VAULT_NAME = "vault"
KEY_NAME = "key"
KADO_DATA = PurePosixPath(".obsidian/plugins/miyo-kado/data.json")
DAILY_NOTES_SETTINGS = PurePosixPath(".obsidian/daily-notes.json")
LOCAL_HOST = "127.0.0.1"
RESERVED_PORTS = (23026, 23027, 23030)
PORT_MIN, PORT_MAX = 1024, 65535
SEED_KINDS = ("dailies", "note")
SEED_FIELDS = {"dailies": {"kind", "from", "to"}, "note": {"kind", "path", "content"}}
INBOX = "100 Inbox"
MAX_SEED_DAYS = 92
DAILY_NAME = re.compile(r"^(\d{4}-\d{2}-\d{2})\.md$")
HEADING = re.compile(r"^#{1,6}\s")
FENCE = re.compile(r"^\s*(```|~~~)")
FILE_MODE = 0o600


def _check_port(port: int) -> int:
    if not PORT_MIN <= port <= PORT_MAX:
        raise Refusal(f"port {port} lies outside {PORT_MIN}-{PORT_MAX}")
    if port in RESERVED_PORTS:
        raise Refusal(f"port {port} is reserved for the owner's Kado or Hashi ({', '.join(map(str, RESERVED_PORTS))})")
    return port


def _parse_day(value, field: str) -> date:
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise Refusal(f"seed {field} {value!r} is not a YYYY-MM-DD date")
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise Refusal(f"seed {field} {value!r} is not a real date") from None


def _note_path(value) -> PurePosixPath:
    """A note seed's vault-relative path, or a refusal."""
    if not isinstance(value, str) or not value.endswith(".md") or "\\" in value \
            or any(ord(char) < 32 for char in value):
        raise Refusal(f"note seed path {value!r} is not a vault-relative .md path")
    segments = value.split("/")
    if any(segment == "" or segment.startswith(".") for segment in segments) or segments[0] == INBOX:
        raise Refusal(f"note seed path {value!r} must lie outside {INBOX}/ without empty or dot segments")
    return PurePosixPath(value)


def _parse_seeds(text: str) -> Tuple[List[Tuple[date, date]], List[Tuple[PurePosixPath, str]]]:
    """The dailies seed ranges and the note seeds, or a refusal."""
    try:
        seeds = json.loads(text)
    except ValueError as error:
        raise Refusal(f"--seeds is not JSON: {error}") from None
    if not isinstance(seeds, list):
        raise Refusal("--seeds must be a JSON list")
    ranges, notes = [], []
    for seed in seeds:
        if not isinstance(seed, dict) or seed.get("kind") not in SEED_KINDS:
            raise Refusal(f"unknown seed {seed!r}; known kinds: {', '.join(SEED_KINDS)}")
        extra = set(seed) - SEED_FIELDS[seed["kind"]]
        missing = SEED_FIELDS[seed["kind"]] - set(seed)
        if extra or missing:
            raise Refusal(f"seed {seed!r}: unknown fields {sorted(extra)}, missing fields {sorted(missing)}")
        if seed["kind"] == "note":
            rel = _note_path(seed["path"])
            if not isinstance(seed["content"], str):
                raise Refusal(f"note seed {seed['path']!r}: content must be text")
            if rel in {path for path, _ in notes}:
                raise Refusal(f"note seed {seed['path']!r} is given twice")
            notes.append((rel, seed["content"]))
            continue
        first, last = _parse_day(seed["from"], "from"), _parse_day(seed["to"], "to")
        if first > last:
            raise Refusal(f"seed from {first} lies after to {last}")
        if (last - first).days + 1 > MAX_SEED_DAYS:
            raise Refusal(f"seed {first}..{last} spans more than {MAX_SEED_DAYS} days")
        ranges.append((first, last))
    return ranges, notes


def _read_kado(golden: Path) -> dict:
    try:
        kado = json.loads((golden / KADO_DATA).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise Refusal(f"golden folder {golden} has no readable Kado settings: {error}") from None
    keys = kado.get("apiKeys") if isinstance(kado, dict) else None
    if not isinstance(keys, list) or not keys or not isinstance(keys[0], dict):
        raise Refusal(f"golden Kado settings in {golden} have no API key to replace")
    if not isinstance(kado.get("server", {}), dict):
        raise Refusal(f"golden Kado settings in {golden} have no usable server block")
    return kado


def _check_paths(golden_arg: str, dest_arg: str) -> Tuple[Path, Path, Path]:
    golden = real(golden_arg)
    if not golden.is_dir():
        raise Refusal(f"golden folder {golden} is not a folder")
    dest = real(dest_arg)
    root = dest.parent
    base = tmp_base()
    if dest.name != VAULT_NAME or root.parent != base or not root.name.startswith(RUN_ROOT_PREFIX) \
            or root.name == RUN_ROOT_PREFIX:
        raise Refusal(f"destination {dest} is not <run root>/{VAULT_NAME} with a {RUN_ROOT_PREFIX}* run root "
                      f"directly under {base}")
    if not root.is_dir() or root.is_symlink():
        raise Refusal(f"run root {root} is not an existing folder")
    if dest.exists() or dest.is_symlink():
        raise Refusal(f"destination {dest} exists already")
    key_file = root / KEY_NAME
    if key_file.exists() or key_file.is_symlink():
        raise Refusal(f"key file {key_file} exists already")
    refuse_overlap(golden, root, "golden folder and run root")
    return golden, dest, key_file


def _daily_folder(vault: Path) -> PurePosixPath:
    settings = vault / DAILY_NOTES_SETTINGS
    if settings.is_file():
        try:
            folder = json.loads(settings.read_text(encoding="utf-8")).get("folder")
        except (OSError, ValueError, AttributeError):
            folder = None
        if isinstance(folder, str) and folder.strip("/"):
            rel = PurePosixPath(folder.rstrip("/"))
            if rel.is_absolute() or ".." in rel.parts:
                raise Refusal(f"dailies seed: daily folder {folder!r} in {DAILY_NOTES_SETTINGS} leaves the vault")
            return rel
    counts: Dict[PurePosixPath, int] = {}
    for dirpath, dirnames, filenames in os.walk(vault, followlinks=False):
        dirnames[:] = [d for d in dirnames if not d.startswith(".")]
        found = sum(1 for name in filenames if DAILY_NAME.match(name))
        if found:
            counts[PurePosixPath(Path(dirpath).relative_to(vault).as_posix())] = found
    if not counts:
        raise Refusal("dailies seed: the golden folder holds no YYYY-MM-DD.md daily note to copy the structure of")
    best = max(counts.values())
    folders = sorted(str(f) for f, n in counts.items() if n == best)
    if len(folders) > 1:
        raise Refusal(f"dailies seed: daily folder is ambiguous ({', '.join(folders)})")
    return PurePosixPath(folders[0])


def _newest_daily(folder: Path) -> Optional[Tuple[str, str]]:
    names = sorted(n for n in os.listdir(folder) if DAILY_NAME.match(n)) if folder.is_dir() else []
    if not names:
        return None
    return DAILY_NAME.match(names[-1]).group(1), (folder / names[-1]).read_text(encoding="utf-8")


def _split_frontmatter(text: str) -> Tuple[Optional[dict], str]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, text
    for index, line in enumerate(lines[1:], start=1):
        if line.strip() == "---":
            try:
                data = yaml.safe_load("\n".join(lines[1:index]))
            except yaml.YAMLError:
                data = None
            return (data if isinstance(data, dict) else {}), "\n".join(lines[index + 1:])
    return None, text


def _neutral_note(model_day: str, model_text: str, day: str) -> str:
    """The model daily note's frontmatter keys and headings for `day`, no other text."""
    frontmatter, body = _split_frontmatter(model_text)
    parts: List[str] = []
    if frontmatter is not None:
        neutral = {str(k): (day if str(v) == model_day else None) for k, v in frontmatter.items()}
        dumped = yaml.safe_dump(neutral, sort_keys=False, allow_unicode=True) if neutral else ""
        parts.append(f"---\n{dumped}---\n")
    in_fence = False
    headings = []
    for line in body.splitlines():
        if FENCE.match(line):
            in_fence = not in_fence
        elif not in_fence and HEADING.match(line):
            headings.append(line.replace(model_day, day))
    if not headings:
        headings = [f"# {day}"]
    parts.append("\n\n".join(headings) + "\n")
    return "".join(parts)


def _write_new(path: Path, text: str) -> None:
    """Create `path` (never an existing one); a file left half-written is removed."""
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, FILE_MODE)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def _write_dailies(vault: Path, ranges: List[Tuple[date, date]]) -> Tuple[List[str], List[str]]:
    if not ranges:
        return [], []
    folder_rel = _daily_folder(vault)
    folder = vault / folder_rel
    if not is_under(folder, vault):
        raise Refusal(f"dailies seed: daily folder {folder_rel} lies outside the vault copy ({real(folder)})")
    model = _newest_daily(folder)
    if model is None:
        raise Refusal(f"dailies seed: {folder_rel} holds no YYYY-MM-DD.md daily note to copy the structure of")
    seeded, skipped = [], []
    days = sorted({first + timedelta(days=n) for first, last in ranges for n in range((last - first).days + 1)})
    for day in days:
        rel = folder_rel / f"{day.isoformat()}.md"
        target = vault / rel
        if target.exists() or target.is_symlink():
            skipped.append(str(rel))
            continue
        _write_new(target, _neutral_note(model[0], model[1], day.isoformat()))
        seeded.append(str(rel))
    return seeded, skipped


def _write_notes(vault: Path, notes: List[Tuple[PurePosixPath, str]]) -> List[str]:
    written = []
    for rel, content in notes:
        target = vault / rel
        parent = target.parent
        # The first folder that exists decides: a link out of the copy is refused before anything is made.
        existing = next(p for p in (parent, *parent.parents) if p.exists() or p.is_symlink())
        if not is_under(existing, vault):
            raise Refusal(f"note seed {rel}: its folder lies outside the vault copy")
        parent.mkdir(parents=True, exist_ok=True)
        if not is_under(parent, vault):
            raise Refusal(f"note seed {rel}: its folder lies outside the vault copy")
        if target.exists() or target.is_symlink():
            raise Refusal(f"note seed {rel}: the file exists in the golden copy; it is never overwritten")
        _write_new(target, content)
        written.append(str(rel))
    return written


def _write_kado(vault: Path, kado: dict, key: str, port: int) -> None:
    keys = [dict(k) for k in kado["apiKeys"]]
    keys[0]["id"] = key
    server = {**kado.get("server", {}), "port": port, "host": LOCAL_HOST}
    path = vault / KADO_DATA
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    _write_new(tmp, json.dumps({**kado, "server": server, "apiKeys": keys}, indent=2, ensure_ascii=False) + "\n")
    os.replace(tmp, path)


def prepare_vault(golden_arg: str, dest_arg: str, port: int, seeds_text: str) -> dict:
    port = _check_port(port)
    ranges, notes = _parse_seeds(seeds_text)
    golden, dest, key_file = _check_paths(golden_arg, dest_arg)
    kado = _read_kado(golden)
    try:
        shutil.copytree(golden, dest, symlinks=True)
        seeded, skipped = _write_dailies(dest, ranges)
        seeded += _write_notes(dest, notes)
        key = f"kado_{uuid.uuid4()}"
        _write_kado(dest, kado, key, port)
        _write_new(key_file, key)
    except BaseException:
        shutil.rmtree(dest, ignore_errors=True)
        raise
    return {"ok": True, "vault": str(dest), "key_ref": str(key_file), "port": port,
            "seeded": seeded, "seed_skipped": skipped}


def _run(args: argparse.Namespace) -> dict:
    return prepare_vault(args.golden, args.dest, args.port, args.seeds)


def register(subparsers) -> None:
    parser = subparsers.add_parser(
        "prepare-vault", help="copy the golden folder into a run's vault with its own Kado key, port and seeds",
        description=(__doc__ or "").split("\n\n", 1)[-1],
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--golden", required=True, help="the golden folder (only read)")
    parser.add_argument("--dest", required=True, help="<run root>/vault, not existing yet")
    parser.add_argument("--port", required=True, type=int, help="the run's Kado port")
    parser.add_argument("--seeds", default="[]", help="JSON list of seed entries (default [])")
    parser.set_defaults(func=_run)
