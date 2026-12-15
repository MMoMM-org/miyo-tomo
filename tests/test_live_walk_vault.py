"""test_live_walk_vault.py — `live_walk.py prepare-vault`: a run's vault copy, Kado key, port and seeds (spec 049 T2.2, PRD F2-AC1, F4-AC9).

The golden folder is made by T2.1's `snapshot` from the synthetic fixture vault
`tests/fixtures/049-live-walks/vault/` into a pytest temp folder. Each run root
is a `tomo-live-walk-*` folder directly under the real system temp folder, made
and removed by the `run_root` fixture. The command is called the way the runner
calls it: as a child process, reading the one JSON object on stdout.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[1]
LIB = REPO / "scripts" / "lib"
CLI = LIB / "live_walk.py"
FIXTURE = REPO / "tests" / "fixtures" / "049-live-walks" / "vault"
sys.path.insert(0, str(LIB))

import live_walk_snapshot as snap  # noqa: E402

KADO_DATA = Path(".obsidian") / "plugins" / "miyo-kado" / "data.json"
DAYS = Path("Calendar") / "Days"
TMP_BASE = Path(os.path.realpath(tempfile.gettempdir()))
KEY_FORM = re.compile(r"^kado_[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$")
FREE_PORT = 41234


def run_cli(*args: str) -> tuple[int, dict, str, str]:
    proc = subprocess.run([sys.executable, str(CLI), *args], capture_output=True, text=True, timeout=60)
    lines = proc.stdout.splitlines()
    assert len(lines) == 1, f"stdout must be one JSON line, got {proc.stdout!r} (stderr {proc.stderr!r})"
    return proc.returncode, json.loads(lines[0]), proc.stdout, proc.stderr


def prepare(golden: Path, dest: Path, port: int = FREE_PORT, seeds: list | str | None = None):
    args = ["prepare-vault", "--golden", str(golden), "--dest", str(dest), "--port", str(port)]
    if seeds is not None:
        args += ["--seeds", seeds if isinstance(seeds, str) else json.dumps(seeds)]
    return run_cli(*args)


def tree_hash(root: Path) -> str:
    """Paths, modes, mtimes and bytes of every entry below `root`."""
    digest = hashlib.sha256()
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames.sort()
        for name in sorted(dirnames + filenames):
            path = Path(dirpath) / name
            info = path.lstat()
            digest.update(f"{path.relative_to(root)}\0{stat.S_IMODE(info.st_mode)}\0{info.st_mtime_ns}\0".encode())
            if stat.S_ISREG(info.st_mode):
                digest.update(path.read_bytes())
    return digest.hexdigest()


@pytest.fixture(scope="module")
def golden(tmp_path_factory) -> Path:
    dest = tmp_path_factory.mktemp("golden-049") / "golden"
    snap.snapshot(str(FIXTURE), str(dest))
    return dest


@pytest.fixture
def own_golden(golden, tmp_path) -> Path:
    """A copy of the golden folder a test may change."""
    copy = tmp_path / "golden"
    shutil.copytree(golden, copy, symlinks=True)
    return copy


@pytest.fixture
def run_root():
    root = Path(tempfile.mkdtemp(prefix="tomo-live-walk-", dir=TMP_BASE))
    try:
        yield root
    finally:
        shutil.rmtree(root, ignore_errors=True)


@pytest.fixture
def prepared(golden, run_root):
    before = tree_hash(golden)
    result = prepare(golden, run_root / "vault",
                     seeds=[{"kind": "dailies", "from": "2026-09-12", "to": "2026-09-15"}])
    return result, run_root, before


def kado(vault: Path) -> dict:
    return json.loads((vault / KADO_DATA).read_text(encoding="utf-8"))


# --- F2-AC1: the copy, its own key, its own port ---------------------------------------

def test_copy_lands_under_the_run_root_only(prepared):
    (code, out, _, _), root, _ = prepared
    assert code == 0, out
    assert out["ok"] is True
    assert sorted(p.name for p in root.iterdir()) == ["key", "vault"]
    assert Path(out["vault"]) == root / "vault"
    assert (root / "vault" / "Notes" / "Fixture note.md").is_file()


def test_minted_key_has_the_kado_form_and_reaches_apikeys_0(prepared, golden):
    (code, out, _, _), root, _ = prepared
    assert code == 0, out
    key = (root / "key").read_text(encoding="utf-8")
    assert KEY_FORM.match(key), key
    assert out["key_ref"] == str(root / "key")
    after, before = kado(root / "vault"), kado(golden)
    assert after["apiKeys"][0]["id"] == key
    assert after["apiKeys"][0] == {**before["apiKeys"][0], "id": key}
    assert after["apiKeys"][1:] == before["apiKeys"][1:]
    assert {k: v for k, v in after.items() if k not in ("apiKeys", "server")} == \
        {k: v for k, v in before.items() if k not in ("apiKeys", "server")}


def test_key_file_is_0600(prepared):
    (code, out, _, _), root, _ = prepared
    assert code == 0, out
    assert stat.S_IMODE((root / "key").stat().st_mode) == 0o600


def test_key_never_appears_on_stdout_or_stderr(prepared):
    (code, out, stdout, stderr), root, _ = prepared
    assert code == 0, out
    key = (root / "key").read_text(encoding="utf-8")
    assert key not in stdout
    assert key not in stderr
    assert key.removeprefix("kado_") not in stdout


def test_two_runs_mint_different_keys(golden, run_root):
    other = Path(tempfile.mkdtemp(prefix="tomo-live-walk-", dir=TMP_BASE))
    try:
        assert prepare(golden, run_root / "vault")[0] == 0
        assert prepare(golden, other / "vault")[0] == 0
        assert (run_root / "key").read_text() != (other / "key").read_text()
    finally:
        shutil.rmtree(other, ignore_errors=True)


def test_port_is_set_and_host_stays_local(prepared):
    (code, out, _, _), root, _ = prepared
    assert code == 0, out
    assert out["port"] == FREE_PORT
    server = kado(root / "vault")["server"]
    assert server["port"] == FREE_PORT
    assert server["host"] == "127.0.0.1"


def test_host_is_forced_local_when_the_golden_says_otherwise(own_golden, run_root):
    data = kado(own_golden)
    data["server"]["host"] = "0.0.0.0"
    (own_golden / KADO_DATA).write_text(json.dumps(data), encoding="utf-8")
    code, out, _, _ = prepare(own_golden, run_root / "vault")
    assert code == 0, out
    assert kado(run_root / "vault")["server"]["host"] == "127.0.0.1"


@pytest.mark.parametrize("port", [23026, 23027, 23030, 0, 80, 1023, 65536, -1])
def test_reserved_or_out_of_range_port_is_refused(golden, run_root, port):
    code, out, _, _ = prepare(golden, run_root / "vault", port=port)
    assert code == 2, out
    assert out["ok"] is False
    assert list(run_root.iterdir()) == []


# --- F4-AC9: seeds in the copy, never in the golden folder -----------------------------

def test_dailies_seed_writes_neutral_notes_in_the_daily_structure(prepared, golden):
    (code, out, _, _), root, _ = prepared
    assert code == 0, out
    assert out["seeded"] == [str(DAYS / f"2026-09-{d}.md") for d in (13, 14, 15)]
    for day in (13, 14, 15):
        text = (root / "vault" / DAYS / f"2026-09-{day}.md").read_text(encoding="utf-8")
        assert text == f"# 2026-09-{day}\n"
        assert not (golden / DAYS / f"2026-09-{day}.md").exists()


def test_existing_daily_is_skipped_and_left_as_it_is(prepared, golden):
    (code, out, _, _), root, _ = prepared
    assert code == 0, out
    assert out["seed_skipped"] == [str(DAYS / "2026-09-12.md")]
    assert (root / "vault" / DAYS / "2026-09-12.md").read_bytes() == (golden / DAYS / "2026-09-12.md").read_bytes()


def test_seed_copies_frontmatter_keys_and_headings_without_prose(own_golden, run_root):
    model = ("---\ndate: 2026-09-20\ntags:\n  - daily\nmood: happy\n---\n"
             "# 2026-09-20\n\nA private line about the day.\n\n## Log\n\n- met someone\n\n"
             "```\n# not a heading\n```\n\n### Tasks for 2026-09-20\n")
    (own_golden / DAYS / "2026-09-20.md").write_text(model, encoding="utf-8")
    code, out, _, _ = prepare(own_golden, run_root / "vault",
                              seeds=[{"kind": "dailies", "from": "2026-09-21", "to": "2026-09-21"}])
    assert code == 0, out
    text = (run_root / "vault" / DAYS / "2026-09-21.md").read_text(encoding="utf-8")
    _, front, body = text.split("---\n", 2)
    assert yaml.safe_load(front) == {"date": "2026-09-21", "tags": None, "mood": None}
    assert list(yaml.safe_load(front)) == ["date", "tags", "mood"]
    assert body == "# 2026-09-21\n\n## Log\n\n### Tasks for 2026-09-21\n"


def test_daily_folder_comes_from_daily_notes_settings(own_golden, run_root):
    (own_golden / "Journal").mkdir()
    (own_golden / "Journal" / "2026-01-01.md").write_text("# 2026-01-01\n\nprose\n", encoding="utf-8")
    (own_golden / ".obsidian" / "daily-notes.json").write_text(json.dumps({"folder": "Journal"}), encoding="utf-8")
    code, out, _, _ = prepare(own_golden, run_root / "vault",
                              seeds=[{"kind": "dailies", "from": "2026-09-13", "to": "2026-09-13"}])
    assert code == 0, out
    assert out["seeded"] == ["Journal/2026-09-13.md"]


def test_seeds_default_to_none(golden, run_root):
    code, out, _, _ = prepare(golden, run_root / "vault")
    assert code == 0, out
    assert out["seeded"] == [] and out["seed_skipped"] == []


@pytest.mark.parametrize("seeds", [
    '{"kind": "dailies"}',
    "not json",
    [{"kind": "weeklies", "from": "2026-09-13", "to": "2026-09-14"}],
    [{"kind": "dailies", "from": "2026-09-13", "to": "2026-09-14", "extra": 1}],
    [{"kind": "dailies", "from": "2026-09-13"}],
    [{"kind": "dailies", "from": "2026-9-13", "to": "2026-09-14"}],
    [{"kind": "dailies", "from": "2026-09-31", "to": "2026-10-01"}],
    [{"kind": "dailies", "from": "2026-09-14", "to": "2026-09-13"}],
    [{"kind": "dailies", "from": "2026-01-01", "to": "2026-12-31"}],
])
def test_bad_seeds_are_refused(golden, run_root, seeds):
    code, out, _, _ = prepare(golden, run_root / "vault", seeds=seeds)
    assert code == 2, out
    assert list(run_root.iterdir()) == []


def test_ambiguous_daily_folder_is_refused_and_the_copy_removed(own_golden, run_root):
    (own_golden / "Other").mkdir()
    for name in sorted(os.listdir(own_golden / DAYS)):
        (own_golden / "Other" / name).write_text("# x\n", encoding="utf-8")
    code, out, _, _ = prepare(own_golden, run_root / "vault",
                              seeds=[{"kind": "dailies", "from": "2026-09-13", "to": "2026-09-13"}])
    assert code == 2, out
    assert "ambiguous" in out["error"]
    assert list(run_root.iterdir()) == []


def test_golden_folder_tree_hash_is_unchanged(prepared, golden):
    (code, out, _, _), _, before = prepared
    assert code == 0, out
    assert tree_hash(golden) == before


# --- guards -------------------------------------------------------------------------------

def test_destination_outside_a_run_root_is_refused(golden, tmp_path):
    dest = tmp_path / "vault"
    code, out, _, _ = prepare(golden, dest)
    assert code == 2, out
    assert not dest.exists()


@pytest.mark.parametrize("make_dest", [
    lambda root: root / "copy",
    lambda root: root / "vault" / "vault",
    lambda root: root,
])
def test_destination_that_is_not_run_root_vault_is_refused(golden, run_root, make_dest):
    code, out, _, _ = prepare(golden, make_dest(run_root))
    assert code == 2, out
    assert list(run_root.iterdir()) == []


def test_run_root_without_the_prefix_is_refused(golden):
    root = Path(tempfile.mkdtemp(prefix="not-a-live-walk-", dir=TMP_BASE))
    try:
        code, out, _, _ = prepare(golden, root / "vault")
        assert code == 2, out
        assert list(root.iterdir()) == []
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_run_root_reached_through_a_symbolic_link_elsewhere_is_refused(golden, tmp_path):
    target = tmp_path / "elsewhere"
    target.mkdir()
    link = TMP_BASE / f"tomo-live-walk-link-{os.getpid()}-{id(target)}"
    link.symlink_to(target)
    try:
        code, out, _, _ = prepare(golden, link / "vault")
        assert code == 2, out
        assert list(target.iterdir()) == []
    finally:
        link.unlink()


def test_existing_destination_or_key_is_refused(golden, run_root):
    (run_root / "key").write_text("old", encoding="utf-8")
    code, out, _, _ = prepare(golden, run_root / "vault")
    assert code == 2, out
    assert not (run_root / "vault").exists()
    (run_root / "key").unlink()
    (run_root / "vault").mkdir()
    code, out, _, _ = prepare(golden, run_root / "vault")
    assert code == 2, out
    assert list((run_root / "vault").iterdir()) == []


def test_golden_without_kado_settings_is_refused(own_golden, run_root):
    (own_golden / KADO_DATA).unlink()
    code, out, _, _ = prepare(own_golden, run_root / "vault")
    assert code == 2, out
    assert list(run_root.iterdir()) == []
