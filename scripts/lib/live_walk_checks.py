#!/usr/bin/env python3
# version: 0.4.0
"""live_walk_checks.py — `grade`, `validate-set`, `scan-secrets`, `hash-state`: the checks of a live walk (spec 049 T2.5).

Why this file exists: a walk is only worth its verdict if the checks after it
read the right things. The transcript graders must mean what they mean in the
eval gate (one semantics, `grader_eval`), the vault checks must read the walk's
vault copy as it is at the end, a secret in the results must fail the run, and
the owner's own state must be provably untouched. Each of those is one
subcommand here, called by the Node runner through `live_walk.py`.

grade --turns <dir> --graders <dir> [--graders <dir> ...] [--vault <vault copy>] [--changed-files <file>]
  stdout: {"results": [{"name", "turn", "passed", "detail"}], "canary": bool}
  The transcript graders (`regex`, `tool_used`, `tool_order`) are graded by
  `grader_eval.grade_walk` over `<turns>/turn-<n>.jsonl`, unchanged. Several
  `--graders` folders (the walk's own, then its shared groups, spec 051) are
  graded one after the other and their results joined in that order; a grader
  file name that occurs in two folders is refused, so a result name is never
  ambiguous. The canary is the same for every folder (the traces are).
  Vault graders sit in the same folder as grader files whose frontmatter is
      type: vault_exists | vault_absent | vault_matches
      path: <vault-relative path, e.g. "100 Inbox/2026-W13_review_instructions.json">
      pattern: <Python `re.search` pattern, no flags>      # vault_matches only
  They are read from `--vault` at the moment `grade` runs (the end state), and
  are appended to `results` with `turn: null`, in file-name order:
    vault_exists   passes when the path exists (a symbolic link inside the vault
                   counts as itself; a path whose link leads out of the vault
                   fails every vault grader);
    vault_absent   passes when it does not;
    vault_matches  passes when it is a regular file whose text matches `pattern`.
  `vault_changed` (spec 051) reads the run's changed list instead of a path:
      type: vault_changed
      pattern: <Python `re.fullmatch` pattern on a vault-relative changed path>
      count: <integer >= 0>
      content: <Python `re.search` pattern>      # optional
    It passes when exactly `count` lines of `--changed-files` (the runner's
    `changed-files.txt`, one vault-relative path per line: changed, new or
    gone) match `pattern`, and, with `content`, every matching path is a
    regular file in `--vault` whose text matches `content`.
  The eval gate never sees them: `grader_eval` skips a type it does not know.
  Refused (exit 2): a vault grader without `--vault`, a `vault_changed` without
  `--changed-files`, a `type: vault_*` not in the list, a path that is
  absolute, has a `..` segment or leaves the vault (a changed path that
  `content` would read included), a `vault_matches` without a valid pattern, a
  `vault_changed` without a valid pattern, count or content pattern, a bad
  trace or grader file.

validate-set --vault <vault copy> [--kind review] --period <YYYY-Www | YYYY-MM | YYYY-Qn>
validate-set --vault <vault copy> --kind amend --changed-files <file> [--optional]
  stdout: {"ok", "delivered", "set_json", "set_md", "schemas": [...], "errors": [...]}
  The delivered review set is `<INBOX>/<period>_review_instructions.json` with
  its readable `.md` beside it (`set_json`/`set_md` are vault-relative). `ok`
  is true when both files exist and the JSON is valid against every schema in
  `schemas`: Tomo's `instructions.schema.json` and `hashi-instructions.schema.json`,
  plus Hashi's own vendored copy (`HASHI_SCHEMA`) when the sibling checkout
  exists. Each error names the file or the schema; schema errors carry the
  JSON path. An amend set (spec 051) is the one `<INBOX>/<YYYY-MM-DD_HHMMSS>_instructions.json`
  among the lines of `--changed-files` (the runner's changed-files.txt), with its
  `.md` beside it; none or more than one is an error, and `set_json`/`set_md`
  are then null. With `--optional`, none is no error: `ok` true and
  `delivered` false. `delivered` is true whenever a set file is named
  (a review set: always). Refused: a review check without `--period`, an amend check
  without `--changed-files` or with `--period`, an unreadable changed list,
  a period of another shape, a vault that is not a folder,
  a Python without jsonschema (imported only here, as PyYAML is only by `grade`,
  so a missing package costs one subcommand, never the whole entry point).

scan-secrets --dir <results> --key-file <file> [--token-env <NAME>]
  stdout: {"clean": bool, "hits": [{"file", "kind"}]}
  Every regular file below `--dir` (symbolic links are not followed, and a
  link's name is still judged) is searched as bytes. A hit names the file
  (relative to `--dir`) and the kind, once per file and kind, never the value.
  Kinds:
    minted_key      the exact key in `--key-file` (the run's minted Kado key);
    kado_key        any other `kado_<uuid>` (Kado's key shape);
    hashi_token     `hashi_<uuid>` (Hashi's IDE bridge token, as Hashi's
                    `src/ide-bridge/token.ts` mints it: `hashi_${randomUUID()}`);
    env_token       the exact value of the environment variable `--token-env`
                    (the run's Claude OAuth token; read from the environment,
                    never taken as an argument, never printed);
    env_token_fragment  a token-shaped piece of that value that is not all of it
                    (a partial leak of the run's token);
                    Without `--token-env` (a run on the fallback login, which has
                    no token value) these two kinds are not checked; every other
                    kind is, and a token there is still a `claude_token`.
    claude_token    any other `sk-ant-<kind>-<20+ chars>` (OAuth `sk-ant-oat01-…`,
                    API key `sk-ant-api03-…`);
    forbidden_file  a file named in `FORBIDDEN_NAMES` (`.credentials.json`,
                    `.mcp.json`, `data.json`): credentials, instance access or
                    plugin settings never belong in the results.
  Files are read in 1 MiB chunks that overlap by the longest secret less one
  byte, so a secret across a chunk edge is found; a token-shaped match that
  runs into the edge is judged in the next window, where it is whole, so a
  chunk edge never turns one occurrence into a fragment. Scope: plain bytes only; a
  secret stored as UTF-16, base64 or `\\u`-escaped JSON is not detected.
  A folder that cannot be listed or a file that cannot be read refuses (exit 2,
  naming the path): a scan that cannot see everything must not pass.
  Nothing is rewritten. Kado's placeholder `LIVE-WALK-PLACEHOLDER-NOT-A-KADO-KEY`
  matches no kind. Refused: `--dir` not a folder, a key file that is missing,
  empty or not a `kado_<uuid>`, a `--token-env` that is not a variable name
  (answered without echoing it, in case a token was passed by mistake), a
  given `--token-env` whose variable is unset or empty (a check that cannot run
  must not pass).

hash-state --paths <path> [<path> ...]
  stdout: {"<path as given>": "<sha256 hex>" | "missing"}
  A folder hashes its tree: every entry's relative path, kind, permission bits,
  a link's target (links are never followed) and a file's bytes, in sorted
  order. Modification times are not hashed: a rewrite with the same bytes is no
  change. A file hashes the same way as a one-entry tree. A path that does not
  exist answers the marker `"missing"` (stable, and never equal to a hash). The
  path given is resolved once (a link naming the owner's folder is followed to
  it); below it nothing is. Left out, relative to each path: `EXCLUDED`
  (`.smart-env` and Kado's `logs` folder at the root, `.obsidian/workspace*.json`,
  and the Claude session folders `projects`, `todos`, `statsig`,
  `shell-snapshots` under `.claude/` or `tomo-home/.claude/`). An entry that
  cannot be read, and a folder that cannot be listed, hash as `unreadable`
  (marker plus path), so the call still answers and the hash differs from
  the readable state.
"""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import importlib
import json
import os
import re
import stat
from pathlib import Path, PurePosixPath
from typing import Iterable, List, Tuple

from live_walk_common import Refusal, real

REPO = Path(__file__).resolve().parents[2]
INBOX = "100 Inbox"
SET_SUFFIX = "_review_instructions"
TOMO_SCHEMAS = (REPO / "tomo" / "schemas" / "instructions.schema.json",
                REPO / "tomo" / "schemas" / "hashi-instructions.schema.json")
HASHI_SCHEMA = REPO.parent / "Hashi" / "src" / "schema" / "instructions.schema.json"
AMEND_SET = re.compile(rf"{re.escape(INBOX)}/\d{{4}}-\d{{2}}-\d{{2}}_\d{{6}}_instructions\.json")
PERIOD = re.compile(r"\d{4}-(W(0[1-9]|[1-4]\d|5[0-3])|0[1-9]|1[0-2]|Q[1-4])")

VAULT_GRADER_TYPES = ("vault_exists", "vault_absent", "vault_matches", "vault_changed")

UUID = r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
KADO_KEY = re.compile(rf"kado_{UUID}".encode())
HASHI_TOKEN = re.compile(rf"hashi_{UUID}".encode())
CLAUDE_TOKEN = re.compile(rb"sk-ant-[a-z]+[0-9]*-[A-Za-z0-9_-]{20,}")
ENV_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
KINDS = ("forbidden_file", "minted_key", "kado_key", "hashi_token", "env_token", "env_token_fragment",
         "claude_token")
# the shortest text each shape matches: kado_<uuid> 41, hashi_<uuid> 42, sk-ant-a-<20> 29
MIN_SHAPE_LENGTH = 42
CHUNK = 1 << 20
FORBIDDEN_NAMES = (".credentials.json", ".mcp.json", "data.json")

MISSING = "missing"
UNREADABLE = "unreadable"
EXCLUDED = (
    ".smart-env",
    "logs",
    ".obsidian/workspace*.json",
    ".claude/projects", ".claude/todos", ".claude/statsig", ".claude/shell-snapshots",
    "tomo-home/.claude/projects", "tomo-home/.claude/todos", "tomo-home/.claude/statsig",
    "tomo-home/.claude/shell-snapshots",
)


def _require(module: str, command: str):
    """``module``, imported only by the command that needs it, so a missing third-party package (PyYAML
    behind `grader_eval`, jsonschema) refuses that one command and leaves every other subcommand working."""
    try:
        return importlib.import_module(module)
    except ImportError as err:
        raise Refusal(f"{command} needs the Python module {err.name or module}, which is not installed") from err


# --- grade ----------------------------------------------------------------------------

def _vault_graders(grader_dir: Path) -> List[Tuple[str, dict]]:
    found = []
    for path in sorted(grader_dir.glob("*.md")):
        try:
            data = _require("grader_eval", "grade").parse_frontmatter(path.read_text(encoding="utf-8"))
        except (ValueError, OSError) as err:
            raise Refusal(f"grader {path.name}: {err}") from err
        kind = data.get("type")
        if isinstance(kind, str) and kind.startswith("vault_"):
            if kind not in VAULT_GRADER_TYPES:
                raise Refusal(f"grader {path.name}: unknown vault grader type {kind!r}")
            found.append((path.stem, data))
    return found


def _vault_target(vault: Path, name: str, rel: object) -> Path:
    if not isinstance(rel, str) or not rel.strip():
        raise Refusal(f"grader {name}: a vault grader needs a vault-relative `path`")
    pure = PurePosixPath(rel)
    if pure.is_absolute() or ".." in pure.parts or "\\" in rel:
        raise Refusal(f"grader {name}: path {rel!r} must stay inside the vault")
    return vault / pure


def _compile(name: str, source: object, what: str) -> "re.Pattern[str]":
    if not isinstance(source, str) or not source:
        raise Refusal(f"grader {name}: vault_changed needs a `{what}`")
    try:
        return re.compile(source)
    except re.error as err:
        raise Refusal(f"grader {name}: bad {'content ' if what == 'content' else ''}pattern: {err}") from err


def grade_changed(name: str, data: dict, vault: Path, changed: List[str]) -> dict:
    """One `vault_changed` grader against the run's changed list: ``{name, turn: None, passed, detail}``."""
    pattern = _compile(name, data.get("pattern"), "pattern")
    count = data.get("count")
    if type(count) is not int or count < 0:
        raise Refusal(f"grader {name}: vault_changed needs a `count` (an integer >= 0)")
    content = _compile(name, data["content"], "content") if "content" in data else None
    matching = [rel for rel in changed if pattern.fullmatch(rel)]
    passed, detail = len(matching) == count, f"count={len(matching)}"
    if content is not None:
        for rel in matching:
            target = _vault_target(vault, name, rel)
            if os.path.lexists(target) and real(target) != real(vault) and real(vault) not in real(target).parents:
                raise Refusal(f"grader {name}: path {rel!r} must stay inside the vault")
            if not target.is_file() or target.is_symlink():
                passed, detail = False, f"{detail}; {rel} is not a regular file"
            elif content.search(target.read_text(encoding="utf-8", errors="replace")) is None:
                passed, detail = False, f"{detail}; {rel} does not match content"
    return {"name": name, "turn": None, "passed": passed, "detail": detail}


def grade_vault(name: str, data: dict, vault: Path) -> dict:
    """One vault grader against the vault as it is now: ``{name, turn: None, passed, detail}``."""
    kind = data["type"]
    target = _vault_target(vault, name, data.get("path"))
    pattern = None
    if kind == "vault_matches":
        source = data.get("pattern")
        if not isinstance(source, str) or not source:
            raise Refusal(f"grader {name}: vault_matches needs a `pattern`")
        try:
            pattern = re.compile(source)
        except re.error as err:
            raise Refusal(f"grader {name}: bad pattern: {err}") from err
    exists = os.path.lexists(target)
    if exists and real(target) != real(vault) and real(vault) not in real(target).parents:
        return {"name": name, "turn": None, "passed": False, "detail": "path leaves the vault"}
    if kind == "vault_exists":
        passed, detail = exists, "exists" if exists else "missing"
    elif kind == "vault_absent":
        passed, detail = not exists, "exists" if exists else "missing"
    elif not exists or target.is_symlink() or not target.is_file():
        passed, detail = False, "missing" if not exists else "not a regular file"
    else:
        passed = pattern.search(target.read_text(encoding="utf-8", errors="replace")) is not None
        detail = "matched" if passed else "no match"
    return {"name": name, "turn": None, "passed": passed, "detail": detail}


def cmd_grade(args: argparse.Namespace) -> dict:
    grader_eval = _require("grader_eval", "grade")
    turns, folders = Path(args.turns), [Path(folder) for folder in args.graders]
    for path, what in ((turns, "--turns"), *((folder, "--graders") for folder in folders)):
        if not path.is_dir():
            raise Refusal(f"{what} {path} is not a folder")
    seen: dict = {}
    for folder in folders:
        for path in sorted(folder.glob("*.md")):
            if path.stem in seen:
                raise Refusal(f"grader {path.stem} is given twice ({seen[path.stem]} and {folder})")
            seen[path.stem] = folder
    vault_graders = [(folder, name, data) for folder in folders for name, data in _vault_graders(folder)]
    vault = None
    if vault_graders:
        if args.vault is None:
            raise Refusal("vault graders need --vault")
        vault = Path(args.vault)
        if not vault.is_dir():
            raise Refusal(f"--vault {vault} is not a folder")
    changed: List[str] = []
    if any(data["type"] == "vault_changed" for _, _, data in vault_graders):
        if args.changed_files is None:
            raise Refusal("vault_changed graders need --changed-files")
        try:
            changed = [line for line in Path(args.changed_files).read_text(encoding="utf-8").splitlines() if line]
        except (OSError, UnicodeDecodeError) as err:
            raise Refusal(f"--changed-files {args.changed_files} is not readable: {err}") from err
    out = {"results": [], "canary": False}
    for folder in folders:
        try:
            graded = grader_eval.grade_walk(sorted(turns.glob("turn-*.jsonl")), folder)
        except (ValueError, OSError) as err:
            raise Refusal(f"grade: {err}") from err
        out["results"] += graded["results"]
        out["results"] += [grade_changed(name, data, vault, changed) if data["type"] == "vault_changed"
                           else grade_vault(name, data, vault)
                           for owner, name, data in vault_graders if owner == folder]
        out["canary"] = graded["canary"]
    return out


# --- validate-set ---------------------------------------------------------------------

def schema_paths() -> List[Path]:
    """Tomo's two schemas, plus Hashi's vendored copy when the sibling checkout has it."""
    return [*TOMO_SCHEMAS, *([HASHI_SCHEMA] if HASHI_SCHEMA.is_file() else [])]


def schema_errors(doc: object, path: Path) -> List[str]:
    """Errors of ``doc`` against the schema at ``path`` (the draft the schema declares)."""
    jsonschema = _require("jsonschema", "validate-set")
    schema = json.loads(path.read_text(encoding="utf-8"))
    validator = jsonschema.validators.validator_for(schema)(schema)
    return [f"{e.json_path}: {e.message}" for e in validator.iter_errors(doc)]


def _schema_label(path: Path) -> str:
    return "hashi-vendored" if path == HASHI_SCHEMA else path.name


def validate_set(vault: Path, period: str) -> dict:
    stem = f"{period}{SET_SUFFIX}"
    return _validate_pair(vault, f"{INBOX}/{stem}.json", f"{INBOX}/{stem}.md")


def validate_amend_set(vault: Path, changed: List[str], optional: bool = False) -> dict:
    """The one delivered amend set among the changed paths, checked like a review set."""
    found = sorted({rel for rel in changed if AMEND_SET.fullmatch(rel)})
    if not found and optional:
        return {"ok": True, "delivered": False, "set_json": None, "set_md": None,
                "schemas": [_schema_label(p) for p in schema_paths()], "errors": []}
    if len(found) != 1:
        problem = "no changed" if not found else f"{len(found)} changed"
        return {"ok": False, "delivered": bool(found), "set_json": None, "set_md": None,
                "schemas": [_schema_label(p) for p in schema_paths()],
                "errors": [f"{problem} {INBOX}/<stem>_instructions.json (want exactly one)"]}
    set_json = found[0]
    return _validate_pair(vault, set_json, set_json.removesuffix(".json") + ".md")


def _validate_pair(vault: Path, set_json: str, set_md: str) -> dict:
    schemas = schema_paths()
    errors: List[str] = []
    if not (vault / set_md).is_file():
        errors.append(f"{set_md}: missing")
    doc = None
    if not (vault / set_json).is_file():
        errors.append(f"{set_json}: missing")
    else:
        try:
            doc = json.loads((vault / set_json).read_text(encoding="utf-8"))
        except (ValueError, UnicodeDecodeError) as err:
            errors.append(f"{set_json}: not valid JSON: {err}")
    if doc is not None:
        for path in schemas:
            errors += [f"{_schema_label(path)}: {e}" for e in schema_errors(doc, path)]
    return {"ok": not errors, "delivered": True, "set_json": set_json, "set_md": set_md,
            "schemas": [_schema_label(p) for p in schemas], "errors": errors}


def cmd_validate_set(args: argparse.Namespace) -> dict:
    _require("jsonschema", "validate-set")
    if args.kind == "amend":
        if args.period is not None:
            raise Refusal("an amend set is found from --changed-files; --period is for a review set")
        if args.changed_files is None:
            raise Refusal("an amend set check needs --changed-files")
    else:
        if args.optional:
            raise Refusal("--optional is for an amend set; a review set is always required")
        if args.period is None:
            raise Refusal("a review set check needs --period")
        if not PERIOD.fullmatch(args.period):
            raise Refusal(f"--period {args.period!r} is not YYYY-Www, YYYY-MM or YYYY-Qn")
    vault = Path(args.vault)
    if not vault.is_dir():
        raise Refusal(f"--vault {vault} is not a folder")
    if args.kind == "review":
        return validate_set(vault, args.period)
    try:
        changed = [line for line in Path(args.changed_files).read_text(encoding="utf-8").splitlines() if line]
    except (OSError, UnicodeDecodeError) as err:
        raise Refusal(f"--changed-files {args.changed_files} is not readable: {err}") from err
    return validate_amend_set(vault, changed, optional=args.optional)


# --- scan-secrets ---------------------------------------------------------------------

def _files(root: Path) -> Iterable[Path]:
    def unlistable(err: OSError) -> None:
        rel = Path(err.filename).relative_to(root).as_posix() if err.filename else "?"
        raise Refusal(f"--dir: cannot list {rel}: {type(err).__name__}")

    for dirpath, dirnames, filenames in os.walk(root, onerror=unlistable, followlinks=False):
        dirnames.sort()
        for name in sorted(filenames + [d for d in dirnames if os.path.islink(os.path.join(dirpath, d))]):
            yield Path(dirpath) / name


def _window_kinds(data: bytes, minted: bytes, env_token: bytes, overlap: int, final: bool) -> set:
    found = set()
    if minted in data:
        found.add("minted_key")
    if any(m.group(0) != minted for m in KADO_KEY.finditer(data)):
        found.add("kado_key")
    if HASHI_TOKEN.search(data):
        found.add("hashi_token")
    if env_token and env_token in data:
        found.add("env_token")
    for match in CLAUDE_TOKEN.finditer(data):
        text = match.group(0)
        if not final and match.end() == len(data) and match.start() >= len(data) - overlap:
            continue        # cut by the chunk edge; the next window holds it again, whole
        if text == env_token:
            continue        # counted above as env_token
        found.add("env_token_fragment" if text in env_token else "claude_token")
    return found


def scan_file(path: Path, minted: bytes, env_token: bytes) -> List[str]:
    """The kinds of secret in one file, each once, in `KINDS` order. Read in `CHUNK` pieces; each window
    carries the last `overlap` bytes of the one before, so a secret split by a chunk edge is still found."""
    kinds = {"forbidden_file"} if path.name in FORBIDDEN_NAMES else set()
    if not path.is_symlink() and path.is_file():
        overlap = max(len(minted), len(env_token), MIN_SHAPE_LENGTH) - 1
        tail = b""
        with open(path, "rb") as handle:
            chunk = handle.read(CHUNK)
            while chunk:
                following = handle.read(CHUNK)
                window = tail + chunk
                kinds |= _window_kinds(window, minted, env_token, overlap, final=not following)
                tail, chunk = window[-overlap:], following
    return [kind for kind in KINDS if kind in kinds]


def scan_secrets(root: Path, minted: str, env_token: str) -> dict:
    hits = []
    for path in _files(root):
        try:
            kinds = scan_file(path, minted.encode(), env_token.encode())
        except OSError as err:
            raise Refusal(f"--dir: cannot read {path.relative_to(root).as_posix()}: {type(err).__name__}") from err
        for kind in kinds:
            hits.append({"file": path.relative_to(root).as_posix(), "kind": kind})
    return {"clean": not hits, "hits": hits}


def cmd_scan_secrets(args: argparse.Namespace) -> dict:
    root = Path(args.dir)
    if not root.is_dir():
        raise Refusal(f"--dir {root} is not a folder")
    try:
        minted = Path(args.key_file).read_text(encoding="utf-8").strip()
    except (OSError, UnicodeDecodeError) as err:
        raise Refusal(f"--key-file cannot be read: {type(err).__name__}") from err
    if not KADO_KEY.fullmatch(minted.encode()):
        raise Refusal("--key-file does not hold a kado_<uuid> key")
    if args.token_env is None:
        return scan_secrets(root, minted, "")
    if not ENV_NAME.fullmatch(args.token_env):
        raise Refusal("--token-env must name an environment variable, not hold a value")
    env_token = os.environ.get(args.token_env, "")
    if not env_token:
        raise Refusal(f"--token-env {args.token_env} is unset or empty")
    return scan_secrets(root, minted, env_token)


# --- hash-state -----------------------------------------------------------------------

def excluded(rel: str) -> bool:
    """Whether the entry at the root-relative posix path ``rel`` is left out of the hash."""
    return any(fnmatch.fnmatchcase(rel, pattern) for pattern in EXCLUDED)


def _file_digest(path: Path) -> bytes:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while chunk := handle.read(CHUNK):
            digest.update(chunk)
    return digest.hexdigest().encode()


def _entry(digest: "hashlib._Hash", rel: str, path: Path) -> None:
    try:
        info = path.lstat()
        mode = info.st_mode
        if stat.S_ISLNK(mode):
            kind, body = "l", os.readlink(path).encode()
        elif stat.S_ISDIR(mode):
            kind, body = "d", b""
        elif stat.S_ISREG(mode):
            kind, body = "f", _file_digest(path)
        else:
            kind, body = "o", b""
        head = f"{rel}\0{kind}\0{stat.S_IMODE(mode):o}\0".encode()
    except OSError:
        head, body = f"{rel}\0{UNREADABLE}\0".encode(), b""
    digest.update(head + body + b"\n")


def hash_tree(path: Path) -> str:
    """The sha256 of the tree at ``path`` (see the module docstring), or ``MISSING``."""
    root = real(path)
    if not os.path.lexists(root):
        return MISSING
    digest = hashlib.sha256()
    _entry(digest, ".", root)
    if root.is_dir():
        def unlistable(err: OSError) -> None:
            rel = Path(err.filename).relative_to(root).as_posix() if err.filename else "?"
            digest.update(f"{rel}\0{UNREADABLE}\0\n".encode())

        for dirpath, dirnames, filenames in os.walk(root, onerror=unlistable, followlinks=False):
            base = Path(dirpath)
            keep = []
            for name in sorted(dirnames + filenames):
                rel = (base / name).relative_to(root).as_posix()
                if excluded(rel):
                    continue
                _entry(digest, rel, base / name)
                if name in dirnames:
                    keep.append(name)
            dirnames[:] = sorted(keep)
    return digest.hexdigest()


def cmd_hash_state(args: argparse.Namespace) -> dict:
    return {given: hash_tree(Path(given)) for given in args.paths}


# --- registration ---------------------------------------------------------------------

def register(subparsers) -> None:
    parser = subparsers.add_parser("grade", help="grade a walk's turns and its vault copy",
                                   description="Grade turn-<n>.jsonl traces and vault graders.")
    parser.add_argument("--turns", required=True, help="folder holding turn-<n>.jsonl")
    parser.add_argument("--graders", required=True, action="append",
                        help="folder holding grader files; repeat for shared groups")
    parser.add_argument("--vault", help="the walk's vault copy, for vault_* graders")
    parser.add_argument("--changed-files", help="the run's changed-files.txt, for vault_changed graders")
    parser.set_defaults(func=cmd_grade)

    parser = subparsers.add_parser("validate-set", help="validate the delivered review set",
                                   description="Check the review set and its readable file against the schemas.")
    parser.add_argument("--vault", required=True, help="the walk's vault copy")
    parser.add_argument("--kind", choices=("review", "amend"), default="review", help="the walk's kind (default review)")
    parser.add_argument("--period", help="YYYY-Www, YYYY-MM or YYYY-Qn (review)")
    parser.add_argument("--changed-files", help="the run's changed-files.txt (amend)")
    parser.add_argument("--optional", action="store_true", help="an amend walk that may deliver no set")
    parser.set_defaults(func=cmd_validate_set)

    parser = subparsers.add_parser("scan-secrets", help="fail on any secret in the results",
                                   description="Name every file holding a key, a token or a forbidden file name.")
    parser.add_argument("--dir", required=True, help="the run's results folder")
    parser.add_argument("--key-file", required=True, help="file holding the run's minted Kado key")
    parser.add_argument("--token-env", help="NAME of the env variable holding the run's Claude token; "
                        "omit it for a run without one (env_token checks are then skipped)")
    parser.set_defaults(func=cmd_scan_secrets)

    parser = subparsers.add_parser("hash-state", help="hash the owner's state",
                                   description="sha256 of each path's tree, with the fixed exclusions.")
    parser.add_argument("--paths", required=True, nargs="+", help="files or folders to hash")
    parser.set_defaults(func=cmd_hash_state)

