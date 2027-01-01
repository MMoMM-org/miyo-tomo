#!/usr/bin/env python3
# version: 0.10.1
"""test_docs_shots.py — checks for the docs screenshots demo (spec 048).

Why this file exists: the documentation pictures are taken from a throwaway
vault built out of `scripts/docs-shots/demo/`. That content lives in a public
repository and is fed unchanged to Tomo's real renderers, so two things must
hold before anything is rendered: it carries no personal data (PRD F1-AC4), and
it has the shape the renderers and the demo week expect (PRD F1-AC1).

T1.1 covers the checked-in content only. The privacy scanner lives in
`tests/docs_shots_privacy.py`, a pure function over a directory, so later tasks
can point it at `expected/` and at a built vault as well.

T1.2 adds the builder's frozen clock and the four documents it renders in
memory through Tomo's own entry points (PRD F2-AC2/3/4).

T1.3 adds the instruction set: the approvals ticked into the suggestions
document, then Tomo's parser and Pass-2 renderer run in a scratch folder against
a read-only stand-in for Kado over the demo vault (PRD F2-AC5, SDD ADR-5).

T1.4 adds `build()`: the throwaway vault with the documents, the rendered notes,
the CSS snippet and the manifest, the refusal of any folder outside the system
temp directory, and the command line (PRD F1-AC1/2/3/4, F2-AC1). The link and
action-target checks live in `tests/docs_shots_links.py`.

T1.5 adds the drift check against `tests/fixtures/048-docs-shots/expected/`
(one file per document key, `<key>.md`, the JSON half as `instructions_json.json`),
the proof that no render follows the real clock or the host time zone, and
`refresh`, the only writer of `expected/` (PRD F5-AC1/2/3, SDD ADR-3).

T2.1 adds the picture registry `scripts/docs-shots/shots.json`, read here and by
the Node harness: every picture names a document key and a docs page, every PNG
under `docs/images/` is registered, and the drift failure names the pictures
taken from the changed document (PRD F5-AC4, F5-AC1).

T2.5 runs the capture harness's own tests (`tests/docs_shots/*.test.mjs`, Node's
built-in runner) as one pytest test, skipped where `node` is missing, so the
harness logic is checked wherever this suite runs (PRD F5-AC3).

T4.1 pins the maintainer page `scripts/docs-shots/README.md`, the contents
entries in `scripts/CLAUDE.md` and the note in `PRIVACY.md` that names the two
network surfaces of this maintainer tool as not shipped (PRD F6-AC3, SDD CON-3).

T4.2 checks the six pictures in the four docs pages: each is embedded once on the
page the registry names, with an alt text that says what it shows, and every
relative link of those pages resolves (PRD F6-AC1, F6-AC2).
"""
from __future__ import annotations

import dataclasses
import datetime
import getpass
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import jsonschema
import pytest
import yaml

TESTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TESTS_DIR.parent
SCRIPTS_DIR = REPO_ROOT / "tomo" / "scripts"
SCHEMAS_DIR = REPO_ROOT / "tomo" / "schemas"
DEMO_DIR = REPO_ROOT / "scripts" / "docs-shots" / "demo"
VAULT_DIR = DEMO_DIR / "vault"
INPUTS_DIR = DEMO_DIR / "inputs"

INBOX = "100 Inbox/"
GENERATED = "2026-03-09T09:30:00Z"
DEMO_WEEK = "2026-W10"
DEMO_DAYS = [f"2026-03-{day:02d}" for day in range(2, 9)]
PREVIOUS_WEEK = "2026-W09"
# token-render.py computes these at render time; a template holding one would
# stamp the real clock into a rendered note (SDD v1.1.1).
CLOCK_TOKENS = ("uuid", "datestamp", "updated", "date_iso")

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
if str(TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(TESTS_DIR))

from docs_shots_links import (  # noqa: E402
    WIKILINK, action_target_problems, created_stems, wikilink_problems,
)
from docs_shots_privacy import privacy_problems, user_name_is_checked  # noqa: E402


# ---------------------------------------------------------------------------
# The privacy scanner (SDD F1-AC4 matching rule)
# ---------------------------------------------------------------------------

def _plant(tmp_path: Path, text: str, name: str = "note.md") -> Path:
    (tmp_path / name).write_text(text, encoding="utf-8")
    return tmp_path


class TestPrivacyScanner:
    def test_a_planted_user_name_is_found(self, tmp_path):
        root = _plant(tmp_path, "Shared by coder on Tuesday.\n")
        assert privacy_problems(root, "coder") == ["note.md: holds the OS user name 'coder'"]

    def test_the_user_name_is_matched_case_insensitively(self, tmp_path):
        root = _plant(tmp_path, "author: Coder\n")
        assert privacy_problems(root, "coder") == ["note.md: holds the OS user name 'coder'"]

    def test_the_user_name_inside_a_longer_word_is_not_a_match(self, tmp_path):
        root = _plant(tmp_path, "The encoder and the coders_room and coder2 are fine.\n")
        assert privacy_problems(root, "coder") == []

    def test_a_user_name_in_a_file_name_is_found(self, tmp_path):
        root = _plant(tmp_path, "nothing here\n", name="coder notes.md")
        assert privacy_problems(root, "coder") == [
            "coder notes.md: holds the OS user name 'coder'"
        ]

    @pytest.mark.parametrize("name", ["", "ab", "you", "You"])
    def test_short_names_and_you_are_not_checked(self, tmp_path, name):
        root = _plant(tmp_path, "ab told you so; You agreed. /Users/you/vault is fine.\n")
        assert privacy_problems(root, name) == []

    @pytest.mark.parametrize("text", [
        "/Users/someone/Documents/vault\n",
        "vault: /Users/someone/vault\n",
        'path = "/home/someone/vault"\n',
        "see (/Volumes/Disk/vault) for more\n",
        "[/private/tmp/x]\n",
        "tmp: '/var/folders/ab/T'\n",
        "/Users/younger/vault\n",
        "run `/Users/x/v` first\n",
        "p=/Users/x/v\n",
        "file:///Users/x/v\n",
        "x:/Users/x/v\n",
        "a,/Users/x\n",
        "<a>/home/x</a>\n",
    ])
    def test_a_planted_foreign_absolute_path_is_found(self, tmp_path, text):
        problems = privacy_problems(_plant(tmp_path, text), "coder")
        assert len(problems) == 1 and "holds the absolute path" in problems[0], problems

    @pytest.mark.parametrize("text", [
        "vault: /Users/you/Documents/Vault\n",
        "home is /Users/you\n",
        "a relative Journal/Users/list and docs/home/index.md\n",
        "https://example.invalid/home/page\n",
        "run `/Users/you/vault` and (/Users/you), then /Users/you,\n",
    ])
    def test_paths_under_users_you_and_non_absolute_paths_pass(self, tmp_path, text):
        assert privacy_problems(_plant(tmp_path, text), "coder") == []


def test_demo_content_has_no_personal_data():
    """PRD F1-AC4 over the checked-in demo content."""
    files = [p for p in DEMO_DIR.rglob("*") if p.is_file()]
    assert files, f"no demo content under {DEMO_DIR}"
    assert privacy_problems(DEMO_DIR, getpass.getuser()) == []


def test_demo_content_is_checked_for_the_os_user_name():
    """The rule skips a user name under three characters and `you`; on such a
    host the test above checks paths only, and this one says so instead of
    passing silently."""
    name = getpass.getuser()
    if not user_name_is_checked(name):
        pytest.skip(
            f"the OS user name {name!r} is one the privacy rule does not check "
            "(under 3 characters, or `you`): only the path check ran on the demo content"
        )
    assert not [p for p in privacy_problems(DEMO_DIR, name) if "OS user name" in p]


# ---------------------------------------------------------------------------
# The demo vault (PRD F1-AC1, the part that needs no build)
# ---------------------------------------------------------------------------

def _vault_files() -> list[Path]:
    return sorted(p for p in VAULT_DIR.rglob("*") if p.is_file())


def _vault_paths() -> set[str]:
    return {p.relative_to(VAULT_DIR).as_posix() for p in _vault_files()}


def _vault_stems() -> dict[str, list[str]]:
    stems: dict[str, list[str]] = {}
    for path in _vault_paths():
        stems.setdefault(Path(path).stem, []).append(path)
    return stems


def _config() -> dict:
    return yaml.safe_load((INPUTS_DIR / "vault-config.yaml").read_text(encoding="utf-8"))


def _input(name: str) -> dict:
    return json.loads((INPUTS_DIR / name).read_text(encoding="utf-8"))


def _schema(name: str) -> dict:
    return json.loads((SCHEMAS_DIR / name).read_text(encoding="utf-8"))


def test_demo_vault_has_the_demo_week():
    stems = _vault_stems()
    daily_folder = _config()["concepts"]["calendar"]["granularities"]["daily"]["path"]
    for day in DEMO_DAYS:
        assert stems.get(day) == [f"{daily_folder}{day}.md"], f"daily {day}: {stems.get(day)}"

    templates = [p for p in _vault_paths() if p.startswith("Templates/")]
    assert any("weekly" in Path(p).stem.lower() for p in templates), templates

    assert any(stem.endswith(" (MOC)") for stem in stems), "no MOC in the demo vault"
    assert (VAULT_DIR / INBOX).is_dir()
    assert any(p.startswith(INBOX) for p in _vault_paths()), "the inbox holds no item"

    not_notes = [p for p in _vault_paths() if not p.endswith(".md")]
    assert not_notes == [], f"the demo has no attachments, found {not_notes}"


def test_demo_dailies_carry_tasks_and_tracker_values():
    daily_folder = _config()["concepts"]["calendar"]["granularities"]["daily"]["path"]
    for day in DEMO_DAYS:
        text = (VAULT_DIR / daily_folder / f"{day}.md").read_text(encoding="utf-8")
        assert re.search(r"^- \[[ x]\] \S", text, re.MULTILINE), f"{day}: no task"
        assert re.search(r"^\w[\w ]*:: \S", text, re.MULTILINE), f"{day}: no tracker value"


def test_demo_templates_hold_no_clock_tokens():
    templates = [p for p in _vault_files() if p.relative_to(VAULT_DIR).parts[0] == "Templates"]
    assert templates
    for path in templates:
        text = path.read_text(encoding="utf-8")
        for token in CLOCK_TOKENS:
            assert "{{" + token + "}}" not in text, f"{path.name} holds {{{{{token}}}}}"


def test_demo_notes_are_unique_by_stem():
    """A wikilink names a stem; two notes sharing one would make every demo
    link ambiguous."""
    assert {s: p for s, p in _vault_stems().items() if len(p) > 1} == {}


def test_demo_vault_wikilinks_resolve():
    """The checked-in half of PRD F1-AC1: no demo note links to a note that is
    not in the demo vault."""
    assert WIKILINK.search(
        (VAULT_DIR / "Maps" / "Home (MOC).md").read_text(encoding="utf-8")
    ), "the link pattern finds nothing in a note that holds links"
    assert wikilink_problems(VAULT_DIR) == []


def test_a_planted_broken_wikilink_is_found(tmp_path):
    vault = tmp_path / "vault"
    shutil.copytree(VAULT_DIR, vault)
    (vault / "Notes" / "Planted.md").write_text(
        "[[Autolyse|the rest]] [[Autolyse#Why]] [[#Here]] [[Notes/Autolyse]]\n"
        "[[No such note]] [[autolyse]] [[Missing#Part|shown]]\n",
        encoding="utf-8",
    )
    (vault / "Templates" / "Planted.md").write_text("up:: [[{{up}}]]\n", encoding="utf-8")
    assert wikilink_problems(vault) == [
        "Notes/Planted.md: [[No such note]]",
        "Notes/Planted.md: [[autolyse]]",
        "Notes/Planted.md: [[Missing#Part|shown]]",
    ]


# ---------------------------------------------------------------------------
# The renderer inputs — valid shapes, and every note they name is in the vault
# ---------------------------------------------------------------------------

def test_vault_config_names_the_inbox_and_invented_folders():
    config = _config()
    assert config["concepts"]["inbox"] == INBOX
    daily_folder = config["concepts"]["calendar"]["granularities"]["daily"]["path"]
    assert daily_folder.endswith("/") and (VAULT_DIR / daily_folder).is_dir()
    assert isinstance(config["profile"], str) and config["profile"]


def test_suggestions_input_is_a_valid_suggestions_doc():
    doc = _input("suggestions-doc.json")
    jsonschema.Draft202012Validator(_schema("suggestions-doc.schema.json")).validate(doc)
    assert doc["generated"] == GENERATED
    assert doc["profile"] == _config()["profile"]
    assert 2 <= len(doc["sections"]) <= 3
    assert doc["source_items"] == len(doc["sections"])
    assert not doc.get("attachment_conflicts") and not doc.get("attachments_preamble")


def test_every_note_the_suggestions_input_names_is_in_the_vault():
    doc = _input("suggestions-doc.json")
    paths, stems = _vault_paths(), _vault_stems()
    for section in doc["sections"]:
        assert section["item_key"] in paths, section["item_key"]
        assert section["item_key"].startswith(INBOX)
        assert Path(section["item_key"]).stem == section["stem"]
        for action in section["actions"]:
            item = action.get("item")
            if item:
                assert Path(item["template"]).stem in stems, item["template"]
                assert (VAULT_DIR / item["location"]).is_dir(), item["location"]
                assert not item.get("attachments") and not item.get("audio_peer")
            for moc in action.get("candidate_mocs") or []:
                assert moc["path"] in paths, moc["path"]


def _approve_boxes(doc: dict) -> dict[str, tuple[str, str]]:
    """suggestion id -> (action kind, the state of its Approve checkbox)."""
    boxes: dict[str, tuple[str, str]] = {}
    for section in doc["sections"]:
        for action in section["actions"]:
            found = re.findall(r"^- \[([ x])\] Approve$", action["rendered_md"], re.MULTILINE)
            assert len(found) == 1, f"{section['id']}: {len(found)} Approve boxes"
            boxes[action.get("suggestion_id") or section["id"]] = (action["kind"], found[0])
    return boxes


def test_approvals_tick_at_least_one_action_of_every_kind_used():
    boxes = _approve_boxes(_input("suggestions-doc.json"))
    approvals = _input("approvals.json")
    assert list(approvals) == ["suggestion_ids"]
    approved = approvals["suggestion_ids"]
    assert approved and len(set(approved)) == len(approved)
    assert set(approved) <= set(boxes), f"unknown ids: {set(approved) - set(boxes)}"
    # The builder ticks these boxes; one already ticked would leave it nothing
    # to do, and the unticked rest must stay unticked.
    assert {state for _, state in boxes.values()} == {" "}
    # Today's demo uses one kind only (create_atomic_note), so this line asks
    # for no more than one approved action; it starts to bite when a second
    # kind is added to the suggestions input.
    assert {boxes[i][0] for i in approved} == {kind for kind, _ in boxes.values()}


def test_review_input_builds_the_week_document_input():
    from lib import review_doc as rd

    data = _input("review-week.json")
    assert set(data) <= {f.name for f in dataclasses.fields(rd.DocInput)}
    inp = rd.DocInput(**data)
    assert (inp.period_name, inp.kind, inp.language) == (DEMO_WEEK, "week", "en")
    assert inp.sections is None and inp.month_groups is False
    assert set(inp.groups) <= set(rd.KIND_GROUPS["week"])
    for group in (rd.DONE, rd.OPEN, rd.THEMES):
        assert inp.groups.get(group), f"no item in {group}"

    items = [item for entries in inp.groups.values() for item in entries]
    assert all(item["text"].strip() for item in items)
    still_open = [item for item in items if item.get("carried") == "still_open"]
    assert len(still_open) == 1
    assert "carried_still_open" in rd.labels("en")

    stems, paths = _vault_stems(), _vault_paths()
    for item in items:
        for link in item.get("links") or []:
            assert link in stems, f"{item['text']!r} links to {link!r}"
    assert inp.target in paths and inp.target_exists is True
    assert inp.target_found_elsewhere is None
    assert inp.anchor in (VAULT_DIR / inp.target).read_text(encoding="utf-8")

    previous = [row for row in inp.previous if row["kind"] == "week"]
    assert [row["name"] for row in previous] == [PREVIOUS_WEEK]
    assert previous[0]["state"] == "found" and previous[0]["path"] in paths
    # The carried count shown beside the previous note is the number of carried
    # items that link to it.
    previous_stem = Path(previous[0]["path"]).stem
    carried = [item for item in items if item.get("carried")]
    assert previous[0]["carried"] == sum(previous_stem in item["links"] for item in carried) >= 1


def test_garden_audit_input_is_a_valid_doc_with_three_findings():
    doc = _input("garden-audit-doc.json")
    jsonschema.Draft202012Validator(_schema("garden-audit-doc.schema.json")).validate(doc)
    assert doc["generated"] == GENERATED
    assert doc["profile"] == _config()["profile"]
    assert len(doc["findings"]) == 3
    assert len({f["id"] for f in doc["findings"]}) == 3

    paths, stems = _vault_paths(), _vault_stems()
    for finding in doc["findings"]:
        assert finding["target"]["path"] in paths, finding["target"]["path"]
        assert finding["target"]["stem"] == Path(finding["target"]["path"]).stem
        # A fixable finding without a decision makes the renderer raise.
        assert ("decision" in finding) == finding["fixable"]
        # Dead links and broken parents are rendered as wikilinks to notes that
        # do not exist; the built vault's link check (F1-AC1) refuses those, as
        # test_demo_vault_wikilinks_resolve does for the checked-in notes.
        assert finding["check"] not in ("dead_link", "broken_up")
        for moc in finding["detail"].get("candidate_mocs") or []:
            assert moc["target_moc"] in stems, moc["target_moc"]


def test_moc_report_names_only_notes_in_the_vault():
    report = _input("moc-report.json")
    stems = _vault_stems()
    assert report["run_id"] and report["mode"] and report["trigger_arg"]
    assert report["profile"] == _config()["profile"]
    clusters = report["topic_clusters"]
    assert clusters
    for cluster in clusters:
        assert cluster["title"] not in stems, "the proposed MOC already exists"
        assert cluster["slug"] and cluster["cluster_id"]
        assert (VAULT_DIR / cluster["location"]).is_dir(), cluster["location"]
        assert cluster["template"] in stems, cluster["template"]
        assert cluster["candidate_stems"]
        # link_members and orphan_suggestions are optional and
        # absent from today's report: their loops run over nothing until the
        # demo report carries them.
        members = cluster["candidate_stems"] + [m["stem"] for m in cluster.get("link_members") or []]
        for stem in members:
            assert stem in stems, stem
        for member in cluster.get("link_members") or []:
            for linked in member["linked_with"]:
                assert linked in stems, linked
        for row in cluster.get("existing_up") or []:
            if row.get("target"):
                assert row["target"] in stems, row["target"]
        options = report["parent_options_per_cluster"][cluster["cluster_id"]]
        for option in options:
            assert option["moc_stem"] in stems, option["moc_stem"]
    for orphan in report.get("orphan_suggestions") or []:
        assert orphan["stem"] in stems


# ---------------------------------------------------------------------------
# T1.2 — the frozen clock and the four documents (PRD F2-AC2/3/4, SDD ADR-3)
# ---------------------------------------------------------------------------

LIB_DIR = REPO_ROOT / "scripts" / "lib"
if str(LIB_DIR) not in sys.path:
    sys.path.insert(0, str(LIB_DIR))

import docs_demo  # noqa: E402

DOCUMENT_KEYS = [
    "suggestions", "instructions_md", "instructions_json",
    "review_week", "garden_audit", "moc_proposal",
]
# The Pass-2 pair is one run: both carry the run id of the instruction set.
RUN_IDS = {key: f"docs-demo-{key}" for key in DOCUMENT_KEYS}
RUN_IDS["instructions_md"] = RUN_IDS["instructions_json"] = "docs-demo-instructions"
RUN_STAMP = (2026, 3, 9, 9, 30)


def _clock_state() -> dict:
    """Everything `frozen_clock()` touches, read the way the renderers read it."""
    from lib import doc_frontmatter

    return {
        "tz": os.environ.get("TZ"),
        "tomo_version": os.environ.get("TOMO_VERSION"),
        "utc_now": doc_frontmatter._utc_now,
        "reducer_time": docs_demo.load_tomo_script("suggestions-reducer").time,
        "instruction_datetime": docs_demo.load_tomo_script("instruction-render").datetime,
        "tzname": time.tzname,
    }


class TestFrozenClock:
    def test_every_clock_the_renderers_read_gives_the_run_time(self, monkeypatch):
        from datetime import timezone

        from lib import doc_frontmatter

        time.tzset()
        zone_before = time.tzname
        monkeypatch.setenv("TOMO_VERSION", "9.9.9")
        monkeypatch.setenv("TZ", "Asia/Tokyo")
        time.tzset()
        try:
            with docs_demo.frozen_clock():
                reducer = docs_demo.load_tomo_script("suggestions-reducer")
                instruction = docs_demo.load_tomo_script("instruction-render")
                assert doc_frontmatter._utc_now() == GENERATED
                assert tuple(reducer.time.localtime()[:5]) == RUN_STAMP
                assert tuple(reducer.time.gmtime()[:5]) == RUN_STAMP
                assert reducer.now_iso() == GENERATED
                assert reducer.time.strftime("%Y-%m-%d_%H%M", reducer.time.localtime()) == "2026-03-09_0930"
                now = instruction.datetime.now()
                assert (now.year, now.month, now.day, now.hour, now.minute) == RUN_STAMP
                aware = instruction.datetime.now(timezone.utc)
                assert aware.isoformat() == "2026-03-09T09:30:00+00:00"
                # the host zone must not leak into instruction-render's file-name prefix
                assert aware.astimezone().strftime("%Y-%m-%d_%H%M") == "2026-03-09_0930"
                assert "TOMO_VERSION" not in os.environ
                assert os.environ["TZ"] == "UTC"
        finally:
            # in a finally: pytest's own teardown puts TZ back but never calls tzset()
            monkeypatch.undo()
            time.tzset()
        # the test's own zone must not outlive it: later tests share this process.
        # This only detects a leak when the host zone differs from Asia/Tokyo.
        assert time.tzname == zone_before

    def test_the_stand_in_clock_leaves_every_other_time_call_alone(self):
        with docs_demo.frozen_clock():
            reducer = docs_demo.load_tomo_script("suggestions-reducer")
            instruction = docs_demo.load_tomo_script("instruction-render")
            assert tuple(reducer.time.gmtime(0)[:3]) == (1970, 1, 1)
            assert tuple(reducer.time.localtime(86400)[:3]) == (1970, 1, 2)
            assert reducer.time.monotonic() <= reducer.time.monotonic()
            assert instruction.datetime(2026, 1, 2).isoformat() == "2026-01-02T00:00:00"
            assert instruction.datetime.fromisoformat("2026-01-02T03:04:05").hour == 3

    @pytest.mark.parametrize("tz_before", ["Asia/Tokyo", None])
    @pytest.mark.parametrize("version_before", ["9.9.9", None])
    @pytest.mark.parametrize("raises", [False, True])
    def test_everything_is_restored_on_exit(self, monkeypatch, tz_before, version_before, raises):
        for name, value in (("TZ", tz_before), ("TOMO_VERSION", version_before)):
            if value is None:
                monkeypatch.delenv(name, raising=False)
            else:
                monkeypatch.setenv(name, value)
        time.tzset()
        before = _clock_state()
        try:
            with docs_demo.frozen_clock():
                assert _clock_state() != before
                if raises:
                    raise RuntimeError("the body failed")
        except RuntimeError:
            assert raises
        after = _clock_state()
        monkeypatch.undo()
        time.tzset()
        assert after == before
        assert after["tz"] == tz_before and after["tomo_version"] == version_before

    def test_the_patched_names_are_the_real_ones_again(self):
        import datetime as real_datetime

        with docs_demo.frozen_clock():
            pass
        assert docs_demo.load_tomo_script("suggestions-reducer").time is time
        assert docs_demo.load_tomo_script("instruction-render").datetime is real_datetime.datetime

    def test_a_script_is_loaded_once_so_the_patch_hits_the_object_callers_use(self):
        assert docs_demo.load_tomo_script("instruction-render") is docs_demo.load_tomo_script("instruction-render")


@pytest.fixture(scope="module")
def documents() -> dict:
    return docs_demo.render_documents(DEMO_DIR)


@pytest.fixture(scope="module")
def demo() -> tuple:
    """(documents, rendered notes by file name) of one build."""
    return docs_demo.render_demo(DEMO_DIR)


def _review_section(text: str, heading: str) -> list[str]:
    """The list items under one `## ` heading of the review document."""
    lines = text.splitlines()
    start = lines.index(f"## {heading}")
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    return [line for line in lines[start + 1:end] if line.startswith("- ")]


class TestRenderDocuments:
    def test_the_six_documents_are_rendered(self, documents):
        assert list(documents) == DOCUMENT_KEYS
        for key, text in documents.items():
            assert isinstance(text, str) and text.strip(), key

    def test_each_document_carries_its_fixed_run_id_and_the_run_time(self, documents):
        for key, text in documents.items():
            if key == "instructions_json":
                block = json.loads(text)
            else:
                block = yaml.safe_load(text.split("---\n")[1])
            assert block["tomo"]["run_id"] == RUN_IDS[key], key
            stamps = set(re.findall(r"20\d\d-\d\d-\d\dT\d\d:\d\d:\d\dZ", text))
            assert stamps == {GENERATED}, key

    def test_the_run_id_is_set_by_the_builder_not_trusted_from_the_input(self, tmp_path):
        content = _demo_copy(tmp_path)
        for name in ("suggestions-doc", "review-week", "garden-audit-doc", "moc-report"):
            path = content / "inputs" / f"{name}.json"
            data = json.loads(path.read_text(encoding="utf-8"))
            data["run_id"] = "from-the-input"
            path.write_text(json.dumps(data), encoding="utf-8")
        for key, text in docs_demo.render_documents(content).items():
            assert "from-the-input" not in text, key
            assert RUN_IDS[key] in text, key

    def test_rendering_twice_gives_the_same_bytes(self, documents):
        assert docs_demo.render_documents(DEMO_DIR) == documents

    def test_the_clock_is_back_after_rendering(self, documents):
        from lib import doc_frontmatter

        assert doc_frontmatter._utc_now() != GENERATED

    def test_suggestions_is_the_chain_of_the_renderer_main(self, documents):
        source = (SCRIPTS_DIR / "suggestions-render.py").read_text(encoding="utf-8")
        chain = re.findall(r"^    parts\.extend\((render_\w+)\(d\)\)$", source, flags=re.M)
        assert len(chain) == 9
        assert list(docs_demo.SUGGESTIONS_CHAIN) == chain
        module = docs_demo.load_tomo_script("suggestions-render")
        doc = _input("suggestions-doc.json")
        parts: list[str] = []
        with docs_demo.frozen_clock():
            for name in chain:
                parts.extend(getattr(module, name)(doc))
        # the document in the vault is that chain with the demo approvals ticked
        ticked = docs_demo.tick_approvals("\n".join(parts), doc, _input("approvals.json")["suggestion_ids"])
        assert documents["suggestions"] == ticked

    def test_review_week_shows_every_group_and_a_carried_item(self, documents):
        text = documents["review_week"]
        for heading in ("Done", "Open", "Recurring themes"):
            assert len(_review_section(text, heading)) >= 1, heading
        carried = [line for line in _review_section(text, "Open") if "still open (previous review)" in line]
        assert len(carried) == 1

    def test_moc_proposal_is_named_after_the_run_time_and_the_top_cluster(self, documents):
        filename, body = docs_demo.render_moc_proposal(DEMO_DIR)
        slug = _input("moc-report.json")["topic_clusters"][0]["slug"]
        assert filename == f"2026-03-09_0930_moc-proposal-{slug}.md"
        assert body == documents["moc_proposal"]
        assert "2026-03-09 09:30" in body

    def test_no_socket_is_opened(self, monkeypatch):
        def refuse(*args, **kwargs):
            raise AssertionError("the demo build opened a socket")

        monkeypatch.setattr(socket, "socket", refuse)
        monkeypatch.setattr(socket, "create_connection", refuse)
        assert list(docs_demo.render_documents(DEMO_DIR)) == DOCUMENT_KEYS


ENTRY_POINTS = (
    [("suggestions-render", name) for name in docs_demo.SUGGESTIONS_CHAIN]
    + [
        ("instruction-render", "main"),
        ("lib.review_doc", "render_document"),
        ("garden-audit-render", "render_frontmatter"),
        ("garden-audit-render", "render_report"),
        ("suggestions-reducer", "render_moc_proposal_doc"),
    ]
)


@pytest.mark.parametrize("owner,name", ENTRY_POINTS, ids=[f"{o}:{n}" for o, n in ENTRY_POINTS])
def test_an_entry_point_that_raises_fails_the_build(monkeypatch, owner, name):
    """No fallback: every document comes from its named entry point or not at all."""
    if owner.startswith("lib."):
        import importlib

        module = importlib.import_module(owner)
    else:
        module = docs_demo.load_tomo_script(owner)

    def broken(*args, **kwargs):
        raise RuntimeError(f"{name} is broken")

    monkeypatch.setattr(module, name, broken)
    with pytest.raises(RuntimeError, match=f"{name} is broken"):
        docs_demo.render_documents(DEMO_DIR)


def test_a_missing_input_fails_the_build(tmp_path):
    content = _demo_copy(tmp_path)
    (content / "inputs" / "moc-report.json").unlink()
    with pytest.raises(FileNotFoundError):
        docs_demo.render_documents(content)


BUILDER_SOURCES = ("docs_demo.py", "docs_demo_clock.py", "docs_demo_kado.py")
# F2-AC2: the one piece of document markdown the builder may hold.
TOGGLE_LINE = '_APPROVE_BOX = re.compile(r"^(- \\[) (\\] Approve)$", re.MULTILINE)'


def test_the_builder_holds_no_document_markdown():
    """F2-AC2: the builder writes no document text of its own, bar the approval toggle."""
    toggles = 0
    for name in BUILDER_SOURCES:
        source = (LIB_DIR / name).read_text(encoding="utf-8")
        for line_no, line in enumerate(source.splitlines(), 1):
            if line == TOGGLE_LINE:
                toggles += 1
                continue
            for kind, literal in (
                ("heading", "## "), ("checkbox", "- ["), ("escaped checkbox", "- \\["),
                ("callout", "> ["), ("ticked box", "[x]"),
            ):
                assert literal not in line, f"{name}: {kind} literal on line {line_no}"
    assert toggles == 1


def test_the_builder_imports_nothing_from_the_tests():
    """ADR-5: tooling must not lean on a test fixture. The one fixture folder it may
    name is the one `refresh` writes, the expected documents of the drift test."""
    import ast

    for name in BUILDER_SOURCES:
        source = (LIB_DIR / name).read_text(encoding="utf-8")
        assert "fake_kado" not in source, name
        for line in source.splitlines():
            assert "fixtures" not in line or (name == "docs_demo.py" and "048-docs-shots" in line), f"{name}: {line}"
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.Import):
                modules = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                modules = [node.module or ""]
            else:
                continue
            for module in modules:
                assert module.split(".")[0] not in ("tests", "conftest", "fake_kado"), f"{name}: {module}"
        assert _expected_dir_uses(ast.parse(source)) == (EXPECTED_DIR_USES if name == "docs_demo.py" else []), name


# Where the builder may name the fixture folder: its own assignment and `refresh()`.
EXPECTED_DIR_USES = ["EXPECTED_DIR = ...", "refresh()"]


def _expected_dir_uses(tree) -> list[str]:
    """The top-level statements of a module that name `EXPECTED_DIR`, each once, in file order."""
    import ast

    uses = []
    for statement in tree.body:
        named = [n for n in ast.walk(statement) if isinstance(n, ast.Name) and n.id == "EXPECTED_DIR"]
        if not named:
            continue
        if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef)):
            uses.append(f"{statement.name}()")
        elif isinstance(statement, ast.Assign) and named == statement.targets:
            uses.append("EXPECTED_DIR = ...")
        else:
            uses.append(f"line {statement.lineno}")
    return uses


# ---------------------------------------------------------------------------
# T1.3 — the instruction set through the Kado stand-in and staging
# (PRD F2-AC5, SDD ADR-5, SDD "Instruction-set staging")
# ---------------------------------------------------------------------------

STAMP = "2026-03-09_0930_"
APPROVED = _input("approvals.json")["suggestion_ids"]


def _file_states(*roots: Path) -> dict[str, tuple[int, int]]:
    """path -> (mtime, size) of every file under the roots, bytecode caches aside."""
    states = {}
    for root in roots:
        for path in sorted(root.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                stat = path.stat()
                states[str(path)] = (stat.st_mtime_ns, stat.st_size)
    return states


def _demo_copy(tmp_path: Path) -> Path:
    content = tmp_path / "demo"
    shutil.copytree(DEMO_DIR, content)
    return content


@pytest.fixture(scope="module")
def unticked() -> str:
    module = docs_demo.load_tomo_script("suggestions-render")
    doc = _input("suggestions-doc.json")
    parts: list[str] = []
    with docs_demo.frozen_clock():
        for name in docs_demo.SUGGESTIONS_CHAIN:
            parts.extend(getattr(module, name)(doc))
    return "\n".join(parts)


@pytest.fixture(scope="module")
def staged(tmp_path_factory, documents):
    """The staging folder of one run, kept so the tests can read what stays in it."""
    scratch = tmp_path_factory.mktemp("docs-demo-scratch")
    result = docs_demo.stage_instruction_set(DEMO_DIR, documents["suggestions"], scratch)
    return scratch, result


@pytest.fixture(scope="module")
def instructions(documents) -> dict:
    return json.loads(documents["instructions_json"])


class TestApprovalTick:
    def test_exactly_the_approved_boxes_are_ticked(self, documents, unticked):
        before, after = unticked.splitlines(), documents["suggestions"].splitlines()
        assert len(before) == len(after)
        changed = [i for i, (old, new) in enumerate(zip(before, after)) if old != new]
        assert len(changed) == len(APPROVED)
        owners = []
        for i in changed:
            assert (before[i], after[i]) == ("- [ ] Approve", "- [x] Approve")
            heading = next(line for line in reversed(before[:i]) if line.startswith("### "))
            owners.append(heading.split()[1])
        assert owners == APPROVED

    def test_the_ticked_document_is_otherwise_byte_identical(self, documents, unticked):
        assert documents["suggestions"] != unticked
        assert documents["suggestions"].replace("- [x] Approve", "- [ ] Approve") == unticked
        assert unticked.count("- [x] Approve") == 0
        assert documents["suggestions"].count("- [x] Approve") == len(APPROVED)

    def test_the_parser_reads_exactly_those_items_as_approved(self, staged):
        scratch, _ = staged
        parsed = json.loads((scratch / "stage" / "parsed-suggestions.json").read_text(encoding="utf-8"))
        assert [item["id"] for item in parsed["confirmed_items"]] == APPROVED
        skipped = {item["id"] for item in parsed["skipped"]}
        assert skipped == set(_approve_boxes(_input("suggestions-doc.json"))) - set(APPROVED)

    def test_an_unknown_id_fails_and_is_named(self, unticked):
        with pytest.raises(docs_demo.DemoBuildError, match="S99"):
            docs_demo.tick_approvals(unticked, _input("suggestions-doc.json"), ["S02", "S99"])

    def test_a_box_that_is_already_ticked_fails(self, documents):
        with pytest.raises(docs_demo.DemoBuildError, match="S02"):
            docs_demo.tick_approvals(documents["suggestions"], _input("suggestions-doc.json"), ["S02"])

    def test_an_id_listed_twice_fails_and_says_so(self, unticked):
        with pytest.raises(docs_demo.DemoBuildError, match="S02.*listed twice") as failure:
            docs_demo.tick_approvals(unticked, _input("suggestions-doc.json"), ["S02", "S03", "S02"])
        assert "no such" not in str(failure.value) and "S03" not in str(failure.value)


class TestInstructionSet:
    def test_the_json_is_a_valid_instruction_set(self, instructions):
        schema = json.loads((SCHEMAS_DIR / "instructions.schema.json").read_text(encoding="utf-8"))
        jsonschema.Draft202012Validator.check_schema(schema)
        jsonschema.validate(instructions, schema)
        assert instructions["action_count"] == len(instructions["actions"]) > 0

    def test_every_approved_item_is_in_the_staging_manifest(self, staged, instructions):
        scratch, _ = staged
        manifest = json.loads((scratch / "stage" / "out" / "manifest.json").read_text(encoding="utf-8"))
        assert [entry["id"] for entry in manifest] == APPROVED
        # each item is addressed by the identity the suggestions input gives it
        keys = {section["id"]: section["item_key"] for section in _input("suggestions-doc.json")["sections"]}
        assert [entry["item_key"] for entry in manifest] == [keys[i] for i in APPROVED]
        assert not instructions["tomo"].get("dropped_sources")
        assert not instructions["tomo"].get("withheld_extensions")

    def test_the_staged_run_is_the_documented_run(self, staged, documents):
        _, result = staged
        assert result.instructions_md == documents["instructions_md"]
        assert result.instructions_json == documents["instructions_json"]

    def test_the_file_names_and_links_carry_the_run_time(self, documents, instructions, demo):
        _, notes = demo
        assert instructions["md_peer"] == f"{STAMP}instructions"
        assert len(notes) == len(APPROVED)
        for name in notes:
            assert name.startswith(STAMP) and name.endswith(".md"), name
        moves = [a for a in instructions["actions"] if a["action"] == "move_note"]
        assert sorted(a["rendered_file"] for a in moves) == sorted(notes)
        for action in moves:
            assert action["source"] == INBOX + action["rendered_file"]
        links = re.findall(r"\*\*Rendered file:\*\* \[\[([^\]]+)\]\]", documents["instructions_md"])
        assert sorted(f"{link}.md" for link in links) == sorted(notes)
        # no other stamp of that shape anywhere: the real clock did not leak in
        for key in ("instructions_md", "instructions_json"):
            assert set(re.findall(r"20\d\d-\d\d-\d\d_\d{4}_", documents[key])) == {STAMP}, key

    def test_the_rendered_notes_carry_the_source_notes(self, demo):
        _, notes = demo
        for name, text in notes.items():
            frontmatter = yaml.safe_load(text.split("---\n")[1])
            assert frontmatter["tomo"]["run_id"] == "docs-demo-instructions", name
            assert frontmatter["tomo"]["updated_at"] == GENERATED, name
            assert set(re.findall(r"20\d\d-\d\d-\d\dT\d\d:\d\d:\d\dZ", text)) == {GENERATED}, name
        bodies = "\n".join(notes.values())
        for stem in ("Starter notes", "Tomatoes on the balcony"):
            source = (VAULT_DIR / "100 Inbox" / f"{stem}.md").read_text(encoding="utf-8")
            assert source.strip().splitlines()[-1] in bodies, stem

    def test_the_set_names_its_parsed_input_and_its_upstream_document(self, instructions):
        # the base name of the parser output in the staging folder, a fixed name
        assert instructions["source_suggestions"] == "parsed-suggestions.json"
        assert instructions["tomo"]["run_id"] == "docs-demo-instructions"
        assert instructions["tomo"]["sources"] == [{"path": f"{INBOX}{STAMP}suggestions.md"}]

    def test_the_working_directory_does_not_change_the_output(self, tmp_path, monkeypatch, documents, demo):
        elsewhere = tmp_path / "instance"
        (elsewhere / "config").mkdir(parents=True)
        (elsewhere / "config" / "vault-config.yaml").write_text(
            "profile: lyt\nconcepts:\n  inbox: 'Elsewhere/'\n  atomic_note:\n    path: 'Other/'\n"
            "templates:\n  base_path: 'Nowhere/'\n  mapping:\n    map_note: 'Other MOC.md'\n",
            encoding="utf-8",
        )
        (elsewhere / "tomo-tmp" / "tag-handler-groups").mkdir(parents=True)
        # a structured document that sends every item to a note that does not exist
        poisoned = _input("suggestions-doc.json")
        for section in poisoned["sections"]:
            section["item_key"] = "Elsewhere/No such note.md"
        (elsewhere / "tomo-tmp" / "suggestions-doc.json").write_text(json.dumps(poisoned), encoding="utf-8")
        (elsewhere / "tomo-tmp" / "shared-ctx.json").write_text('{"daily_notes": {}}', encoding="utf-8")
        before = _file_states(elsewhere)
        monkeypatch.chdir(elsewhere)
        assert docs_demo.render_demo(DEMO_DIR) == (documents, demo[1])
        assert _file_states(elsewhere) == before

    def test_argv_and_the_kado_client_are_restored(self, documents):
        from lib import kado_client

        module = docs_demo.load_tomo_script("instruction-render")
        argv = sys.argv
        docs_demo.render_documents(DEMO_DIR)
        assert sys.argv is argv
        assert module.KadoClient is kado_client.KadoClient

    def test_argv_and_the_kado_client_are_restored_when_the_renderer_raises(self, monkeypatch):
        from lib import kado_client

        module = docs_demo.load_tomo_script("instruction-render")
        seen = {}

        def broken():
            seen["argv"] = list(sys.argv)
            seen["client"] = module.KadoClient
            raise RuntimeError("main is broken")

        monkeypatch.setattr(module, "main", broken)
        argv = sys.argv
        with pytest.raises(RuntimeError, match="main is broken"):
            docs_demo.render_documents(DEMO_DIR)
        assert sys.argv is argv
        assert module.KadoClient is kado_client.KadoClient
        # ... and they were in fact replaced while it ran
        assert seen["argv"][0] == "instruction-render.py" and seen["argv"] != list(argv)
        assert seen["client"] is not kado_client.KadoClient

    @pytest.mark.parametrize("exit_with,code", [(2, 2), ("usage went wrong", 1), (None, 0)])
    def test_an_argparse_exit_of_the_renderer_fails_the_build_with_its_message(
        self, monkeypatch, tmp_path, exit_with, code,
    ):
        module = docs_demo.load_tomo_script("instruction-render")

        def usage_error():
            print("MARKER: unrecognized arguments: --run-id", file=sys.stderr)
            sys.exit(exit_with)

        monkeypatch.setattr(module, "main", usage_error)
        scratch = tmp_path / "scratch"
        scratch.mkdir()
        with pytest.raises(docs_demo.DemoBuildError) as failure:
            docs_demo.stage_instruction_set(DEMO_DIR, "unused", scratch)
        message = str(failure.value)
        assert "MARKER: unrecognized arguments: --run-id" in message
        assert f"instruction-render exited {code} " in message

    def test_the_parser_and_the_renderer_get_the_pinned_arguments(self, monkeypatch, tmp_path):
        module = docs_demo.load_tomo_script("instruction-render")
        seen = {}
        real_run = docs_demo.subprocess.run

        def run(command, **kwargs):
            seen["parser"] = (list(command), kwargs.get("cwd"))
            return real_run(command, **kwargs)

        monkeypatch.setattr(docs_demo.subprocess, "run", run)

        def record():
            seen["argv"] = list(sys.argv)
            raise RuntimeError("stop here")

        monkeypatch.setattr(module, "main", record)
        scratch = tmp_path / "scratch"
        scratch.mkdir()
        with pytest.raises(RuntimeError, match="stop here"):
            docs_demo.stage_instruction_set(DEMO_DIR, "unused", scratch)
        scratch = scratch.resolve()
        assert seen["parser"] == ([
            sys.executable, str(SCRIPTS_DIR / "suggestion-parser.py"),
            "--file", str(scratch / "stage" / "suggestions.md"),
            "--suggestions-doc", str(INPUTS_DIR / "suggestions-doc.json"),
        ], scratch)
        assert seen["argv"] == [
            "instruction-render.py",
            "--suggestions", str(scratch / "stage" / "parsed-suggestions.json"),
            "--output-dir", str(scratch / "stage" / "out"),
            "--config", str(INPUTS_DIR / "vault-config.yaml"),
            "--shared-ctx", str(scratch / "absent-shared-ctx.json"),
            "--tag-handler-groups-dir", str(scratch / "absent-groups"),
            "--upstream-type", "suggestions",
            "--upstream-path", f"{INBOX}{STAMP}suggestions.md",
            "--run-id", "docs-demo-instructions",
        ]
        assert not (scratch / "absent-shared-ctx.json").exists()
        assert not (scratch / "absent-groups").exists()

    def test_nothing_is_written_outside_the_scratch_directory(self, tmp_path, monkeypatch, documents):
        temp_root = tmp_path / "temp"
        temp_root.mkdir()
        cwd = tmp_path / "cwd"
        cwd.mkdir()
        monkeypatch.setattr(tempfile, "tempdir", str(temp_root))
        monkeypatch.chdir(cwd)
        module = docs_demo.load_tomo_script("instruction-render")
        relayed: list[Path] = []
        real_relay = module.sync_notice_relay_file

        def relay(path, run_id, notices):
            relayed.append(Path(path))
            # a notice, so that the relay file really is written this time
            real_relay(path, run_id, [*notices, "a notice planted by the test"])
            assert Path(path).is_file()

        monkeypatch.setattr(module, "sync_notice_relay_file", relay)
        watched = (DEMO_DIR, SCRIPTS_DIR, LIB_DIR, TESTS_DIR / "fixtures" / "034-t6-2-instructions-golden")
        before = _file_states(*watched)
        assert docs_demo.render_documents(DEMO_DIR) == documents
        assert _file_states(*watched) == before
        assert list(cwd.iterdir()) == []
        # the renderer clears both files first and writes them at the end
        assert len(set(relayed)) == 2
        for path in relayed:
            assert path.resolve().is_relative_to(temp_root.resolve()), path
            assert path.parent.name == "stage"
        # the scratch directory itself is gone again
        assert list(temp_root.iterdir()) == []

    def test_the_scratch_directory_is_removed_when_the_build_fails(self, tmp_path, monkeypatch):
        temp_root = tmp_path / "temp"
        temp_root.mkdir()
        monkeypatch.setattr(tempfile, "tempdir", str(temp_root))
        content = _demo_copy(tmp_path)
        (content / "vault" / "100 Inbox" / "Starter notes.md").unlink()
        with pytest.raises(docs_demo.DemoBuildError):
            docs_demo.render_documents(content)
        assert list(temp_root.iterdir()) == []

    def test_no_socket_is_opened(self, monkeypatch, documents, demo):
        def refuse(*args, **kwargs):
            raise AssertionError("the demo build opened a socket")

        monkeypatch.setattr(socket, "socket", refuse)
        monkeypatch.setattr(socket, "create_connection", refuse)
        assert docs_demo.render_demo(DEMO_DIR) == (documents, demo[1])


class TestCompleteness:
    """F2-AC5: an approved item that did not come out of Pass 2 fails the build."""

    @pytest.mark.parametrize("item,stem", [("S02", "Starter notes"), ("S03", "Tomatoes on the balcony")])
    def test_a_missing_source_note_fails_the_build_and_names_the_item(self, tmp_path, item, stem):
        content = _demo_copy(tmp_path)
        docs_demo.render_documents(content)   # the copy itself builds
        (content / "vault" / "100 Inbox" / f"{stem}.md").unlink()
        with pytest.raises(docs_demo.DemoBuildError) as failure:
            docs_demo.render_documents(content)
        message = str(failure.value)
        assert item in message and f"100 Inbox/{stem}.md" in message
        other = ({"S02", "S03"} - {item}).pop()
        assert other not in message

    def test_a_missing_template_fails_the_build(self, tmp_path):
        content = _demo_copy(tmp_path)
        (content / "vault" / "Templates" / "Atomic Note.md").unlink()
        with pytest.raises(docs_demo.DemoBuildError, match="S02.*S03"):
            docs_demo.render_documents(content)

    @pytest.mark.parametrize("approved,manifest_ids,named", [
        (["S02", "S03"], ["S02"], "S03"),
        (["S02"], ["S02", "S03"], "S03"),
    ])
    def test_a_difference_between_approved_and_rendered_ids_is_named(self, approved, manifest_ids, named):
        manifest = [{"id": i} for i in manifest_ids]
        with pytest.raises(docs_demo.DemoBuildError, match=named) as failure:
            docs_demo.check_instruction_set_complete(approved, manifest, {"tomo": {}})
        assert "S02" not in str(failure.value)

    @pytest.mark.parametrize("key,record,named", [
        ("dropped_sources", {"id": "S02", "probed_path": "100 Inbox/Gone.md", "reason": "not found"}, "Gone.md"),
        ("withheld_extensions", {"id": "S03", "target_moc": "Home (MOC)", "reason": "no such MOC"}, "Home \\(MOC\\)"),
    ])
    def test_a_dropped_or_withheld_record_fails_even_with_equal_ids(self, key, record, named):
        manifest = [{"id": "S02"}, {"id": "S03"}]
        with pytest.raises(docs_demo.DemoBuildError, match=named) as failure:
            docs_demo.check_instruction_set_complete(["S02", "S03"], manifest, {"tomo": {key: [record]}})
        assert record["id"] in str(failure.value)

    def test_a_complete_set_passes(self):
        manifest = [{"id": "S03"}, {"id": "S02"}]
        docs_demo.check_instruction_set_complete(["S02", "S03"], manifest, {"tomo": {"run_id": "x"}})
        docs_demo.check_instruction_set_complete(["S02", "S03"], manifest, {"tomo": None})


class TestDemoKado:
    @pytest.fixture()
    def kado(self):
        class NotFound(Exception):
            pass

        return docs_demo.DemoKado(VAULT_DIR, NotFound), NotFound

    def test_a_note_is_read_from_the_demo_vault(self, kado):
        client, _ = kado
        note = client.read_note("Notes/Autolyse.md")
        assert note["content"] == (VAULT_DIR / "Notes" / "Autolyse.md").read_text(encoding="utf-8")

    def test_a_missing_note_raises_the_error_it_was_given(self, kado):
        client, not_found = kado
        with pytest.raises(not_found, match="Notes/No such note.md"):
            client.read_note("Notes/No such note.md")
        assert client.note_exists("Notes/Autolyse.md") is True
        assert client.note_exists("Notes/No such note.md") is False
        assert client.note_exists("Notes") is False

    def test_a_path_cannot_leave_the_vault(self, kado):
        client, not_found = kado
        assert client.note_exists("../inputs/approvals.json") is False
        with pytest.raises(not_found):
            client.read_note("../inputs/approvals.json")
        with pytest.raises(not_found):
            client.list_dir("..")

    def test_a_name_is_found_by_its_exact_stem(self, kado):
        client, _ = kado
        assert client.search_by_name("Autolyse") == [{"path": "Notes/Autolyse.md"}]
        assert client.search_by_name("Autolyse.md") == [{"path": "Notes/Autolyse.md"}]
        assert client.search_by_name("Auto") == []
        assert client.resolve_stem_to_path("Home (MOC)") == "Maps/Home (MOC).md"
        assert client.resolve_stem_to_path("No such note") is None

    def test_a_folder_is_listed_to_the_asked_depth(self, kado):
        client, not_found = kado
        direct = client.list_dir("Journal/", depth=1)
        assert direct == [
            {"path": "Journal/Daily", "name": "Daily", "type": "folder"},
            {"path": "Journal/Weekly", "name": "Weekly", "type": "folder"},
        ]
        deep = client.list_dir("Journal")
        assert {"path": "Journal/Weekly/2026-W10.md", "name": "2026-W10.md", "type": "file"} in deep
        assert len(deep) == 2 + len(DEMO_DAYS) + 2
        root = {entry["path"] for entry in client.list_dir("/", depth=1)}
        assert root == {"100 Inbox", "Journal", "Maps", "Notes", "Templates"}
        with pytest.raises(not_found, match="Path not found"):
            client.list_dir("No such folder/", depth=1)

    def test_it_has_no_way_to_write_or_to_reach_a_tool(self, kado):
        client, _ = kado
        public = sorted(name for name in dir(client) if not name.startswith("_"))
        assert public == ["list_dir", "note_exists", "read_note", "resolve_stem_to_path", "search_by_name"]
        assert not hasattr(client, "_call_tool")

    def test_the_destination_folder_is_really_listed(self, monkeypatch, documents):
        """The stand-in answers the collision check from the vault, not with an empty list."""
        listed = []
        real = docs_demo.DemoKado.list_dir

        def spy(self, path="/", **kwargs):
            entries = real(self, path, **kwargs)
            listed.append((path, len(entries)))
            return entries

        monkeypatch.setattr(docs_demo.DemoKado, "list_dir", spy)
        docs_demo.render_documents(DEMO_DIR)
        assert listed == [("Notes/", len(list((VAULT_DIR / "Notes").iterdir())))]


# ---------------------------------------------------------------------------
# T1.4 — build(): the vault, the snippet and the manifest
# (PRD F1-AC1/2/3/4, F2-AC1; SDD "Builder API", "Build manifest")
# ---------------------------------------------------------------------------

SNIPPET = REPO_ROOT / "tomo" / "config" / "snippets" / "miyo-tomo-doc.css"
MANIFEST_NAME = ".docs-demo.json"
# SDD "Document keys": where each document lies in the built vault.
DOCUMENT_PATHS = {
    "suggestions": f"{INBOX}{STAMP}suggestions.md",
    "instructions_md": f"{INBOX}{STAMP}instructions.md",
    "instructions_json": f"{INBOX}{STAMP}instructions.json",
    "review_week": f"{INBOX}{DEMO_WEEK} Review.md",
    "garden_audit": f"{INBOX}{STAMP}garden-audit.md",
    "moc_proposal": f"{INBOX}{STAMP}moc-proposal-bookbinding-moc.md",
}
BUILD_EXTRAS = {MANIFEST_NAME, ".obsidian/appearance.json", ".obsidian/snippets/miyo-tomo-doc.css"}


@pytest.fixture
def temp_root():
    """A fresh folder under the system temp directory, wherever pytest keeps its own."""
    root = Path(tempfile.mkdtemp(prefix="docs-demo-test-"))
    yield root
    shutil.rmtree(root, ignore_errors=True)


@pytest.fixture(scope="module")
def built():
    """(vault folder, returned manifest) of one build."""
    root = Path(tempfile.mkdtemp(prefix="docs-demo-test-"))
    out = root / "Tomo-Demo"
    manifest = docs_demo.build(out)
    yield out, manifest
    shutil.rmtree(root, ignore_errors=True)


def _files(root: Path) -> set[str]:
    return {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}


NEVER_BUILT = "docs-demo-never-built"
UNSAFE_OUTS = {
    "repo": REPO_ROOT / NEVER_BUILT,
    "instance": REPO_ROOT / "tomo-instance" / NEVER_BUILT,
    "tests": TESTS_DIR / NEVER_BUILT,
    "home": Path.home() / NEVER_BUILT,
    "dot-dot-out-of-temp": Path(tempfile.gettempdir(), "..", NEVER_BUILT),
}


# An out in the repo breaks two rules at once; either refusal is the right one.
REFUSED_PLACE = "system temp directory|repository"


class TestBuildRefusesAnUnsafeOut:
    """F1-AC2: only an empty or absent folder under the system temp directory."""

    @pytest.fixture(autouse=True)
    def _no_vault_is_left_where_it_must_not_be(self):
        """A guard that regressed would build a vault in the repo or the home
        folder; the failing test must not leave it there for the next run."""
        absent = [out for out in UNSAFE_OUTS.values() if not out.exists()]
        yield
        for out in absent:
            shutil.rmtree(out, ignore_errors=True)

    @pytest.mark.parametrize("out", list(UNSAFE_OUTS.values()), ids=list(UNSAFE_OUTS))
    def test_an_out_outside_the_temp_directory(self, out):
        assert not out.exists()
        with pytest.raises(docs_demo.DemoBuildError, match=REFUSED_PLACE):
            docs_demo.build(out)
        assert not out.exists()

    def test_the_temp_directory_itself(self):
        before = set(os.listdir(tempfile.gettempdir()))
        with pytest.raises(docs_demo.DemoBuildError):
            docs_demo.build(Path(tempfile.gettempdir()))
        assert set(os.listdir(tempfile.gettempdir())) == before

    def test_a_link_in_the_temp_directory_that_leads_into_the_repo(self, temp_root):
        (temp_root / "link").symlink_to(TESTS_DIR, target_is_directory=True)
        out = temp_root / "link" / NEVER_BUILT
        with pytest.raises(docs_demo.DemoBuildError, match=REFUSED_PLACE):
            docs_demo.build(out)
        assert not UNSAFE_OUTS["tests"].exists()

    def test_a_temp_directory_that_lies_inside_the_repo(self, monkeypatch):
        monkeypatch.setattr(docs_demo.tempfile, "gettempdir", lambda: str(TESTS_DIR))
        out = UNSAFE_OUTS["tests"]
        with pytest.raises(docs_demo.DemoBuildError, match="repository"):
            docs_demo.build(out)
        assert not out.exists()

    def test_an_out_that_exists_and_is_not_empty(self, temp_root):
        (temp_root / "kept.md").write_text("mine\n", encoding="utf-8")
        with pytest.raises(docs_demo.DemoBuildError, match="not empty"):
            docs_demo.build(temp_root)
        assert _files(temp_root) == {"kept.md"}
        assert (temp_root / "kept.md").read_text(encoding="utf-8") == "mine\n"

    def test_an_out_that_is_a_file(self, temp_root):
        out = temp_root / "a-file"
        out.write_text("mine\n", encoding="utf-8")
        with pytest.raises(docs_demo.DemoBuildError):
            docs_demo.build(out)
        assert out.read_text(encoding="utf-8") == "mine\n"

    def test_an_out_filled_between_the_check_and_the_copy(self, temp_root, monkeypatch):
        """The out is looked at again right before the copy: rendering takes its time."""
        out = temp_root / "Tomo-Demo"
        real_render = docs_demo._render_all

        def render_while_someone_fills_the_out(content_dir):
            rendered = real_render(content_dir)
            out.mkdir()
            (out / "kept.md").write_text("mine\n", encoding="utf-8")
            return rendered

        monkeypatch.setattr(docs_demo, "_render_all", render_while_someone_fills_the_out)
        with pytest.raises(docs_demo.DemoBuildError, match="not empty"):
            docs_demo.build(out)
        assert _files(out) == {"kept.md"}
        assert (out / "kept.md").read_text(encoding="utf-8") == "mine\n"

    def test_an_empty_out_is_built_into(self, temp_root):
        manifest = docs_demo.build(temp_root)
        assert json.loads((temp_root / MANIFEST_NAME).read_text(encoding="utf-8")) == manifest


class TestBuild:
    def test_the_manifest_lists_the_six_keys_at_their_paths(self, built):
        out, manifest = built
        assert manifest == {"version": 1, "documents": DOCUMENT_PATHS}
        assert list(manifest["documents"]) == DOCUMENT_KEYS
        assert json.loads((out / MANIFEST_NAME).read_text(encoding="utf-8")) == manifest

    def test_every_document_is_written_as_rendered(self, built, demo):
        out, manifest = built
        documents, _notes = demo
        for key in DOCUMENT_KEYS:
            written = (out / manifest["documents"][key]).read_bytes()
            assert written == documents[key].encode("utf-8"), key

    def test_the_rendered_notes_lie_in_the_inbox(self, built, demo):
        out, _manifest = built
        _documents, notes = demo
        assert len(notes) == 2
        for name, text in notes.items():
            assert (out / INBOX / name).read_bytes() == text.encode("utf-8"), name

    def test_the_demo_vault_is_copied_unchanged(self, built):
        out, _manifest = built
        for path in _vault_files():
            relative = path.relative_to(VAULT_DIR)
            assert (out / relative).read_bytes() == path.read_bytes(), relative

    def test_nothing_else_reaches_the_vault(self, built, demo):
        """No relay file, parser output or staging manifest (SDD "Instruction-set staging")."""
        out, manifest = built
        expected = _vault_paths() | set(manifest["documents"].values()) | BUILD_EXTRAS
        expected |= {f"{INBOX}{name}" for name in demo[1]}
        assert _files(out) == expected

    def test_the_snippet_is_copied_and_switched_on(self, built):
        """F1-AC3."""
        out, _manifest = built
        assert (out / ".obsidian" / "snippets" / SNIPPET.name).read_bytes() == SNIPPET.read_bytes()
        appearance = json.loads((out / ".obsidian" / "appearance.json").read_text(encoding="utf-8"))
        assert appearance["enabledCssSnippets"] == [SNIPPET.stem]

    def test_every_link_and_action_target_resolves(self, built, instructions):
        """F1-AC1: what the documents link to and act on is in the built vault."""
        out, manifest = built
        created = created_stems(instructions)
        assert created == {"Feeding ratio for a rye starter", "Pinching out tomato side shoots"}
        texts = {k: (out / p).read_text(encoding="utf-8") for k, p in manifest["documents"].items()}
        # the check has something to resolve in every document, of every kind
        for key, text in texts.items():
            assert WIKILINK.search(text), f"{key} holds no link"
        assert f"[[{STAMP}feeding-ratio-for-a-rye-starter]]" in texts["instructions_md"]
        assert "[[Notes/]]" in texts["suggestions"] and (out / "Notes").is_dir()
        assert "[[]]" in texts["garden_audit"]
        assert any(f"[[{stem}]]" in texts["instructions_md"] for stem in created)
        assert not any((out / "Notes" / f"{stem}.md").exists() for stem in created)

        assert wikilink_problems(out, created) == []
        assert action_target_problems(out, instructions) == []

    def test_a_link_to_a_note_the_set_creates_is_only_excused_by_name(self, built):
        out, manifest = built
        problems = wikilink_problems(out)
        assert problems and all(manifest["documents"]["instructions_md"] in p
                                or manifest["documents"]["instructions_json"] in p for p in problems)

    def test_without_the_rendered_notes_the_links_do_not_resolve(self, monkeypatch, temp_root, instructions):
        """RED by plant for F1-AC1: a build that drops the copy of the rendered notes."""
        monkeypatch.setattr(docs_demo, "_write_rendered_notes", lambda inbox, notes: None)
        out = temp_root / "Tomo-Demo"
        manifest = docs_demo.build(out)
        md = manifest["documents"]["instructions_md"]
        assert wikilink_problems(out, created_stems(instructions)) == [
            f"{md}: [[{STAMP}feeding-ratio-for-a-rye-starter]]",
            f"{md}: [[{STAMP}pinching-out-tomato-side-shoots]]",
        ]
        assert action_target_problems(out, instructions) == [
            f"I01 source: {INBOX}{STAMP}feeding-ratio-for-a-rye-starter.md",
            f"I02 source: {INBOX}{STAMP}pinching-out-tomato-side-shoots.md",
        ]

    def test_a_missing_folder_or_moc_is_found(self, built, instructions, temp_root):
        vault = temp_root / "copy"
        shutil.copytree(built[0], vault)
        shutil.rmtree(vault / "Notes")
        (vault / "Maps" / "Sourdough (MOC).md").unlink()
        links = wikilink_problems(vault, created_stems(instructions))
        assert f"{DOCUMENT_PATHS['suggestions']}: [[Notes/]]" in links
        targets = action_target_problems(vault, instructions)
        assert "I03 target_moc_path: Maps/Sourdough (MOC).md" in targets
        assert "I03 target_moc: Sourdough (MOC)" in targets
        assert "I01 parent_mocs: Sourdough (MOC)" in targets

    def test_a_built_vault_has_no_personal_data(self, built):
        """F1-AC4 over a built vault, the manifest and the Obsidian settings included."""
        out, _manifest = built
        assert privacy_problems(out, getpass.getuser()) == []
        for name in (MANIFEST_NAME, ".obsidian/appearance.json"):
            text = (out / name).read_text(encoding="utf-8")
            assert str(out) not in text and tempfile.gettempdir() not in text, name

    def test_the_privacy_scan_reads_a_built_vault(self, built, temp_root):
        vault = temp_root / "copy"
        shutil.copytree(built[0], vault)
        (vault / ".obsidian" / "appearance.json").write_text('{"p": "/Users/someone/x"}', encoding="utf-8")
        assert privacy_problems(vault, "nobody-at-all") == [
            ".obsidian/appearance.json: holds the absolute path '/Users/someone/x'"
        ]

    def test_build_writes_only_under_out(self, temp_root, monkeypatch):
        """F1-AC2: the content, the repo's script folders and the working directory stay as they were."""
        cwd = temp_root / "cwd"
        cwd.mkdir()
        monkeypatch.chdir(cwd)
        watched = (DEMO_DIR, LIB_DIR, SNIPPET.parent, TESTS_DIR / "fixtures" / "048-docs-shots")
        before = _file_states(*watched)
        scratches = []
        real_scratch = tempfile.TemporaryDirectory

        def scratch(*args, **kwargs):
            scratches.append(real_scratch(*args, **kwargs))
            return scratches[-1]

        monkeypatch.setattr(docs_demo.tempfile, "TemporaryDirectory", scratch)
        docs_demo.build(temp_root / "Tomo-Demo")
        assert _file_states(*watched) == before
        assert list(cwd.iterdir()) == []
        # its own scratch directory is gone again
        assert len(scratches) == 1 and not Path(scratches[0].name).exists()
        assert {p.name for p in temp_root.iterdir()} == {"cwd", "Tomo-Demo"}


class TestCli:
    def test_build_exits_0_and_writes_the_manifest(self, temp_root, capsys):
        out = temp_root / "Tomo-Demo"
        assert docs_demo.main(["build", "--out", str(out)]) == 0
        assert json.loads((out / MANIFEST_NAME).read_text(encoding="utf-8"))["documents"] == DOCUMENT_PATHS
        assert capsys.readouterr().err == ""

    def test_a_render_error_exits_1_with_the_message_and_builds_nothing(self, monkeypatch, temp_root, capsys):
        """The error is injected in-process: Tomo's review renderer is made to raise."""
        from lib import review_doc

        def broken(*args, **kwargs):
            raise RuntimeError("render_document is broken")

        monkeypatch.setattr(review_doc, "render_document", broken)
        out = temp_root / "Tomo-Demo"
        assert docs_demo.main(["build", "--out", str(out)]) == 1
        captured = capsys.readouterr()
        assert "render_document is broken" in captured.err
        assert captured.out == ""
        assert not out.exists()

    def test_a_completeness_error_exits_1_with_the_message(self, monkeypatch, temp_root, capsys):
        def incomplete(*args, **kwargs):
            raise docs_demo.DemoBuildError("the instruction set is incomplete: approved but not rendered: S01")

        monkeypatch.setattr(docs_demo, "check_instruction_set_complete", incomplete)
        out = temp_root / "Tomo-Demo"
        assert docs_demo.main(["build", "--out", str(out)]) == 1
        assert "approved but not rendered: S01" in capsys.readouterr().err
        assert not out.exists()

    def test_the_command_the_harness_runs(self, temp_root):
        """SDD "Integration Points": a child process, exit 0 and the manifest file."""
        out = temp_root / "Tomo-Demo"
        done = subprocess.run(
            [sys.executable, str(LIB_DIR / "docs_demo.py"), "build", "--out", str(out)],
            cwd=temp_root, capture_output=True, text=True,
        )
        assert (done.returncode, done.stderr) == (0, "")
        assert json.loads((out / MANIFEST_NAME).read_text(encoding="utf-8"))["documents"] == DOCUMENT_PATHS

    def test_the_command_refuses_an_out_in_the_repo_with_exit_1(self):
        out = UNSAFE_OUTS["repo"]
        done = subprocess.run(
            [sys.executable, str(LIB_DIR / "docs_demo.py"), "build", "--out", str(out)],
            capture_output=True, text=True,
        )
        assert done.returncode == 1
        assert re.search(REFUSED_PLACE, done.stderr) and "Traceback" not in done.stderr
        assert not out.exists()
    def test_refresh_exits_0_and_prints_the_changed_keys(self, refresh_target, capsys):
        assert docs_demo.main(["refresh"]) == 0
        first = capsys.readouterr()
        assert (first.out.splitlines(), first.err) == (DOCUMENT_KEYS, "")
        assert _files(refresh_target) == set(EXPECTED_NAMES.values())
        assert docs_demo.main(["refresh"]) == 0
        second = capsys.readouterr()
        assert (second.out, second.err) == ("no document changed\n", "")

    def test_a_render_error_in_refresh_exits_1_and_writes_nothing(self, monkeypatch, refresh_target, capsys):
        from lib import review_doc

        def broken(*args, **kwargs):
            raise RuntimeError("render_document is broken")

        monkeypatch.setattr(review_doc, "render_document", broken)
        assert docs_demo.main(["refresh"]) == 1
        captured = capsys.readouterr()
        assert "render_document is broken" in captured.err and captured.out == ""
        assert not refresh_target.exists()


# ---------------------------------------------------------------------------
# T1.5 — drift check, clock check and refresh (PRD F5-AC1/2/3, SDD ADR-3)
# ---------------------------------------------------------------------------

EXPECTED_DIR = TESTS_DIR / "fixtures" / "048-docs-shots" / "expected"
# One file per document key: `<key>.md`, the JSON half of the pair as `.json`.
EXPECTED_NAMES = {key: f"{key}.md" for key in DOCUMENT_KEYS}
EXPECTED_NAMES["instructions_json"] = "instructions_json.json"
REFRESH_COMMAND = "./venv/bin/python scripts/lib/docs_demo.py refresh"
ZONES = ("UTC", "Pacific/Kiritimati")   # fourteen hours apart: another calendar date most of the day
A_DATE = re.compile(r"20\d\d-\d\d-\d\d")


@pytest.fixture
def no_sockets(monkeypatch):
    """F5-AC3: a check that needs the network fails instead of reaching it."""
    def refuse(*args, **kwargs):
        raise AssertionError("the demo build opened a socket")

    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)


@pytest.fixture
def refresh_target(tmp_path, monkeypatch) -> Path:
    """Where `refresh` writes in a test: a folder that is not there yet, never the real fixture."""
    target = tmp_path / "fixtures" / "expected"
    monkeypatch.setattr(docs_demo, "EXPECTED_DIR", target)
    return target


def test_the_socket_guard_bites(no_sockets):
    with pytest.raises(AssertionError, match="opened a socket"):
        socket.socket()
    with pytest.raises(AssertionError, match="opened a socket"):
        socket.create_connection(("127.0.0.1", 9))


SHOTS_FILE = REPO_ROOT / "scripts" / "docs-shots" / "shots.json"
IMAGES_DIR = REPO_ROOT / "docs" / "images"
SHOT_FIELDS = ("document", "file", "name", "page", "region", "view")
# A view and the one region it is captured in.
VIEW_REGIONS = {"note": "note-content", "hashi-preview": "modal"}


def load_shots() -> list[dict]:
    """The pictures of the registry, in its order."""
    return json.loads(SHOTS_FILE.read_text(encoding="utf-8"))["shots"]


def registry_problems(shots: list[dict], root: Path) -> list[str]:
    """What is wrong with the registry entries, checked against the repository at `root` (F5-AC4)."""
    if not shots:
        return ["the registry holds no pictures"]
    problems, names, files = [], set(), set()
    for shot in shots:
        name = shot.get("name", "?")
        if tuple(sorted(shot)) != SHOT_FIELDS:
            problems.append(f"{name}: fields are not exactly {', '.join(SHOT_FIELDS)}")
            continue
        if name in names:
            problems.append(f"{name}: the name is registered twice")
        names.add(name)
        if shot["document"] not in DOCUMENT_KEYS:
            problems.append(f"{name}: document {shot['document']!r} is not a document key")
        if not (root / shot["page"]).is_file():
            problems.append(f"{name}: page {shot['page']} does not exist")
        file = Path(shot["file"])
        if file.parent.as_posix() != "docs/images" or file.suffix != ".png":
            problems.append(f"{name}: file {shot['file']} is not a PNG directly under docs/images/")
        elif shot["file"] in files:
            problems.append(f"{name}: file {shot['file']} is registered twice")
        files.add(shot["file"])
        view, region = shot["view"], shot["region"]
        if view not in VIEW_REGIONS:
            problems.append(f"{name}: view {view!r} is not one of {', '.join(VIEW_REGIONS)}")
        elif region not in VIEW_REGIONS.values():
            problems.append(f"{name}: region {region!r} is not one of {', '.join(VIEW_REGIONS.values())}")
        elif region != VIEW_REGIONS[view]:
            problems.append(f"{name}: view {view!r} goes with region {VIEW_REGIONS[view]!r}, not {region!r}")
    return problems


def unregistered_pictures(images_dir: Path, shots: list[dict], root: Path) -> list[str]:
    """Every PNG under `images_dir` that no registry entry names, as a path from `root`.
    A folder that is not there holds no pictures."""
    registered = {shot["file"] for shot in shots}
    found = (p.relative_to(root).as_posix() for p in images_dir.rglob("*") if p.is_file() and p.suffix.lower() == ".png")
    return sorted(path for path in found if path not in registered)


def pictures_of(key: str, shots: list[dict]) -> str:
    """The names of the pictures taken from document `key`, for a message."""
    return ", ".join(shot["name"] for shot in shots if shot["document"] == key) or "none"


def drift_problem(key: str, rendered: str, expected_dir: Path, shots: list[dict] | None = None) -> str | None:
    """None when `rendered` is `expected/<key>` byte for byte, else the F5-AC1 message:
    the document key, the registry pictures taken from it and the refresh command."""
    name = EXPECTED_NAMES[key]
    path = expected_dir / name
    pictures = f"pictures taken from it: {pictures_of(key, load_shots() if shots is None else shots)}"
    if not path.is_file():
        return f"{key}: expected/{name} is missing; {pictures}; write it with `{REFRESH_COMMAND}`"
    expected, actual = path.read_bytes(), rendered.encode("utf-8")
    if expected == actual:
        return None
    pairs = zip(expected.splitlines(), actual.splitlines())
    line = next((n for n, (old, new) in enumerate(pairs, 1) if old != new), None)
    where = f"first at line {line}" if line else "in length or line endings only"
    return (
        f"{key}: the rendered document differs from expected/{name} ({where}); {pictures}; "
        f"if the change is meant, run `{REFRESH_COMMAND}`"
    )


@pytest.mark.parametrize("key", DOCUMENT_KEYS)
def test_demo_documents_match_expected(key, no_sockets):
    """F5-AC1: every document, byte for byte, no masking."""
    problem = drift_problem(key, docs_demo.render_documents(DEMO_DIR)[key], EXPECTED_DIR)
    assert problem is None, problem


def test_expected_holds_one_file_per_document_key():
    assert _files(EXPECTED_DIR) == set(EXPECTED_NAMES.values())
    assert docs_demo.EXPECTED_DIR == EXPECTED_DIR
    assert {key: docs_demo.expected_name(key) for key in DOCUMENT_KEYS} == EXPECTED_NAMES


def test_expected_documents_have_no_personal_data():
    """PRD F1-AC4 over `expected/`: it is public repository content."""
    assert _files(EXPECTED_DIR), f"no expected documents under {EXPECTED_DIR}"
    assert privacy_problems(EXPECTED_DIR, getpass.getuser()) == []


class TestDriftMessage:
    # Written out, not read from the registry: the message must name these.
    PICTURES = {
        "suggestions": "inbox-suggestions",
        "instructions_md": "inbox-instructions, inbox-hashi-preview",
        "instructions_json": "none",
        "review_week": "review-document",
        "garden_audit": "garden-audit-report",
        "moc_proposal": "moc-propose-proposal",
    }

    @pytest.mark.parametrize("key", DOCUMENT_KEYS)
    def test_one_edited_line_fails_with_the_key_and_the_refresh_command(self, key, refresh_target, documents):
        docs_demo.refresh()
        path = refresh_target / EXPECTED_NAMES[key]
        lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
        lines[2] = "an edited line\n"
        path.write_text("".join(lines), encoding="utf-8")
        problems = {k: drift_problem(k, documents[k], refresh_target) for k in DOCUMENT_KEYS}
        assert problems.pop(key) == (
            f"{key}: the rendered document differs from expected/{EXPECTED_NAMES[key]} (first at line 3); "
            f"pictures taken from it: {self.PICTURES[key]}; "
            f"if the change is meant, run `./venv/bin/python scripts/lib/docs_demo.py refresh`"
        )
        assert set(problems.values()) == {None}

    def test_an_edit_to_the_review_names_the_review_picture(self, refresh_target, documents):
        docs_demo.refresh()
        path = refresh_target / EXPECTED_NAMES["review_week"]
        path.write_text(path.read_text(encoding="utf-8").replace("Review", "Rückblick", 1), encoding="utf-8")
        problem = drift_problem("review_week", documents["review_week"], refresh_target)
        assert problem and "pictures taken from it: review-document;" in problem

    def test_a_missing_expected_file_names_the_pictures_too(self, refresh_target, documents):
        docs_demo.refresh()
        (refresh_target / EXPECTED_NAMES["instructions_md"]).unlink()
        problem = drift_problem("instructions_md", documents["instructions_md"], refresh_target)
        assert problem and "pictures taken from it: inbox-instructions, inbox-hashi-preview;" in problem

    def test_the_pictures_come_from_the_registry_given(self, refresh_target, documents):
        docs_demo.refresh()
        (refresh_target / EXPECTED_NAMES["garden_audit"]).unlink()
        shots = [{"name": "other", "document": "garden_audit"}, {"name": "unrelated", "document": "suggestions"}]
        problem = drift_problem("garden_audit", documents["garden_audit"], refresh_target, shots)
        assert problem and "pictures taken from it: other;" in problem

    def test_a_single_changed_byte_at_the_end_fails(self, refresh_target, documents):
        docs_demo.refresh()
        path = refresh_target / EXPECTED_NAMES["review_week"]
        path.write_bytes(path.read_bytes() + b"\n")
        problem = drift_problem("review_week", documents["review_week"], refresh_target)
        assert problem and "in length or line endings only" in problem and REFRESH_COMMAND in problem

    def test_a_missing_expected_file_fails_with_the_key_and_the_refresh_command(self, refresh_target, documents):
        docs_demo.refresh()
        (refresh_target / EXPECTED_NAMES["garden_audit"]).unlink()
        problem = drift_problem("garden_audit", documents["garden_audit"], refresh_target)
        assert problem and problem.startswith("garden_audit: ") and REFRESH_COMMAND in problem


class TestRefresh:
    def test_the_first_refresh_writes_one_file_per_key_and_names_every_key(self, refresh_target, documents):
        assert docs_demo.refresh() == DOCUMENT_KEYS
        assert _files(refresh_target) == set(EXPECTED_NAMES.values())
        for key, name in EXPECTED_NAMES.items():
            assert (refresh_target / name).read_bytes() == documents[key].encode("utf-8"), key

    def test_a_second_refresh_changes_nothing(self, refresh_target):
        docs_demo.refresh()
        before = _file_states(refresh_target)
        assert docs_demo.refresh() == []
        assert _file_states(refresh_target) == before

    def test_only_a_changed_or_missing_document_is_rewritten_and_named(self, refresh_target, documents):
        docs_demo.refresh()
        (refresh_target / EXPECTED_NAMES["suggestions"]).write_text("stale\n", encoding="utf-8")
        (refresh_target / EXPECTED_NAMES["moc_proposal"]).unlink()
        before = _file_states(refresh_target)
        assert docs_demo.refresh() == ["suggestions", "moc_proposal"]
        after = _file_states(refresh_target)
        untouched = [refresh_target / EXPECTED_NAMES[k] for k in DOCUMENT_KEYS if k not in ("suggestions", "moc_proposal")]
        assert len(untouched) == 4 and all(after[str(p)] == before[str(p)] for p in untouched)
        for key in ("suggestions", "moc_proposal"):
            assert (refresh_target / EXPECTED_NAMES[key]).read_bytes() == documents[key].encode("utf-8")

    def test_a_refresh_in_a_test_leaves_the_real_fixture_alone(self, refresh_target):
        before = _file_states(EXPECTED_DIR)
        assert docs_demo.refresh() == DOCUMENT_KEYS
        assert _file_states(EXPECTED_DIR) == before

    def test_no_socket_is_opened(self, refresh_target, no_sockets):
        assert docs_demo.refresh() == DOCUMENT_KEYS


# --- the clock check --------------------------------------------------------

def _real_days() -> set[str]:
    """Today's real date in both zones of the check."""
    import zoneinfo

    return {datetime.datetime.now(zoneinfo.ZoneInfo(zone)).strftime("%Y-%m-%d") for zone in ZONES}


def _demo_days() -> set[str]:
    """Every date the demo itself holds: on such a day a real date cannot be told from a demo date."""
    days = {STAMP[:10]}
    for path in DEMO_DIR.rglob("*"):
        if path.is_file():
            relative = path.relative_to(DEMO_DIR).as_posix()
            days.update(A_DATE.findall(relative + "\n" + path.read_bytes().decode("utf-8", errors="replace")))
    return days


def real_clock_marks(name: str, text: str, days: set[str]) -> list[str]:
    """`<name>: holds ...` for each real date in `text`, as a file-name prefix where it is one."""
    marks = []
    for day in sorted(days):
        if prefix := re.search(re.escape(day) + r"_\d{4}_", text):
            marks.append(f"{name}: holds the real file-name prefix {prefix.group(0)}")
        elif day in text:
            marks.append(f"{name}: holds the real date {day}")
    return marks


def clock_problems(root: Path) -> list[str]:
    """What shows that a render follows the real clock or the host time zone (F5-AC2).

    Renders in both zones and builds one vault in the zone that is not UTC, then
    looks for a difference between the zones and for today's real date in the
    documents and in every file of the vault, file names included.
    """
    days = _real_days()
    renders = {}
    vault = root / "Tomo-Demo"
    tz_before = os.environ.get("TZ")
    try:
        for zone in ZONES:
            os.environ["TZ"] = zone
            time.tzset()
            renders[zone] = docs_demo.render_demo(DEMO_DIR)
        manifest = docs_demo.build(vault)
    finally:
        if tz_before is None:
            os.environ.pop("TZ", None)
        else:
            os.environ["TZ"] = tz_before
        time.tzset()
    days = (days | _real_days()) - _demo_days()   # read twice: the run may cross midnight
    if not days:
        pytest.skip("today's date is a date of the demo itself: a real date cannot be told from a demo date")
    (here_documents, here_notes), (far_documents, far_notes) = (renders[zone] for zone in ZONES)
    between = " and ".join(f"TZ={zone}" for zone in ZONES)
    problems = [f"{key}: differs between {between}" for key in DOCUMENT_KEYS if here_documents[key] != far_documents[key]]
    if here_notes != far_notes:
        problems.append(f"rendered notes: differ between {between}")
    for documents_ in (here_documents, far_documents):
        for key in DOCUMENT_KEYS:
            problems.extend(m for m in real_clock_marks(key, documents_[key], days) if m not in problems)
    document_paths = set(manifest["documents"].values())
    for path in sorted(p for p in vault.rglob("*") if p.is_file()):
        relative = path.relative_to(vault).as_posix()
        if relative not in document_paths:
            text = relative + "\n" + path.read_bytes().decode("utf-8", errors="replace")
            problems.extend(real_clock_marks(relative, text, days))
    return problems


def test_renders_ignore_the_real_clock(temp_root, no_sockets):
    """F5-AC2: the same bytes in two zones on two calendar dates, and no real date anywhere."""
    assert clock_problems(temp_root) == []


def test_the_clock_check_scans_the_vault_and_names_the_prefix():
    days = {"2031-05-06"}
    assert real_clock_marks("a.md", "created: 2031-05-06 10:00\n", days) == ["a.md: holds the real date 2031-05-06"]
    assert real_clock_marks("b.md", "[[2031-05-06_1000_note]]\n", days) == [
        "b.md: holds the real file-name prefix 2031-05-06_1000_"
    ]
    assert real_clock_marks("c.md", "2026-03-09_0930_note and 2031-05-07\n", days) == []


# One case per patch of `frozen_clock()`: (the helper that sets it, the name it
# is set under, what the clock check must then report). Each report is a tuple:
# first the mark in a document, then the mark only the built vault or the
# rendered notes can give, so neither half of the check can go unnoticed.
A_REAL_DAY = r"\d{4}-\d\d-\d\d"
CLOCK_PATCHES = {
    "doc_frontmatter._utc_now": ("patched_attribute", "_utc_now", (
        r"^review_week: holds the real date ",
        # the name carries the demo stamp, so the date is found inside the rendered note
        rf"^{INBOX}{STAMP}[^/]+\.md: holds the real date {A_REAL_DAY}$",
    )),
    "instruction-render datetime": ("patched_attribute", "datetime", (
        r"^instructions_md: holds the real file-name prefix ",
        # a rendered note NAMED with the real prefix, reported with that very prefix
        rf"^{INBOX}({A_REAL_DAY}_\d{{4}}_)[^/]+\.md: holds the real file-name prefix \1$",
        rf"^{re.escape(MANIFEST_NAME)}: holds the real file-name prefix {A_REAL_DAY}_\d{{4}}_$",
    )),
    "suggestions-reducer time": ("patched_attribute", "time", (
        r"^moc_proposal: holds the real ",
        rf"^{re.escape(MANIFEST_NAME)}: holds the real file-name prefix {A_REAL_DAY}_\d{{4}}_$",
    )),
    "TZ pin": ("_env", "TZ", (
        r"^instructions_md: differs between TZ=UTC and TZ=Pacific/Kiritimati$",
        r"^rendered notes: differ between TZ=UTC and TZ=Pacific/Kiritimati$",
    )),
}


@pytest.mark.parametrize("helper,skipped,reported", list(CLOCK_PATCHES.values()), ids=list(CLOCK_PATCHES))
def test_a_frozen_clock_without_one_of_its_patches_fails_the_clock_check(
    monkeypatch, temp_root, no_sockets, helper, skipped, reported,
):
    """The planted failure of F5-AC2: each of the four patches is needed, and seen when it is gone."""
    import contextlib

    import docs_demo_clock

    real, calls = getattr(docs_demo_clock, helper), []

    def without_one(*args):
        name = args[-2]   # (owner, name, value) for an attribute, (name, value) for the environment
        calls.append(name)
        return contextlib.nullcontext() if name == skipped else real(*args)

    monkeypatch.setattr(docs_demo_clock, helper, without_one)
    problems = clock_problems(temp_root)
    assert skipped in calls
    for pattern in reported:
        assert [p for p in problems if re.search(pattern, p)], f"no problem matches {pattern}: {problems}"


# ---------------------------------------------------------------------------
# T2.1 — the picture registry (PRD F5-AC4, registry part of F3-AC4)
# ---------------------------------------------------------------------------

A_SHOT = {
    "name": "a", "file": "docs/images/a.png", "page": "docs/workflows/inbox.md",
    "document": "suggestions", "view": "note", "region": "note-content",
}


def _png(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x89PNG\r\n\x1a\n")
    return path


def test_registry_is_complete():
    """F5-AC4: every picture names its document and its docs page, and no PNG in docs/images/ is unregistered."""
    shots = load_shots()
    assert [shot["name"] for shot in shots] == [
        "inbox-suggestions", "inbox-instructions", "inbox-hashi-preview",
        "review-document", "garden-audit-report", "moc-propose-proposal",
    ]
    assert registry_problems(shots, REPO_ROOT) == []
    assert unregistered_pictures(IMAGES_DIR, shots, REPO_ROOT) == []
    # The JSON half of the instruction set is the only document without a picture.
    assert set(DOCUMENT_KEYS) - {shot["document"] for shot in shots} == {"instructions_json"}
    preview = [shot for shot in shots if shot["view"] == "hashi-preview"]
    assert [(shot["name"], shot["document"], shot["region"]) for shot in preview] == [
        ("inbox-hashi-preview", "instructions_md", "modal"),
    ]


def test_the_registry_file_is_version_1_with_nothing_but_the_pictures():
    registry = json.loads(SHOTS_FILE.read_text(encoding="utf-8"))
    assert set(registry) == {"version", "shots"} and registry["version"] == 1
    assert load_shots() == registry["shots"]


class TestRegistryProblems:
    def test_a_well_formed_entry_has_none(self):
        assert registry_problems([A_SHOT], REPO_ROOT) == []

    @pytest.mark.parametrize("change, problem", [
        ({"document": "review_month"}, "a: document 'review_month' is not a document key"),
        ({"page": "docs/workflows/absent.md"}, "a: page docs/workflows/absent.md does not exist"),
        ({"page": "docs/workflows"}, "a: page docs/workflows does not exist"),
        ({"file": "docs/a.png"}, "a: file docs/a.png is not a PNG directly under docs/images/"),
        ({"file": "docs/images/../a.png"}, "a: file docs/images/../a.png is not a PNG directly under docs/images/"),
        ({"file": "docs/images/sub/a.png"}, "a: file docs/images/sub/a.png is not a PNG directly under docs/images/"),
        ({"file": "docs/images/a.jpg"}, "a: file docs/images/a.jpg is not a PNG directly under docs/images/"),
        ({"view": "editor"}, "a: view 'editor' is not one of note, hashi-preview"),
        ({"region": "window"}, "a: region 'window' is not one of note-content, modal"),
        ({"view": "hashi-preview"}, "a: view 'hashi-preview' goes with region 'modal', not 'note-content'"),
        ({"region": "modal"}, "a: view 'note' goes with region 'note-content', not 'modal'"),
        ({"extra": 1}, "a: fields are not exactly document, file, name, page, region, view"),
    ])
    def test_one_broken_field_is_named(self, change, problem):
        assert registry_problems([{**A_SHOT, **change}], REPO_ROOT) == [problem]

    def test_a_missing_field_is_named_and_nothing_else_is_checked(self):
        shot = {k: v for k, v in A_SHOT.items() if k != "page"}
        assert registry_problems([shot], REPO_ROOT) == ["a: fields are not exactly document, file, name, page, region, view"]

    def test_a_repeated_name_and_a_repeated_file_are_named(self):
        other = {**A_SHOT, "name": "b"}
        assert registry_problems([A_SHOT, dict(A_SHOT)], REPO_ROOT) == [
            "a: the name is registered twice", "a: file docs/images/a.png is registered twice",
        ]
        assert registry_problems([A_SHOT, other], REPO_ROOT) == ["b: file docs/images/a.png is registered twice"]

    def test_an_empty_registry_is_a_problem(self):
        assert registry_problems([], REPO_ROOT) == ["the registry holds no pictures"]


class TestUnregisteredPictures:
    def test_an_absent_folder_has_none(self, tmp_path):
        assert unregistered_pictures(tmp_path / "docs" / "images", [A_SHOT], tmp_path) == []

    def test_registered_pictures_and_other_files_pass(self, tmp_path):
        images = tmp_path / "docs" / "images"
        _png(images / "a.png")
        (images / "notes.txt").write_text("not a picture\n", encoding="utf-8")
        assert unregistered_pictures(images, [A_SHOT], tmp_path) == []

    def test_an_unregistered_png_in_a_copy_is_named(self, tmp_path):
        """The RED case of F5-AC4: a copy of the real state plus one PNG nobody registered."""
        shots = load_shots()
        images = tmp_path / "docs" / "images"
        if IMAGES_DIR.is_dir():
            shutil.copytree(IMAGES_DIR, images)
        for shot in shots:
            _png(tmp_path / shot["file"])
        assert unregistered_pictures(images, shots, tmp_path) == []
        _png(images / "stray.png")
        _png(images / "old" / "Upper.PNG")
        assert unregistered_pictures(images, shots, tmp_path) == [
            "docs/images/old/Upper.PNG", "docs/images/stray.png",
        ]


# ---------------------------------------------------------------------------
# T2.5 — pytest runs the capture harness's own tests (PRD F5-AC3)
# ---------------------------------------------------------------------------

HARNESS_DIR = REPO_ROOT / "scripts" / "docs-shots"
HARNESS_TESTS_DIR = TESTS_DIR / "docs_shots"
HARNESS_TIMEOUT = 120
HARNESS_OUTPUT_TAIL = 80
NODE_MISSING = "node is not installed, so the capture harness tests cannot run here"


def run_harness_tests(tests_dir: Path, node: str | None, timeout: float = HARNESS_TIMEOUT) -> tuple[str, str]:
    """Run the `*.test.mjs` files of one folder under `node --test`.

    Returns ("passed" | "failed" | "skipped", detail). The files are named one by
    one: Node 22 takes a bare folder argument for a module to run and reports a
    failure with no test run. No file at all is a failure, because a run that
    tests nothing must not read as a pass. The spec reporter is asked for by name
    because it repeats the failing tests at the end, where the tail is cut.
    """
    if node is None:
        return "skipped", NODE_MISSING
    files = sorted(tests_dir.glob("*.test.mjs"))
    if not files:
        return "failed", f"no *.test.mjs file in {tests_dir}"
    command = [node, "--test", "--test-reporter=spec", *(str(file) for file in files)]
    # Its own process group: `node --test` starts one process per file, and a
    # timeout has to end those as well.
    process = subprocess.Popen(
        command, cwd=tests_dir, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace", start_new_session=True,
    )
    try:
        output, _ = process.communicate(timeout=timeout)
        problem = f"exit code {process.returncode}"
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        output, _ = process.communicate()
        problem = f"no result within {timeout} s"
    else:
        if process.returncode == 0:
            return "passed", f"{len(files)} test file{'s' if len(files) > 1 else ''}"
    tail = "\n".join(output.splitlines()[-HARNESS_OUTPUT_TAIL:])
    return "failed", f"node --test over {tests_dir}: {problem}\n{tail}"


def test_harness_unit_tests():
    """PRD F5-AC3: the harness logic is checked with no Obsidian, no Kado and no network."""
    status, detail = run_harness_tests(HARNESS_TESTS_DIR, shutil.which("node"))
    if status == "skipped":
        pytest.skip(detail)
    if status == "failed":
        pytest.fail(detail, pytrace=False)


PASSING_HARNESS_TEST = 'import { test } from "node:test";\ntest("holds", () => {});\n'
FAILING_HARNESS_TEST = (
    'import assert from "node:assert/strict";\nimport { test } from "node:test";\n'
    'test("planted failure", () => { assert.equal(1, 2, "docs-shots-planted-red"); });\n'
)


def _harness_copy(tmp_path: Path) -> Path:
    """The real harness tests and the modules they import, at the same relative places."""
    tests = tmp_path / "tests" / "docs_shots"
    shutil.copytree(HARNESS_TESTS_DIR, tests)
    shutil.copytree(HARNESS_DIR, tmp_path / "scripts" / "docs-shots")
    return tests


@pytest.fixture
def node() -> str:
    found = shutil.which("node")
    if found is None:
        pytest.skip(NODE_MISSING)
    return found


class TestHarnessTestRunner:
    def test_a_missing_node_is_a_skip_and_runs_nothing(self, tmp_path, monkeypatch):
        (tmp_path / "a.test.mjs").write_text(FAILING_HARNESS_TEST, encoding="utf-8")
        monkeypatch.setattr(subprocess, "Popen", lambda *a, **k: pytest.fail("a process was started"))
        assert run_harness_tests(tmp_path, None) == ("skipped", NODE_MISSING)

    def test_a_folder_without_test_files_fails(self, tmp_path, node):
        (tmp_path / "helper.mjs").write_text("export const a = 1;\n", encoding="utf-8")
        status, detail = run_harness_tests(tmp_path, node)
        assert status == "failed"
        assert detail == f"no *.test.mjs file in {tmp_path}"

    def test_an_absent_folder_fails(self, tmp_path, node):
        assert run_harness_tests(tmp_path / "gone", node)[0] == "failed"

    def test_passing_files_pass(self, tmp_path, node):
        (tmp_path / "a.test.mjs").write_text(PASSING_HARNESS_TEST, encoding="utf-8")
        assert run_harness_tests(tmp_path, node) == ("passed", "1 test file")

    def test_one_failing_file_fails_with_nodes_output(self, tmp_path, node):
        (tmp_path / "a.test.mjs").write_text(PASSING_HARNESS_TEST, encoding="utf-8")
        (tmp_path / "b.test.mjs").write_text(FAILING_HARNESS_TEST, encoding="utf-8")
        status, detail = run_harness_tests(tmp_path, node)
        assert status == "failed"
        assert "exit code 1" in detail
        assert "planted failure" in detail and "docs-shots-planted-red" in detail

    def test_a_run_past_the_timeout_fails(self, tmp_path, node):
        (tmp_path / "a.test.mjs").write_text(
            'import { test } from "node:test";\ntest("hangs", () => new Promise((r) => setTimeout(r, 60000)));\n',
            encoding="utf-8",
        )
        status, detail = run_harness_tests(tmp_path, node, timeout=1)
        assert status == "failed"
        assert "no result within 1 s" in detail

    def test_the_real_tests_pass_in_a_copy_and_fail_with_a_planted_failure(self, tmp_path, node):
        """The RED case of T2.5: a copy of the real harness tests plus one test that fails."""
        tests = _harness_copy(tmp_path)
        count = len(list(HARNESS_TESTS_DIR.glob("*.test.mjs")))
        assert run_harness_tests(tests, node) == ("passed", f"{count} test files")
        (tests / "zz_planted.test.mjs").write_text(FAILING_HARNESS_TEST, encoding="utf-8")
        status, detail = run_harness_tests(tests, node)
        assert status == "failed"
        assert "docs-shots-planted-red" in detail


class TestHarnessWrapper:
    def test_it_fails_with_nodes_output_on_a_failing_copy(self, tmp_path, node, monkeypatch):
        tests = _harness_copy(tmp_path)
        (tests / "zz_planted.test.mjs").write_text(FAILING_HARNESS_TEST, encoding="utf-8")
        monkeypatch.setitem(globals(), "HARNESS_TESTS_DIR", tests)
        with pytest.raises(pytest.fail.Exception, match="docs-shots-planted-red"):
            test_harness_unit_tests()

    def test_it_is_skipped_not_failed_without_node(self, monkeypatch):
        monkeypatch.setattr(shutil, "which", lambda name: None)
        with pytest.raises(pytest.skip.Exception, match=NODE_MISSING):
            test_harness_unit_tests()


# ---------------------------------------------------------------------------
# T4.1 — the maintainer page and the privacy note (PRD F6-AC3, SDD CON-3)
# ---------------------------------------------------------------------------

MAINTAINER_PAGE = HARNESS_DIR / "README.md"
SCRIPTS_GUIDE = REPO_ROOT / "scripts" / "CLAUDE.md"
PRIVACY_PAGE = REPO_ROOT / "PRIVACY.md"

# One sentence per thing a maintainer looks for. Each must be on the page exactly once.
MAINTAINER_PINS = {
    "the command": "Run `node scripts/docs-shots/shoot.mjs` from the repo root to retake every picture.",
    "the prerequisites": "The command runs on macOS only, with Obsidian installed and Node 22 or newer.",
    "--only": "`--only <name>[,<name>…]` takes only the named pictures and leaves the others as they are.",
    "--keep": "`--keep` leaves the demo vault on disk and prints its path.",
    "refresh": (
        "`./venv/bin/python scripts/lib/docs_demo.py refresh` rewrites the checked-in demo documents in "
        "`tests/fixtures/048-docs-shots/expected/`."
    ),
    "the one network call": "The download of Hashi's latest release from GitHub is the only network call the command makes.",
    "the second Obsidian": (
        "The second Obsidian starts with app updates off, signed in to no account, with no community plugin other "
        "than Hashi, and with Hashi's IDE bridge off."
    ),
    "Obsidian's own traffic": "Anything else that Obsidian contacts is Obsidian's own traffic, not the command's.",
}
SCRIPTS_GUIDE_PINS = {
    "docs-shots/": "- `docs-shots/` — retakes the documentation pictures in `docs/images/`",
    "lib/docs_demo.py": "- `lib/docs_demo.py` — renders the demo documents behind the docs pictures",
}
PRIVACY_PINS = {
    "the docs-screenshot tool": (
        "The repository also holds a docs-screenshot tool (`scripts/docs-shots/`) that retakes the pictures in "
        "the documentation."
    ),
    "not shipped": "It is maintainer tooling and is not shipped to users.",
    "the GitHub download": (
        "It downloads the latest Tomo Hashi release from GitHub (`github.com` and its release-asset download host) "
        "over HTTPS, and only when the maintainer retakes the picture of Hashi's preview."
    ),
    "the loopback CDP port": (
        "It drives a separate Obsidian through a Chrome DevTools Protocol (CDP) port on loopback (`127.0.0.1`), "
        "open only for the length of a run."
    ),
    "app updates off": "Obsidian's app updates are off for that run.",
    # What the page says about the shipped product. The rest of its connections is pinned in test_052_user_docs.py.
    "the shipped product": (
        "One port listens on your machine: the launcher starts the notifier on `127.0.0.1:9998`, which only your own "
        "machine can reach."
    ),
}


def _one_line(text: str) -> str:
    """`text` with every run of whitespace as one space, so a pin holds however the page wraps its lines."""
    return " ".join(text.split())


def pin_problems(page: str, text: str, pins: dict[str, str]) -> list[str]:
    """Every pin that is not in `text` exactly once, named with the page and how often it was found."""
    flat = _one_line(text)
    counts = {what: flat.count(_one_line(sentence)) for what, sentence in pins.items()}
    return [f"{page}: {what} is pinned once, found {count} times" for what, count in counts.items() if count != 1]


def without(text: str, sentence: str) -> str:
    """`text` as one line with `sentence` taken out: the page a pin must fail on."""
    flat, pin = _one_line(text), _one_line(sentence)
    assert pin in flat, f"cannot remove what is not there: {sentence}"
    return flat.replace(pin, "")


def test_maintainer_page_names_the_essentials():
    """F6-AC3: one page names the command, its prerequisites, some pictures only, the kept vault,
    the refresh of the checked-in documents and the one network call; scripts/CLAUDE.md lists the tool."""
    assert MAINTAINER_PAGE.is_file(), "scripts/docs-shots/README.md is missing"
    page = MAINTAINER_PAGE.read_text(encoding="utf-8")
    assert pin_problems("scripts/docs-shots/README.md", page, MAINTAINER_PINS) == []
    assert REFRESH_COMMAND in MAINTAINER_PINS["refresh"]
    guide = SCRIPTS_GUIDE.read_text(encoding="utf-8")
    assert pin_problems("scripts/CLAUDE.md", guide, SCRIPTS_GUIDE_PINS) == []


def test_maintainer_page_names_every_registered_picture():
    """`--only` takes registry names, so the page lists each of them with its docs page."""
    rows = re.findall(r"^\| `([a-z0-9-]+)` \| `(docs/[^`]+)` \|", MAINTAINER_PAGE.read_text(encoding="utf-8"), re.MULTILINE)
    assert rows == [(shot["name"], shot["page"]) for shot in load_shots()]


def test_maintainer_page_links_resolve():
    """Every relative link of the page points at a file or folder of the repository."""
    targets = re.findall(r"\]\(([^)#]+)(?:#[^)]*)?\)", MAINTAINER_PAGE.read_text(encoding="utf-8"))
    local = [target for target in targets if "://" not in target]
    assert local, "the page links to nothing"
    assert [target for target in local if not (MAINTAINER_PAGE.parent / target).exists()] == []


def test_privacy_names_the_maintainer_tool():
    """SDD CON-3: PRIVACY.md names the tool and both of its surfaces as maintainer tooling that is not
    shipped, and says apart from it what the shipped product opens."""
    assert pin_problems("PRIVACY.md", PRIVACY_PAGE.read_text(encoding="utf-8"), PRIVACY_PINS) == []


PINNED_PAGES = [
    (MAINTAINER_PAGE, MAINTAINER_PINS), (SCRIPTS_GUIDE, SCRIPTS_GUIDE_PINS), (PRIVACY_PAGE, PRIVACY_PINS),
]


@pytest.mark.parametrize(
    "path, pins, what",
    [(path, pins, what) for path, pins in PINNED_PAGES for what in pins],
    ids=[f"{path.name}:{what}" for path, pins in PINNED_PAGES for what in pins],
)
def test_a_page_without_a_pinned_sentence_fails_its_pin(path, pins, what):
    """Each pin alone: the page with that one sentence removed, or written twice, names that pin and no other."""
    text = path.read_text(encoding="utf-8")
    expected = f"{path.name}: {what} is pinned once, found {{}} times"
    assert pin_problems(path.name, without(text, pins[what]), pins) == [expected.format(0)]
    assert pin_problems(path.name, text + "\n\n" + pins[what], pins) == [expected.format(2)]


# ---------------------------------------------------------------------------
# T4.2 — the pictures in the docs pages (PRD F6-AC1, F6-AC2)
# ---------------------------------------------------------------------------

PICTURE_PAGES = [
    "docs/workflows/garden-audit.md", "docs/workflows/inbox.md",
    "docs/workflows/moc-propose.md", "docs/workflows/review.md",
]
MIN_ALT_WORDS = 5
AN_IMAGE = re.compile(r"!\[([^\]]*)\]\(([^)\s]+)[^)]*\)")
A_LINK_TARGET = re.compile(r"\]\(([^)\s]+)[^)]*\)")


def _target_in_repo(page: str, target: str) -> str:
    """The repo-relative path a link `target` written on `page` points at, without its anchor."""
    return os.path.normpath(os.path.join(os.path.dirname(page), target.split("#", 1)[0]))


def picture_problems(page: str, text: str, shots: list[dict]) -> list[str]:
    """What is wrong with the pictures of `page`: a registered picture that is not embedded exactly once,
    and every embedded picture from `docs/images/` whose alt text is too short or only its file name."""
    images = [(alt, _target_in_repo(page, target)) for alt, target in AN_IMAGE.findall(text)]
    problems = []
    for shot in shots:
        count = sum(1 for _, file in images if file == shot["file"])
        if shot["page"] == page and count != 1:
            problems.append(f"{page}: {shot['file']} is embedded once, found {count} times")
    for alt, file in images:
        if not file.startswith("docs/images/"):
            continue
        name = Path(file)
        words = alt.split()
        if len(words) < MIN_ALT_WORDS:
            problems.append(f"{page}: the alt text of {file} has {len(words)} words, needs {MIN_ALT_WORDS}")
        elif name.name in alt or name.stem in alt:
            problems.append(f"{page}: the alt text of {file} holds its file name")
    return problems


def link_problems(page: str, text: str, root: Path) -> list[str]:
    """Every relative link or image of `page` whose file is not under `root`. Anchors are not checked."""
    targets = [target for target in A_LINK_TARGET.findall(text) if "://" not in target and not target.startswith(("#", "mailto:"))]
    missing = [target for target in targets if not (root / _target_in_repo(page, target)).exists()]
    return [f"{page}: {target} does not resolve to a file" for target in missing]


def _page(page: str) -> str:
    return (REPO_ROOT / page).read_text(encoding="utf-8")


def _embed_of(page: str, shot: dict) -> tuple[str, str, str]:
    """The one embed of `shot` on its page as written, its alt text and its target."""
    found = [
        (match.group(0), match.group(1), match.group(2))
        for match in AN_IMAGE.finditer(_page(page))
        if _target_in_repo(page, match.group(2)) == shot["file"]
    ]
    assert len(found) == 1, f"{page} embeds {shot['file']} {len(found)} times"
    return found[0]


def test_the_registry_names_the_four_picture_pages():
    assert sorted({shot["page"] for shot in load_shots()}) == PICTURE_PAGES


def test_pictures_are_embedded_with_alt_text():
    """F6-AC1/AC2: each registered picture is embedded exactly once on its page, and every picture
    from docs/images/ on those pages has an alt text of five words or more that is not its file name."""
    shots = load_shots()
    assert [problem for page in PICTURE_PAGES for problem in picture_problems(page, _page(page), shots)] == []


def test_picture_pages_links_resolve():
    """Every relative link and image of the four pages points at a file or folder of the repository."""
    assert [problem for page in PICTURE_PAGES for problem in link_problems(page, _page(page), REPO_ROOT)] == []


@pytest.mark.parametrize("shot", load_shots(), ids=[shot["name"] for shot in load_shots()])
class TestAPictureEmbeddedWrongly:
    """Each rule alone, on the page as it is with one embed changed in memory."""

    def test_an_empty_alt_text_fails(self, shot):
        page, (embed, _, target) = shot["page"], _embed_of(shot["page"], shot)
        text = _page(page).replace(embed, f"![]({target})")
        assert picture_problems(page, text, load_shots()) == [
            f"{page}: the alt text of {shot['file']} has 0 words, needs {MIN_ALT_WORDS}"
        ]

    def test_a_four_word_alt_text_fails(self, shot):
        page, (embed, alt, target) = shot["page"], _embed_of(shot["page"], shot)
        text = _page(page).replace(embed, f"![{' '.join(alt.split()[:4])}]({target})")
        assert picture_problems(page, text, load_shots()) == [
            f"{page}: the alt text of {shot['file']} has 4 words, needs {MIN_ALT_WORDS}"
        ]

    @pytest.mark.parametrize("part", ["name", "stem"])
    def test_an_alt_text_with_the_file_name_fails(self, shot, part):
        page, (embed, alt, target) = shot["page"], _embed_of(shot["page"], shot)
        text = _page(page).replace(embed, f"![{alt} {getattr(Path(shot['file']), part)}]({target})")
        assert picture_problems(page, text, load_shots()) == [f"{page}: the alt text of {shot['file']} holds its file name"]

    def test_a_misspelled_path_fails_both_checks(self, shot):
        page, (embed, alt, target) = shot["page"], _embed_of(shot["page"], shot)
        wrong = target.replace(".png", "s.png")
        text = _page(page).replace(embed, f"![{alt}]({wrong})")
        assert link_problems(page, text, REPO_ROOT) == [f"{page}: {wrong} does not resolve to a file"]
        assert f"{page}: {shot['file']} is embedded once, found 0 times" in picture_problems(page, text, load_shots())

    def test_a_picture_embedded_twice_fails(self, shot):
        page, (embed, _, _) = shot["page"], _embed_of(shot["page"], shot)
        assert picture_problems(page, _page(page) + "\n\n" + embed, load_shots()) == [
            f"{page}: {shot['file']} is embedded once, found 2 times"
        ]


def test_a_broken_page_link_fails_the_link_check():
    page = "docs/workflows/garden-audit.md"
    text = _page(page).replace("](inbox.md)", "](inbocks.md#apply)")
    assert link_problems(page, text, REPO_ROOT) == [f"{page}: inbocks.md#apply does not resolve to a file"]
