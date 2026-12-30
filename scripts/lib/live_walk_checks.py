#!/usr/bin/env python3
# version: 0.6.0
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
  Vault graders (`vault_exists`, `vault_absent`, `vault_matches`, `vault_changed`)
  sit in the same folders; `live_walk_vault_graders.py` says what each reads and
  passes on. They are appended after each folder's transcript results with
  `turn: null`, in file-name order.
  The eval gate never sees them: `grader_eval` skips a type it does not know.
  Refused (exit 2): a vault grader without `--vault`, a `vault_changed` without
  `--changed-files`, a `type: vault_*` not in the list, a path that is
  absolute, has a `..` segment or leaves the vault (a changed path that
  `content` would read included), a `vault_matches` without a valid pattern, a
  `vault_changed` without a valid pattern, count or content pattern, a bad
  trace or grader file.

validate-set --vault <vault copy> [--kind review] --period <YYYY-Www | YYYY-MM | YYYY-Qn>
validate-set --vault <vault copy> --kind amend --changed-files <file> [--optional]
validate-set --vault <vault copy> --kind inbox --changed-files <file> [--sets <n>] [--optional]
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
  `delivered` false. The sets of `/inbox` (spec 052) are every
  `<INBOX>/<YYYY-MM-DD_HHMM>_instructions.json` of the changed list, exactly
  `--sets` of them (default 1), each checked like the others; `set_json` and
  `set_md` are then lists. `delivered` is true whenever a set file is named
  (a review set: always). Refused: a review check without `--period`, an amend check
  or inbox check
  without `--changed-files` or with `--period`, `--sets` below 1 or for another
  kind, an unreadable changed list,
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
import json
import os
import re
import stat
from pathlib import Path
from typing import Iterable, List

from live_walk_common import Refusal, real, require_module
from live_walk_vault_graders import amend_sets, grade_changed, grade_vault, inbox_sets, read_changed, vault_graders

REPO = Path(__file__).resolve().parents[2]
INBOX = "100 Inbox"
SET_SUFFIX = "_review_instructions"
TOMO_SCHEMAS = (REPO / "tomo" / "schemas" / "instructions.schema.json",
                REPO / "tomo" / "schemas" / "hashi-instructions.schema.json")
HASHI_SCHEMA = REPO.parent / "Hashi" / "src" / "schema" / "instructions.schema.json"
PERIOD = re.compile(r"\d{4}-(W(0[1-9]|[1-4]\d|5[0-3])|0[1-9]|1[0-2]|Q[1-4])")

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


# --- grade ----------------------------------------------------------------------------

def cmd_grade(args: argparse.Namespace) -> dict:
    grader_eval = require_module("grader_eval", "grade")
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
    in_vault = [(folder, name, data) for folder in folders for name, data in vault_graders(folder)]
    vault = None
    if in_vault:
        if args.vault is None:
            raise Refusal("vault graders need --vault")
        vault = Path(args.vault)
        if not vault.is_dir():
            raise Refusal(f"--vault {vault} is not a folder")
    changed: List[str] = []
    if any(data["type"] == "vault_changed" for _, _, data in in_vault):
        if args.changed_files is None:
            raise Refusal("vault_changed graders need --changed-files")
        changed = read_changed(args.changed_files)
    out = {"results": [], "canary": False}
    for folder in folders:
        try:
            graded = grader_eval.grade_walk(sorted(turns.glob("turn-*.jsonl")), folder)
        except (ValueError, OSError) as err:
            raise Refusal(f"grade: {err}") from err
        out["results"] += graded["results"]
        out["results"] += [grade_changed(name, data, vault, changed) if data["type"] == "vault_changed"
                           else grade_vault(name, data, vault)
                           for owner, name, data in in_vault if owner == folder]
        out["canary"] = graded["canary"]
    return out


# --- validate-set ---------------------------------------------------------------------

def schema_paths() -> List[Path]:
    """Tomo's two schemas, plus Hashi's vendored copy when the sibling checkout has it."""
    return [*TOMO_SCHEMAS, *([HASHI_SCHEMA] if HASHI_SCHEMA.is_file() else [])]


def schema_errors(doc: object, path: Path) -> List[str]:
    """Errors of ``doc`` against the schema at ``path`` (the draft the schema declares)."""
    jsonschema = require_module("jsonschema", "validate-set")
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
    found = amend_sets(changed)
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


def validate_inbox_sets(vault: Path, changed: List[str], sets: int, optional: bool = False) -> dict:
    """Every set ``/inbox`` delivered among the changed paths, checked like a review set; exactly ``sets`` of them."""
    found = inbox_sets(changed)
    checked = [_validate_pair(vault, name, name.removesuffix(".json") + ".md") for name in found]
    errors = [error for one in checked for error in one["errors"]]
    if len(found) != sets and not (optional and not found):
        errors.insert(0, f"{len(found)} changed {INBOX}/<YYYY-MM-DD_HHMM>_instructions.json (want exactly {sets})")
    return {"ok": not errors, "delivered": bool(found), "set_json": found, "set_md": [one["set_md"] for one in checked],
            "schemas": [_schema_label(p) for p in schema_paths()], "errors": errors}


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
    require_module("jsonschema", "validate-set")
    if args.sets is not None and (args.kind != "inbox" or args.sets < 1):
        raise Refusal("--sets is a number of at least 1 and for an inbox check")
    if args.kind != "review":
        if args.period is not None:
            raise Refusal(f"an {args.kind} set is found from --changed-files; --period is for a review set")
        if args.changed_files is None:
            raise Refusal(f"an {args.kind} set check needs --changed-files")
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
    if args.kind == "inbox":
        return validate_inbox_sets(vault, read_changed(args.changed_files), args.sets or 1, optional=args.optional)
    return validate_amend_set(vault, read_changed(args.changed_files), optional=args.optional)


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
    parser.add_argument("--kind", choices=("review", "amend", "inbox"), default="review", help="the walk's kind (default review)")
    parser.add_argument("--period", help="YYYY-Www, YYYY-MM or YYYY-Qn (review)")
    parser.add_argument("--changed-files", help="the run's changed-files.txt (amend, inbox)")
    parser.add_argument("--optional", action="store_true", help="a walk that may deliver no set (amend, inbox)")
    parser.add_argument("--sets", type=int, default=None, help="how many sets the walk delivers (inbox, default 1)")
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

