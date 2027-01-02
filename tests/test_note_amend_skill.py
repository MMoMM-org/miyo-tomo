#!/usr/bin/env python3
# version: 0.1.12
"""test_note_amend_skill.py — spec 051 T4.2: the /amend command, its note-amend skill and the /tomo-help entry.

The dialogue criteria of /amend are model behaviour; this file proves that each one has an imperative in the
runtime text, that every `python3 scripts/amend-instructions.py …` call in the skill parses with the script's own
argparse parser (prefix abbreviations refused; the script is imported, never run), and that every answer the CLI
can give has a branch. Each pin is one full sentence of the runtime text, or a whole line where a sentence repeats
or is too short, and must occur exactly once, so deleting it or copying it to a second place turns its test red. A
live walk records the behaviour itself.

RED before T4.2: neither tomo/dot_claude/commands/amend.md nor tomo/dot_claude/skills/note-amend/SKILL.md exists,
and tomo-help.md does not list /amend.
"""
from __future__ import annotations

import argparse
import importlib.util
import re
import shlex
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
DOT_CLAUDE = REPO_ROOT / "tomo" / "dot_claude"
COMMAND = DOT_CLAUDE / "commands" / "amend.md"
SKILL = DOT_CLAUDE / "skills" / "note-amend" / "SKILL.md"
HELP = DOT_CLAUDE / "commands" / "tomo-help.md"
SCRIPT = REPO_ROOT / "tomo" / "scripts" / "amend-instructions.py"


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _flat(text: str) -> str:
    """The text with every run of whitespace collapsed to one space."""
    return re.sub(r"\s+", " ", text)


def _frontmatter(path: Path) -> str:
    text = _text(path)
    assert text.startswith("---\n")
    return text[4:text.index("\n---\n", 4)]


def _field(path: Path, name: str) -> str:
    match = re.search(rf"^{name}: (.*)$", _frontmatter(path), re.MULTILINE)
    assert match, name
    return match.group(1)


def _assert_once(path: Path, sentence: str) -> None:
    count = _flat(_text(path)).count(_flat(sentence))
    assert count == 1, f"{count} matches in {path.name}: {sentence}"


# ── Files, headers, frontmatter ─────────────────────────────────────────────


@pytest.mark.parametrize(("path", "version"), [(COMMAND, "0.1.0"), (SKILL, "0.1.12")], ids=["command", "skill"])
def test_carries_its_version_header(path, version):
    assert re.search(rf"^# version: {re.escape(version)}$", _text(path), re.MULTILINE)


@pytest.mark.parametrize("path", [COMMAND, SKILL], ids=["command", "skill"])
def test_has_no_rationale_prose(path):
    # Only SKILL.md's one pinned STRICT line carries a `Why:` (repo CLAUDE.md); every other line stays free of rationale.
    text = "\n".join(line for line in _text(path).splitlines() if not (path == SKILL and line == REPLY_LANGUAGE_STRICT))
    for pattern in (r"\bF\d+-AC\d+\b", r"\bADR-\d+\b", r"\bCON-\d+\b", r"\bWhy:", r"\bWHY\b",
                    r"\b20\d\d-\d\d-\d\d\b", r"\b[Ss]pec 0\d\d\b", r"#\d{3}\b", r"\b[Bb]ecause\b",
                    r"\b[Rr]ationale\b", r"# STRICT"):
        assert not re.search(pattern, text), pattern


def test_skill_frontmatter_names_the_skill():
    assert _field(SKILL, "name") == "note-amend"
    assert _field(SKILL, "user-invocable") == "true"
    assert _field(SKILL, "argument-hint")


def test_skill_tools_are_read_write_bash_and_asking_only():
    tools = {t.strip() for t in _field(SKILL, "allowed-tools").split(",")}
    assert tools == {"Read", "Write", "Bash", "AskUserQuestion"}
    assert "kado-write" not in _frontmatter(SKILL)


DESCRIPTION = ('MUST BE USED when the user runs /amend, or asks in plain words to add something to or replace a '
               'section of a named existing note in the vault (for example "add a section on X under Y in my Z '
               'note"). NOT for a new note from a template (/note), inbox notes (/inbox, inbox-author), /review '
               'sections, templates or frontmatter.')


def test_description_triggers_on_the_command_and_plain_words_and_names_what_it_is_not():
    assert _field(SKILL, "description") == DESCRIPTION


SHIM = ("Invoke the `note-amend` skill in this session with `$ARGUMENTS` as its arguments, verbatim, and follow "
        "its workflow end to end. Never dispatch it as a subagent.")


def test_command_invokes_the_skill_in_this_session():
    assert _field(COMMAND, "name") == "amend"
    _assert_once(COMMAND, SHIM)


# ── Pinned sentences of the skill ───────────────────────────────────────────

# Every sentence of the skill body, as the reviewer's sweep splits it, except the sentences of a line LINES pins
# whole: deleting any one turns a test red.
SENTENCES = (
    'Amend one section of an existing vault note with the user, then deliver the change to the inbox as an instruction set for Hashi.',
    'Run the steps in order.',
    "Run every script from the session's working directory (the instance root), never from the skill's base directory.",
    'Write only `tomo-tmp/amend/<stem>/draft.md` yourself; every other change goes through `python3 scripts/amend-instructions.py`.',
    'Never write to the target note.',
    'The step 4 approval question is the only dialog question.',
    'It calls AskUserQuestion with the options Deliver, Change something and Abort, in that order, and every option carries the full `view.md` in its `preview`, copied from the Read result, never a summary.',
    'Every other question is plain text: the kept-draft question, the missing parts, the vault path, the heading lists, the findings of a refused check and every other numbered choice.',
    'A plain-text question goes in the visible reply text: first the content, copied from the Read or Bash result, then the question, with its numbered option line such as `1 Resume · 2 Drop` as the last line when it has fixed options.',
    'Then end the turn.',
    'Ask the approval question in plain text, in that form, with the full `view.md` before it, when AskUserQuestion is not available, and when the user says they cannot see the draft (for example "show me the draft").',
    'The next user message is the answer: the dialog choice, or a typed number or option word; when it is unclear, ask again in plain text.',
    "Write the draft in the language of the target note.",
    "Keep the note's headings verbatim.",
    'On Abort at any question once a stem exists, except at a frozen stop\'s `1 Drop` question in step 5, run `python3 scripts/amend-instructions.py drop --stem <stem>`, say in one line that the draft was discarded, then report the drop.',
    'Report a drop: name each path in `landed` and say the user can delete it in Obsidian.',
    'When `landed` is empty and the draft had `frozen` true, say that a file of the set may still be in the inbox with a name starting `<stem>_` and that the user should check the inbox and delete it in Obsidian if it is there.',
    'When `landed` is empty and `frozen` was never true, say that nothing landed in the inbox.',
    'Exit 1 of any call without a JSON answer: say that Kado failed, show the error verbatim, write nothing and stop; a kept draft stays for the next `/amend`.',
    'Exit 2 of any call: show the error verbatim and stop; do not drop the stem.',
    'Never run `deliver` before `stage` answered `ok` for the current `draft.md`.',
    'Show script error text verbatim.',
    'Run `python3 scripts/amend-instructions.py drafts` before anything else.',
    'For each stem in `stale`: say in one line that a draft whose state could not be read was discarded, then run `python3 scripts/amend-instructions.py drop --stem <stem>`.',
    'For each entry in `drafts`, print its target, its heading (`anchor`) and its `created` time, then ask `1 Resume · 2 Drop`.',
    'Never drop a kept draft without asking.',
    'Resume with `frozen` true: run step 5 for that stem.',
    'Resume with `frozen` false: read `tomo-tmp/amend/<stem>/section.md` and take `level` from the number of `#` of the `anchor` heading line in it.',
    'Then run `python3 scripts/amend-instructions.py stage --stem <stem>` and go on from the `stage` answer in step 3b.',
    'Drop: run `python3 scripts/amend-instructions.py drop --stem <stem>`, then report the drop.',
    'After the kept drafts, go on to step 2 with the new request.',
    'When the request is empty, stop if a kept draft was resumed; otherwise ask in step 2 for all three parts.',
    'Take the note, the heading and the kind (add or replace) from the request.',
    'Ask in plain text for exactly the missing part — the note, the heading, or whether to add or replace — and write nothing until all three are known.',
    'When the user names a note without its vault path, ask in plain text for the vault path.',
    'The path is relative to the vault root, ends in `.md`, has no leading `/`, no segment starting with `.` and no `..`; ask again for any other path.',
    'An add goes "at the end of the section" (`--placement inside`) or "above the heading" (`--placement before`); when the user names no placement, it goes at the end of the section.',
    'Say the placement in these words, never `inside` or `before`.',
    'A replace takes no `--placement`; say that subsections under the heading are replaced too.',
    '`--kind` is `insert` for an add and `replace` for a replace; omit `--placement` for a replace.',
    'Pass the heading text without the `#` marks.',
    '`ok`: keep `stem`, `level` and `section_file`, then step 3b.',
    '`refused`: answer every entry of `problems`.',
    'When `in-inbox` is among them, answer it alone.',
    '`anchor-templater`: say that a heading with Templater syntax (`<%`) cannot be amended, then ask in plain text for another heading, or Abort.',
    '`replace-unavailable`: say that replacing a section is not available yet, then ask `1 Add instead · 2 Abort`.',
    'Add instead: rerun `new` with `--kind insert` and the placement the user names, at the end of the section when they name none; say the placement in words.',
    '`unreadable`: say the note may not exist or the Kado key may lack read access; never say that it does not exist.',
    'Ask in plain text for another path, or Abort.',
    '`anchor-missing`: print `headings` as a numbered list with each level, then ask in plain text which heading, or 0 Abort; rerun `new` with it.',
    '`anchor-duplicate`: print each entry of `occurrences` with its level and line, say that this heading occurs more than once and cannot be the target, and never pick one.',
    'Ask in plain text for another heading, or Abort.',
    '`ok`: step 4.',
    '`refused` whose only finding is `draft-changed`: say that the text changed after it was shown for approval, then rerun `stage` without asking; step 4 shows it again.',
    '`refused`: print each entry of `check.findings` with its `fix` in plain text, then ask `1 Change something · 2 Abort`; never offer Deliver.',
    'Change something: rewrite `draft.md` and rerun `stage`.',
    '`blank`: say that the text is empty.',
    '`already-present`: say that the text is already in the note word for word.',
    "`heading-level` and `open-fence`: say that the text would break the note's structure.",
    '`templater`: say that Templater syntax cannot be amended into a note, and ask for the text without it.',
    'After every `stage` that answered `ok`, read `tomo-tmp/amend/view.md` fresh from disk.',
    'Ask `1 Deliver · 2 Change something · 3 Abort` with the full `view.md` in the preview of every option.',
    'Change something: apply the change to `draft.md`.',
    'For an add, a new placement goes in `python3 scripts/amend-instructions.py stage --stem <stem> --placement before` (or `inside`); a replace has no placement.',
    'Rerun `stage`, read `view.md` again and show the full section again, never only the changed lines; then ask `1 Deliver · 2 Change something · 3 Abort` again.',
    'Deliver: step 5.',
    'From here on, take the stem from the `stem` of the last `deliver` answer.',
    '`delivered`: name `instructions_json`, `instructions_md`, the `target` and the heading (`anchor`), then say, in the reply language: "Next: review and apply the instruction set in Hashi.',
    'The note stays unchanged until you apply it."',
    '`delivered` with `already_applied` true: instead of the report above, say that the change to the `target` under the heading (`anchor`) was already applied or dropped in Hashi and that the draft is finished.',
    'List no files and do not ask the user to apply anything.',
    '`changed` with `frozen` false: say that the note changed since the draft and nothing was written, then ask `1 Draft again · 2 Abort`.',
    'Draft again: run `drop`, rerun step 3 with the same note, heading, kind and placement, then step 3b from the current section.',
    '`refused` with `check`: answer it as a refused `stage` in step 3b.',
    '`exists` with `frozen` false: say that `exists_path` is already in the inbox and nothing was overwritten, then ask `1 Rename · 2 Abort`.',
    'Rename: run `python3 scripts/amend-instructions.py deliver --stem <stem> --restem` and answer it as this step.',
    '`failed`: name the failed `step` (`kado_config`: Kado is not configured) and say the draft is kept for the next `/amend`.',
)

# Lines holding a sentence that repeats or is too short for the sweep (`Stop.`, `Then run:`, `Abort: drop.`, the
# step 5 Drop shared by the two frozen stops and the refused read): each is pinned as its whole line, bullet marker
# included, so deleting, changing or extending any part turns it red.
LINES = (
    '- `in-inbox`: say that inbox notes are changed through `/inbox` or `/note`, and that nothing was read or written. Stop.',
    '- `marked-section`: say that this section is maintained by `/review` and changes to it go through `/review`. Stop.',
    "Read `section_file`. Write `tomo-tmp/amend/<stem>/draft.md`: for an add, only the new text; for a replace, the section's new body without its heading line. Every heading in the draft is deeper than level `level`; write no `<%`. Then run:",
    '- Abort: drop.',
    '- `changed` with `frozen` true: say that the note changed since the draft, that part of the set may already be in the inbox and that this set can no longer be completed, then ask `1 Drop`. Drop: run `drop`, then report the drop. Any other answer, Abort included: the draft stays; say that the next `/amend` offers it again.',
    '- `refused` with `problems`: say the note may not exist or the Kado key may lack read access, and that nothing was written in this run; with `frozen` true, also say that part of the set may already be in the inbox. Ask `1 Retry later · 2 Drop`. Retry later: the draft stays for the next `/amend`. Drop: run `drop`, then report the drop.',
    '- `exists` with `frozen` true: say that `exists_path` is already in the inbox, that part of the set may already be in the inbox and that this set can no longer be completed under another name, then ask `1 Drop`. Drop: run `drop`, then report the drop. Any other answer, Abort included: the draft stays; say that the next `/amend` offers it again.',
)

PINS = {f"s{i:02d}": s for i, s in enumerate(SENTENCES, 1)}
LINE_PINS = {f"l{i:02d}": line for i, line in enumerate(LINES, 1)}


@pytest.mark.parametrize("sentence", PINS.values(), ids=PINS.keys())
def test_skill_holds_the_pinned_sentence_once(sentence):
    _assert_once(SKILL, sentence)


REPLY_LANGUAGE_STRICT = "# STRICT — fix the reply language once, from the user's request text (the `/amend` arguments or the plain-words request), before your first reply, and use it for every question, reply and option label until the run ends; the option words and sentences quoted in this skill are their English form. When the request has no language of its own, such as only the name of a note, take that of the user's earlier messages in this session; when there is none, take English until the user writes a message that has one, and then that one. An answer with no language of its own (a number, an option word, a heading, a path) never changes it, and the note's language never decides it. Why: replies followed the German note's language although the request was English."


def _strict_lines() -> list[str]:
    return [line for line in _text(SKILL).splitlines() if line.startswith("# STRICT")]


def test_skill_fixes_the_reply_language_in_its_one_strict_line():
    assert _strict_lines() == [REPLY_LANGUAGE_STRICT]
    _assert_once(SKILL, REPLY_LANGUAGE_STRICT)


def test_skill_keeps_no_open_ended_reply_language_rule():
    assert "write every reply in the language of the user's own message" not in _text(SKILL)


def test_skill_drops_the_one_language_rule():
    # 2026-12-26 (F3-AC9 amended): the draft follows the note, questions and replies the user's message.
    assert "Ask and draft in the language the user writes in" not in _text(SKILL)


@pytest.mark.parametrize("line", LINE_PINS.values(), ids=LINE_PINS.keys())
def test_skill_holds_the_pinned_line_once(line):
    count = sum(1 for own in _text(SKILL).splitlines() if own.strip() == line)
    assert count == 1, f"{count} lines in {SKILL.name}: {line}"
    _assert_once(SKILL, line)


SECTIONS = ["Rules", "1. Kept drafts", "2. The request", "3. Check the note", "3b. Draft", "4. Approval",
            "5. Deliver"]


def test_steps_run_in_order_kept_drafts_request_new_draft_approval_deliver():
    assert re.findall(r"^## (.+)$", _text(SKILL), re.MULTILINE) == SECTIONS


def _step(name: str) -> str:
    text = _text(SKILL)
    begin = text.index(f"\n## {name}\n")
    end = text.find("\n## ", begin + 1)
    return text[begin:end if end != -1 else len(text)]


@pytest.mark.parametrize(("step", "call"), [("1. Kept drafts", "drafts"), ("3. Check the note", "new"),
                                            ("3b. Draft", "stage"), ("5. Deliver", "deliver")])
def test_each_step_makes_its_own_call(step, call):
    assert f"python3 scripts/amend-instructions.py {call}" in _step(step)


def test_every_chosen_drop_uses_the_one_drop_report():
    assert _flat(_step("Rules")).count("then report the drop.") == 1
    assert _flat(_step("1. Kept drafts")).count("then report the drop.") == 1
    assert _flat(_step("5. Deliver")).count("Drop: run `drop`, then report the drop.") == 3
    assert _flat(_text(SKILL)).count("name each path in `landed`") == 1
    assert len(re.findall(r"nothing (?:landed|reached)", _text(SKILL))) == 1


def test_the_drop_report_of_a_frozen_draft_never_says_nothing_landed():
    report = next(line for line in _text(SKILL).splitlines() if line.startswith("- Report a drop: "))
    frozen = report[report.index("When `landed` is empty and the draft had `frozen` true"):]
    frozen = frozen[:frozen.index(". ") + 1]
    assert "nothing landed" not in frozen and "may still be in the inbox with a name starting `<stem>_`" in frozen
    assert "should check the inbox" in frozen


def test_the_frozen_stops_hedge_what_landed():
    text = _flat(_text(SKILL))
    assert "already landed" not in text
    assert text.count("that part of the set may already be in the inbox and") == 2


def test_the_approval_is_the_only_dialog():
    body = _text(SKILL).split("\n# Note Amend\n", 1)[1]
    dialogs = [s for s in re.split(r"(?<=[.])\s+", _flat(body)) if "AskUserQuestion" in s]
    assert len(dialogs) == 2, dialogs
    assert all("approval question" in s or "Deliver, Change something and Abort" in s
               or "AskUserQuestion is not available" in s for s in dialogs), dialogs


# ── Every answer of the CLI has a branch ────────────────────────────────────

ANSWERS = ("ok", "refused", "delivered", "already_applied", "changed", "exists", "failed", "stale", "landed", "frozen",
           "in-inbox", "anchor-templater", "replace-unavailable", "unreadable", "anchor-missing", "anchor-duplicate",
           "marked-section", "blank", "already-present", "heading-level", "open-fence", "templater", "kado_config")


@pytest.mark.parametrize("code", ANSWERS)
def test_every_cli_answer_is_named_in_the_skill(code):
    assert f"`{code}`" in _text(SKILL), code


def test_the_answer_list_matches_the_cli_contract():
    source = "".join(_text(p) for p in [SCRIPT, *sorted((SCRIPT.parent / "lib").glob("amend_*.py")),
                                         SCRIPT.parent / "lib" / "hashi_anchor.py"])
    for code in ANSWERS:
        assert f'"{code}"' in source or code in ("stale", "landed", "frozen", "kado_config"), code


# ── Every CLI call parses with the script's own argparse ────────────────────

CALL_RE = re.compile(r"python3 scripts/amend-instructions\.py([^`\n]*)")
SUBCOMMANDS = {"drafts", "new", "stage", "deliver", "drop"}


def _load_script():
    mod_name = "note_amend_skill_amend_instructions"
    if mod_name in sys.modules:
        return sys.modules[mod_name]
    if str(SCRIPT.parent) not in sys.path:
        sys.path.insert(0, str(SCRIPT.parent))
    spec = importlib.util.spec_from_file_location(mod_name, SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


def _placeholder(match: re.Match) -> str:
    return {"<stem>": "2026-01-01_120000", "<path>": "Books/Ikigai.md"}.get(match.group(0), "X")


def _skill_calls() -> list[str]:
    return [m.group(1).strip() for m in CALL_RE.finditer(_text(SKILL)) if m.group(1).strip()]


def test_skill_calls_every_subcommand():
    assert {rest.split()[0] for rest in _skill_calls()} == SUBCOMMANDS


@pytest.mark.parametrize("rest", _skill_calls() if SKILL.is_file() else ["<skill missing>"],
                         ids=lambda v: v[:60])
def test_each_skill_call_parses_with_the_scripts_argparse(rest, monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(argparse.ArgumentParser, "_get_option_tuples", lambda self, option: [])
    argv = shlex.split(re.sub(r"<[^>]+>", _placeholder, rest))
    try:
        _load_script()._parser().parse_args(argv)
    except SystemExit as exc:
        pytest.fail(f"amend-instructions.py {rest!r} rejected by argparse (exit {exc.code})")


# ── /tomo-help lists /amend ─────────────────────────────────────────────────


def test_help_lists_amend():
    text = _text(HELP)
    menu = text[text.index("Tomo Help — what do you need?"):text.index("Then ask:")]
    assert len(re.findall(r"^\s+\d+\. /amend — ", menu, re.MULTILINE)) == 1
    numbers = [int(n) for n in re.findall(r"^\s+(\d+)\. ", menu, re.MULTILINE)]
    assert numbers == list(range(1, len(numbers) + 1))
    entry = text[text.index("- **amend /"):]
    entry = entry[:entry.index("\n- **")] if "\n- **" in entry else entry
    assert "`.claude/skills/note-amend/SKILL.md`" in entry and "`.claude/commands/amend.md`" in entry
    assert "Hashi" in entry and "`/review`" in entry


def test_help_version_was_bumped():
    (version,) = re.findall(r"^# version: (\d+\.\d+\.\d+)$", _text(HELP), re.MULTILINE)
    assert tuple(int(p) for p in version.split(".")) > (0, 2, 25)
