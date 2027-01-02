#!/usr/bin/env python3
# version: 0.5.0
"""tests/test_connect_deliver.py — deliver and drop of connect-instructions.py on a fake vault (spec 053 T3.4).

F8-AC1 to F8-AC3, F8-AC7, F8-AC8, F9-AC2 to F9-AC5, F2-AC5 and F7-AC5 through the command. Every Kado call and every
local write of a delivery fails once, and the next call finishes it: no file is written twice. What the comparison of
each item covers is tested in test_connect_items.py, the set itself in test_connect_set.py.
"""
from __future__ import annotations

import json

import pytest

import connect_vault_kit as kit
from connect_items_kit import PICKS, PLAIN
from connect_vault_kit import COOKING, DASHI, FOOD, INBOX, JAPAN, NOTE, PATH, RAMEN, Run

from kado_conflict_payloads import conflict_error  # noqa: E402
from lib import connect_meta as cm, connect_set, set_check  # noqa: E402
from lib.kado_client import (  # noqa: E402
    _ENDPOINT_NOT_FOUND, KadoAuthError, KadoConnectionError, KadoError, KadoNotFoundError, KadoRateLimitError, KadoToolError,
)
from note_fake_vault import Killed  # noqa: E402

MARKER = "zzpriv_note_53d"
STOPS = [KadoConnectionError("x"), KadoAuthError("x"), KadoRateLimitError("x", 429), KadoNotFoundError(_ENDPOINT_NOT_FOUND),
         conflict_error("modified-mismatch")]
HIDDEN = [KadoNotFoundError("NOT_FOUND"), KadoToolError("x", "FORBIDDEN")]
CHANGED_PICKS = {"status": "refused", "problem": "picks-changed"}
CHANGES = [
    {"number": 1, "kind": "parent", "choice": "add", "value": "Cooking (MOC)"},
    {"number": 2, "kind": "entry", "choice": "take", "value": "Cooking (MOC)"},
    {"number": 3, "kind": "related", "choice": "take", "value": "[[Ramen]]"},
    {"number": 4, "kind": "related", "choice": "take", "value": "[[Dashi]]"},
    {"number": 5, "kind": "tag", "choice": "take", "value": "topic/cooking/japan"}]
LINE = "up:: [[Food (MOC)]]"
REPORT = {"target": PATH, "moc": COOKING, "changes": CHANGES}


@pytest.fixture
def root(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    kit.write_instance(tmp_path)
    return tmp_path


@pytest.fixture
def vault():
    return kit.Vault(kit.files(**{PLAIN: "Plain.\n"}))


@pytest.fixture
def cli(root, vault, monkeypatch, capsys):
    module = kit.load_script()
    monkeypatch.setattr(module, "KadoClient", vault)
    return kit.Command(module, vault, capsys)


@pytest.fixture
def start(cli, root):
    return lambda **changes: Run(cli, root, **changes)


def view(root) -> str | None:
    path = root / "tomo-tmp" / "connect" / "view.md"
    return path.read_text(encoding="utf-8") if path.exists() else None


def edit(vault, path, old, new):
    assert vault.text(path).count(old) == 1
    vault.files[path] = vault.text(path).replace(old, new)


def delivered(run, stem=None, **more) -> dict:
    js, md = run.inbox(stem)
    return {"status": "delivered", "instructions_json": js, "instructions_md": md, **REPORT, **more}


def actions(vault, run, stem=None) -> list:
    return json.loads(vault.text(run.inbox(stem)[0]))["actions"]


def inbox(vault) -> list:
    return sorted(path for path in vault.files if path.startswith(INBOX))


def call(run, *flags):
    """``(exit code, answer or None, stderr)`` of a delivery."""
    code, out, err = run.cli.run("deliver", "--stem", run.stem, *flags)
    return code, json.loads(out) if out else None, err


def stopped(run, vault, method, error=KadoConnectionError("x")):
    """A delivery that stopped at one upload: ``write_file`` is the set, ``write_note`` the readable file."""
    path = run.inbox()[0 if method == "write_file" else 1]
    vault.fail[(method, path)] = error
    code, answer, err = call(run)
    del vault.fail[(method, path)]
    step = cm.STEPS[0 if method == "write_file" else 1]
    assert (code, answer) == (1, {"status": "failed", "frozen": True, "step": step, "stem": run.stem})
    assert cm.read_meta(run.stage).frozen()
    assert err == f"connect-instructions: delivery failed at {step} ({type(error).__name__})\n"
    return run


# ── Delivered ────────────────────────────────────────────────────────────────


def test_deliver_writes_both_files_and_removes_every_copy(start, root, vault):
    run = start().shown()
    js, md = run.inbox()
    before = dict(vault.files)
    assert run.deliver() == delivered(run)
    assert vault.writes == [js, md], "the set first: without it the readable file says nothing"
    assert {path: text for path, text in vault.files.items() if path not in (js, md)} == before
    assert not run.stage.exists() and view(root) is None
    assert [path.name for path in cm.stage_root(root).iterdir()] == []
    assert set_check.schema_checked() and set_check.set_failures(json.loads(vault.text(js))) == []
    assert "sources: []" in vault.text(md)


def test_only_the_taken_items_are_in_the_set(start, vault):
    run = start().shown()
    run.choose("1=keep", "3=drop", "5=drop")
    answer = run.deliver()
    assert answer["moc"] == FOOD, "the entry goes into the MOC that is kept"
    assert answer["changes"] == [{**CHANGES[1], "value": "Food (MOC)"}, CHANGES[3]]
    assert len(actions(vault, run)) == 2, "the entry and the related line"
    text = vault.text(run.inbox()[0])
    assert "Dashi" in text and "Ramen" not in text and "topic/" not in text and "Cooking" not in text


def test_without_parent_and_entry_no_moc_is_named(start):
    run = start().shown()
    run.choose("1=keep", "2=drop")
    answer = run.deliver()
    assert answer["moc"] is None and [row["number"] for row in answer["changes"]] == [3, 4, 5]


# ── The old MOC ──────────────────────────────────────────────────────────────


@pytest.mark.parametrize("listed, choice, named", [
    (True, "1=replace:1", True), (False, "1=replace:1", False), (True, "1=add", False), (True, "1=keep", False)])
def test_the_old_moc_is_named_when_it_still_lists_the_note(start, vault, listed, choice, named):
    vault.files[FOOD] += "- [[Okonomiyaki|a pancake]]\n" if listed else ""
    run = start().shown()
    run.choose(choice)
    answer = run.deliver()
    assert answer["status"] == "delivered" and answer.get("old_moc_lists") == (FOOD if named else None)
    assert ("old_moc_lists" in answer) is named
    if choice == "1=replace:1":
        assert answer["changes"][0] == {**CHANGES[0], "choice": "replace:1", "replaces": "Food (MOC)"}


@pytest.mark.parametrize("lists, named", [(FOOD, None), (JAPAN, JAPAN)])
def test_only_the_parent_that_goes_is_named(start, vault, lists, named):
    """The other parent lists the note rightly."""
    edit(vault, PATH, LINE, f"{LINE}, [[Japan (MOC)]]")
    vault.files[lists] += "- [[Okonomiyaki]]\n"
    run = start(sections=[*PICKS["sections"], {"moc": "Japan (MOC)", "heading": "Recipes"}]).shown()
    run.choose("1=replace:2")
    answer = run.deliver()
    assert answer["changes"][0]["replaces"] == "Japan (MOC)" and answer.get("old_moc_lists") == named


def test_an_old_moc_nobody_knows_the_links_of_is_not_named(start, vault):
    vault.files[FOOD] += "- [[Okonomiyaki]]\n"
    vault.fail[("graph", FOOD)] = HIDDEN[1]
    run = start().shown()
    run.choose("1=replace:1")
    assert "old_moc_lists" not in run.deliver()


# ── Compared again ───────────────────────────────────────────────────────────

CONFLICTS = {
    "parent line": (lambda v: edit(v, PATH, LINE, f"{LINE}, [[Plain]]"), [1]),
    "related line": (lambda v: edit(v, PATH, LINE, f"{LINE}\n> related:: [[Udon]]"), [3, 4]),
    "tags": (lambda v: edit(v, PATH, "recipe", "recipe, dinner"), [5]),
    "heading of the entry": (lambda v: edit(v, COOKING, "## Japan", "## Nippon"), [2]),
    "already listed": (lambda v: edit(v, COOKING, "- [[Dashi]]", "- [[Dashi]]\n- [[Okonomiyaki]]"), [2]),
    "MOC gone": (lambda v: v.files.pop(COOKING), [1, 2]),
    "related note gone": (lambda v: v.files.pop(DASHI), [4]),
    "namesake of the note": (lambda v: v.files.update({"Old/Okonomiyaki.md": "x\n"}), [2]),
    "namesake of a related note": (lambda v: v.files.update({"Old/Ramen.md": "x\n"}), [3]),
}


@pytest.mark.parametrize("name", CONFLICTS)
def test_what_no_longer_fits_is_shown_again_alone(start, root, vault, name):
    """F8-AC2: nothing is written, every choice stays, and the next approval delivers."""
    change, numbers = CONFLICTS[name]
    run = start().shown()
    run.choose("1=replace:1") if name == "tags" else None
    choices = run.choices()
    change(vault)
    assert run.deliver() == {"status": "changed", "numbers": numbers, "deliverable": True}
    assert vault.writes == [] and not cm.read_meta(run.stage).frozen()
    assert {n: c for n, c in run.choices().items() if c is not None} == {
        n: c for n, c in choices.items() if run.choices()[n] is not None}
    assert all(f"**{number}.** " in view(root) for number in choices)
    answer = run.deliver()
    assert answer["status"] == "delivered" and vault.writes == list(run.inbox())


ELSEWHERE = {
    "text of the note": (PATH, "Fry it.", "Fry it twice."), "another section": (COOKING, "- [[Pizza]]", "- [[Pasta]]"),
    "a neighbour": (COOKING, "- [[Ramen]]", "- [[Ramen]]\n- [[Soba]]"), "the old MOC": (FOOD, "- [[Tea]]", "- [[Sake]]")}


@pytest.mark.parametrize("name", ELSEWHERE)
def test_text_elsewhere_reopens_nothing(start, vault, name):
    """F8-AC3."""
    run = start().shown()
    edit(vault, *ELSEWHERE[name])
    assert run.deliver() == delivered(run)


@pytest.mark.parametrize("error", HIDDEN, ids=repr)
def test_a_related_note_kado_hides_now_is_blocked(start, root, vault, error):
    run = start().shown()
    vault.fail[("read_frontmatter", RAMEN)] = error
    assert run.deliver() == {"status": "changed", "numbers": [3], "deliverable": True}
    assert "no note has this path any more" in view(root)
    answer = run.deliver()
    assert [row["number"] for row in answer["changes"]] == [1, 2, 4, 5] and "Ramen" not in vault.text(run.inbox()[0])


def gone_after_deliver(run, vault, path=RAMEN, number=3):
    """``deliver`` has shown that the related note is not there any more."""
    text = vault.files.pop(path)
    assert run.deliver()["numbers"] == [number]
    vault.events.clear()
    return text


def lookups(vault) -> list:
    return [path for method, path in vault.events if method == "read_frontmatter" and path != PATH]


def related(run) -> list:
    return [(item["state"], item["cause"], item["choice"]) for item in run.doc()["items"] if item["kind"] == "related"]


@pytest.mark.parametrize("picks, path", [
    ({}, RAMEN), ({"related": [{"path": PLAIN, "by": "user"}, PICKS["related"][1]]}, PLAIN)], ids=["by tomo", "by the user"])
def test_a_note_that_is_gone_stays_blocked_while_the_user_chooses(start, root, vault, picks, path):
    """The user did nothing wrong, so there is no finding, and the next delivery does not stop there again."""
    run = start(**picks).shown()
    gone_after_deliver(run, vault, path)
    answer = run.choose("5=drop")
    assert (answer["status"], answer["deliverable"]) == ("ok", True)
    assert related(run) == [("blocked", "related-not-found", "take"), ("open", None, "take")]
    assert lookups(vault) == [path], "only the blocked one is asked for"
    assert "no note has this path any more" in view(root)
    assert [row["number"] for row in run.deliver()["changes"]] == [1, 2, 4]


def test_choose_still_tells_what_the_list_did_not_show(start, vault):
    """Only the note the user was told about is let through."""
    user = {"path": PLAIN, "by": "user"}
    run = start(related=[*PICKS["related"], user]).shown()
    gone_after_deliver(run, vault, number=4)
    del vault.files[PLAIN]
    inventory = cm.read_file(run.stage, "inventory.json")
    inventory["tag_prefixes"][0]["proposable"] = False
    cm.write_file(run.stage, "inventory.json", inventory)
    findings = run.choose("5=drop")["findings"]
    assert {(found["check"], found["item"]) for found in findings} == {
        ("related-not-found", "related[2]"), ("tag-not-proposable", "tags[0]")}


def test_propose_still_wants_the_picks_corrected(start, root, vault):
    run = start().shown()
    gone_after_deliver(run, vault)
    answer = run.propose()
    assert [(found["check"], found["item"]) for found in answer["findings"]] == [("related-not-found", "related[0]")]
    assert lookups(vault) == [RAMEN] and view(root) is None
    run.pick(related=PICKS["related"][1:])
    assert [item["number"] for item in run.propose()["items"]] == [1, 2, 4, 5]


@pytest.mark.parametrize("command", ["choose", "propose"])
def test_a_note_that_is_back_opens_its_item(start, vault, command):
    run = start().shown()
    vault.files[RAMEN] = gone_after_deliver(run, vault)
    assert (run.choose("5=drop") if command == "choose" else run.propose())["status"] == "ok"
    assert related(run) == [("open", None, "take")] * 2


def test_choose_asks_for_no_note_that_was_there(start, vault):
    """One that goes only now is told by ``deliver``."""
    run = start().shown()
    del vault.files[RAMEN]
    vault.events.clear()
    assert run.choose("5=drop")["status"] == "ok" and lookups(vault) == []


def test_a_lookup_that_fails_changes_nothing(start, vault):
    run = start().shown()
    gone_after_deliver(run, vault)
    before = run.files()
    vault.fail[("read_frontmatter", RAMEN)] = STOPS[0]
    assert run.cli.run("choose", "--stem", run.stem, "5=drop")[0] == 1 and run.files() == before


@pytest.mark.parametrize("key", [None, [], {}])
def test_a_damaged_key_of_a_blocked_item_is_exit_2(start, vault, key):
    run = start().shown()
    gone_after_deliver(run, vault)
    doc = run.doc()
    doc["items"][2]["key"] = key
    cm.write_file(run.stage, "items.json", doc)
    assert run.cli.run("choose", "--stem", run.stem, "5=drop") == (
        2, "", "connect-instructions: stage unusable (MetaError)\n")


def test_the_list_after_a_namesake_keeps_the_link_it_showed(start, root, vault):
    """The new count is kept, or the next ``choose`` would show the short link again."""
    run = start().shown()
    vault.files["Old/Okonomiyaki.md"] = "x\n"
    assert run.deliver()["numbers"] == [2]
    full = "`- [[Recipes/Okonomiyaki|Okonomiyaki]]`"
    assert full in view(root)
    run.choose("4=drop")
    assert full in view(root)
    assert run.deliver()["status"] == "delivered"


def test_everything_done_by_hand_is_nothing(start, root, vault):
    run = start().shown()
    vault.files[PATH] = NOTE.replace("recipe", "recipe, topic/cooking/japan").replace(
        LINE, f"{LINE}, [[Cooking (MOC)]]\n> related:: [[Ramen]], [[Dashi]]")
    vault.files[COOKING] += "- [[Okonomiyaki]]\n"
    answer = run.deliver()
    assert set(answer) == {"status", "reasons"} and answer["status"] == "nothing" and len(answer["reasons"]) == 5
    assert vault.writes == [] and view(root) is None and run.stage.exists()
    assert set(run.choices().values()) == {None}, "the stored list says so too"


def test_a_list_that_changes_nothing_is_not_delivered(start, vault):
    run = start().shown()
    run.choose("1=keep", "2=drop", "3=drop", "4=drop", "5=drop")
    assert run.deliver() == {"status": "changed", "numbers": [], "deliverable": False}
    assert vault.writes == []


def test_everything_done_at_propose_leaves_no_inbox_file(start, vault):
    """F7-AC5: there is no list, so there is nothing ``deliver`` could take for approved."""
    run = start()
    vault.files[PATH] = NOTE.replace("recipe", "topic/cooking/japan").replace(
        LINE, f"{LINE}, [[Cooking (MOC)]]\n> related:: [[Ramen]], [[Dashi]]")
    vault.files[COOKING] += "- [[Okonomiyaki]]\n"
    assert run.propose()["status"] == "nothing"
    assert run.deliver() == CHANGED_PICKS
    assert run.drop() == {"status": "ok", "removed": True, "landed": []}
    assert inbox(vault) == [] and vault.writes == []


def test_choices_nobody_was_shown_are_shown_first(start, root, vault):
    """The words were right, then a section was missing: that list was never on the screen."""
    run = start().shown()
    edit(vault, COOKING, "## Japan", "## Nippon")
    assert run.choose("5=drop")["status"] == "refused"
    edit(vault, COOKING, "## Nippon", "## Japan")
    assert run.deliver() == {"status": "changed", "numbers": [], "deliverable": True}
    assert "**5.** Tag · dropped" in view(root) and vault.writes == []
    assert len(run.deliver()["changes"]) == 4


COMMENTED = ("tags: [recipe]", "# mine\ntags: [recipe]")


def test_a_comment_that_came_since_is_told_before_the_delivery(start, root, vault):
    """F5-AC7: Obsidian drops it, and the list the user approved did not say so."""
    run = start().shown()
    edit(vault, PATH, *COMMENTED)
    assert connect_set.COMMENT_NOTICE not in view(root)
    assert run.deliver() == {"status": "changed", "numbers": [], "deliverable": True}
    assert connect_set.COMMENT_NOTICE in view(root) and vault.writes == []
    assert run.deliver() == delivered(run), "told once"


@pytest.mark.parametrize("when", ["no property changes", "told by propose", "told by choose"])
def test_a_comment_stops_nothing_else(start, vault, when):
    if when == "told by propose":
        edit(vault, PATH, *COMMENTED)
    run = start().shown()
    if when != "told by propose":
        edit(vault, PATH, *COMMENTED)
        run.choose("5=drop" if when == "no property changes" else "4=drop")
    assert run.deliver()["status"] == "delivered"


def test_a_comment_after_the_tag_was_dropped_stops_nothing(start, vault):
    run = start().shown()
    run.choose("5=drop")
    edit(vault, PATH, *COMMENTED)
    assert run.deliver()["status"] == "delivered"


# ── Refused ──────────────────────────────────────────────────────────────────


def test_picks_that_were_not_shown_are_not_delivered(start, root, vault):
    run = start()
    vault.events.clear()
    assert run.deliver() == CHANGED_PICKS, "no list was shown yet"
    run.shown()
    run.pick(tags=[])
    before = run.files()
    vault.events.clear()
    assert run.deliver() == CHANGED_PICKS and vault.events == [] and run.files() == before and view(root) is None
    (run.stage / "picks.json").unlink()
    assert run.deliver() == CHANGED_PICKS


def test_an_edit_while_deliver_reads_is_not_delivered(start, vault, monkeypatch):
    run = start().shown()
    read = vault.read_note

    def edited(path):
        run.pick(tags=[])
        return read(path)
    monkeypatch.setattr(vault, "read_note", edited)
    assert run.deliver() == delivered(run)


def test_a_finding_about_the_picks_is_passed_on(start, root, vault):
    """The configuration was changed since: Tomo may not propose this prefix any more."""
    run = start().shown()
    inventory = cm.read_file(run.stage, "inventory.json")
    inventory["tag_prefixes"][0]["proposable"] = False
    cm.write_file(run.stage, "inventory.json", inventory)
    answer = run.deliver()
    assert answer["status"] == "refused" and [f["check"] for f in answer["findings"]] == ["tag-not-proposable"]
    assert vault.writes == [] and view(root) is None


@pytest.mark.parametrize("call_", [("read_note", PATH), ("read_frontmatter", PATH)], ids=str)
@pytest.mark.parametrize("error", HIDDEN, ids=repr)
def test_a_note_that_is_gone_is_unreadable(start, vault, call_, error):
    run = start().shown()
    before = run.files()
    vault.fail[call_] = error
    assert run.deliver() == {"status": "refused", "problem": "unreadable"}
    assert run.files() == before and vault.writes == []


# ── The name ─────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("taken", [0, 1], ids=["set", "readable file"])
def test_a_taken_name_writes_nothing_and_a_new_one_helps(start, vault, taken):
    """F8-AC7: also when only the second name is taken, the first file is not written."""
    run = start().shown()
    path = run.inbox()[taken]
    vault.files[path] = "mine\n"
    for _ in range(2):
        assert call(run) == (3, {"status": "exists", "exists_path": path, "frozen": False, "step": cm.STEPS[taken],
                                 "stem": run.stem}, "")
        assert vault.writes == [] and not cm.read_meta(run.stage).frozen()
    answer = run.deliver("--restem")
    stem = answer["instructions_json"].removeprefix(INBOX).removesuffix("_instructions.json")
    assert stem != run.stem and answer == delivered(run, stem)
    assert vault.text(path) == "mine\n" and vault.writes == list(run.inbox(stem))
    assert json.loads(vault.text(run.inbox(stem)[0]))["md_peer"] == f"{stem}_instructions"
    assert cm.list_stages(run.root) == cm.ConnectListing([], [])


def test_restem_compares_before_it_moves(start, vault):
    run = start().shown()
    edit(vault, PATH, "recipe", "recipe, dinner")
    assert run.deliver("--restem")["status"] == "changed"
    assert run.stage.exists() and len(list(cm.stage_root(run.root).iterdir())) == 2, "the stage and its view"


def test_a_restem_that_leaves_the_old_stage_never_writes_two_sets(start, root, vault, monkeypatch):
    run = start().shown()
    with monkeypatch.context() as patched:
        patched.setattr(cm.shutil, "rmtree", lambda *_, **__: (_ for _ in ()).throw(PermissionError("x")))
        assert call(run, "--restem") == (2, None, "connect-instructions: local I/O failed (PermissionError)\n")
    stems = [path.name for path in cm.stage_root(root).iterdir()]
    assert len(stems) == 2 and run.stem in stems
    for run.stem in stems:
        call(run)
    assert len(vault.writes) == 2, "one set and its readable file"


@pytest.mark.parametrize("call_, landed", [("write_file", True), ("write_note", False), ("write_note", True)])
def test_restem_is_refused_once_a_file_landed(start, vault, monkeypatch, call_, landed):
    run = start().shown()
    if landed:
        with monkeypatch.context() as patched:
            fails_after_writing(vault, patched, call_, KadoConnectionError("x"))
            call(run)
    else:
        stopped(run, vault, call_)
    writes, files = list(vault.writes), run.files()
    code, answer, err = call(run, "--restem")
    assert (code, answer) == (2, None) and err == "connect-instructions: --restem refused: the draft is frozen (deliver or drop it)\n"
    assert vault.writes == writes and run.files() == files


def test_restem_is_allowed_when_the_first_file_did_not_land(start, vault):
    run = stopped(start().shown(), vault, "write_file")
    answer = run.deliver("--restem")
    assert answer["status"] == "delivered" and answer["instructions_json"] not in run.inbox()
    assert sorted(vault.writes) == inbox(vault) and len(vault.writes) == 2


def test_a_name_that_cannot_be_checked_names_the_new_stem(start, vault, monkeypatch):
    """After --restem the run has another stem, and the next call needs it."""
    run = start().shown()
    monkeypatch.setattr(vault, "path_exists", lambda path: (_ for _ in ()).throw(KadoConnectionError("x")))
    code, answer, _ = call(run, "--restem")
    (draft,) = cm.list_stages(run.root).drafts
    assert (code, answer) == (1, {"status": "failed", "frozen": False, "step": "instructions_json", "stem": draft["stem"]})
    assert draft["stem"] != run.stem and not draft["frozen"]


# ── Every Kado call fails once ───────────────────────────────────────────────

READS = [("read_note", PATH), ("read_frontmatter", PATH), ("graph", PATH), ("search_by_name", "Okonomiyaki"),
         ("read_note", COOKING), ("graph", COOKING), ("read_note", FOOD), ("graph", FOOD), ("read_frontmatter", RAMEN),
         ("read_frontmatter", DASHI), ("search_by_name", "Cooking (MOC)"), ("search_by_name", "Ramen"),
         ("search_by_name", "Dashi")]


def test_deliver_asks_kado_this_and_nothing_else(start, vault):
    run = start().shown()
    js, md = run.inbox()
    vault.events.clear()
    run.deliver()
    assert sorted(vault.events[:len(READS)]) == sorted(READS), "every reading comes before the first write"
    assert vault.events[len(READS):] == [
        ("path_exists", js), ("read_file", js), ("path_exists", md), ("read_frontmatter", md),
        ("write_file", js), ("write_note", md)]


@pytest.mark.parametrize("error", STOPS, ids=lambda error: type(error).__name__)
@pytest.mark.parametrize("call_", READS, ids=str)
def test_a_failing_read_is_exit_1_and_changes_nothing(start, root, vault, error, call_):
    run = start().shown()
    before = run.files()
    vault.fail[call_] = error
    assert call(run) == (1, None, f"connect-instructions: Kado failed ({type(error).__name__})\n")
    assert run.files() == before and vault.writes == [] and view(root) is None
    vault.fail.clear()
    assert run.deliver() == delivered(run)


@pytest.mark.parametrize("error", STOPS, ids=lambda error: type(error).__name__)
@pytest.mark.parametrize("step", [0, 1], ids=cm.STEPS)
def test_a_name_that_cannot_be_checked_freezes_nothing(start, vault, error, step):
    run = start().shown()
    vault.fail[("path_exists", run.inbox()[step])] = error
    assert call(run) == (1, {"status": "failed", "frozen": False, "step": cm.STEPS[step], "stem": run.stem},
                         f"connect-instructions: delivery failed at {cm.STEPS[step]} ({type(error).__name__})\n")
    assert vault.writes == [] and not cm.read_meta(run.stage).frozen()
    vault.fail.clear()
    assert run.choose("4=drop")["status"] == "ok", "the user can still change the list"


def fails_after_writing(vault, monkeypatch, method, error):
    """The upload arrives, and its answer does not."""
    write = getattr(vault, method)

    def lost(path, data):
        write(path, data)
        raise error
    monkeypatch.setattr(vault, method, lost)


@pytest.mark.parametrize("error", [*STOPS, *HIDDEN], ids=repr)
@pytest.mark.parametrize("arrived", [False, True], ids=["not written", "written"])
@pytest.mark.parametrize("method", ["write_file", "write_note"])
def test_a_failed_write_is_finished_by_the_next_call(start, vault, monkeypatch, method, arrived, error):
    """F9-AC4."""
    run = start().shown()
    js, md = run.inbox()
    if arrived:
        with monkeypatch.context() as patched:
            fails_after_writing(vault, patched, method, error)
            code, answer, _ = call(run)
        assert (code, answer["status"]) == (1, "failed")
    else:
        stopped(run, vault, method, error)
    assert cm.read_meta(run.stage).frozen() and run.stage.exists()
    assert run.deliver() == delivered(run)
    assert vault.writes == [js, md] and not run.stage.exists()


@pytest.mark.parametrize("error", STOPS, ids=lambda error: type(error).__name__)
@pytest.mark.parametrize("method", ["path_exists", "read_file"])
def test_a_resume_that_cannot_look_changes_nothing(start, vault, error, method):
    run = stopped(start().shown(), vault, "write_note")
    before = run.files()
    vault.fail[(method, run.inbox()[0])] = error
    code, answer, _ = call(run)
    assert (code, answer) == (1, {"status": "failed", "frozen": True, "step": "instructions_json", "stem": run.stem})
    assert run.files() == before
    vault.fail.clear()
    assert run.deliver() == delivered(run) and vault.writes == list(run.inbox())


# ── Every local write fails once ─────────────────────────────────────────────


@pytest.mark.parametrize("flags", [(), ("--restem",)], ids=["", "restem"])
@pytest.mark.parametrize("after", [False, True], ids=["before", "after"])
@pytest.mark.parametrize("error", [OSError("full"), Killed()], ids=["disk", "killed"])
def test_a_local_write_that_fails_is_finished_by_the_next_call(start, root, vault, monkeypatch, error, after, flags):
    """``after``: the file is replaced, and the process ends before the next line."""
    for position in range(1, 20):
        vault.writes.clear()
        for path in inbox(vault):
            del vault.files[path]
        run, count = start().shown(), 0
        with monkeypatch.context() as patched:
            for module in (cm, cm.amend_meta):
                write = module.atomic_write_text

                def failing(path, text, write=write):
                    nonlocal count
                    count += 1
                    if count != position or after:
                        write(path, text)
                    if count == position:
                        raise error
                patched.setattr(module, "atomic_write_text", failing)
            if isinstance(error, Killed):
                try:
                    run.cli.run("deliver", "--stem", run.stem, *flags)
                except Killed:
                    pass
            else:
                run.cli.run("deliver", "--stem", run.stem, *flags)
        if count < position:
            assert position == 6 + bool(flags), "payloads, then before and after each file; a new stem has its own record"
            return
        drafts = cm.list_stages(root).drafts
        assert drafts, "a run that is not delivered is never lost"
        for draft in drafts:
            run.stem = draft["stem"]
            if run.deliver()["status"] == "delivered":
                break
        assert len(vault.writes) == len(set(vault.writes)) == 2 and sorted(vault.writes) == inbox(vault), position
        for stem in [*(d["stem"] for d in cm.list_stages(root).drafts), *cm.list_stages(root).stale]:
            cm.remove_stage(root, stem)
    raise AssertionError("no end")


def test_a_stage_that_cannot_be_removed_is_still_delivered(start, cli, vault, monkeypatch):
    run = start().shown()
    with monkeypatch.context() as patched:
        patched.setattr(cli.module, "remove_stage", lambda *_: (_ for _ in ()).throw(PermissionError("x")))
        code, answer, err = call(run)
    assert (code, answer) == (0, delivered(run))
    assert err == "connect-instructions: delivered; stage not removed (PermissionError)\n"
    assert run.deliver() == delivered(run) and vault.writes == list(run.inbox()) and not run.stage.exists()


# ── A run of which a file landed ─────────────────────────────────────────────


def test_a_frozen_run_is_finished_as_built(start, root, vault):
    """ADR-11: neither the note nor the picks nor the list nor the configuration is asked again."""
    run = stopped(start().shown(), vault, "write_note")
    built = vault.text(run.inbox()[0])
    vault.files[PATH] = "Something else.\n"
    run.write("{")
    (run.stage / "items.json").write_text("{", encoding="utf-8")
    (root / "config" / "vault-config.yaml").unlink()
    vault.events.clear()
    assert run.deliver() == delivered(run)
    assert vault.text(run.inbox()[0]) == built and not [event for event in vault.events if event[1] == PATH]


def arrived_unanswered(run, vault, monkeypatch):
    """The set is in the inbox, and nobody told the run."""
    with monkeypatch.context() as patched:
        fails_after_writing(vault, patched, "write_file", KadoConnectionError("x"))
        call(run)
    meta = cm.read_meta(run.stage)
    assert (meta.steps_done, meta.failed_step) == ([], "instructions_json")
    return run


def test_a_set_that_arrived_unanswered_is_finished_as_built(start, vault, monkeypatch):
    """ADR-11: also when its place has changed since, for example because Hashi applied it."""
    run = arrived_unanswered(start().shown(), vault, monkeypatch)
    edit(vault, PATH, LINE, f"{LINE}, [[Cooking (MOC)]]")
    assert run.deliver() == delivered(run) and vault.writes == list(run.inbox())


def test_a_set_that_arrived_unanswered_is_recorded_once_it_is_seen(start, vault, monkeypatch):
    run = stopped(arrived_unanswered(start().shown(), vault, monkeypatch), vault, "write_note")
    assert cm.read_meta(run.stage).steps_done == ["instructions_json"]
    assert run.drop()["landed"] == [run.inbox()[0]]


@pytest.mark.parametrize("marks, finished", [
    ([{"applied": True}] * 4, True), ([{"applied": True}] * 3 + [{"dropped": True}], True),
    ([{"applied": True}] * 3 + [{}], False), ([{}] * 4, False)])
def test_a_resume_says_when_hashi_is_done_with_the_set(start, vault, marks, finished):
    run = stopped(start().shown(), vault, "write_note")
    js = run.inbox()[0]
    doc = json.loads(vault.text(js))
    assert len(doc["actions"]) == len(marks)
    doc["actions"] = [{**action, **mark} for action, mark in zip(doc["actions"], marks)]
    vault.files[js] = json.dumps(doc).encode()
    assert run.deliver() == delivered(run, **({"already_applied": True} if finished else {}))
    assert vault.writes == list(run.inbox())


def test_a_set_that_is_gone_is_never_written_again(start, vault):
    run = stopped(start().shown(), vault, "write_note")
    js, md = run.inbox()
    del vault.files[js]
    for _ in range(2):
        assert run.deliver() == {"status": "set-gone"}
    assert vault.writes == [js] and md not in vault.files and run.stage.exists()
    assert run.drop() == {"status": "ok", "removed": True, "landed": [js]}


def test_a_set_that_was_replaced_stays(start, vault):
    run = stopped(start().shown(), vault, "write_note")
    js = run.inbox()[0]
    vault.files[js] = "{}"
    assert call(run) == (3, {"status": "exists", "exists_path": js, "frozen": True, "step": "instructions_json",
                             "stem": run.stem}, "")
    assert vault.text(js) == "{}" and vault.writes == [js]


@pytest.mark.parametrize("damage", [None, "{", '{"instructions_json": "{}", "instructions_md": ""}',
                                    '{"instructions_json": "{}", "instructions_md": "", "report": []}'])
def test_a_frozen_run_without_its_texts_is_exit_2(start, vault, damage):
    run = stopped(start().shown(), vault, "write_note")
    path = run.stage / "payloads.json"
    path.unlink() if damage is None else path.write_text(damage, encoding="utf-8")
    assert call(run) == (2, None, "connect-instructions: stage unusable (MetaError)\n")
    assert vault.writes == [run.inbox()[0]]


def test_a_damaged_list_is_exit_2_before_the_first_write(start, vault):
    run = start().shown()
    (run.stage / "items.json").write_text('{"items": [{}]}', encoding="utf-8")
    assert call(run) == (2, None, "connect-instructions: stage unusable (MetaError)\n")
    assert vault.writes == []


# ── Not delivered yet ────────────────────────────────────────────────────────


def test_a_run_whose_first_file_did_not_land_is_compared_again(start, root, vault):
    """F9-AC2: the choices are kept, and the set is built anew."""
    run = start().shown()
    run.choose("4=drop")
    stopped(run, vault, "write_file")
    edit(vault, PATH, "recipe", "recipe, dinner")
    assert run.deliver() == {"status": "changed", "numbers": [5], "deliverable": True}
    assert not cm.read_meta(run.stage).frozen() and run.choices()[4] == "drop"
    run.choose("3=drop")
    answer = run.deliver()
    assert [row["number"] for row in answer["changes"]] == [1, 2, 5]
    assert '"dinner"' in vault.text(run.inbox()[0]) and vault.writes == list(run.inbox())


def test_a_resumed_list_is_compared_again(start, cli, root, vault):
    run = start().shown()
    run.choose("4=drop")
    (draft,) = cli.ok("drafts")["drafts"]
    assert (draft["target"], draft["items"], draft["frozen"]) == (PATH, 5, False)
    edit(vault, PATH, LINE, f"{LINE}, [[Plain]]")
    assert run.deliver()["numbers"] == [1] and run.choices()[4] == "drop"


# ── The gate ─────────────────────────────────────────────────────────────────


def test_a_set_hashi_would_refuse_is_neither_stored_nor_written(start, vault, monkeypatch):
    run = start().shown()
    before = run.files()
    with monkeypatch.context() as patched:
        patched.setattr(set_check, "require_deliverable",
                        lambda *_: (_ for _ in ()).throw(set_check.SetRefused("1 problem(s)")))
        vault.events.clear()
        code, answer, _ = call(run)
    assert (code, answer) == (1, {
        "status": "failed", "frozen": False, "problem": "set-invalid", "step": "instructions_json", "stem": run.stem})
    assert vault.writes == [] and run.files() == before and "path_exists" not in {event[0] for event in vault.events}
    assert run.deliver() == delivered(run)


# ── drop ─────────────────────────────────────────────────────────────────────


def drop(run):
    code, out, err = run.cli.run("drop", "--stem", run.stem)
    return code, json.loads(out) if out else None, err


def test_drop_removes_an_open_run_without_kado(start, root, vault):
    run = start().shown()
    vault.events.clear()
    assert run.drop() == {"status": "ok", "removed": True, "landed": []}
    assert not run.stage.exists() and view(root) is None and vault.events == [] and inbox(vault) == []
    assert run.drop() == {"status": "ok", "removed": False, "landed": []}


@pytest.mark.parametrize("method, arrived, landed", [
    ("write_file", False, 0), ("write_file", True, 1), ("write_note", False, 1), ("write_note", True, 2)])
def test_drop_names_every_file_that_reached_the_inbox(start, vault, monkeypatch, method, arrived, landed):
    """F9-AC3: also the one Kado gave no answer for."""
    run = start().shown()
    if arrived:
        with monkeypatch.context() as patched:
            fails_after_writing(vault, patched, method, KadoConnectionError("x"))
            call(run)
    else:
        stopped(run, vault, method)
    assert run.drop() == {"status": "ok", "removed": True, "landed": list(run.inbox()[:landed])}
    assert inbox(vault) == sorted(run.inbox()[:landed]), "drop takes nothing out of the inbox"


@pytest.mark.parametrize("error", [*STOPS, HIDDEN[1]], ids=repr)
@pytest.mark.parametrize("method, known", [("write_file", 0), ("write_note", 1)])
def test_drop_without_an_answer_says_what_it_knows(start, root, vault, method, known, error):
    """The user wants the run gone, also while Obsidian is closed. What nobody can tell is said."""
    run = stopped(start().shown(), vault, method)
    vault.fail[("path_exists", run.inbox()[known])] = error
    assert drop(run) == (
        0, {"status": "ok", "removed": True, "landed": list(run.inbox()[:known]), "landed_unknown": True},
        f"connect-instructions: Kado failed ({type(error).__name__})\n")
    assert not run.stage.exists() and view(root) is None
    assert inbox(vault) == list(run.inbox()[:known])


def test_drop_without_a_configured_kado_says_what_it_knows(start, cli, vault, monkeypatch):
    run = stopped(start().shown(), vault, "write_note")
    monkeypatch.setattr(cli.module, "KadoClient", lambda: (_ for _ in ()).throw(KadoError("no URL")))
    code, answer, err = drop(run)
    assert (code, answer["landed"], answer["landed_unknown"]) == (0, [run.inbox()[0]], True)
    assert err == "connect-instructions: Kado failed (KadoError)\n" and not run.stage.exists()


@pytest.mark.parametrize("damage", [None, "{"])
def test_drop_removes_a_stale_stage(start, cli, vault, damage):
    run = start().shown()
    path = run.stage / "meta.json"
    path.unlink() if damage is None else path.write_text(damage, encoding="utf-8")
    assert cli.ok("drafts") == {"status": "ok", "drafts": [], "stale": [run.stem]}
    assert run.drop() == {"status": "ok", "removed": True, "landed": [], "landed_unknown": True}
    assert not run.stage.exists()
    assert run.drop() == {"status": "ok", "removed": False, "landed": []}, "without a folder there is nothing to know"


@pytest.mark.parametrize("command", ["deliver", "drop"])
def test_a_malformed_stem_is_exit_2(cli, command):
    assert cli.run(command, "--stem", "../x") == (2, "", "connect-instructions: malformed stem\n")


def test_deliver_of_an_unknown_run_is_exit_2(cli):
    assert cli.run("deliver", "--stem", "2027-01-01_000000")[:2] == (2, "")


# ── Privacy, and real processes ──────────────────────────────────────────────


def test_note_text_goes_into_the_set_and_not_to_stdout(start, cli, vault):
    vault.files[PATH] = NOTE.replace("recipe", f"recipe, {MARKER}").replace(LINE, f"{LINE} {MARKER}") + f"\n{MARKER}\n"
    vault.files[COOKING] = vault.files[COOKING].replace("- [[Ramen]]\n", f"- [[Ramen]] {MARKER}\n")
    run = start().shown()
    edit(vault, PATH, "Fry it.", MARKER)
    edit(vault, PATH, "[recipe", "[dinner, recipe")
    outputs = [cli.run("deliver", "--stem", run.stem)]
    vault.fail[("write_note", run.inbox()[1])] = KadoConnectionError(MARKER)
    outputs.append(cli.run("deliver", "--stem", run.stem))
    vault.fail.clear()
    outputs.append(cli.run("deliver", "--stem", run.stem))
    assert [json.loads(out)["status"] for _, out, _ in outputs] == ["changed", "failed", "delivered"]
    assert MARKER in vault.text(run.inbox()[0]) and not any(MARKER in out + err for _, out, err in outputs)


def test_the_delivery_as_processes(root):
    script = kit.Process(root, kit.files())
    before = script.files()
    run = Run(script, root).shown()
    run.choose("4=drop")
    answer = run.deliver()
    assert [row["number"] for row in answer["changes"]] == [1, 2, 3, 5]
    assert set(script.files()) - set(before) == set(run.inbox())


def test_the_messages_of_the_library_name_this_script():
    from lib import connect_delivery
    assert connect_delivery.SCRIPT == kit.load_script().SCRIPT
