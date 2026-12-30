"""test_052_no_guessed_deletion.py — nothing is deleted by a path made up from a note's name (spec 052 T5.5).

A suggestions document shows display names. Two inbox notes can share one, so `<inbox>/<name>.md` may be the other note,
and its baseline would let the deletion pass. The runs go from the reducer to the set; Kado is a fake.
"""
from __future__ import annotations

import json

import pytest

import test_052_certain_deletions_pass2 as p2
import test_052_section_numbering as k
from lib import source_baselines
from lib.guard_text import body_sha256
from test_052_certain_deletions_pass2 import pass2  # noqa: F401 — a fixture
from test_052_section_numbering import DAY, INBOX, RUN, Run, note, run  # noqa: F401 — run is a fixture

TOP, SUB, NAP = f"{INBOX}Rest.md", f"{INBOX}sub/Rest.md", f"{INBOX}Nap.md"
TEXTS = {TOP: "At the top.\n", SUB: "In the folder.\n", NAP: "Napped.\n"}
UNKNOWN = "Tomo cannot tell which note of this name the suggestion was made from. Check it, then delete it yourself"


def logs(content: str) -> dict:
    return {"kind": "update_daily", "date": DAY, "daily_note_path": f"Calendar/{DAY}", "updates": [
        {"kind": "log_entry", "content": content, "position": "after_last_line", "confidence": 0.9, "reason": "said"}]}


@pytest.fixture
def made(run, tmp_path, monkeypatch, capsys):  # noqa: F811
    """Suggest from ``sources``, change the page, and build the set of what the user approved."""
    class Made:
        def __init__(self, sources: dict):
            self.run, state = run(""), []
            for key, actions in sources.items():
                stem = key.rsplit("/", 1)[-1][:-3]
                state.append({"item_key": key, "stem": stem, "path": key, "status": "done", "run_id": RUN})
                (self.run.root / "tomo-tmp" / "items" / k.to_filename(key)).write_text(
                    json.dumps({"stem": stem, "path": key, "actions": actions}), encoding="utf-8")
            (self.run.root / "tomo-tmp" / "inbox-state.jsonl").write_text(
                "".join(json.dumps(one) + "\n" for one in state), encoding="utf-8")
            self.run.suggest()
            self.page = self.run.root / "tomo-tmp" / "suggestions-rendered.md"
            self.doc = self.run.root / "tomo-tmp" / "suggestions-doc.json"

        def edit(self, old: str, new: str) -> None:
            text = self.page.read_text(encoding="utf-8")
            assert text.count(old) >= 1, old
            self.page.write_text(text.replace(old, new, 1), encoding="utf-8")

        def accept(self, text: str) -> None:
            page = self.page.read_text(encoding="utf-8")
            at = page.index("- [ ] Accept", page.index(text))
            self.page.write_text(f"{page[:at]}- [x] Accept{page[at + 12:]}", encoding="utf-8")

        def another_run(self) -> None:
            """A later Pass 1 run replaced the structured document; it read a note of the same name elsewhere."""
            doc = json.loads(self.doc.read_text(encoding="utf-8").replace("100 Inbox/", "100 Inbox/later/"))
            self.doc.write_text(json.dumps({**doc, "run_id": "2026-12-31T10-00-00Z-fedcba"}), encoding="utf-8")

        def built(self, *argv, wire: bool = False) -> p2.Result:
            wired = ["--suggestions-json", "tomo-tmp/suggestions-wire.json"] if wire else []
            parsed = self.run.parse(*wired, *argv)
            (tmp_path / "parsed.json").write_text(json.dumps(parsed), encoding="utf-8")
            (tmp_path / "config.yaml").write_text("", encoding="utf-8")
            (tmp_path / "groups").mkdir(exist_ok=True)
            vault = {**TEXTS, "T/note.md": p2.SUMMARY, f"Calendar/{DAY}.md": "# Daily Log\n", k.MOC: "# Nights\n"}
            source_baselines.record(p2.FakeKado(vault), RUN, list(TEXTS), tmp_path / p2.REGISTRY)
            cfg = {**p2.CFG, "concepts.calendar.granularities.daily.path": "Calendar/"}
            monkeypatch.setattr(p2.ir, "load_config", lambda _path: cfg)
            monkeypatch.setattr(p2.ir, "KadoClient", lambda: p2.FakeKado(vault))
            monkeypatch.setattr("sys.argv", [
                "instruction-render.py", "--suggestions", "parsed.json", "--output-dir", "tomo-tmp/rendered",
                "--config", "config.yaml", "--upstream-type", "suggestions", "--run-id", "2026-12-31-090000-ef56",
                "--tag-handler-groups-dir", "groups", "--shared-ctx", "none.json"])
            return p2.Result(tmp_path, p2.ir.main(), capsys)
    (tmp_path / p2.REGISTRY.parent).mkdir()
    return Made


def two_of_a_name(made) -> object:
    page = made({TOP: [note("Top rest", False)], SUB: [logs("Slept")]})
    page.edit("- [x] Approve\n", "- [ ] Approve\n")
    return page


def assert_kept(result: p2.Result, name: str = "Rest") -> None:
    line = f"- ⚠️ **Not deleted:** [[{name}]] — {UNKNOWN}"
    assert result.deleted == [] and result.relay == [line] and result.md.count(line) == 1
    assert result.audit.returncode == 0, result.audit.stdout
    assert "guessed_path" not in json.dumps(result.doc)


# ── The entry's text is the user's ───────────────────────────────────────────

@pytest.mark.parametrize("text", ["Slept", "Slept well"])
def test_an_edited_entry_still_deletes_its_own_note(made, text):
    page = two_of_a_name(made)
    page.edit("— Slept", f"— {text}")
    page.accept(f"— {text}")
    result = page.built()
    assert result.deleted == [SUB] and result.relay == [] and result.audit.returncode == 0, result.audit.stdout
    [deletion] = [a for a in result.doc["actions"] if a["action"] == "delete_source"]
    assert deletion["expected_body_sha256"] == body_sha256(TEXTS[SUB])


def test_two_namesakes_of_one_day_stay_apart_by_their_paths(made):
    page = made({TOP: [logs("Dozed")], SUB: [logs("Slept")]})
    page.edit("— Slept", "— Slept well")
    page.accept("— Slept well")
    assert page.built().deleted == [SUB]


def test_a_bare_name_counts_when_one_source_of_the_day_has_it(made):
    page = two_of_a_name(made)
    page.edit("[[100 Inbox/sub/Rest|Rest]]", "[[Rest]]")
    page.edit("— Slept", "— Slept well")
    page.accept("— Slept well")
    assert page.built().deleted == [SUB]


def test_a_bare_name_two_sources_of_the_day_have_deletes_nothing(made):
    page = made({TOP: [logs("Dozed")], SUB: [logs("Slept")]})
    page.edit("[[100 Inbox/sub/Rest|Rest]]", "[[Rest]]")
    page.edit("— Slept", "— Slept well")
    page.accept("— Slept well")
    assert_kept(page.built())


def test_a_bare_name_with_the_text_unchanged_is_still_one_of_them(made):
    page = made({TOP: [logs("Dozed")], SUB: [logs("Slept")]})
    page.edit("[[100 Inbox/sub/Rest|Rest]]", "[[Rest]]")
    page.accept("— Slept")
    assert page.built().deleted == [SUB]


def test_a_source_line_that_names_another_note_deletes_neither(made):
    page = made({NAP: [logs("Napped")]})
    page.edit("[[Nap]]", "[[Rest]]")
    page.accept("— Napped")
    assert_kept(page.built())


# ── The structured document ──────────────────────────────────────────────────

@pytest.mark.parametrize("gone", ["missing", "of another run"])
def test_without_the_document_of_its_run_the_wire_tells_the_notes_apart(made, gone):
    page = two_of_a_name(made)
    page.accept("— Slept")
    page.doc.unlink() if gone == "missing" else page.another_run()
    result = page.built(wire=True)
    assert result.deleted == [SUB] and result.relay == [] and result.audit.returncode == 0


@pytest.mark.parametrize("gone", ["missing", "of another run"])
def test_without_either_nothing_is_deleted(made, gone):
    page = two_of_a_name(made)
    page.accept("— Slept")
    page.doc.unlink() if gone == "missing" else page.another_run()
    assert_kept(page.built())


@pytest.mark.parametrize("ticked", [False, True], ids=["filed", "ticked"])
def test_a_section_without_its_path_deletes_nothing(made, ticked):
    page = made({TOP: [{**note("Top rest", False), "candidate_mocs": []}]})
    if ticked:
        page.edit("- [x] Approve\n", "- [ ] Approve\n- [x] Delete source\n")
    page.doc.unlink()
    assert_kept(page.built())


def test_places_and_members_come_from_the_wire_too(run):  # noqa: F811
    r = run("DAPB")
    r.suggest()
    before = k.bound(r.parse())
    (r.root / "tomo-tmp" / "suggestions-doc.json").write_text(json.dumps({"run_id": "another", "sections": []}), encoding="utf-8")
    assert k.bound(r.parse("--suggestions-json", "tomo-tmp/suggestions-wire.json")) == before == k.promised(r.names)


def test_a_wire_without_the_path_deletes_nothing(made):
    page = made({TOP: [{**note("Top rest", False), "candidate_mocs": []}]})
    path = page.run.root / "tomo-tmp" / "suggestions-wire.json"
    wire = json.loads(path.read_text(encoding="utf-8"))
    del wire["suggestions"][0]["item_key"]
    wire["suggestions"][0].update(decision="skip", delete_source=True)      # edited, so only the wire counts
    path.write_text(json.dumps(wire), encoding="utf-8")
    assert_kept(page.built(wire=True))


def test_a_link_changed_into_that_of_another_row_does_not_take_its_note(run):  # noqa: F811
    """A log link has no Source line, so two rows with one target are told apart only while both were rendered."""
    from lib.daily_updates_doc import enrich_daily_updates_with_item_keys as enrich
    doc = {"daily_notes_updates": [{"daily_note_stem": DAY, "log_links": [
        {"target_stem": "A", "source_item_key": NAP}, {"target_stem": "B", "source_item_key": SUB}]}]}
    rows = [{"target_stem": "B"}, {"target_stem": "B"}]
    enrich([{"date": DAY, "log_links": rows}], doc)
    assert not any("source_item_key" in row for row in rows)
    enrich([{"date": DAY, "log_links": rows[:1]}], doc)
    assert rows[0]["source_item_key"] == SUB
