# test_340_inbox_setting.py — no script may work on a guessed inbox folder.
# version: 0.1.0
"""#340: with an unusable vault-config.yaml, triage took "/" as the inbox, the whole vault.

Every way the setting can be unusable must stop each script before it reaches
Kado, name the file and say what to do.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "tomo" / "scripts"
CONFIG = "config/vault-config.yaml"
sys.path.insert(0, str(SCRIPTS))

from lib.inbox_setting import InboxSettingError, checked_inbox, read_inbox_path  # noqa: E402


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_") + "_340", SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


triage = _load("inbox-triage")

# case -> (file text or None for "no file", a word of the remedy)
UNUSABLE = {
    "file missing": (None, "restore-tomo.sh"),
    "invalid yaml": ("profile: miyo\nconcepts:\n  inbox: \"100 Inbox/\n", "YAML"),
    "empty file": ("", "concepts.inbox"),
    "not a mapping": ("- a\n- b\n", "concepts.inbox"),
    "no concepts": ("profile: miyo\n", "concepts.inbox"),
    "concepts is a list": ("concepts: [inbox]\n", "concepts.inbox"),
    "field missing": ("concepts:\n  atomic_note: \"Notes/\"\n", "concepts.inbox"),
    "field null": ("concepts:\n  inbox:\n", "concepts.inbox"),
    "field empty": ("concepts:\n  inbox: \"\"\n", "concepts.inbox"),
    "field blank": ("concepts:\n  inbox: \"  \"\n", "concepts.inbox"),
    "vault root": ("concepts:\n  inbox: \"/\"\n", "concepts.inbox"),
    "dot": ("concepts:\n  inbox: \"./\"\n", "concepts.inbox"),
    "parent": ("concepts:\n  inbox: \"../\"\n", "concepts.inbox"),
    "a mapping": ("concepts:\n  inbox:\n    path: \"100 Inbox/\"\n", "concepts.inbox"),
}


@pytest.fixture(params=sorted(UNUSABLE))
def unusable(request, tmp_path, monkeypatch):
    """The instance folder with one unusable setting as cwd; returns the remedy word."""
    text, remedy = UNUSABLE[request.param]
    (tmp_path / "config").mkdir()
    if text is not None:
        (tmp_path / CONFIG).write_text(text, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    return remedy


def _usable(tmp_path, monkeypatch, value="100 Inbox/"):
    (tmp_path / "config").mkdir()
    (tmp_path / CONFIG).write_text(json.dumps({"concepts": {"inbox": value}}), encoding="utf-8")
    monkeypatch.chdir(tmp_path)


def _no_kado(*_args, **_kwargs):
    raise AssertionError("Kado was reached without an inbox folder")


def test_reader_refuses_and_names_file_and_remedy(unusable):
    with pytest.raises(InboxSettingError) as caught:
        read_inbox_path(CONFIG)
    assert CONFIG in str(caught.value)
    assert unusable in str(caught.value)


@pytest.mark.parametrize("value", ["100 Inbox/", "100 Inbox", " 100 Inbox/ "])
def test_reader_returns_the_folder_with_one_slash(tmp_path, monkeypatch, value):
    _usable(tmp_path, monkeypatch, value)
    assert read_inbox_path(CONFIG) == "100 Inbox/"


def test_invalid_yaml_names_the_line_and_never_the_text(tmp_path, monkeypatch):
    (tmp_path / "config").mkdir()
    (tmp_path / CONFIG).write_text("profile: miyo\nsecret: [Private/Doctor\nother: 1\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    with pytest.raises(InboxSettingError) as caught:
        read_inbox_path(CONFIG)
    assert "line 3" in str(caught.value)
    assert "Doctor" not in str(caught.value)


def test_triage_stops_before_kado(unusable, capsys):
    with pytest.raises(SystemExit) as ended:
        triage.main([], client_factory=_no_kado)
    assert ended.value.code == 1
    err = capsys.readouterr().err
    assert CONFIG in err and unusable in err
    assert not Path("tomo-tmp/routing-plan.json").exists()


@pytest.mark.parametrize("value", ["/", "//", "./", "../"])
def test_triage_refuses_the_vault_root_as_argument(tmp_path, monkeypatch, capsys, value):
    _usable(tmp_path, monkeypatch)
    with pytest.raises(SystemExit) as ended:
        triage.main(["--inbox-path", value], client_factory=_no_kado)
    assert ended.value.code == 1
    assert "--inbox-path" in capsys.readouterr().err


def test_triage_uses_the_configured_folder_and_the_argument_first(tmp_path, monkeypatch):
    _usable(tmp_path, monkeypatch, "Eingang")
    assert triage.resolve_inbox_path(None) == "Eingang/"
    assert triage.resolve_inbox_path("Other") == "Other/"
    assert checked_inbox("Other/") == "Other/"


def test_pass_2_writes_no_set_for_a_guessed_inbox(unusable, tmp_path):
    Path("parsed.json").write_text(json.dumps({"confirmed_items": []}), encoding="utf-8")
    done = subprocess.run(
        [sys.executable, str(SCRIPTS / "instruction-render.py"), "--suggestions", "parsed.json",
         "--output-dir", "rendered", "--config", CONFIG],
        capture_output=True, text=True, cwd=tmp_path)
    assert done.returncode == 2, done.stderr
    assert CONFIG in done.stderr and unusable in done.stderr
    assert "Traceback" not in done.stderr
    assert not list(tmp_path.glob("rendered/*instructions*"))


def test_pass_2_never_quotes_a_broken_config(tmp_path):
    (tmp_path / "parsed.json").write_text(json.dumps({"confirmed_items": []}), encoding="utf-8")
    (tmp_path / "broken.yaml").write_text("secret: [Private/Doctor\nother: 1\n", encoding="utf-8")
    done = subprocess.run(
        [sys.executable, str(SCRIPTS / "instruction-render.py"), "--suggestions", "parsed.json",
         "--output-dir", "rendered", "--config", "broken.yaml"],
        capture_output=True, text=True, cwd=tmp_path)
    assert done.returncode == 2
    assert "Doctor" not in done.stderr and "other" not in done.stderr


def _read_field(config_text: str | None, tmp_path, *more):
    path = tmp_path / "vault-config.yaml"
    if config_text is not None:
        path.write_text(config_text, encoding="utf-8")
    return subprocess.run(
        [sys.executable, str(SCRIPTS / "read-config-field.py"), "--config", str(path),
         "--field", "concepts.inbox", *more], capture_output=True, text=True)


@pytest.mark.parametrize("case", ["file missing", "invalid yaml", "not a mapping", "field missing",
                                  "field null", "field empty", "field blank", "vault root", "dot", "parent", "a mapping"])
def test_field_reader_fails_without_a_value(tmp_path, case):
    done = _read_field(UNUSABLE[case][0], tmp_path)
    assert done.returncode == 1
    assert done.stdout == ""
    assert "ERROR" in done.stderr and "Traceback" not in done.stderr


def test_field_reader_default_stands_in_for_a_blank_value_only(tmp_path):
    assert _read_field(UNUSABLE["field blank"][0], tmp_path, "--default", "X/").stdout == "X/\n"
    assert _read_field('concepts:\n  inbox: "A/"\n', tmp_path, "--default", "X/").stdout == "A/\n"
    broken = _read_field(UNUSABLE["invalid yaml"][0], tmp_path, "--default", "X/")
    assert broken.returncode == 1 and broken.stdout == ""


def test_a_runtime_text_that_joins_the_inbox_drops_the_trailing_slash():
    joined = [p for p in (ROOT / "tomo" / "dot_claude" / "skills").rglob("SKILL.md")
              if '--vault "<inbox>/' in p.read_text(encoding="utf-8")
              and "--field concepts.inbox\n" in p.read_text(encoding="utf-8")]
    assert len(joined) == 2
    for path in joined:
        text = path.read_text(encoding="utf-8")
        assert text.count("--field concepts.inbox\n") == text.count("without its trailing `/` as `<inbox>`")


def test_no_runtime_text_hands_out_a_default_inbox():
    runtime = [p for p in (ROOT / "tomo" / "dot_claude").rglob("*.md")]
    assert runtime
    guilty = [str(p.relative_to(ROOT)) for p in runtime
              if "--field concepts.inbox --default" in p.read_text(encoding="utf-8")]
    assert guilty == []
