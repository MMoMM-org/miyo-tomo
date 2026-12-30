#!/usr/bin/env python3
# version: 0.1.0
"""test_live_walk_inbox_kinds.py — the Python half of the walk kinds `inbox` and `garden-audit` (spec 052 T5.2a).

What `live_walk.py` does for a walk that runs `/inbox`: an emptied inbox with the walk's own sources, Obsidian's link
setting, a setup folder instead of the owner's configuration, the ticks and edits of a document whose name holds the
time, the edits outside the inbox on the vault copy's own files, the seeded notes read through the run's Kado, and the
check of its instruction sets. Each guard is asked with what it must refuse.

The golden folder comes from the synthetic fixture vault; run roots are `tomo-live-walk-*` folders under the real temp
folder; Kado is the fake of test_live_walk_kado.py. No Docker, Obsidian, claude or owner file is touched.
"""
from __future__ import annotations

import base64
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

import pytest
import yaml

TESTS_DIR = Path(__file__).resolve().parent
REPO = TESTS_DIR.parent
sys.path[:0] = [str(REPO / "scripts" / "lib"), str(TESTS_DIR)]

import live_walk_checks as checks  # noqa: E402
import live_walk_install as inst  # noqa: E402
import live_walk_kado as lwk  # noqa: E402
import live_walk_user as user  # noqa: E402
import live_walk_vault as vault_mod  # noqa: E402
from live_walk_common import Refusal, tmp_base  # noqa: E402
from test_live_walk_kado import KEY, fast, kado  # noqa: E402, F401
from test_live_walk_vault import FREE_PORT, golden, own_golden, run_cli, run_root, tree_hash  # noqa: E402, F401

INBOX = "100 Inbox"
PNG = b"\x89PNG\r\n\x1a\n\0\xff"
SOURCE = f"{INBOX}/Walk source.md"
NOTE = "Notes/Walk/Daily.md"
SEEDS = [{"kind": "inbox", "path": SOURCE, "content": "Text.\n"},
         {"kind": "inbox", "path": f"{INBOX}/walk.png", "content_base64": base64.b64encode(PNG).decode()},
         {"kind": "note", "path": NOTE, "content": "Reading:: 30\n"}]


def prepare(golden, root, *flags, seeds=SEEDS):  # noqa: F811
    return run_cli("prepare-vault", "--golden", str(golden), "--dest", str(root / "vault"), "--port", str(FREE_PORT),
                   "--seeds", json.dumps(seeds), *flags)


def inbox_of(root: Path) -> list[str]:
    return sorted(p.relative_to(root / "vault" / INBOX).as_posix() for p in (root / "vault" / INBOX).rglob("*"))


# ── prepare-vault ────────────────────────────────────────────────────────────


def test_the_copy_holds_only_the_walks_own_sources(own_golden, run_root):  # noqa: F811
    old = own_golden / INBOX / "sub"
    old.mkdir(parents=True, exist_ok=True)
    (old / "Mine.md").write_text("mine\n", encoding="utf-8")
    before = tree_hash(own_golden)
    code, out, *_ = prepare(own_golden, run_root, "--empty-inbox")
    assert code == 0, out
    assert inbox_of(run_root) == ["Walk source.md", "walk.png"]
    assert (run_root / "vault" / INBOX / "walk.png").read_bytes() == PNG
    assert (run_root / "vault" / NOTE).read_text(encoding="utf-8") == "Reading:: 30\n"
    assert out["seeded"] == [SOURCE, f"{INBOX}/walk.png", NOTE]
    assert tree_hash(own_golden) == before, "the golden folder is only read"


def test_emptying_the_inbox_follows_no_link_out_of_the_copy(own_golden, run_root, tmp_path):  # noqa: F811
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "Mine.md").write_text("mine\n", encoding="utf-8")
    (own_golden / INBOX).mkdir(exist_ok=True)
    (own_golden / INBOX / "link").symlink_to(outside)
    assert prepare(own_golden, run_root, "--empty-inbox")[0] == 0
    assert "link" not in inbox_of(run_root) and (outside / "Mine.md").exists()


def test_an_inbox_that_is_itself_a_link_is_refused(own_golden, run_root, tmp_path):  # noqa: F811
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "Mine.md").write_text("mine\n", encoding="utf-8")
    shutil.rmtree(own_golden / INBOX, ignore_errors=True)
    (own_golden / INBOX).symlink_to(outside)
    code, out, *_ = prepare(own_golden, run_root, "--empty-inbox")
    assert (code, (outside / "Mine.md").exists(), (run_root / "vault").exists()) == (2, True, False), out


def test_an_inbox_seed_needs_the_emptied_inbox(golden, run_root):  # noqa: F811
    code, out, *_ = prepare(golden, run_root)
    assert code == 2 and "--empty-inbox" in out["error"] and not (run_root / "vault").exists()


@pytest.mark.parametrize("seed", [
    {"kind": "inbox", "path": "Notes/x.md", "content": "x"}, {"kind": "inbox", "path": f"{INBOX}/../x.md", "content": "x"},
    {"kind": "inbox", "path": f"{INBOX}/.x.md", "content": "x"}, {"kind": "inbox", "path": f"{INBOX}/x.json", "content": "x"},
    {"kind": "inbox", "path": f"{INBOX}/x.md", "content_base64": "eA=="}, {"kind": "inbox", "path": f"{INBOX}/x.png", "content": "x"},
    {"kind": "inbox", "path": f"{INBOX}/x.png", "content_base64": "not base64"}, {"kind": "inbox", "path": f"{INBOX}/x.md"},
], ids=lambda seed: f"{seed['path']}-{sorted(seed)[0]}")
def test_a_bad_inbox_seed_is_refused(golden, run_root, seed):  # noqa: F811
    code, out, *_ = prepare(golden, run_root, "--empty-inbox", seeds=[seed])
    assert code == 2 and not (run_root / "vault").exists(), out


@pytest.mark.parametrize("given, expected", [("ask", False), ("always", True)])
def test_the_link_setting_is_set_and_the_rest_of_obsidians_settings_kept(own_golden, run_root, given, expected):  # noqa: F811
    settings = own_golden / ".obsidian" / "app.json"
    settings.write_text(json.dumps({"alwaysUpdateLinks": not expected, "readableLineLength": False}), encoding="utf-8")
    assert prepare(own_golden, run_root, "--link-updates", given, seeds=[])[0] == 0
    assert json.loads((run_root / "vault" / ".obsidian" / "app.json").read_text(encoding="utf-8")) == {
        "alwaysUpdateLinks": expected, "readableLineLength": False}


@pytest.mark.parametrize("folder", [".obsidian", ".obsidian/plugins/miyo-kado"])
def test_settings_that_lie_outside_the_copy_are_refused_and_not_written(own_golden, run_root, tmp_path, folder):  # noqa: F811
    outside = tmp_path / "outside"
    (own_golden / folder).rename(outside)
    (own_golden / folder).symlink_to(outside)
    before = tree_hash(outside)
    code, out, *_ = prepare(own_golden, run_root, "--link-updates", "ask", seeds=[])
    assert code == 2 and "leads out of the vault copy" in out["error"], out
    assert tree_hash(outside) == before and not (run_root / "vault").exists() and not (run_root / "key").exists()


def test_without_the_flag_obsidians_settings_stay(own_golden, run_root):  # noqa: F811
    settings = own_golden / ".obsidian" / "app.json"
    settings.unlink(missing_ok=True)
    assert prepare(own_golden, run_root, seeds=[])[0] == 0
    assert not (run_root / "vault" / ".obsidian" / "app.json").exists()


# ── install ──────────────────────────────────────────────────────────────────


@pytest.fixture
def setup(tmp_path) -> Path:
    folder = tmp_path / "setup"
    folder.mkdir()
    (folder / "vault-config.yaml").write_text(yaml.safe_dump({
        "profile": "miyo", "concepts": {"inbox": "100 Inbox/"}, "trackers": {"enabled": True}}), encoding="utf-8")
    (folder / "review-blocks.json").write_text('{"version": 1, "targets": {}}\n', encoding="utf-8")
    return folder


def instance(tmp_path: Path) -> Path:
    config = tmp_path / "instance" / "config"
    config.mkdir(parents=True)
    (config / "vault-config.yaml").write_text(
        "# Generated\n# version: 0.2.0\nprofile: miyo\nconcepts: {inbox: Old/, asset: Old/}\nlifecycle: {tag_prefix: X}\n", encoding="utf-8")
    return config.parent


def test_a_setup_replaces_whole_keys_and_lands_where_the_scripts_read_it(setup, tmp_path):
    root = instance(tmp_path)
    inst.apply_setup(inst.read_setup(str(setup)), root)
    text = (root / "config" / "vault-config.yaml").read_text(encoding="utf-8")
    assert text.startswith("# Generated\n# version: 0.2.0\n")
    assert yaml.safe_load(text) == {"profile": "miyo", "concepts": {"inbox": "100 Inbox/"}, "lifecycle": {"tag_prefix": "X"},
                                    "trackers": {"enabled": True}}
    assert (root / "state" / "review-blocks.json").read_text(encoding="utf-8") == '{"version": 1, "targets": {}}\n'


@pytest.mark.parametrize("break_it", [
    lambda f: (f / "vault-config.yaml").unlink(), lambda f: (f / "vault-config.yaml").write_text("- a\n"),
    lambda f: (f / "vault-config.yaml").write_text("profile: ../x\n"), lambda f: (f / ".mcp.json").write_text("{}"),
    lambda f: (f / "settings.json").write_text("{}"), lambda f: (f / "sub").mkdir(), shutil.rmtree,
], ids=["no config", "a list", "an unknown profile", "an mcp file", "a settings file", "a folder", "no setup"])
def test_a_setup_with_anything_else_in_it_is_refused(setup, break_it):
    break_it(setup)
    with pytest.raises(Refusal):
        inst.read_setup(str(setup))


def test_a_linked_config_is_refused(setup, tmp_path):
    """It could be the owner's own file."""
    (setup / "vault-config.yaml").rename(tmp_path / "mine.yaml")
    (setup / "vault-config.yaml").symlink_to(tmp_path / "mine.yaml")
    with pytest.raises(Refusal, match="vault-config.yaml"):
        inst.read_setup(str(setup))


def test_install_takes_a_setup_or_the_owners_file_never_both_or_none(run_root, setup):  # noqa: F811
    base = ["install", "--root", str(run_root), "--name", "x", "--vault", "x", "--port", "41234", "--key-file", "x", "--login", "token"]
    for more in ([], ["--setup", str(setup), "--review-block-from", str(setup / "vault-config.yaml")]):
        code, out, *_ = run_cli(*base, *more)
        assert code == 2 and "--setup" in out["error"], out


# ── ticks and lines of a document found by the pattern of its name ───────────

DOC = f"{INBOX}/2026-12-30_1015_suggestions.md"
TEXT = ("- [ ] Approved — check this box\n\n### S01 — A\n**Source:** [[One]]\n- [ ] Approve\n\n### S02 — B\n**Source:** [[Two]]\n"
        "**Placement:** under `## X`\n- [ ] Approve\n- [x] Approve later\n\n### S03 — C\n**Source:** [[Three]]\n\n### S04 — D\n**Source:** [[Five]]\n- [ ] Approve\n")
NAME = r"\d{4}-\d{2}-\d{2}_\d{4}_suggestions\.md"


def boxes(text: str) -> list[str]:
    return [line for line in text.split("\n") if line.startswith("- [x]")]


def test_a_box_is_ticked_below_its_text_and_nowhere_else():
    out = user.tick_box(TEXT, label="Approve", below="**Source:** [[Two]]")
    assert out == TEXT.replace("`## X`\n- [ ] Approve", "`## X`\n- [x] Approve")
    assert boxes(user.tick_box(TEXT, label="Approved", below=None))[0] == "- [x] Approved — check this box"
    assert user.tick_box(out, label="Approve", below="**Source:** [[Two]]") == out, "a ticked box stays ticked"
    assert user.tick_box("  - [ ] Accept\r\n", label="Accept", below=None) == "  - [x] Accept\r\n"


@pytest.mark.parametrize("label, below", [("Approve", "**Source:** [[Three]]"), ("Approve", "[[Four]]"), ("Keep", None), ("Approv", None)])
def test_a_box_that_is_not_there_is_an_error(label, below):
    """The next heading ends the search: the box of another note is never ticked instead."""
    with pytest.raises(user.EditError):
        user.tick_box(TEXT, label=label, below=below)


def test_lines_are_replaced_whole_and_counted():
    assert user.replace_lines("a 1\n a 1\nb\r\na 2", r"a \d", "c", 2) == "c\n a 1\nb\r\nc"
    for count in (1, 3):
        with pytest.raises(user.EditError, match=f"2 lines match, not {count}"):
            user.replace_lines("a 1\n a 1\nb\r\na 2", r"a \d", "c", count)


def test_without_a_count_any_number_of_lines_is_right():
    assert user.replace_lines("a 1\nb\na 2", r"a \d", "", None) == "\nb\n"
    assert user.replace_lines("b", r"a \d", "", None) == "b"


def listing(kado, *paths):  # noqa: F811
    """The fake answers listDir too, as Kado does: one page of files and folders."""
    answer = kado.call
    items = [{"path": p, "type": "file", "size": 1, "created": 1, "modified": 1} for p in paths]
    kado.call = lambda tool, args: kado.ok({"items": items}) if tool == "kado-search" else answer(tool, args)


def test_the_document_is_found_by_its_name_and_written_through_kado(kado):  # noqa: F811
    kado.put(DOC, TEXT)
    listing(kado, DOC, f"{INBOX}/x{DOC[len(INBOX) + 1:]}", f"{INBOX}/other.md", f"{INBOX}/sub/2026-12-30_1015_suggestions.md")
    out = lwk.vault_action(kado.port, KEY, {"tick_box": {"file": NAME, "label": "Approve", "below": "[[One]]"}})
    assert (out["ok"], out["path"]) == (True, DOC) and len(boxes(kado.notes[DOC]["content"])) == 2
    out = lwk.vault_action(kado.port, KEY, {"replace_lines": {"file": NAME, "find": r"\*\*Placement:\*\* .*", "with": "P", "count": 1}})
    assert out["ok"] and "\nP\n" in kado.notes[DOC]["content"]


def test_of_two_documents_the_newer_one_is_meant(kado):  # noqa: F811
    """A walk that runs `/inbox` a second time ticks the second document; the names sort by time."""
    earlier, later = DOC.replace("1015", "0900"), DOC.replace("1015", "1016")
    for path in (DOC, later, earlier):
        kado.put(path, TEXT)
    listing(kado, DOC, later, earlier)
    assert lwk.vault_action(kado.port, KEY, {"tick_box": {"file": NAME, "label": "Approved"}})["path"] == later
    assert kado.notes[DOC]["content"] == TEXT


def test_no_document_of_that_name_is_an_error_and_nothing_is_written(kado):  # noqa: F811
    listing(kado)
    out = lwk.vault_action(kado.port, KEY, {"tick_box": {"file": NAME, "label": "Approved"}})
    assert out["ok"] is False and out["error"] == {"kind": "EditError", "message": "no inbox file has a name of that pattern"}
    assert kado.tool_calls("kado-write") == []


def test_an_edit_that_finds_nothing_writes_nothing(kado):  # noqa: F811
    kado.put(DOC, TEXT)
    listing(kado, DOC)
    out = lwk.vault_action(kado.port, KEY, {"tick_box": {"file": NAME, "label": "Accept"}})
    assert out["ok"] is False and out["error"]["kind"] == "EditError" and kado.tool_calls("kado-write") == []


@pytest.mark.parametrize("action", [
    {"tick_box": {"file": "(", "label": "x"}}, {"tick_box": {"file": NAME, "label": ""}}, {"tick_box": {"file": NAME}},
    {"tick_box": {"file": NAME, "label": "x", "below": ""}}, {"replace_lines": {"file": NAME, "find": "(", "with": "", "count": 1}},
    {"replace_lines": {"file": NAME, "find": "x", "with": "", "count": 0}}, {"replace_lines": {"file": NAME, "find": "x", "with": "", "count": True}},
    {"edit_seed": {"path": NOTE, "find": "a", "with": "b"}}])
def test_a_malformed_action_is_refused_before_any_call(kado, action):  # noqa: F811
    with pytest.raises(Refusal):
        lwk.vault_action(kado.port, KEY, action)
    assert kado.calls == []


# ── edits outside the inbox ──────────────────────────────────────────────────


@pytest.fixture
def vault(run_root) -> Path:  # noqa: F811
    root = run_root / "vault"
    (root / INBOX).mkdir(parents=True)
    (root / NOTE).parent.mkdir(parents=True)
    (root / NOTE).write_bytes("Reading:: 30\r\nMore\n".encode())
    return root


def edit(vault: Path, action: dict):
    return run_cli("user-edit", "--vault", str(vault), "--action", json.dumps(action))[:2]


def write_set(vault: Path, stamp: str, *moves: tuple[str, str]) -> None:
    actions = [{"id": f"I{n:02}", "action": "move_note", "source_inbox_item": source, "destination": to} for n, (source, to) in enumerate(moves, 1)]
    (vault / INBOX / f"{stamp}_instructions.json").write_text(json.dumps({"actions": actions}), encoding="utf-8")


def test_a_seeded_note_is_edited_in_place(vault):
    code, out = edit(vault, {"edit_seed": {"path": NOTE, "find": "Reading:: 30", "with": "Reading:: 35"}})
    assert (code, out) == (0, {"ok": True, "path": NOTE})
    assert (vault / NOTE).read_bytes() == b"Reading:: 35\r\nMore\n"
    code, out = edit(vault, {"edit_seed": {"path": NOTE, "find": "Reading:: 30", "with": "x"}})
    assert code == 0 and out["ok"] is False and (vault / NOTE).read_bytes() == b"Reading:: 35\r\nMore\n"


def test_the_destination_of_a_source_is_taken_from_the_newest_set(vault):
    write_set(vault, "2026-12-30_1015", (SOURCE, "Notes/Old.md"))
    write_set(vault, "2026-12-30_1016", (f"{INBOX}/Other.md", "Notes/Other.md"), (SOURCE, "Notes/New folder/A title.md"))
    code, out = edit(vault, {"occupy_destination": {"source": SOURCE}})
    assert (code, out) == (0, {"ok": True, "path": "Notes/New folder/A title.md"})
    assert (vault / out["path"]).read_text(encoding="utf-8") == user.OCCUPIED
    assert edit(vault, {"occupy_destination": {"source": SOURCE}}) == (0, {"ok": False, "error": "the destination is taken already"})


def test_no_set_or_no_move_of_the_source_is_an_error(vault):
    assert edit(vault, {"occupy_destination": {"source": SOURCE}})[1]["ok"] is False
    write_set(vault, "2026-12-30_1015", (f"{INBOX}/Other.md", "Notes/Other.md"))
    assert edit(vault, {"occupy_destination": {"source": SOURCE}})[1]["ok"] is False


@pytest.mark.parametrize("to", ["../x.md", "/tmp/x.md", "Notes/.x.md", "Notes/x.txt", "", None, "Notes\\x.md"])
def test_a_destination_that_leaves_the_vault_is_refused(vault, to):
    write_set(vault, "2026-12-30_1015", (SOURCE, to))
    assert edit(vault, {"occupy_destination": {"source": SOURCE}})[0] == 2


def test_a_link_out_of_the_vault_is_refused(vault, tmp_path):
    (tmp_path / "Mine.md").write_text("mine\n", encoding="utf-8")
    (vault / "Out").symlink_to(tmp_path)
    write_set(vault, "2026-12-30_1015", (SOURCE, "Out/New.md"))
    assert edit(vault, {"edit_seed": {"path": "Out/Mine.md", "find": "mine", "with": "x"}})[0] == 2
    assert edit(vault, {"occupy_destination": {"source": SOURCE}})[0] == 2
    assert sorted(p.name for p in tmp_path.glob("*.md")) == ["Mine.md"] and (tmp_path / "Mine.md").read_text(encoding="utf-8") == "mine\n"


def test_only_a_runs_own_vault_copy_is_edited(vault, tmp_path):
    """Both halves of the rule alone: a run's folder name somewhere else, another name in the temp folder."""
    beside = Path(tempfile.mkdtemp(prefix="other-", dir=tmp_base()))
    try:
        others = [tmp_path / "tomo-live-walk-x" / "vault", beside / "vault"]
        for other in others:
            shutil.copytree(vault, other)
        action = {"edit_seed": {"path": NOTE, "find": "30", "with": "35"}}
        for wrong in (*others, vault.parent, vault / "Notes", vault.parent.parent / "tomo-live-walk-none" / "vault"):
            assert edit(wrong, action)[0] == 2, wrong
        assert all(b"30" in (other / NOTE).read_bytes() for other in others)
    finally:
        shutil.rmtree(beside, ignore_errors=True)


# ── probe ────────────────────────────────────────────────────────────────────


def test_the_probe_names_each_seeded_note_the_key_cannot_read(kado, tmp_path):  # noqa: F811
    kado.put(NOTE, "x")
    key = tmp_path / "key"
    key.write_text(KEY, encoding="utf-8")
    out = lwk.probe(kado.port, KEY, [], [NOTE, SOURCE])
    assert out["ok"] is False and out["unreadable"] == [{"path": SOURCE, "error": {"kind": "KadoNotFoundError"}}]
    assert lwk.probe(kado.port, KEY, [], [NOTE])["ok"] is True
    assert "unreadable" not in lwk.probe(kado.port, KEY, [])


# ── validate-set ─────────────────────────────────────────────────────────────


@pytest.fixture
def delivered(tmp_path):
    doc = (TESTS_DIR / "fixtures" / "048-docs-shots" / "expected" / "instructions_json.json").read_text(encoding="utf-8")
    (tmp_path / "v" / INBOX).mkdir(parents=True)
    names = []
    for stamp in ("2026-12-30_1015", "2026-12-30_1021"):
        for ext, text in (("json", doc), ("md", "x")):
            names.append(f"{INBOX}/{stamp}_instructions.{ext}")
            (tmp_path / "v" / names[-1]).write_text(text, encoding="utf-8")

    def check(changed=names, sets=2, extra=()):
        listed = tmp_path / "changed.txt"
        listed.write_text("".join(f"{name}\n" for name in changed), encoding="utf-8")
        return run_cli("validate-set", "--vault", str(tmp_path / "v"), "--kind", "inbox", "--changed-files", str(listed), "--sets", str(sets), *extra)[:2]
    return check, names, tmp_path / "v"


def test_every_delivered_set_is_checked(delivered):
    check, names, vault_ = delivered
    code, out = check()
    assert code == 0 and out["ok"] is True, out
    assert out["set_json"] == [names[0], names[2]]
    broken = json.loads((vault_ / names[2]).read_text(encoding="utf-8"))
    del next(a for a in broken["actions"] if a["action"] == "delete_source")["expected_body_sha256"]
    (vault_ / names[2]).write_text(json.dumps(broken), encoding="utf-8")
    assert check()[1]["ok"] is False, "the second set is not taken on trust"


def test_another_number_of_sets_or_a_missing_readable_file_fails(delivered):
    check, names, vault_ = delivered
    assert [check(sets=n)[1]["ok"] for n in (1, 3)] == [False, False]
    assert check(changed=[], sets=1)[1]["ok"] is False
    (vault_ / names[1]).unlink()
    assert check()[1]["ok"] is False


def test_a_set_of_note_or_amend_is_no_inbox_set(delivered):
    check, names, _ = delivered
    out = check(changed=[f"{INBOX}/2026-12-30_101500_instructions.json", f"{INBOX}/sub/2026-12-30_1015_instructions.json"], sets=1)[1]
    assert (out["ok"], out["set_json"]) == (False, [])


@pytest.mark.parametrize("kind, extra", [("inbox", ["--period", "2026-W36"]), ("inbox", ["--sets", "0"]), ("amend", ["--sets", "2"]), ("review", ["--sets", "2"])])
def test_sets_belong_to_an_inbox_check(tmp_path, kind, extra):
    (tmp_path / "c").write_text("", encoding="utf-8")
    given = ["--period", "2026-W36"] if kind == "review" else ["--changed-files", str(tmp_path / "c")]
    assert run_cli("validate-set", "--vault", str(tmp_path), "--kind", kind, *given, *extra)[0] == 2


def test_the_modules_name_one_inbox():
    assert {checks.INBOX, vault_mod.INBOX, lwk.INBOX_FOLDER, user.INBOX} == {INBOX} and os.sep == "/"
