#!/usr/bin/env python3
# version: 0.1.1
"""test_ctx_inventory.py — spec 053 T1.1: MOC list and tag prefixes in the library.

Mechanisms falsified:
  - a moved part that changes the builder's bytes, stderr or exit → test_builder_is_unchanged_by_the_move
  - a library function that ends the process                      → the typed-error tests
  - a malformed block hidden as "no tags"                         → test_connect_context_lets_a_malformed_block_through
  - an excluded MOC in the model's list, or lost from the chain   → the excluded-MOC tests
  - a second way to merge known values                            → test_known_values_are_the_same_in_both_files
  - a prefix without a text as name that reaches /connect, or is  → the two tests with "whose_name_is_no_text"
    lost for /inbox too
"""
from __future__ import annotations

import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "tomo" / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from lib import ctx_inventory as ci  # noqa: E402

GOLDEN = json.loads((REPO_ROOT / "tests/fixtures/053-t1-1-ctx-golden.json").read_text(encoding="utf-8"))
INDEX = "Atlas/200 Maps/000 Index.md"
TRIP = "Atlas/200 Maps/Trip (MOC).md"


def _moc(path, title, **extra):
    return {"path": path, "title": title, "topics": [title.lower()], "tags": ["type/others/moc"], **extra}


def _prefix(known, wildcard, proposable):
    return {"description": "d", "known_values": known, "wildcard": wildcard,
            "proposable": proposable, "required_for": []}


def _cache():
    return {
        "map_notes": [
            _moc(TRIP, "Trip (MOC)", up_target="000 Index"),
            _moc(INDEX, "000 Index", up_target=None, tags=["type/others/moc", "#MiYo/Tomo/exclude/moc"]),
        ],
        "tag_taxonomy": {"prefixes": {
            "topic": {"known_values": ["docker", "lyt"]},
            "Raindrop": {"known_values": ["Import"]},
            "unseen": {"known_values": ["x"]},
        }},
    }


def _config():
    return {
        "concepts": {"map_note": {"paths": ["Atlas/200 Maps/"]}},
        "tags": {"prefixes": {"topic": _prefix(["lyt"], True, True),
                              "type": _prefix(["note/normal"], False, True),
                              "Raindrop": _prefix(["Obsidian"], False, False)}},
    }


# ── the builder before and after the move ────────────────────────────────────

@pytest.mark.parametrize("case", sorted(GOLDEN["cases"]))
def test_builder_is_unchanged_by_the_move(case, tmp_path):
    expected = GOLDEN["cases"][case]
    files = {"cache.yaml": GOLDEN["cache"], "vault.yaml": expected["vault_config"],
             "profiles/miyo.yaml": GOLDEN["profile"]}
    (tmp_path / "profiles").mkdir()
    for name, data in files.items():
        (tmp_path / name).write_text(yaml.safe_dump(data), encoding="utf-8")
    output = tmp_path / "ctx.json"
    run = subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / "shared-ctx-builder.py"),
         "--cache", str(tmp_path / "cache.yaml"), "--vault-config", str(tmp_path / "vault.yaml"),
         "--profiles-dir", str(tmp_path / "profiles"), "--run-id", "r053",
         "--output", str(output), "--skip-reconcile"],
        capture_output=True, timeout=60)
    assert run.stderr.decode("utf-8") == expected["stderr"]
    assert (run.returncode, run.stdout) == (expected["exit"], b"")
    if expected["output"] is None:
        assert not output.exists()
    else:
        assert output.read_bytes() == expected["output"].encode("utf-8")


# ── typed errors ─────────────────────────────────────────────────────────────

MISSING = [{}, {"tags": None}, {"tags": {}}]
MALFORMED = [
    {"tags": ["type"]}, {"tags": "type"}, {"tags": {"prefixes": None}}, {"tags": {"prefixes": ["type"]}},
    {"tags": {"prefixes": {"type": ["a"]}}},
    *({"tags": {"prefixes": {"type": {k: v for k, v in _prefix([], False, True).items() if k != gone}}}}
      for gone in ("wildcard", "proposable", "known_values")),
]


@pytest.mark.parametrize("config", MISSING)
def test_a_missing_block_raises_its_own_error(config):
    with pytest.raises(ci.TagPrefixesMissing):
        ci.build_tag_prefixes({}, config)


@pytest.mark.parametrize("config", MALFORMED)
def test_a_malformed_block_raises_another_error(config):
    with pytest.raises(ci.TagPrefixesMalformed):
        ci.build_tag_prefixes({}, config)


def test_one_class_catches_both_errors_and_neither_is_the_other():
    assert issubclass(ci.TagPrefixesMissing, ci.TagPrefixesError)
    assert issubclass(ci.TagPrefixesMalformed, ci.TagPrefixesError)
    assert not issubclass(ci.TagPrefixesMissing, ci.TagPrefixesMalformed)
    assert not issubclass(ci.TagPrefixesMalformed, ci.TagPrefixesMissing)


# ── what /connect gets ───────────────────────────────────────────────────────

@pytest.mark.parametrize("config", [*MISSING, {"tags": {"prefixes": {}}}])
def test_without_prefixes_connect_gets_no_tags_and_the_rest(config):
    got = ci.connect_context(_cache(), config)
    assert got.tags_left_out == ci.NO_PREFIXES
    assert got.shared_ctx["tag_prefixes"] == []
    assert got.inventory["tag_prefixes"] == []
    assert [m["name"] for m in got.shared_ctx["mocs"]] == ["Trip (MOC)"]
    assert set(got.inventory["mocs"]) == {TRIP, INDEX}


@pytest.mark.parametrize("config", MALFORMED)
def test_connect_context_lets_a_malformed_block_through(config):
    with pytest.raises(ci.TagPrefixesMalformed):
        ci.connect_context(_cache(), config)


def test_with_prefixes_nothing_is_left_out():
    got = ci.connect_context(_cache(), _config())
    assert got.tags_left_out is None
    assert got.shared_ctx["tag_prefixes"] == [
        {"name": "topic", "wildcard": True, "known_values": ["lyt", "docker"]},
        {"name": "type", "wildcard": False, "known_values": ["note/normal"]},
    ]


@pytest.mark.parametrize("name", [True, False, None, 5])
def test_connect_leaves_out_a_prefix_whose_name_is_no_text(name):
    config = _config()
    config["tags"]["prefixes"][name] = _prefix(["x"], True, True)
    assert ci.connect_context(_cache(), config) == ci.connect_context(_cache(), _config())


def test_the_builder_keeps_a_prefix_whose_name_is_no_text():
    config = {"tags": {"prefixes": {True: _prefix(["x"], True, True)}}}
    assert ci.build_tag_prefixes({}, config) == [{"name": True, "wildcard": True, "known_values": ["x"]}]


def test_the_moc_folders_of_the_configuration_decide_who_keeps_the_title():
    cache = {"map_notes": [_moc("Atlas/200 Maps/Projects.md", "Projects"), _moc("Work/Projects.md", "Projects")]}
    names = {m["path"]: m["name"] for m in ci.connect_context(cache, _config()).shared_ctx["mocs"]}
    assert names == {"Atlas/200 Maps/Projects.md": "Projects", "Work/Projects.md": "Work/Projects.md"}


def test_the_reader_script_reads_the_shared_context(tmp_path):
    ctx, names = tmp_path / "shared-ctx.json", tmp_path / "moc-names.txt"
    ctx.write_text(json.dumps(ci.connect_context(_cache(), _config()).shared_ctx), encoding="utf-8")
    names.write_text("trip (moc)\n000 Index\n", encoding="utf-8")

    def read(*mode):
        run = subprocess.run([sys.executable, str(SCRIPTS_DIR / "read-shared-ctx.py"), "--ctx", str(ctx), *mode],
                             capture_output=True, text=True, timeout=60)
        assert run.returncode == 0, run.stderr
        return json.loads(run.stdout)

    assert read("--moc-names") == ["Trip (MOC)"]
    detail = read("--mocs-from", str(names))
    assert [m["path"] for m in detail["mocs"]] == [TRIP]
    assert detail["unresolved"] == ["000 Index"]


# ── the inventory ────────────────────────────────────────────────────────────

def test_the_inventory_holds_every_moc_with_its_parent_and_the_excluded_flag():
    assert ci.connect_context(_cache(), _config()).inventory["mocs"] == {
        TRIP: {"up_target": "000 Index", "excluded": False},
        INDEX: {"up_target": None, "excluded": True},
    }


def test_an_entry_the_list_drops_stays_in_the_inventory():
    cache = {"map_notes": [_moc("Maps/Untitled.md", "", up_target="Trip (MOC)"), _moc("", "No path")]}
    got = ci.connect_context(cache, _config())
    assert got.shared_ctx["mocs"] == []
    assert got.inventory["mocs"] == {"Maps/Untitled.md": {"up_target": "Trip (MOC)", "excluded": False}}


@pytest.mark.parametrize("raw, name", [
    ("000 Index", "000 Index"),
    ("Atlas/200 Maps/000 Index", "000 Index"),
    ("Atlas/200 Maps/000 Index.md", "000 Index"),
    ("[[Atlas/000 Index|a/b]]", "000 Index"),
    ("[[000 Index#Part/one]]", "000 Index"),
    ("['000 Index', 'Trip (MOC)']", "000 Index"),
    ("['[[000 Index|Start]]']", "000 Index"),
    (["", None, "000 Index"], "000 Index"),
    ("  ", None), ("", None), ([], None), (None, None),
])
def test_the_parent_is_a_bare_name(raw, name):
    cache = {"map_notes": [_moc(TRIP, "Trip (MOC)", up_target=raw)]}
    assert ci.connect_context(cache, _config()).inventory["mocs"][TRIP]["up_target"] == name


def test_a_cache_entry_without_a_parent_field_has_no_parent():
    cache = {"map_notes": [_moc(TRIP, "Trip (MOC)")]}
    assert ci.connect_context(cache, _config()).inventory["mocs"][TRIP]["up_target"] is None


def test_the_inventory_holds_every_configured_prefix():
    assert ci.connect_context(_cache(), _config()).inventory["tag_prefixes"] == [
        {"name": "topic", "wildcard": True, "proposable": True, "known_values": ["lyt", "docker"]},
        {"name": "type", "wildcard": False, "proposable": True, "known_values": ["note/normal"]},
        {"name": "Raindrop", "wildcard": False, "proposable": False, "known_values": ["Obsidian", "Import"]},
    ]


def test_known_values_are_the_same_in_both_files():
    got = ci.connect_context(_cache(), _config())
    all_values = {p["name"]: p["known_values"] for p in got.inventory["tag_prefixes"]}
    assert got.shared_ctx["tag_prefixes"]
    for prefix in got.shared_ctx["tag_prefixes"]:
        assert prefix["known_values"] == all_values[prefix["name"]]


def test_the_result_is_plain_json_and_the_inputs_stay_as_they_were():
    cache, config = _cache(), _config()
    before = copy.deepcopy((cache, config))
    got = ci.connect_context(cache, config)
    for part in (got.shared_ctx, got.inventory):
        assert json.loads(json.dumps(part)) == part
    assert (cache, config) == before
