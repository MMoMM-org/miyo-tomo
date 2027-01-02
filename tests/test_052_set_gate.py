#!/usr/bin/env python3
# version: 0.3.0
"""test_052_set_gate.py — a set Hashi would refuse is never delivered (052 T3.6, PRD F7-AC1).

The five scripts that deliver a set run through `main` with their real arguments; only Kado is a fake, and a builder
is changed so that it writes what Hashi refuses. A mutation falsifies:

- the gate gone from one script, or put behind its first write: `test_*_delivers_nothing_hashi_refuses`;
- the gate asked for a set that has landed: `test_*_finishes_a_set_that_landed`;
- Hashi's schema not asked, or asked only where jsonschema is missing: `test_what_only_the_schema_knows_is_refused`,
  `test_the_rules_run_without_jsonschema`, `test_an_instance_finds_the_schema`;
- an unusable schema skipped silently or with a crash: `test_an_unusable_schema_is_said_once_*`;
- a value in a message: `test_a_finding_never_shows_a_value`;
- a check stricter than Hashi: `test_every_recorded_set_is_accepted`.

All data is synthetic; every file goes to tmp_path.
"""
from __future__ import annotations

import copy
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import jsonschema
import pytest

TESTS_DIR = Path(__file__).resolve().parent
REPO = TESTS_DIR.parent
SCRIPTS = REPO / "tomo" / "scripts"
sys.path[:0] = [str(SCRIPTS), str(TESTS_DIR)]

import test_052_certain_deletions_pass2 as kit  # noqa: E402
import connect_vault_kit as connect  # noqa: E402
import test_amend_instructions as amend  # noqa: E402
import test_note_instructions as note  # noqa: E402
from note_fake_vault import NoteFakeVault  # noqa: E402
from review_deliver_helpers import ins  # noqa: E402,F401 — fixture
from test_046_t4_2_doc_sections import inst, script  # noqa: E402,F401 — fixtures
from test_046_t5_5_delivery_choices import SET_MD, STEM, approved, cli, meta, writes  # noqa: E402
from test_052_certain_deletions_pass2 import item, pass2  # noqa: E402,F401 — fixture
from test_052_schemas_and_set_check import GUARDED, SECRET, a_set, guarded, link, move, without  # noqa: E402

from lib import amend_set, note_meta, review_actions, set_check  # noqa: E402
from lib.kado_client import KadoError  # noqa: E402

VENDORED = json.loads((REPO / "tomo" / "schemas" / "hashi-instructions.schema.json").read_text(encoding="utf-8"))
MESSAGE = "this is not a valid instruction set for Hashi; it was not delivered:\n"


# ── What the check knows ─────────────────────────────────────────────────────

ONLY_THE_SCHEMA = {
    "unknown field": (move(1, note_text=SECRET), "I01 (move_note) invalid: ['note_text (unknown field)']"),
    "id of another form": (move(1, id="X1"), "X1 (move_note) invalid: ['id']"),
    "null path": (move(1, source=None), "I01 (move_note) invalid: ['source']"),
    "unknown field inside": (link(1, anchor={"type": "line", "value": "x", "placement": SECRET}),
                             "I01 (link_to_moc) invalid: ['anchor.placement (unknown field)']"),
    "word outside the list": (link(1, placement=SECRET), "I01 (link_to_moc) invalid: ['placement']"),
    "value of another type": (guarded("update_tracker", value=[SECRET]), "I01 (update_tracker) invalid: ['value']"),
    "date": (guarded("update_tracker", date=SECRET), "I01 (update_tracker) invalid: ['date']"),
    # Python's `$` accepts it, JavaScript's does not.
    "date with a line end": (guarded("update_tracker", date="2026-12-29\n"), "I01 (update_tracker) invalid: ['date']"),
}


@pytest.mark.parametrize("action, finding", ONLY_THE_SCHEMA.values(), ids=ONLY_THE_SCHEMA)
def test_what_only_the_schema_knows_is_refused(monkeypatch, action, finding):
    assert set_check.set_failures(a_set("5", action)) == [f"/actions/0 {finding}"]
    monkeypatch.setattr(set_check, "_schema", lambda: None)
    assert set_check.set_failures(a_set("5", action)) == [], "a case the rules alone would find belongs elsewhere"


@pytest.mark.parametrize("field", ["type", "generated", "profile"])
def test_a_missing_field_of_the_set_is_refused(field):
    assert set_check.set_failures(without(a_set("5", move(1)), field)) == [f"/ missing: ['{field}']"]


def test_an_unknown_field_of_the_set_is_refused():
    assert set_check.set_failures({**a_set("5"), "note": SECRET}) == ["/ invalid: ['note (unknown field)']"]


RULES = {
    "deletion without depends_on": (without(guarded("delete_source"), "depends_on"),),
    "skip without its source": ({"id": "I01", "action": "skip"},),
    "expectation": (without(guarded("replace_section"), "expected_section_sha256"),),
    "runs later": (move(1, id="I02"), link(1, depends_on=["I03"]), guarded("delete_source", 3)),
    "one id twice": (move(1), link(1)),
    "new section inside": (link(1, new_section="Ideas", placement="inside"),),
    "no JSON": (guarded("update_tracker", value=float("nan")),),
    "half a character": (move(1, title="\ud800"),),
}


@pytest.mark.parametrize("actions", RULES.values(), ids=RULES)
@pytest.mark.parametrize("schema", [True, False])
def test_the_rules_run_without_jsonschema(monkeypatch, actions, schema):
    if not schema:
        monkeypatch.setattr(set_check, "_schema", lambda: None)
    assert len(set_check.set_failures(a_set("5", *actions))) == 1


@pytest.fixture
def fresh_schema():
    """The schema is read once per run; a test that changes the file is a run of its own."""
    caches = (set_check._schema, set_check._validator)
    for cache in caches:
        cache.cache_clear()
    yield
    for cache in caches:
        cache.cache_clear()


UNUSABLE = {
    "missing": None, "truncated": '{"$defs": {', "not utf-8": b"\xff\xfe", "empty": "{}", "a list": "[1]",
    "no definitions": '{"$schema": "x", "properties": {}}', "no properties": json.dumps({"$defs": VENDORED["$defs"]}),
    "a kind is missing": json.dumps({**VENDORED, "$defs": {k: v for k, v in VENDORED["$defs"].items() if k != "skip"}}),
    "no schema inside": json.dumps({**VENDORED, "properties": {"type": 5}}),
}


@pytest.mark.parametrize("text", UNUSABLE.values(), ids=UNUSABLE)
def test_an_unusable_schema_is_said_once_and_the_rules_go_on(fresh_schema, monkeypatch, tmp_path, capsys, text):
    path = tmp_path / set_check.SCHEMA_PATH.name
    if text is not None:
        path.write_bytes(text if isinstance(text, bytes) else text.encode("utf-8"))
    monkeypatch.setattr(set_check, "SCHEMA_PATH", path)
    set_check.require_deliverable(a_set("5", move(1, note_text=SECRET)), "a-script")
    with pytest.raises(set_check.SetRefused):
        set_check.require_deliverable(a_set("5", without(move(1), "title")), "a-script")
    out, err = capsys.readouterr()
    assert out == "" and SECRET not in err and str(tmp_path) not in err
    assert err.split("\n")[0] == ("set-check: Hashi's schema was not checked (hashi-instructions.schema.json is missing or "
                                  "damaged); unknown fields and wrong formats go unnoticed. Run update-tomo.")
    assert err.count("set-check:") == 1


def test_a_missing_jsonschema_is_said_too(fresh_schema, monkeypatch, capsys):
    monkeypatch.setattr(set_check, "jsonschema", None)
    set_check.require_deliverable(a_set("5", move(1, note_text=SECRET)), "a-script")
    err = capsys.readouterr().err
    assert err.startswith("set-check: Hashi's schema was not checked (jsonschema is not installed);") and err.count("\n") == 1


def test_a_usable_schema_is_not_mentioned(fresh_schema, capsys):
    set_check.require_deliverable(a_set("5", move(1)), "a-script")
    assert capsys.readouterr() == ("", "")


def test_the_dry_run_says_what_it_did_not_check(tmp_path):
    for name in ("scripts", "schemas"):
        shutil.copytree(REPO / "tomo" / name, tmp_path / name, ignore=shutil.ignore_patterns("__pycache__"))
    (tmp_path / "set.json").write_text(json.dumps(a_set("5", move(1))), encoding="utf-8")

    def dry():
        done = subprocess.run([sys.executable, "scripts/instructions-dryrun.py", "set.json"], cwd=tmp_path,
                              capture_output=True, text=True)
        assert done.returncode == 0
        return done.stdout.rstrip("\n").split("\n")[-1], done.stderr
    assert dry() == ("instructions-dryrun: all 1 actions OK", "")
    (tmp_path / "schemas" / "hashi-instructions.schema.json").unlink()
    last, err = dry()
    assert last == "instructions-dryrun: all 1 actions OK by Tomo's own rules; Hashi's schema was not checked"
    assert err.startswith("set-check: ") and err.count("\n") == 1


def test_the_rules_ask_for_the_fields_the_schema_requires():
    """Without the schema they are all that is asked."""
    assert {kind: sorted(fields) for kind, fields in set_check.REQUIRED_FIELDS_BY_KIND.items()} == {
        kind: sorted(VENDORED["$defs"][kind]["required"]) for kind in set_check.KIND_ORDER}


def test_one_id_twice_is_named_where_it_stands_again():
    assert set_check.set_failures(a_set("5", move(1), move(2), link(1))) == [
        "/actions/2 I01 (link_to_moc) invalid: ['id (stands twice)']"]


def test_a_rule_hashi_adds_elsewhere_still_stops_the_set(monkeypatch):
    """The parts are checked one by one, so that a finding can name its field; the whole schema has the last word."""
    changed = copy.deepcopy(VENDORED)
    changed["then"]["maxProperties"] = 1
    monkeypatch.setattr(set_check, "_schema", lambda: changed)
    set_check._validator.cache_clear()
    try:
        assert set_check.set_failures(a_set("5", move(1))) == ["the set does not match Hashi's schema"]
    finally:
        set_check._validator.cache_clear()


def test_a_finding_never_shows_a_value(capsys):
    """Every field of every guarded kind once with a wrong type that holds text."""
    for kind, (_, fields) in GUARDED.items():
        for name in fields:
            for wrong in ({SECRET: SECRET}, [SECRET], SECRET):
                for failure in set_check.set_failures(a_set("5", guarded(kind, **{name: wrong}))):
                    assert SECRET not in failure or wrong == {SECRET: SECRET} and "unknown field" in failure, failure
    with pytest.raises(set_check.SetRefused) as stopped:
        set_check.require_deliverable(a_set("5", move(1, note_text=SECRET), link(2, placement=SECRET)), "a-script")
    out, err = capsys.readouterr()
    assert out == "" and err.startswith("a-script: " + MESSAGE) and err.count("\n") == 3
    assert SECRET not in err + str(stopped.value)


def test_an_instance_finds_the_schema(tmp_path):
    """install-tomo.sh and update-tomo.sh put `scripts/` and `schemas/` side by side, without `tomo/`."""
    for name in ("scripts", "schemas"):
        shutil.copytree(REPO / "tomo" / name, tmp_path / name, ignore=shutil.ignore_patterns("__pycache__"))
    path = tmp_path / "set.json"
    path.write_text(json.dumps(a_set("5", move(1, note_text=SECRET))), encoding="utf-8")
    done = subprocess.run([sys.executable, "scripts/instructions-dryrun.py", "set.json"], cwd=tmp_path,
                          capture_output=True, text=True)
    assert done.returncode == 1 and "note_text (unknown field)" in done.stderr
    for script_name, target in (("install-tomo.sh", '"$INSTANCE_PATH/schemas/"'), ("update-tomo.sh", '"$INSTANCE_PATH/schemas/$name"')):
        assert target in (REPO / "scripts" / script_name).read_text(encoding="utf-8")
    assert "python3-jsonschema" in (REPO / "docker" / "Dockerfile").read_text(encoding="utf-8")


# ── No set is refused that Hashi accepts ─────────────────────────────────────


def _sets_in(value) -> list[dict]:
    """Every whole instruction set inside a parsed file, also one stored as text."""
    if isinstance(value, str) and '"tomo-instructions"' in value:
        try:
            return _sets_in(json.loads(value))
        except ValueError:
            return []
    if isinstance(value, list) and value and all(isinstance(line, str) for line in value):
        return _sets_in("\n".join(value))         # a file recorded line by line
    if isinstance(value, dict):
        if value.get("type") == "tomo-instructions" and isinstance(value.get("actions"), list):
            return [value]
        return [found for part in value.values() for found in _sets_in(part)]
    return [found for part in value for found in _sets_in(part)] if isinstance(value, list) else []


def recorded_sets() -> dict[str, dict]:
    found = {}
    for path in sorted(p for root in ("tests", "docs", "evals", "scripts") for p in (REPO / root).rglob("*.json")):
        text = path.read_text(encoding="utf-8", errors="replace")
        if "tomo-instructions" in text:
            for number, doc in enumerate(_sets_in(json.loads(text))):
                found[f"{path.relative_to(REPO)}#{number}"] = doc
    return found


def documented_actions() -> dict[str, dict]:
    """The example per kind in docs/instructions-json.md, by line."""
    text = (REPO / "docs" / "instructions-json.md").read_text(encoding="utf-8")
    found = {}
    for block in re.finditer(r"^```json\n(.*?)^```", text, re.S | re.M):
        if block[1].lstrip().startswith("{") and "..." not in block[1]:
            action = json.loads(block[1])
            if action.get("action") in set_check.KIND_ORDER:
                found[f"{action['action']}-{text.count(chr(10), 0, block.start()) + 1}"] = action
    return found


RECORDED, DOCUMENTED = recorded_sets(), documented_actions()


def by_hashis_schema(doc) -> list[str]:
    return [e.message for e in jsonschema.Draft202012Validator(VENDORED).iter_errors(doc)]


def test_the_recorded_sets_and_the_examples_are_found():
    assert len(RECORDED) >= 7, sorted(RECORDED)
    assert {name.rsplit("-", 1)[0] for name in DOCUMENTED} == set(set_check.KIND_ORDER)


@pytest.mark.parametrize("name", sorted(RECORDED))
def test_every_recorded_set_is_accepted(name):
    assert by_hashis_schema(RECORDED[name]) == [] and set_check.set_failures(RECORDED[name]) == []


@pytest.mark.parametrize("version", ["4", "5"])
@pytest.mark.parametrize("name", sorted(DOCUMENTED))
def test_an_example_is_accepted_where_hashi_accepts_it(name, version):
    """Some examples abbreviate a hash or leave the expectation to the text around them."""
    doc = a_set(version, DOCUMENTED[name])
    assert bool(set_check.set_failures(doc)) == bool(by_hashis_schema(doc)), set_check.set_failures(doc)


# ── The five scripts that deliver a set ──────────────────────────────────────


def spoil(monkeypatch, module, name):
    """The builder ``name`` returns the set or the actions with a field Hashi does not know."""
    real = getattr(module, name)

    def build(*args, **kwargs):
        built = real(*args, **kwargs)
        parts = built if isinstance(built, tuple) else (built,)
        actions = parts[0]["actions"] if isinstance(parts[0], dict) and "actions" in parts[0] else parts[0]
        (actions[0] if isinstance(actions, list) else actions)["note_text"] = SECRET
        return built
    monkeypatch.setattr(module, name, build)


def refusing(monkeypatch) -> list:
    """The gate refuses whatever it is asked; the returned list holds who asked."""
    asked = []

    def refuse(_set, script_name):
        asked.append(script_name)
        raise set_check.SetRefused("1 problem(s)")
    monkeypatch.setattr(set_check, "require_deliverable", refuse)
    return asked


def assert_named(err: str, script_name: str, kind: str) -> None:
    assert f"{script_name}: {MESSAGE}" in err
    assert f"({kind}) invalid: ['note_text (unknown field)']\n" in err
    assert SECRET not in err


@pytest.mark.parametrize("upstream, builder, confirmed", [
    ("suggestions", "build_actions", item()),
    ("garden-audit", "build_garden_audit_actions",
     {"id": "G1", "garden_action": "remove_up_link", "path": "Atlas/Walk.md", "stem": "Walk", "link": "Gone"}),
])
def test_pass_2_delivers_nothing_hashi_refuses(pass2, monkeypatch, tmp_path, upstream, builder, confirmed):  # noqa: F811
    """Exit 2 is what the conductor calls fatal: it stops there and does not upload."""
    spoil(monkeypatch, kit.ir, builder)
    monkeypatch.setattr(kit, "Result", lambda _path, rc, capsys: (rc, capsys.readouterr().err))
    rc, err = pass2([confirmed], upstream=upstream)
    assert rc == 2
    assert_named(err, "instruction-render", "remove_up_link" if upstream == "garden-audit" else "move_note")
    written = {p.name for p in (tmp_path / "tomo-tmp").rglob("*")}
    assert not written & {"instructions.json", "instructions.md", "withheld-deletes.md", "withheld-deletes.run_id"}
    conductor = (REPO / "tomo/dot_claude/agents/synthesis-conductor.md").read_text(encoding="utf-8")
    assert "Exit 2 = fatal, stop." in conductor


@pytest.mark.parametrize("earlier", ["another run", "this run"])
def test_a_refused_set_leaves_nothing_of_an_earlier_one(pass2, monkeypatch, tmp_path, earlier):  # noqa: F811
    """The folder is reused from document to document. What this run already told about another document stays."""
    monkeypatch.setattr(kit, "Result", lambda _path, rc, _capsys: rc)
    assert pass2([item()]) == 0
    out, relay = tmp_path / "tomo-tmp" / "rendered", tmp_path / "tomo-tmp" / "withheld-deletes.md"
    assert (out / "instructions.json").exists() and (out / "instructions.md").exists()
    relay.write_text("- told\n", encoding="utf-8")
    run_id = "2026-12-28-090000-ef56" if earlier == "this run" else "2026-01-01-000000-aaaa"
    relay.with_suffix(".run_id").write_text(run_id + "\n", encoding="utf-8")
    spoil(monkeypatch, kit.ir, "build_actions")
    assert pass2([item()]) == 2
    assert not (out / "instructions.json").exists() and not (out / "instructions.md").exists()
    assert relay.exists() == relay.with_suffix(".run_id").exists() == (earlier == "this run")


@pytest.fixture
def in_note(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "config").mkdir()
    note._config(tmp_path, '    path: "Atlas/202 Notes/"')
    fake = NoteFakeVault({note.SOURCE: "raw text\n"})
    monkeypatch.setattr(note.ni, "KadoClient", fake)
    return tmp_path, fake


def test_note_delivers_nothing_hashi_refuses(in_note, monkeypatch, capsys):
    root, fake = in_note
    stem = note._ready(root, capsys, fake)
    before = (note_meta.stage_dir(root, stem) / "meta.json").read_bytes()
    fake.writes.clear()
    with monkeypatch.context() as patched:
        spoil(patched, note.ni, "build_note_actions")
        rc, exists, out, _, err = note._deliver(capsys, stem)
    assert rc == 1 and exists is None
    assert (out["status"], out["step"], out["frozen"], out["steps_done"]) == ("failed", "instructions_json", False, [])
    assert_named(err, "note-instructions", "move_note")
    assert fake.writes == [] and fake.merges == []
    assert (note_meta.stage_dir(root, stem) / "meta.json").read_bytes() == before, "nothing is recorded"
    assert note._deliver(capsys, stem)[0] == 0, "with a Tomo that is repaired the same draft is delivered"


@pytest.mark.parametrize("worked_on", [{}, {"applied": True}, {"dropped": True}], ids=["untouched", "applied", "dropped"])
def test_note_finishes_a_set_that_landed(in_note, monkeypatch, capsys, worked_on):
    root, fake = in_note
    stem = note._ready(root, capsys, fake)
    _, _, js, md = note._paths(root, stem)
    fake.fail[("write_note", md)] = KadoError("503")
    assert note._deliver(capsys, stem)[0] == 1
    fake.fail.clear()
    doc = json.loads(fake.text(js))
    fake.files[js] = json.dumps({**doc, "actions": [{**a, **worked_on} for a in doc["actions"]]}).encode("utf-8")
    asked = refusing(monkeypatch)
    rc, _, out, _, _ = note._deliver(capsys, stem)
    assert rc == 0 and out["status"] == "delivered" and md in fake.files and asked == []


def test_note_checks_a_deleted_set_again(in_note, monkeypatch, capsys):
    """It is written once more, so it is a delivery."""
    root, fake = in_note
    stem = note._ready(root, capsys, fake)
    _, _, js, md = note._paths(root, stem)
    fake.fail[("write_note", md)] = KadoError("503")
    note._deliver(capsys, stem)
    fake.fail.clear()
    del fake.files[js]
    asked = refusing(monkeypatch)
    assert note._deliver(capsys, stem)[0] == 1
    assert asked == ["note-instructions"] and js not in fake.files


@pytest.fixture
def in_amend(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "vault-config.yaml").write_text(amend.CONFIG, encoding="utf-8")
    fake = NoteFakeVault({amend.TARGET: amend.NOTE})
    monkeypatch.setattr(amend.ai, "KadoClient", fake)
    return tmp_path, fake


def amend_ready(root, capsys) -> str:
    stem = amend._new(capsys)[1]["stem"]
    (root / "tomo-tmp" / "amend" / stem / "draft.md").write_text("A line of its own.\n", encoding="utf-8")
    assert json.loads(amend._run(["stage", "--stem", stem], capsys)[1])["status"] == "ok"
    return stem


def test_amend_delivers_nothing_hashi_refuses(in_amend, monkeypatch, capsys):
    root, fake = in_amend
    stem = amend_ready(root, capsys)
    with monkeypatch.context() as patched:
        spoil(patched, amend_set, "build_set")
        rc, out, err = amend._run(["deliver", "--stem", stem], capsys)
    assert rc == 1 and json.loads(out) == {"status": "failed", "step": "instructions_json", "stem": stem}
    assert_named(err, "amend-instructions", "insert_under_marker")
    assert fake.writes == []
    rc, out, _ = amend._run(["deliver", "--stem", stem], capsys)
    assert rc == 0 and json.loads(out)["status"] == "delivered", "not frozen: the next run builds the set again"


@pytest.mark.parametrize("worked_on", [{}, {"applied": True}, {"dropped": True}], ids=["untouched", "applied", "dropped"])
def test_amend_finishes_a_set_that_landed(in_amend, monkeypatch, capsys, worked_on):
    root, fake = in_amend
    stem = amend_ready(root, capsys)
    js, md = (f"{amend.INBOX}{stem}_instructions.{end}" for end in ("json", "md"))
    fake.fail[("write_note", md)] = KadoError("503")
    assert amend._run(["deliver", "--stem", stem], capsys)[0] == 1
    fake.fail.clear()
    doc = json.loads(fake.text(js))
    doc["actions"][0].update(worked_on)
    fake.files[js] = json.dumps(doc).encode("utf-8")
    asked = refusing(monkeypatch)
    rc, out, _ = amend._run(["deliver", "--stem", stem], capsys)
    assert rc == 0 and json.loads(out)["status"] == "delivered" and md in fake.files and asked == []


def test_amend_checks_a_stored_set_that_has_not_landed(in_amend, monkeypatch, capsys):
    """An older Tomo can have stored it."""
    root, fake = in_amend
    stem = amend_ready(root, capsys)
    js = f"{amend.INBOX}{stem}_instructions.json"
    fake.fail[("write_file", js)] = KadoError("503")
    assert amend._run(["deliver", "--stem", stem], capsys)[0] == 1
    fake.fail.clear()
    asked = refusing(monkeypatch)
    rc, out, _ = amend._run(["deliver", "--stem", stem], capsys)
    assert rc == 1 and json.loads(out)["step"] == "instructions_json"
    assert asked == ["amend-instructions"] and js not in fake.files


def test_amend_checks_a_deleted_set_again(in_amend, monkeypatch, capsys):
    """Its step is recorded, and it is written once more: the note is unchanged, so it was not applied."""
    root, fake = in_amend
    stem = amend_ready(root, capsys)
    js, md = (f"{amend.INBOX}{stem}_instructions.{end}" for end in ("json", "md"))
    fake.fail[("write_note", md)] = KadoError("503")
    assert amend._run(["deliver", "--stem", stem], capsys)[0] == 1
    fake.fail.clear()
    del fake.files[js]
    asked = refusing(monkeypatch)
    rc, out, _ = amend._run(["deliver", "--stem", stem], capsys)
    assert rc == 1 and json.loads(out) == {"status": "failed", "step": "instructions_json", "stem": stem}
    assert asked == ["amend-instructions"] and js not in fake.files and md not in fake.files


def test_review_never_writes_a_recorded_set_again(script, inst, ins, monkeypatch, capsys):  # noqa: F811
    """So its check before the first write covers every upload."""
    fake = approved(script, inst, monkeypatch, capsys)
    fake.fail[("write_note", SET_MD)] = KadoError("503")
    cli(ins, monkeypatch, capsys, fake, "deliver", "--stem", STEM)
    fake.fail.clear()
    js = SET_MD.replace(".md", ".json")
    del fake.files[js]
    cli(ins, monkeypatch, capsys, fake, "deliver", "--stem", STEM)
    assert js not in fake.files


def test_review_delivers_nothing_hashi_refuses(script, inst, ins, monkeypatch, capsys):  # noqa: F811
    """A non-zero exit: the skill shows the output and stderr, and stops."""
    fake = approved(script, inst, monkeypatch, capsys)
    before = meta(inst)
    with monkeypatch.context() as patched:
        spoil(patched, review_actions, "build_review_instruction_set")
        code, out, err = cli(ins, monkeypatch, capsys, fake, "deliver", "--stem", STEM)
    assert code == 1 and out is None
    assert_named(err, "review-instructions", "insert_under_marker")
    assert err.endswith("\nSetRefused\n")
    assert writes(fake) == [] and meta(inst) == before
    assert not (inst / "tomo-tmp" / "review" / STEM / "payloads.json").exists()
    assert cli(ins, monkeypatch, capsys, fake, "deliver", "--stem", STEM)[1]["status"] == "delivered"


def test_review_checks_a_stored_set_that_has_not_landed(script, inst, ins, monkeypatch, capsys):  # noqa: F811
    fake = approved(script, inst, monkeypatch, capsys)
    fake.fail[("write_file", SET_MD.replace(".md", ".json"))] = KadoError("503")
    assert cli(ins, monkeypatch, capsys, fake, "deliver", "--stem", STEM)[1]["status"] == "stopped"
    fake.fail.clear()
    fake.events.clear()
    asked = refusing(monkeypatch)
    assert cli(ins, monkeypatch, capsys, fake, "deliver", "--stem", STEM)[0] == 1
    assert asked == ["review-instructions"] and writes(fake) == []


@pytest.mark.parametrize("recorded", [True, False])
@pytest.mark.parametrize("worked_on", [{}, {"applied": True}, {"dropped": True}], ids=["untouched", "applied", "dropped"])
def test_review_finishes_a_set_that_landed(script, inst, ins, monkeypatch, capsys, worked_on, recorded):  # noqa: F811
    fake = approved(script, inst, monkeypatch, capsys)
    fake.fail[("write_note", SET_MD)] = KadoError("503")
    assert cli(ins, monkeypatch, capsys, fake, "deliver", "--stem", STEM)[1]["status"] == "stopped"
    fake.fail.clear()
    if not recorded:
        path = inst / "tomo-tmp" / "review" / STEM / "meta.json"
        path.write_text(json.dumps({**meta(inst), "steps_done": [], "failed_step": "set_json"}), encoding="utf-8")
    js = SET_MD.replace(".md", ".json")
    doc = json.loads(fake.text(js))
    fake.files[js] = json.dumps({**doc, "actions": [{**a, **worked_on} for a in doc["actions"]]}).encode("utf-8")
    asked = refusing(monkeypatch)
    _, out, _ = cli(ins, monkeypatch, capsys, fake, "deliver", "--stem", STEM)
    assert out["status"] == "resumed" and SET_MD in fake.files and asked == []


@pytest.fixture
def in_connect(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    connect.write_instance(tmp_path)
    fake, script_ = connect.Vault(connect.files()), connect.load_script()
    monkeypatch.setattr(script_, "KadoClient", fake)
    return connect.Run(connect.Command(script_, fake, capsys), tmp_path).shown(), fake


def connect_call(run):
    code, out, err = run.cli.run("deliver", "--stem", run.stem)
    return code, json.loads(out), err


def connect_refused(run):
    return {"status": "failed", "frozen": False, "problem": "set-invalid", "step": "instructions_json", "stem": run.stem}


def test_connect_delivers_nothing_hashi_refuses(in_connect, monkeypatch):
    """The set is not stored either: a stored one is delivered later without being built again."""
    run, fake = in_connect
    before = run.files()
    with monkeypatch.context() as patched:
        spoil(patched, amend_set, "set_document")
        code, answer, err = connect_call(run)
    assert (code, answer) == (1, connect_refused(run))
    assert_named(err, "connect-instructions", "add_relationship")
    assert fake.writes == [] and run.files() == before
    assert run.deliver()["status"] == "delivered", "with a Tomo that is repaired the same list is delivered"


@pytest.mark.parametrize("worked_on", [{}, {"applied": True}, {"dropped": True}], ids=["untouched", "applied", "dropped"])
def test_connect_finishes_a_set_that_landed(in_connect, monkeypatch, worked_on):
    run, fake = in_connect
    js, md = run.inbox()
    fake.fail[("write_note", md)] = KadoError("503")
    assert connect_call(run)[0] == 1
    fake.fail.clear()
    doc = json.loads(fake.text(js))
    doc["actions"][0].update(worked_on)
    fake.files[js] = json.dumps(doc).encode("utf-8")
    asked = refusing(monkeypatch)
    assert run.deliver()["status"] == "delivered" and md in fake.files and asked == []


def test_connect_never_writes_a_recorded_set_again(in_connect):
    """So its check before the first write covers every upload."""
    run, fake = in_connect
    js, md = run.inbox()
    fake.fail[("write_note", md)] = KadoError("503")
    assert connect_call(run)[0] == 1
    fake.fail.clear()
    del fake.files[js]
    assert run.deliver() == {"status": "set-gone"} and js not in fake.files and md not in fake.files


def test_connect_checks_a_set_that_has_not_landed_again(in_connect, monkeypatch):
    run, fake = in_connect
    fake.fail[("write_file", run.inbox()[0])] = KadoError("503")
    assert connect_call(run)[0] == 1
    fake.fail.clear()
    asked = refusing(monkeypatch)
    assert connect_call(run)[:2] == (1, connect_refused(run))
    assert asked == ["connect-instructions"] and fake.writes == []
