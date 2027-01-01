#!/usr/bin/env python3
# version: 0.4.0
"""live_walk_install.py — `live_walk.py install`: the walk's own, unregistered Tomo instance (spec 049 T2.3, PRD F2-AC3, F3-AC2, F3-AC3, F8-AC4).

Why this file exists: a live walk must run Tomo against its own vault copy and
its own Kado, never the owner's instance, registry or login. This command runs
the real installer into the run root with every path pinned, then makes the
result safe to start: the run's key, the test vault's review setup, the login
mode, and a last check that the instance can only reach the run's Kado.

Usage:
  ./venv/bin/python scripts/lib/live_walk.py install \
      --root <root> --name live-walk-<runid> --vault <root>/vault --port 41234 \
      --key-file <root>/key --review-block-from <vault-config.yaml> \
      --login token|fallback [--max-duration-s 12000]
  or, instead of --review-block-from, --setup <folder> (spec 052)
  stdout: {"ok": true, "name", "instance_path", "home", "config_file", "port", "login"}
  with instance_path = <root>/instance-root/<name>/instance (the installer's
  layout), config_file = <root>/instance-root/<name>/tomo-install.json and
  home = <root>/home.

`<root>` is the run's temp root: an existing `tomo-live-walk-<runid>` folder
directly under the real system temp folder. `--name` must be
`live-walk-<runid>` with the same `<runid>`. `--vault` must be the existing
`<root>/vault`, `--key-file` a file below `<root>`.

What it does, in this order:
  1. refuses (exit 2, nothing written) on a bad root, name, vault, key file or
     port (outside 1024-65535, or 23026, 23027, 23030); a name the owner's
     registry (`$TOMO_REGISTRY_FILE`, else `~/.tomo/instances.json`, only read)
     already holds; an existing `<root>/home`, `<root>/registry.json` or
     `<root>/instance-root/<name>` (the instance's parent folder, which holds
     the instance at `instance/` and the config file); a
     `--review-block-from` file without a `review:` mapping, or naming a
     profile `tomo/profiles/` does not hold;
     `--login fallback` without a positive `--max-duration-s`;
  2. runs `scripts/install-tomo.sh --non-interactive` with
     `--instance-location <root>/instance-root`, `--instance-name <name>`,
     `--home-dir <root>/home`,
     `--config-file <root>/instance-root/<name>/tomo-install.json`,
     `--kado-host host.docker.internal`, `--kado-port <port>`,
     `--profile <the source's profile, default miyo>` and
     `TOMO_REGISTRY_FILE=<root>/registry.json`. The key is NOT passed on the
     command line (the installer only takes it as an argument, visible to every
     process); with `--login token` the installer runs with an empty scratch
     HOME, so it finds no Claude login to copy. Its environment is only
     `INSTALLER_ENV` (+ `LC_*`) from ours, so the owner's git, XDG, Claude
     or Anthropic settings never reach it. It runs in its own process group,
     killed whole after `INSTALL_TIMEOUT_S`. Its output goes to stderr;
  3. writes `Bearer <key>` into the instance's `.mcp.json` (mode 0600);
  4. guard F8-AC4: the `.mcp.json` servers are exactly `kado`, at
     `http://host.docker.internal:<port>/mcp`; anything else is refused;
  5. copies the review setup into the instance's `config/vault-config.yaml`:
     each key path of `REVIEW_SETUP_KEYS` the source has replaces the
     installer's value at that path whole (the installer only wrote profile
     defaults there); a path the source lacks keeps the installer's value;
     no other key of the source is copied. The file is rewritten through a
     YAML library, keeping its leading comment lines (the version header);
     With `--setup` instead, the walk brings its whole configuration: the folder
     holds `vault-config.yaml`, whose top-level keys each replace the
     installer's whole, and may hold the other files of `SETUP_FILES`, copied to
     the place named there. Nothing of the owner's instance is read. Refused in
     step 1: a folder without a readable `vault-config.yaml`, with a profile
     `tomo/profiles/` does not hold, or with anything else in it (an `.mcp.json`
     or a settings file could widen what the instance reaches);
  6. `--login token`: removes `<root>/home/.claude/.credentials.json` and makes
     `<root>/home/.claude.json` exactly `{"hasCompletedOnboarding": true}`.
     `--login fallback`: the installer copied the owner's login into the home;
     its `claudeAiOauth.expiresAt` (milliseconds since the epoch) must lie more
     than `--max-duration-s` seconds ahead. Otherwise the copy is removed and
     the command is refused with the reason (never a credential value).
Any failure from step 2 on removes `<root>/home/.claude/.credentials.json`
and `<root>/home/.claude.json` before the refusal, in both login modes, and
the scratch HOME is always removed; the rest of the partial install stays in
the run root for the runner's teardown.
"""
from __future__ import annotations

import argparse
import copy
import itertools
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Callable, List, Optional, Sequence, Tuple
from urllib.parse import urlsplit

import yaml

from live_walk_common import REPO_ROOT, Refusal, real, require_under, tmp_base
from live_walk_vault import PORT_MAX, PORT_MIN, RESERVED_PORTS, RUN_ROOT_PREFIX

INSTALLER = REPO_ROOT / "scripts" / "install-tomo.sh"
NAME_PREFIX = "live-walk-"
KADO_HOST = "host.docker.internal"
KADO_SERVER = "kado"
LOGINS = ("token", "fallback")
ONBOARDING = {"hasCompletedOnboarding": True}
CREDENTIALS = Path(".claude") / ".credentials.json"
CLAUDE_JSON = Path(".claude.json")
OWNER_REGISTRY = Path("~/.tomo/instances.json")
INSTALL_TIMEOUT_S = 300
FILE_MODE = 0o600
# What install-tomo.sh and its tools (bash, git, jq, python3, mktemp) need from our environment.
INSTALLER_ENV = ("PATH", "HOME", "TMPDIR", "LANG")
INSTALLER_ENV_PREFIXES = ("LC_",)
PROFILES_DIR = REPO_ROOT / "tomo" / "profiles"
DEFAULT_PROFILE = "miyo"
# The vault-config key paths the /review setup is read from (tomo/scripts), with their readers.
REVIEW_SETUP_KEYS = (
    ("review",),                  # review_config.review_setup, review_match, review_period
    ("naming", "calendar_patterns"),  # review_config.setup_present/review_setup (weekly..quarterly),
                                  # review_day.day_settings + review_period (daily)
    ("concepts", "calendar"),     # review_config.folder_for (granularities), calendar_base (base_path)
    ("concepts", "inbox"),        # review_config.inbox_folder: where every review write lands
    ("templates", "mapping"),     # review_config.review_setup, review_match, review_setup_rows
    ("templates", "base_path"),   # review_config.review_setup (template_base), review_match
    ("trackers",),                # review_config.tracker_types, review_day.yesterday_field_names
)
# What a `--setup` folder may hold, and where the instance's scripts read it.
SETUP_FILES = {
    "vault-config.yaml": Path("config") / "vault-config.yaml",
    "discovery-cache.yaml": Path("config") / "discovery-cache.yaml",
    "moc-structure-cache.yaml": Path("config") / "moc-structure-cache.yaml",
    "garden-audit-exclusions.yaml": Path("config") / "garden-audit-exclusions.yaml",
    "review-blocks.json": Path("state") / "review-blocks.json",
}
SETUP_CONFIG = "vault-config.yaml"
# `profile` is read too (review_config.load_profile); it reaches the instance as --profile.


class Paths:
    def __init__(self, root: Path, name: str):
        self.root = root
        self.name = name
        self.vault = root / "vault"
        self.instance_location = root / "instance-root"
        self.instance_root = self.instance_location / name
        self.instance = self.instance_root / "instance"
        self.config_file = self.instance_root / "tomo-install.json"
        self.home = root / "home"
        self.registry = root / "registry.json"
        self.mcp = self.instance / ".mcp.json"
        self.vault_config = self.instance / "config" / "vault-config.yaml"


def _check_root(root_arg: str) -> Path:
    root = real(root_arg)
    base = tmp_base()
    if root.parent != base or not root.name.startswith(RUN_ROOT_PREFIX) or root.name == RUN_ROOT_PREFIX:
        raise Refusal(f"{root} is not a {RUN_ROOT_PREFIX}* run root directly under {base}")
    if not root.is_dir():
        raise Refusal(f"run root {root} is not an existing folder")
    return root


def _check_port(port: int) -> int:
    if not PORT_MIN <= port <= PORT_MAX:
        raise Refusal(f"port {port} lies outside {PORT_MIN}-{PORT_MAX}")
    if port in RESERVED_PORTS:
        raise Refusal(f"port {port} is reserved for the owner's Kado or Hashi ({', '.join(map(str, RESERVED_PORTS))})")
    return port


def _owner_registry_names() -> List[str]:
    path = real(os.environ.get("TOMO_REGISTRY_FILE") or OWNER_REGISTRY)
    if not path.exists():
        return []
    try:
        instances = json.loads(path.read_text(encoding="utf-8")).get("instances", [])
        return [entry["name"] for entry in instances if isinstance(entry, dict) and "name" in entry]
    except (OSError, ValueError, AttributeError, TypeError) as error:
        raise Refusal(f"cannot read the instance registry {path} to check the name: {error}") from None


def _check_paths(root_arg: str, name: str, vault_arg: str, key_arg: str) -> Paths:
    root = _check_root(root_arg)
    runid = root.name[len(RUN_ROOT_PREFIX):]
    if name != NAME_PREFIX + runid:
        raise Refusal(f"--name {name!r} must be {NAME_PREFIX}{runid} for the run root {root.name}")
    paths = Paths(root, name)
    if real(vault_arg) != paths.vault or not paths.vault.is_dir():
        raise Refusal(f"--vault {real(vault_arg)} is not the existing {paths.vault}")
    key_file = require_under(key_arg, root, "--key-file")
    if not key_file.is_file():
        raise Refusal(f"--key-file {key_file} is not a file")
    for existing in (paths.home, paths.registry, paths.instance_root):
        if existing.exists() or existing.is_symlink():
            raise Refusal(f"{existing} exists already")
    if name in _owner_registry_names():
        raise Refusal(f"instance name {name} is already registered in the owner's instance registry")
    return paths


def _read_key(key_file: str) -> str:
    key = Path(key_file).read_text(encoding="utf-8").strip()
    if not key.startswith("kado_") or any(c.isspace() for c in key):
        raise Refusal(f"--key-file {key_file} does not hold one kado_ key")
    return key


def _review_source(source: str) -> Tuple[dict, str]:
    """The source config and its profile name, or a refusal."""
    try:
        data = yaml.safe_load(Path(source).read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as error:
        raise Refusal(f"--review-block-from {source} is not readable YAML: {error}") from None
    block = data.get("review") if isinstance(data, dict) else None
    if not isinstance(block, dict) or not block:
        raise Refusal(f"--review-block-from {source} has no review: block")
    return data, _profile(data, f"--review-block-from {source}")


def _profile(data: dict, what: str) -> str:
    profile = data.get("profile") or DEFAULT_PROFILE
    if not isinstance(profile, str) or "/" in profile or not (PROFILES_DIR / f"{profile}.yaml").is_file():
        raise Refusal(f"{what} names profile {profile!r}, which tomo/profiles/ does not hold")
    return profile


def read_setup(folder: str) -> dict:
    """The texts of a setup folder by file name, or a refusal."""
    path = Path(folder)
    try:
        names = sorted(entry.name for entry in path.iterdir())
        unknown = [name for name in names if name not in SETUP_FILES or not (path / name).is_file() or (path / name).is_symlink()]
        if unknown:
            raise Refusal(f"--setup {folder} holds {', '.join(unknown)}; it may hold only the files {', '.join(SETUP_FILES)}")
        texts = {name: (path / name).read_text(encoding="utf-8") for name in names}
        config = yaml.safe_load(texts[SETUP_CONFIG]) if SETUP_CONFIG in texts else None
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as error:
        raise Refusal(f"--setup {folder} is not readable: {type(error).__name__}") from None
    if not isinstance(config, dict):
        raise Refusal(f"--setup {folder} has no {SETUP_CONFIG} with a mapping")
    _profile(config, f"--setup {folder}")
    return texts


def apply_setup(texts: dict, instance: Path) -> None:
    """The setup's files in the instance; the top-level keys of its config replace the installer's whole."""
    for name, text in texts.items():
        target = instance / SETUP_FILES[name]
        if name == SETUP_CONFIG:
            given = yaml.safe_load(text)
            _rewrite_config(target, lambda installed: {**installed, **given})
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        _write_private(target, text)


def _get(mapping: Any, path: Sequence[str]) -> Tuple[bool, Any]:
    for key in path:
        if not isinstance(mapping, dict) or key not in mapping:
            return False, None
        mapping = mapping[key]
    return True, mapping


def merge_review_setup(installed: dict, source: dict) -> dict:
    """`installed` with each REVIEW_SETUP_KEYS path the source has replaced whole by the source's value."""
    merged = copy.deepcopy(installed)
    for path in REVIEW_SETUP_KEYS:
        found, value = _get(source, path)
        if not found:
            continue
        parent = merged
        for key in path[:-1]:
            child = parent.setdefault(key, {})
            if not isinstance(child, dict):
                raise Refusal(f"the installed vault-config has a non-mapping {'.'.join(path[:-1])}")
            parent = child
        parent[path[-1]] = copy.deepcopy(value)
    return merged


def _installer_args(paths: Paths, port: int, profile: str = DEFAULT_PROFILE) -> List[str]:
    return ["bash", str(INSTALLER), "--non-interactive",
            "--vault", str(paths.vault),
            "--instance-location", str(paths.instance_location),
            "--instance-name", paths.name,
            "--home-dir", str(paths.home),
            "--config-file", str(paths.config_file),
            "--kado-host", KADO_HOST,
            "--kado-port", str(port),
            "--profile", profile]


def _installer_env(paths: Paths, home: Optional[str]) -> dict:
    env = {k: v for k, v in os.environ.items() if k in INSTALLER_ENV or k.startswith(INSTALLER_ENV_PREFIXES)}
    env["TOMO_REGISTRY_FILE"] = str(paths.registry)
    if home is not None:
        env["HOME"] = home
    return env


def _kill_group(proc: subprocess.Popen) -> None:
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass
    proc.communicate()


def _run_installer(paths: Paths, port: int, login: str, profile: str) -> None:
    scratch_home: Optional[str] = None
    try:
        if login == "token":
            scratch_home = tempfile.mkdtemp(prefix="tomo-install-home-", dir=str(tmp_base()))
        proc = subprocess.Popen(_installer_args(paths, port, profile), env=_installer_env(paths, scratch_home),
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                text=True, start_new_session=True)
        try:
            out, err = proc.communicate(timeout=INSTALL_TIMEOUT_S)
        except subprocess.TimeoutExpired:
            _kill_group(proc)
            raise Refusal(f"install-tomo.sh did not finish within {INSTALL_TIMEOUT_S} s") from None
        except BaseException:
            _kill_group(proc)
            raise
    finally:
        if scratch_home:
            shutil.rmtree(scratch_home, ignore_errors=True)
    sys.stderr.write(out)
    sys.stderr.write(err)
    if proc.returncode != 0:
        raise Refusal(f"install-tomo.sh exited {proc.returncode}; its output is on stderr")


def _write_private(path: Path, text: str) -> None:
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, FILE_MODE)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(text)
    os.replace(tmp, path)


def _load_mcp(mcp: Path) -> dict:
    try:
        data = json.loads(mcp.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise Refusal(f"guard F8-AC4: {mcp} is not readable JSON: {error}") from None
    servers = data.get("mcpServers") if isinstance(data, dict) else None
    if not isinstance(servers, dict):
        raise Refusal(f"guard F8-AC4: {mcp} has no mcpServers")
    return data


def _set_key(mcp: Path, key: str) -> None:
    data = _load_mcp(mcp)
    server = data["mcpServers"].get(KADO_SERVER)
    if not isinstance(server, dict):
        raise Refusal(f"guard F8-AC4: {mcp} has no {KADO_SERVER} server")
    server["headers"] = {**(server.get("headers") or {}), "Authorization": f"Bearer {key}"}
    _write_private(mcp, json.dumps(data, indent=2) + "\n")


def check_mcp_kado(mcp: Path, port: int) -> None:
    """Guard F8-AC4: the only MCP server is the run's Kado at host.docker.internal:<port>."""
    servers = _load_mcp(mcp)["mcpServers"]
    if list(servers) != [KADO_SERVER]:
        raise Refusal(f"guard F8-AC4: {mcp} must name exactly the {KADO_SERVER} server, names {sorted(servers)}")
    url = servers[KADO_SERVER].get("url") if isinstance(servers[KADO_SERVER], dict) else None
    try:
        parts = urlsplit(url or "")
        found_port = parts.port
    except ValueError:
        parts, found_port = None, None
    if parts is None or parts.scheme != "http" or parts.hostname != KADO_HOST or parts.path != "/mcp":
        raise Refusal(f"guard F8-AC4: {mcp} points at {url!r}, not http://{KADO_HOST}:{port}/mcp")
    if found_port != port:
        raise Refusal(f"guard F8-AC4: {mcp} points at port {found_port}, not the run's port {port}")


def _copy_review_setup(config: Path, source: dict) -> None:
    _rewrite_config(config, lambda installed: merge_review_setup(installed, source))


def _rewrite_config(config: Path, merge: Callable[[dict], dict]) -> None:
    text = config.read_text(encoding="utf-8")
    installed = yaml.safe_load(text)
    if not isinstance(installed, dict):
        raise Refusal(f"{config} written by the installer is not a YAML mapping")
    merged = merge(installed)
    header = "".join(itertools.takewhile(lambda line: line.startswith("#"), text.splitlines(keepends=True)))
    new_text = header + yaml.safe_dump(merged, sort_keys=False, allow_unicode=True, default_flow_style=False)
    if yaml.safe_load(new_text) != merged:
        raise Refusal(f"the setup did not survive the copy into {config}")
    _write_private(config, new_text)


def _remove_credentials(home: Path) -> None:
    (home / CREDENTIALS).unlink(missing_ok=True)


def _remove_login(home: Path) -> None:
    """Both files the installer may have copied the owner's login into."""
    _remove_credentials(home)
    (home / CLAUDE_JSON).unlink(missing_ok=True)


def _token_login(home: Path) -> None:
    _remove_credentials(home)
    _write_private(home / CLAUDE_JSON, json.dumps(ONBOARDING) + "\n")


def _fallback_login(home: Path, max_duration_s: int) -> None:
    copied = home / CREDENTIALS
    if not copied.is_file():
        raise Refusal("fallback login: no Claude credentials were copied into the walk's home "
                      "(the owner has no ~/.claude/.credentials.json)")
    try:
        expires_ms = json.loads(copied.read_text(encoding="utf-8"))["claudeAiOauth"]["expiresAt"]
        remaining_s = int(float(expires_ms) / 1000 - time.time())
    except (OSError, ValueError, KeyError, TypeError):
        raise Refusal("fallback login: the copied credentials have no readable claudeAiOauth.expiresAt") from None
    if remaining_s <= max_duration_s:
        raise Refusal(f"fallback login: the copied Claude login expires in {max(remaining_s, 0)} s, "
                      f"not after the walk's maximum duration of {max_duration_s} s")


def install(root: str, name: str, vault: str, port: int, key_file: str, review_from: Optional[str],
            login: str, max_duration_s: Optional[int], setup: Optional[str] = None) -> dict:
    if (review_from is None) == (setup is None):
        raise Refusal("give exactly one of --review-block-from and --setup")
    if login not in LOGINS:
        raise Refusal(f"--login must be one of {', '.join(LOGINS)}")
    if login == "fallback" and (max_duration_s is None or max_duration_s <= 0):
        raise Refusal("--login fallback needs a positive --max-duration-s")
    port = _check_port(port)
    paths = _check_paths(root, name, vault, key_file)
    key = _read_key(key_file)
    if setup is None:
        source, profile = _review_source(review_from)
    else:
        texts = read_setup(setup)
        profile = _profile(yaml.safe_load(texts[SETUP_CONFIG]), "--setup")
    try:
        _run_installer(paths, port, login, profile)
        _set_key(paths.mcp, key)
        check_mcp_kado(paths.mcp, port)
        if setup is None:
            _copy_review_setup(paths.vault_config, source)
        else:
            apply_setup(texts, paths.instance)
        if login == "token":
            _token_login(paths.home)
        else:
            _fallback_login(paths.home, max_duration_s)
    except BaseException:
        _remove_login(paths.home)
        raise
    return {"ok": True, "name": name, "instance_path": str(paths.instance), "home": str(paths.home),
            "config_file": str(paths.config_file), "port": port, "login": login}


def _run(args: argparse.Namespace) -> dict:
    return install(args.root, args.name, args.vault, args.port, args.key_file, args.review_block_from,
                   args.login, args.max_duration_s, args.setup)


def register(subparsers) -> None:
    parser = subparsers.add_parser(
        "install", help="install the walk's own, unregistered Tomo instance into the run root",
        description=(__doc__ or "").split("\n\n", 1)[-1],
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", required=True, help="the run root, tomo-live-walk-<runid> under the temp folder")
    parser.add_argument("--name", required=True, help="live-walk-<runid>")
    parser.add_argument("--vault", required=True, help="<root>/vault")
    parser.add_argument("--port", required=True, type=int, help="the run's Kado port")
    parser.add_argument("--key-file", required=True, help="the file holding the run's Kado key (below the root)")
    parser.add_argument("--review-block-from", default=None, help="vault-config.yaml whose review setup (REVIEW_SETUP_KEYS, profile) is copied (only read)")
    parser.add_argument("--setup", default=None, help="folder with the walk's own configuration (SETUP_FILES), instead of --review-block-from")
    parser.add_argument("--login", required=True, choices=LOGINS, help="token: no Claude credentials in the home; "
                        "fallback: the owner's copied login, if it outlives --max-duration-s")
    parser.add_argument("--max-duration-s", type=int, default=None,
                        help="the walk's maximum duration (max_turns x turn_timeout_s); needed for --login fallback")
    parser.set_defaults(func=_run)
