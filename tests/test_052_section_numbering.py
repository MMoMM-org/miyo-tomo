"""test_052_section_numbering.py — the number a suggestion is shown under is the one Pass 2 looks it up by (spec 052 T5.5).

The reducer counts sources, the document counts suggestions. The two run apart as soon as a source makes no suggestion
(its text only feeds the daily note), makes several, or has no usable result. Read by the wrong count, a note got the
place of its neighbour in the MOC. Every test goes through the scripts' own arguments: reducer, renderer, parser.
"""
from __future__ import annotations

import importlib.util
import itertools
import json
import re
import sys
from pathlib import Path

import jsonschema
import pytest

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = REPO / "tomo" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from lib.item_key import to_filename  # noqa: E402

RUN, INBOX, MOC, DAY = "2026-12-30T10-00-00Z-abcdef", "100 Inbox/", "Atlas/200 Maps/Nights.md", "2026-12-29"


def _script(name: str):
    spec = importlib.util.spec_from_file_location(f"t55_{name.replace('-', '_')}", SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


reducer, renderer, parser = map(_script, ("suggestions-reducer", "suggestions-render", "suggestion-parser"))


def note(title: str, placed: bool, **more) -> dict:
    moc = {"path": MOC, "score": 0.9, "pre_check": True}
    if placed:
        moc["anchor"] = {"type": "callout", "value": None, "placement": "before", "new_section": f"For {title}"}
    return {"kind": "create_atomic_note", "suggested_title": title, "template": "T/note.md", "location": "Notes/",
            "candidate_mocs": [moc], "tags_to_add": [], "atomic_note_worthiness": 0.9, "classification": None,
            "summary": f"About {title}.", **more}


def of_day(name: str) -> dict:
    return {"kind": "update_daily", "date": DAY, "daily_note_path": f"Calendar/{DAY}", "updates": [
        {"kind": "tracker", "field": f"Field {name}", "value": 1, "syntax": "inline_field", "confidence": 0.9, "reason": "said"}]}


# One letter per source: what the analyst made of it.
KINDS = {
    "D": lambda n: [of_day(n)],
    "A": lambda n: [note(f"{n} one", True)],
    "P": lambda n: [note(f"{n} one", False)],
    "T": lambda n: [of_day(n), note(f"{n} one", False)],
    "B": lambda n: [note(f"{n} one", True), note(f"{n} two", False)],
    "C": lambda n: [note(f"{n} one", False), note(f"{n} two", True)],
    "X": lambda n: None,                                                     # no result file
}


class Run:
    def __init__(self, root: Path, monkeypatch, capsys, kinds: str, **more):
        self.root, self.monkeypatch, self.capsys = root, monkeypatch, capsys
        monkeypatch.chdir(root)
        self.names = [f"N{at}{kind}" for at, kind in enumerate(kinds)]            # the reducer goes by name
        (root / "tomo-tmp" / "items").mkdir(parents=True, exist_ok=True)
        lines = []
        for name in self.names:
            key = f"{INBOX}{name}/{name}.md"
            lines.append({"item_key": key, "stem": name, "path": key, "status": "done", "run_id": RUN})
            actions = KINDS[name[-1]](name)
            if actions is not None:
                (root / "tomo-tmp" / "items" / to_filename(key)).write_text(
                    json.dumps({"stem": name, "path": key, "actions": actions, **more}), encoding="utf-8")
        (root / "tomo-tmp" / "inbox-state.jsonl").write_text("".join(json.dumps(x) + "\n" for x in lines), encoding="utf-8")

    def call(self, mod, *argv) -> str:
        self.monkeypatch.setattr("sys.argv", [mod.__name__, *map(str, argv)])
        code = mod.main()
        out, err = self.capsys.readouterr()
        assert not code, err
        return out

    def suggest(self, name: str = "suggestions", *flags) -> dict:
        doc = f"tomo-tmp/{name}-doc.json"
        self.call(reducer, "--run-id", RUN, "--profile", "miyo", "--output", doc, "--no-kado", *flags)
        self.render(name)
        return self.read(doc)

    def render(self, name: str = "suggestions") -> None:
        self.call(renderer, "--input", f"tomo-tmp/{name}-doc.json", "--output", f"tomo-tmp/{name}-rendered.md",
                  "--json-output", f"tomo-tmp/{name}-wire.json")

    def read(self, name: str) -> dict:
        return json.loads((self.root / name).read_text(encoding="utf-8"))

    def text(self, name: str = "suggestions") -> str:
        return (self.root / "tomo-tmp" / f"{name}-rendered.md").read_text(encoding="utf-8")

    def parse(self, *more) -> dict:
        return json.loads(self.call(parser, "--file", "tomo-tmp/suggestions-rendered.md",
                                    "--suggestions-doc", "tomo-tmp/suggestions-doc.json", *more))

    def parse_wire(self) -> dict:
        """The set of a user who edited the suggestions in Hashi: the digest no longer fits, so only the wire counts."""
        wire = self.read("tomo-tmp/suggestions-wire.json")
        for one in wire["suggestions"]:
            one["tags"] = ["edited"]
        (self.root / "tomo-tmp" / "edited.json").write_text(json.dumps(wire), encoding="utf-8")
        return self.parse("--suggestions-json", "tomo-tmp/edited.json")


@pytest.fixture
def run(tmp_path, monkeypatch, capsys):
    return lambda kinds, **more: Run(tmp_path, monkeypatch, capsys, kinds, **more)


def promised(names: list[str]) -> dict:
    """Per suggested title its note and the new section it was given; None where no place was found."""
    out = {}
    for name in names:
        for action in KINDS[name[-1]](name) or []:
            if action["kind"] == "create_atomic_note":
                anchor = action["candidate_mocs"][0].get("anchor")
                out[action["suggested_title"]] = (f"{INBOX}{name}/{name}.md", anchor and anchor["new_section"])
    return out


def bound(parsed: dict) -> dict:
    out = {}
    for item in parsed["confirmed_items"]:
        places = [moc["anchor"].get("new_section") for moc in item["candidate_mocs"]]
        assert len(places) <= 1 and item["parent_mocs"], item
        out[item["title"]] = (item["item_key"], places[0] if places else None)
    return out


def headings(text: str) -> dict:
    return {title: sid for sid, title in re.findall(r"^### (S\d+) — (.+)$", text, re.MULTILINE)}


ORDERS = sorted({"".join(p) for kinds in ("DAP", "DPA", "DDAP", "BPA", "CPA", "XAP", "DBAP") for p in itertools.permutations(kinds)})


@pytest.mark.parametrize("kinds", ORDERS)
def test_every_note_keeps_its_own_source_and_its_own_place(run, kinds):
    r = run(kinds)
    r.suggest()
    assert promised(r.names), "a run without a suggestion proves nothing"
    assert bound(r.parse()) == promised(r.names)
    assert bound(r.parse_wire()) == promised(r.names)


def test_a_place_the_user_was_not_shown_is_not_used(run):
    r = run("DAP")
    r.suggest()
    block = r.text().split("— N2P one")[1]
    assert "**Placement:**" not in block and "For N1A one" not in block
    assert bound(r.parse())["N2P one"] == (f"{INBOX}N2P/N2P.md", None)


@pytest.mark.parametrize("kinds", ["DTA", "TDA", "BTD", "XTD", "TT"])
def test_a_tracker_names_the_heading_of_its_note_or_none(run, kinds):
    """The number stood for another note, or for none, wherever the two counts had run apart."""
    r = run(kinds)
    doc = r.suggest()
    shown = headings(r.text())
    assert shown
    trackers = [t for day in doc["daily_notes_updates"] for t in day["trackers"]]
    assert len(trackers) == sum(name[-1] in "DT" for name in r.names)
    for tracker in trackers:
        name = tracker["source_stem"]
        sid = shown.get(f"{name} one")
        assert tracker["source_section"] == sid
        assert re.search(rf"- Source: \[\[[^\]]*{name}[^\]]*\]\]{re.escape(f' ({sid})') if sid else ''}$", r.text(), re.MULTILINE)
    jsonschema.validate(doc, json.loads((REPO / "tomo/schemas/suggestions-doc.schema.json").read_text(encoding="utf-8")))


def test_no_number_changes_that_the_user_or_hashi_sees(run):
    r = run("DAXBDP")
    r.suggest()
    assert headings(r.text()) == {"N1A one": "S01", "N3B one": "S02", "N3B two": "S03", "N5P one": "S04"}
    wire = r.read("tomo-tmp/suggestions-wire.json")
    assert {s["title"]: s["id"] for s in wire["suggestions"]} == headings(r.text())
    jsonschema.validate(wire, json.loads((REPO / "tomo/schemas/suggestions-wire.schema.json").read_text(encoding="utf-8")))


@pytest.mark.parametrize("kinds", ["BP", "CPA", "PCA"])
def test_the_companion_document_is_read_by_its_own_numbers(run, kinds):
    """Every item was asked for with Force Atomic Note, so the main document has only the log entries that asked."""
    r = run(kinds, force_atomic=True)
    r.suggest("suggestions-fan", "--fan-resolve")
    fan = r.text("suggestions-fan")
    entries = "".join(f"- after_last_line — entry {n}\n  - Reason: said\n  - Source: [[{n}]]\n  - [x] Accept\n  - [x] Force Atomic Note\n"
                      for n in r.names)
    (r.root / "tomo-tmp" / "suggestions-rendered.md").write_text(
        f"## Daily Notes Updates\n\n### [[{DAY}]]\n\n**Possible Log Entries (inline text):**\n{entries}", encoding="utf-8")
    (r.root / "tomo-tmp" / "suggestions-doc.json").write_text("{}", encoding="utf-8")
    assert "doc_type: suggestions-fan" in fan
    assert bound(r.parse("--fan-resolve-file", "tomo-tmp/suggestions-fan-rendered.md")) == promised(r.names)


def test_a_document_delivered_before_the_change_is_read_right(run):
    """It has the right numbers beside its actions; only the hint behind a tracker is wrong, and nothing reads it."""
    r = run("DTAP")
    doc = r.suggest()
    for day in doc["daily_notes_updates"]:
        for at, tracker in enumerate(day["trackers"], start=1):
            tracker["source_section"] = f"S{at:02d}"
        doc["rendered_daily_updates_md"] = re.sub(r"(Source: \[\[N0D\]\])", r"\1 (S01)", doc["rendered_daily_updates_md"]).replace(
            "[[N1T]] (S01)", "[[N1T]] (S02)")
    (r.root / "tomo-tmp" / "suggestions-doc.json").write_text(json.dumps(doc), encoding="utf-8")
    r.render()
    assert "[[N0D]] (S01)" in r.text() and "[[N1T]] (S02)" in r.text()
    assert bound(r.parse()) == bound(r.parse_wire()) == promised(r.names)


def test_a_document_from_before_the_flat_numbers_is_read_by_its_section_ids(run):
    r = run("DAP")
    doc = r.suggest()
    for section in doc["sections"]:
        for action in section["actions"]:
            del action["suggestion_id"]
    (r.root / "tomo-tmp" / "suggestions-doc.json").write_text(json.dumps(doc), encoding="utf-8")
    r.render()
    assert headings(r.text()) == {"N1A one": "S02", "N2P one": "S03"}
    assert bound(r.parse()) == promised(r.names)
