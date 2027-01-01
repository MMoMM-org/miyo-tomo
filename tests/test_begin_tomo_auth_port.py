"""The sign-in port of the launcher is reachable from this machine only (spec 052, T5.4).

`docker run -p 10000:10000` listens on every interface, so the whole network could
reach the container. The launcher is rendered the way install and update do it and
then run whole, with a stand-in for `docker` that records its arguments. No real
Docker, instance or network is touched.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
RENDER_LIB = REPO / "scripts" / "lib" / "render-launcher.sh"
TEMPLATE = REPO / "scripts" / "lib" / "begin-tomo.sh.template"
UPDATE = REPO / "scripts" / "update-tomo.sh"

LOOPBACK = ["127.0.0.1:10000:10000"]
PUBLISH_FLAGS = ("-p", "--publish", "-P", "--publish-all")

DOCKER_STUB = """#!/bin/bash
if [ "$1" = "run" ]; then printf '%s\\n' "$@" > "$DOCKER_ARGV"; fi
if [ "$1" = "image" ]; then echo 0; fi
exit 0
"""


def _render(root: Path) -> Path:
    launcher = root / "begin-tomo.sh"
    for name in ("instance", "home", "repo"):
        (root / name).mkdir()
    done = subprocess.run(
        ["/bin/bash", "-c", f'set -e\n. "{RENDER_LIB}"\nrender_launcher "$@"', "--",
         str(TEMPLATE), str(launcher), "demo", str(root / "instance"), str(root / "home"),
         str(root / "repo"), "9999"],
        capture_output=True, text=True, timeout=15,
    )
    assert done.returncode == 0, done.stderr
    return launcher


def _launch(root: Path, *flags: str, config: dict | None = None) -> tuple[list[str], str]:
    """Run the rendered launcher; return the arguments of `docker run` and the output."""
    launcher = _render(root)
    if config is not None:
        (root / "tomo-install.json").write_text(json.dumps(config), encoding="utf-8")
    bin_dir = root / "bin"
    bin_dir.mkdir()
    # curl answers "running", so the launcher starts no notifier on this machine.
    for name, body in (("docker", DOCKER_STUB), ("curl", "#!/bin/bash\nexit 0\n")):
        (bin_dir / name).write_text(body, encoding="utf-8")
        (bin_dir / name).chmod(0o755)
    argv = root / "argv.txt"
    done = subprocess.run(
        ["/bin/bash", str(launcher), *flags],
        capture_output=True, text=True, timeout=30, stdin=subprocess.DEVNULL,
        env={**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}", "DOCKER_ARGV": str(argv)},
    )
    assert done.returncode == 0, done.stdout + done.stderr
    return argv.read_text(encoding="utf-8").rstrip("\n").split("\n"), done.stdout


def _published(args: list[str]) -> list[str]:
    """Every published port, in each spelling docker accepts."""
    found = []
    for i, arg in enumerate(args):
        if arg in PUBLISH_FLAGS:
            found.append(args[i + 1] if arg in ("-p", "--publish") else arg)
        elif arg.startswith("--publish=") or re.match(r"-p.", arg):
            found.append(arg)
    return found


@pytest.mark.parametrize(("flags", "config"), [
    (["--auth-port"], None),
    ([], {"exposeAuthPort": True}),
    (["--auth-port"], {"exposeAuthPort": False}),
], ids=["flag", "config", "flag-over-config"])
def test_the_port_is_published_on_this_machine_only(tmp_path, flags, config):
    args, out = _launch(tmp_path, *flags, config=config)
    assert _published(args) == LOOPBACK
    assert "Auth port 10000 exposed on 127.0.0.1 only" in out


@pytest.mark.parametrize(("flags", "config"), [
    ([], None),
    ([], {"exposeAuthPort": False}),
    (["--no-auth-port"], {"exposeAuthPort": True}),
], ids=["neither", "config-false", "no-flag-over-config"])
def test_without_the_choice_no_port_is_published(tmp_path, flags, config):
    args, out = _launch(tmp_path, *flags, config=config)
    assert args[0] == "run" and "miyo-tomo:latest" in args
    assert _published(args) == []
    assert "Auth port 10000 not exposed" in out


@pytest.mark.parametrize("args", [
    ["-p", "10000:10000"], ["--publish", "10000:10000"], ["--publish=10000:10000"],
    ["-p10000:10000"], ["-P"], ["--publish-all"],
])
def test_an_open_port_would_be_noticed(args):
    assert _published(["run", *args]) not in ([], LOOPBACK)


def test_the_help_says_who_can_reach_the_port(tmp_path):
    done = subprocess.run(["/bin/bash", str(_render(tmp_path)), "--help"],
                          capture_output=True, text=True, timeout=15)
    assert done.returncode == 0, done.stderr
    text = " ".join(done.stdout.split())
    assert "Expose host port 10000 (the Claude Code OAuth callback port) on 127.0.0.1" in text
    assert "Only this machine can reach the port, not your network." in text


def test_the_launcher_parses_under_the_system_bash(tmp_path):
    done = subprocess.run(["/bin/bash", "-n", str(_render(tmp_path))],
                          capture_output=True, text=True, timeout=15)
    assert (done.returncode, done.stderr) == (0, "")


def test_an_update_replaces_the_launcher_with_the_open_port(tmp_path):
    """The update compares versions, so without a new number the old launcher would stay."""
    root = tmp_path / "demo"
    for name in ("instance/.claude", "home"):
        (root / name).mkdir(parents=True)
    launcher = root / "begin-tomo.sh"
    launcher.write_text("#!/bin/bash\n# version: 0.20.1\nAUTH_FLAGS=(-p 10000:10000)\n", encoding="utf-8")
    config = root / "tomo-install.json"
    config.write_text(json.dumps({
        "version": "0.0.0", "instanceName": "demo", "instanceLocation": str(root),
        "instancePath": str(root / "instance"), "launcherPath": str(launcher),
        "homePath": str(root / "home"), "vaultPath": str(tmp_path / "vault"),
        "profile": "miyo", "profileVersion": "0.0.0", "lifecyclePrefix": "tomo",
        "kado": {"host": "127.0.0.1", "port": 23026, "protocol": "http"},
        "voice": {"enabled": False, "model": "", "language": ""},
        "installedAt": "2026-01-01T00:00:00Z", "tomoVersion": "0.0.0",
    }), encoding="utf-8")
    done = subprocess.run(
        ["/bin/bash", str(UPDATE), "--config-file", str(config), "--yolo"],
        capture_output=True, text=True, timeout=120, cwd=root, stdin=subprocess.DEVNULL,
        env={**os.environ, "TOMO_REGISTRY_FILE": str(tmp_path / "instances.json")},
    )
    assert done.returncode == 0, done.stdout + done.stderr
    assert "AUTH_FLAGS=(-p 127.0.0.1:10000:10000)" in launcher.read_text(encoding="utf-8")
