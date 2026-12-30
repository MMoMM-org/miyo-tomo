"""test_live_walk_install.py — `live_walk.py install`: the walk's own, unregistered Tomo instance (spec 049 T2.3).

PRD F2-AC3 (unique, unregistered, carries the review setup), F3-AC2 (no owner
credentials with the token), F3-AC3 (fallback only when the login outlives the
walk), F8-AC4 (an instance pointing at another Kado stops the run).

The real `scripts/install-tomo.sh` runs, isolated the way scripts/CLAUDE.md asks
(explicit --instance-location/--instance-name/--home-dir/--config-file, a temp
`TOMO_REGISTRY_FILE`), and more:
  - HOME is a fake home holding FAKE Claude credentials, so the owner's real
    `~/.claude` is never read or copied; git's global config comes from it too;
  - `docker` on PATH is a stub that logs any call and fails; the installer only
    checks that it exists (`command -v`), and the tests assert it never ran;
  - the "owner registry" `install` reads for name collisions is a temp file.
Each run root is a `tomo-live-walk-*` folder directly under the real temp
folder, removed after the test. Each install takes a few seconds.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[1]
LIB = REPO / "scripts" / "lib"
CLI = LIB / "live_walk.py"
REVIEW_FIXTURE = REPO / "tests" / "fixtures" / "049-live-walks" / "install" / "vault-config.yaml"
sys.path.insert(0, str(LIB))
sys.path.insert(0, str(REPO / "tomo" / "scripts"))

import live_walk_install as inst  # noqa: E402
from lib import review_config as rc  # noqa: E402
from live_walk_common import Refusal, tmp_base  # noqa: E402

PORT = 41235
KEY = "kado_11111111-1111-4111-8111-111111111111"
FAKE_ACCESS = "fake-access-token-not-a-real-credential"
FAKE_REFRESH = "fake-refresh-token-not-a-real-credential"
FAKE_EMAIL = "fake-owner@example.invalid"
OWNER_REGISTRY_FILE = Path(os.path.expanduser("~/.tomo/instances.json"))
HOUR_S = 3600


def _sha(path: Path):
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


@pytest.fixture
def run_root():
    root = Path(tempfile.mkdtemp(prefix="tomo-live-walk-", dir=str(tmp_base())))
    try:
        vault = root / "vault"
        (vault / ".obsidian").mkdir(parents=True)
        (vault / "100 Inbox").mkdir()
        key = root / "key"
        key.write_text(KEY, encoding="utf-8")
        key.chmod(0o600)
        yield root
    finally:
        shutil.rmtree(root, ignore_errors=True)


def make_fake_home(base: Path, expires_in_s) -> Path:
    """A fake HOME with fake Claude login files; `expires_in_s=None` → no credentials file."""
    home = base / "fake-home"
    (home / ".claude").mkdir(parents=True)
    (home / ".config").mkdir()
    (home / ".claude.json").write_text(json.dumps({
        "oauthAccount": {"emailAddress": FAKE_EMAIL}, "userID": "fake-user-id",
        "hasCompletedOnboarding": True, "projects": {"/fake": {}},
    }), encoding="utf-8")
    if expires_in_s is not None:
        (home / ".claude" / ".credentials.json").write_text(json.dumps({"claudeAiOauth": {
            "accessToken": FAKE_ACCESS, "refreshToken": FAKE_REFRESH,
            "expiresAt": int((time.time() + expires_in_s) * 1000), "scopes": ["fake"],
        }}), encoding="utf-8")
    return home


@pytest.fixture
def sandbox_env(tmp_path):
    """Builds the child environment: fake HOME, docker stub, temp owner registry."""
    def build(expires_in_s=10 * HOUR_S, owner_names=("some-owner-instance",)):
        home = make_fake_home(tmp_path, expires_in_s)
        bin_dir = tmp_path / "bin"
        bin_dir.mkdir(exist_ok=True)
        docker_log = tmp_path / "docker-called.log"
        stub = bin_dir / "docker"
        stub.write_text(f"#!/bin/sh\necho \"$@\" >> '{docker_log}'\nexit 1\n", encoding="utf-8")
        stub.chmod(0o755)
        registry = tmp_path / "owner-registry.json"
        registry.write_text(json.dumps({"schema_version": 1, "instances": [
            {"name": n, "path": f"/fake/{n}/instance"} for n in owner_names]}), encoding="utf-8")
        env = {k: v for k, v in os.environ.items() if k not in ("BASH_ENV", "ENV", "GIT_CONFIG_GLOBAL")}
        env.update(HOME=str(home), PATH=f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}",
                   TOMO_REGISTRY_FILE=str(registry), XDG_CONFIG_HOME=str(home / ".config"),
                   GIT_CONFIG_NOSYSTEM="1")
        return env, home, docker_log, registry
    return build


def run_install(env, root: Path, login: str = "token", name=None, max_duration_s=None, extra=()):
    name = name or "live-walk-" + root.name[len("tomo-live-walk-"):]
    args = [sys.executable, str(CLI), "install", "--root", str(root), "--name", name,
            "--vault", str(root / "vault"), "--port", str(PORT), "--key-file", str(root / "key"),
            "--review-block-from", str(REVIEW_FIXTURE), "--login", login]
    if max_duration_s is not None:
        args += ["--max-duration-s", str(max_duration_s)]
    proc = subprocess.run([*args, *extra], capture_output=True, text=True, timeout=300, env=env)
    lines = proc.stdout.splitlines()
    assert len(lines) == 1, f"stdout must be one JSON line, got {proc.stdout!r} (stderr {proc.stderr[-2000:]!r})"
    return proc.returncode, json.loads(lines[0]), proc


def tree_text(root: Path) -> str:
    parts = []
    for dirpath, _dirs, files in os.walk(root, followlinks=False):
        for name in files:
            path = Path(dirpath) / name
            if path.is_file() and not path.is_symlink():
                parts.append(path.read_bytes().decode("utf-8", "replace"))
    return "\n".join(parts)


# ── token mode: the full isolated install ─────────────────────────────────────

def test_token_install_is_isolated_unregistered_and_credential_free(run_root, sandbox_env):
    env, home, docker_log, owner_registry = sandbox_env()
    owner_before = _sha(owner_registry)
    real_before = _sha(OWNER_REGISTRY_FILE)
    started = time.monotonic()

    code, out, proc = run_install(env, run_root)

    elapsed = time.monotonic() - started
    assert code == 0, (out, proc.stderr[-3000:])
    runid = run_root.name[len("tomo-live-walk-"):]
    name = f"live-walk-{runid}"
    instance_root = run_root / "instance-root" / name
    assert out == {
        "ok": True, "name": name, "instance_path": str(instance_root / "instance"),
        "home": str(run_root / "home"), "config_file": str(instance_root / "tomo-install.json"),
        "port": PORT, "login": "token",
    }
    assert (instance_root / "instance" / "CLAUDE.md").is_file()

    # F2-AC3: unregistered — the owner's registries are byte-identical; only the run's own holds the name.
    assert _sha(owner_registry) == owner_before
    assert _sha(OWNER_REGISTRY_FILE) == real_before
    run_registry = json.loads((run_root / "registry.json").read_text(encoding="utf-8"))
    assert [i["name"] for i in run_registry["instances"]] == [name]
    assert json.loads((instance_root / "tomo-install.json").read_text())["instanceName"] == name

    # .mcp.json points at the run's port with the minted key, and nowhere else.
    mcp = json.loads((instance_root / "instance" / ".mcp.json").read_text(encoding="utf-8"))
    assert mcp["mcpServers"]["kado"]["url"] == f"http://host.docker.internal:{PORT}/mcp"
    assert mcp["mcpServers"]["kado"]["headers"]["Authorization"] == f"Bearer {KEY}"
    assert stat.S_IMODE((instance_root / "instance" / ".mcp.json").stat().st_mode) == 0o600
    # The key never travels on stdout or in the installer's output.
    assert KEY not in proc.stdout and KEY not in proc.stderr

    # F2-AC3: the test vault's review setup, read by the real /review reader, and no other key of the source.
    config_path = instance_root / "instance" / "config" / "vault-config.yaml"
    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    fixture = yaml.safe_load(REVIEW_FIXTURE.read_text(encoding="utf-8"))
    profile = rc.load_profile(instance_root / "instance" / "profiles", config)
    assert profile, "the instance's profile did not load"
    week = rc.review_setup(config, profile, "week")
    month = rc.review_setup(config, profile, "month")
    assert week is not None and month is not None
    assert rc.review_setup(config, profile, "quarter") is None
    assert (week.folder, week.format, week.inbox, week.template, week.template_base, week.calendar_base) == (
        "Placeholder Calendar/Weeks/", "GGGG-[W]WW", "Placeholder Inbox/", "Placeholder Weekly.md",
        "Placeholder Templates/", "Placeholder Calendar/")
    assert (month.folder, month.placement) == ("Placeholder Calendar/Months/", "inside")
    assert week.tracker_types == {"PlaceholderSleep": "integer"}
    assert config["review"] == fixture["review"]
    assert config["naming"]["calendar_patterns"]["daily"] == "YYYY-MM-DD"
    assert config["profile"] == "miyo"
    assert "Decoy" not in json.dumps(config)
    assert "# version: 0.2.0" in config_path.read_text(encoding="utf-8")

    # F3-AC2: no copy of the owner's Claude credentials anywhere in the run root.
    assert not (run_root / "home" / ".claude" / ".credentials.json").exists()
    assert json.loads((run_root / "home" / ".claude.json").read_text(encoding="utf-8")) == {"hasCompletedOnboarding": True}
    text = tree_text(run_root)
    for secret in (FAKE_ACCESS, FAKE_REFRESH, FAKE_EMAIL):
        assert secret not in text, secret

    # No ide lock (the entrypoint refuses more than one), no docker call, the fake home untouched.
    assert not list((run_root / "home").glob(".claude/ide/*.lock"))
    assert not docker_log.exists(), docker_log.read_text()
    assert (home / ".claude" / ".credentials.json").is_file()
    print(f"install wall time {elapsed:.1f} s")


def test_token_installer_never_sees_the_owner_login(run_root, sandbox_env, monkeypatch):
    """Layer 1 of F3-AC2: in token mode the installer runs with an empty HOME, so no copy is ever made."""
    env, _, _, _ = sandbox_env()
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    seen = {}
    real_token_login = inst._token_login

    def spy(home):
        seen["credentials"] = (home / ".claude" / ".credentials.json").exists()
        claude_json = home / ".claude.json"
        seen["claude_json"] = claude_json.read_text(encoding="utf-8") if claude_json.exists() else ""
        real_token_login(home)

    monkeypatch.setattr(inst, "_token_login", spy)
    runid = run_root.name[len("tomo-live-walk-"):]
    inst.install(str(run_root), f"live-walk-{runid}", str(run_root / "vault"), PORT,
                 str(run_root / "key"), str(REVIEW_FIXTURE), "token", None)
    assert seen["credentials"] is False
    assert FAKE_EMAIL not in seen["claude_json"]


def test_token_login_removes_a_copied_login(tmp_path):
    """Layer 2 of F3-AC2: whatever the installer left, the home ends with no credentials and only the onboarding flag."""
    home = make_fake_home(tmp_path, 10 * HOUR_S)
    inst._token_login(home)
    assert not (home / ".claude" / ".credentials.json").exists()
    assert json.loads((home / ".claude.json").read_text(encoding="utf-8")) == {"hasCompletedOnboarding": True}
    assert stat.S_IMODE((home / ".claude.json").stat().st_mode) == 0o600


# ── fallback mode ────────────────────────────────────────────────────────────

def test_fallback_copies_credentials_when_login_outlives_the_walk(run_root, sandbox_env):
    env, home, docker_log, _ = sandbox_env(expires_in_s=10 * HOUR_S)
    code, out, proc = run_install(env, run_root, login="fallback", max_duration_s=2 * HOUR_S)
    assert code == 0, (out, proc.stderr[-3000:])
    assert out["login"] == "fallback"
    copied = run_root / "home" / ".claude" / ".credentials.json"
    assert copied.read_bytes() == (home / ".claude" / ".credentials.json").read_bytes()
    assert FAKE_ACCESS not in proc.stdout + proc.stderr
    assert not docker_log.exists()


def test_fallback_refuses_a_login_that_expires_before_the_walk_ends(run_root, sandbox_env):
    env, home, _, _ = sandbox_env(expires_in_s=HOUR_S)
    code, out, proc = run_install(env, run_root, login="fallback", max_duration_s=2 * HOUR_S)
    assert code == 2
    assert out["ok"] is False
    assert "expires" in out["error"] and "maximum duration" in out["error"]
    assert FAKE_ACCESS not in out["error"] and FAKE_ACCESS not in proc.stderr
    # The short-lived copy does not stay behind.
    assert not (run_root / "home" / ".claude" / ".credentials.json").exists()


def test_fallback_refuses_when_there_is_no_login_to_copy(run_root, sandbox_env):
    env, _, _, _ = sandbox_env(expires_in_s=None)
    code, out, _ = run_install(env, run_root, login="fallback", max_duration_s=HOUR_S)
    assert code == 2
    assert "no Claude credentials" in out["error"]


def test_fallback_needs_a_maximum_duration(run_root, sandbox_env):
    env, _, _, _ = sandbox_env()
    code, out, _ = run_install(env, run_root, login="fallback")
    assert code == 2
    assert "--max-duration-s" in out["error"]
    assert not (run_root / "instance-root").exists()


# ── F8-AC4: the instance must point at the run's own Kado ──────────────────────

def test_port_mismatch_from_the_installer_is_a_guard_failure(run_root, sandbox_env, monkeypatch):
    env, _, _, _ = sandbox_env()
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    real_args = inst._installer_args

    def wrong_port(*args, **kwargs):
        argv = real_args(*args, **kwargs)
        argv[argv.index("--kado-port") + 1] = "23026"
        return argv

    monkeypatch.setattr(inst, "_installer_args", wrong_port)
    runid = run_root.name[len("tomo-live-walk-"):]
    with pytest.raises(Refusal, match="F8-AC4.*23026.*41235"):
        inst.install(str(run_root), f"live-walk-{runid}", str(run_root / "vault"), PORT,
                     str(run_root / "key"), str(REVIEW_FIXTURE), "token", None)


@pytest.mark.parametrize("url", [
    "http://host.docker.internal:23026/mcp",
    "http://host.docker.internal:23027/mcp",
    "http://192.168.1.5:41235/mcp",
    "https://host.docker.internal:41235/mcp",
    "http://host.docker.internal/mcp",
])
def test_guard_refuses_any_other_kado(tmp_path, url):
    mcp = tmp_path / ".mcp.json"
    mcp.write_text(json.dumps({"mcpServers": {"kado": {"type": "http", "url": url}}}), encoding="utf-8")
    with pytest.raises(Refusal, match="F8-AC4"):
        inst.check_mcp_kado(mcp, PORT)


def test_guard_refuses_a_second_server_and_a_missing_kado(tmp_path):
    mcp = tmp_path / ".mcp.json"
    own = {"type": "http", "url": f"http://host.docker.internal:{PORT}/mcp"}
    mcp.write_text(json.dumps({"mcpServers": {"kado": own, "other": {"url": "http://localhost:23026/mcp"}}}))
    with pytest.raises(Refusal, match="F8-AC4"):
        inst.check_mcp_kado(mcp, PORT)
    mcp.write_text(json.dumps({"mcpServers": {}}))
    with pytest.raises(Refusal, match="F8-AC4"):
        inst.check_mcp_kado(mcp, PORT)
    mcp.write_text(json.dumps({"mcpServers": {"kado": own}}))
    inst.check_mcp_kado(mcp, PORT)


# ── refusals before the installer runs ────────────────────────────────────────

def _refused_before_install(run_root, env, **kwargs):
    code, out, _ = run_install(env, run_root, **kwargs)
    assert code == 2, out
    assert out["ok"] is False
    assert not (run_root / "instance-root").exists()
    assert not (run_root / "home").exists()
    return out["error"]


def test_name_registered_by_the_owner_is_refused(run_root, sandbox_env):
    runid = run_root.name[len("tomo-live-walk-"):]
    env, _, _, registry = sandbox_env(owner_names=("tomo-instance", f"live-walk-{runid}"))
    before = _sha(registry)
    error = _refused_before_install(run_root, env)
    assert "already registered" in error
    assert _sha(registry) == before


def test_name_must_be_live_walk_plus_the_run_id(run_root, sandbox_env):
    env, _, _, _ = sandbox_env()
    assert "live-walk-" in _refused_before_install(run_root, env, name="tomo-instance")


def test_root_must_be_a_run_root_under_the_temp_folder(tmp_path, sandbox_env):
    env, _, _, _ = sandbox_env()
    fake_root = tmp_path / "tomo-live-walk-x"
    (fake_root / "vault").mkdir(parents=True)
    (fake_root / "key").write_text(KEY)
    code, out, _ = run_install(env, fake_root)
    assert code == 2
    assert "run root" in out["error"]
    assert not (fake_root / "instance-root").exists()


@pytest.mark.parametrize("port", ["23026", "23027", "23030", "80"])
def test_owner_and_low_ports_are_refused(run_root, sandbox_env, port):
    env, _, _, _ = sandbox_env()
    runid = run_root.name[len("tomo-live-walk-"):]
    args = [sys.executable, str(CLI), "install", "--root", str(run_root), "--name", f"live-walk-{runid}",
            "--vault", str(run_root / "vault"), "--port", port, "--key-file", str(run_root / "key"),
            "--review-block-from", str(REVIEW_FIXTURE), "--login", "token"]
    proc = subprocess.run(args, capture_output=True, text=True, timeout=60, env=env)
    assert proc.returncode == 2
    assert not (run_root / "instance-root").exists()


def test_review_source_without_a_review_block_is_refused(run_root, sandbox_env, tmp_path):
    env, _, _, _ = sandbox_env()
    source = tmp_path / "vault-config.yaml"
    source.write_text("schema_version: 1\nprofile: miyo\n", encoding="utf-8")
    runid = run_root.name[len("tomo-live-walk-"):]
    args = [sys.executable, str(CLI), "install", "--root", str(run_root), "--name", f"live-walk-{runid}",
            "--vault", str(run_root / "vault"), "--port", str(PORT), "--key-file", str(run_root / "key"),
            "--review-block-from", str(source), "--login", "token"]
    proc = subprocess.run(args, capture_output=True, text=True, timeout=60, env=env)
    assert proc.returncode == 2
    assert "review" in json.loads(proc.stdout)["error"]
    assert not (run_root / "instance-root").exists()


def _install_with_profile(run_root, env, tmp_path, profile):
    source = tmp_path / "vault-config.yaml"
    data = yaml.safe_load(REVIEW_FIXTURE.read_text(encoding="utf-8"))
    data["profile"] = profile
    source.write_text(yaml.safe_dump(data), encoding="utf-8")
    runid = run_root.name[len("tomo-live-walk-"):]
    args = [sys.executable, str(CLI), "install", "--root", str(run_root), "--name", f"live-walk-{runid}",
            "--vault", str(run_root / "vault"), "--port", str(PORT), "--key-file", str(run_root / "key"),
            "--review-block-from", str(source), "--login", "token"]
    return subprocess.run(args, capture_output=True, text=True, timeout=300, env=env)


def test_the_instance_takes_the_source_profile(run_root, sandbox_env, tmp_path):
    env, _, _, _ = sandbox_env()
    proc = _install_with_profile(run_root, env, tmp_path, "lyt")
    assert proc.returncode == 0, proc.stdout + proc.stderr[-2000:]
    instance = Path(json.loads(proc.stdout)["instance_path"])
    config = yaml.safe_load((instance / "config" / "vault-config.yaml").read_text(encoding="utf-8"))
    assert config["profile"] == "lyt"


def test_review_source_with_an_unknown_profile_is_refused(run_root, sandbox_env, tmp_path):
    env, _, _, _ = sandbox_env()
    proc = _install_with_profile(run_root, env, tmp_path, "no-such-profile")
    assert proc.returncode == 2
    assert "profile" in json.loads(proc.stdout)["error"]
    assert not (run_root / "instance-root").exists()


def test_merge_replaces_each_setup_key_whole_and_keeps_the_rest():
    installed = {"schema_version": 1, "profile": "miyo",
                 "concepts": {"inbox": "100 Inbox/", "project": "P/",
                              "calendar": {"base_path": "Calendar/",
                                           "granularities": {"daily": {"enabled": True, "path": "Calendar/Days/"}}}}}
    source = {"profile": "miyo", "concepts": {"calendar": {"granularities": {"weekly": {"enabled": True, "path": "W/"}}}},
              "naming": {"calendar_patterns": {"weekly": "GGGG-[W]WW"}}, "review": {"language": "de"},
              "tags": {"decoy": True}}
    merged = inst.merge_review_setup(installed, source)
    # concepts.calendar is replaced whole (no daily left over from the installer's profile defaults) ...
    assert merged["concepts"]["calendar"] == {"granularities": {"weekly": {"enabled": True, "path": "W/"}}}
    # ... a setup key the source does not have keeps the installer's value, other keys stay as installed.
    assert merged["concepts"]["inbox"] == "100 Inbox/"
    assert merged["concepts"]["project"] == "P/"
    assert merged["naming"] == {"calendar_patterns": {"weekly": "GGGG-[W]WW"}}
    assert merged["review"] == {"language": "de"}
    assert "tags" not in merged and "templates" not in merged
    assert installed["concepts"]["calendar"]["granularities"] == {"daily": {"enabled": True, "path": "Calendar/Days/"}}


def test_existing_home_is_refused(run_root, sandbox_env):
    env, _, _, _ = sandbox_env()
    (run_root / "home").mkdir()
    code, out, _ = run_install(env, run_root)
    assert code == 2
    assert "exists" in out["error"]
    assert not (run_root / "instance-root").exists()


# ── cleanup on every failure (review 0701a999..62da392f) ──────────────────────

def _scratch_homes() -> set:
    return set(tmp_base().glob("tomo-install-home-*"))


def _no_login_left(root: Path) -> None:
    assert not (root / "home" / ".claude" / ".credentials.json").exists()
    assert not (root / "home" / ".claude.json").exists()


def _install_in_process(run_root, login="fallback", max_duration_s=2 * HOUR_S):
    runid = run_root.name[len("tomo-live-walk-"):]
    return inst.install(str(run_root), f"live-walk-{runid}", str(run_root / "vault"), PORT,
                        str(run_root / "key"), str(REVIEW_FIXTURE), login, max_duration_s)


@pytest.fixture
def in_process_env(sandbox_env, monkeypatch):
    env, home, _, _ = sandbox_env(expires_in_s=10 * HOUR_S)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    return home


def test_fallback_guard_failure_leaves_no_login(run_root, in_process_env, monkeypatch):
    real_args = inst._installer_args

    def wrong_port(*args, **kwargs):
        argv = real_args(*args, **kwargs)
        argv[argv.index("--kado-port") + 1] = "23026"
        return argv

    monkeypatch.setattr(inst, "_installer_args", wrong_port)
    with pytest.raises(Refusal, match="F8-AC4"):
        _install_in_process(run_root)
    _no_login_left(run_root)


def test_fallback_review_copy_failure_leaves_no_login(run_root, in_process_env, monkeypatch):
    def broken(*_args):
        raise Refusal("forced review copy failure")

    monkeypatch.setattr(inst, "_copy_review_setup", broken)
    with pytest.raises(Refusal, match="forced review copy failure"):
        _install_in_process(run_root)
    _no_login_left(run_root)


def _fake_installer(tmp_path, monkeypatch, body: str) -> Path:
    """Replace install-tomo.sh by a script that copies a login into the home, then runs `body`."""
    pid_file = tmp_path / "installer.pid"
    script = tmp_path / "fake-install.sh"
    script.write_text(
        "#!/bin/bash\n"
        'mkdir -p "$1/.claude"\n'
        'cp "$HOME/.claude/.credentials.json" "$1/.claude/.credentials.json"\n'
        'cp "$HOME/.claude.json" "$1/.claude.json"\n'
        f"echo $$ > '{pid_file}'\n" + body + "\n", encoding="utf-8")
    script.chmod(0o755)
    monkeypatch.setattr(inst, "_installer_args", lambda paths, *_a, **_k: ["bash", str(script), str(paths.home)])
    return pid_file


def test_installer_failing_after_copying_the_login_leaves_none(run_root, in_process_env, monkeypatch, tmp_path):
    _fake_installer(tmp_path, monkeypatch, "exit 3")
    before = _scratch_homes()
    with pytest.raises(Refusal, match="exited 3"):
        _install_in_process(run_root)
    _no_login_left(run_root)
    assert _scratch_homes() == before


def test_installer_timeout_kills_it_and_leaves_no_login(run_root, in_process_env, monkeypatch, tmp_path):
    pid_file = _fake_installer(tmp_path, monkeypatch, "exec sleep 60")
    monkeypatch.setattr(inst, "INSTALL_TIMEOUT_S", 2)
    started = time.monotonic()
    with pytest.raises(Refusal, match="did not finish"):
        _install_in_process(run_root)
    # The 60 s sleep was killed, not waited out (a functional bound, not a timing measurement).
    assert time.monotonic() - started < 30
    _no_login_left(run_root)
    pid = int(pid_file.read_text())
    with pytest.raises(ProcessLookupError):
        os.kill(pid, 0)


def test_token_install_removes_its_scratch_home_on_success_and_failure(run_root, in_process_env, monkeypatch, tmp_path):
    before = _scratch_homes()
    _install_in_process(run_root, login="token", max_duration_s=None)
    assert _scratch_homes() == before
    shutil.rmtree(run_root / "home")
    shutil.rmtree(run_root / "instance-root")
    (run_root / "registry.json").unlink()
    _fake_installer(tmp_path, monkeypatch, "exit 4")
    with pytest.raises(Refusal, match="exited 4"):
        _install_in_process(run_root, login="token", max_duration_s=None)
    assert _scratch_homes() == before


@pytest.mark.parametrize("login", ["token", "fallback"])
def test_owner_git_and_claude_env_do_not_reach_the_installer(run_root, sandbox_env, tmp_path, login):
    env, _, _, _ = sandbox_env(expires_in_s=10 * HOUR_S)
    sentinel = tmp_path / "sentinel-gitconfig"
    sentinel.write_text("[user]\n\tname = Sentinel Leak Name\n\temail = sentinel-leak@example.invalid\n")
    xdg = tmp_path / "sentinel-xdg"
    (xdg / "git").mkdir(parents=True)
    (xdg / "git" / "config").write_text(sentinel.read_text())
    env.update(GIT_CONFIG_GLOBAL=str(sentinel), XDG_CONFIG_HOME=str(xdg),
               CLAUDE_CONFIG_DIR=str(tmp_path / "sentinel-claude"), ANTHROPIC_API_KEY="sentinel-api-key")
    code, out, proc = run_install(env, run_root, login=login, max_duration_s=2 * HOUR_S)
    assert code == 0, (out, proc.stderr[-3000:])
    text = tree_text(run_root)
    assert "Sentinel Leak" not in text and "sentinel-leak@" not in text and "sentinel-api-key" not in text
    assert "Sentinel Leak" not in proc.stderr


def test_a_setup_makes_the_instance_without_the_owners_file(run_root, sandbox_env):
    """Spec 052 T5.2a, with the real installer and the setup the garden walk uses: every file lies where the scripts read it."""
    setup = REPO / "scripts" / "live-walk" / "walks" / "_setup" / "garden"
    env, *_ = sandbox_env()
    name = "live-walk-" + run_root.name[len("tomo-live-walk-"):]
    proc = subprocess.run([sys.executable, str(CLI), "install", "--root", str(run_root), "--name", name, "--vault", str(run_root / "vault"),
                           "--port", str(PORT), "--key-file", str(run_root / "key"), "--setup", str(setup), "--login", "token"],
                          capture_output=True, text=True, timeout=300, env=env)
    out = json.loads(proc.stdout)
    assert proc.returncode == 0, out
    instance = Path(out["instance_path"])
    config, given = (yaml.safe_load(p.read_text(encoding="utf-8")) for p in (instance / "config" / "vault-config.yaml", setup / "vault-config.yaml"))
    assert {key: config[key] for key in given} == given and config["schema_version"] == 1
    for file, place in inst.SETUP_FILES.items():
        if file != "vault-config.yaml" and (setup / file).exists():
            assert (instance / place).read_bytes() == (setup / file).read_bytes(), file
