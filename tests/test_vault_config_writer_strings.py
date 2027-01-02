#!/usr/bin/env python3
# version: 0.1.0
"""tests/test_vault_config_writer_strings.py — every name and value vault-config-writer.py writes reads back as it was given.

A name such as `on` or `null` written bare is true or null to YAML 1.1 (PyYAML), and a few characters are folded or refused
inside double quotes unless they are escaped. Ordinary names and values keep the bytes they always had.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest
import yaml

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "tomo" / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from lib import vault_config_edit as vce  # noqa: E402

_SPEC = importlib.util.spec_from_file_location("vault_config_writer", SCRIPTS_DIR / "vault-config-writer.py")
vcw = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(vcw)

LOWER = ("on", "off", "yes", "no", "true", "false", "null")
TYPED = tuple(form for word in LOWER for form in (word, word.capitalize(), word.upper()))
# Line separators YAML folds, characters PyYAML does not read, half a surrogate pair; then some that were always fine.
ODD = ("\x85", "\u2028", "\u2029", "\x7f", "\x80", "\x9f", "\ufffe", "\uffff", "\ud800", "\udfff",
       "\t", "\n", "\x00", "\"", "\\", "\xa0", "\ufeff", "ü", "\U0001f600", "#", ": ")
TEXT = "a " + " b ".join(ODD) + " c"


def _prefix(text: str = "Topics") -> dict:
    return {"description": text, "known_values": [text], "wildcard": True, "proposable": True, "required_for": ["map_note"]}


def _relation(text: str = "up") -> dict:
    return {"marker": text, "format": text + "{{link}}", "position": "connect_callout", "location_type": "inline",
            "multi": True, "separator": text}


def _field(text: str) -> dict:
    return {"name": text, "type": "text", "syntax": "inline_field", "scale": text, "description": text, "keywords": [text],
            "positive_keywords": [text], "negative_keywords": [text]}


def _trackers(text: str) -> dict:
    return {"daily_note_trackers": {"section": text, "today_fields": [_field(text)], "yesterday_fields": [_field(text)]},
            "end_of_day_fields": {"section": text, "fields": [_field(text)]}}


def _write(tmp_path: Path, monkeypatch, command: str, data: dict):
    """Run the subcommand as /explore-vault does; the exit code and the config as it stands then."""
    (tmp_path / "in.json").write_text(json.dumps(data), encoding="utf-8")
    config = tmp_path / "vault-config.yaml"
    config.write_text("profile: miyo\n", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["vault-config-writer.py", command, "--input", str(tmp_path / "in.json"),
                                      "--config", str(config)])
    try:
        code = vcw.main()
    except SystemExit as stop:
        code = stop.code
    return code, yaml.safe_load(config.read_text(encoding="utf-8"))


# ── names ────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("name", TYPED)
def test_a_tag_prefix_keeps_its_name(tmp_path, monkeypatch, name):
    data = {"prefixes": {name: _prefix(), "topic": _prefix()}}
    assert _write(tmp_path, monkeypatch, "tags", data) == (0, {"profile": "miyo", "tags": data})


@pytest.mark.parametrize("name", TYPED)
def test_a_callout_keeps_its_name(tmp_path, monkeypatch, name):
    data = {"enabled": True, "editable": {name: "x"}, "protected": {name: "x"}, "ignore": {name: "x"}}
    assert _write(tmp_path, monkeypatch, "callouts", data) == (0, {"profile": "miyo", "callouts": data})


@pytest.mark.parametrize("name", LOWER)
def test_a_relationship_keeps_its_name(tmp_path, monkeypatch, name):
    data = {name: _relation()}
    assert _write(tmp_path, monkeypatch, "relationships", data) == (0, {"profile": "miyo", "relationships": data})


@pytest.mark.parametrize("name", ["1", "1_000", "0x1f", "1e3", "2026-01-01"])
def test_a_number_or_a_date_is_no_prefix_name_and_would_be_quoted(tmp_path, monkeypatch, name):
    """The schema wants a letter first, so nothing is written. The rendering does not rely on that."""
    data = {"prefixes": {name: _prefix()}}
    assert _write(tmp_path, monkeypatch, "tags", data) == (1, {"profile": "miyo"})
    assert yaml.safe_load(vcw.render_tags_section(data)) == {"tags": data}


# ── values ───────────────────────────────────────────────────────────────


@pytest.mark.parametrize("command, data", [
    ("tags", {"prefixes": {"topic": _prefix(TEXT)}}),
    ("relationships", {"up": _relation(TEXT)}),
    ("callouts", {"enabled": True, "editable": {"note": TEXT}}),
    ("trackers", _trackers(TEXT)),
])
def test_every_value_of_a_section_keeps_its_text(tmp_path, monkeypatch, command, data):
    assert _write(tmp_path, monkeypatch, command, data) == (0, {"profile": "miyo", command: data})


def test_a_template_glob_keeps_its_text(tmp_path, monkeypatch):
    data = {"note_include": [TEXT]}
    assert _write(tmp_path, monkeypatch, "templates-include", data) == (0, {"profile": "miyo", "templates": data})


def test_a_leaf_of_the_review_setup_keeps_its_text_and_is_found_again():
    path = ("review", "weekly", f"{TEXT}.md")
    once = vce.set_path("profile: miyo\n", path, [TEXT])
    twice = vce.set_path(once, path, TEXT)
    assert yaml.safe_load(once) == {"profile": "miyo", "review": {"weekly": {f"{TEXT}.md": [TEXT]}}}
    assert yaml.safe_load(twice) == {"profile": "miyo", "review": {"weekly": {f"{TEXT}.md": TEXT}}}
    assert twice.count(".md") == 1


def test_every_character_reads_back():
    """All of the basic plane, each between two letters, so a folded line break shows."""
    text = "".join(f"a{chr(code)}b" for code in range(0x10000))
    assert yaml.safe_load(vcw._qstr(text)) == text


# ── nothing else changes ─────────────────────────────────────────────────


def test_ordinary_names_and_values_keep_their_bytes():
    assert vcw.render_tags_section({"prefixes": {"topic": _prefix("Thema: \"Küche\" \U0001f600"), "a-b_2": _prefix(), "y": _prefix()}}) == (
        'tags:\n  prefixes:\n'
        '    topic:\n      description: "Thema: \\"Küche\\" \U0001f600"\n      known_values:\n'
        '        - "Thema: \\"Küche\\" \U0001f600"\n      wildcard: true\n      proposable: true\n'
        '      required_for:\n        - map_note\n\n'
        '    a-b_2:\n      description: "Topics"\n      known_values:\n        - "Topics"\n      wildcard: true\n'
        '      proposable: true\n      required_for:\n        - map_note\n\n'
        '    y:\n      description: "Topics"\n      known_values:\n        - "Topics"\n      wildcard: true\n'
        '      proposable: true\n      required_for:\n        - map_note\n')
    assert vcw.render_callouts_section({"enabled": False, "ignore": {"no-te": "x"}}) == (
        'callouts:\n  enabled: false\n\n  ignore:\n    no-te: "x"\n')
    assert vcw.render_relationships_section({"up": _relation()}).startswith('relationships:\n  up:\n    marker: "up"\n')
