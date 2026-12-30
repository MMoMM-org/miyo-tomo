"""test_052_bound_to_the_right_note.py — members of a new MOC and entries of a daily note name the note the user saw (spec 052 T5.5).

Two joins beside the numbers of the headings went by less than the document says. The members of a proposed MOC went by
their source, so a source with two notes could put the other one into the MOC. A daily entry went by its tracker's name,
so two notes that set the same tracker lost their identity, and a guessed path deleted a note that nobody had filed.
"""
from __future__ import annotations

import json
import re

import pytest

import test_052_section_numbering as k
from lib.proposed_moc_block import bind_members
from lib.section_ids import by_cluster_key
from test_052_certain_deletions_pass2 import pass2  # noqa: F401 — a fixture
from test_052_section_numbering import DAY, INBOX, Run, headings, note, run  # noqa: F401 — run is a fixture

TOPIC = {"needs_new_moc": True, "proposed_moc_topic": "Sleep"}
KINDS = {
    "S": lambda n: [note(f"{n} member", False, **TOPIC)],
    "M": lambda n: [note(f"{n} member", True, **TOPIC), note(f"{n} other", False)],
    "W": lambda n: [note(f"{n} other", True), note(f"{n} member", False, **TOPIC)],
    "V": lambda n: [note(f"{n} member", True, **TOPIC), note(f"{n} also member", False, **TOPIC)],
}


@pytest.fixture(autouse=True)
def more_kinds(monkeypatch):
    for kind, actions in KINDS.items():
        monkeypatch.setitem(k.KINDS, kind, actions)


def members(parsed: dict) -> set[str]:
    titles = {item["id"]: item["title"] for item in parsed["confirmed_items"]}
    [moc] = [item for item in parsed["confirmed_items"] if item["action"] == "create_moc"]
    assert not {"member_stems", "topic", "resolve_id"} & {field for item in parsed["confirmed_items"] for field in item}
    named = [one.strip() for one in (moc["supporting_items"] or "").split(",") if one.strip()]
    assert len(named) == len(set(named))
    return {titles[one] for one in named}


def approve_moc(r: Run, name: str = "suggestions", without: tuple = ()) -> None:
    """The user takes the MOC, and every note but those of ``without``; the same on the wire."""
    page, wire = (r.root / "tomo-tmp" / f"{name}-{what}" for what in ("rendered.md", "wire.json"))
    text = page.read_text(encoding="utf-8")
    head, mocs = text.split("## Proposed MOCs")
    for title in without:
        head = re.sub(rf"(— {title}\n.*?)- \[x\] Approve\n", r"\1- [ ] Approve\n", head, count=1, flags=re.DOTALL)
    page.write_text(f"{head}## Proposed MOCs{mocs.replace('- [ ] Approve', '- [x] Approve')}", encoding="utf-8")
    data = json.loads(wire.read_text(encoding="utf-8"))
    for moc in data["proposed_mocs"]:
        moc["decision"] = "approve"
    for one in data["suggestions"]:
        if one["title"] in without:
            one["decision"] = "skip"
    wire.write_text(json.dumps(data), encoding="utf-8")


@pytest.mark.parametrize("kinds", ["DAS", "SDA", "DDSDS", "SSD", "M", "W", "V", "DMA", "ADWS", "XMS", "MWV"])
def test_the_new_moc_gets_the_notes_it_was_proposed_for(run, kinds):  # noqa: F811
    r = run(kinds)
    r.suggest()
    wanted = {title for title in headings(r.text()) if title.endswith("member")}
    approve_moc(r)
    assert members(r.parse()) == members(r.parse_wire()) == wanted


@pytest.mark.parametrize("kinds", ["MS", "WS"])
def test_a_member_the_user_did_not_take_is_not_replaced_by_its_neighbour(run, kinds):  # noqa: F811
    r = run(kinds)
    r.suggest()
    approve_moc(r, without=(f"N0{kinds[0]} member",))
    assert members(r.parse()) == members(r.parse_wire()) == {"N1S member"}


def test_members_from_the_companion_document(run):  # noqa: F811
    """Its numbers begin at S01 again, and the notes taken from it get new ones."""
    r = run("AMS", force_atomic=True)
    r.suggest("suggestions-fan", "--fan-resolve")
    approve_moc(r, "suggestions-fan")
    entries = "".join(f"- after_last_line — entry {n}\n  - Source: [[{n}]]\n  - [x] Accept\n  - [x] Force Atomic Note\n" for n in r.names)
    (r.root / "tomo-tmp" / "suggestions-rendered.md").write_text(
        f"## Daily Notes Updates\n\n### [[{DAY}]]\n\n**Possible Log Entries (inline text):**\n{entries}", encoding="utf-8")
    (r.root / "tomo-tmp" / "suggestions-doc.json").write_text("{}", encoding="utf-8")
    assert members(r.parse("--fan-resolve-file", "tomo-tmp/suggestions-fan-rendered.md")) == {"N1M member", "N2S member"}


def test_a_member_whose_note_came_from_the_companion_document_is_found(run):  # noqa: F811
    r = run("SS", force_atomic=True)
    r.suggest("suggestions-fan", "--fan-resolve")
    r.suggest()
    approve_moc(r, without=("N0S member", "N1S member"))
    page = r.root / "tomo-tmp" / "suggestions-rendered.md"
    text = page.read_text(encoding="utf-8")
    only_mocs = text[text.index("## Proposed MOCs"):]
    entry = "- after_last_line — entry\n  - Source: [[N1S]]\n  - [x] Accept\n  - [x] Force Atomic Note\n"
    page.write_text(f"## Daily Notes Updates\n\n### [[{DAY}]]\n\n**Possible Log Entries (inline text):**\n{entry}\n{only_mocs}", encoding="utf-8")
    assert members(r.parse("--fan-resolve-file", "tomo-tmp/suggestions-fan-rendered.md")) == {"N1S member"}


def merged(r: Run, *taken: str, sources: tuple) -> dict:
    """The main document proposes the MOC and keeps none of its notes; ``taken`` are those of the companion the user takes."""
    page = r.root / "tomo-tmp" / "suggestions-rendered.md"
    text = page.read_text(encoding="utf-8")
    entries = "".join(f"- after_last_line — entry {s}\n  - Source: [[{s}]]\n  - [x] Accept\n  - [x] Force Atomic Note\n" for s in sources)
    page.write_text(f"## Daily Notes Updates\n\n### [[{DAY}]]\n\n**Possible Log Entries (inline text):**\n{entries}\n"
                    + text[text.index("## Proposed MOCs"):], encoding="utf-8")
    fan = r.root / "tomo-tmp" / "suggestions-fan-rendered.md"
    text = re.sub(r"- \[x\] Approve\n", "- [ ] Approve\n", fan.read_text(encoding="utf-8"))
    for title in taken:
        text = re.sub(rf"(— {title}\n.*?)- \[ \] Approve\n", r"\1- [x] Approve\n", text, count=1, flags=re.DOTALL)
    fan.write_text(text, encoding="utf-8")
    return r.parse("--fan-resolve-file", "tomo-tmp/suggestions-fan-rendered.md")


def companion(run, monkeypatch, actions) -> Run:  # noqa: F811
    """The main document has one note of N0S, the companion what ``actions`` makes of the same source."""
    r = run("S", force_atomic=True)
    r.suggest()
    approve_moc(r, without=("N0S member",))
    monkeypatch.setitem(k.KINDS, "S", actions)
    Run(r.root, monkeypatch, r.capsys, "S", force_atomic=True).suggest("suggestions-fan", "--fan-resolve")
    return r


@pytest.mark.parametrize("titles, taken, member", [
    (("N0S member", "N0S other"), ("N0S member", "N0S other"), "N0S member"),
    (("N0S other", "N0S member"), ("N0S member", "N0S other"), "N0S member"),
    (("N0S member", "N0S other"), ("N0S other",), None),
    (("N0S anew",), ("N0S anew",), "N0S anew"),
])
def test_the_companion_has_two_notes_of_the_source(run, monkeypatch, titles, taken, member):  # noqa: F811
    parsed = merged(companion(run, monkeypatch, lambda _n: [note(t, False) for t in titles]), *taken, sources=("N0S",))
    assert members(parsed) == ({member} if member else set()) and "unclear_members" not in parsed


def test_two_new_titles_bind_none_and_are_told(run, monkeypatch):  # noqa: F811
    titles = ("N0S night", "N0S day")
    parsed = merged(companion(run, monkeypatch, lambda _n: [note(t, False) for t in titles]), *titles, sources=("N0S",))
    assert members(parsed) == set()
    assert parsed["unclear_members"] == [{"moc": "Sleep (MOC)", "note": "N0S member"}]


@pytest.mark.parametrize("own", ["a", "b"])
def test_two_namesakes_in_the_companion_do_not_stand_in_for_each_other(own):
    keys = {name: f"{INBOX}{name}/Rest.md" for name in "ab"}

    def doc(*names: str) -> dict:
        return {"sections": [{"id": f"S{at:02d}", "stem": "Rest", "item_key": keys[name], "actions": [
            {"kind": "create_atomic_note", "suggestion_id": f"S{at:02d}", "item": {"title": "Rest"}}]} for at, name in enumerate(names, 1)]}

    member = {"from_resolve": False, **by_cluster_key(doc(own))["S01"]}
    made = [{"id": f"S1{at}", "resolve_id": f"S{at:02d}", "source_path": "Rest", "item_key": keys[name], "title": "Rest"}
            for at, name in enumerate("ab", 1)]
    moc = {"id": "MOC01", "action": "create_moc", "title": "Sleep", "member_stems": [member]}
    assert bind_members([*made, moc], doc(own), doc("a", "b")) == []
    assert moc["supporting_items"] == {"a": "S11", "b": "S12"}[own]


def test_a_member_that_is_not_clear_is_told_and_the_run_goes_on(pass2):  # noqa: F811
    parsed_moc = {"id": "MOC01", "action": "create_moc", "type": "moc", "title": "Sleep (MOC)", "template": "T/note.md", "source_path": None,
                  "destination": "Atlas/200 Maps/", "parent_moc": None, "parent_mocs": [], "tags": [], "supporting_items": ""}
    result = pass2([parsed_moc], unclear=[{"moc": "Sleep (MOC)", "note": "N0S member"}])
    line = ("- ⚠️ **Not changed:** the entry for [[N0S member]] in [[Sleep (MOC)]] — several notes were made from its source, and "
            "Tomo cannot tell which one belongs there")
    assert result.relay == [line] and line in result.md and result.audit.returncode == 0, result.audit.stdout


# ── Entries of a daily note ──────────────────────────────────────────────────

def of_day(key: str, field: str, value: int) -> list[dict]:
    return [{"kind": "update_daily", "date": DAY, "daily_note_path": f"Calendar/{DAY}", "updates": [
        {"kind": "tracker", "field": field, "value": value, "syntax": "inline_field", "confidence": 0.9, "reason": "said"},
        {"kind": "log_entry", "content": "Slept", "position": "after_last_line", "confidence": 0.9, "reason": "said"}]}]


def daily(r: Run, *sources: str) -> dict:
    """A run over ``sources``; every one sets the same tracker and logs the same words."""
    state = []
    for at, key in enumerate(sources):
        stem = key.rsplit("/", 1)[-1][:-3]
        state.append({"item_key": key, "stem": stem, "path": key, "status": "done", "run_id": k.RUN})
        (r.root / "tomo-tmp" / "items" / k.to_filename(key)).write_text(
            json.dumps({"stem": stem, "path": key, "actions": of_day(key, "Sleep", at)}), encoding="utf-8")
    (r.root / "tomo-tmp" / "inbox-state.jsonl").write_text("".join(json.dumps(one) + "\n" for one in state), encoding="utf-8")
    return r.suggest()


def keys(parsed: dict, bucket: str) -> list:
    return [entry.get("source_item_key") for day in parsed["daily_updates"] for entry in day[bucket]]


@pytest.mark.parametrize("sources", [
    ("Nap.md", "Rest.md"), ("Rest.md", "sub/Rest.md"), ("Nap.md", "a/Rest.md", "b/Rest.md", "Rest.md")], ids=len)
def test_notes_that_say_the_same_about_a_day_stay_apart(run, sources):  # noqa: F811
    r = run("")
    doc = daily(r, *(INBOX + name for name in sources))
    for bucket in ("trackers", "log_entries"):
        wanted = [entry["source_item_key"] for day in doc["daily_notes_updates"] for entry in day[bucket]]
        assert sorted(wanted) == sorted(INBOX + name for name in sources)
        assert keys(r.parse(), bucket) == wanted


def test_a_row_the_user_took_out_does_not_shift_the_others(run):  # noqa: F811
    r = run("")
    daily(r, *(INBOX + name for name in ("Nap.md", "a/Rest.md", "b/Rest.md")))
    page = r.root / "tomo-tmp" / "suggestions-rendered.md"
    text = page.read_text(encoding="utf-8")
    row = text.index("- **Sleep** → `1`")
    page.write_text(text[:row] + text[text.index("- **Sleep** → `2`"):], encoding="utf-8")
    assert keys(r.parse(), "trackers") == [f"{INBOX}Nap.md", f"{INBOX}b/Rest.md"]
