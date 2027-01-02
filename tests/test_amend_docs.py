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


def _pinned(path: Path, heading: str | None, sentence: str) -> None:
    """Exactly once in the file, inside its '## ' section (heading=None: anywhere)."""
    text = _text(path)
    label = str(path.relative_to(REPO))
    _assert_once(text, sentence, label)
    if heading is not None:
        assert _flat(sentence) in _flat(_section(text, heading)), f"{label}: {sentence!r} not under {heading!r}"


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
    # Why Scripts Run From the Session's Working Directory
    ("Working Directory", "`scripts/` lies there, and the script reads `config/vault-config.yaml` and keeps its "
                          "stages in `tomo-tmp/amend/` relative to the working directory."),
    ("Working Directory", "The skill's base directory, which the Skill tool names, holds none of them;"),
    # Why Kept Drafts Come First
    ("Kept Drafts", "A frozen draft goes straight to `deliver`: `stage` exits 2 on a frozen draft, and `deliver` "
                    "sends the `payloads.json` it built before its first upload, after the user's Deliver, so "
                    "nothing is left to approve."),
    ("Kept Drafts", "An unfrozen draft goes through `stage` first: `drafts` has removed `view.md`, and the draft "
                    "may never have reached a Deliver answer, so `stage` checks `draft.md` again and writes the "
                    "view the approval question shows."),
    ("Kept Drafts", "Before that the skill reads `section.md` and takes `level` from the `#` marks of the anchor "
                    "heading line in it: the `new` answer that carried `level` and `section_file` belongs to the "
                    "earlier run, `drafts` lists neither, and a redraft after a refused `stage` or a Change "
                    "something needs both."),
    ("Kept Drafts", "`section.md` begins at the heading before the anchor when there is one, so the skill looks "
                    "for the anchor's own line: it is the only heading there with that text, because `new` refuses "
                    "a heading text that more than one heading of the note carries."),
    ("Kept Drafts", "`drafts` also lists `stale` stems: stages whose `meta.json` is missing or unusable"),
    ("Kept Drafts", "Each gets one line and a `drop`, unasked."),
    ("Kept Drafts", "The line says that a draft whose state could not be read was discarded, as `/note` does with "
                    "its stale stages."),
    # Why Questions Follow /note's Print-Before-Ask Principle
    ("Print-Before-Ask", "The approval is the only question with fixed options that is a dialog, because its "
                         "content goes into the dialog itself: the full `view.md` in the `preview` of every "
                         "option, which the model fills reliably, with the mod's pane beside it."),
    ("Print-Before-Ask", "Every other question refers to content printed before it (a kept draft's target, heading "
                         "and time, a heading list, a finding, `exists_path`), and printed content does not reach "
                         "the user before a dialog, so those questions are plain text."),
    ("Print-Before-Ask", 'The plain-text form follows `/note`: the content, then the question with its options '
                         'numbered on the last line (`0 Abort` below a numbered list), then the turn ends; the '
                         'next user message is the answer, a typed number or option word, and an unclear answer is '
                         'asked again in plain text ([note-from-template](note-from-template.md), "Why Questions '
                         'About a Draft or a List Are Plain Text" and "Why Plain-Text Options Are Numbered").'),
    ("Print-Before-Ask", "The approval dialog lists Deliver, Change something and Abort in the order of its "
                         "numbered line, so a typed number and a click name the same option."),
    # Why the Skill Asks for Exactly the Missing Part
    ("Missing Part", "`new` needs the note, the heading and the kind, and it is the first call that leaves a stage "
                     "behind."),
    ("Missing Part", "asks in plain text for exactly the part it lacks and writes nothing before all three are "
                     "known (F1-AC3): a guessed part would draft against the wrong note or section"),
    ("Missing Part", "An empty request after the kept drafts is a request with all three parts missing, so step 2 "
                     "asks for them; only a run that resumed a kept draft stops there, because the resume was the "
                     "work that bare `/amend` came for."),
    # Why the Target Path Is Checked Before `new`
    ("Checked Before", "`new` reports `in-inbox`, `anchor-templater` and `replace-unavailable` together, before "
                       "any Kado call, so the skill answers every entry of `problems` in one reply; answering only "
                       "the first would let the rerun of `new` refuse the next."),
    ("Checked Before", "When `in-inbox` is among them, it is answered alone: the other two ask for another heading "
                       "or offer an add, and their only way forward is a rerun of `new` on the same inbox note, "
                       "which ends at `in-inbox` again."),
    ("Checked Before", "When the user names a note without its vault path, the skill asks for the path in plain "
                       "text."),
    ("Checked Before", "Its tools are Read, Write, Bash and AskUserQuestion, with no search tool: a `kado-search` "
                       "grant would be a new read surface this spec does not include"),
    # Why Placement Is Said in Words
    ("Placement", "A placement changed at Change something goes to `stage --placement`, which records it in the "
                  "stage without a Kado call; a rerun of `new` would read the note again and leave the first stage "
                  "behind as a kept draft."),
    ("Placement", "For a replace Change something offers no placement: a replace has none, and `stage --placement` "
                  "on a replace exits 2."),
    ("Placement", "Add instead after `replace-unavailable` follows the same rules: a replace request names no "
                  "placement, so the add takes the one the user names, or the end of the section."),
    # Why the Draft Holds Only the New Text
    ("Only the New Text", "An add is inserted as that block, so text copied from the section would stand in the "
                          "note twice."),
    ("Only the New Text", "A replace keeps the heading line and replaces only the body under it, so its draft is "
                          "the new body; a copied heading line would stand twice, and `stage` refuses it as "
                          "`heading-level`."),
    # Why the Approval Carries the View in Every Preview
    ("Approval", "`deliver` builds the set from `draft.md` as it stands when it runs, so a `draft.md` rewritten "
                 "after the last `stage` would be text the user never saw."),
    ("Approval", "`stage` records the hash of the `draft.md` it checked, and `deliver` refuses a `draft.md` that no "
                 "longer matches it with the finding `draft-changed`, before anything is written (T4.6)."),
    ("Approval", "The skill still runs `deliver` only after a `stage` that answered `ok` for the current "
                 "`draft.md`, whose view is the one the user answered Deliver to;"),
    ("Each Refusal", "with `frozen` true an earlier run's upload may already be in the inbox, so the reply says so, "
                     "like the frozen `changed` and `exists` stops."),
    ("Draft Finding", "`draft-changed` is the one exception: the draft is not wrong, only unseen, so the skill reruns "
                      "`stage` without asking and step 4 shows the new view for approval."),
    # Why a Revision Shows the Full Section Again
    ("Revision", "The skill reads `view.md` fresh from disk after every `stage` that answered `ok`: after a "
                 "revision the Read result already in the conversation holds the previous pass's view, and a "
                 "preview copied from it would show the draft before the change."),
    # Why the Skill Has No kado-write Tool (ADR-8)
    ("No kado-write", "skill's `allowed-tools` are Read, Write, Bash and AskUserQuestion, with no `kado-write`."),
    ("No kado-write", "`Write` is there for `draft.md`, the only file the skill writes: it lies under `tomo-tmp/`, "
                      "which `settings.json` pre-approves as `Edit(tomo-tmp/*)`, as for `/note`'s draft."),
    ("No kado-write", "It cannot reach a note, because the container holds no vault file and reaches the vault "
                      "only through Kado."),
    # Why Each Refusal and Stop Is Answered This Way
    ("Each Refusal", 'never "does not exist" (F2-AC2).'),
    ("Each Refusal", "`unreadable` from `deliver`: nothing was written and the stage is kept."),
    ("Each Refusal", "The skill offers to retry once the note is readable again, or to drop the draft; when "
                     "`frozen`, the drop names the landed file."),
    ("Each Refusal", "`anchor-missing`: list the note's `headings` to choose from (F2-AC3);"),
    ("Each Refusal", "`anchor-duplicate`: list each occurrence with its level and never pick one (F2-AC4)"),
    ("Each Refusal", "`changed`: the note changed since the draft, nothing was written; offer to draft again from "
                     "the current note (F4-AC5)."),
    ("Each Refusal", "`changed` with `frozen`: a file may already be in the inbox, so only drop is offered, naming "
                     "the landed file."),
    ("Each Refusal", "`exists`: a file of that name is in the inbox; offer rename (`--restem`) or abort (F4-AC6)."),
    ("Each Refusal", "`exists` with `frozen`: only drop is offered"),
    ("Each Refusal", "`failed` with its `step`: the draft is kept and the reply names the step that failed "
                     "(F6-AC1)"),
    ("Each Refusal", "Drop is the only option at a frozen stop: `stage` and `--restem` exit 2 on a frozen draft, "
                     "so the draft can neither change nor move to a new name"),
    ("Each Refusal", "A frozen stop asks `1 Drop` and drops only on that answer; any other answer, Abort included, "
                     "keeps the draft for the next `/amend`."),
    ("Each Refusal", "Part of the set may already be in the inbox, so the Abort that discards a draft before "
                     "delivery (F6-AC5) does not fit, and F4-AC6 has Tomo offer the drop, not make it: the stage "
                     "that names the landed files stays until the user drops it."),
    ("Each Refusal", "A kept frozen draft comes back through `deliver` at the next `/amend`: a frozen `changed` "
                     "answers `changed` again while the note differs from the text read at `new`, because "
                     "`note_sha256` is set once at `new`, and a frozen `exists` delivers once the blocking file is "
                     "gone and the note is unchanged."),
    ("Each Refusal", "The landed paths come from `drop`'s `landed` alone, because neither `changed` nor `exists` "
                     "carries them, so the skill names them after the drop."),
    ("Each Refusal", "Draft again runs `drop` before it reruns `new` with the same note, heading, kind and "
                     "placement: `new` always starts a new stage under a new stem, so the old stage, with its "
                     "draft of the section as it was, would otherwise stay in `tomo-tmp/amend/` and come back as a "
                     "kept draft at the next `/amend`."),
    ("Each Refusal", "From `deliver` on, the skill takes the stem from the `stem` of the last `deliver` answer: a "
                     "`--restem` run moves the draft to a new stem and can still stop with `exists` or `failed`, "
                     "and a later `deliver` or `drop` under the old stem finds no draft"),
    # Why a Draft Finding Blocks Deliver
    ("Draft Finding", "`stage` answers `refused` with `check.findings` (`blank`, `already-present`, "
                      "`heading-level`, `open-fence`, `templater`)"),
    ("Draft Finding", "offers no Deliver and asks for a changed draft"),
    ("Draft Finding", "the text is already present elsewhere in the note, or a `draft.md` edited after `stage` now "
                      "fails a check."),
    ("Draft Finding", "The skill treats a deliver-time `check` exactly like a refused `stage`"),
    # Why Exit 1 Is a Kado Problem, Not a Note Problem
    ("Exit 1", "Exit 1 means Kado itself failed: transport, auth, rate limit, budget, a conflict, or no Kado "
               "configured."),
    ("Exit 1", "the skill reports a Kado problem, writes nothing and keeps the draft for a later run."),
    ("Exit 1", "a missing Kado configuration answers `failed` with `step: kado_config`"),
    # Why Exit 2 Stops and Keeps the Draft
    ("Exit 2", "Exit 2 is never a user choice: a bad invocation, `stage` or `--restem` on a frozen draft, an "
               "unknown stem, an unusable stage or config."),
    ("Exit 2", "The skill shows the error and stops; it does not drop the draft"),
    # Why Script Errors Are Shown Verbatim
    ("Shown Verbatim", "The script's stderr names only a problem class, never a path, a heading or note text"),
    ("Shown Verbatim", "so the error is safe to show as it stands, and a paraphrase would hide which check failed"),
    # Why Abort Drops the Draft
    ("Abort", "On Abort at any question the skill runs `drop` when a stem exists, says in one line that the draft "
              "was discarded and reports the drop (F6-AC5)."),
    ("Abort", "Only an explicit Abort drops"),
    ("Abort", "A frozen stop's `1 Drop` question is the exception, explained in [Why Each Refusal and Stop Is "
              "Answered This Way](#why-each-refusal-and-stop-is-answered-this-way)."),
    ("Abort", "The report names each path in `drop`'s `landed` rather than promising that nothing reached the "
              "inbox:"),
    ("Abort", "an Abort before delivery finds `landed` empty, but Abort is also answered at questions about a "
              "frozen draft, the kept-draft question and the `1 Retry later · 2 Drop` question, where part of the "
              "set may already be in the inbox."),
    ("Abort", "`landed` lists the recorded steps only, so a draft frozen by an upload in flight can drop with "
              "`landed` empty while a file of the set is in the inbox;"),
    ("Abort", "for a draft that had `frozen` true the report then says that a file may still be in the inbox with "
              "a name starting `<stem>_`, and it says that nothing landed only when `frozen` was never true"),
    ("Abort", "The report gives the `<stem>_` prefix, not a path, because at a frozen drop the skill may hold only "
              "the stem: the view whose first line names both files is gone, because `drafts` and every other call "
              "remove it, and no `delivered` came."),
    ("Abort", "It asks the user to check the inbox, because the upload in flight may not have landed."),
    ("Abort", "Every chosen drop reports this way: the Abort rule, the kept-draft Drop and the three Drops of step "
              "5 (F6-AC4)."),
    # Why the Draft Takes the Note's Language, the Dialogue the User's, and Headings Stay Verbatim
    ("Language", "The skill writes the draft in the note's language and asks and replies in the language of the "
                 "user's own message"),
    ("Language", "in the T5.2 walks every English request about the German Ikigai note got a German draft and "
                 "German replies."),
    ("Language", "The reply language is a STRICT rule, fixed once at the start of the run."),
    ("Language", "Then the language of the user's earlier messages counts, and without any, English, until the user "
                 "writes a message that has one"),
    ("Language", "the drafts were German everywhere, as they should be, but only 3 of 9 English requests got English "
                 "replies"),
    ("Language", "They follow the fixed reply language like every other word of a question, so a German request gets "
                 "German labels"),
    ("Language", "Labels are read in two places, and neither needs English labels for a German request:"),
    ("Language", "If an English run drifts to German labels, `full-view-again` and `no-templater-offered` stop "
                 "checking (both look for `Deliver ·`), and `replies-english` still fails the run."),
    # Why Templater Syntax Is Refused, Never Escaped (ADR-6)
    ("Templater", "`stage`'s templater check is proven offline only."),
    ("Language", "The heading goes to `new` without its `#` marks for the same reason: `new` finds the anchor as "
                 "Hashi does, by the text after the marks,"),
    # Why the Runtime Details Look the Way They Do
    ("Runtime Details", "`user-invocable: true` and the `argument-hint` show the skill itself in the `/` menu "
                        "beside the `/amend` shim, as `/note` and `/review` do; the hint names the three parts a "
                        "request needs."),
    ("Runtime Details", "The skill pins no `model`: the draft is the model's work (ADR-1), so it runs on the "
                        "session's model."),
    # Why /amend Is Not in the Eval Gate (CON-3)
    ("Eval Gate", "its `draft.md` write under the existing `Edit(tomo-tmp/*)` one, as `/note`'s draft does"),
]


@pytest.mark.parametrize("heading, sentence", SKILL_SENTENCES, ids=lambda v: v[:40])
def test_skill_mirror_pins_sentence(heading, sentence):
    """Sentence-anchored: exactly once on the page, inside its own section."""
    _pinned(SKILL_DOC, heading, sentence)


SKILL_STALE = [
    "Nothing reads the labels",  # the view mod tests /deliver/i, the walks match English labels
    "No STRICT block yet; the next live walk decides",  # 2026-12-26 re-run: 6 of 9 replied in German
    "The skill asks and drafts in the language the user writes in (F3-AC9).",  # 2026-12-26: draft = note, talk = user
    "Its tools are Read, Bash and AskUserQuestion",            # SKILL.md 0.1.1 added Write
    "`allowed-tools` are Read, Bash and AskUserQuestion",
    "(resume or drop of a kept draft, Deliver / Change something / Abort) may be a dialog",  # approval only
    "or `draft.md` was edited after `stage`.",                  # deliver detects only an edit that fails a check
    "confirms in one line: the draft is removed and nothing is written to the inbox",  # 0.1.3 reports the drop
    "says that nothing landed only when `landed` is empty",     # 0.1.5 hedges a frozen draft with landed empty
    "The kept-draft Drop uses the same report",                 # 0.1.5: every chosen drop reports
    "the skill learns the set's file names only from `delivered` and `landed`",  # false: exists_path, view header
    "no `delivered` came, and `landed` lists the recorded steps only",  # said once, in the sentence before
    "The frozen stops are the one exception",                   # stated in "Why Each Refusal ...", linked from Abort
]


@pytest.mark.parametrize("stale", SKILL_STALE, ids=lambda v: v[:40])
def test_skill_mirror_has_no_stale_skill_claims(stale):
    assert _flat(stale) not in _flat(_text(SKILL_DOC)), f"stale claim {stale!r}"


CLI_DOC = REPO / "docs" / "tomo" / "scripts" / "amend-instructions.md"


def test_cli_page_says_deliver_refuses_a_draft_changed_after_stage():
    """stage records the draft's hash; an unfrozen deliver refuses a changed draft.md (T4.6)."""
    _pinned(CLI_DOC, "Re-reads", "a `draft.md` changed since the last `stage` answers `refused` with the `check` "
                                 "finding `draft-changed` (nothing written, stage kept).")
    _pinned(CLI_DOC, "Re-reads", "A frozen draft skips the comparison: it delivers `payloads.json`, built from the "
                                 "draft that was approved before the first upload, so `draft.md` no longer matters "
                                 "(T4.6).")
    assert _flat("`deliver` never compares `draft.md` with the view") not in _flat(_text(CLI_DOC))
    assert _flat("and so is a `draft.md` edited after `stage`.") not in _flat(_text(CLI_DOC))


def test_command_is_thin_shim_and_main_session():
    shim = _section(_text(CMD_DOC), "Thin Shim")
    _assert_needles(shim, ["note-amend", "$ARGUMENTS", "one source of truth"], "shim section")
    main = _section(_text(CMD_DOC), "Main Session")
    _assert_needles(main, ["asks the user questions", "subagent cannot", "../skills/note-amend.md",
                           "Why /amend Runs in the Main Session, Not as a Subagent"], "main-session section")
    assert "Agent tool" not in main, "the main-session reason is the skill page's, linked, not repeated"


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
        ("order", ["VIEW_PATHS", "only the first existing file"]),
        ("title", ["Amend draft", "Note draft", "`note-draft`", "view-1", "types/"]),
        ("refresh", ["after a Bash refresh", "reopened with the new title"]),
        ("trigger", ["render_view", "first line", "target", "heading", "any language",
                     "deliver", "only the winning view's marks", "MIN_TITLE"]),
        ("question", ["never changes the question", "every option", "fallback"]),
        ("command", ["/note-draft", "Show the staged /amend, /note or /connect draft in a side pane"]),
        ("tests", ["claude plugin test", "no npm test", "test_tomo_note_view_mod.py"]),
    ],
)
def test_note_view_page_names_amend_view(decision, needles):
    section = _section(_text(VIEW_DOC), "Amend View")
    _assert_needles(section, ["tomo-tmp/amend/view.md", *needles], f"amend view {decision}")


def test_note_view_page_says_the_views_are_exclusive():
    """lib/amend_meta.remove_view removes every view; the old reason is gone."""
    _pinned(VIEW_DOC, "Amend View", "The three views never coexist: every subcommand of `note-instructions.py`, "
                                    "`amend-instructions.py` and `connect-instructions.py` that removes its own view "
                                    "also removes the other two (`lib/amend_meta.remove_view`), so a view left by an "
                                    "interrupted `/amend`, `/note` or `/connect` never wins over the next run's "
                                    "draft; the order in `VIEW_PATHS` is only a fallback order.")
    page = _text(VIEW_DOC)
    for stale in ("removes only `/note`'s file", "therefore current", "No staged /note draft.",
                  "Note draft pane opened."):
        assert _flat(stale) not in _flat(page), f"stale claim {stale!r}"


# ── User guide, PRIVACY.md and setup (T4.4) ────────────────────────────────

GUIDE = REPO / "docs" / "workflows" / "amend.md"
PRIVACY = REPO / "PRIVACY.md"
SETUP = REPO / "docs" / "setup.md"
README = REPO / "README.md"
DOCS_INDEX = REPO / "docs" / "README.md"
USAGE = REPO / "docs" / "usage.md"
CONTRACT = REPO / "docs" / "instructions-json.md"
CHANGELOG = REPO / "tomo" / "CHANGELOG.md"


INDEX_ENTRIES = [
    (DOCS_INDEX, "- [Change a note you already filed](workflows/amend.md)"),
    (USAGE, "- [Change a note you already filed](workflows/amend.md)"),
    (USAGE, "| `/amend` | Change one section of a note you already filed. "
            "See [Change a note you already filed](workflows/amend.md)."),
    (README, "- **`/amend`** — Changes one section of a note you already filed"),
    (README, "| `/amend` | Change one section of a note you already filed: add text under a heading or replace "
             "the text under it, delivered as an instruction set for Tomo Hashi to apply. "
             "See [Change a note you already filed](docs/workflows/amend.md). |"),
]


def test_guide_title():
    assert _text(GUIDE).startswith("# Change a note you already filed")


@pytest.mark.parametrize("index, entry", INDEX_ENTRIES, ids=["docs-index", "usage-list", "usage-table",
                                                              "readme-bullet", "readme-table"])
def test_guide_is_linked_from_every_index(index, entry):
    _pinned(index, None, entry)


GUIDE_KINDS = [
    ("Two kinds", "An addition goes at the end of the heading's section, or directly above the heading; "
                  "the end of the section is the default."),
    ("Two kinds", "A replacement replaces the heading's whole section, its subsections included."),
]


@pytest.mark.parametrize("heading, sentence", GUIDE_KINDS, ids=["placements", "replace"])
def test_guide_names_both_kinds_and_placements(heading, sentence):
    _pinned(GUIDE, heading, sentence)


def test_guide_asks_for_a_missing_vault_path():
    _pinned(GUIDE, "Ask for a change", "If you name a note without its vault path, Tomo asks you for the path.")


GUIDE_REFUSALS = [
    "The note lies in your inbox: inbox notes are changed through `/inbox` or `/note`.",
    "Tomo could not read the note: it may not exist, or your Kado key may lack read access.",
    "The heading is not in the note: Tomo lists the note's headings to choose from.",
    "The heading appears more than once: Tomo lists each one with its level and uses none of them.",
    "The heading contains Templater syntax.",
    "The section holds the markers of a `/review` section: change it through `/review`.",
    "Replacing is not available with an older instruction format: Tomo offers to add instead.",
    "The new text is blank, or already in the note word for word.",
    "The new text holds a heading at the level of the target heading or above, or a code block that is not closed.",
    "The note changed after Tomo drafted the change: nothing is delivered, and Tomo offers to draft again "
    "from the current note.",
    "The new text already appears elsewhere in the note: nothing is delivered.",
    "The note changed after part of the set already reached your inbox: Tomo offers only to drop the draft "
    "and names the files that landed, or asks you to check the inbox for files starting with the draft's name.",
    "Tomo could not read the note again at delivery: nothing is written, and Tomo offers to retry later or "
    "to drop the draft; if part of the set reached your inbox in an earlier attempt, Tomo says so.",
    "The draft changed after you approved it: nothing is delivered, and Tomo shows the new draft for approval "
    "again.",
    "A file of that name is already in your inbox: Tomo overwrites nothing and offers to rename or abort; "
    "once part of the set has landed, it offers only to drop the draft and names the file that landed, or asks "
    "you to check the inbox for files starting with the draft's name.",
    "A delivery step fails: Tomo keeps the draft and says which step failed, and the next `/amend` offers "
    "to resume it.",
    "Kado cannot be reached or refuses Tomo's key: Tomo says so, writes nothing and keeps the draft.",
    "Tomo Hashi refuses a replacement whose section changed after Tomo read it: it writes nothing to the "
    "note and names the note and the heading.",
]


@pytest.mark.parametrize("sentence", GUIDE_REFUSALS, ids=lambda s: s[:40])
def test_guide_names_every_refusal(sentence):
    _pinned(GUIDE, "What Tomo refuses", sentence)


def test_guide_names_the_templater_limit():
    """ADR-6: Templater syntax is refused, never escaped."""
    _pinned(GUIDE, "What Tomo refuses", "Templater syntax cannot be amended into a note, the same limit as `/note`.")


GUIDE_APPROVAL = [
    "You answer Deliver, Change something or Abort.",
    "- **Change something** shows the whole revised section again before asking again.",
    "- **Abort** discards the draft; nothing reaches the inbox or the vault.",
    "If you cannot see the draft, say \"show me the draft\" and Tomo prints it as text.",
    "After delivery Tomo names both inbox files, the note and the heading.",
]


@pytest.mark.parametrize("sentence", GUIDE_APPROVAL, ids=lambda s: s[:30])
def test_guide_describes_the_approval(sentence):
    """F3-AC4, F3-AC5, F6-AC5, F4-AC7 in the user's words."""
    _pinned(GUIDE, "The draft and your approval", sentence)


GUIDE_DISCARD = [
    "Before you apply it, delete the instruction set and its readable instructions file from the inbox; "
    "the note has not changed.",
    "After you applied it, the change is in the note: take the added text out by hand, and for a replacement "
    "restore the old text from Obsidian's File recovery or your backup, because the set holds no copy of it.",
]


@pytest.mark.parametrize("sentence", GUIDE_DISCARD, ids=["before-apply", "after-apply"])
def test_guide_says_how_to_discard_a_delivered_set(sentence):
    _pinned(GUIDE, "Discard a delivered set", sentence)


def test_guide_and_release_note_say_update_hashi_first():
    """F5-AC5, ADR-3: the guide, and the release note in setup.md's update section."""
    _pinned(GUIDE, "Before you start", "Update Tomo Hashi to 0.36.0 first: when your section changed in the meantime, "
                                       "that version lets you decide in Hashi, while an older one can only refuse "
                                       "the change.")
    _pinned(SETUP, "Updating an Instance", "Apply the instruction sets that are waiting, then update Tomo Hashi to "
                                           "0.36.0, then Tomo; the [release notes](release-notes.md) say why.")
    for executor_word in ("wire v5", "v5 set"):
        assert executor_word not in _flat(_text(SETUP)), f"setup.md names {executor_word!r}"


def test_setup_recommends_an_inbox_only_write_key():
    """ADR-8: no hook blocks kado-write; the key's write scope is the guard."""
    _pinned(SETUP, None, "Give Tomo's Kado key write access to your inbox folder only: Tomo writes nothing "
                         "outside the inbox, and every change to a note elsewhere is applied by Tomo Hashi "
                         "after you approve it.")
    _assert_once(_section(_text(GUIDE), "Before you start"), "(../setup.md#4-kado-connection)", "guide")


PRIVACY_AMEND = [
    ("What vault content reaches the LLM", "During **`/amend`** — when you ask Tomo to change a section of a note "
                                           "you already filed:"),
    ("What vault content reaches the LLM", "- **The section you name** — with its subsections, plus the heading just "
                                           "before it and the heading just after it with the text under each, read "
                                           "through Kado so the model can draft the change in context."),
    ("What vault content reaches the LLM", "It is never the frontmatter or the rest of the note."),
    ("What vault content reaches the LLM", "A script reads the whole note to check it and to fingerprint the "
                                           "section; the rest of its text is not handed to the model."),
    ("What vault content reaches the LLM", "- **The note's headings** — when the heading you named is missing or "
                                           "appears more than once, the note's headings (with their level) reach "
                                           "the model so you can pick one."),
    ("What vault content reaches the LLM", "- **Your new text and the view** — the text you ask for, and the view "
                                           "of the section as it will read after the change."),
    ("Where read content rests", "The same holds for the section an `/amend` run read and the text it drafted."),
    ("Where read content rests", "An `/amend` run keeps its draft in `tomo-tmp/amend/`: the section it read with "
                                 "the text around it, your new text, the view, and while a delivery is under way "
                                 "the texts that delivery writes, but never a copy of the whole note."),
    ("Where read content rests", "Tomo deletes the draft once it is delivered, and when you abort or drop it."),
    ("Where read content rests", "A run that stops before the delivery is complete keeps the draft until the next "
                                 "`/amend` offers to resume or drop it: an interrupted session, a failed step, or a "
                                 "Kado or script error."),
    ("Where read content rests", "A delivery that stopped because the note changed, could not be read again or a "
                                 "file of that name was already in the inbox keeps the draft until you answer Tomo's "
                                 "question about it; your answer then drops it, delivers it under a new name or keeps "
                                 "it for the next `/amend`."),
    ("Where read content rests", "If the session ends before you answer, the draft waits for the next `/amend`, "
                                 "which asks whether to resume or drop it."),
    ("Where read content rests", "A draft whose state could not be read is dropped without asking."),
    ("Where read content rests", "An `/amend` instruction set and its readable file hold your new text, the note's "
                                 "path and the heading, never the old text; for a replacement the instruction set "
                                 "(`.json`) also holds a fingerprint of the old section, the readable file does not."),
]


@pytest.mark.parametrize("heading, sentence", PRIVACY_AMEND, ids=lambda v: v[:30])
def test_privacy_names_what_amend_sends_and_where_it_rests(heading, sentence):
    """F7-AC2."""
    _pinned(PRIVACY, heading, sentence)


def test_privacy_no_longer_keeps_an_answered_stop_until_the_next_amend():
    """The skill asks at a changed, unreadable or exists stop; the answer, not the next /amend, decides."""
    stale = ("or a delivery that stopped because the note changed, could not be read again, a file of that name was "
             "already in the inbox or a step failed.")
    assert _flat(stale) not in _flat(_text(PRIVACY))


EXISTING_HASHI_LINES = [
    (README, "Part of MiYo", "Tomo writes instruction sets in wire v5, which needs Tomo Hashi 0.36.0 or later; "
                             "an older Hashi refuses sets that carry the new checks, so update Tomo Hashi first."),
    (CONTRACT, "Schema and version evolution", "Hashi 0.36.0 and later execute v3, v4 and v5 sets."),
    (CONTRACT, "Schema and version evolution", "Update Tomo Hashi to 0.36.0 first, then Tomo."),
]


@pytest.mark.parametrize("path, heading, sentence", EXISTING_HASHI_LINES, ids=["readme", "contract", "contract-order"])
def test_existing_hashi_version_lines(path, heading, sentence):
    _pinned(path, heading, sentence)


def test_changelog_v5_row_carries_the_release_note():
    rows = [line for line in _section(_text(CHANGELOG), "History").splitlines()
            if line.startswith("|") and '`"4"` → `"5"`' in line]
    assert len(rows) == 1, f"{len(rows)} History rows move 4 -> 5"
    _assert_once(rows[0], "Hashi 0.35.0 and later execute v3, v4 and v5 sets; older Hashi releases refuse v5 sets "
                          "with a version message, so update Tomo Hashi first, then Tomo.", "CHANGELOG v5 row")
