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

import live_walk_common as common  # noqa: E402
import live_walk_snapshot as snap  # noqa: E402
import live_walk_vault as vault_mod  # noqa: E402

KADO_DATA = Path(".obsidian") / "plugins" / "miyo-kado" / "data.json"
DAYS = Path("Calendar") / "Days"


def node_tmp_base(env) -> Path:
    """Node's `realpathSync(os.tmpdir())` on POSIX, the reference `tmp_base()` must match."""
    base = next((env[name] for name in ("TMPDIR", "TMP", "TEMP") if env.get(name)), "/tmp")
    return Path(os.path.realpath(base[:-1] if len(base) > 1 and base.endswith("/") else base))


TMP_BASE = node_tmp_base(os.environ)
KEY_FORM = re.compile(r"^kado_[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$")
FREE_PORT = 41234


def run_cli(*args: str, env=None, cwd=None) -> tuple[int, dict, str, str]:
    proc = subprocess.run([sys.executable, str(CLI), *args], capture_output=True, text=True, timeout=60,
                          env=env, cwd=cwd)
    lines = proc.stdout.splitlines()
    assert len(lines) == 1, f"stdout must be one JSON line, got {proc.stdout!r} (stderr {proc.stderr!r})"
    return proc.returncode, json.loads(lines[0]), proc.stdout, proc.stderr


def prepare(golden: Path, dest: Path, port: int = FREE_PORT, seeds: list | str | None = None, env=None, cwd=None):
    args = ["prepare-vault", "--golden", str(golden), "--dest", str(dest), "--port", str(port)]
    if seeds is not None:
        args += ["--seeds", seeds if isinstance(seeds, str) else json.dumps(seeds)]
    return run_cli(*args, env=env, cwd=cwd)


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


# --- review fixes: Node's temp folder, every write inside the run root -------------------

def test_tmp_base_follows_node_order_and_strips_a_trailing_slash(monkeypatch, tmp_path):
    first, second = tmp_path / "tmp-var", tmp_path / "temp-var"
    first.mkdir()
    second.mkdir()
    monkeypatch.delenv("TMPDIR", raising=False)
    monkeypatch.setenv("TMP", f"{first}/")
    monkeypatch.setenv("TEMP", str(second))
    assert common.tmp_base() == Path(os.path.realpath(first))
    monkeypatch.setenv("TMPDIR", "")
    monkeypatch.delenv("TMP")
    assert common.tmp_base() == Path(os.path.realpath(second))
    monkeypatch.delenv("TEMP")
    assert common.tmp_base() == Path(os.path.realpath("/tmp"))


def test_run_root_follows_tmp_not_temp_when_tmpdir_is_unset(golden, tmp_path):
    first, second = tmp_path / "tmp-var", tmp_path / "temp-var"
    first.mkdir()
    second.mkdir()
    env = {k: v for k, v in os.environ.items() if k not in ("TMPDIR", "TMP", "TEMP")}
    env.update(TMP=str(first), TEMP=str(second))
    assert node_tmp_base(env) == Path(os.path.realpath(first))
    under_temp = second / "tomo-live-walk-temp"
    under_temp.mkdir()
    code, out, _, _ = prepare(golden, under_temp / "vault", env=env)
    assert code == 2, out
    assert list(under_temp.iterdir()) == []
    under_tmp = first / "tomo-live-walk-tmp"
    under_tmp.mkdir()
    code, out, _, _ = prepare(golden, under_tmp / "vault", env=env)
    assert code == 0, out


def test_tmpdir_naming_a_missing_folder_never_falls_back_to_the_cwd(golden, run_root, tmp_path):
    env = {**os.environ, "TMPDIR": str(tmp_path / "missing")}
    code, out, _, _ = prepare(golden, run_root / "vault", env=env, cwd=str(run_root.parent))
    assert code == 2, out
    assert list(run_root.iterdir()) == []


def test_a_copy_that_fails_half_way_leaves_no_vault(own_golden, run_root):
    blocked = own_golden / "Notes" / "Fixture note.md"
    blocked.chmod(0)
    try:
        with pytest.raises(OSError):
            vault_mod.prepare_vault(str(own_golden), str(run_root / "vault"), FREE_PORT, "[]")
    finally:
        blocked.chmod(0o600)
    assert list(run_root.iterdir()) == []


@pytest.mark.parametrize("folder", ["../escape", "Calendar/../../escape", "{outside}"])
def test_daily_folder_leaving_the_vault_is_refused(own_golden, run_root, tmp_path, folder):
    """The escape target exists and holds a daily note, so only the folder guard can refuse it."""
    escape = run_root / "escape" if "{" not in folder else tmp_path / "outside"
    escape.mkdir()
    (escape / "2026-09-12.md").write_text("# 2026-09-12\n", encoding="utf-8")
    named = folder.replace("{outside}", str(escape))
    (own_golden / ".obsidian" / "daily-notes.json").write_text(json.dumps({"folder": named}), encoding="utf-8")
    code, out, _, _ = prepare(own_golden, run_root / "vault",
                              seeds=[{"kind": "dailies", "from": "2026-09-13", "to": "2026-09-13"}])
    assert code == 2, out
    assert "leaves the vault" in out["error"], out
    assert sorted(p.name for p in escape.iterdir()) == ["2026-09-12.md"]
    assert sorted(p.name for p in run_root.iterdir()) == (["escape"] if escape.parent == run_root else [])


def test_daily_folder_linked_outside_the_vault_is_refused(own_golden, run_root, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "2026-09-12.md").write_text("# 2026-09-12\n", encoding="utf-8")
    before = tree_hash(outside)
    (own_golden / "Journal").symlink_to(outside)
    (own_golden / ".obsidian" / "daily-notes.json").write_text(json.dumps({"folder": "Journal"}), encoding="utf-8")
    code, out, _, _ = prepare(own_golden, run_root / "vault",
                              seeds=[{"kind": "dailies", "from": "2026-09-13", "to": "2026-09-13"}])
    assert code == 2, out
    assert tree_hash(outside) == before
    assert list(run_root.iterdir()) == []


def test_a_key_write_failing_half_way_leaves_no_key_file(golden, run_root, monkeypatch):
    real_fdopen = os.fdopen
    calls = []

    class FailingWrite:
        def __init__(self, handle):
            self.handle = handle

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            self.handle.close()

        def write(self, text):
            self.handle.write(text[:3])
            self.handle.flush()
            raise OSError(28, "No space left on device")

    def fdopen(fd, *args, **kwargs):
        handle = real_fdopen(fd, *args, **kwargs)
        calls.append(fd)
        return FailingWrite(handle) if len(calls) == 2 else handle

    monkeypatch.setattr(vault_mod.os, "fdopen", fdopen)
    with pytest.raises(OSError):
        vault_mod.prepare_vault(str(golden), str(run_root / "vault"), FREE_PORT, "[]")
    assert len(calls) == 2, "the second file written must be the key file"
    assert list(run_root.iterdir()) == []


# --- spec 051 T5.2a: note seeds ---------------------------------------------------------

NOTE_TEXT = "---\ntitle: Seeded\n---\n# Seeded\n\n## Hintergrund\n\nText.\n"


def test_note_seed_writes_the_note_and_lists_it(golden, run_root):
    seeds = [{"kind": "note", "path": "Atlas/202 Notes/Seeded Walk.md", "content": NOTE_TEXT}]
    code, out, _, _ = prepare(golden, run_root / "vault", seeds=seeds)
    assert code == 0, out
    assert (run_root / "vault" / "Atlas" / "202 Notes" / "Seeded Walk.md").read_text(encoding="utf-8") == NOTE_TEXT
    assert out["seeded"] == ["Atlas/202 Notes/Seeded Walk.md"]


def test_note_seed_never_overwrites_a_golden_file_and_the_copy_is_removed(golden, run_root):
    existing = next(p for p in sorted((golden / "Notes").rglob("*.md")))
    rel = existing.relative_to(golden).as_posix()
    code, out, _, _ = prepare(golden, run_root / "vault", seeds=[{"kind": "note", "path": rel, "content": NOTE_TEXT}])
    assert code == 2, out
    assert "never overwritten" in out["error"]
    assert list(run_root.iterdir()) == []


def test_note_and_dailies_seeds_together(golden, run_root):
    seeds = [{"kind": "dailies", "from": "2026-09-13", "to": "2026-09-13"},
             {"kind": "note", "path": "Walk/Seeded.md", "content": NOTE_TEXT}]
    code, out, _, _ = prepare(golden, run_root / "vault", seeds=seeds)
    assert code == 0, out
    assert "Walk/Seeded.md" in out["seeded"]
    assert any(path.endswith("2026-09-13.md") for path in out["seeded"])


@pytest.mark.parametrize("path", [
    "/abs/Note.md", "../Note.md", "A/../Note.md", "A/./Note.md", "A//Note.md", "A\\Note.md",
    "100 Inbox/Note.md", ".obsidian/Note.md", "A/.hidden/Note.md", "Note.txt", "Note", "",
])
def test_note_seed_with_a_refused_path(golden, run_root, path):
    code, out, _, _ = prepare(golden, run_root / "vault", seeds=[{"kind": "note", "path": path, "content": NOTE_TEXT}])
    assert code == 2, out
    assert list(run_root.iterdir()) == []


@pytest.mark.parametrize("seed", [
    {"kind": "note", "path": "Walk/A.md"},
    {"kind": "note", "path": "Walk/A.md", "content": 3},
    {"kind": "note", "path": "Walk/A.md", "content": "x", "fixture": "a.md"},
])
def test_note_seed_with_bad_fields(golden, run_root, seed):
    code, out, _, _ = prepare(golden, run_root / "vault", seeds=[seed])
    assert code == 2, out
    assert list(run_root.iterdir()) == []


def test_two_note_seeds_on_one_path_are_refused(golden, run_root):
    seed = {"kind": "note", "path": "Walk/A.md", "content": NOTE_TEXT}
    code, out, _, _ = prepare(golden, run_root / "vault", seeds=[seed, seed])
    assert code == 2, out
    assert "twice" in out["error"]


def test_note_seed_through_a_folder_linked_outside_the_vault_is_refused(own_golden, run_root, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (own_golden / "Linked").symlink_to(outside)
    code, out, _, _ = prepare(own_golden, run_root / "vault", seeds=[{"kind": "note", "path": "Linked/sub/A.md", "content": NOTE_TEXT}])
    assert code == 2, out
    assert list(outside.iterdir()) == []
    assert list(run_root.iterdir()) == []
