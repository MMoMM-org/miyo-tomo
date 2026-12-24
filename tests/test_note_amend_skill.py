#!/usr/bin/env python3
# version: 0.1.0
"""test_note_amend_skill.py — spec 051 T4.2: the /amend command, its note-amend skill and the /tomo-help entry.

The dialogue criteria of /amend are model behaviour; this file proves that each one has an imperative in the
runtime text, that every `python3 scripts/amend-instructions.py …` call in the skill parses with the script's own
argparse parser (prefix abbreviations refused; the script is imported, never run), and that every answer the CLI
can give has a branch. Each pin is one full sentence of the runtime text and must occur exactly once, so deleting
the sentence or copying it to a second place turns its test red. A live walk records the behaviour itself.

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


@pytest.mark.parametrize("path", [COMMAND, SKILL], ids=["command", "skill"])
def test_carries_its_version_header(path):
    assert re.search(r"^# version: 0\.1\.0$", _text(path), re.MULTILINE)


@pytest.mark.parametrize("path", [COMMAND, SKILL], ids=["command", "skill"])
def test_has_no_rationale_prose(path):
    text = _text(path)
    for pattern in (r"\bF\d+-AC\d+\b", r"\bADR-\d+\b", r"\bCON-\d+\b", r"\bWhy:", r"\bWHY\b",
                    r"\b20\d\d-\d\d-\d\d\b", r"\b[Ss]pec 0\d\d\b", r"#\d{3}\b", r"\b[Bb]ecause\b",
                    r"\b[Rr]ationale\b", r"# STRICT"):
        assert not re.search(pattern, text), pattern


def test_skill_frontmatter_names_the_skill():
    assert _field(SKILL, "name") == "note-amend"
    assert _field(SKILL, "user-invocable") == "true"
    assert _field(SKILL, "argument-hint")


def test_skill_tools_are_read_bash_and_asking_only():
    tools = {t.strip() for t in _field(SKILL, "allowed-tools").split(",")}
    assert tools == {"Read", "Bash", "AskUserQuestion"}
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

PINS = {
    "drafts-first": "Run `python3 scripts/amend-instructions.py drafts` before anything else.",
    "stale-dropped": ("For each stem in `stale`: say in one line that a draft whose state could not be read was "
                      "discarded, then run `python3 scripts/amend-instructions.py drop --stem <stem>`."),
    "resume-or-drop": ("For each entry in `drafts`, print its target, its heading (`anchor`) and its `created` time, "
                       "then ask `1 Resume · 2 Drop`. Never drop a kept draft without asking."),
    "kept-drop-names-landed": ("Drop: run `python3 scripts/amend-instructions.py drop --stem <stem>`. Name each path "
                               "in `landed` and say the user can delete it in Obsidian; when `landed` is empty, say "
                               "that nothing landed in the inbox."),
    "missing-part-plain-text": ("Ask in plain text for exactly the missing part — the note, the heading, or whether "
                                "to add or replace — and write nothing until all three are known."),
    "path-asked": "When the user names a note without its vault path, ask in plain text for the vault path.",
    "placement-in-words": ('An add goes "at the end of the section" (`--placement inside`) or "above the heading" '
                           "(`--placement before`); when the user names no placement, it goes at the end of the "
                           "section. Say the placement in these words, never `inside` or `before`."),
    "replace-subsections": "A replace takes no `--placement`; say that subsections under the heading are replaced too.",
    "in-inbox": ("`in-inbox`: say that inbox notes are changed through `/inbox` or `/note`, and that nothing was "
                 "read or written. Stop."),
    "anchor-templater": ("`anchor-templater`: say that a heading with Templater syntax (`<%`) cannot be amended, "
                         "then ask in plain text for another heading, or Abort."),
    "replace-unavailable": ("`replace-unavailable`: say that replacing a section is not available yet, then ask "
                            "`1 Add instead · 2 Abort`."),
    "unreadable-new": ("`unreadable`: say the note may not exist or the Kado key may lack read access; never say "
                       "that it does not exist."),
    "anchor-missing": ("`anchor-missing`: print `headings` as a numbered list with each level, then ask in plain "
                       "text which heading, or 0 Abort; rerun `new` with it."),
    "anchor-duplicate": ("`anchor-duplicate`: print each entry of `occurrences` with its level and line, say that "
                         "this heading occurs more than once and cannot be the target, and never pick one."),
    "marked-section": ("`marked-section`: say that this section is maintained by `/review` and changes to it go "
                       "through `/review`. Stop."),
    "draft-depth": "Every heading in the draft is deeper than level `level`; write no `<%`.",
    "refused-no-deliver": ("`refused`: print each entry of `check.findings` with its `fix` in plain text, then ask "
                           "`1 Change something · 2 Abort`; never offer Deliver."),
    "finding-blank": "`blank`: say that the text is empty.",
    "finding-present": "`already-present`: say that the text is already in the note word for word.",
    "finding-structure": "`heading-level` and `open-fence`: say that the text would break the note's structure.",
    "finding-templater": ("`templater`: say that Templater syntax cannot be amended into a note, and ask for the "
                          "text without it."),
    "approval": "Ask `1 Deliver · 2 Change something · 3 Abort` with the full `view.md` in the preview of every option.",
    "view-fresh": "After every `stage` that answered `ok`, read `tomo-tmp/amend/view.md` fresh from disk.",
    "revision-full-section": ("Rerun `stage`, read `view.md` again and show the full section again, never only the "
                              "changed lines; then ask `1 Deliver · 2 Change something · 3 Abort` again."),
    "delivered-report": ("`delivered`: name `instructions_json`, `instructions_md`, the `target` and the heading "
                         '(`anchor`), then say: "Next: review and apply the instruction set in Hashi. The note '
                         'stays unchanged until you apply it."'),
    "changed-draft-again": ("`changed` with `frozen` false: say that the note changed since the draft and nothing "
                            "was written, then ask `1 Draft again · 2 Abort`."),
    "changed-frozen": ("`changed` with `frozen` true: say that the note changed since the draft and part of the set "
                       "may already be in the inbox; offer Drop only."),
    "unreadable-deliver": ("`refused` with `problems`: say the note may not exist or the Kado key may lack read "
                           "access, and that nothing was written. Ask `1 Retry later · 2 Drop`."),
    "refused-check-deliver": "`refused` with `check`: answer it as a refused `stage` in step 3b.",
    "exists-rename": ("`exists` with `frozen` false: say that `exists_path` is already in the inbox and nothing was "
                      "overwritten, then ask `1 Rename · 2 Abort`. Rename: run `python3 "
                      "scripts/amend-instructions.py deliver --stem <stem> --restem` and answer it as this step."),
    "exists-frozen": ("`exists` with `frozen` true: say that `exists_path` is already in the inbox and part of the "
                      "set has landed; offer Drop only."),
    "failed-step": ("`failed`: name the failed `step` (`kado_config`: Kado is not configured) and say the draft is "
                    "kept for the next `/amend`."),
    "language-headings": "Ask and draft in the language the user writes in; keep the note's headings verbatim.",
    "plain-content": ("Content, lists and free-text questions are plain text only: a missing note, heading or kind, "
                      "the `headings` list, the `occurrences` list and the findings of a refused check."),
    "dialog-preview": ("A dialog about the draft carries the full `view.md` in the `preview` of every option, "
                       "copied from the Read result, never a summary."),
    "plain-fallback": ("Ask a dialog question in plain text, in that form, when AskUserQuestion is not available, "
                       'and when the user says they cannot see the content (for example "show me the draft"): '
                       "print the content as text and call no dialog for that question."),
    "abort-drops": ("On Abort at any question once a stem exists, run `python3 scripts/amend-instructions.py drop "
                    "--stem <stem>` and confirm in one line that the draft was discarded and nothing reached the "
                    "inbox."),
    "exit-1": ("Exit 1 of any call without a JSON answer: say that Kado failed, show the error verbatim, write "
               "nothing and stop; a kept draft stays for the next `/amend`."),
    "exit-2": "Exit 2 of any call: show the error verbatim and stop; do not drop the stem.",
    "only-draft-written": ("Write only `tomo-tmp/amend/<stem>/draft.md` yourself; every other change goes through "
                           "`python3 scripts/amend-instructions.py`. Never write to the target note."),
}


@pytest.mark.parametrize("sentence", PINS.values(), ids=PINS.keys())
def test_skill_holds_the_pinned_sentence_once(sentence):
    _assert_once(SKILL, sentence)


# ── Every answer of the CLI has a branch ────────────────────────────────────

ANSWERS = ("ok", "refused", "delivered", "changed", "exists", "failed", "stale", "landed", "frozen",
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
