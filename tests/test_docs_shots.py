#!/usr/bin/env python3
# version: 0.1.4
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
"""
from __future__ import annotations

import dataclasses
import getpass
import json
import os
import re
import shutil
import socket
import sys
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


_WIKILINK = re.compile(r"\[\[([^\[\]\n]+)\]\]")


def wikilink_problems(vault: Path) -> list[str]:
    """`<note>: [[<link>]]` for every wikilink in `vault` that names no note
    there. A link is resolved the way Obsidian does by default: `|alias` and
    `#heading` dropped, then the note stem matched anywhere in the vault,
    case-sensitive. `Templates/` is left out: its links are placeholders such
    as `[[{{up}}]]`."""
    notes = sorted(p for p in vault.rglob("*.md") if p.is_file())
    stems = {p.stem for p in notes}
    problems: list[str] = []
    for note in notes:
        relative = note.relative_to(vault)
        if relative.parts[0] == "Templates":
            continue
        for link in _WIKILINK.findall(note.read_text(encoding="utf-8")):
            target = link.split("|")[0].split("#")[0].strip()
            # `[[#heading]]` points into the note itself.
            if target and target.rsplit("/", 1)[-1] not in stems:
                problems.append(f"{relative.as_posix()}: [[{link}]]")
    return problems


def test_demo_vault_wikilinks_resolve():
    """The checked-in half of PRD F1-AC1: no demo note links to a note that is
    not in the demo vault."""
    assert _WIKILINK.search(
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
    assert list(approvals) == ["action_ids"]
    approved = approvals["action_ids"]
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

DOCUMENT_KEYS = ["suggestions", "review_week", "garden_audit", "moc_proposal"]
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


def _review_section(text: str, heading: str) -> list[str]:
    """The list items under one `## ` heading of the review document."""
    lines = text.splitlines()
    start = lines.index(f"## {heading}")
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    return [line for line in lines[start + 1:end] if line.startswith("- ")]


class TestRenderDocuments:
    def test_the_four_documents_are_rendered(self, documents):
        assert list(documents) == DOCUMENT_KEYS
        for key, text in documents.items():
            assert isinstance(text, str) and text.strip(), key

    def test_each_document_carries_its_fixed_run_id_and_the_run_time(self, documents):
        for key, text in documents.items():
            frontmatter = yaml.safe_load(text.split("---\n")[1])
            assert frontmatter["tomo"]["run_id"] == f"docs-demo-{key}", key
            stamps = set(re.findall(r"20\d\d-\d\d-\d\dT\d\d:\d\d:\d\dZ", text))
            assert stamps == {GENERATED}, key

    def test_the_run_id_is_set_by_the_builder_not_trusted_from_the_input(self, tmp_path):
        content = tmp_path / "demo"
        shutil.copytree(DEMO_DIR / "inputs", content / "inputs")
        for name in ("suggestions-doc", "review-week", "garden-audit-doc", "moc-report"):
            path = content / "inputs" / f"{name}.json"
            data = json.loads(path.read_text(encoding="utf-8"))
            data["run_id"] = "from-the-input"
            path.write_text(json.dumps(data), encoding="utf-8")
        for key, text in docs_demo.render_documents(content).items():
            assert "from-the-input" not in text, key
            assert f"docs-demo-{key}" in text, key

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
        assert documents["suggestions"] == "\n".join(parts)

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
    content = tmp_path / "demo"
    shutil.copytree(DEMO_DIR / "inputs", content / "inputs")
    (content / "inputs" / "moc-report.json").unlink()
    with pytest.raises(FileNotFoundError):
        docs_demo.render_documents(content)


def test_the_builder_holds_no_document_markdown():
    """F2-AC2: the builder writes no document text of its own."""
    source = (LIB_DIR / "docs_demo.py").read_text(encoding="utf-8")
    for line_no, line in enumerate(source.splitlines(), 1):
        for kind, literal in (("heading", "## "), ("checkbox", "- ["), ("callout", "> [")):
            assert literal not in line, f"{kind} literal on line {line_no}"
