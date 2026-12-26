"""test_live_walk_snapshot.py — `live_walk.py snapshot`: the slim, secret-free golden copy (spec 049 T2.1, PRD F1).

Every test copies the synthetic fixture vault `tests/fixtures/049-live-walks/vault/`
into pytest temp folders, never the real test vault, and calls the command the
way the runner does: as a child process, reading the one JSON object on stdout.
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
import uuid
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
LIB = REPO / "scripts" / "lib"
CLI = LIB / "live_walk.py"
FIXTURE = REPO / "tests" / "fixtures" / "049-live-walks" / "vault"
HASHI_MJS = REPO / "scripts" / "docs-shots" / "lib" / "hashi.mjs"
sys.path.insert(0, str(LIB))

import live_walk_snapshot as snap  # noqa: E402

FAKE_SECRET_MARKERS = ("fixture-fake-key", "fixture-fake-bridge-token")
PLUGINS_DIR = Path(".obsidian") / "plugins"


def run_cli(*args: str) -> tuple[int, dict, str]:
    proc = subprocess.run([sys.executable, str(CLI), *args], capture_output=True, text=True, timeout=60)
    lines = proc.stdout.splitlines()
    assert len(lines) == 1, f"stdout must be one JSON line, got {proc.stdout!r} (stderr {proc.stderr!r})"
    return proc.returncode, json.loads(lines[0]), proc.stderr


def tree_hash(root: Path) -> str:
    """Paths, modes, link targets and bytes of every entry below `root`."""
    digest = hashlib.sha256()
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames.sort()
        for name in sorted(dirnames + filenames):
            path = Path(dirpath) / name
            info = path.lstat()
            digest.update(f"{path.relative_to(root)}\0{stat.S_IMODE(info.st_mode)}\0{info.st_mtime_ns}\0".encode())
            if stat.S_ISLNK(info.st_mode):
                digest.update(os.readlink(path).encode())
            elif stat.S_ISREG(info.st_mode):
                digest.update(path.read_bytes())
    return digest.hexdigest()


@pytest.fixture(scope="module")
def made(tmp_path_factory):
    """One snapshot of the fixture vault: (exit code, stdout JSON, golden folder, source hash before)."""
    base = tmp_path_factory.mktemp("snapshot")
    source = base / "source-vault"
    shutil.copytree(FIXTURE, source, symlinks=True)
    before = tree_hash(source)
    dest = base / "live-walk" / "golden"
    code, out, _ = run_cli("snapshot", "--source", str(source), "--dest", str(dest))
    if code != 0 or not (dest / ".obsidian").is_dir():
        pytest.fail(f"snapshot did not make a golden folder: exit {code}, {out}")
    return code, out, dest, source, before


# --- F1-AC1: notes, settings, four plugins ---------------------------------------------

def test_snapshot_exits_0_with_the_result_object(made):
    code, out, dest, _, _ = made
    assert code == 0, out
    assert out["ok"] is True
    assert dest.is_dir()


def test_only_the_four_allowed_plugins_remain(made):
    _, out, dest, _, _ = made
    kept = sorted(p.name for p in (dest / PLUGINS_DIR).iterdir())
    assert kept == sorted(["miyo-kado", "miyo-tomo-hashi", "templater-obsidian", "obsidian-linter"])
    listed = json.loads((dest / ".obsidian" / "community-plugins.json").read_text())
    assert sorted(listed) == kept
    assert sorted(out["plugins"]) == kept


def test_the_plugin_allowlist_is_a_module_constant():
    assert snap.PLUGIN_ALLOWLIST == ("miyo-kado", "miyo-tomo-hashi", "templater-obsidian", "obsidian-linter")


def test_notes_and_vault_settings_are_copied_byte_for_byte(made):
    _, _, dest, source, _ = made
    for rel in ("Notes/Fixture note.md", "100 Inbox/Fixture inbox note.md", "Templates/Daily.md",
                ".obsidian/app.json", "Attachments/Kept attachment.txt",
                ".obsidian/plugins/templater-obsidian/data.json", ".obsidian/plugins/miyo-kado/main.js"):
        assert (dest / rel).read_bytes() == (source / rel).read_bytes(), rel


def test_counts_in_the_result_match_the_golden_folder(made):
    _, out, dest, _, _ = made
    files = [p for p in dest.rglob("*") if p.is_file()]
    assert out["files"] == len(files)
    assert out["bytes"] == sum(p.stat().st_size for p in files)


# --- F1-AC2: caches, logs, archives, trash, zips ----------------------------------------

@pytest.mark.parametrize("rel", [".smart-env", "logs", ".trash", ".spec-040-archive",
                                 "Attachments/fixture-export.zip"])
def test_excluded_items_are_not_copied(made, rel):
    _, out, dest, _, _ = made
    assert not (dest / rel).exists()
    assert rel in out["excluded"]


def test_no_zip_file_anywhere(made):
    _, _, dest, _, _ = made
    assert not [p for p in dest.rglob("*") if p.suffix.lower() == ".zip"]


# --- F1-AC3: review documents and instruction sets in the inbox -------------------------

@pytest.mark.parametrize("rel", [
    "100 Inbox/2026-Q1 Review.md", "100 Inbox/2026-W14 Review.md", "100 Inbox/2026-01 Review.md",
    "100 Inbox/Sub/2026-W15 Review.md",
    "100 Inbox/2026-W14_instructions.json", "100 Inbox/2026-W14_instructions.md",
    "100 Inbox/2026-09-10_1200_instructions.json", "100 Inbox/2026-09-10_1200_instructions.md",
])
def test_review_documents_and_instruction_sets_are_dropped(made, rel):
    _, out, dest, _, _ = made
    assert not (dest / rel).exists()
    assert rel in out["excluded"]


def test_other_inbox_notes_stay(made):
    _, _, dest, _, _ = made
    assert (dest / "100 Inbox" / "Notes on a Review.md").is_file()
    assert (dest / "100 Inbox" / "Fixture inbox note.md").is_file()


# --- F1-AC4: no working Kado key, no Hashi bridge token --------------------------------

def test_every_kado_key_is_the_placeholder_and_the_rest_is_kept(made):
    _, _, dest, source, _ = made
    rel = PLUGINS_DIR / "miyo-kado" / "data.json"
    before, after = json.loads((source / rel).read_text()), json.loads((dest / rel).read_text())
    assert [k["id"] for k in after["apiKeys"]] == [snap.KADO_KEY_PLACEHOLDER] * len(before["apiKeys"])
    for old, new in zip(before["apiKeys"], after["apiKeys"]):
        assert {k: v for k, v in new.items() if k != "id"} == {k: v for k, v in old.items() if k != "id"}
    assert {k: v for k, v in after.items() if k != "apiKeys"} == {k: v for k, v in before.items() if k != "apiKeys"}


def test_the_placeholder_is_not_a_kado_key_shape():
    assert not re.fullmatch(r"kado_[0-9a-f-]{36}", snap.KADO_KEY_PLACEHOLDER)
    assert not snap.KADO_KEY_PLACEHOLDER.startswith("kado_")


def test_hashi_settings_equal_hashi_data(made):
    _, _, dest, _, _ = made
    data = json.loads((dest / PLUGINS_DIR / "miyo-tomo-hashi" / "data.json").read_text())
    assert data == snap.HASHI_DATA
    assert "ideBridgeAuthToken" not in data
    assert data["ideBridgeEnabled"] is False and data["chosenInstanceName"] is None


def test_hashi_settings_name_the_inbox_folder(made):
    """Hashi lists sets only in `tomoInboxFolder`; without it the execute picker of a --hold world is empty."""
    _, _, dest, _, _ = made
    data = json.loads((dest / PLUGINS_DIR / "miyo-tomo-hashi" / "data.json").read_text())
    assert data["tomoInboxFolder"] == snap.INBOX


def test_no_fake_secret_of_the_source_is_anywhere_in_the_golden_folder(made):
    _, _, dest, _, _ = made
    for path in dest.rglob("*"):
        if path.is_file():
            text = path.read_bytes()
            for marker in FAKE_SECRET_MARKERS:
                assert marker.encode() not in text, f"{marker} in {path.relative_to(dest)}"


def test_hashi_data_is_the_docs_shots_constant():
    """Single source: HASHI_DATA in docs-shots `hashi.mjs` is the one definition; the Python copy must equal it."""
    line = next(raw for raw in HASHI_MJS.read_text().splitlines() if raw.startswith("export const HASHI_DATA = "))
    literal = line.split("=", 1)[1].strip().rstrip(";")
    as_json = re.sub(r"(\w+):", r'"\1":', literal)
    assert json.loads(as_json) == snap.HASHI_DATA


# --- workspace and dailies (F1-AC5) ------------------------------------------------------

def test_workspace_is_reset(made):
    _, _, dest, _, _ = made
    assert not list((dest / ".obsidian").glob("workspace*.json"))
    for path in (dest / ".obsidian").rglob("*"):
        if path.is_file():
            assert b"2026-Q1 Review" not in path.read_bytes(), path


def test_the_dailies_still_end_on_2026_09_12(made):
    _, _, dest, source, _ = made
    days = sorted(p.stem for p in (dest / "Calendar" / "Days").glob("*.md"))
    assert days == sorted(p.stem for p in (source / "Calendar" / "Days").glob("*.md"))
    assert days[-1] == "2026-09-12"
    assert not (dest / "Calendar" / "Days" / "2026-09-13.md").exists()


# --- F1-AC6: owner only, outside the repo ----------------------------------------------

def test_folders_are_0700_and_files_0600(made):
    _, _, dest, _, _ = made
    assert stat.S_IMODE(dest.stat().st_mode) == 0o700
    for path in dest.rglob("*"):
        mode = stat.S_IMODE(path.stat().st_mode)
        assert mode == (0o700 if path.is_dir() else 0o600), f"{path.relative_to(dest)}: {oct(mode)}"


def test_the_missing_parent_is_created_0700(made):
    _, _, dest, _, _ = made
    assert stat.S_IMODE(dest.parent.stat().st_mode) == 0o700


def test_refuses_a_destination_inside_the_repo(tmp_path):
    dest = REPO / "tomo-tmp" / f"live-walk-guard-{uuid.uuid4().hex}" / "golden"
    code, out, _ = run_cli("snapshot", "--source", str(FIXTURE), "--dest", str(dest))
    assert code == 2 and out["ok"] is False and "inside the repository" in out["error"]
    assert not dest.parent.exists()


def test_refuses_a_destination_that_reaches_the_repo_through_a_symlink(tmp_path):
    name = f"live-walk-guard-{uuid.uuid4().hex}"
    link = tmp_path / "into-repo"
    link.symlink_to(REPO / "tomo-tmp")
    code, out, _ = run_cli("snapshot", "--source", str(FIXTURE), "--dest", str(link / name))
    assert code == 2 and "inside the repository" in out["error"]
    assert not (REPO / "tomo-tmp" / name).exists()


# --- refusals: another tree, overlaps, unusable sources ----------------------------------

def test_refuses_a_destination_that_already_holds_a_tree(tmp_path):
    source = tmp_path / "vault"
    shutil.copytree(FIXTURE, source)
    dest = tmp_path / "golden"
    (dest / "keep").mkdir(parents=True)
    (dest / "keep" / "note.md").write_text("someone else's\n")
    before = tree_hash(dest)
    code, out, _ = run_cli("snapshot", "--source", str(source), "--dest", str(dest))
    assert code == 2 and "not empty" in out["error"]
    assert tree_hash(dest) == before
    assert not (tmp_path / "golden.json").exists()


def test_refuses_a_destination_that_is_a_file(tmp_path):
    dest = tmp_path / "golden"
    dest.write_text("a file\n")
    code, out, _ = run_cli("snapshot", "--source", str(FIXTURE), "--dest", str(dest))
    assert code == 2 and "not a folder" in out["error"]
    assert dest.read_text() == "a file\n"


def test_refuses_to_overwrite_a_manifest_it_did_not_write(tmp_path):
    source = tmp_path / "vault"
    shutil.copytree(FIXTURE, source)
    (tmp_path / "golden.json").write_text('{"someone": "else"}\n')
    code, out, _ = run_cli("snapshot", "--source", str(source), "--dest", str(tmp_path / "golden"))
    assert code == 2 and "golden.json" in out["error"]
    assert (tmp_path / "golden.json").read_text() == '{"someone": "else"}\n'
    assert not (tmp_path / "golden").exists()


@pytest.mark.parametrize("where", ["inside-source", "around-source"])
def test_refuses_a_destination_overlapping_the_source(tmp_path, where):
    source = tmp_path / "vault"
    shutil.copytree(FIXTURE, source)
    before = tree_hash(source)
    dest = source / "golden" if where == "inside-source" else tmp_path
    code, out, _ = run_cli("snapshot", "--source", str(source), "--dest", str(dest))
    assert code == 2 and "overlap" in out["error"]
    assert tree_hash(source) == before


@pytest.mark.parametrize("plugin", ["miyo-kado", "miyo-tomo-hashi"])
def test_refuses_a_source_without_kado_or_hashi(tmp_path, plugin):
    source = tmp_path / "vault"
    shutil.copytree(FIXTURE, source)
    shutil.rmtree(source / PLUGINS_DIR / plugin)
    dest = tmp_path / "out" / "golden"
    code, out, _ = run_cli("snapshot", "--source", str(source), "--dest", str(dest))
    assert code == 2 and plugin in out["error"]
    assert not dest.exists()


def test_refuses_a_kado_plugin_folder_that_is_a_symlink(tmp_path):
    source = tmp_path / "vault"
    shutil.copytree(FIXTURE, source)
    elsewhere = tmp_path / "elsewhere-kado"
    shutil.move(str(source / PLUGINS_DIR / "miyo-kado"), elsewhere)
    (source / PLUGINS_DIR / "miyo-kado").symlink_to(elsewhere)
    dest = tmp_path / "out" / "golden"
    code, out, _ = run_cli("snapshot", "--source", str(source), "--dest", str(dest))
    assert code == 2 and "miyo-kado" in out["error"]
    assert not dest.exists()


def test_refuses_a_kado_settings_file_that_is_not_json(tmp_path):
    source = tmp_path / "vault"
    shutil.copytree(FIXTURE, source)
    (source / PLUGINS_DIR / "miyo-kado" / "data.json").write_text("{not json")
    dest = tmp_path / "out" / "golden"
    code, out, _ = run_cli("snapshot", "--source", str(source), "--dest", str(dest))
    assert code == 2 and "miyo-kado" in out["error"]
    assert not dest.exists()


def test_refuses_a_source_that_is_not_a_vault(tmp_path):
    code, out, _ = run_cli("snapshot", "--source", str(tmp_path), "--dest", str(tmp_path / "x" / "golden"))
    assert code == 2 and ".obsidian" in out["error"]


def test_a_symlink_in_the_source_is_not_followed(tmp_path):
    outside = tmp_path / "outside.md"
    outside.write_text("outside the vault\n")
    source = tmp_path / "vault"
    shutil.copytree(FIXTURE, source)
    (source / "Notes" / "linked.md").symlink_to(outside)
    (source / "Notes" / "linked-dir").symlink_to(tmp_path)
    dest = tmp_path / "out" / "golden"
    code, out, _ = run_cli("snapshot", "--source", str(source), "--dest", str(dest))
    assert code == 0, out
    assert not (dest / "Notes" / "linked.md").exists() and not (dest / "Notes" / "linked-dir").exists()
    assert "Notes/linked.md" in out["excluded"] and "Notes/linked-dir" in out["excluded"]


def test_a_copy_that_fails_half_way_leaves_no_partial_golden_folder(tmp_path, monkeypatch):
    source = tmp_path / "vault"
    shutil.copytree(FIXTURE, source)
    dest = tmp_path / "out" / "golden"
    real_copy, calls = snap._Writer.copy, []

    def failing_copy(self, src, rel):
        calls.append(rel)
        if len(calls) == 5:
            raise OSError("disk full (simulated)")
        real_copy(self, src, rel)

    monkeypatch.setattr(snap._Writer, "copy", failing_copy)
    with pytest.raises(OSError, match="simulated"):
        snap.snapshot(str(source), str(dest))
    assert len(calls) == 5
    assert not dest.exists()
    assert not (tmp_path / "out" / "golden.json").exists()


# --- F1-AC7: the source is only read ----------------------------------------------------

def test_the_source_tree_is_unchanged(made):
    _, _, _, source, before = made
    assert tree_hash(source) == before


# --- the manifest ------------------------------------------------------------------------

def test_the_manifest_is_written_next_to_the_golden_folder(made):
    _, out, dest, source, _ = made
    manifest_path = dest.parent / "golden.json"
    manifest = json.loads(manifest_path.read_text())
    assert set(manifest) == {"source", "created_at", "files", "bytes", "plugins", "excluded",
                             "key_placeholder", "hashi_neutralised"}
    assert manifest["source"] == os.path.realpath(source)
    assert manifest["key_placeholder"] is True and manifest["hashi_neutralised"] is True
    for key in ("files", "bytes", "plugins", "excluded"):
        assert manifest[key] == out[key], key
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", manifest["created_at"])
    assert stat.S_IMODE(manifest_path.stat().st_mode) == 0o600


def test_a_golden_folder_can_be_made_again_after_it_was_removed(tmp_path):
    source = tmp_path / "vault"
    shutil.copytree(FIXTURE, source)
    dest = tmp_path / "lw" / "golden"
    assert run_cli("snapshot", "--source", str(source), "--dest", str(dest))[0] == 0
    shutil.rmtree(dest)
    code, out, _ = run_cli("snapshot", "--source", str(source), "--dest", str(dest))
    assert code == 0, out



# --- review fixes: residual secrets, rollback, JSON on every error -----------------------

KADO_FAKE_KEY = "kado_00000000-fixture-fake-key-0000-000000000001"
HASHI_FAKE_TOKEN = "fixture-fake-bridge-token-not-a-secret-0000"


def vault_copy(tmp_path: Path) -> Path:
    source = tmp_path / "vault"
    shutil.copytree(FIXTURE, source)
    return source


@pytest.mark.parametrize("rel, secret", [
    ("Notes/Leaked.md", KADO_FAKE_KEY),
    ("Notes/Token note.md", HASHI_FAKE_TOKEN),
    (".obsidian/plugins/templater-obsidian/data.json", KADO_FAKE_KEY),
    (".obsidian/app.json", HASHI_FAKE_TOKEN),
])
def test_a_secret_left_anywhere_in_the_copy_is_refused_and_rolled_back(tmp_path, rel, secret):
    source = vault_copy(tmp_path)
    (source / rel).write_text(f"copied text with {secret} inside\n")
    dest = tmp_path / "out" / "golden"
    code, out, _ = run_cli("snapshot", "--source", str(source), "--dest", str(dest))
    assert code == 2 and rel in out["error"]
    assert secret not in out["error"]
    assert not dest.exists() and not (tmp_path / "out" / "golden.json").exists()
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("rel", [
    ".obsidian/plugins/miyo-kado/backup-data.json",
    ".obsidian/plugins/miyo-tomo-hashi/extra/cache.json",
    ".obsidian/plugins/templater-obsidian/notes.txt",
])
def test_only_known_plugin_files_are_copied(tmp_path, rel):
    source = vault_copy(tmp_path)
    (source / rel).parent.mkdir(parents=True, exist_ok=True)
    (source / rel).write_text("plugin side file\n")
    dest = tmp_path / "out" / "golden"
    code, out, _ = run_cli("snapshot", "--source", str(source), "--dest", str(dest))
    assert code == 0, out
    assert not (dest / rel).exists()
    assert any(rel == item or rel.startswith(item + "/") for item in out["excluded"]), out["excluded"]
    assert (dest / ".obsidian/plugins/templater-obsidian/data.json").is_file()
    assert (dest / ".obsidian/plugins/obsidian-linter/manifest.json").is_file()


def test_an_unreadable_source_file_gives_one_json_refusal_and_no_golden_folder(tmp_path):
    source = vault_copy(tmp_path)
    locked = source / "Notes" / "Fixture note.md"
    locked.chmod(0)
    dest = tmp_path / "out" / "golden"
    try:
        code, out, stderr = run_cli("snapshot", "--source", str(source), "--dest", str(dest))
    finally:
        locked.chmod(0o644)
    assert code == 2 and out["ok"] is False and "Fixture note.md" in out["error"]
    assert not dest.exists() and not (tmp_path / "out").exists()


def test_a_failed_manifest_write_rolls_back_and_leaves_no_temp_file(tmp_path, monkeypatch):
    source = vault_copy(tmp_path)
    dest = tmp_path / "out" / "golden"

    def failing_replace(src, dst):
        raise OSError("rename failed (simulated)")

    monkeypatch.setattr(snap.os, "replace", failing_replace)
    with pytest.raises(OSError, match="simulated"):
        snap.snapshot(str(source), str(dest))
    assert not (tmp_path / "out").exists()


def test_a_parent_that_already_existed_is_kept_on_rollback(tmp_path):
    source = vault_copy(tmp_path)
    (source / "Notes" / "Leaked.md").write_text(KADO_FAKE_KEY + "\n")
    (tmp_path / "out").mkdir()
    code, _, _ = run_cli("snapshot", "--source", str(source), "--dest", str(tmp_path / "out" / "golden"))
    assert code == 2
    assert (tmp_path / "out").is_dir() and not any((tmp_path / "out").iterdir())


@pytest.mark.parametrize("log_dir", ["Meta/kado-logs/", "./Meta/kado-logs", "Meta//kado-logs", "/Meta/./kado-logs"])
def test_kados_configured_audit_log_folder_and_the_default_are_left_out(tmp_path, log_dir):
    source = vault_copy(tmp_path)
    data = source / PLUGINS_DIR / "miyo-kado" / "data.json"
    settings = json.loads(data.read_text())
    settings["audit"]["logDirectory"] = log_dir
    data.write_text(json.dumps(settings))
    (source / "Meta" / "kado-logs").mkdir(parents=True)
    (source / "Meta" / "kado-logs" / "kado-audit.log").write_text("{}\n")
    (source / "Meta" / "Kept.md").write_text("Kept. Placeholder.\n")
    dest = tmp_path / "out" / "golden"
    code, out, _ = run_cli("snapshot", "--source", str(source), "--dest", str(dest))
    assert code == 0, out
    assert not (dest / "Meta" / "kado-logs").exists() and "Meta/kado-logs" in out["excluded"]
    assert not (dest / "logs").exists() and (dest / "Meta" / "Kept.md").is_file()


@pytest.mark.parametrize("log_dir", ["../outside", "/abs", "", 7])
def test_an_unsafe_audit_log_folder_is_ignored(tmp_path, log_dir):
    source = vault_copy(tmp_path)
    data = source / PLUGINS_DIR / "miyo-kado" / "data.json"
    settings = json.loads(data.read_text())
    settings["audit"]["logDirectory"] = log_dir
    data.write_text(json.dumps(settings))
    code, out, _ = run_cli("snapshot", "--source", str(source), "--dest", str(tmp_path / "out" / "golden"))
    assert code == 0, out
    assert "logs" in out["excluded"]


def test_a_vault_root_git_folder_is_left_out(tmp_path):
    source = vault_copy(tmp_path)
    (source / ".git").mkdir()
    (source / ".git" / "HEAD").write_text("ref: refs/heads/main\n")
    dest = tmp_path / "out" / "golden"
    code, out, _ = run_cli("snapshot", "--source", str(source), "--dest", str(dest))
    assert code == 0, out
    assert not (dest / ".git").exists() and ".git" in out["excluded"]


def test_kado_settings_without_api_keys_stay_without_them(tmp_path):
    source = vault_copy(tmp_path)
    data = source / PLUGINS_DIR / "miyo-kado" / "data.json"
    settings = json.loads(data.read_text())
    del settings["apiKeys"]
    data.write_text(json.dumps(settings))
    dest = tmp_path / "out" / "golden"
    code, out, _ = run_cli("snapshot", "--source", str(source), "--dest", str(dest))
    assert code == 0, out
    assert json.loads((dest / PLUGINS_DIR / "miyo-kado" / "data.json").read_text()) == settings


def test_refuses_hashi_settings_that_are_not_json(tmp_path):
    source = vault_copy(tmp_path)
    (source / PLUGINS_DIR / "miyo-tomo-hashi" / "data.json").write_text("{not json")
    dest = tmp_path / "out" / "golden"
    code, out, _ = run_cli("snapshot", "--source", str(source), "--dest", str(dest))
    assert code == 2 and "miyo-tomo-hashi" in out["error"]
    assert not dest.exists()


def test_a_failed_removal_does_not_stop_the_rollback(tmp_path, monkeypatch, capsys):
    """After a residual-secret refusal, one file that cannot be removed must not leave the rest (and the secret) behind."""
    source = vault_copy(tmp_path)
    (source / "Notes" / "Leaked.md").write_text(KADO_FAKE_KEY + "\n")
    dest = tmp_path / "out" / "golden"
    real_unlink, refused = os.unlink, []

    def unlink_failing_once(path, *args, **kwargs):
        if not refused:  # the snapshot unlinks nothing before its rollback: this is the rollback's first removal
            refused.append(os.fspath(path))
            raise PermissionError(1, "removal refused (simulated)", os.fspath(path))
        return real_unlink(path, *args, **kwargs)

    monkeypatch.setattr(snap.os, "unlink", unlink_failing_once)
    with pytest.raises(snap.Refusal, match="Notes/Leaked.md"):
        snap.snapshot(str(source), str(dest))
    monkeypatch.undo()
    left = [p for p in dest.rglob("*") if p.is_file()] if dest.exists() else []
    assert len(refused) == 1
    assert [p.name for p in left] == [Path(refused[0]).name]
    assert "simulated" in capsys.readouterr().err


def test_a_failed_removal_of_a_root_file_does_not_stop_the_rollback(tmp_path, monkeypatch, capsys):
    source = vault_copy(tmp_path)
    (source / "Root note.md").write_text("Root note. Placeholder.\n")
    (source / "Notes" / "Leaked.md").write_text(KADO_FAKE_KEY + "\n")
    dest = tmp_path / "out" / "golden"
    real_unlink = os.unlink

    def unlink_refusing_the_root_note(path, *args, **kwargs):
        if os.fspath(path) == str(dest / "Root note.md"):
            raise PermissionError(1, "removal refused (simulated)", os.fspath(path))
        return real_unlink(path, *args, **kwargs)

    monkeypatch.setattr(snap.os, "unlink", unlink_refusing_the_root_note)
    with pytest.raises(snap.Refusal, match="Notes/Leaked.md"):
        snap.snapshot(str(source), str(dest))
    monkeypatch.undo()
    assert [p.name for p in dest.rglob("*")] == ["Root note.md"]
    assert "simulated" in capsys.readouterr().err
