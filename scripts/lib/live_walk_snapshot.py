#!/usr/bin/env python3
# version: 0.3.1
"""live_walk_snapshot.py — `live_walk.py snapshot`: the slim, secret-free golden copy of the test vault (spec 049 T2.1, PRD F1).

Why this file exists: every live walk starts from one prepared copy of the test
vault, never from the test vault itself. That copy must hold what Tomo needs and
nothing that could leak or confuse a fresh instance: no working Kado key, no
Hashi bridge token, no caches, logs, archives or trash, and no old review
documents or instruction sets a new instance would trip over.

Usage:
  ./venv/bin/python scripts/lib/live_walk.py snapshot --source <test vault> --dest ~/.tomo/live-walk/golden
  stdout: {"ok": true, "dest", "manifest", "files", "bytes", "excluded": [...], "plugins": [...]}

The source is only read. The copy:
  - keeps the plugin folders in `PLUGIN_ALLOWLIST` under `.obsidian/plugins/`
    (Kado `miyo-kado`, Hashi `miyo-tomo-hashi`, Templater `templater-obsidian`,
    Linter `obsidian-linter`) and drops every other one; inside a kept plugin
    folder only `PLUGIN_FILES` (`main.js`, `manifest.json`, `styles.css`,
    `data.json`) are copied, no sub-folder;
    `.obsidian/community-plugins.json` lists only the kept plugins it listed;
  - leaves out `ROOT_EXCLUDED_DIRS` at the vault root (`.smart-env` embedding
    cache, `logs` Kado's default audit-log folder, `.trash`, `.git`), the
    folder Kado's `audit.logDirectory` names, every dot folder
    ending in `-archive` at any depth, and every file ending in
    `EXCLUDED_SUFFIXES` (`.zip`);
  - leaves out review documents (`<period> Review.md`, period `YYYY-Www`,
    `YYYY-MM` or `YYYY-Qn`) and instruction sets (`*_instructions.json`,
    `*_instructions.md`) anywhere below `INBOX` (`100 Inbox`);
  - leaves out `.obsidian/workspace*.json`, so Obsidian opens a fresh layout;
  - never follows a symbolic link: links are left out and listed;
  - sets every Kado `apiKeys[].id` to `KADO_KEY_PLACEHOLDER` (settings without
    `apiKeys` stay without) and keeps the rest of Kado's settings; writes Hashi's settings as exactly `HASHI_DATA` (no
    instance chosen, bridge off, no bridge token, preview before executing, the
    inbox folder `INBOX`, where Hashi lists the sets it can execute).
    `HASHI_DATA` equals the docs-shots constant in
    `scripts/docs-shots/lib/hashi.mjs`, the one definition; a test parses that
    file and fails when the two differ.
Daily notes are copied as they are: a gap after the last daily stays.

After the copy, every copied file is searched for the source's secrets: each
Kado `apiKeys[].id` and Hashi's `ideBridgeAuthToken` (values of at least
`SECRET_MIN_LENGTH` characters). A hit anywhere (a note, another plugin's
settings) refuses the snapshot with exit 2, naming the file and the kind of
secret, never the value, and nothing is kept.

Folders are created 0700 (missing parents included) and files 0600. The
manifest is written next to the golden folder as `<dest>.json` (for
`~/.tomo/live-walk/golden` that is `~/.tomo/live-walk/golden.json`):
`{source, created_at, files, bytes, plugins, excluded, key_placeholder: true, hashi_neutralised: true}`.

Refused with exit 2, before anything is written:
  - a source without `.obsidian/`, without the Kado or Hashi plugin folder
    (a symbolic link in their place does not count), or whose Kado settings,
    Hashi settings or `community-plugins.json` are not readable JSON;
  - a destination inside this repository (judged on its real path, so a
    symbolic link into the repository is refused too);
  - a destination that overlaps the source, is not a folder, or is not empty
    (remove an old golden folder yourself before making a new one);
  - an existing `<dest>.json` that is not a manifest this command wrote.
If the copy, the secret search or the manifest write fails, everything this
run wrote is removed: the destination's content, the folders it created
(missing parents included) and the manifest's temp file. A file-system error
reaches the caller as `{"ok": false, "error": ...}` with exit 2.
"""
from __future__ import annotations

import argparse
import json
import os
import posixpath
import re
import shutil
import stat
import sys
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Dict, List, Optional, Tuple

from live_walk_common import Refusal, real, refuse_inside_repo, refuse_overlap

KADO_ID = "miyo-kado"
HASHI_ID = "miyo-tomo-hashi"
PLUGIN_ALLOWLIST = (KADO_ID, HASHI_ID, "templater-obsidian", "obsidian-linter")
KADO_KEY_PLACEHOLDER = "LIVE-WALK-PLACEHOLDER-NOT-A-KADO-KEY"
HASHI_DATA = {"chosenInstanceName": None, "ideBridgeEnabled": False, "executionMode": "confirm", "tomoInboxFolder": "100 Inbox"}

INBOX = "100 Inbox"
OBSIDIAN = ".obsidian"
PLUGINS = f"{OBSIDIAN}/plugins"
COMMUNITY_PLUGINS = f"{OBSIDIAN}/community-plugins.json"
KADO_DATA = f"{PLUGINS}/{KADO_ID}/data.json"
HASHI_DATA_FILE = f"{PLUGINS}/{HASHI_ID}/data.json"

ROOT_EXCLUDED_DIRS = (".smart-env", "logs", ".trash", ".git")
PLUGIN_FILES = ("main.js", "manifest.json", "styles.css", "data.json")
SECRET_MIN_LENGTH = 8
ARCHIVE_DIR = re.compile(r"^\..+-archive$")
EXCLUDED_SUFFIXES = (".zip",)
REVIEW_DOC = re.compile(r"^\d{4}-(?:W\d{2}|\d{2}|Q[1-4]) Review\.md$")
INSTRUCTION_SET = re.compile(r"_instructions\.(?:json|md)$")
WORKSPACE_FILE = re.compile(r"^workspace.*\.json$")

DIR_MODE = 0o700
FILE_MODE = 0o600


def _read_json(path: Path, what: str):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise Refusal(f"{what} is not readable JSON: {error}") from None


def _plain_dir(path: Path) -> bool:
    return path.is_dir() and not path.is_symlink()


def _check_source(src: Path) -> Tuple[dict, Optional[dict], List[str]]:
    """Kado's settings, Hashi's settings (None without a file) and the community plugin list, or a refusal."""
    if not _plain_dir(src / OBSIDIAN):
        raise Refusal(f"source {src} has no {OBSIDIAN} folder")
    for plugin in (KADO_ID, HASHI_ID):
        if not (_plain_dir(src / PLUGINS) and _plain_dir(src / PLUGINS / plugin)):
            raise Refusal(f"source {src} has no {plugin} plugin folder (a symbolic link does not count)")
    kado = _read_json(src / KADO_DATA, f"{KADO_ID} settings")
    if not isinstance(kado, dict) or not isinstance(kado.get("apiKeys", []), list) \
            or not all(isinstance(key, dict) for key in kado.get("apiKeys", [])):
        raise Refusal(f"{KADO_ID} settings have no usable apiKeys list")
    hashi = None
    if (src / HASHI_DATA_FILE).exists():
        hashi = _read_json(src / HASHI_DATA_FILE, f"{HASHI_ID} settings")
        if not isinstance(hashi, dict):
            raise Refusal(f"{HASHI_ID} settings are not a JSON object")
    listed: List[str] = []
    if (src / COMMUNITY_PLUGINS).exists():
        listed = _read_json(src / COMMUNITY_PLUGINS, "community-plugins.json")
        if not isinstance(listed, list) or not all(isinstance(p, str) for p in listed):
            raise Refusal("community-plugins.json is not a list of plugin ids")
    return kado, hashi, listed


def _secrets(kado: dict, hashi: Optional[dict]) -> List[Tuple[str, str]]:
    """(kind, value) of every secret the source's settings hold, for the residue scan."""
    found = [("Kado key", key.get("id")) for key in kado.get("apiKeys", [])]
    if hashi is not None:
        found.append(("Hashi bridge token", hashi.get("ideBridgeAuthToken")))
    return [(kind, value) for kind, value in found if isinstance(value, str) and len(value) >= SECRET_MIN_LENGTH]


def _audit_log_dir(kado: dict) -> Optional[str]:
    """Kado's configured audit-log folder as a vault-relative path; only compared with copied paths, so a value
    that names no vault folder simply matches nothing."""
    audit = kado.get("audit")
    raw = audit.get("logDirectory") if isinstance(audit, dict) else None
    if not isinstance(raw, str):
        return None
    rel = posixpath.normpath(raw.strip("/"))
    return None if rel == "." else rel


def _manifest_path(dest: Path) -> Path:
    return dest.parent / f"{dest.name}.json"


def _check_dest(src: Path, dest_arg: str) -> Path:
    dest = refuse_inside_repo(dest_arg, "destination")
    refuse_overlap(src, dest, "source and destination")
    if dest.exists():
        if not dest.is_dir():
            raise Refusal(f"destination {dest} is not a folder")
        if any(dest.iterdir()):
            raise Refusal(f"destination {dest} is not empty; remove the old golden folder first")
    manifest = _manifest_path(dest)
    if manifest.exists() or manifest.is_symlink():
        try:
            old = json.loads(manifest.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            old = None
        if manifest.is_symlink() or not (isinstance(old, dict) and old.get("key_placeholder") is True):
            raise Refusal(f"{manifest} exists and is not a manifest written by snapshot")
    return dest


def _make_dirs(dest: Path) -> List[Path]:
    """Create `dest` and its missing parents 0700; the folders created, outermost first."""
    missing = [p for p in [dest, *dest.parents] if not p.exists()]
    created = list(reversed(missing))  # `missing` runs from dest up to the root; create from the root down
    for path in created:
        path.mkdir(mode=DIR_MODE)
        os.chmod(path, DIR_MODE)
    os.chmod(dest, DIR_MODE)
    return created


def _skip_dir(rel: PurePosixPath, name: str, kept_plugins: List[str], excluded_dirs: List[str]) -> bool:
    if str(rel / name) in excluded_dirs or ARCHIVE_DIR.match(name):
        return True
    if str(rel.parent) == PLUGINS:
        return True  # no sub-folder of a plugin folder is copied
    return str(rel) == PLUGINS and name not in kept_plugins


def _skip_file(rel_file: PurePosixPath) -> bool:
    name = rel_file.name
    if name.lower().endswith(EXCLUDED_SUFFIXES):
        return True
    if str(rel_file.parent) == OBSIDIAN and WORKSPACE_FILE.match(name):
        return True
    if str(rel_file.parent.parent) == PLUGINS and name not in PLUGIN_FILES:
        return True
    in_inbox = rel_file.parts[0] == INBOX and len(rel_file.parts) > 1
    return in_inbox and bool(REVIEW_DOC.match(name) or INSTRUCTION_SET.search(name))


class _Writer:
    def __init__(self, dest: Path):
        self.dest = dest
        self.files = 0
        self.bytes = 0

    def directory(self, rel: PurePosixPath) -> None:
        path = self.dest / rel
        path.mkdir(mode=DIR_MODE, exist_ok=str(rel) == ".")
        os.chmod(path, DIR_MODE)

    def copy(self, source: Path, rel: PurePosixPath) -> None:
        target = self.dest / rel
        shutil.copy2(source, target, follow_symlinks=False)
        self._count(target)

    def write_json(self, rel: PurePosixPath, obj) -> None:
        target = self.dest / rel
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, FILE_MODE)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(json.dumps(obj, indent=2, ensure_ascii=False) + "\n")
        self._count(target)

    def _count(self, target: Path) -> None:
        os.chmod(target, FILE_MODE)
        self.files += 1
        self.bytes += target.stat().st_size


def _copy_tree(src: Path, writer: _Writer, kado: dict, enabled: List[str], kept_plugins: List[str],
               excluded_dirs: List[str]) -> List[str]:
    excluded: List[str] = []
    scrubbed = dict(kado)
    if "apiKeys" in kado:
        scrubbed["apiKeys"] = [{**key, "id": KADO_KEY_PLACEHOLDER} for key in kado["apiKeys"]]
    replaced: Dict[str, object] = {
        COMMUNITY_PLUGINS: enabled,
        KADO_DATA: scrubbed,
        HASHI_DATA_FILE: dict(HASHI_DATA),
    }
    for dirpath, dirnames, filenames in os.walk(src, topdown=True, followlinks=False):
        rel = PurePosixPath(Path(dirpath).relative_to(src).as_posix())
        writer.directory(rel)
        keep = []
        for name in sorted(dirnames):
            if (Path(dirpath) / name).is_symlink() or _skip_dir(rel, name, kept_plugins, excluded_dirs):
                excluded.append(str(rel / name))
            else:
                keep.append(name)
        dirnames[:] = keep
        for name in sorted(filenames):
            rel_file = rel / name
            source = Path(dirpath) / name
            if str(rel_file) in replaced:
                writer.write_json(rel_file, replaced.pop(str(rel_file)))
            elif _skip_file(rel_file) or not stat.S_ISREG(source.lstat().st_mode):
                excluded.append(str(rel_file))
            else:
                writer.copy(source, rel_file)
    for rel_name, obj in replaced.items():
        writer.write_json(PurePosixPath(rel_name), obj)
    return sorted(excluded)


def _refuse_residual_secrets(dest: Path, secrets: List[Tuple[str, str]]) -> None:
    """Refuse when a secret of the source's settings is still in any copied file; names the file, never the value."""
    needles = [(kind, value.encode("utf-8")) for kind, value in secrets]
    for path in sorted(p for p in dest.rglob("*") if p.is_file() and not p.is_symlink()):
        data = path.read_bytes()
        for kind, needle in needles:
            if needle in data:
                raise Refusal(f"a {kind} of the source is still in {path.relative_to(dest).as_posix()}; "
                              "nothing was kept")


def _discard(dest: Path, created: List[Path]) -> None:
    """Remove what this run wrote: the destination's content and the folders it created.

    A removal that fails does not stop the others (a refused snapshot must not keep a secret because an
    unrelated file was stuck). Every failure is reported on stderr and swallowed, so none hides the error
    that caused the rollback."""
    failures: List[str] = []

    def note(_func, path, info) -> None:
        error = info if isinstance(info, BaseException) else info[1]
        failures.append(f"{path}: {error}")

    hook = {"onexc": note} if sys.version_info >= (3, 12) else {"onerror": note}
    try:
        children = list(dest.iterdir())
    except OSError as error:
        children = []
        failures.append(f"{dest}: {error}")
    for child in children:
        try:
            if child.is_dir() and not child.is_symlink():
                shutil.rmtree(child, **hook)
            else:
                child.unlink()
        except OSError as error:
            failures.append(f"{child}: {error}")
    for folder in reversed(created):
        try:
            folder.rmdir()
        except OSError as error:
            failures.append(f"{folder}: {error}")
    for failure in failures:
        print(f"snapshot: rollback incomplete: {failure}", file=sys.stderr)


def _write_manifest(path: Path, manifest: dict) -> None:
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, FILE_MODE)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
        os.replace(tmp, path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def snapshot(source: str, dest_arg: str) -> dict:
    src = real(source)
    if not src.is_dir():
        raise Refusal(f"source {src} is not a folder")
    kado, hashi, listed = _check_source(src)
    dest = _check_dest(src, dest_arg)
    kept_plugins = [p for p in PLUGIN_ALLOWLIST if _plain_dir(src / PLUGINS / p)]
    enabled = [p for p in listed if p in kept_plugins]
    log_dir = _audit_log_dir(kado)
    excluded_dirs = list(ROOT_EXCLUDED_DIRS) + ([log_dir] if log_dir else [])

    created = _make_dirs(dest)
    writer = _Writer(dest)
    manifest_path = _manifest_path(dest)
    try:
        excluded = _copy_tree(src, writer, kado, enabled, kept_plugins, excluded_dirs)
        _refuse_residual_secrets(dest, _secrets(kado, hashi))
        _write_manifest(manifest_path, _manifest(src, writer, enabled, excluded))
    except BaseException:
        _discard(dest, created)
        raise
    return {"ok": True, "dest": str(dest), "manifest": str(manifest_path), "files": writer.files,
            "bytes": writer.bytes, "excluded": excluded, "plugins": enabled}


def _manifest(src: Path, writer: _Writer, enabled: List[str], excluded: List[str]) -> dict:
    return {
        "source": str(src),
        "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "files": writer.files,
        "bytes": writer.bytes,
        "plugins": enabled,
        "excluded": excluded,
        "key_placeholder": True,
        "hashi_neutralised": True,
    }


def _run(args: argparse.Namespace) -> dict:
    return snapshot(args.source, args.dest)


def register(subparsers) -> None:
    parser = subparsers.add_parser(
        "snapshot", help="copy the test vault into a slim, secret-free golden folder",
        description=(__doc__ or "").split("\n\n", 1)[-1],
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", required=True, help="the test vault (only read)")
    parser.add_argument("--dest", required=True,
                        help="the golden folder to create, outside the repository (e.g. ~/.tomo/live-walk/golden)")
    parser.set_defaults(func=_run)
