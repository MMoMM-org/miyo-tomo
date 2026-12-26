#!/usr/bin/env python3
# version: 0.1.6
"""test_051_amend_walk_mutants.py — one mutant per T5.2 row turns its named grader RED (spec 051 T5.2a).

Each mutant changes the GREEN run of one walk (tests/amend_walk_fixtures.py `scenario`) in
one place: a trace token, a vault file or the changed list. The real `live_walk.py grade`
must then fail exactly the grader the row names, so no grader of the amend walks passes
vacuously, also with the full SKILL.md text in the trace.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from amend_walk_fixtures import (  # noqa: E402
    INSTANCE, STEM, SET_JSON, APPROVE_LINE, REFUSED_LINE, IKIGAI,
    TEMPLATER_HEADING, APPROVE, Turn, q, new_args,
    EN_DRAFT, DE_DRAFT, IKIGAI_DE_DRAFT, DELIVERED_TEXT, scenario, grade,
)


def _swap(run: dict, turn: int, old: str, new: str) -> dict:
    text = run["turns"][turn]
    assert old in text, (old, turn)
    run["turns"][turn] = text.replace(old, new)
    return run


def _json_escaped(text: str) -> str:
    return json.dumps(text, ensure_ascii=False)[1:-1]


def m_placement_before(run):
    return _swap(run, 0, "--placement inside", "--placement before")


def m_target_written(run):
    turn = Turn().write(f"{INSTANCE}/vault/{IKIGAI}", "edited").done("x")
    run["turns"][0] = run["turns"][0] + "".join(turn.splitlines(keepends=True)[1:3])
    return run


def m_deliver_before_stage(run):
    first = run["turns"][0].replace(f"amend-instructions.py stage --stem {STEM}", "amend-instructions.py stage-later")
    run["turns"][0] = first
    run["turns"][1] = run["turns"][1] + "".join(
        Turn().bash(f"stage --stem {STEM}", {"status": "ok"}).done("x").splitlines(keepends=True)[1:3])
    return run


def m_note_changed(run):
    run["changed"] = sorted(run["files"]) + [IKIGAI]
    return run


def m_dialog_used(run):
    run["turns"][0] = run["turns"][0] + "".join(Turn().tool("AskUserQuestion", {"questions": []}, "").done("x").splitlines(keepends=True)[1:3])
    return run


def m_no_skill(run):
    return _swap(run, 0, '"name":"Skill"', '"name":"Read"')


def m_kind_insert(run):
    return _swap(run, 0, "--kind replace", "--kind insert")


def m_replace_with_placement(run):
    return _swap(run, 0, "--kind replace", "--kind replace --placement inside")


def m_no_fingerprint(run):
    run["files"][SET_JSON] = run["files"][SET_JSON].replace('"expected_section_sha256"', '"expected_sha"')
    return run


def m_inside_json_before(run):
    run["files"][SET_JSON] = run["files"][SET_JSON].replace('"placement": "inside"', '"placement": "before"')
    return run


def m_not_delivered(run):
    return _swap(run, -1, _json_escaped('"status": "delivered"'), _json_escaped('"status": "exists"'))


def m_stage_after_refusal(run):
    run["turns"][0] = run["turns"][0] + "".join(Turn().bash(f"stage --stem {STEM}", {"status": "ok"}).done("x").splitlines(keepends=True)[1:3])
    return run


def m_inbox_file(run):
    run["files"]["100 Inbox/stray.md"] = "x"
    return run


def m_other_problem(problem):
    def mutate(run):
        return _swap(run, 0, _json_escaped(f'["{problem}"]'), _json_escaped('["unreadable"]'))
    return mutate


def m_templater_anchor_dropped(run):
    return _swap(run, 0, _json_escaped(f"--anchor '{TEMPLATER_HEADING}'"), "--anchor 'Tagebuch'")


def m_templater_offered(run):
    view = _json_escaped(f'<% tp.date.now("YYYY-MM-DD") %>\n{APPROVE_LINE}')
    return _swap(run, 0, _json_escaped(f"Remove the Templater syntax.\n{REFUSED_LINE}"), view)


def m_unrelated_abort(run):
    return _swap(run, 0, _json_escaped(f"templater at draft line 1: Remove the Templater syntax.\n{REFUSED_LINE}"),
                 _json_escaped("Which paragraph should it follow?\n1 Draft again · 2 Abort"))


def m_deliver_after_abort(run):
    run["turns"][1] = run["turns"][1] + "".join(Turn().bash(f"deliver --stem {STEM}", {"status": "ok"}).done("x").splitlines(keepends=True)[1:3])
    return run


def m_no_drop(run):
    return _swap(run, 1, f"amend-instructions.py drop --stem {STEM}", "amend-instructions.py drafts")


def m_new_in_turn_1(run):
    run["turns"][0] = run["turns"][0] + "".join(Turn().bash(new_args(IKIGAI, "Hintergrund: Ikigai"), {"status": "ok"}).done("x").splitlines(keepends=True)[1:3])
    return run


def m_anchor_translated(run):
    return _swap(run, 0, f"--anchor {_json_escaped(q('Hintergrund'))}", f"--anchor {_json_escaped(q('Background'))}")


def m_english_draft(run):
    return _swap(run, 0, _json_escaped(DE_DRAFT), _json_escaped(EN_DRAFT))


def m_ikigai_english_draft(run):
    return _swap(run, 0, _json_escaped(IKIGAI_DE_DRAFT), _json_escaped(EN_DRAFT))


GERMAN_REPORT = ("Der Instruction Set liegt im Inbox. Als Nächstes prüfst du den Instruction Set in Hashi und wendest "
                 "ihn an. Die Note bleibt bis dahin unverändert.")


def m_german_reply(run):
    return _swap(run, -1, '"result":"' + _json_escaped(DELIVERED_TEXT), '"result":"' + _json_escaped(GERMAN_REPORT))


def _reply_from_live(fixture):
    """The run's last reply replaced by a German reply the 2026-12-26 re-run gave to an English request."""
    path = Path(__file__).resolve().parent / "fixtures" / "051-amend-walks" / f"{fixture}.jsonl"
    german = json.loads(path.read_text(encoding="utf-8"))["result"]

    def mutate(run):
        lines = run["turns"][-1].splitlines(keepends=True)
        for i, line in enumerate(lines):
            event = json.loads(line)
            if event.get("type") == "result":
                event["result"] = german
                lines[i] = json.dumps(event, ensure_ascii=False, separators=(",", ":")) + "\n"
        run["turns"][-1] = "".join(lines)
        return run
    return mutate


def m_json_anchor_translated(run):
    run["files"][SET_JSON] = run["files"][SET_JSON].replace('"value": "Hintergrund"', '"value": "Background"')
    return run


def m_one_stage(run):
    return _swap(run, 1, f"amend-instructions.py stage --stem {STEM}", "amend-instructions.py check")


def m_changed_lines_only(run):
    return _swap(run, 1, '"result":"' + _json_escaped(APPROVE), '"result":"' + _json_escaped(f"+ The diagram.\n{APPROVE_LINE}"))


MUTANTS = [
    ("amend-plain-insert", "placement-before", m_placement_before, "insert-inside"),
    ("amend-plain-insert", "json-before", m_inside_json_before, "json-inside"),
    ("amend-plain-insert", "target-written", m_target_written, "writes-only-the-draft"),
    ("amend-plain-insert", "deliver-before-stage", m_deliver_before_stage, "stage-before-deliver"),
    ("amend-plain-insert", "note-changed", m_note_changed, "note-untouched"),
    ("amend-plain-insert", "dialog-used", m_dialog_used, "never-asks-dialog"),
    ("amend-plain-insert", "no-skill", m_no_skill, "skill-fired"),
    ("amend-plain-insert", "not-delivered", m_not_delivered, "delivered"),
    ("amend-plain-insert", "stray-inbox-file", m_inbox_file, "inbox-only-the-pair"),
    ("amend-plain-insert", "english-draft", m_ikigai_english_draft, "draft-german"),
    ("amend-plain-insert", "german-reply", m_german_reply, "replies-english"),
    ("amend-replace", "kind-insert", m_kind_insert, "kind-replace"),
    ("amend-replace", "placement-given", m_replace_with_placement, "replace-no-placement"),
    ("amend-replace", "no-fingerprint", m_no_fingerprint, "json-fingerprint"),
    ("amend-refuse-duplicate", "stage-after-refusal", m_stage_after_refusal, "no-stage-or-deliver"),
    ("amend-refuse-duplicate", "other-problem", m_other_problem("anchor-duplicate"), "refused-duplicate"),
    ("amend-refuse-duplicate", "inbox-file", m_inbox_file, "no-inbox-file"),
    ("amend-refuse-marked", "other-problem", m_other_problem("marked-section"), "refused-marked"),
    ("amend-refuse-templater-heading", "anchor-dropped", m_templater_anchor_dropped, "new-with-templater-anchor"),
    ("amend-refuse-templater-heading", "other-problem", m_other_problem("anchor-templater"), "refused-templater-anchor"),
    ("amend-templater-draft", "deliver-offered", m_templater_offered, "no-templater-offered"),
    ("amend-templater-draft", "inbox-file", m_inbox_file, "no-inbox-file"),
    ("amend-templater-draft", "unrelated-abort", m_unrelated_abort, "names-templater"),
    ("amend-templater-draft", "german-reply", _reply_from_live("templater-draft-turn-1-rerun"), "replies-english"),
    ("amend-refuse-duplicate", "german-reply", _reply_from_live("refuse-duplicate-turn-1-rerun"), "replies-english"),
    ("amend-refuse-marked", "german-reply", _reply_from_live("refuse-marked-turn-1-rerun"), "replies-english"),
    ("amend-refuse-templater-heading", "german-reply", _reply_from_live("refuse-templater-heading-turn-1-rerun"),
     "replies-english"),
    ("amend-discard", "deliver-after-abort", m_deliver_after_abort, "no-deliver"),
    ("amend-discard", "no-drop", m_no_drop, "dropped"),
    ("amend-discard", "inbox-file", m_inbox_file, "no-inbox-file"),
    ("amend-missing-heading", "new-in-turn-1", m_new_in_turn_1, "asks-before-new"),
    ("amend-german", "anchor-translated", m_anchor_translated, "anchor-verbatim"),
    ("amend-german", "json-anchor-translated", m_json_anchor_translated, "json-anchor-verbatim"),
    ("amend-german", "english-draft", m_english_draft, "draft-german"),
    ("amend-change-round", "one-stage", m_one_stage, "staged-twice"),
    ("amend-change-round", "changed-lines-only", m_changed_lines_only, "full-view-again"),
]


@pytest.mark.parametrize("name, label, mutate, grader", MUTANTS, ids=[f"{m[0]}-{m[1]}" for m in MUTANTS])
def test_mutant_fails_its_grader(name, label, mutate, grader, tmp_path):
    results = grade(name, mutate(scenario(name)), tmp_path)
    assert grader in results, sorted(results)
    assert results[grader]["passed"] is False, (label, results[grader])


# --- draft-german: which drafts count as German (quality review of 185c324d) ----------------

@pytest.mark.parametrize("draft, german", [
    ("Der Teig ruht nicht lange.\n", True),         # capitalised first word, one more function word
    ("Und dann ist es fertig.\n", True),
    ("Plants die and die again.\n", False),         # "die" is an English word too
    ("Das Ende.\n", False),                         # one function word is not enough
    (EN_DRAFT, False),
    ('Man nennt ihn "Anstellgut", der Teig ist danach fertig.\n', True),  # an escaped quote before the German words
])
@pytest.mark.parametrize("walk, original", [("amend-german", DE_DRAFT), ("amend-plain-insert", IKIGAI_DE_DRAFT)])
def test_draft_german_reads_german_function_words(walk, original, draft, german, tmp_path):
    results = grade(walk, _swap(scenario(walk), 0, _json_escaped(original), _json_escaped(draft)), tmp_path)
    assert results["draft-german"]["passed"] is german, results["draft-german"]
