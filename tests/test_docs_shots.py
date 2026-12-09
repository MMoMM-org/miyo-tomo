#!/usr/bin/env python3
# version: 0.1.1
"""test_docs_shots.py — checks for the docs screenshots demo (spec 048).

Why this file exists: the documentation pictures are taken from a throwaway
vault built out of `scripts/docs-shots/demo/`. That content lives in a public
repository and is fed unchanged to Tomo's real renderers, so two things must
hold before anything is rendered: it carries no personal data (PRD F1-AC4), and
it has the shape the renderers and the demo week expect (PRD F1-AC1).

T1.1 covers the checked-in content only. The privacy scanner lives in
`tests/docs_shots_privacy.py`, a pure function over a directory, so later tasks
can point it at `expected/` and at a built vault as well.
"""
from __future__ import annotations

import dataclasses
import getpass
import json
import re
import shutil
import sys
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
