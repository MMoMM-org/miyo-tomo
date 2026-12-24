"""Spec 051 documentation pins for /amend (issue #299).

T4.1: every new or changed runtime file has its WHY mirror under docs/tomo/, and
each decision the runtime text bakes in (ADR-1, ADR-6, ADR-7, ADR-8 among them)
is named in its own section, so no rationale has to live in the runtime files
(SDD CON-2). Assertions are on a heading plus distinguishing phrases, not on a
word that appears anywhere in the file.

T4.4 appends its user guide, PRIVACY.md and setup pins in the section marked
below.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
RUNTIME = REPO / "tomo" / "dot_claude"
DOCS = REPO / "docs" / "tomo" / "dot_claude"

SKILL_DOC = DOCS / "skills" / "note-amend.md"
CMD_DOC = DOCS / "commands" / "amend.md"
VIEW_DOC = DOCS / "skills" / "tomo-note-view.md"


# ── helpers ────────────────────────────────────────────────────────────────


def _text(path: Path) -> str:
    assert path.is_file(), f"{path.relative_to(REPO)} is missing"
    return path.read_text()


def _section(text: str, heading_part: str) -> str:
    """Heading and body of the one '## ' section whose heading contains heading_part.

    A key matching several headings would silently test the first one, so it fails.
    """
    parts = re.split(r"^## ", text, flags=re.M)
    matches = []
    for part in parts[1:]:
        head, _, body = part.partition("\n")
        if heading_part.lower() in head.lower():
            matches.append(head + "\n" + body)
    assert matches, f"no '## ' heading containing {heading_part!r}"
    assert len(matches) == 1, (
        f"{len(matches)} '## ' headings contain {heading_part!r}; use a longer key"
    )
    return matches[0]


def _preamble(text: str) -> str:
    """Everything before the first '## ' heading (title and header block)."""
    return re.split(r"^## ", text, maxsplit=1, flags=re.M)[0]


def _assert_needles(section: str, needles: list[str], label: str) -> None:
    body = re.sub(r"\s+", " ", section).lower()
    for needle in needles:
        assert needle.lower() in body, f"{label} lacks {needle!r}"


def _flat(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def _assert_once(text: str, sentence: str, label: str) -> None:
    """The sentence occurs exactly once (whitespace collapsed): deleting or copying it fails."""
    count = _flat(text).count(_flat(sentence))
    assert count == 1, f"{label}: {sentence!r} occurs {count} times, expected once"


def _mirror(runtime: Path) -> Path:
    """The WHY page of a runtime file (repo CLAUDE.md: docs/tomo/<mirrored-path>.md).

    A file inside a skill folder (SKILL.md, hooks/register.tsx) is explained by
    the skill's page; a command maps to the page of the same name.
    """
    rel = runtime.relative_to(RUNTIME)
    if rel.parts[0] == "skills":
        return DOCS / "skills" / f"{rel.parts[1]}.md"
    return DOCS / rel


# ── WHY pages (T4.1) ───────────────────────────────────────────────────────

MIRRORS = {
    RUNTIME / "skills" / "note-amend" / "SKILL.md": SKILL_DOC,
    RUNTIME / "commands" / "amend.md": CMD_DOC,
    RUNTIME / "skills" / "tomo-note-view" / "hooks" / "register.tsx": VIEW_DOC,
}


def test_mirror_table_follows_the_mirroring_rule():
    assert {runtime: _mirror(runtime) for runtime in MIRRORS} == MIRRORS


@pytest.mark.parametrize(
    "runtime", list(MIRRORS), ids=lambda p: str(p.relative_to(RUNTIME))
)
def test_runtime_file_has_why_mirror(runtime):
    _text(MIRRORS[runtime])


def test_mirror_titles():
    assert _text(SKILL_DOC).startswith("# WHY: note-amend (skill)")
    assert _text(CMD_DOC).startswith("# WHY: amend (command)")


def test_skill_page_header_scopes_the_adr_numbers_to_spec_051():
    header = _preamble(_text(SKILL_DOC))
    _assert_needles(
        header,
        ["tomo/dot_claude/skills/note-amend/SKILL.md", "Spec 051", "#299",
         "solution.md", "commands/amend.md", "amend-instructions.md"],
        "skill page header",
    )


@pytest.mark.parametrize(
    "adr, heading, needles",
    [
        ("ADR-1", "Writes Only draft.md", ["amend-instructions.py", "draft.md", "#300"]),
        ("ADR-6", "Templater", ["<%", "never escaped", "/note"]),
        ("ADR-7", "Tomo Marker", ["%% tomo", "/review", "insert and replace"]),
        ("ADR-8", "No kado-write", ["kado-write", "settings.json", "inbox"]),
    ],
)
def test_adr_named_on_matching_page(adr, heading, needles):
    section = _section(_text(SKILL_DOC), heading)
    _assert_needles(section, [adr, *needles], f"{heading!r} section")


@pytest.mark.parametrize(
    "heading, needles",
    [
        ("Writes Only draft.md", ["ADR-1", "draft.md", "hand-built", "no full copy", "/note"]),
        ("Main Session", ["AskUserQuestion", "subagent", "Agent tool"]),
        ("Kept Drafts", ["drafts", "resume", "drop", "F6-AC2", "before anything else"]),
        ("Print-Before-Ask", ["tool result", "plain text", "free-text", "fixed options",
                              "preview", "cannot see", "note-from-template", "per question"]),
        ("Checked Before", ["exit 2", ".md", "in-inbox", "/inbox", "/note", "F1-AC4"]),
        ("Placement", ["inside", "before", "end of the section", "above the heading",
                       "default", "F3-AC1"]),
        ("Approval", ["Deliver", "Change something", "Abort", "view.md", "every option",
                      "tomo-note-view", "show me the draft", "F3-AC4"]),
        ("Revision", ["full section", "stage", "F3-AC5"]),
        ("Templater", ["ADR-6", "<%", "readable file", "anchor-templater"]),
        ("Tomo Marker", ["ADR-7", "marked-section", "replace_section", "code fence"]),
        ("Replace Unavailable", ["ADR-5", "replace-unavailable", "offers to add instead", "schema",
                                 "F5-AC4"]),
        ("No kado-write", ["ADR-8", "allowed-tools", "CON-3", "eval-gated",
                           "inbox-only", "backlog", "no skill fires"]),
        ("Each Refusal", ["one reply", "amend-instructions.md"]),  # bullets: SKILL_SENTENCES
        ("Language", ["language", "headings", "verbatim", "F3-AC9"]),
        ("Delivery Report", ["both inbox files", "target", "heading", "Hashi", "F4-AC7"]),
        ("Description", ["plain words", "/amend", "/note", "inbox-author", "/review",
                         "templates", "frontmatter"]),
        ("Eval Gate", ["CON-3", "Bash(python3 scripts/*.py*)", "settings.json"]),
    ],
)
def test_skill_mirror_names_decision(heading, needles):
    _assert_needles(_section(_text(SKILL_DOC), heading), needles, f"{heading!r} section")


SKILL_SENTENCES = [
    # Each refusal and stop
    ("Each Refusal", 'never "does not exist" (F2-AC2).'),
    ("Each Refusal", "`unreadable` from `deliver`: nothing was written and the stage is kept."),
    ("Each Refusal", "The skill offers to retry once the note is readable again, or to drop the draft; "
                     "when `frozen`, the drop names the landed file."),
    ("Each Refusal", "`anchor-missing`: list the note's `headings` to choose from (F2-AC3);"),
    ("Each Refusal", "`anchor-duplicate`: list each occurrence with its level and never pick one (F2-AC4)"),
    ("Each Refusal", "`changed`: the note changed since the draft, nothing was written; "
                     "offer to draft again from the current note (F4-AC5)."),
    ("Each Refusal", "`changed` with `frozen`: a file may already be in the inbox, so only drop is offered, "
                     "naming the landed file."),
    ("Each Refusal", "`exists`: a file of that name is in the inbox; offer rename (`--restem`) or abort (F4-AC6)."),
    ("Each Refusal", "`exists` with `frozen`: only drop is offered"),
    ("Each Refusal", "`failed` with its `step`: the draft is kept and the reply names the step that failed (F6-AC1)"),
    # A draft finding blocks Deliver
    ("Draft Finding", "`stage` answers `refused` with `check.findings` (`blank`, `already-present`, "
                      "`heading-level`, `open-fence`, `templater`)"),
    ("Draft Finding", "offers no Deliver and asks for a changed draft"),
    ("Draft Finding", "the text is already present elsewhere in the note, or `draft.md` was edited after `stage`."),
    ("Draft Finding", "The skill treats a deliver-time `check` exactly like a refused `stage`"),
    # Exit 1 and exit 2
    ("Exit 1", "Exit 1 means Kado itself failed: transport, auth, rate limit, budget, a conflict, "
               "or no Kado configured."),
    ("Exit 1", "the skill reports a Kado problem, writes nothing and keeps the draft for a later run."),
    ("Exit 1", "a missing Kado configuration answers `failed` with `step: kado_config`"),
    ("Exit 2", "Exit 2 is never a user choice: a bad invocation, `stage` or `--restem` on a frozen draft, "
               "an unknown stem, an unusable stage or config."),
    ("Exit 2", "The skill shows the error and stops; it does not drop the draft"),
    # Stale stages and Abort
    ("Kept Drafts", "`drafts` also lists `stale` stems: stages whose `meta.json` is missing or unusable"),
    ("Kept Drafts", "Each gets one line and a `drop`, unasked."),
    ("Kept Drafts", "The line says that a draft whose state could not be read was discarded, "
                    "as `/note` does with its stale stages."),
    # A note named without its vault path
    ("Checked Before", "When the user names a note without its vault path, the skill asks for the path in plain text."),
    ("Checked Before", "Its tools are Read, Bash and AskUserQuestion, with no search tool: a `kado-search` grant "
                       "would be a new read surface this spec does not include"),
    ("Abort", "On Abort at any question the skill runs `drop` when a stem exists and confirms in one line: "
              "the draft is removed and nothing is written to the inbox or the vault (F6-AC5)."),
    ("Abort", "Only an explicit Abort drops"),
]


@pytest.mark.parametrize("heading, sentence", SKILL_SENTENCES, ids=lambda v: v[:40])
def test_skill_mirror_pins_sentence(heading, sentence):
    """Sentence-anchored: exactly once on the page, inside its own section."""
    page = _text(SKILL_DOC)
    _assert_once(page, sentence, "skill page")
    assert _flat(sentence) in _flat(_section(page, heading)), f"{sentence!r} not under {heading!r}"


def test_command_is_thin_shim_and_main_session():
    shim = _section(_text(CMD_DOC), "Thin Shim")
    _assert_needles(shim, ["note-amend", "$ARGUMENTS", "one source of truth"], "shim section")
    main = _section(_text(CMD_DOC), "Main Session")
    _assert_needles(main, ["AskUserQuestion", "subagent", "cannot"], "main-session section")


def test_note_view_header_names_spec_051():
    _assert_needles(
        _preamble(_text(VIEW_DOC)),
        ["Spec 051", "#299", "amend-instructions.md", "tomo-tmp/amend/view.md",
         "note-instructions.md", "tomo-tmp/note/view.md"],
        "tomo-note-view header",
    )


@pytest.mark.parametrize(
    "decision, needles",
    [
        ("order", ["VIEW_PATHS", "only the first existing file", "amend first", "remove_view"]),
        ("title", ["Amend draft", "Note draft", "`note-draft`", "view-1", "types/"]),
        ("refresh", ["after a Bash refresh", "reopened with the new title"]),
        ("trigger", ["render_view", "first line", "target", "heading", "any language",
                     "deliver", "only the winning view's marks", "MIN_TITLE"]),
        ("question", ["never changes the question", "every option", "fallback"]),
        ("command", ["/note-draft", "Show the staged /amend or /note draft in a side pane"]),
        ("tests", ["claude plugin test", "no npm test", "test_tomo_note_view_mod.py"]),
    ],
)
def test_note_view_page_names_amend_view(decision, needles):
    section = _section(_text(VIEW_DOC), "Amend View")
    _assert_needles(section, ["tomo-tmp/amend/view.md", *needles], f"amend view {decision}")


# ── User guide, PRIVACY.md and setup (T4.4) ────────────────────────────────
