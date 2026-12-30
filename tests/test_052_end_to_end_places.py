#!/usr/bin/env python3
# version: 0.1.0
"""test_052_end_to_end_places.py — a whole `/inbox` whose user edits the places it writes to (052 T5.1).

PRD F5. The run is that of `test_052_end_to_end.py`; `inbox_run_checks` says when the user edits and what must hold after every run.
Every edit costs what is written at that place and what needs it, and nothing else.

All data is invented; every file goes to tmp_path.
"""
from __future__ import annotations

import pytest

from inbox_run_checks import FAILED, MOMENTS, NEEDS, WHOLE, drive, settled, swap
from inbox_run_kit import ASSETS, DAILY, DAYLOG, DOC, LOG, MOC, NOTES, PICTURE, REST, SLEEP, InboxRun, note
from producer_sweep_kit import Bench


@pytest.fixture
def start(tmp_path, monkeypatch, capsys):
    return lambda **kw: InboxRun(Bench(tmp_path, monkeypatch, capsys), **kw)


FOOTER, HEADING = "> [!compass] Way", "## Captures"
ENTRIES = {"enter Stairs", "enter Naps", "enter Resting"}
DAY = {"set Sleep", "set Calm", "set Walk", "log the entry", "log Bad night"}
NAP_LINE = "- ⚠️ **Not filed:** [[Naps]] — there is already a note at its place. Its entry in [[Nights]] is left out too"
PICTURE_LINE = "- ⚠️ **Not filed:** [[Bad night]] — a file it embeds could not be filed. Its entry in [[Nights]] is left out too"
PICTURE_KEPT = "- ⚠️ **Attachment not filed:** `100 Inbox/bed.png` — target occupied: "
NO_DAY = "there is no daily note for this day"
# Not the reason: no other approved item is involved. Known fault 2, to be fixed after a run of the evals; then this line goes.
CLAIMED = "the destination note was claimed by another approved item"
NOT_FILED = "an attachment it carries could not be filed"
OF_THREE = ("Stairs", "Naps", "Resting")
NAP_LEFT = {"file Naps", "enter Naps", "delete Nap", "delete Nap.m4a"}

# What stands in the way `during` the analysis is seen by the document, which then offers another name. So the three places that are
# taken have no `during` here but in `test_during_the_analysis_a_name_that_is_taken_is_offered_differently`.
# name: the edit; per moment what the set lacks, beginnings of the lines the user gets, and what Hashi does not apply.
PLACES = {
    "text in the MOC": ({MOC: swap("# Nights\n", "# Nights\n\nmine\n")}, {m: (set(), [], {}) for m in MOMENTS}),
    "text in every daily section": ({DAILY: swap("- start\n", "- start\n- mine\n")}, {m: (set(), [], {}) for m in MOMENTS}),
    "text where the group goes": ({LOG: swap("- earlier\n", "- earlier\n- mine\n")}, {m: (set(), [], {}) for m in MOMENTS}),
    "the new heading, with an entry": ({MOC: swap(FOOTER, f"### short sleep\n\n- mine\n\n{FOOTER}")}, {m: (set(), [], {}) for m in MOMENTS}),
    "the place of the new heading": ({MOC: swap(FOOTER, "> [!compass] Mine")}, {
        "during": (set(), [], {}), "between": (set(), [], {}), "after": (set(), [], dict.fromkeys(ENTRIES, FAILED))}),
    "the MOC is gone": ({MOC: None}, {
        **{m: (ENTRIES | {"enter Bad night"}, [f"- ⚠️ **Not changed:** the entry for [[{title}]] in [[Nights]] — there is no note of that name"
                                               for title in ("Stairs", "Naps", "Resting", "Bad night")], {}) for m in ("during", "between")},
        "after": (set(), [], dict.fromkeys(ENTRIES | {"enter Bad night"}, FAILED))}),
    "a note at the place of a new one": ({f"{NOTES}Naps.md": "# mine\n"}, {
        "between": (NAP_LEFT, [f"- ⚠️ **Not deleted:** [[Nap]] — {CLAIMED}", f"- ⚠️ **Not deleted:** [[Nap.m4a]] — {CLAIMED}", NAP_LINE], {}),
        "after": (set(), [], {"file Naps": FAILED, "enter Naps": NEEDS, "delete Nap": NEEDS, "delete Nap.m4a": NEEDS})}),
    "notes at the places of all three": ({f"{NOTES}{name}.md": f"# mine {name}\n" for name in ("Stairs", "Naps", "Resting")}, {
        "between": ({f"file {title}" for title in OF_THREE} | ENTRIES | {"delete Dream", "delete Nap", "delete Nap.m4a", "delete Rest"}, [
            *(f"- ⚠️ **Not deleted:** [[{name}]] — {CLAIMED}" for name in ("Dream", "Nap", "Nap.m4a", "Rest")),
            *(f"- ⚠️ **Not filed:** [[{title}]] — there is already a note at its place. Its entry in [[Nights]] is left out too"
              for title in OF_THREE)], {}),
        "after": (set(), [], {**{f"file {name}": FAILED for name in ("Stairs", "Naps", "Resting")}, **dict.fromkeys(ENTRIES, NEEDS),
                              "delete Dream": NEEDS, "delete Nap": NEEDS, "delete Nap.m4a": NEEDS, "delete Rest": NEEDS})}),
    "a file at the place of the picture": ({f"{ASSETS}bed.png": "mine"}, {
        "between": ({"file bed.png", "file Bad night", "enter Bad night", "delete Sleep"}, [f"- ⚠️ **Not deleted:** [[Sleep]] — {NOT_FILED}", PICTURE_LINE], {}),
        "after": (set(), [], {"file bed.png": FAILED, "delete Sleep": NEEDS})}),
    "the picture is gone": ({PICTURE: None}, {m: (set(), [], {"file bed.png": FAILED, "delete Sleep": NEEDS}) for m in MOMENTS}),
    "the heading of the group": ({LOG: swap(HEADING, "## Mine")}, {
        "during": ({"insert into Log", "delete Capture"}, [], {}),
        **{m: (set(), [], {"insert into Log": FAILED, "delete Capture": NEEDS}) for m in ("between", "after")}}),
    "the daily note is gone": ({DAILY: None}, {
        **dict.fromkeys(("during", "between"), (DAY | {"delete Day", "delete Sleep"}, [
            *(f"- ⚠️ **Not deleted:** [[{stem}]] — its daily note does not exist" for stem in ("Day", "Sleep")),
            *(f"- ⚠️ **Not changed:** {what} [[2026-12-27]] — {NO_DAY}" for what in (
                "`Sleep` in", "`Calm` in", "`Walk` in", "the log entry in", "the link to [[Bad night]] in the log of"))], {})),
        "after": (set(), [], {**dict.fromkeys(DAY, FAILED), "delete Day": NEEDS, "delete Sleep": NEEDS})}),
    "a source is gone": ({REST: None}, {
        **dict.fromkeys(("during", "between"), (
            {"file Resting", "enter Resting", "delete Rest"}, ["- ⚠️ **Not filed:** [[Rest]] — there is no note at its place"], {})),
        "after": (set(), [], {"delete Rest": "skipped-already"})}),
}


@pytest.mark.parametrize("name, moment", [(name, moment) for name, (_edits, at) in PLACES.items() for moment in at])
def test_an_edit_at_a_place_costs_only_what_is_written_there(start, name, moment):
    """F5-AC1 to F5-AC5."""
    edits, at = PLACES[name]
    lacks, lines, left = at[moment]
    run = drive(start(), edits, moment)
    assert WHOLE - set(run.named) == lacks and set(run.named) <= WHOLE
    assert len(run.relay) == len(lines) and all(told.startswith(line) for told, line in zip(run.relay, lines)), run.relay
    told = run.attachment_relay
    assert [line[:len(PICTURE_KEPT)] for line in told] == ([PICTURE_KEPT] if "file bed.png" in lacks else [])
    assert settled(run) == left
    assert run.files.get(MOC, "").lower().count("# short sleep") == (
        0 if MOC not in run.files or left.keys() >= ENTRIES or lacks >= ENTRIES else 1)


def test_during_the_analysis_a_name_that_is_taken_is_offered_differently(start):
    titles = ("Bad night", *OF_THREE)
    run = drive(start(), {**{f"{NOTES}{title}.md": f"# mine {title}\n" for title in titles}, f"{ASSETS}bed.png": "mine"}, "during")
    assert WHOLE - set(run.named) == {f"{verb} {title}" for verb in ("file", "enter") for title in titles}
    assert set(run.named) - WHOLE == {f"{verb} {title} (2)" for verb in ("file", "enter") for title in titles}
    assert run.relay == run.attachment_relay == [] and settled(run) == {}
    assert all(run.files[f"{NOTES}{title}.md"] == f"# mine {title}\n" for title in titles) and run.files[f"{ASSETS}bed.png"] == "mine"


@pytest.mark.parametrize("moment", ["between", "after"])
def test_known_gap_the_log_links_to_a_note_that_was_not_filed(start, moment):
    """SDD "Known Technical Issues", accepted: only entries of a MOC wait for their note. The link in the log then leads to the note
    of the user that has the place. Nothing of theirs changes and the source stays; when the gap is closed, this test changes."""
    run = drive(start(), {f"{NOTES}Bad night.md": "# mine\n"}, moment)
    if moment == "between":
        assert WHOLE - set(run.named) == {"file Bad night", "enter Bad night", "delete Sleep"}
        assert run.relay == [f"- ⚠️ **Not deleted:** [[Sleep]] — {CLAIMED}", PICTURE_LINE.replace(
            "a file it embeds could not be filed", "there is already a note at its place")]
    assert not run.named["log Bad night"].get("depends_on")
    assert settled(run) == ({} if moment == "between" else {"file Bad night": FAILED, "enter Bad night": NEEDS, "delete Sleep": NEEDS})
    assert "- [[Bad night]]\n" in run.files[DAILY] and run.files[f"{NOTES}Bad night.md"] == "# mine\n" and SLEEP in run.files


@pytest.mark.parametrize("without", [(), (DAYLOG,)], ids=["behind a note for the day only", "without one"])
def test_a_note_without_a_place_does_not_get_that_of_its_neighbour(start, without):
    """T5.5, fault 1: the document shows no placement for it, so it may not end under the new heading of the others."""
    run = start(without=without)
    run.analysed = {**run.analysed, SLEEP: [note("Bad night", anchor=None)]}
    run.triage()
    run.setup()
    run.suggest()
    assert "**Placement:**" not in run.vault.text(DOC).split("— Bad night\n")[1]
    run.tick(("", "Approved"))
    run.synthesize()
    assert {name for name, action in run.named.items() if action.get("new_section")} == ENTRIES
    run.apply()
    section = run.files[MOC].split("## Short sleep\n")[1].split("> [!compass]")[0]
    assert "[[Resting]]" in section and "[[Bad night]]" not in section and "- [[Bad night]]" in run.files[MOC]
