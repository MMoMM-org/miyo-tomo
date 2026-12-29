#!/usr/bin/env python3
# version: 0.1.1
"""test_052_told_drops.py — a run that passes has made every approved change, or told the user it did not (052 T2.4).

PRD F1-AC4, F5-AC3. `synthesis-conductor.md` shows the user the RESULT line of `instructions-diff.py` and every line
of `withheld-deletes.md`, nothing else of the document. So a change left out behind exit 0 needs a line in that file,
and nothing in the set may link to a note the set was to create and does not. Every set comes from the real renderer.

All data is synthetic; every file goes to tmp_path.
"""
from __future__ import annotations

import json

import pytest

from baselines_kit import every_source_has_a_baseline
import test_052_certain_deletions_pass2 as kit
from test_052_certain_deletions_pass2 import INBOX, NOTE, daily, ir, item, pass2  # noqa: F401
from test_052_withdrawal_and_coverage import (  # noqa: F401
    EXTENSION, GROUP, MOC, MOC_ITEM, PARENT, TAKEN, VAULT, WALK, VaultKado, audit, kinds, producer, trackers, vault)

from lib.kado_client import KadoConnectionError  # noqa: E402

REST = "Atlas/200 Maps/Rest.md"
REST_TAKEN = {REST: "# another note\n"}
WITH_MEMBERS = {**MOC_ITEM, "supporting_items": ["Walk"], "override_preserve_existing_up": False}
RUNS = {**WITH_MEMBERS, "id": "S08", "title": "Runs"}
NOT_CREATED = ("- ⚠️ **Not created:** [[Rest]] — there is already a note at its place. Its entries and the links to it "
               "are left out too")
NEEDS = "it needs a note that these instructions do not file or create"


def lines_of(result, note=WALK):
    return {a["marker"]: a["line"] for a in result.doc["actions"]
            if a["action"] == "add_relationship" and a["target_moc_path"] == note}


# ── What a guard withholds is told ───────────────────────────────────────────


def test_a_new_moc_that_is_not_created_is_told(pass2):  # noqa: F811
    result = pass2([MOC_ITEM, item()], notes=REST_TAKEN)
    assert kinds(result) == ["move_note", "delete_source"]
    assert result.audit.returncode == 0, result.audit.stdout
    assert result.relay == [NOT_CREATED]


def test_the_entry_of_a_new_moc_in_its_parent_is_told_with_it(pass2):  # noqa: F811
    result = pass2([{**MOC_ITEM, **PARENT}, item()], notes={**REST_TAKEN, MOC: "# Nights\n"})
    assert result.relay == [f"{NOT_CREATED}. Its entry in [[Nights]] is left out too"]


@pytest.mark.parametrize("keep", [True, False])
def test_a_note_that_is_not_filed_is_told(pass2, keep):  # noqa: F811
    result = pass2([item(keep_source=keep, **PARENT)], notes={MOC: "# Nights\n", **TAKEN})
    assert kinds(result) == [] and result.audit.returncode == 0, result.audit.stdout
    assert result.relay[-1] == ("- ⚠️ **Not filed:** [[Sleep log]] — there is already a note at its place. "
                                "Its entry in [[Nights]] is left out too")
    assert len(result.relay) == (1 if keep else 2)


def test_two_notes_for_one_place_are_both_told(pass2):  # noqa: F811
    result = pass2([item(keep_source=True), item("S02", title="sleep log", keep_source=True)])
    words = "another approved note claims the same place"
    assert result.relay == [f"- ⚠️ **Not filed:** [[{name}]] — {words}" for name in ("Sleep log", "sleep log")]


def test_a_missing_day_is_told_for_each_change(pass2):  # noqa: F811
    day = {"date": "2026-12-26", "trackers": trackers(("Sleep", "6"))[0]["trackers"],
           "log_entries": daily()[0]["log_entries"],
           "log_links": [{"accepted": True, "target_stem": "Sleep", "source_stem": "Sleep", "source_item_key": NOTE}]}
    result = pass2([item(keep_source=True)], [day])
    assert result.audit.returncode == 0, result.audit.stdout
    assert result.relay == [f"- ⚠️ **Not changed:** {what} [[2026-12-26]] — there is no daily note for this day"
                            for what in ("`Sleep` in", "the log entry in", "the link to [[Sleep]] in the log of")]
    assert "Slept" not in "".join(result.relay)


@pytest.mark.parametrize("fails,words", [
    (False, "there is no note of that name"), (True, "Tomo could not check whether that MOC is there")])
def test_an_entry_in_a_moc_that_was_not_found_is_told(pass2, monkeypatch, fails, words):  # noqa: F811
    if fails:
        monkeypatch.setattr(VaultKado, "search_by_name", lambda *_a: (_ for _ in ()).throw(KadoConnectionError("x")))
    result = pass2([item(**PARENT)])
    assert result.audit.returncode == 0, result.audit.stdout
    assert result.relay == [f"- ⚠️ **Not changed:** the entry for [[Sleep log]] in [[Nights]] — {words}"]


@pytest.mark.parametrize("notes,words", [
    ({}, "there is no note of that name"),
    ({MOC: "# Nights\n", "Other/Nights.md": "# Nights\n"}, "several notes have that name")])
def test_an_extension_that_was_withheld_is_told(pass2, notes, words):  # noqa: F811
    result = pass2([EXTENSION], notes={WALK: "# Walk\n", **notes})
    assert result.audit.returncode == 0, result.audit.stdout
    assert result.relay == [f"- ⚠️ **Not extended:** [[Nights]] — {words}. Nothing was changed for its notes"]


# ── Nothing leads to a MOC that is not created ───────────────────────────────


def test_a_member_keeps_its_parent_when_the_new_moc_is_not_created(pass2, tmp_path):  # noqa: F811
    result = pass2([WITH_MEMBERS], notes={**REST_TAKEN, WALK: "# Walk\nup:: [[Old]]\nrelated::\n"})
    assert kinds(result) == []
    assert result.audit.returncode == 0, result.audit.stdout
    assert result.relay == [f"- ⚠️ **Not changed:** `{marker}` in [[Walk]] — {NEEDS}" for marker in
                            ("up::", "related::")] + [NOT_CREATED]
    assert [r["field"] for r in result.doc["tomo"]["left_out"]] == ["up::", "related::"]
    line = {"id": "I90", "action": "add_relationship", "target_moc_path": WALK, "marker": "up::",
            "line": "up:: [[Rest]]", "source_note_title": None, "applied": False}
    result.doc["actions"], result.doc["tomo"]["left_out"] = [line], []
    rc, out = audit(tmp_path, result.doc)
    assert rc == 1 and "leads to a MOC that is not created" in out


@pytest.mark.parametrize("order", [(WITH_MEMBERS, RUNS), (RUNS, WITH_MEMBERS)])
def test_a_shared_member_loses_only_the_part_of_the_missing_moc(pass2, order):  # noqa: F811
    """Both keep the member's parent, so both new MOCs stand in one merged line."""
    mocs = [{**moc, "override_preserve_existing_up": True} for moc in order]
    result = pass2(mocs, notes={**REST_TAKEN, WALK: "# Walk\nup:: [[Old]]\nrelated:: [[Kept]]\n"})
    assert kinds(result) == ["create_moc", "add_relationship"]
    assert lines_of(result) == {"related::": "related:: [[Kept]], [[Runs]]"}
    assert result.audit.returncode == 0, result.audit.stdout
    assert result.relay == ["- ⚠️ **Not changed:** a part of `related::` in [[Walk]] — it belongs to a note that these "
                            "instructions do not file or create; the rest of the line is in them", NOT_CREATED]


@pytest.mark.parametrize("order", [(WITH_MEMBERS, RUNS), (RUNS, WITH_MEMBERS)])
def test_the_old_parent_stays_in_the_line_while_another_moc_replaces_it(pass2, order):  # noqa: F811
    result = pass2(list(order), notes={**REST_TAKEN, WALK: "# Walk\nup:: [[Old]]\nrelated::\n"})
    assert lines_of(result) == {"up::": "up:: [[Runs]]", "related::": "related:: [[Old]]"}
    assert result.audit.returncode == 0, result.audit.stdout
    assert result.relay == ["- ⚠️ **Not changed:** a part of `up::` in [[Walk]] — it belongs to a note that these "
                            "instructions do not file or create; the rest of the line is in them", NOT_CREATED]


def test_a_merged_line_that_cannot_be_cut_is_left_out(pass2, producer):  # noqa: F811
    def reworded(actions, _records):
        next(a for a in actions if a.get("marker") == "related::")["line"] = "related:: see [[Rest]] and [[Runs]]"
    producer(reworded)
    mocs = [{**moc, "override_preserve_existing_up": True} for moc in (WITH_MEMBERS, RUNS)]
    result = pass2(mocs, notes={**REST_TAKEN, WALK: "# Walk\nup:: [[Old]]\nrelated::\n"})
    assert lines_of(result) == {}
    assert f"- ⚠️ **Not changed:** `related::` in [[Walk]] — {NEEDS}" in result.relay
    assert result.audit.returncode == 0, result.audit.stdout


@pytest.mark.parametrize("parents,up", [({}, "up:: "), (PARENT, "up:: [[Nights]]"),
                                        ({"parent_moc": "Rest", "parent_mocs": ["Rest", "Nights"]}, "up:: [[Nights]]")])
def test_a_filed_note_does_not_name_a_moc_that_is_not_created(pass2, tmp_path, parents, up):  # noqa: F811
    result = pass2([MOC_ITEM, item(**parents)], template="up:: {{up}}\n\n{{body}}\n",
                   notes={**REST_TAKEN, MOC: "# Nights\n"})
    (move,) = [a for a in result.doc["actions"] if a["action"] == "move_note"]
    text = (tmp_path / "tomo-tmp" / "rendered" / move["rendered_file"]).read_text(encoding="utf-8")
    assert up.strip() in [line.strip() for line in text.split("\n")]
    assert "[[Rest]]" not in text and "Rest" not in move["parent_mocs"]
    assert result.audit.returncode == 0, result.audit.stdout


def test_a_filed_note_names_the_moc_that_is_created(pass2, tmp_path):  # noqa: F811
    result = pass2([MOC_ITEM, item()], template="up:: {{up}}\n\n{{body}}\n")
    (move,) = [a for a in result.doc["actions"] if a["action"] == "move_note"]
    assert "up:: [[Rest]]" in (tmp_path / "tomo-tmp" / "rendered" / move["rendered_file"]).read_text(encoding="utf-8")
    assert result.relay == []


def test_inserted_text_does_not_link_to_a_note_that_is_not_filed(pass2):  # noqa: F811
    group = {**GROUP, "target_path": WALK, "composed_block": "- see [[Sleep log]]"}
    notes = {**VAULT, f"{INBOX}Other.md": kit.BODY}
    assert "insert_under_marker" in kinds(pass2([item()], groups=[group], notes=notes))
    result = pass2([item()], groups=[group], notes={**notes, **TAKEN})
    assert kinds(result) == []
    assert f"- ⚠️ **Not changed:** the text for [[Walk]] — {NEEDS}" in result.relay
    assert result.audit.returncode == 0, result.audit.stdout


def test_an_insert_into_the_note_that_holds_the_place_stays(pass2):  # noqa: F811
    """The handler's note was there before; that a move wants its place changes nothing for the insert."""
    result = pass2([item()], groups=[GROUP], notes={f"{INBOX}Other.md": kit.BODY, **TAKEN})
    assert "insert_under_marker" in kinds(result)


# ── An approved handler text needs its group ─────────────────────────────────


@pytest.mark.parametrize("change", [lambda g: g.unlink(), lambda g: g.write_text(
    json.dumps({**GROUP, "target_path": None, "source_paths": []}), encoding="utf-8")])
def test_an_approved_text_without_its_group_stops_the_run(pass2, tmp_path, change):  # noqa: F811
    result = pass2([], groups=[GROUP], notes={f"{INBOX}Other.md": kit.BODY})
    doc = {**result.doc, "actions": [], "action_count": 0}
    change(tmp_path / "groups" / "0.json")
    if (tmp_path / "groups" / "0.json").exists():
        parsed = json.loads((tmp_path / "parsed.json").read_text(encoding="utf-8"))
        parsed["approved_tag_handler_group_ids"] = [ir.group_id({**GROUP, "target_path": None})]
        (tmp_path / "parsed.json").write_text(json.dumps(parsed), encoding="utf-8")
    doc["tomo"].pop("delete_withdrawals", None)
    rc, out = audit(tmp_path, doc)
    assert rc == 1 and "insert_under_marker" in out and "[MISSING]" in out


# ── A source without a path in the document ──────────────────────────────────


@pytest.mark.parametrize("key,source,words", [
    (None, "Sleep", "Tomo looked for it only at the top of the inbox, not in its subfolders, and there is no note of "
                    "that name"),
    (None, f"{INBOX}Old/Sleep", "there is no note at its place in the inbox any more"),
    (NOTE, "Sleep", "there is no note at its place in the inbox any more")])
def test_an_old_document_is_told_where_tomo_looked(pass2, key, source, words):  # noqa: F811
    result = pass2([item(item_key=key, source_path=source)], notes={NOTE: None})
    assert result.relay == [f"- ⚠️ **Not filed:** [[Sleep]] — {words}"]


# ── Every kind and every reason ──────────────────────────────────────────────

ASSET = f"{INBOX}map.png"
OTHER = f"{INBOX}Other.md"
FULL_VAULT = {MOC: "# Nights\n", WALK: "# Walk\nup:: [[Old]]\nrelated::\n", OTHER: kit.BODY, "Atlas/202 Notes/Log.md": "## Log\n"}


def everything(keep):
    """One approved document per upstream script, with every kind of change it can hold."""
    day = {"date": "2026-12-27", "trackers": trackers(("Sleep", "6"))[0]["trackers"],
           "log_entries": daily()[0]["log_entries"], "log_links": [
               {"accepted": True, "target_stem": "Sleep", "source_stem": "Sleep", "source_item_key": NOTE}]}
    group = {**GROUP, "target_path": "Atlas/202 Notes/Log.md"}
    note = item(attachments=[ASSET], keep_source=keep, **PARENT)
    inbox = {"confirmed": [{**MOC_ITEM, **PARENT}, note], "daily_updates": [day], "groups": [group]}
    return {"inbox": inbox, "mocs": {"confirmed": [WITH_MEMBERS, RUNS, EXTENSION], "upstream": "moc-proposal"}}


def kado_fails(name, on=lambda *_a: True):
    def install(monkeypatch):
        real = getattr(VaultKado, name)

        def call(self, *args, **kwargs):
            if on(*args):
                raise KadoConnectionError("down")
            return real(self, *args, **kwargs)
        monkeypatch.setattr(VaultKado, name, call)
    return install


REASONS = {
    "none": ({}, None),
    "note place taken": (TAKEN, None),
    "moc place taken": (REST_TAKEN, None),
    "both places taken": ({**TAKEN, **REST_TAKEN}, None),
    "attachment place taken": ({"Atlas/290 Assets/map.png": "x"}, None),
    "source gone": ({NOTE: None}, None),
    "source not confirmed": ({}, kado_fails("note_exists", lambda path, *_a: path == NOTE)),
    "source unreadable": ({NOTE: KadoConnectionError("down")}, None),
    "day missing": ({kit.DAILY: None}, None),
    "moc missing": ({MOC: None}, None),
    "moc twice": ({"Other/Nights.md": "# Nights\n"}, None),
    "search fails": ({}, kado_fails("search_by_name")),
    "member missing": ({WALK: None}, None),
    "template unreadable": ({"T/note.md": None}, None),
}


def silent(parsed, result):
    """The approved changes that are neither in the set nor in a line of the relay."""
    actions, relay = result.doc["actions"], result.relay
    attachments = json.dumps(result.doc["tomo"].get("skipped_assets") or [])

    def told(*names, label=""):
        return any(label in line and all(f"[[{n}]]" in line or f"`{n}`" in line for n in names) for line in relay)

    def made(kind, **fields):
        return any(a["action"] == kind and all(a.get(k) == v for k, v in fields.items()) for a in actions)

    def not_made(entry):
        source = kit.Path(entry.get("source_path") or "").name
        return told(entry["title"], label="**Not filed") or told(entry["title"], label="**Not created") or (
            bool(source) and told(source, label="**Not filed"))

    missing = []
    for entry in parsed["confirmed_items"]:
        if entry["action"] == "extend_moc":
            moc = entry["target_moc"]
            for member in entry["supporting_items"]:
                if told(moc, label="**Not extended"):
                    continue
                if not made("link_to_moc", target_moc=moc, source_note_title=member):
                    missing.append(("entry", member))
                if not any(f"[[{moc}]]" in a.get("line", "") for a in actions) and not told(member, "up::"):
                    missing.append(("up", member))
            continue
        moc = entry["action"] == "create_moc"
        if not made("create_moc" if moc else "move_note", title=entry["title"]) and not not_made(entry):
            missing.append(("note", entry["title"]))
        for parent in entry["parent_mocs"]:
            if not (made("link_to_moc", target_moc=parent, source_note_title=entry["title"])
                    or told(entry["title"], parent) or told(kit.Path(entry.get("source_path") or "-").name,
                                                            label="**Not filed")):
                missing.append(("entry", entry["title"]))
        if "override_preserve_existing_up" in entry:
            for member in entry["supporting_items"]:
                if not any(a.get("marker") == "up::" and f"[[{entry['title']}]]" in a["line"] for a in actions) \
                        and not told(member, "up::"):
                    missing.append(("up", member))
        for path in entry.get("attachments") or []:
            if not made("move_asset", source=path) and path not in attachments and not not_made(entry):
                missing.append(("attachment", path))
        if not moc and not entry["keep_source"] and not made("delete_source", source_path=NOTE) \
                and not told("Sleep", label="**Not"):
            missing.append(("deletion", NOTE))
    for day in parsed["daily_updates"]:
        for kind, bucket in (("update_tracker", "trackers"), ("update_log_entry", "log_entries"),
                             ("update_log_link", "log_links")):
            words = {"trackers": "`Sleep` in", "log_entries": "log entry", "log_links": "the log of"}[bucket]
            if day.get(bucket) and not made(kind, date=day["date"]) and not told(day["date"], label=words):
                missing.append((kind, day["date"]))
    if parsed["approved_tag_handler_group_ids"] and not made("insert_under_marker") and not told("Log"):
        missing.append(("insert", "Log"))
    return missing


# A /moc-propose document has no source to keep.
@pytest.mark.parametrize("document,keep", [("inbox", False), ("inbox", True), ("mocs", False)])
@pytest.mark.parametrize("reason", REASONS)
def test_a_run_that_passes_is_silent_about_nothing(pass2, monkeypatch, tmp_path, reason, document, keep):  # noqa: F811
    notes, install = REASONS[reason]
    if install:
        install(monkeypatch)
    every_source_has_a_baseline(monkeypatch)
    result = pass2(**everything(keep)[document], notes={**FULL_VAULT, **notes})
    parsed = json.loads((tmp_path / "parsed.json").read_text(encoding="utf-8"))
    assert result.audit.returncode == (1 if reason == "template unreadable" else 0), result.audit.stdout
    if result.audit.returncode == 0:
        assert silent(parsed, result) == [], result.relay
    if reason == "none":
        assert result.relay == []
    created = {a["title"] for a in result.doc["actions"] if a["action"] == "create_moc"}
    if "moc" in reason and "place" in reason:
        assert "Rest" not in created and "[[Rest]]" not in json.dumps(result.doc["actions"])


def test_a_new_moc_does_not_name_a_parent_moc_that_is_not_created(pass2, tmp_path):  # noqa: F811
    child = {**RUNS, "parent_moc": "Rest", "parent_mocs": ["Rest"]}
    result = pass2([MOC_ITEM, child], template="up:: {{up}}\n\n{{body}}\n", notes={**REST_TAKEN, WALK: "# Walk\n"})
    (moc,) = [a for a in result.doc["actions"] if a["action"] == "create_moc"]
    text = (tmp_path / "tomo-tmp" / "rendered" / moc["rendered_file"]).read_text(encoding="utf-8")
    assert "[[Rest]]" not in text
    assert result.audit.returncode == 0, result.audit.stdout
