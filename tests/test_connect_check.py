#!/usr/bin/env python3
# version: 0.2.1
"""tests/test_connect_check.py — which note is meant, and may it be connected (spec 053 T2.1, F1-AC3 to F1-AC9)."""
from __future__ import annotations

import json
import sys
import unicodedata
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tomo" / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

from kado_conflict_payloads import conflict_error  # noqa: E402
from lib import connect_check as cc  # noqa: E402
from lib.kado_client import (  # noqa: E402
    KadoAuthError, KadoBudgetExhausted, KadoConnectionError, KadoNotFoundError, KadoRateLimitError, KadoToolError,
)
from note_fake_vault import NoteFakeVault  # noqa: E402

INBOX = "100 Inbox/"
NOTE = "Recipes/Okonomiyaki.md"
SET = "100 Inbox/2027-01-01_1200_instructions.json"
TEXT = "---\ntags: [topic/cooking]\n---\n# Okonomiyaki\n\nup:: [[Food (MOC)]]\n"
INVENTORY = {"mocs": {"Maps/Food (MOC).md": {"up_target": None, "excluded": False}}, "tag_prefixes": []}
RAISED = [KadoConnectionError("x"), KadoAuthError("x"), KadoRateLimitError("x", 429), KadoBudgetExhausted("x"),
          conflict_error("modified-mismatch")]
OUT_OF_SIGHT = [KadoNotFoundError("x"), KadoToolError("x", "FORBIDDEN")]


class Vault(NoteFakeVault):
    """Adds Kado's byName: case ignored, characters as stored, `*` and `?` are wildcards for the whole name."""

    def search_by_name(self, query, limit=500):
        self._call("search_by_name", query)
        names = {path: path.rsplit("/", 1)[-1].lower() for path in self.files}
        if "*" in query or "?" in query:
            return []
        return [{"path": path} for path, name in names.items() if query.lower() in name]


def found(name, *paths):
    return cc.find_notes(Vault({path: "" for path in paths}), name)


def action(**fields):
    return {"id": "I01", "action": "edit_frontmatter", **fields}


def set_text(*actions, **envelope):
    return json.dumps({"schema_version": "5", "type": "tomo-instructions", "actions": list(actions), **envelope})


def check(files=None, *, note=TEXT, target=NOTE, inventory=INVENTORY, fail=None, **kwargs):
    vault = Vault({target: note, **(files or {})})
    vault.fail = fail or {}
    return cc.check_new(vault, target, INBOX, inventory, **kwargs), vault


# ── Which note ───────────────────────────────────────────────────────────────


def test_one_exact_name_is_found_and_partial_ones_are_not_mixed_in():
    assert found("Okonomiyaki", NOTE, "Recipes/Okonomiyaki Sauce.md") == cc.Found(exact=[NOTE])


def test_every_note_of_the_exact_name_is_listed():
    other = "Travel/Okonomiyaki.md"
    assert found("Okonomiyaki", other, NOTE) == cc.Found(exact=[NOTE, other])


def test_partial_names_are_only_candidates_shortest_first():
    long, short = "A/The Okonomiyaki of Osaka.md", "B/Okonomiyaki Sauce.md"
    assert found("okonomiyaki", long, short) == cc.Found(contains=[short, long])


def test_a_name_in_another_case_is_exact_and_listed_after_the_same_spelling():
    other = "A/okonomiyaki.md"
    assert found("Okonomiyaki", other, NOTE).exact == [NOTE, other]
    assert found("OKONOMIYAKI", other).exact == [other]


@pytest.mark.parametrize("typed, stored", [("NFC", "NFD"), ("NFD", "NFC")])
def test_a_name_in_the_other_unicode_form_is_found(typed, stored):
    path = unicodedata.normalize(stored, "Rezepte/Gemüse.md")
    assert found(unicodedata.normalize(typed, "Gemüse"), path).exact == [path]


def test_sharp_s_and_double_s_are_two_names():
    assert found("Straße", "A/Straße.md", "A/Strasse.md").exact == ["A/Straße.md"]


def test_a_plain_name_costs_one_search():
    vault = Vault({NOTE: ""})
    cc.find_notes(vault, "Okonomiyaki")
    assert vault.events == [("search_by_name", "Okonomiyaki")]


@pytest.mark.parametrize("name", ["Okonomiyaki.md", " Okonomiyaki ", "Recipes/Okonomiyaki", " /Recipes/Okonomiyaki.md "])
def test_the_name_may_carry_its_ending_or_its_folder(name):
    assert found(name, NOTE).exact == [NOTE]


def test_a_folder_in_the_name_decides_between_two_notes():
    assert found("Recipes/Okonomiyaki", NOTE, "Travel/Okonomiyaki.md", "Old Recipes/Okonomiyaki.md") == cc.Found(
        exact=[NOTE])


def test_a_question_mark_in_the_name_is_no_wildcard():
    assert found("Why cook?", "A/Why cook?.md").exact == ["A/Why cook?.md"]


@pytest.mark.parametrize("name", [
    "[[Okonomiyaki]]", " [[Okonomiyaki]] ", "![[Okonomiyaki]]", "[[Okonomiyaki|the pancake]]", "[[Okonomiyaki#Sauce]]",
    "[[Recipes/Okonomiyaki#Sauce]]", "[[Recipes/Okonomiyaki.md#Sauce|the sauce]]", "![[Okonomiyaki#^block]]"])
def test_a_pasted_link_finds_its_note(name):
    assert found(name, NOTE, "Recipes/Okonomiyaki Sauce.md") == cc.Found(exact=[NOTE])


def test_a_hash_or_a_bar_outside_a_link_belongs_to_the_name():
    assert found("C# notes", "A/C# notes.md", "A/C.md").exact == ["A/C# notes.md"]
    assert found("A|B", "A/A.md") == cc.Found()


@pytest.mark.parametrize("name", ["Okonomiyaki.MD", "Recipes/Okonomiyaki.Md", "[[Okonomiyaki.MD]]"])
def test_the_ending_is_dropped_in_any_case(name):
    assert found(name, NOTE).exact == [NOTE]


@pytest.mark.parametrize("name", ["", "  ", "/", ".md", "**", "[[]]", "[[#Sauce]]"])
def test_a_name_that_says_nothing_finds_nothing_and_asks_nobody(name):
    vault = Vault({NOTE: ""})
    assert cc.find_notes(vault, name) == cc.Found()
    assert vault.events == []


def test_only_notes_are_found():
    assert found("Okonomiyaki", "A/Okonomiyaki.png", "A/Okonomiyaki.canvas") == cc.Found()


@pytest.mark.parametrize("name, listed", [("Note", "exact"), ("Not", "contains")])
def test_at_most_twenty_are_listed_and_the_rest_is_counted(name, listed):
    result = found(name, *(f"{number:02}/Note.md" for number in range(23)))
    assert getattr(result, listed) == [f"{number:02}/Note.md" for number in range(20)]
    assert result.more == 3


@pytest.mark.parametrize("error", RAISED + OUT_OF_SIGHT, ids=lambda error: type(error).__name__)
def test_a_failed_search_is_raised(error):
    vault = Vault()
    vault.fail = {("search_by_name", "x"): error}
    with pytest.raises(type(error)):
        cc.find_notes(vault, "x")


# ── May it be connected ──────────────────────────────────────────────────────


def test_a_filed_note_is_accepted_with_what_was_read():
    result, _ = check()
    assert result == cc.Check(content=TEXT, modified=1, frontmatter={"tags": ["topic/cooking"]})


@pytest.mark.parametrize("target", ["100 Inbox/Okonomiyaki.md", "100 inbox/new/Okonomiyaki.md"])
def test_an_inbox_note_is_refused_without_a_read(target):
    result, vault = check(target=target)
    assert (result.problem, vault.events) == ("in-inbox", [])


@pytest.mark.parametrize("inventory", [None, {}, {"mocs": {}}, {"mocs": None}])
def test_without_a_moc_list_the_note_is_refused_without_a_read(inventory):
    result, vault = check(inventory=inventory)
    assert (result.problem, vault.events) == ("no-moc-list", [])


def test_the_inbox_is_named_before_the_missing_moc_list():
    result, _ = check(target="100 Inbox/Okonomiyaki.md", inventory=None)
    assert result.problem == "in-inbox"


def test_a_list_of_excluded_mocs_is_a_list():
    result, _ = check(inventory={"mocs": {"Maps/Food (MOC).md": {"up_target": None, "excluded": True}}})
    assert result.problem is None


@pytest.mark.parametrize("read", ["read_note", "read_frontmatter"])
@pytest.mark.parametrize("error", OUT_OF_SIGHT, ids=lambda error: type(error).__name__)
def test_a_note_out_of_sight_is_unreadable(read, error):
    result, _ = check(fail={(read, NOTE): error})
    assert result == cc.Check(problem="unreadable")


@pytest.mark.parametrize("answer", ["tags: [x]", ["tags"], None])
def test_a_frontmatter_answer_that_is_no_mapping_counts_as_empty(answer):
    vault = Vault({NOTE: TEXT})
    vault.read_frontmatter = lambda _path: {"content": answer}
    assert cc.check_new(vault, NOTE, INBOX, INVENTORY) == cc.Check(content=TEXT, modified=1, frontmatter={})


@pytest.mark.parametrize("call", [("read_note", NOTE), ("read_frontmatter", NOTE), ("list_dir", INBOX),
                                  ("read_file", SET)], ids=lambda call: call[0])
@pytest.mark.parametrize("error", RAISED, ids=lambda error: type(error).__name__)
def test_a_transport_error_is_raised(call, error):
    with pytest.raises(type(error)):
        check({SET: set_text()}, fail={call: error})


@pytest.mark.parametrize("error", OUT_OF_SIGHT, ids=lambda error: type(error).__name__)
def test_an_inbox_that_cannot_be_listed_is_raised(error):
    with pytest.raises(type(error)):
        check(fail={("list_dir", INBOX): error})


@pytest.mark.parametrize("line", ["%% tomo-review 2026-W52 %%", "%% tomo:habits 2026-W52 %%",
                                  "%% /tomo:habits 2026-W52 %%\r"])
def test_a_note_with_a_review_marker_is_refused(line):
    result, _ = check({SET: set_text(action(path=NOTE))}, note=f"# Week\n{line}\ntext\n")
    assert result == cc.Check(problem="review-note")


def test_a_marker_inside_a_line_is_no_review():
    result, _ = check(note="The line `%% tomo-review 2026-W52 %%` is a marker.\n")
    assert result.problem is None


# ── Waiting sets ─────────────────────────────────────────────────────────────


@pytest.mark.parametrize("field", cc.PATH_FIELDS)
def test_an_open_action_on_the_note_waits_in_each_path_field(field):
    result, _ = check({SET: set_text(action(path="Other.md"), action(**{field: NOTE}))})
    assert (result.problem, result.waiting) == (None, [SET])


def test_the_path_is_compared_without_case_and_unicode_form():
    path = unicodedata.normalize("NFD", "rezepte/GEMÜSE.md")
    result, _ = check({SET: set_text(action(path=path))}, target="Rezepte/Gemüse.md")
    assert result.waiting == [SET]


@pytest.mark.parametrize("target, other", [("Units/Maße.md", "Units/Masse.md"), ("Units/Masse.md", "Units/Maße.md")])
def test_a_set_for_the_note_with_double_s_is_not_one_for_sharp_s(target, other):
    name = other.rsplit("/", 1)[-1].removesuffix(".md")
    links = [{"id": "I01", "action": "link_to_moc", "target_moc": moc} for moc in (name, other)]
    result, _ = check({SET: set_text(action(path=other), *links)}, target=target)
    assert result.waiting == []
    result, _ = check({SET: set_text(action(path=target))}, target=target)
    assert result.waiting == [SET]


@pytest.mark.parametrize("mark", ["applied", "dropped"])
def test_a_finished_action_does_not_wait(mark):
    result, _ = check({SET: set_text(action(path=NOTE, **{mark: True}))})
    assert result.waiting == []
    result, _ = check({SET: set_text(action(path=NOTE, **{mark: True}), action(path=NOTE, **{mark: False}))})
    assert result.waiting == [SET]


@pytest.mark.parametrize("foreign", [
    action(path="Travel/Okonomiyaki.md"), action(path=None), action(path=["x"]), action(content=NOTE),
    {"id": "I01", "action": "skip", "source_path": NOTE}], ids=["namesake", "null", "list", "no-path", "skip"])
def test_an_action_that_does_not_change_the_note_does_not_wait(foreign):
    result, _ = check({SET: set_text(foreign)})
    assert (result.waiting, result.notices) == ([], [])


@pytest.mark.parametrize("path, waits", [(None, True), ("Maps/Food (MOC).md", True), ("Old/Food (MOC).md", False)])
def test_a_moc_link_without_a_path_is_told_by_its_name(path, waits):
    link = {"id": "I01", "action": "link_to_moc", "target_moc": "food (MOC)", "target_moc_path": path}
    result, _ = check({SET: set_text(link)}, target="Maps/Food (MOC).md")
    assert bool(result.waiting) is waits


@pytest.mark.parametrize("moc, waits", [("maps/food (MOC).md", True), ("Old/Food (MOC).md", False)])
def test_a_moc_link_without_a_path_may_carry_the_path_as_its_name(moc, waits):
    link = {"id": "I01", "action": "link_to_moc", "target_moc": moc}
    result, _ = check({SET: set_text(link)}, target="Maps/Food (MOC).md")
    assert bool(result.waiting) is waits


def test_sets_and_notices_come_sorted_from_an_unsorted_listing():
    text, names = set_text(action(path=NOTE)), [f"100 Inbox/{letter}_instructions.json" for letter in "abcd"]
    vault = Vault({NOTE: TEXT + "#MiYo/Tomo/exclude/note\n", names[0]: text, names[1]: "{", names[2]: text, names[3]: "{"})
    vault.list_dir = lambda *_args, **_kwargs: [{"path": path, "type": "file"} for path in reversed(names)]
    result = cc.check_new(vault, NOTE, INBOX, INVENTORY)
    assert result.waiting == [names[0], names[2]]
    assert result.notices == [{"notice": "exclude-note"}, {"notice": "set-unreadable", "path": names[1]},
                              {"notice": "set-unreadable", "path": names[3]}]


def test_every_waiting_set_of_the_inbox_is_named_and_no_other_file():
    deep = "100 Inbox/later/b_instructions.json"
    text = set_text(action(path=NOTE))
    result, vault = check({deep: text, SET: text, "100 Inbox/a_suggestions.json": text,
                           "100 Inbox/c_instructions.md": text, "Archive/d_instructions.json": text})
    assert result.waiting == [SET, deep]
    assert [path for call, path in vault.events if call == "read_file"] == [SET, deep]


def test_a_folder_named_like_a_set_is_not_read():
    vault = Vault({NOTE: TEXT})
    vault.list_dir = lambda *_args, **_kwargs: [{"path": SET, "type": "folder"}]
    assert cc.check_new(vault, NOTE, INBOX, INVENTORY).notices == []


@pytest.mark.parametrize("data", [b"{", b"\xff\xfe\xfa", b"[]", b'{"actions": 1}', b'{"actions": [1]}', b"[" * 200_000],
                         ids=["json", "encoding", "list", "no-actions", "no-action", "nested"])
def test_a_damaged_set_is_skipped_with_a_notice(data):
    good = "100 Inbox/z_instructions.json"
    result, _ = check({SET: data, good: set_text(action(path=NOTE))})
    assert result.waiting == [good]
    assert result.notices == [{"notice": "set-unreadable", "path": SET}]


@pytest.mark.parametrize("error", OUT_OF_SIGHT, ids=lambda error: type(error).__name__)
def test_a_set_out_of_sight_is_skipped_with_a_notice(error):
    result, _ = check({SET: set_text(action(path=NOTE))}, fail={("read_file", SET): error})
    assert (result.waiting, result.notices) == ([], [{"notice": "set-unreadable", "path": SET}])


def test_the_user_may_go_on_and_still_gets_the_notices():
    broken = "100 Inbox/z_instructions.json"
    result, _ = check({SET: set_text(action(path=NOTE)), broken: "{"}, despite_waiting=True)
    assert (result.problem, result.waiting) == (None, [])
    assert result.notices == [{"notice": "set-unreadable", "path": broken}]


NO_PATHS = {
    "id", "action", "applied", "dropped", "depends_on", "title", "rendered_file", "parent_mocs", "tags", "anchor",
    "placement", "line_to_add", "source_note_title", "new_section", "marker", "line", "expected_line", "date", "field",
    "value", "syntax", "section", "source_stem", "reason", "expected_value", "heading_level", "position", "time",
    "content", "target_stem", "parent_moc", "template", "supporting_items", "expected_body_sha256",
    "expected_absent_marker", "expected_section_sha256", "start_marker", "end_marker", "scope", "expected_block_sha256",
    "match", "replace", "occurrence", "property", "operation", "expected", "expected_absent", "link", "target",
    "target_moc",                       # a name; compared when the path is missing
    "source_inbox_item",                # where the note came from; the action does not change it
}


@pytest.mark.parametrize("schema", ["instructions.schema.json", "hashi-instructions.schema.json"])
def test_every_field_of_the_wire_is_a_covered_path_or_named_as_none(schema):
    wire = json.loads((ROOT / "tomo" / "schemas" / schema).read_text(encoding="utf-8"))
    kinds = [wire["$defs"][ref["$ref"].rsplit("/", 1)[-1]] for ref in wire["properties"]["actions"]["items"]["oneOf"]]
    fields = {field for kind in kinds for field in kind["properties"]}
    assert fields - NO_PATHS == set(cc.PATH_FIELDS)
    assert not NO_PATHS & set(cc.PATH_FIELDS)


# ── exclude/note ─────────────────────────────────────────────────────────────


@pytest.mark.parametrize("note", [
    "---\ntags: [topic/a, MiYo/Tomo/exclude/note]\n---\n", "---\ntags: miyo/tomo/exclude/NOTE\n---\n",
    "---\ntags: topic/a, MiYo/Tomo/exclude/note\n---\n", "---\nTags: ['#MiYo/Tomo/exclude/note']\n---\n",
    "# Note\n\n#MiYo/Tomo/exclude/note\n"], ids=["list", "text", "several", "key-case", "body"])
def test_exclude_note_gives_one_notice_and_goes_on(note):
    result, _ = check(note=note)
    assert (result.problem, result.notices) == (None, [{"notice": "exclude-note"}])


@pytest.mark.parametrize("note", ["---\ntags: [MiYo/Tomo/exclude/moc]\n---\n", "---\ntags: [1, null]\n---\n",
                                  "---\ntags: 5\n---\n", "`#MiYo/Tomo/exclude/note`\n"])
def test_other_tags_give_no_notice(note):
    result, _ = check(note=note)
    assert result.notices == []
