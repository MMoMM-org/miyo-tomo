#!/usr/bin/env python3
# version: 0.1.2
"""test_050_t3_2_review_conflict_prose.py — the periodic-review skill says every conflict stop by its `conflict` name
(spec 050 T3.2; PRD F4-AC2, F4-AC3, F4-AC4, F4-AC5; SDD User Interface & UX).

The sentence the user reads and the choices after it are model behaviour; this file proves that each one has its
imperative in tomo/dot_claude/skills/periodic-review/{SKILL.md, reference/pass2.md}:
- the four conflict sentences stand once, in pass2.md "Conflict sentences", one per name of
  lib/review_kado_conflict.NAMES, never with Kado's message;
- deliver (step 8) has one line per name: Retry for open-unsaved and changed-since-read, `1 Drop · 2 Abort` for
  name-taken and guard-missing; it no longer reads the retired `reason` key;
- drop (step 9) reruns once for changed-since-read, never for open-unsaved (the user needs time to save),
  name-taken and guard-missing;
- discard (step 1) and write / replace (step 5) say the sentence; discard offers `/review` again only for the
  retryable names.

Each pin (``PINS``) is a full line, matched EXACTLY once in the whole skill and found in its step. Deleting the
line turns its row RED (the delete-sentence sweep of the T3.2 report).

RED before T3.2: step 8 branched on `reason` and knew only open-unsaved, changed-since-read and unknown; no step
named name-taken or guard-missing, and every step offered a retry.
"""
from __future__ import annotations


import pytest

from review_cli_contract import load_script
from review_skill_helpers import _section, _skill_flat, _skill_text

CONFLICTS = "Conflict sentences"
STEP1 = "1. Start"
STEP5 = "5. Propose and write the document"
STEP8 = "8. Deliver"
STEP9 = "9. Drop a failed delivery"
SEE = "the sentence of `conflict` (Conflict sentences)"

SENTENCES = {
    "open-unsaved": ("- `open-unsaved` → the document is open in Obsidian with unsaved changes; the user saves it "
                     "(Cmd+S) or closes it, or waits about two seconds for Obsidian's auto-save."),
    "changed-since-read": ("- `changed-since-read`, or a name not listed here → the document changed since Tomo read "
                           "it; trying again reads it again first."),
    "name-taken": "- `name-taken` → a note with this name already exists; trying again unchanged fails again.",
    "guard-missing": ("- `guard-missing` → Tomo wrote without the required check, and nothing was overwritten; this "
                      "is a Tomo problem, please report it."),
}

PINS = [
    (CONFLICTS, "conflicts-lead",
     "A `stopped` output with `conflict` is said by the sentence of its name, never by Kado's message; each step "
     "names the choices that follow it:"),
] + [(CONFLICTS, f"sentence-{name}", line) for name, line in SENTENCES.items()] + [
    (STEP8, "deliver-stopped",
     "- `stopped` → the payloads in `paths` already written count as done. Then by `conflict`:"),
    (STEP8, "deliver-open-unsaved",
     f"- `conflict` `open-unsaved` → say {SEE}; ask `1 Retry · 2 Drop · 3 Abort`."),
    (STEP8, "deliver-changed-since-read",
     f"- `conflict` `changed-since-read` or a name not listed there → say {SEE}; ask `1 Retry · 2 Drop · 3 Abort`."),
    (STEP8, "deliver-name-taken", f"- `conflict` `name-taken` → say {SEE}; ask `1 Drop · 2 Abort`."),
    (STEP8, "deliver-guard-missing", f"- `conflict` `guard-missing` → say {SEE}; ask `1 Drop · 2 Abort`."),
    (STEP8, "deliver-no-conflict",
     "- no `conflict` → say Kado refused or failed at `failed_step`; nothing more was written. Ask "
     "`1 Retry · 2 Drop · 3 Abort`."),
    (STEP8, "deliver-answers",
     "- Retry → rerun `deliver --stem <stem>` and branch on it by this list. Drop → step 9 with `<stem>`. Abort → "
     "stop; the next `/review` offers Resume or Drop."),
    (STEP9, "drop-stopped", "- `stopped` → one line per problem, then one line by `conflict`:"),
    (STEP9, "drop-set-changed", "- `set-changed` → say the set changed between read and write."),
    (STEP9, "drop-kado-write-failed",
     "- `kado-write-failed` → say the withdrawal may be partly written (the set may already hold nothing for Hashi "
     "while the readable file still lists the actions) and nothing else changed."),
    (STEP9, "drop-rerun",
     f"- `conflict` `changed-since-read` or a name not listed there, or no `conflict` → say {SEE} "
     "when set, then run `drop` once more. A second `stopped` → show it, say the next `/review` lists this review "
     "again and offers Drop, and stop."),
    (STEP9, "drop-open-unsaved",
     f"- `conflict` `open-unsaved` → say {SEE}; never run `drop` again; say the next `/review` lists this review "
     "again and offers Drop, and stop."),
    (STEP9, "drop-no-rerun",
     f"- `conflict` `name-taken` or `guard-missing` → say {SEE}; never run `drop` again; say the next `/review` "
     "lists this review again and offers Drop, and stop."),
    (STEP1, "discard-no-retry",
     "- `doc-changed` with `conflict` `name-taken` or `guard-missing` → the sentence of `conflict` (Conflict "
     "sentences of `reference/pass2.md`; Read it)."),
    (STEP1, "discard-retry",
     "- `doc-changed` otherwise → the sentence of `conflict` (Conflict sentences of `reference/pass2.md`; Read it), "
     "then that the user runs `/review` again."),
    (STEP5, "write-stopped",
     "- `stopped` → the stopped rule; `problems` `kado-write-failed` → say nothing was written and, with "
     "`conflict`, the sentence of `conflict` (Conflict sentences of `reference/pass2.md`; Read it); stop."),
]


def _count(phrase: str) -> int:
    return _skill_flat().count(phrase)


@pytest.mark.parametrize("step,label,phrase", PINS, ids=[lab for _s, lab, _p in PINS])
def test_pin(step, label, phrase):
    found = _count(phrase)
    assert found == 1, f"{label} must match exactly once, matched {found}"
    assert phrase in _section(step), f"{label} is not in {step}"


def test_pin_labels_are_unique():
    labels = [lab for _s, lab, _p in PINS]
    assert len(labels) == len(set(labels))


def test_one_sentence_per_conflict_name_of_the_script():
    load_script("review-instructions.py")
    from lib import review_kado_conflict as rkc  # the scripts put tomo/scripts on sys.path

    assert set(SENTENCES) == set(rkc.NAMES)


def test_retry_is_never_offered_for_name_taken_or_guard_missing():
    text = _section(STEP8)
    for name in ("name-taken", "guard-missing"):
        line = text.split(f"- `conflict` `{name}` → ", 1)[1].split(" - ", 1)[0]
        assert "Drop" in line and "Retry" not in line, name
    assert "Retry" not in SENTENCES["name-taken"] + SENTENCES["guard-missing"]


def test_the_open_unsaved_sentence_names_no_next_action():
    """Drop never retries open-unsaved, so the shared sentence must not tell the user to try again (W1)."""
    sentence = _section(CONFLICTS).split("- `open-unsaved` → ", 1)[1].split(" - ", 1)[0]
    assert "again" not in sentence and "Retry" not in sentence, sentence
    deliver = _section(STEP8)
    after = deliver.split("- `conflict` `open-unsaved` → ", 1)[1].split(" - ", 1)[0]
    assert "`1 Retry · 2 Drop · 3 Abort`" in after      # F4-AC2: the wait comes before Retry


def test_deliver_no_longer_reads_the_retired_reason_key():
    assert "`reason`" not in _section(STEP8)


def test_the_conflict_sentences_live_in_pass2_beside_the_steps_that_read_them():
    pass2 = _skill_text().split("# Periodic Review — Pass 2", 1)[1]
    assert f"\n## {CONFLICTS}\n" in pass2
    assert "\n## 6. Continue an open review\n" in pass2.split(f"\n## {CONFLICTS}\n", 1)[1]
