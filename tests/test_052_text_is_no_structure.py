#!/usr/bin/env python3
# version: 0.7.0
"""test_052_text_is_no_structure.py — a text in the suggestions document is a text, whatever its lines look like (spec 052 T5.5).

The document is read back by its headings and boxes. A text in it can hold the same lines: a dev log with `### T5.5 done`, a list of done
tasks. Read as structure they approved the document, took the tick of a suggestion, or brought in one without a source, at which the
coverage check stopped the document for good.

The runs are those of `tagged_notes_kit` and `inbox_run_kit`. All data is invented; every file goes to tmp_path.
"""
from __future__ import annotations

import json
import re

import pytest

import inbox_run_kit as k
from inbox_run_checks import drive, settled
from inbox_run_kit import WIRE
from producer_sweep_kit import INBOX, MOCS, NOTES, Bench
from tagged_notes_kit import A, LOG, ONE, WALK, Inbox, parser, promoter

from lib import daily_updates_doc, tag_handler_doc  # noqa: E402
from lib.one_line import on_one_line  # noqa: E402
from lib.suggestion_md import decision_of  # noqa: E402


@pytest.fixture
def bench(tmp_path, monkeypatch, capsys):
    return Bench(tmp_path, monkeypatch, capsys)


# ── The text of a tag handler ────────────────────────────────────────────────

@pytest.mark.parametrize("approved", [True, False], ids=["approved", "declined"])
@pytest.mark.parametrize("line", ["## V2 of the lamp", "### T5.5 done", "## Q3: review", "### S01 — Walk home", "**Source:** [[Walk]]", "## Proposed MOCs",
                                  "## Suggestions", "## Daily Notes Updates", "## Attachment Conflicts", "- [x] Force Atomic Note", "**Group:** `th-x` is new"])
def test_a_line_in_the_text_of_a_group_decides_nothing(bench, line, approved):
    """Beside an ordinary suggestion that is approved. The text goes in only when the user approved it, and then as it stands there."""
    run = Inbox(bench)
    run.above = f"Words.\n\n{line}\n\n"
    doc = run.suggest(ONE, {A: "log/Tomo", WALK: ""})
    if not approved:
        run.edit(doc, "- [x] Approve\n", "- [ ] Approve\n")
    run.approve(doc)
    built = run.synthesize()
    assert [(one["id"], one["title"]) for one in built.parsed["confirmed_items"]] == [("S01", "Walk home")] and built.parsed["skipped"] == []
    assert list(built.inserted) == ([LOG] if approved else []) and sorted(built.deleted) == sorted([WALK, *([A] if approved else [])])
    assert not approved or line in built.inserted[LOG].split("\n")
    assert [one["destination"] for one in built.doc["actions"] if one["action"] == "move_note"] == [f"{NOTES}Walk home.md"]


def test_a_done_task_in_the_text_asks_for_no_note(bench):
    """`Force Atomic Note` below the entries of the day was the tick of the last of them, and a second document was to be made."""
    run = k.InboxRun(bench, block="### Shipped\n\n- [x] Force Atomic Note works again")
    drive(run, {}, "after")
    assert run.named["insert into Log"]["content"].endswith("- [x] Force Atomic Note works again")


QUOTED = """## Daily Notes Updates

### [[2026-01-01]]

**Possible Log Entries (inline text):**
- 10:00 — quoted
  - Reason: said
  - Source: [[Nap]]
  - [x] Accept

## Attachment Conflicts

### `100 Inbox/bed.png`
- [x] Ignore (send the move unchanged)

## Suggestions

### S09 — Quoted
**Source:** [[Nap]]
**Suggested name:** Quoted
- [x] Approve

## Proposed MOCs

### Proposed MOC: Quoted
- **Name:** Quoted (MOC)
  - [x] Approve (create this MOC with the Name above)
"""


@pytest.mark.parametrize("without", [(), (k.SLEEP, k.DAYLOG)], ids=["a document with every part", "one without a day and a conflict"])
def test_a_text_that_quotes_a_whole_document_decides_nothing(bench, without):
    """As a dev log about Tomo can. The same run with other words leads to the same decisions."""
    seen = []
    for block in ("### Shipped\n\n- the lamp", f"### Shipped\n\n{QUOTED}\n- the lamp"):
        run = k.InboxRun(bench, block=block, without=without, files={f"{k.ASSETS}bed.png": "taken"})
        drive(run, {}, "after")
        seen.append({key: value for key, value in json.loads(run.read("tomo-tmp/parsed-suggestions.json")).items() if key != "tag_handler_groups"})
    assert seen[0] == seen[1] and bool(seen[0]["attachment_conflict_remedies"]) == bool(seen[0]["daily_updates"]) == (not without)


def test_a_new_moc_below_such_a_text_is_still_approved(bench):
    """`## Proposed MOCs` in the text was taken for that part, so the real one was not read."""
    run = k.InboxRun(bench, block="### Shipped\n\n## Proposed MOCs\n\n- the lamp", analysed={
        k.NAP: [k.note("Naps", needs_new_moc=True, proposed_moc_topic="Walking", candidate_mocs=[])]})
    drive(run, {}, "after", ticks=(("Proposed MOC: Walking", "Approve"),))
    assert run.named["create Walking (MOC)"]["destination"] == f"{MOCS}Walking (MOC).md"


SECTION = "## Tag-Handler Updates\n\n### [[Log]] — `## Captures`\n\n**Group:** `th-a`\n\n## V2\n\n**Decision (tag-handler update):**\n- [x] Approve\n"


@pytest.mark.parametrize("before, after", [("", ""), ("# Page\n\n", "\n## Suggestions\n\n### S01 — x\n"), ("## Daily Notes Updates\n", "\n## Attachment Conflicts\n"), ("a\n", "")])
def test_what_is_left_is_the_document_without_the_lines_of_the_section(before, after):
    assert tag_handler_doc.without_section(before + SECTION + after) == before + after.removeprefix("\n")
    assert [one["group_id"] for one in tag_handler_doc.shown_groups(before + SECTION + after)] == ["th-a"]


@pytest.mark.parametrize("text", ["", "a", "a\n", "a\n\n", "# x\r\n\r\ny", "## Suggestions\n\n### S01 — x\n"])
def test_a_document_without_the_section_stays_as_it_is(text):
    assert tag_handler_doc.without_section(text) == text


# ── The box that approves the document ───────────────────────────────────────

@pytest.mark.parametrize("line", ["- [x] Approved the budget", "- [x] Approved", "  - [X] approved by Anna"])
@pytest.mark.parametrize("by_the_user", [False, True], ids=["in a text", "written by the user"])
def test_only_its_own_box_approves_a_document(bench, line, by_the_user):
    """Any line like it did. The next `/inbox` then built the instruction set before the user had decided anything."""
    run = Inbox(bench)
    run.above = "" if by_the_user else f"{line}\n\n"
    doc = run.suggest(ONE, {A: "log/Tomo", WALK: ""})
    if by_the_user:
        run.edit(doc, "## Suggestions\n", f"## Suggestions\n\n{line}\n")
    assert line in run.vault.text(doc) and not promoter.check_tick(run.vault.text(doc), "suggestions")
    plan = run.plan()
    assert plan["approved_suggestions"] == [] and [one["path"] for one in plan["pending_approval"]] == [doc]
    run.approve(doc)
    assert promoter.check_tick(run.vault.text(doc), "suggestions") and [one["path"] for one in run.plan()["approved_suggestions"]] == [doc]


@pytest.mark.parametrize("text, approved", [
    ("- [ ] Approved — check this box\n\n- [x] Approved\n", False), ("- [x] Approved — check this box\n\n- [ ] Approved\n", True),
    ("# Page\n\n- [X] Approved ✅ 2026-12-30\n", True), ("  - [x] approved\n", True), ("- [/] Approved\n- [x] Approved\n", False),
    ("- [x] Approve\n", False), ("Approved\n", False), ("", False),
    ("- [x] Approved the budget\n\n- [ ] Approved — check this box\n", False), ("- [ ] Approved by Anna?\n\n- [x] Approved\n\nWords.\n", True),
    ("- [x] Approved [[Anna]]\n- [ ] Approved\n", False), ("- [x] Approved by me\n\n- [ ] Approved by Anna?\n", True),
])
@pytest.mark.parametrize("doc_type", ["suggestions", "suggestions-fan", "garden-audit"])
def test_the_first_box_decides(text, approved, doc_type):
    """A note above it goes on after the word. When the user has written into the label of the box itself, the first of any kind is the best guess."""
    assert promoter.check_tick(text, doc_type) == approved


# ── Names ────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("title", ["Plan [draft] two", "Plan [draft]", "[x] first", "After [[Naps]] again", "C# and F#", "Issue #42", "A | B"])
def test_a_log_link_stands_for_the_note_the_document_names(bench, title):
    """With a bracket in it the line was no link: the tick was lost, and in the JSON file the next link of the day had its source."""
    entry = {"kind": "log_entry", "content": "Slept", "position": "after_last_line", "time": None}
    analysed = {k.NAP: [k.note(title, audio_peer=k.MEMO), k.of_day(entry)], k.SLEEP: [k.note("Bad night", anchor=None), k.of_day(entry)]}
    run = k.InboxRun(bench, analysed=analysed, without=(k.DAYLOG,))
    run.triage()
    run.setup()
    run.suggest()
    [day] = json.loads(run.vault.text(k.WIRE))["daily_updates"]
    links = [(k.NAP, title), (k.SLEEP, "Bad night")]
    assert [(one["source_item_key"], one["target_stem"]) for one in day["log_links"]] == links
    run.approve()                                                       # takes the first link
    run.tick(("- [[Bad night]]\n", "Accept"))
    run.synthesize()
    [day] = json.loads(run.read("tomo-tmp/parsed-suggestions.json"))["daily_updates"]
    assert [(one["source_item_key"], one["target_stem"]) for one in day["log_links"] if one["accepted"]] == links


@pytest.mark.parametrize("line, target", [
    ("- [[Naps]]", "Naps"), ("- [[Naps|a nap]]", "Naps"), ("- [[Naps#Noon]]", "Naps"), ("- [[Plan [draft] two]]", "Plan [draft] two"),
    ("- [[Plan [draft]]]", "Plan [draft]"), ("- [[#42]]", "#42"), ("- [[Naps]] and [[Stairs]]", None), ("- see [[Naps]]", None), ("[[Naps]]", None), ("- [[]]", None),
])
def test_a_link_the_document_did_not_offer(line, target):
    """The user added it, or the document is older than its structured one: `|` and `#` end the name then, as in Obsidian."""
    page = f"## Daily Notes Updates\n\n### [[2026-12-20]]\n\n**Possible Log Links (x):**\n{line}\n  - [x] Accept\n"
    [day] = daily_updates_doc.parse_daily_updates(page)
    assert [(one["target_stem"], one["accepted"]) for one in day["log_links"]] == ([(target, True)] if target else [])


@pytest.mark.parametrize("done", ["", " ✅ 2026-12-30"], ids=["ticked by Tomo", "ticked by the user"])
@pytest.mark.parametrize("name", ["Nights [draft]", "[JIRA-1] Nights", "C# nights", "Nights | days", "# nights"])
def test_a_note_is_entered_in_the_moc_the_document_names(bench, name, done):
    """With a bracket in the name the tick was lost without a word, and `C# nights` was read as a MOC `C`."""
    moc = f"{MOCS}{name}.md"
    offered = [{"path": moc, "score": 0.9, "pre_check": True}]
    run = k.InboxRun(bench, files={moc: k.VAULT[k.MOC]}, analysed={k.NAP: [{**k.note("Naps"), "candidate_mocs": offered}]},
                     without=(k.MOC, k.SLEEP, k.DREAM, k.REST, k.OLD, k.DAYLOG))
    drive(run, {k.DOC: lambda text: text.replace(f"- [x] [[{moc[:-3]}]]", f"- [x] [[{moc[:-3]}]]{done}")} if done else {}, "between")
    assert [(one["target_moc"], one["target_moc_path"]) for one in run.doc["actions"] if one["action"] == "link_to_moc"] == [(name, moc)]
    assert settled(run, by_hand=False) == {} and "- [[Naps]]" in run.files[moc]


@pytest.mark.parametrize("hashi", [False, True], ids=["in the document", "in Hashi"])
@pytest.mark.parametrize("name", ["Health/Fitness", "A/B/C"])
def test_a_new_moc_can_have_a_slash_in_its_name(bench, name, hashi):
    """Cut there like a path, the name led the note into a MOC `Fitness (MOC)`. The coverage check stopped the set, in every later run too."""
    run = k.InboxRun(bench, analysed={k.NAP: [k.note("Naps", needs_new_moc=True, proposed_moc_topic=name, candidate_mocs=[])]},
                     without=(k.SLEEP, k.DREAM, k.REST, k.OLD, k.DAYLOG))
    approve = {WIRE: lambda text: text.replace('"decision": "skip"', '"decision": "approve"')} if hashi else {}
    drive(run, approve, "between", in_hashi=hashi, **({} if hashi else {"ticks": ((f"Proposed MOC: {name}", "Approve"),)}))
    title = f"{name.replace('/', '-')} (MOC)"
    assert run.named[f"create {title}"]["destination"] == f"{MOCS}{title}.md"
    assert [one["target_moc"] for one in run.doc["actions"] if one["action"] == "link_to_moc"] == [title]
    assert settled(run) == {}
    assert "- [[Naps]]" in run.files[f"{MOCS}{title}.md"] and f"up:: [[{title}]]" in run.files[f"{NOTES}Naps.md"]


# ── The texts of the analysis ────────────────────────────────────────────────

MORE = """

## Notes
### T5.5 done
### [[2026-12-20]]
- 10:00 — other
- [[Dream]]
---
- [x] Approved the budget
- [x] Accept
- [x] Approve"""
TEXTS = ["a title", "a summary", "a summary of a weak note", "a category", "an alternative", "a topic", "a new section", "a heading", "a value", "a reason of a value",
         "an entry", "a reason of an entry", "a reason of a link", "an error"]


def analysed(texts: dict[str, str]) -> dict:
    """One note or line for each of the ``texts``."""
    entry = {"kind": "log_entry", "position": "after_last_line", "time": None}
    return {
        k.SLEEP: [k.note(texts["a title"], anchor=None, summary=texts["a summary"], classification={"category": texts["a category"], "confidence": 0.8},
                         alternatives=[{"kind": "other", "reason": texts["an alternative"]}]),
                  k.of_day({**entry, "content": "Slept", "reason": texts["a reason of a link"]})],
        k.NAP: [k.note("Naps", needs_new_moc=True, proposed_moc_topic=texts["a topic"], candidate_mocs=[])],
        k.DREAM: [k.note("Stairs", anchor={**k.SECTION, "new_section": texts["a new section"]})],
        k.REST: [k.note("Resting", anchor={"type": "heading", "value": texts["a heading"], "placement": "after", "fit_confidence": 0.9})],
        k.OLD: [k.note("Shoes", atomic_note_worthiness=0.3, summary=texts["a summary of a weak note"])],
        k.DAYLOG: [k.of_day({**k.tracker("Calm", texts["a value"], "callout_body"), "reason": texts["a reason of a value"]},
                            {**entry, "content": texts["an entry"], "reason": texts["a reason of an entry"]})],
    }


def decided(bench, name: str | None) -> list[dict]:
    """What the page and the JSON file say after the user has accepted what is there, with text ``name`` put back to its first line."""
    texts = {one: one + (MORE if one == name else "") for one in TEXTS}
    run = k.InboxRun(bench, analysed=analysed(texts), without=(k.CAPTURE,))
    failed = {"item_key": f"{INBOX}Broken.md", "stem": "Broken", "path": f"{INBOX}Broken.md", "status": "failed", "run_id": k.RUN,
              "error": {"kind": "x", "message": texts["an error"]}}
    write = run.write
    run.write = lambda file, text: write(file, text + (f"{json.dumps(failed)}\n" if file.endswith("inbox-state.jsonl") else ""))
    run.triage()
    run.setup()
    run.suggest()
    assert run.triage()["approved_suggestions"] == []
    wire = json.loads(run.vault.text(WIRE))
    run.tick(("", "Approved"), ("**Calm** →", "Accept"), ("Log Entries", "Accept"), ("Log Links", "Accept"), ("Proposed MOC", "Approve"))
    run.synthesize()
    found = [json.loads(run.read("tomo-tmp/parsed-suggestions.json")), {key: one for key, one in wire.items() if key not in ("emit_digest", "generated")}]
    return json.loads(json.dumps(found).replace(json.dumps(on_one_line(texts[name]))[1:-1], name) if name else json.dumps(found))


@pytest.mark.parametrize("name", TEXTS)
def test_a_text_of_the_analysis_is_one_line_of_the_document(bench, name):
    """With a line break in it the rest began a line of its own: a heading took the tick of the note, an entry or a link in the reason of
    another stopped Pass 1, so that there was no document at all."""
    assert decided(bench, name) == decided(bench, None)


@pytest.mark.parametrize("text, line", [
    ("a", "a"), ("a  b ", "a  b "), ("", ""), ("a\nb", "a b"), ("a \n\n  - b\n", "a - b"), ("a\r\nb", "a b"), ("a\u2028b\x0bc\x85d", "a b c d"), ("\n", ""),
    ({"x": ["a\nb", 3, None, True], "y": {"z": "c\n"}}, {"x": ["a b", 3, None, True], "y": {"z": "c"}}),
])
def test_only_a_text_with_a_line_break_is_changed(text, line):
    assert on_one_line(text) == line and "\n" not in json.dumps(on_one_line(text), ensure_ascii=False)


# ── The user's own notes in the document ─────────────────────────────────────

NOTED = ["## Notes", "### T5.5 done", "## V2 of the lamp", "### S3 bucket", "# My part", "#### Q3", "- [x] Approved the budget", "- [ ] Approve the budget", "- [x] Accepted offers",
         "- [x] Delete old photos", "- [x] Delete [[Old photos]]", "- [ ] Keep source material", "- [x] Buy milk", "- Milk", "> A quote.", "---", "My own words."]


@pytest.fixture(params=[True, False], ids=["all approved", "all declined"])
def decided_page(bench, request):
    """A document with every part, decided by the user: how the parser reads it, and its lines below the box at the top."""
    run = k.InboxRun(bench, files={f"{k.ASSETS}bed.png": "taken"}, analysed={
        k.NAP: [k.note("Naps", needs_new_moc=True, proposed_moc_topic="Walking", candidate_mocs=[])]})
    run.triage()
    run.setup()
    run.suggest()
    page = re.sub(r"\[.\] (Approve|Accept)\b", f"[{'x' if request.param else ' '}] \\1", run.vault.text(k.DOC)).replace("- [ ] Approved", "- [x] Approved", 1)

    def read(text: str) -> dict:
        run.edit(k.DOC, text) if text != run.vault.text(k.DOC) else None
        [entry] = run.triage()["approved_suggestions"]
        return json.loads(run.call(k.parser, "--file", entry["cache_path"], "--suggestions-doc", "tomo-tmp/suggestions-doc.json",
                                   "--suggestions-json", entry["wire_cache_path"]))
    top, below = page.split("run `/inbox` for Pass 2\n")
    return read, f"{top}run `/inbox` for Pass 2\n", below.split("\n")


@pytest.mark.parametrize("line", NOTED)
def test_a_note_of_the_user_below_every_line_changes_nothing(decided_page, line):
    """`## Notes` below a suggestion took its tick away, `### T5.5 done` stopped the document, `- [x] Approved the budget` approved what was declined
    and `- [x] Delete old photos` had the source of a declined note deleted."""
    read, top, below = decided_page
    before = read(top + "\n".join(below))
    assert len(before["confirmed_items"]) in (0, 6) and before["daily_updates"] and before["attachment_conflict_remedies"]
    assert read(top + "\n".join(f"{one}\n\n{line}\n" for one in below)) == before


def test_the_user_can_change_the_heading_of_a_suggestion(decided_page):
    """Without its dash it is not as Tomo wrote it, but the document has offered its number. The note lies in a folder of the inbox, and only the
    number leads there."""
    read, top, below = decided_page
    page = top + "\n".join(below)
    assert re.search(r"^### S\d+ — Resting$", page, re.M)
    assert read(page.replace(" — Resting\n", " Resting\n")) == read(page)


@pytest.mark.parametrize("decision, labels", {
    "approve": ["Approve", "approve", "Approve ✅ 2026-12-30", "Approve (create this MOC with the Name above) ✅ 2026-12-30", "Approve — yes", "Accept",
                "Accept (add link from daily log)", "Approved", "accepted", "Approved ✅ 2026-12-30", "**Approve**", "==Accepted== (yes)"],
    "keep source": ["Keep source files", "Keep source", "Keep source files (leave the captured inbox notes in place)"],
    "delete source": ["Delete source", "Delete source files", "Delete", "delete source ✅ 2026-12-30"],
    "force atomic": ["Force Atomic Note", "Force Atomic Note (create a standalone note for this item)", "force atomic"],
    None: ["Approved the budget", "Approve the budget", "*Approve* the budget", "Approved [[Naps]]", "**Approve** [[Naps]]", "Approve files", "I approve",
           "Accepted offers", "Accept 3 offers", "Approves", "~~Approve~~", "Keep source material", "Keep", "Keep source files safe",
           "Delete old photos", "Delete [[Day]]", "Deleted", "Force Atomic Note works again", "Skip (keep in inbox)", ""],
}.items(), ids=str)
def test_a_box_decides_by_its_whole_label(decision, labels):
    """The Tasks plugin puts `✅` and a day behind the label of a box the user ticks."""
    assert {label: decision_of(label) for label in labels} == dict.fromkeys(labels, decision)


@pytest.mark.parametrize("page, offered, sections", [
    ("### S01 — A\na\n### T5.5 done\n## Notes\n### S24 Ultra\nb\n### S02 — B\nc", (), {"S01": ["a", "### T5.5 done", "## Notes", "### S24 Ultra", "b"], "S02": ["c"]}),
    ("### S01 — A\na\n### S02 B\nb\n## s03: C\nc", ("S01", "S02", "S03"), {"S01": ["a"], "S02": ["b"], "S03": ["c"]}),
    ("### S01 — A\na\n### S02 B\nb", (), {"S01": ["a", "### S02 B", "b"]}),
    ("### S01 —\na\n ## Proposed MOCs \nb\n### S02 — B\nc", (), {"S01": ["a"], "S02": ["c"]}),
    ("### S01: A\na\n## Notes\nb\n### B2. B\nc", (), {"S01": ["a"], "B2": ["c"]}),
    ("### S01: A\na\n### T5.5 done\nb", ("S01",), {"S01": ["a"], "T5": ["b"]}),
], ids=["headings of the user", "headings the user changed", "one nobody offered", "the next part", "written by hand", "written by hand, with ids"])
def test_where_a_suggestion_begins_and_ends(page, offered, sections):
    assert dict(parser.split_into_sections(page, offered)) == sections


@pytest.mark.parametrize("line", ["**Important:** ask Anna", "- **To do:** ask Anna", "Words."])
def test_a_note_in_the_list_of_mocs_does_not_end_it(line):
    """The ticks below it were read as decisions about the note, so the links to these MOCs were lost without a word."""
    section = parser.parse_section("S01", ["**Link to MOC:**", line, "- [x] [[Nights]]", line, "- [x] [[Days]]", line, "**Decision (atomic note):**", "- [x] Approve"])
    assert section["parent_mocs"] == ["Nights", "Days"] and section["approved"]


@pytest.mark.parametrize("below, mocs", [
    (["**Decision (atomic note):**", "- [x] Approve", "- [x] [[Anna]]"], ["Nights"]), (["- [x] [[Days]]", "- [x] Accept"], ["Nights", "Days"]),
], ids=["a link below the decision", "written by hand, without that line"])
def test_where_the_list_of_mocs_ends(below, mocs):
    section = parser.parse_section("S01", ["**Link to MOC:**", "- [x] [[Nights]]", *below])
    assert section["parent_mocs"] == mocs and section["approved"]


def test_a_task_in_the_list_of_mocs_is_no_moc():
    """And the Placement the user has changed still belongs to the MOC above the task."""
    section = parser.parse_section("S01", ["**Link to MOC:**", "- [x] [[Nights]]", "- [x] Ask [[Anna]]", "- [ ] Buy milk", "**Placement:** under `## Mine`", "- [x] [[Days]]"])
    assert section["parent_mocs"] == ["Nights", "Days"]
    assert [(one["path"], one["anchor"]["value"]) for one in section["candidate_mocs"]] == [("Nights", "Mine")]
