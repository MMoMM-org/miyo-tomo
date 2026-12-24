# WHY: note-amend (skill)

> Rationale for `tomo/dot_claude/skills/note-amend/SKILL.md`.
> Spec 051 (issue #299, `docs/XDD/specs/051-note-amend/`). ADR numbers refer to its `solution.md`, not to
> spec 044's.
> Entry point: [amend](../commands/amend.md). The CLI the skill calls: [amend-instructions](../../scripts/amend-instructions.md)
> (output contract, exit codes, frozen, `--restem`). The pane beside the approval question:
> [tomo-note-view](tomo-note-view.md). Sibling flow: [note-from-template](note-from-template.md).

## Why the Model Writes Only draft.md and Scripts Do the Rest (ADR-1)

WHY: The skill calls only `amend-instructions.py` (`drafts`, `new`, `stage`, `deliver`, `drop`) and writes one file
itself: `draft.md`, the new text. Every Kado read, every check and every JSON the user's inbox receives is built by the
script. #300's session showed the failure this prevents: a hand-built instruction set, written in the conversation,
that no script had checked. The script keeps the target's section with its neighbours in the stage and no full copy
of the note at rest (privacy). It is its own script with its own stage root `tomo-tmp/amend/`, so `/note` stays
untouched (owner decision): `/note`'s stage metadata needs template fields and its session lists every folder under
`tomo-tmp/note/`.

## Why /amend Runs in the Main Session, Not as a Subagent

WHY: The skill asks the user for missing parts, for resume or drop and for approval, with plain text and
`AskUserQuestion`. A dispatched subagent cannot ask the user and cannot use the Agent tool (Anthropic platform
constraint), so the command shim loads the skill in the session the user types in and no step dispatches a subagent.
Revisit if the platform lets subagents ask the user.

## Why Kept Drafts Come First

WHY: A failed or interrupted delivery keeps its stage (F6-AC1), and only the user can decide what happens to it. So the
skill runs `drafts` before anything else in every run and offers to resume or drop each kept draft, named by target,
heading and time (F6-AC2). A new amend started past a kept draft would leave it orphaned in `tomo-tmp/amend/`, and a
frozen one may already have a file in the inbox; `drop` names any landed file so the user can delete it (F6-AC4).

## Why Questions Follow /note's Print-Before-Ask Principle

WHY: The model treats its own tool result as shown to the user; it is not, because the Claude Code UI collapses tool
results. `/note` proved this live: content printed "before" an `AskUserQuestion` call ended up in thinking only, and
the user approved a draft they never saw (history in [note-from-template](note-from-template.md), sections "Why
Questions About a Draft or a List Are Plain Text" and "Why the Content Goes Into the Dialog's Preview"). `/amend`
follows the same principle rather than re-learning it:

- Content, lists and free-text questions (a missing target, heading or kind, a heading list, the draft itself when
  no dialog is open) go in plain text: the message the model writes is the one the user reads.
- A choice with fixed options (resume or drop of a kept draft, Deliver / Change something / Abort) may be a dialog,
  but then the content it refers to goes into the `preview` of every option.
- When the user says they cannot see the content, or no dialog is available, the question falls back to plain text.

The skill decides the exact form per question; this page records only the principle.

## Why the Target Path Is Checked Before `new`

WHY: `new` answers exit 2 with no JSON for a target that is not a vault `.md` path (absolute, hidden, `..`, another
extension): that is a usage error, not a refusal the skill could branch on. So the skill builds the vault path from
the user's words and checks it before calling `new`. A target inside the inbox comes back as `in-inbox`: inbox notes
are changed through `/inbox` or `/note`, and nothing is read or written (F1-AC4).

## Why Placement Is Said in Words

WHY: The CLI takes `--placement inside|before`; the user never sees those values. `inside` is said as "at the end of
the section" and `before` as "above the heading", in the user's language, and `inside` is the default when the user
names none (F3-AC1). "Directly below the heading line" is not offered: it is a Won't-Have of this spec. A replace has
no placement; it says that subsections under the heading are replaced too.

## Why the Approval Carries the View in Every Preview

WHY: The user approves exactly what Hashi will apply, so they must see the heading, the text around the new block and
the new block marked as new (F3-AC2, F3-AC3). `stage` writes that as `tomo-tmp/amend/view.md`. The approval offers
Deliver, Change something and Abort with the view in the preview of every option (F3-AC4), because a dialog without
its content failed live in `/note`. The tomo-note-view mod also opens the view in a side pane, since a terminal
preview box cuts a long draft; the pane is code, so it does not depend on the model. "show me the draft" stays the
fallback, answered in plain text.

## Why a Revision Shows the Full Section Again

WHY: After Change something, the skill rewrites `draft.md`, runs `stage` again and shows the full section again, never
only the changed lines (F3-AC5). A partial view would let the user approve a section they have not read as a whole,
and `stage` rewrites `view.md` on every pass, so the full view is what is current.

## Why Templater Syntax Is Refused, Never Escaped (ADR-6)

WHY: `stage` refuses new text that contains `<%`, and `new` refuses a heading that contains it (`anchor-templater`).
The readable file is a new inbox `.md` that Templater may process on creation. Escaping only the readable file would
make the view and the JSON disagree; escaping the JSON would change the text the user approved. So Templater syntax is
never escaped and cannot be amended into a note: the same limit as `/note`. The skill names the limit and asks for
text without it.

## Why a Section With a Tomo Marker Goes to /review (ADR-7)

WHY: `new` answers `marked-section` for a heading whose section holds a `%% tomo-`, `%% tomo:` or `%% /tomo:` line,
for insert and replace alike, and the skill points the user to `/review`. A replace would delete `/review`'s marker;
an insert would be wiped by `/review`'s next `replace_section` of that section. A marker line inside a code fence
counts too, deliberately conservative.

## Why Replace Unavailable Offers an Insert (ADR-5)

WHY: Replacing needs the section fingerprint on the wire. Tomo's own instruction schema copy decides whether the wire
carries it; there is no Hashi detection at runtime. When it does not, `new --kind replace` answers
`replace-unavailable`, and the skill says replacing is not available yet and offers to add instead, delivering no
replacement (F5-AC4).

## Why the Skill Has No kado-write Tool (ADR-8)

WHY: `/amend` never writes the target note; Hashi applies every change after the user reviewed the set. So the
skill's `allowed-tools` are Read, Bash and AskUserQuestion, with no `kado-write`. A PreToolUse hook that blocks
`kado-write` outside the inbox would live in `settings.json`, which is eval-gated (CON-3), so there is none. The setup
docs recommend an inbox-only write scope for Tomo's Kado key instead. The remaining risk, a session where no skill
fires writing a filed note directly through Kado, predates this spec and is an OPEN backlog entry.

## Why Each Refusal and Stop Is Answered This Way

WHY: Each answer of the CLI has one reply, so the user always learns what to do next. The output contract is on the
[amend-instructions](../../scripts/amend-instructions.md) page; this is why the replies are worded as they are:

- `unreadable`: the note may not exist or the Kado key may lack read access, never "does not exist" (F2-AC2): Kado
  gives the same answer for a missing note and a denied one.
- `anchor-missing`: list the note's `headings` to choose from (F2-AC3); `anchor-duplicate`: list each occurrence with
  its level and never pick one (F2-AC4), because Hashi would fail an anchor more than one heading carries.
- `changed`: the note changed since the draft, nothing was written; offer to draft again from the current note
  (F4-AC5). When `frozen`, a file may already be in the inbox, so only drop is offered, naming the landed file.
- `exists`: a file of that name is in the inbox; offer rename (`--restem`) or abort (F4-AC6). When `frozen`, only drop.
- `failed step`: the draft is kept and the reply names the step that failed (F6-AC1), so a later run resumes.

## Why the User's Language Is Kept and Headings Stay Verbatim

WHY: The skill asks and drafts in the language the user writes in (F3-AC9). The note's headings stay verbatim,
untranslated: Hashi resolves the anchor by its exact text, so a translated or re-cased heading would not be found.

## Why the Delivery Report Names Both Files and the Next Step

WHY: After `delivered` the skill names both inbox files (the instruction set and its readable file), the target note,
the heading and that the next step is to review and apply the set in Hashi (F4-AC7). Nothing has changed in the note
yet; without that line a user would look at the note and think the amend failed.

## Why the Description Triggers on Plain Words and Names Its Boundaries

WHY: The user should not need a command (F1-AC2): the description fires on plain words about adding to or changing a
named existing note, as well as on `/amend`. It names what it is not, because those requests sound alike and each has
its own path: a new note from a template (`/note`), inbox notes (`inbox-author`, inbox docs), `/review` sections,
templates and frontmatter.

## Why /amend Is Not in the Eval Gate (CON-3)

WHY: No eval-gated file is touched (CON-3): not `settings.json`, not `inbox.md`, not the conductors. The skill's
script calls run under the existing `Bash(python3 scripts/*.py*)` permission, so no settings entry is needed, and the
skill's own checks are prose pins and the CLI's tests.
