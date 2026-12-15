#!/usr/bin/env python3
# version: 0.1.12
"""test_047_skill_contract.py — the periodic-review skill's step 4 and step 5 on the stage (spec 047 T6.3; ADR-8,
ADR-10; PRD F3-AC6, F3-AC8, F6-AC1, F6-AC2, F6-AC3, F6-AC4, F6-AC5, F6-AC6, F6-AC8).

What the main session does with the stage is model behaviour; this file proves that each step has its imperative
in tomo/dot_claude/skills/periodic-review/SKILL.md and that the names it uses are the scripts' and agents' own:
- ``allowed-tools`` adds ``Agent``; the write rule and the step 8 STRICT name the agents' files as the only
  exceptions, and the skill writes only ``confirmed-<kind>.json``
- the privacy rule forbids quoting any stage file; no line names ``read_path``, ``read.json`` or ``read*.json``
- step 4: the ``review-read.py`` call passes the Bash tool ``timeout: 600000`` (spec 047 v1.14: the quarter read of
  walk R3c took 121 s, over the 120 s default, and moved to the background); ``--fresh`` on every Start-over route and
  on ``read-stale``; an ``ok`` read shows ``report_text``
  verbatim (walk F-R5-1: the script renders the continue line, the report and the previous-note lines; the skill
  renders no report field itself); no setup question for a previous kind
- step 5: ``plan`` once → one message per round → ``check`` → the retries in one message → ``check`` → the proposer
  with ``proposer.inputs`` → ``write`` → one rewrite with ``errors`` (on the Replace path of step 1, where the
  session ran no ``plan``, after a ``plan`` for the proposer's inputs; spec 047 v1.14, F-R3b-3); ``condense-incomplete`` reruns from ``plan``
  once; ``stopped nothing-condensed`` names every week; the run report repeats the previous-note lines and names
  the not-condensed weeks and a failed carry
- the agent prompt templates carry exactly the fields of each agent's ``## Input`` line, and no note text; the
  optional ``errors`` field is the last line a retry (digester, carryover) or the rewrite (proposer) adds
- the four STRICT blocks of step 5, each one line with a one-line ``Why:``
- the Pass 1 abort runs only ``review-doc.py replace --stem <stem> --abort``
- every ``review-digest.py`` call parses with the script's own argparse parser
- step 1 (spec 047 walk F-R5-2): both ``open`` questions offer Discard before Abort; Discard runs
  ``review-doc.py discard`` with the entry's stem and path, says the ``discarded`` line and goes on, and says a
  ``stopped`` reason by code (``doc-changed`` with Cmd+S) and ends the run; the call parses with the script's parser
- step 1 (spec 047 v1.14): an ``open`` entry with ``read_staged`` asks Resume the new read first; Resume is step 4
  without ``--fresh``, then step 5; the plain ``open`` bullet names both keys it lacks, so it never matches a
  ``read_staged`` entry

Each prose pin (``PINS``) is a phrase on the one line that owns it, matched EXACTLY once in the whole skill and
found in its step; deleting that line fails the row (proven by a sweep outside the repo, see the T6.3 report).

RED before T6.3: step 5 read ``read_path`` and wrote ``proposals.json`` itself, ``allowed-tools`` had no
``Agent``, no step named ``review-digest.py`` or ``--fresh``.
"""
from __future__ import annotations

import re

import pytest

import test_review_digest as trdg
from review_cli_contract import REPO, parse_call
from review_skill_helpers import SKILL_FILES, SKILL_WHY, _section, _text, _skill_flat, _skill_text

AGENTS_DIR = REPO / "tomo" / "dot_claude" / "agents"
STEP1 = "1. Start"
STEP4 = "4. Read the period"
STEP5 = "5. Propose and write the document"
STEP8 = "8. Deliver"
RUN_FIELDS = {"stem", "read_id", "language"}          # the run's values beside a job's own keys


def _flat(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def _count(phrase: str) -> int:
    return len(re.findall(re.escape(phrase), _skill_flat()))


# ── frontmatter and version ─────────────────────────────────────────────────


def test_allowed_tools_add_agent():
    head = _skill_text().split("\n---\n", 1)[0]
    (tools,) = re.findall(r"^allowed-tools: (.*)$", head, re.MULTILINE)
    assert [t.strip() for t in tools.split(",")] == ["Read", "Write", "Bash", "Agent"]


def test_each_skill_file_carries_its_version():
    versions = {p.name: re.findall(r"^# version: .*$", _text(p), re.MULTILINE) for p in SKILL_FILES}
    assert versions == {"SKILL.md": ["# version: 0.4.0"], "setup.md": ["# version: 0.1.0"],
                        "pass2.md": ["# version: 0.1.0"]}


# ── the old read files are gone ─────────────────────────────────────────────


def test_no_line_names_the_old_read_files():
    hits = [(n, line) for n, line in enumerate(_skill_text().splitlines(), 1)
            if re.search(r"read_path|read_parts|read\.json|read\*\.json|read-index", line)]
    assert not hits, hits


# ── prose pins: one rule each, its own line, exactly once ───────────────────

WRITE_RULE = ("Write only `tomo-tmp/review/confirmed-<kind>.json` yourself; the review agents of step 5 write their "
              "own files (the digests, `carryover.json`, `proposals.json`), and every other change goes through the "
              "scripts below.")
STRICT_8 = ("# STRICT — never write the review document, the instruction set, the new note or a file under "
            "`tomo-tmp/` other than `tomo-tmp/review/confirmed-<kind>.json` yourself, not through Kado and not with "
            "Write; only the review scripts write them, and the review agents their own files (the digests, "
            "`carryover.json`, `proposals.json`). Why: a hand-written document mark and a hand-edited `meta.json` "
            "make the next deliver or drop act on a delivery that never happened.")
STRICT_BATCH = ("# STRICT — send every `Agent()` call of a round in ONE message. Why: one call per message runs the "
                "agents one after another, a quarter's digesters sixteen times as long.")
STRICT_TYPE = ("# STRICT — every `Agent()` call names `subagent_type` with the job's `agent`. Why: a call without it "
               "starts a general-purpose agent with every tool and none of the review agent's rules.")
FG_ARG = "run_in_background: false,"
STRICT_STAGE = ("# STRICT — never read a stage file or search the day files with `grep` or Bash in this session, and "
                "never start an agent `plan` did not list; a unit without a passed digest is named as not condensed. "
                "Why: a grep fallback and self-started helpers reviewed a sample of the period while claiming the "
                "whole.")
STEP5_STRICTS = (STRICT_BATCH, STRICT_TYPE, STRICT_STAGE)
STRICT_READ = ("# STRICT — before any command of step 5 runs, show the lines of `report_text` to the user as text in "
               "your reply. Why: the read result was summarised only in thinking, and the run went on to `plan` with "
               "nothing shown.")
REPORT_TEXT = ("- `ok` otherwise → show `report_text` to the user verbatim, one line per entry; ask no setup question "
               "for a `not-set-up` line. Then step 5.")

PINS = [
    ("Periodic Review", "write-rule", WRITE_RULE),
    ("Rules", "privacy-stage-files",
     "- Never quote a stage file (a file under `tomo-tmp/review/<stem>/`), a daily note, a journal answer or a "
     "tracker value in your reply;"),
    ("Rules", "abort-except-pass1",
     "- On Abort at any question, run no further script and write nothing, except the Pass 1 Abort below;"),
    ("Rules", "pass1-abort",
     "- When the user writes that they want to abort or stop after step 4 read the period and before step 5 wrote the "
     "document, that is the Pass 1 Abort: run `python3 scripts/review-doc.py replace --stem <stem> --abort` and nothing "
     "else, and say in one line that the read is discarded and no document was written."),
    (STEP4, "fresh",
     "Add `--fresh` to the call when this step follows a Start over answer or a `read-stale` refusal of step 5."),
    (STEP4, "report-text", REPORT_TEXT),
    (STEP4, "read-timeout", "Pass the Bash tool `timeout: 600000` on this call."),
    (STEP5, "language", "`<language>` is the value of `review.language` in `config/vault-config.yaml`; Read it."),
    (STEP5, "plan-once", "Run `plan` once after each run of step 4; the only other `plan` calls are the "
     "`condense-incomplete` line and the Replace path of the `proposals-invalid` line below."),
    (STEP5, "read-stale",
     "- `refused` with `read-stale` → run step 4 with `--fresh`, once per run, counted over `plan`, `check` and `write` "
     "together, and continue there; a second `read-stale` → show it and stop."),
    (STEP5, "stage-missing",
     "- `refused` with `stage-missing` or `stage-invalid` → run step 4 again, once, and continue there; a second "
     "refusal → show `problems` verbatim and stop."),
    (STEP5, "rounds",
     "- `ok` → `<read_id>` is its `read_id`. Send each entry of `rounds`, in order, as one message that holds one "
     "`Agent()` call per job, built by the template of the job's `agent` below. After the last round run `check`."),
    (STEP5, "empty-rounds", "`rounds` empty → run no agent and go to the proposer with this output's `proposer`."),
    (STEP5, "template-values",
     "Each `<key>` is the job's value of that key, written as JSON; `<stem>`, `<read_id>` and `<language>` are this "
     "run's."),
    (STEP5, "no-note-text", "Put nothing else in a prompt: no note text, no part of the report."),
    (STEP5, "nothing-condensed",
     "- `stopped` with `nothing-condensed` → say that no week of the period could be condensed and name every entry "
     "of `not_condensed` with its `unit` and `days`; stop as for a period with no content: no document is written."),
    (STEP5, "retry",
     "- `ok` with a non-empty `retry` from the first `check` → send the job of each entry again, the job of `plan`'s "
     "`rounds` with the same `agent`, and the same `unit` when the entry has one, by its template with the line "
     "`errors: <errors>` added last, `<errors>` the entry's `errors` verbatim as JSON, all in one message; then run "
     "`check` once more and branch on it by this list."),
    (STEP5, "second-retry",
     "- `ok` with a non-empty `retry` from the second `check` → send no agent; those units are not condensed. Go on "
     "with the next bullet."),
    (STEP5, "check-twice", "Run `check` at most twice after each `plan`."),
    (STEP5, "proposer",
     "- `ok` with an empty `retry`, or after the second `check` → dispatch `review-proposer` once with the `proposer` "
     "of this output."),
    (STEP5, "proposer-reply", "A reply other than `<out> written` → show it and stop; the read stays for the next "
     "`/review`."),
    (STEP5, "rewrite",
     "- `refused` with `proposals-invalid` → show `errors` verbatim, dispatch `review-proposer` once more by its "
     "template with the line `errors: <errors>` added last, `<errors>` the `errors` of `write` verbatim as JSON, and "
     "rerun `write`; a second `proposals-invalid` → show it and stop; no document is written."),
    (STEP5, "replace-plan",
     "On the Replace path of step 1, where no `plan` ran in this session, run `python3 scripts/review-digest.py plan "
     "--stem <stem>` before that dispatch, branch a `refused` by the `refused` lines of `plan` above, and build the "
     "proposer from the `proposer` of its output."),
    (STEP5, "replace-previous", "(on the Replace path of step 1, as `write` gives them)"),
    (STEP1, "replace-reads-config",
     "Replace with the new read → Read `<language>` and `<section heading>` as step 5 defines them, then run"),
    (STEP5, "condense-incomplete",
     "- `refused` with `condense-incomplete` → run this step again from `plan`, once: a new `plan` with its own "
     "rounds and at most two `check` calls; a second `condense-incomplete` → show it and stop."),
    (STEP5, "write-read-stale", "- `refused` with `read-stale` → the `read-stale` line of `plan` above."),
    (STEP5, "report-previous",
     "Then one line per entry of `previous`: its `kind`, `name` and `state` as step 4 said them (on the Replace path "
     "of step 1, as `write` gives them), and that its items could not be carried when `carry_failed` is set on it."),
    (STEP5, "report-not-condensed",
     "One line per entry of `not_condensed`: the week `unit` and its `days` could not be condensed and are missing "
     "from the review."),
    (STEP5, "report-carry-failed",
     "When `carry_failed` is true, one line that the previous reviews could not be taken into account."),
    (STEP5, "report-carried-moved",
     "One line per entry of `carried_moved`: `count` carried items of the section `<section heading>` of its `key` "
     "moved to the group `to`."),
    (STEP1, "discard-ask-open",
     "- `open` without `new_read` and without `read_staged` → ask `1 Continue · 2 Start over · 3 Discard · "
     "4 Abort`."),
    (STEP1, "discard-route-open", "Discard → the Discard line below."),
    (STEP1, "discard-ask-new-read",
     "ask `1 Replace with the new read · 2 Continue · 3 Start over · 4 Discard · 5 Abort`."),
    (STEP1, "discard-rest-new-read",
     "Continue, Start over, Discard and Abort → as for `open` without `new_read` and without `read_staged`."),
    (STEP1, "read-staged-ask",
     "- `open` with `read_staged` → say in one line that a newer read of the period was interrupted before its "
     "document was written; ask `1 Resume the new read · 2 Continue · 3 Start over · 4 Discard · 5 Abort`."),
    (STEP1, "read-staged-resume",
     "Resume the new read → step 4 with the entry's `period` and `kind`, without `--fresh`, then step 5 (its "
     "`write` refuses with `review-exists` and step 5 asks before replacing)."),
    (STEP1, "read-staged-rest",
     "Continue, Start over, Discard and Abort → as at an `open` entry without `new_read` and without `read_staged`."),
    (STEP1, "discard-run",
     "- Discard at an `open` entry → run `python3 scripts/review-doc.py discard --stem <stem> --doc-path "
     "\"<doc_path>\"` with the entry's `stem` and `doc_path`, and branch on its `status`."),
    (STEP1, "discard-done",
     "`discarded` → say in one line that the document was marked discarded, stays in the inbox for the user to "
     "delete, and is no longer listed; then go on with the next entry."),
    (STEP1, "discard-stopped",
     "`stopped` → say in one line by `reason`, then end the run: no further entry, not the new request; nothing was "
     "marked and the read stays:"),
    (STEP1, "discard-doc-changed",
     "- `doc-changed` → the document was edited, or is open in Obsidian with unsaved changes: the user saves it "
     "(Cmd+S) or closes it first, then runs `/review` again."),
    (STEP1, "discard-doc-missing", "- `doc-missing` → no review document was found at `doc_path`."),
    (STEP1, "discard-not-a-review", "- `not-a-review` → the note at `doc_path` is not Tomo's review document."),
    (STEP1, "discard-kado-failed", "- `kado-failed` → Kado refused or failed the mark; show `error` verbatim."),
    (STEP4, "strict-read", STRICT_READ),
    (STEP8, "strict-8", STRICT_8),
] + [(STEP5, f"strict-{n}", s) for n, s in enumerate(STEP5_STRICTS, 1)]


def _owning_section(name: str) -> str:
    if name == "Periodic Review":
        return _flat(_skill_text().split("\n## Rules\n", 1)[0])
    return _section(name)


@pytest.mark.parametrize("step,label,phrase", PINS, ids=[lab for _s, lab, _p in PINS])
def test_pin(step, label, phrase):
    found = _count(phrase)
    assert found == 1, f"{label} must match exactly once, matched {found}"
    assert phrase in _owning_section(step), f"{label} is not in {step}"


def test_pin_labels_are_unique():
    labels = [lab for _s, lab, _p in PINS]
    assert len(labels) == len(set(labels))


# ── step 1: Discard (spec 047 walk F-R5-2) ──────────────────────────────────


def test_discard_comes_before_abort_and_names_every_stop_reason_of_the_script():
    text = _section(STEP1)
    for ask in ("`1 Continue · 2 Start over · 3 Discard · 4 Abort`",
                "`1 Replace with the new read · 2 Continue · 3 Start over · 4 Discard · 5 Abort`",
                "`1 Resume the new read · 2 Continue · 3 Start over · 4 Discard · 5 Abort`"):
        assert _count(ask) == 1, ask
    assert "3 Abort`" not in text.replace("· 3 Discard · 4 Abort`", "")
    from lib import review_discard as rdisc
    named = set(re.findall(r"- `([a-z-]+)` → ", text[text.index("- Discard at an `open` entry"):
                                                       text.index("- `delivered` →")]))
    assert named == set(rdisc.REASONS)


def test_the_open_bullets_state_their_precedence_and_resume_reads_without_fresh():
    """Spec 047 v1.14: a bullet keyed on `open` without `new_read` alone would also match a `read_staged` entry and
    offer Start over (`--fresh`) as the only way to a new document. The three `open` bullets stand in the order
    plain, `new_read`, `read_staged`; Resume names no `--fresh` and is no Start over route."""
    text = _section(STEP1)
    assert "- `open` without `new_read` →" not in _skill_flat()
    plain = text.index("- `open` without `new_read` and without `read_staged` →")
    assert plain < text.index("- `open` with `new_read` →") < text.index("- `open` with `read_staged` →")
    resume = text[text.index("Resume the new read →"):]
    resume = resume[:resume.index(". Continue")]
    assert "without `--fresh`" in resume and "step 4" in resume and "step 5" in resume


def test_the_discard_call_parses_with_the_scripts_parser():
    calls = re.findall(r"python3 scripts/review-doc\.py discard([^`\n]*)", _skill_text())
    assert calls == [' --stem <stem> --doc-path "<doc_path>"']
    parse_call("review-doc.py", "discard" + calls[0])


# ── step 4 ──────────────────────────────────────────────────────────────────


def test_every_start_over_route_reaches_step_4():
    text = _skill_flat()
    routes = re.findall(r"Start over → ([^,.;]*)", text)
    assert routes, "no Start over route"
    assert all(r.startswith("step 4") for r in routes), routes


def test_continued_and_new_reads_show_report_text_and_render_no_field_themselves():
    """F6-AC4 and walk F-R5-1: one bullet shows `report_text` for a new and a continued read (the script puts the
    continue line with `read_at` first, tests/test_review_read_text.py); the skill names no report field to print.
    RED on the 0.3.4 step 4: its continued bullet and the field-by-field `ok` otherwise bullet."""
    text = _flat(_section(STEP4))
    ok = text.index("- `ok` otherwise →")
    assert text.index("- `ok` with `nothing_to_review` true →") < ok
    assert "- `ok` with `continued` true →" not in text
    shown = text[ok:text.index("# STRICT")]
    assert shown.strip() == REPORT_TEXT
    for field in ("`read_at`", "`report.previous`", "`calls`", "`not_read`", "`day_after`", "`growth`",
                  "`raise-kado-limit`", "`partly_read`"):
        assert field not in shown, field


def test_step4_holds_one_strict_after_the_ok_bullets():
    """Walk F-R5-1: the continue line or the report is shown as text before step 5 starts; one STRICT, one `Why:`."""
    text = _section(STEP4)
    assert text.count("# STRICT") == 1 and text.count("Why:") == 1
    assert text.index("- `ok` otherwise →") < text.index(STRICT_READ)


SKILL_WHY_STRICT_READ = (
    "## Why Step 4's STRICT Block (Spec 047 Walk F-R5-1)",
    "In three live runs of the spec 047 walk (R3c, R4, R5) the session showed nothing of the `review-read.py` "
    "result and went straight on to `review-digest.py plan`.",
    "The owner chose a `STRICT` block over a script-rendered line:",
    "In R5b (2026-11-29) the block held for the continue line, but the report of a new read was again not shown.",
    "The owner then chose that the script prints the line:",
)


@pytest.mark.parametrize("sentence", SKILL_WHY_STRICT_READ,
                         ids=["heading", "failure", "decision", "r5b-failure", "r5b-decision"])
def test_why_doc_records_the_step4_strict(sentence):
    found = _flat(_text(SKILL_WHY)).count(sentence)
    assert found == 1, f"periodic-review.md must hold {sentence!r} exactly once, found {found}"


def test_step4_5_ask_no_new_question():
    """F3-AC8: steps 4 and 5 ask no setup question for a previous kind; the only question there is review-exists."""
    text = _section(STEP4) + _section(STEP5)
    assert re.findall(r"`1 [^`]+`", text) == ["`1 Replace · 2 Keep it`"]
    assert "step 2" not in text


# ── step 5 order ────────────────────────────────────────────────────────────


def test_step5_order():
    text = _section(STEP5)
    marks = [
        "python3 scripts/review-digest.py plan --stem <stem>",
        "- `ok` → `<read_id>` is its `read_id`. Send each entry of `rounds`",
        'Agent(subagent_type: "review-digester"',
        "python3 scripts/review-digest.py check --stem <stem>",
        "- `ok` with a non-empty `retry` from the first `check` →",
        "- `ok` with a non-empty `retry` from the second `check` →",
        "- `ok` with an empty `retry`, or after the second `check` → dispatch `review-proposer`",
        'Agent(subagent_type: "review-proposer"',
        "python3 scripts/review-doc.py write --stem <stem> --proposals tomo-tmp/review/<stem>/proposals.json",
        "- `refused` with `proposals-invalid` →",
        "- `written` → report",
    ]
    at = [text.index(m) for m in marks]
    assert at == sorted(at), [m for m, a, b in zip(marks, at, sorted(at)) if a != b]


def test_the_replace_path_plans_after_the_refusal_and_before_the_rewrite():
    """Spec 047 v1.14 (open item of F-R3b-3): on the Replace path the session ran no `plan`, so the rewrite's
    template had no `proposer` to fill. The re-plan sentence sits in the `proposals-invalid` bullet, after its
    dispatch, and names the dispatch it precedes."""
    text = _section(STEP5)
    bullet = text[text.index("- `refused` with `proposals-invalid` →"):text.index("- `refused` with `condense-incomplete` →")]
    assert "On the Replace path of step 1" in bullet
    assert bullet.index("dispatch `review-proposer` once more") < bullet.index("before that dispatch")


def test_the_strict_blocks_are_one_line_each_with_one_why():
    lines = [ln for ln in _skill_text().splitlines() if ln.startswith("# STRICT")]
    assert lines == [ln for ln in lines if ln.count("Why:") == 1]
    assert sorted(lines) == sorted((*STEP5_STRICTS, STRICT_8, STRICT_READ))


def test_every_review_digest_call_parses_with_its_argparse(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    calls = re.findall(r"python3 scripts/review-digest\.py([^`\n]*)", _skill_text())
    assert sorted(c.split()[0] for c in calls) == ["check", "plan", "plan"]
    for rest in calls:
        parse_call("review-digest.py", rest.strip())


# ── the agent prompt templates ──────────────────────────────────────────────


def _input_fields(agent: str) -> set:
    (line,) = [ln for ln in (AGENTS_DIR / f"{agent}.md").read_text(encoding="utf-8").splitlines()
               if ln.startswith("The prompt names: ")]
    return set(re.findall(r"`([a-z_]+)`", line))


def _template(agent: str) -> tuple[str, list[tuple[str, str]]]:
    blocks = re.findall(r"```text\n(.*?)\n```", _skill_text(), re.DOTALL)
    (block,) = [b for b in blocks if b.startswith(f'Agent(subagent_type: "{agent}"')]
    head, *lines = block.splitlines()
    assert lines[-1].endswith(")"), agent
    lines[-1] = lines[-1][:-1]
    return head, [tuple(ln.split(": ", 1)) for ln in lines]


@pytest.mark.parametrize("agent", ["review-digester", "review-carryover", "review-proposer"])
def test_the_template_is_the_agents_input_line(agent):
    head, fields = _template(agent)
    assert "run_in_background: false" in head and head.endswith("prompt:")
    keys = [k for k, _v in fields]
    assert len(keys) == len(set(keys))
    assert set(keys) == _input_fields(agent) - {"errors"}           # `errors` is the retry / rewrite line
    assert all(v == f"<{k}>" for k, v in fields), fields          # a placeholder per key, never text


@pytest.mark.parametrize("agent", ["review-digester", "review-carryover", "review-proposer"])
def test_the_template_keeps_a_bare_false_not_free_text(agent):
    """Walk F-R5-4: free text in the value slot can be copied into the parameter as a truthy string."""
    head, _fields = _template(agent)
    assert "(JSON boolean" not in head and "run_in_background: false (" not in head, head
    assert head.count(FG_ARG) == 1, head
    assert head.startswith(f'Agent(subagent_type: "{agent}", {FG_ARG} description: '), head


def test_the_bare_false_stands_once_per_template_and_nowhere_else():
    assert _skill_text().count(FG_ARG) == 3


@pytest.mark.parametrize("agent", ["review-digester", "review-carryover", "review-proposer"])
def test_the_retry_and_the_rewrite_add_the_agents_errors_field(agent):
    """The one optional `## Input` field the templates leave out is the `errors` line of a retry or a rewrite."""
    assert "errors" in _input_fields(agent)
    assert _section(STEP5).count("by its template with the line `errors: <errors>` added last") == 2


def test_the_templates_are_plans_jobs(tmp_path, capsys):
    """The job keys of a real `plan` on the W14 fixture stage fill the templates, the run's fields beside them."""
    plan = trdg._plan(capsys, trdg._w14_stage(tmp_path))
    for job in (j for r in plan["rounds"] for j in r):
        _head, fields = _template(job["agent"])
        assert {k for k, _v in fields} - RUN_FIELDS == set(job) - {"agent"}, job["agent"]
    _head, fields = _template("review-proposer")
    assert {k for k, _v in fields} - RUN_FIELDS == set(plan["proposer"])


def test_no_strict_names_the_run_in_background_value():
    """R6 showed the CLI backgrounds every agent regardless of the value, so a STRICT on it is a conscious re-add."""
    lines = _skill_text().splitlines()
    assert not [ln for ln in lines if "JSON boolean" in ln]
    assert not [ln for ln in lines if ln.startswith("# STRICT") and "run_in_background" in ln]
