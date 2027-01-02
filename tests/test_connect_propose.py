#!/usr/bin/env python3
# version: 0.1.1
"""tests/test_connect_propose.py — propose and choose of connect-instructions.py on a fake vault (spec 053 T3.3).

F7-AC3, F7-AC4, F7-AC5, and through the command F2-AC8, F4-AC2, F5-AC3, F5-AC4, F6-AC3, F6-AC4. Each answer, what a call
stores, and the number of Kado calls until the list. The rules of the list itself are tested in test_connect_items.py.
"""
from __future__ import annotations

import copy
import json

import pytest

import connect_vault_kit as kit
from connect_items_kit import PICKS, PLAIN
from connect_vault_kit import CONFIG, COOKING, DASHI, FOOD, INBOX, JAPAN, NOTE, PATH, PIZZA, RAMEN, UDON

from kado_conflict_payloads import conflict_error  # noqa: E402
from lib import connect_meta as cm  # noqa: E402
from lib import connect_now, connect_picks, connect_set  # noqa: E402
from lib.kado_client import (  # noqa: E402
    _ENDPOINT_NOT_FOUND, KadoAuthError, KadoConnectionError, KadoNotFoundError, KadoRateLimitError, KadoToolError,
)

MARKER = "zzpriv_note_53b"
BARE = "---\ntags: [recipe]\n---\n# Okonomiyaki\n\nA pancake.\n\n## Steps\n\nFry it.\n"       # no callout, no parent
STOPS = [KadoConnectionError("x"), KadoAuthError("x"), KadoRateLimitError("x", 429), KadoNotFoundError(_ENDPOINT_NOT_FOUND),
         conflict_error("modified-mismatch")]
STATUS = {"description": "", "known_values": ["done"], "wildcard": False, "proposable": True, "required_for": []}
SETTINGS = {**CONFIG, "tags": {"prefixes": {
    **CONFIG["tags"]["prefixes"], "status": STATUS, "private": {**STATUS, "proposable": False, "wildcard": True}}}}


@pytest.fixture
def root(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    kit.write_instance(tmp_path, SETTINGS)
    return tmp_path


@pytest.fixture
def vault():
    return kit.Vault(kit.files(**{PLAIN: "Plain.\n"}))


@pytest.fixture
def cli(root, vault, monkeypatch, capsys):
    module = kit.load_script()
    monkeypatch.setattr(module, "KadoClient", vault)
    return kit.Command(module, vault, capsys)


class Run:
    """One run up to the picks, with the commands of the skill."""

    def __init__(self, cli, root, **changes):
        self.cli, self.root = cli, root
        self.stem = cli.ok("new", "--target", PATH)["stem"]
        self.stage = cm.stage_dir(root, self.stem)
        cli.ok("look", "--stem", self.stem, "--moc", "Cooking (MOC)")
        cli.ok("candidates", "--stem", self.stem, "--moc", "Cooking (MOC)", "--section", "Japan")
        self.pick(**changes)

    def pick(self, **changes):
        self.write(json.dumps({**copy.deepcopy(PICKS), **changes}, ensure_ascii=False))

    def write(self, text):
        (self.stage / "picks.json").write_text(text, encoding="utf-8")

    def propose(self):
        return self.cli.ok("propose", "--stem", self.stem)

    def choose(self, *words):
        return self.cli.ok("choose", "--stem", self.stem, *words)

    def shown(self):
        assert self.propose()["status"] == "ok"
        return self

    def doc(self):
        return cm.read_items(self.stage)

    def choices(self):
        return {item["number"]: item["choice"] for item in self.doc()["items"]}

    def files(self):
        return {path.name: path.read_bytes() for path in self.stage.iterdir()}


@pytest.fixture
def start(cli, root):
    return lambda **changes: Run(cli, root, **changes)


def view(root) -> str | None:
    path = root / "tomo-tmp" / "connect" / "view.md"
    return path.read_text(encoding="utf-8") if path.exists() else None


def checks(answer) -> list:
    assert set(answer) == {"status", "findings"} and answer["status"] == "refused", answer
    assert all(set(found) == {"check", "item", "detail"} for found in answer["findings"])
    return [found["check"] for found in answer["findings"]]


# ── The list ─────────────────────────────────────────────────────────────────

WALKTHROUGH = {
    "status": "ok", "deliverable": True, "notes": [], "runners_up": [{"name": "Japan (MOC)", "reason": "From Osaka."}],
    "items": [
        {"number": 1, "kind": "parent", "choice": "add", "choices": ["add", "replace:1", "keep"]},
        {"number": 2, "kind": "entry", "choice": "take", "choices": ["take", "drop"]},
        {"number": 3, "kind": "related", "choice": "take", "choices": ["take", "drop"]},
        {"number": 4, "kind": "related", "choice": "take", "choices": ["take", "drop"]},
        {"number": 5, "kind": "tag", "choice": "take", "choices": ["take", "drop"]}]}


def test_propose_answers_the_numbers_and_writes_the_list(start, root, vault):
    run = start()
    assert run.propose() == WALKTHROUGH
    doc = run.doc()
    assert view(root) == connect_set.render_view(PATH, doc, NOTE)
    assert "- new: `up:: [[Food (MOC)]], [[Cooking (MOC)]]`" in view(root)
    assert [item["number"] for item in doc["items"]] == [1, 2, 3, 4, 5]
    assert cm.picks_proposed(cm.read_meta(run.stage), connect_now.read_picks(run.stage).sha256)
    assert vault.writes == []


def test_propose_reads_the_note_as_it_is_now(start, root, vault):
    run = start()
    vault.files[PATH] = NOTE.replace("recipe", "recipe, dinner").replace("tags:", "# mine\ntags:")
    run.propose()
    assert 'now: `tags: ["recipe", "dinner"]`' in view(root) and connect_set.COMMENT_NOTICE in view(root)


def test_a_place_that_cannot_be_used_is_answered_with_its_links(start, vault):
    vault.files[PATH] = NOTE.replace("\nA pancake", "> related:: [[Ramen]]\n> related:: [[Udon]]\n\nA pancake")
    (note,) = start(related=[]).propose()["notes"]
    assert set(note) == {"note", "item", "links"} and (note["note"], note["item"]) == ("two-lines", "peer")
    assert set(note["links"]) <= {"Ramen", "Udon"} and note["links"]


def test_a_parent_moc_that_cannot_be_read_is_told_by_its_path(start, vault):
    run = start(moc=None, moc_by=None, runners_up=[], current_parent_fits=True)
    vault.fail[("read_note", FOOD)] = KadoToolError("x", "FORBIDDEN")
    answer = run.propose()
    assert {"note": "moc-unreadable", "item": FOOD} in answer["notes"]
    assert [item["kind"] for item in answer["items"]] == ["tag"]


def test_no_moc_still_offers_the_rest(start):
    answer = start(moc=None, moc_by=None, runners_up=[], related=[{"path": PLAIN, "by": "user"}]).propose()
    assert answer["notes"] == [{"note": "no-moc", "item": ""}]
    assert [item["kind"] for item in answer["items"]] == ["entry", "related", "tag"]


def test_another_moc_takes_the_related_notes_of_the_old_one_out(start, cli, vault):
    """F2-AC9: also when the model leaves them in, and the candidates are those of the new MOC by now."""
    vault.files[JAPAN] = "# Japan\n\n## Recipes\n- [[Udon]]\n"
    run = start().shown()
    run.choose("5=drop")
    cli.ok("look", "--stem", run.stem, "--moc", "Japan (MOC)")
    cli.ok("candidates", "--stem", run.stem, "--moc", "Japan (MOC)", "--section", "Recipes")
    run.pick(**moc("Japan (MOC)"), moc_by="user", runners_up=[], related=[*PICKS["related"], {**ROW, "path": UDON}],
             sections=[{"moc": "Japan (MOC)", "heading": "Recipes"}, SECTIONS[1]])
    answer = run.propose()
    assert answer["notes"] == [{"note": "related-from-other-moc", "item": path} for path in (RAMEN, DASHI)]
    assert run.choices() == {1: "add", 2: "take", 5: "drop", 6: "take"}
    assert {item["moc"] for item in run.doc()["items"] if item["moc"]} == {JAPAN}


def test_the_entry_goes_into_a_callout_of_the_configuration(start, root, vault):
    kit.write_instance(root, {**SETTINGS, "callouts": {"editable": ["mine"]}})
    vault.files[COOKING] = "# Cooking\n\n> [!mine] All\n> - [[Ramen]]\n\n## Japan\n\n- [[Dashi]]\n\nThe end.\n"
    start(sections=[{"moc": "Cooking (MOC)", "auto": True}, SECTIONS[1]], related=[]).shown()
    assert "before `## Japan`" in view(root)


# ── Nothing to do ────────────────────────────────────────────────────────────


def test_everything_done_is_nothing_and_writes_nothing(start, root, vault):
    run = start()
    vault.files[PATH] = NOTE.replace("recipe", "topic/cooking/japan").replace(
        "up:: [[Food (MOC)]]", "up:: [[Cooking (MOC)]]\n> related:: [[Ramen]], [[Dashi]]")
    vault.files[COOKING] += "- [[Okonomiyaki]]\n"
    before = dict(vault.files)
    answer = run.propose()
    assert set(answer) == {"status", "reasons"} and answer["status"] == "nothing"
    assert {(row["note"], row["item"]) for row in answer["reasons"]} == {
        ("parent-there", "Cooking (MOC)"), ("already-listed", "Cooking (MOC)"), ("related-there", RAMEN),
        ("related-there", DASHI), ("tag-there", "topic/cooking/japan")}
    assert view(root) is None and vault.writes == [] and vault.files == before
    assert not [path for path in vault.files if path.startswith(INBOX)]


def test_choose_says_nothing_when_all_was_done_by_hand(start, root, vault):
    run = start(related=[], tags=[], moc=None, moc_by=None, runners_up=[], current_parent_fits=True).shown()
    vault.files[FOOD] += "- [[Okonomiyaki]]\n"
    answer = run.choose("1=drop")
    assert answer == {"status": "nothing", "reasons": [
        {"note": "parent-fits", "item": ""}, {"note": "already-listed", "item": "Food (MOC)"}]}
    assert view(root) is None and run.choices() == {1: None}


# ── A heading is needed ──────────────────────────────────────────────────────


def test_needs_place_asks_for_each_relationship_and_shows_nothing(start, root, vault):
    vault.files[PATH] = BARE
    run = start()
    before = run.files()
    headings = ["Okonomiyaki", "Steps"]
    assert run.propose() == {"status": "needs-place", "relationship": "parent", "headings": headings}
    assert view(root) is None and run.files() == before
    run.pick(place_heading={"parent": "Okonomiyaki"})
    assert run.propose() == {"status": "needs-place", "relationship": "peer", "headings": headings}
    run.pick(place_heading={"parent": "Okonomiyaki", "peer": "Steps"})
    assert run.propose()["deliverable"] is True
    assert "a new line directly below `Okonomiyaki`" in view(root) and "a new line directly below `Steps`" in view(root)


def test_a_declined_place_leaves_the_rest(start, root, vault):
    vault.files[PATH] = BARE
    answer = start(place_heading={"parent": "none", "peer": "none"}).propose()
    assert (answer["status"], answer["deliverable"]) == ("ok", True)
    assert view(root).count(f"- because: {connect_set.WORDS['no-place']}\n") == 3


# ── Findings ─────────────────────────────────────────────────────────────────

ROW = {"path": RAMEN, "reason": "r", "by": "tomo"}
TAG = {"tag": "topic/a", "reason": "r", "by": "tomo"}
SECTIONS = PICKS["sections"]
ONE_PARENT = {**SETTINGS, "relationships": {**CONFIG["relationships"], "parent": {
    **CONFIG["relationships"]["parent"], "multi": False}}}


def moc(name):
    return {"moc": {"name": name, "reason": "r"}}


# check: the change of picks.json that brings it up
FINDINGS = {
    "wrong-type": {"tags": 3}, "missing-key": {"related": [{"path": RAMEN}]}, "unknown-key": {"mocs": []},
    "duplicate": {"related": [ROW, ROW]}, "reason-missing": {"tags": [{"tag": "topic/a", "by": "tomo"}]},
    "moc-unknown": moc("Nope"), "moc-is-note": moc("Okonomiyaki"), "moc-below-note": moc("Japan (MOC)"),
    "moc-excluded": moc("Out (MOC)"), "moc-unreadable": moc("Gone (MOC)"),
    "parent-fits-with-moc": {"current_parent_fits": True},
    "no-parent-to-fit": {"current_parent_fits": True, "moc": None, "moc_by": None},
    "runners-up-too-many": {"runners_up": [{"name": "Food (MOC)", "reason": "r"}] * 3},
    "replaces-unknown": {"replaces": 7}, "replaces-missing": {"moc_by": "user"},
    "section-place": {"sections": [{"moc": "Cooking (MOC)"}, SECTIONS[1]]}, "section-missing": {"sections": SECTIONS[:1]},
    "heading-unknown": {"sections": [{"moc": "Cooking (MOC)", "heading": "Spain"}, SECTIONS[1]]},
    "place-heading-unknown": {"place_heading": {"parent": "Nope", "peer": "Steps"}},
    "related-too-many": {"related": [{**ROW, "path": path} for path in (RAMEN, DASHI, PIZZA, UDON)]},
    "related-not-candidate": {"related": [{**ROW, "path": PLAIN}]},
    "related-not-found": {"related": [{"path": "Recipes/Lost.md", "by": "user"}]},
    "tag-invalid": {"tags": [{**TAG, "tag": "a b"}]}, "tag-not-proposable": {"tags": [{**TAG, "tag": "private/x"}]},
    "tag-unknown": {"tags": [{**TAG, "tag": "status/open"}]},
}
OWN_NOTE = {"no-parent-to-fit": BARE, "place-heading-unknown": BARE,
            "replaces-missing": NOTE.replace("[[Food (MOC)]]", "[[Food (MOC)]], [[Plain]]")}


def test_every_finding_of_the_closed_list_has_a_case():
    of_choose = {"choice-malformed", "number-unknown", "number-twice", "choice-unknown"}
    of_the_file = {"picks-missing", "picks-not-json", "picks-too-large"}
    assert set(FINDINGS) | of_choose | of_the_file == {*connect_picks.DETAILS, "wrong-type", "unknown-key"}


@pytest.mark.parametrize("check", FINDINGS)
def test_each_finding_reaches_the_answer_and_nothing_is_stored(start, root, vault, check):
    out, gone = "Maps/Out (MOC).md", "Maps/Gone (MOC).md"
    kit.write_instance(root, ONE_PARENT if check == "replaces-missing" else SETTINGS, {"map_notes": [
        *kit.CACHE["map_notes"], kit.map_note(out, tags=("MiYo/Tomo/exclude/moc",)), kit.map_note(gone)]})
    vault.files[JAPAN] = "up:: [[Okonomiyaki]]\n" if check == "moc-below-note" else vault.files[JAPAN]
    vault.files[PATH] = OWN_NOTE.get(check, NOTE)
    run = start(**FINDINGS[check])
    before = run.files()
    answer = run.propose()
    assert check in checks(answer)
    assert all(found["detail"] for found in answer["findings"])
    assert view(root) is None and run.files() == before


def test_a_tag_the_fixed_list_does_not_hold_is_taken_once_confirmed(start):
    tag = {"tag": "status/open", "by": "user"}
    run = start(tags=[tag])
    assert checks(run.propose()) == ["tag-unknown"]
    run.pick(tags=[{**tag, "confirmed": True}])
    assert run.propose()["status"] == "ok"
    assert [item["new"] for item in run.doc()["items"] if item["kind"] == "tag"] == ["status/open"]


def test_a_tag_of_the_user_may_have_a_prefix_tomo_may_not_propose(start):
    run = start(tags=[{"tag": "#private/x", "by": "user"}]).shown()
    assert run.doc()["items"][-1]["new"] == "private/x"


@pytest.mark.parametrize("text, check", [
    (None, "picks-missing"), ("", "picks-not-json"), ("{", "picks-not-json"), ("// no\n{}", "picks-not-json"),
    ("[" * 50_000, "picks-not-json"), ("[" * 90_000 + "]" * 90_000, None), ("9" * 5_000, "picks-not-json"), (b"\xff\xfe{}", "picks-not-json"),
    (b"\xef\xbb\xbf{}", "picks-not-json"), (" " * 300_000 + "{}", "picks-too-large"), ("[]", "wrong-type"), ("null", "wrong-type"),
    ("NaN", "wrong-type"), ("{}", "missing-key")], ids=lambda value: str(value)[:12])
def test_a_picks_file_that_cannot_be_used_is_a_finding(start, root, vault, text, check):
    run = start()
    path = run.stage / "picks.json"
    path.unlink()
    if text is not None:
        path.write_bytes(text if isinstance(text, bytes) else text.encode())
    vault.events.clear()
    answer = run.propose()
    found = checks(answer)[0]
    assert found == (check or found) and answer["findings"][0]["detail"]
    assert vault.events == [] or not found.startswith("picks-"), "nothing is read for a file that says nothing"
    assert view(root) is None


ODD = [None, True, 1, 10 ** 400, "", "x", "\ud800", "\x00", MARKER * 3_000, [], [[]], [None], [{}], {}, {"name": []}, {"path": {}}]


@pytest.mark.parametrize("key", [*PICKS, "other"])
def test_no_value_in_the_picks_ends_in_an_error(start, root, key):
    run = start()
    for value in ODD:
        for picks in ({**PICKS, key: value}, {**PICKS, key: [value]}, {**PICKS, key: {"name": value, "peer": value}},
                      {**PICKS, key: [{"path": value, "tag": value, "moc": value, "name": value, "by": value, "heading": value}]}):
            run.write(json.dumps(picks))
            assert run.propose()["status"] in ("ok", "refused")


# ── Choices ──────────────────────────────────────────────────────────────────


def test_choose_changes_the_named_items_and_shows_the_whole_list(start, root):
    run = start().shown()
    before = run.doc()["items"]
    answer = run.choose("1=replace:1", "4=drop")
    assert answer == {**WALKTHROUGH, "items": [
        {**item, "choice": {1: "replace:1", 4: "drop"}.get(item["number"], item["choice"])} for item in WALKTHROUGH["items"]]}
    after = run.doc()["items"]
    assert [item for item in after if item["number"] in (2, 3, 5)] == [item for item in before if item["number"] in (2, 3, 5)]
    assert all(f"**{number}.** " in view(root) for number in range(1, 6))
    assert "- new: `up:: [[Cooking (MOC)]]`" in view(root) and "**4.** Related · dropped" in view(root)


def test_a_list_that_changes_nothing_is_not_deliverable(start, root):
    answer = start().shown().choose("1=keep", "2=drop", "3=drop", "4=drop", "5=drop")
    assert (answer["status"], answer["deliverable"]) == ("ok", False)
    assert connect_set.NO_CHANGE_NOTICE in view(root)


@pytest.mark.parametrize("word, check", [
    ("9=drop", "number-unknown"), ("4=keep", "choice-unknown"), ("1=replace:2", "choice-unknown"), ("4", "choice-malformed"),
    ("4=take", "number-twice")])
def test_one_wrong_word_changes_nothing_and_the_list_stays(start, root, vault, word, check):
    vault.files[PATH] = NOTE.replace("tags:", "# mine\ntags:")
    run = start().shown()
    before, shown = run.files(), view(root)
    assert shown.endswith(connect_set.COMMENT_NOTICE + "\n")
    vault.events.clear()
    for _ in range(2):
        assert checks(run.choose("3=drop", "4=drop", word)) == [check]
        assert run.files() == before and view(root) == shown
    assert vault.events == [], "the words are checked against the list as shown"
    assert run.choose("4=drop")["status"] == "ok" and view(root) != shown


def test_a_wrong_word_brings_no_list_back_that_was_not_there(start, root, cli):
    run = start().shown()
    cli.ok("drafts")
    assert checks(run.choose("9=drop")) == ["number-unknown"] and view(root) is None


@pytest.mark.parametrize("other", ["# Another list\n", b"\xff"])
def test_a_wrong_word_does_not_put_back_the_list_of_another_run(start, root, other):
    """All runs share one view.md."""
    run = start().shown()
    path = root / "tomo-tmp" / "connect" / "view.md"
    path.write_bytes(other if isinstance(other, bytes) else other.encode())
    assert checks(run.choose("9=drop")) == ["number-unknown"] and view(root) is None


def test_a_wrong_word_does_not_put_back_a_longer_list_of_the_same_note(start, root):
    """Two runs of one note: the list of this one is the beginning of the other."""
    short = start(tags=[]).shown()
    shorter = view(root)
    start().shown()
    assert view(root).startswith(shorter) and view(root) != shorter
    assert checks(short.choose("9=drop")) == ["number-unknown"] and view(root) is None


def test_a_stored_list_without_all_its_parts_puts_nothing_back(start, root):
    run = start().shown()
    cm.write_file(run.stage, "items.json", {key: value for key, value in run.doc().items() if key != "notes"})
    assert checks(run.choose("9=drop")) == ["number-unknown"] and view(root) is None


def test_a_wrong_word_removes_the_views_of_the_other_commands(start, root):
    run = start().shown()
    shown, other = view(root), root / "tomo-tmp" / "amend" / "view.md"
    other.parent.mkdir()
    other.write_text("x", encoding="utf-8")
    run.choose("9=drop")
    assert view(root) == shown and not other.exists()


def test_choose_does_not_take_over_picks_it_was_not_given(start, vault, monkeypatch):
    """Only ``propose`` says which picks.json the list belongs to, also when the file changes while ``choose`` reads."""
    run = start().shown()
    read = vault.read_note

    def edited(path):
        run.pick(tags=[TAG])
        return read(path)
    monkeypatch.setattr(vault, "read_note", edited)
    assert run.choose("4=drop")["status"] == "ok"
    assert run.choose("4=take") == CHANGED


def test_choose_without_a_word_is_a_bad_call(start, cli):
    assert cli.run("choose", "--stem", start().stem)[0] == 2


def test_another_proposal_keeps_the_choices_of_the_same_items(start):
    run = start().shown()
    run.choose("1=replace:1", "4=drop")
    run.pick(related=[*PICKS["related"], {"path": PLAIN, "by": "user"}], tags=[TAG])
    run.propose()
    assert run.choices() == {1: "replace:1", 2: "take", 3: "take", 4: "drop", 6: "take", 7: "take"}


CHANGED = {"status": "refused", "problem": "picks-changed"}


def test_choose_is_refused_when_the_picks_are_not_those_of_the_list(start, root, vault):
    run = start()
    vault.events.clear()
    assert run.choose("4=drop") == CHANGED, "no list was shown yet"
    run.shown()
    run.pick(tags=[TAG])
    before = run.files()
    vault.events.clear()
    assert run.choose("9=drop") == CHANGED and vault.events == []
    assert run.files() == before and view(root) is None
    run.pick(tags=3)
    assert checks(run.propose()) == ["wrong-type"]
    assert run.choose("4=drop") == CHANGED, "a refused proposal showed no list"
    (run.stage / "picks.json").unlink()
    assert run.choose("4=drop") == CHANGED


def asks_for_a_heading(start, vault):
    """Both related notes are dropped; the heading they would need is gone from the note."""
    vault.files[PATH] = BARE.replace("# Okonomiyaki\n", "# Okonomiyaki\n\nup:: [[Food (MOC)]]\n")
    run = start(place_heading={"peer": "Steps"}).shown()
    run.choose("3=drop", "4=drop")
    run.pick(place_heading={})
    assert run.propose()["status"] == "ok"
    return run


def test_words_wait_for_the_heading(start, root, vault):
    run = asks_for_a_heading(start, vault)
    assert run.choose("3=take", "5=drop") == {
        "status": "needs-place", "relationship": "peer", "headings": ["Okonomiyaki", "Steps"]}
    assert view(root) is None
    run.pick(place_heading={"peer": "Steps"})
    assert run.propose()["status"] == "ok"
    assert run.choices() == {1: "add", 2: "take", 3: "take", 4: "drop", 5: "drop"}


def test_words_wait_for_a_correction_of_the_picks(start, root, vault):
    run = start().shown()
    vault.files[COOKING] = vault.files[COOKING].replace("## Japan", "## Nippon")
    assert checks(run.choose("1=replace:1", "5=drop")) == ["heading-unknown"]
    assert view(root) is None
    run.pick(sections=[{"moc": "Cooking (MOC)", "heading": "Nippon"}, SECTIONS[1]])
    run.propose()
    assert run.choices() == {1: "replace:1", 2: "take", 3: "take", 4: "take", 5: "drop"}


# ── Notes the user names ─────────────────────────────────────────────────────


def _named(path):
    return {"related": [{"path": path, "by": "user"}], "tags": []}


def test_a_note_the_user_names_is_looked_up(start, vault):
    run = start(**_named(PLAIN))
    vault.events.clear()
    run.propose()
    assert [item["new"] for item in run.doc()["items"] if item["kind"] == "related"] == ["[[Plain]]"]
    assert [event for event in vault.events if event[1] == PLAIN] == [("read_frontmatter", PLAIN)]


@pytest.mark.parametrize("error", [None, KadoNotFoundError("NOT_FOUND"), KadoToolError("x", "FORBIDDEN")], ids=repr)
def test_one_kado_does_not_show_is_a_finding(start, vault, error):
    path = PLAIN if error else "Recipes/Lost.md"
    vault.fail[("read_frontmatter", path)] = error
    answer = start(**_named(path)).propose()
    assert [(found["check"], found["item"]) for found in answer["findings"]] == [("related-not-found", "related[0]")]


@pytest.mark.parametrize("path", ["../x.md", "Recipes/Plain", "/etc/x.md"])
def test_one_that_is_no_vault_path_is_not_asked_for(start, vault, path):
    run = start(**_named(path))
    vault.events.clear()
    assert checks(run.propose()) == ["related-not-found"]
    assert not [event for event in vault.events if event[1] == path]


# ── Links Kado does not know ─────────────────────────────────────────────────


def test_without_the_links_of_the_note_a_parent_is_unknown(start, root, vault):
    run = start()
    vault.fail[("graph", PATH)] = KadoToolError("x", "FORBIDDEN")
    answer = run.propose()
    assert {"note": "links-unknown", "item": ""} in answer["notes"]
    assert "`[[Food (MOC)]]` is unknown: Kado gave no answer" in view(root)
    assert connect_set.WORDS["links-unknown"] in view(root)
    assert "is no MOC" not in view(root) and "leads to no note" not in view(root)
    del vault.fail[("graph", PATH)]
    answer = run.propose()
    assert answer == WALKTHROUGH and "unknown" not in view(root), "the answer can be there by then"


# ── What can fail ────────────────────────────────────────────────────────────

CALLS = [("read_note", PATH), ("read_frontmatter", PATH), ("graph", PATH), ("read_note", COOKING), ("graph", COOKING),
         ("read_note", FOOD), ("graph", FOOD), ("search_by_name", "Cooking (MOC)"), ("search_by_name", "Ramen"),
         ("search_by_name", "Dashi")]


def test_propose_asks_kado_this_and_nothing_else(start, vault):
    """The count of the note's own name is the stored one."""
    run = start()
    vault.events.clear()
    run.propose()
    assert sorted(vault.events) == sorted(CALLS)
    assert vault.min_interval == 0.3


@pytest.mark.parametrize("error", STOPS, ids=lambda error: type(error).__name__)
@pytest.mark.parametrize("call", [*CALLS, ("read_frontmatter", PLAIN)], ids=str)
def test_a_failing_kado_is_exit_1_and_changes_nothing(start, cli, root, vault, error, call):
    run = start(related=[*PICKS["related"], {"path": PLAIN, "by": "user"}]).shown()
    before = run.files()
    vault.fail[call] = error
    for argv in (["propose", "--stem", run.stem], ["choose", "--stem", run.stem, "4=drop"]):
        assert cli.run(*argv) == (1, "", f"connect-instructions: Kado failed ({type(error).__name__})\n")
        assert run.files() == before and view(root) is None


@pytest.mark.parametrize("call", CALLS[:2], ids=str)
def test_a_note_that_is_gone_is_unreadable(start, root, vault, call):
    run = start().shown()
    before = run.files()
    vault.fail[call] = KadoNotFoundError("NOT_FOUND")
    for answer in (run.propose(), run.choose("4=drop")):
        assert answer == {"status": "refused", "problem": "unreadable"}
    assert run.files() == before and view(root) is None


@pytest.mark.parametrize("argv", [["propose"], ["choose", "4=drop"]], ids=lambda argv: argv[0])
def test_a_frozen_run_gets_no_other_list(start, cli, vault, argv):
    run = start().shown()
    meta = cm.read_meta(run.stage)
    meta.steps_done = ["instructions_json"]
    cm.write_meta(run.stage, meta)
    vault.events.clear()
    code, out, err = cli.run(*argv, "--stem", run.stem)
    assert (code, out) == (2, "") and "frozen" in err and vault.events == []


@pytest.mark.parametrize("damage", ["{", "[]", '{"items": [3]}', '{"items": [{}]}', '{"items": [], "from_moc": 1}'])
@pytest.mark.parametrize("argv", [["propose"], ["choose", "4=drop"]], ids=lambda argv: argv[0])
def test_a_damaged_list_is_exit_2(start, cli, argv, damage):
    run = start().shown()
    (run.stage / "items.json").write_text(damage, encoding="utf-8")
    assert cli.run(*argv, "--stem", run.stem) == (2, "", "connect-instructions: stage unusable (MetaError)\n")


@pytest.mark.parametrize("error, answer", [
    (OSError("full"), (2, "", "connect-instructions: local I/O failed (OSError)\n")),
    (UnicodeEncodeError("utf-8", "x", 0, 1, MARKER), (2, "", "connect-instructions: stage unusable (UnicodeEncodeError)\n")),
    (KeyboardInterrupt(), None)], ids=lambda value: type(value).__name__)
@pytest.mark.parametrize("command", ["propose", "choose"])
@pytest.mark.parametrize("broken", ["view.md", "items.json", "meta.json"])
def test_a_write_that_fails_leaves_no_view_of_a_list_that_is_not_stored(
        start, cli, root, monkeypatch, broken, command, error, answer):
    """Choices that nobody was shown must not be stored, or the next delivery would take them. Each write that fails has
    replaced its file already, which is the worst moment for Ctrl-C."""
    run = start().shown()
    before, calls = run.files()["items.json"], []
    run.pick(**({"tags": []} if command == "propose" else {}))
    with monkeypatch.context() as patched:
        for module in (cm, cm.amend_meta):
            write = module.atomic_write_text

            def failing(path, text, write=write):
                calls.append(path.name)
                if path.name == broken and broken == "view.md":
                    write(path, text)
                if path.name == broken:
                    raise error
                write(path, text)
            patched.setattr(module, "atomic_write_text", failing)
        argv = ["propose", "--stem", run.stem] if command == "propose" else ["choose", "--stem", run.stem, "4=drop"]
        if broken == "meta.json" and command == "choose":
            assert cli.run(*argv)[0] == 0 and broken not in calls, "choose records no picks"
            return
        if answer is None:
            with pytest.raises(KeyboardInterrupt):
                cli.run(*argv)
        else:
            assert cli.run(*argv) == answer
    assert view(root) is None and run.files()["items.json"] == before
    if command == "propose" and broken == "items.json":
        assert run.choose("4=drop") == CHANGED, "the new picks are not those of the old list"


def test_a_record_that_fails_at_the_end_belongs_to_no_list(start, cli, root, monkeypatch):
    """The list is stored by then, but nobody can say that it was shown."""
    run = start().shown()
    run.pick(tags=[])
    write, seen = cm.amend_meta.atomic_write_text, []

    def second_fails(path, text):
        seen.append(path.name)
        if seen.count("meta.json") == 2:
            raise OSError("full")
        write(path, text)
    with monkeypatch.context() as patched:
        patched.setattr(cm.amend_meta, "atomic_write_text", second_fails)
        assert cli.run("propose", "--stem", run.stem)[0] == 2
    assert view(root) is None and run.choose("4=drop") == CHANGED


def test_an_edit_while_propose_reads_is_not_recorded_as_shown(start, root, vault, monkeypatch):
    run = start()
    read = vault.read_note

    def edited(path):
        run.pick(tags=[TAG])
        return read(path)
    with monkeypatch.context() as patched:
        patched.setattr(vault, "read_note", edited)
        assert run.propose() == WALKTHROUGH
    assert "topic/cooking/japan" in view(root)
    assert run.choose("4=drop") == CHANGED


# ── Privacy ──────────────────────────────────────────────────────────────────


def test_note_text_goes_into_the_list_and_not_to_stdout(start, cli, root, vault):
    vault.files[PATH] = NOTE.replace("recipe", f"recipe, {MARKER}") + f"\n{MARKER}\n"
    vault.files[COOKING] = vault.files[COOKING].replace("- [[Ramen]]\n", f"- [[Ramen]] {MARKER}\n")
    run = start()
    outputs = [cli.run("propose", "--stem", run.stem)]
    assert MARKER in view(root)
    outputs += [cli.run("choose", "--stem", run.stem, "4=drop"), cli.run("choose", "--stem", run.stem, f"4={MARKER}")]
    assert [code for code, _, _ in outputs] == [0, 0, 0]
    assert not any(MARKER in out + err for _, out, err in outputs)


# ── Real processes, and the budget of the whole run ──────────────────────────


def test_the_whole_run_as_processes(root):
    """Nothing is kept between the calls but the files."""
    script = kit.Process(root, kit.files())
    before = script.files()
    run = Run(script, root)
    assert run.propose() == WALKTHROUGH
    assert run.choose("1=replace:1", "4=drop")["items"][3]["choice"] == "drop"
    assert "**4.** Related · dropped" in view(root)
    assert run.propose()["items"][0]["choice"] == "replace:1"
    assert script.files() == before


def test_at_most_40_calls_until_the_list(cli, root, vault):
    """One parent, two MOCs looked at, one shared tag, twelve candidates, three related picks; plain ASCII names."""
    vault.files[PATH] = NOTE.replace("recipe", "topic/cooking")
    vault.files.update({f"N/Note {n:02}.md": "---\ntags: [topic/cooking]\n---\nText\n" for n in range(20)})
    vault.files[COOKING] = "## Japan\n- [[Ramen]]\n- [[Dashi]]\n- [[Udon]]\n- [[Pizza]]\n"
    calls = [cli.calls("find", "--name", "Okonomiyaki")[1]]
    answer, count = cli.calls("new", "--target", PATH)
    stem = answer["stem"]
    calls += [count, cli.calls("look", "--stem", stem, "--moc", "Cooking (MOC)", "--moc", "Japan (MOC)")[1]]
    answer, count = cli.calls("candidates", "--stem", stem, "--moc", "Cooking (MOC)", "--section", "Japan")
    assert answer["count"] == 12
    related = [{**ROW, "path": path} for path in (RAMEN, DASHI, UDON)]
    cm.write_file(cm.stage_dir(root, stem), "picks.json", {**PICKS, "related": related})
    answer, last = cli.calls("propose", "--stem", stem)
    assert [item["kind"] for item in answer["items"]] == ["parent", "entry", "related", "related", "related", "tag"]
    calls += [count, last]
    assert calls == [1, 5, 6, 16, 11] and sum(calls) <= 40


def test_the_limit_of_the_file_is_far_above_a_real_one():
    assert len(json.dumps(PICKS)) * 20 < connect_now.MAX_PICKS_BYTES
