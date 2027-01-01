"""test_052_day_entry_deletes.py — the user is told that an accepted entry for the day deletes its inbox note (spec 052 T5.6).

The owner's decision of 2026-12-31: it does, also when the suggestion of that note is declined. The document and the set said that the
note is kept. Every run goes through both passes. All data is invented.
"""
from __future__ import annotations

import json

import pytest

from inbox_run_checks import settled
from inbox_run_kit import ANALYSED, DAILY, DOC, MEMO, PICTURE, WIRE, InboxRun, note, of_day, tracker
from lib.day_entries import DELETES, LINK, WEAK_DELETES, WEAK_STAYS
from producer_sweep_kit import INBOX, Bench

NAP, TEA = f"{INBOX}Tired.md", f"{INBOX}Tea.md"
ENTRY = of_day(tracker("Sleep", 6060606, "inline_field"))
LOGGED = of_day({"kind": "log_entry", "content": "Dozed", "position": "after_last_line", "time": None})


def linking(target: str) -> dict:
    return of_day({"kind": "log_link", "target_stem": target, "position": "after_last_line", "time": None})


WEAK = {"atomic_note_worthiness": 0.3, "anchor": None}
KEEP = "- [ ] Keep source files"
DECLINED = "Skipped by user (kept in inbox)."
DELETED = "Suggestion declined. The inbox note is deleted all the same, because something else you approved or ticked deletes it."


@pytest.fixture
def start(tmp_path, monkeypatch, capsys):
    def suggested(analysed: dict) -> InboxRun:
        run = InboxRun(Bench(tmp_path, monkeypatch, capsys), without=(*ANALYSED, MEMO, PICTURE), files={p: f"About {p}.\n" for p in analysed},
                       analysed=analysed)
        run.triage(), run.setup()
        run.recorded = run.files
        run.suggest()
        run.tick(("", "Approved"))
        return run
    return suggested


def decline(run: InboxRun) -> None:
    if "- [x] Approve\n" in run.vault.text(DOC):
        run.edit(DOC, lambda text: text.replace("- [x] Approve\n", "- [ ] Approve\n"))


def build(run: InboxRun) -> None:
    run.synthesize()
    run.built = run.files


def skips(run: InboxRun) -> list[str]:
    return [one["reason"] for one in run.doc["actions"] if one["action"] == "skip"]


# ── The document ─────────────────────────────────────────────────────────────

@pytest.mark.parametrize("more", [{}, WEAK], ids=["ordinary", "weak"])
def test_the_document_says_once_what_an_accepted_entry_does(start, more):
    page = start({NAP: [note("Naps", **more), ENTRY], TEA: [note("Teas", **more), ENTRY]}).shown
    assert page.count(DELETES) == 1 and page.index(DELETES) < page.index("- [ ] Accept")
    assert page.count(WEAK_DELETES) == (2 if more else 0) and page.count(KEEP) == 2
    assert WEAK_STAYS not in page and "kept in inbox" not in page


@pytest.mark.parametrize("analysed", [{NAP: [note("Naps", **WEAK)]}, {NAP: [note("Naps", **WEAK)], TEA: [ENTRY]}],
                         ids=["no entry", "an entry of another note"])
def test_without_entries_a_weak_suggestion_says_what_it_said(start, analysed):
    page = start(analysed).shown
    assert WEAK_STAYS in page and "below the 0.5 threshold; kept in inbox." in page
    assert DELETES not in page and WEAK_DELETES not in page and KEEP not in page


def test_an_entry_the_day_already_has_deletes_nothing(start):
    """It is told and not offered, so the user cannot accept it."""
    held = of_day(tracker("Sleep", 7070707, "inline_field"))
    page = start({NAP: [note("Naps", **WEAK), held]}).shown
    assert "- [ ] Accept" not in page and WEAK_STAYS in page and DELETES not in page


def test_each_weak_suggestion_of_a_note_has_the_box(start):
    page = start({NAP: [note("Naps", **WEAK), note("Sofas", **WEAK), ENTRY]}).shown
    assert page.count(KEEP) == page.count(WEAK_DELETES) == 2 and page.count(DELETES) == 1


@pytest.mark.parametrize("analysed, told", [
    ({NAP: [note("Naps"), LOGGED]}, 1), ({NAP: [note("Naps"), ENTRY]}, 0), ({NAP: [note("Naps", **WEAK), LOGGED]}, 0),
    ({NAP: [note("Naps", **WEAK), linking("Naps")]}, 1), ({NAP: [note("Naps"), linking("Old list")]}, 0)])
def test_a_link_to_a_note_that_may_not_be_made_is_explained(start, analysed, told):
    assert start(analysed).shown.count(LINK) == told


# ── The set ──────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("more", [{}, WEAK], ids=["ordinary", "weak"])
@pytest.mark.parametrize("accepted", [True, False], ids=["accepted", "not accepted"])
def test_the_set_says_what_happens_to_the_note(start, more, accepted):
    run = start({NAP: [note("Naps", **more), ENTRY]})
    decline(run)
    run.tick(("", "Accept")) if accepted else None
    build(run)
    assert skips(run) == [DELETED if accepted else DECLINED] and (DELETED in run.readable) == accepted
    assert settled(run, by_hand=accepted) == {} and (NAP in run.files) != accepted


@pytest.mark.parametrize("more", [{}, WEAK], ids=["ordinary", "weak"])
def test_keep_source_files_keeps_it_there(start, more):
    run = start({NAP: [note("Naps", **more), ENTRY]})
    decline(run)
    run.tick(("", "Accept"), ("**Suggested name:** Naps", "Keep source files"))
    build(run)
    assert skips(run) == [DECLINED] and set(run.named) == {"set Sleep"} and settled(run) == {} and NAP in run.files
    assert [line.split(" — ")[1] for line in run.relay] == ['you ticked "Keep source files" for it']


def test_a_deletion_that_is_held_back_is_none(start):
    """The note was changed in between by text that is not filed, so it stays, and the reason stays true."""
    run = start({NAP: [note("Naps"), ENTRY]})
    decline(run)
    run.tick(("", "Accept"))
    run.edit(NAP, "---\nTyped here.\n---\nAbout it.\n")
    build(run)
    assert skips(run) == [DECLINED] and "delete Tired" not in run.named


def test_the_link_to_a_declined_note_is_still_written(start):
    run = start({NAP: [note("Naps"), LOGGED]})
    decline(run)
    run.tick(("Log Links", "Accept"))
    build(run)
    assert set(run.named) == {"log Naps", "delete Tired"} and settled(run) == {} and "[[Naps]]" in run.files[DAILY]


# ── Keep source files beside Force Atomic Note ───────────────────────────────

def forced(run: InboxRun, approved: bool) -> InboxRun:
    """The companion document of a weak suggestion, which the user approves or declines."""
    run.tick(("", "Accept"), ("**Suggested name:** Naps", "Force Atomic Note"), ("**Suggested name:** Naps", "Keep source files"))
    mark = "x" if approved else " "
    fan = (f"---\ntomo:\n  doc_type: suggestions-fan\n  state: pending-approval\n  run_id: r\n---\n\n- [{mark}] Approved\n\n## Suggestions\n\n### S01 — Naps\n"
           f"**Source:** [[Tired]]\n**Suggested name:** Naps\n**Template:** [[T/whole]]\n**Location:** [[Atlas/202 Notes/]]\n\n"
           f"**Decision (atomic note):**\n- [{mark}] Approve\n- [ ] Keep source files\n")
    run.write("fan.md", fan)
    return run


@pytest.mark.parametrize("approved", [True, False], ids=["approved", "declined"])
def test_kept_also_when_the_note_comes_from_the_companion_document(start, approved):
    from test_052_rebuild_inbox import parser
    run = forced(start({NAP: [note("Naps", **WEAK), ENTRY]}), approved)
    run.write("page.md", run.vault.text(DOC))
    parsed = json.loads(run.call(parser, "--file", "page.md", "--suggestions-doc", "tomo-tmp/suggestions-doc.json", "--fan-resolve-file", "fan.md"))
    if approved:
        assert [one["keep_source"] for one in parsed["confirmed_items"]] == [True] and parsed["skipped"] == []
    else:
        assert [(one["item_key"], one["kept_because"]) for one in parsed["skipped"]] == [(NAP, "keep-ticked")]
        assert len(parsed["pending_fan_resolutions"]) == 1


@pytest.mark.parametrize("fan", [None, "approve", "skip"])
def test_the_same_in_hashis_editor(start, fan):
    from test_052_rebuild_inbox import parser
    run = start({NAP: [note("Naps", **WEAK), ENTRY]})
    wire = json.loads(run.vault.text(WIRE))
    [one] = wire["suggestions"]
    [companion] = json.loads(json.dumps(wire["suggestions"]))
    one.update(force_atomic=True, keep_source=True)
    other = {**wire, "daily_updates": [], "suggestions": [{**companion, "suppressed": False, "decision": fan, "template": "T/whole.md"}]}
    run.write("one.json", json.dumps(wire)), run.write("fan.json", json.dumps(other)), run.write("page.md", run.vault.text(DOC))
    more = ["--fan-resolve-file", "page.md", "--fan-resolve-json", "fan.json"] if fan else []
    parsed = json.loads(run.call(parser, "--file", "page.md", "--suggestions-json", "one.json", *more))
    kept = [one["keep_source"] for one in parsed["confirmed_items"]] + [one["kept_because"] == "keep-ticked" for one in parsed["skipped"]]
    assert kept == [True]
