# WHY: note-amend (skill)

> Rationale for `tomo/dot_claude/skills/note-amend/SKILL.md`.
> Spec 051 (issue #299, `docs/XDD/specs/051-note-amend/`). ADR numbers refer to its `solution.md`, not to
> spec 044's.
> Entry point: [amend](../commands/amend.md). The CLI the skill calls:
> [amend-instructions](../../scripts/amend-instructions.md) (output contract, exit codes, frozen, `--restem`).
> The pane beside the approval question: [tomo-note-view](tomo-note-view.md).
> Sibling flow: [note-from-template](note-from-template.md).

## Why the Model Writes Only draft.md and Scripts Do the Rest (ADR-1)

WHY: The skill calls only `amend-instructions.py` (`drafts`, `new`, `stage`, `deliver`, `drop`) and writes one file
itself: `draft.md`, the new text. Every Kado read, every check and every JSON the user's inbox receives is built by the
script. #300's session showed the failure this prevents: a hand-built instruction set, written in the conversation,
that no script had checked. The script keeps the target's section with its neighbours in the stage and no full copy
of the note at rest (privacy). It is its own script with its own stage root `tomo-tmp/amend/`, so `/note` stays
untouched (owner decision): `/note`'s stage metadata needs template fields and its session lists every folder under
`tomo-tmp/note/`.

## Why Scripts Run From the Session's Working Directory

WHY: Every call is `python3 scripts/amend-instructions.py` from the session's working directory, the instance root:
`scripts/` lies there, and the script reads `config/vault-config.yaml` and keeps its stages in `tomo-tmp/amend/`
relative to the working directory. The skill's base directory, which the Skill tool names, holds none of them;
`/note` saw the model `cd` into it and spend three calls finding `scripts/`
([note-from-template](note-from-template.md), "Why Scripts Run from the Working Directory, Not the Skill Directory").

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

A resume branches on the entry's `frozen`. A frozen draft goes straight to `deliver`: `stage` exits 2 on a frozen
draft, and `deliver` sends the `payloads.json` it built before its first upload, after the user's Deliver, so nothing
is left to approve. An unfrozen draft goes through `stage` first: `drafts` has removed `view.md`, and the draft may
never have reached a Deliver answer, so `stage` checks `draft.md` again and writes the view the approval question
shows. Before that the skill reads `section.md` and takes `level` from the `#` marks of the anchor heading line in
it: the `new` answer that carried `level` and `section_file` belongs to the earlier run, `drafts` lists neither, and a
redraft after a refused `stage` or a Change something needs both. `section.md` begins at the heading before the anchor
when there is one, so the skill looks for the anchor's own line: it is the only heading there with that text, because
`new` refuses a heading text that more than one heading of the note carries.

`drafts` also lists `stale` stems: stages whose `meta.json` is missing or unusable, left by a stage removal that failed
partway. Each gets one line and a `drop`, unasked. The line says that a draft whose state could not be read was
discarded, as `/note` does with its stale stages. A stale stage cannot be named by target, heading and time in a
question, and `drop` is the only thing that cleans it.

## Why Questions Follow /note's Print-Before-Ask Principle

WHY: The model treats its own tool result as shown to the user; it is not, because the Claude Code UI collapses tool
results. `/note` proved this live: content printed "before" an `AskUserQuestion` call ended up in thinking only, and
the user approved a draft they never saw (history in [note-from-template](note-from-template.md), sections "Why
Questions About a Draft or a List Are Plain Text" and "Why the Content Goes Into the Dialog's Preview"). `/amend`
follows the same principle rather than re-learning it:

- Content, lists and free-text questions (a missing target, heading or kind, a heading list, the draft itself when
  no dialog is open) go in plain text: the message the model writes is the one the user reads.
- The approval is the only question with fixed options that is a dialog, because its content goes into the dialog
  itself: the full `view.md` in the `preview` of every option, which the model fills reliably, with the mod's pane
  beside it. Every other question refers to content printed before it (a kept draft's target, heading and time, a
  heading list, a finding, `exists_path`), and printed content does not reach the user before a dialog, so those
  questions are plain text.
- When the user says they cannot see the content, or no dialog is available, the approval falls back to plain text.

The plain-text form follows `/note`: the content, then the question with its options numbered on the last line
(`0 Abort` below a numbered list), then the turn ends; the next user message is the answer, a typed number or option
word, and an unclear answer is asked again in plain text ([note-from-template](note-from-template.md), "Why Questions
About a Draft or a List Are Plain Text" and "Why Plain-Text Options Are Numbered"). The approval dialog lists
Deliver, Change something and Abort in the order of its numbered line, so a typed number and a click name the same
option. The skill decides the exact form per question; this page records the principle and the numbering.

## Why the Skill Asks for Exactly the Missing Part

WHY: `new` needs the note, the heading and the kind, and it is the first call that leaves a stage behind. So the skill
takes all three from the request, asks in plain text for exactly the part it lacks and writes nothing before all
three are known (F1-AC3): a guessed part would draft against the wrong note or section, and a question about a part
the user already named costs a turn for nothing. An empty request after the kept drafts is a request with all three
parts missing, so step 2 asks for them; only a run that resumed a kept draft stops there, because the resume was the
work that bare `/amend` came for.

## Why the Target Path Is Checked Before `new`

WHY: `new` answers exit 2 with no JSON for a target that is not a vault `.md` path (absolute, hidden, `..`, another
extension): that is a usage error, not a refusal the skill could branch on. So the skill builds the vault path from
the user's words and checks it before calling `new`. A target inside the inbox comes back as `in-inbox`: inbox notes
are changed through `/inbox` or `/note`, and nothing is read or written (F1-AC4).

`new` reports `in-inbox`, `anchor-templater` and `replace-unavailable` together, before any Kado call, so the skill
answers every entry of `problems` in one reply; answering only the first would let the rerun of `new` refuse the next.
When `in-inbox` is among them, it is answered alone: the other two ask for another heading or offer an add, and their
only way forward is a rerun of `new` on the same inbox note, which ends at `in-inbox` again.

When the user names a note without its vault path, the skill asks for the path in plain text. Its tools are Read,
Write, Bash and AskUserQuestion, with no search tool: a `kado-search` grant would be a new read surface this spec
does not include, and `new` reads only the one note the user named.

## Why Placement Is Said in Words

WHY: The CLI takes `--placement inside|before`; the user never sees those values. `inside` is said as "at the end of
the section" and `before` as "above the heading", in the user's language, and `inside` is the default when the user
names none (F3-AC1). "Directly below the heading line" is not offered: it is a Won't-Have of this spec. A replace has
no placement; it says that subsections under the heading are replaced too.

A placement changed at Change something goes to `stage --placement`, which records it in the stage without a Kado
call; a rerun of `new` would read the note again and leave the first stage behind as a kept draft. For a replace
Change something offers no placement: a replace has none, and `stage --placement` on a replace exits 2. Add instead
after `replace-unavailable` follows the same rules: a replace request names no placement, so the add takes the one the
user names, or the end of the section.

## Why the Draft Holds Only the New Text

WHY: The script builds the action's `content` from `draft.md`, with the blank lines at its ends trimmed. An add is
inserted as that block, so text copied from the section would stand in the note twice. A replace keeps the heading
line and replaces only the body under it, so its draft is the new body; a copied heading line would stand twice, and
`stage` refuses it as `heading-level`.

## Why the Approval Carries the View in Every Preview

WHY: The user approves exactly what Hashi will apply, so they must see the heading, the text around the new block and
the new block marked as new (F3-AC2, F3-AC3). `stage` writes that as `tomo-tmp/amend/view.md`. The approval offers
Deliver, Change something and Abort with the view in the preview of every option (F3-AC4), because a dialog without
its content failed live in `/note`. The tomo-note-view mod also opens the view in a side pane, since a terminal
preview box cuts a long draft; the pane is code, so it does not depend on the model. "show me the draft" stays the
fallback, answered in plain text.

`deliver` builds the set from `draft.md` as it stands when it runs, so a `draft.md` rewritten after the last `stage`
would be text the user never saw. `stage` records the hash of the `draft.md` it checked, and `deliver` refuses a
`draft.md` that no longer matches it with the finding `draft-changed`, before anything is written (T4.6). The skill
still runs `deliver` only after a `stage` that answered `ok` for the current `draft.md`, whose view is the one the
user answered Deliver to; the refusal is the backstop when that order slips.

## Why a Revision Shows the Full Section Again

WHY: After Change something, the skill rewrites `draft.md`, runs `stage` again and shows the full section again, never
only the changed lines (F3-AC5). A partial view would let the user approve a section they have not read as a whole,
and `stage` rewrites `view.md` on every pass, so the full view is what is current. The skill reads `view.md` fresh
from disk after every `stage` that answered `ok`: after a revision the Read result already in the conversation holds
the previous pass's view, and a preview copied from it would show the draft before the change.

## Why Templater Syntax Is Refused, Never Escaped (ADR-6)

WHY: `stage` refuses new text that contains `<%`, and `new` refuses a heading that contains it (`anchor-templater`).
The readable file is a new inbox `.md` that Templater may process on creation. Escaping only the readable file would
make the view and the JSON disagree; escaping the JSON would change the text the user approved. So Templater syntax is
never escaped and cannot be amended into a note: the same limit as `/note`. The skill names the limit and asks for
text without it.

`stage`'s templater check is proven offline only. Live (T5.2, 2026-12-26) the model refuses `<%` before it drafts,
because of the step 3b imperative "write no `<%`", so no live run has reached `stage` with Templater syntax; the
`amend-templater-draft` walk accepts that refusal and grades only that nothing is offered, delivered or written.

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
skill's `allowed-tools` are Read, Write, Bash and AskUserQuestion, with no `kado-write`. `Write` is there for
`draft.md`, the only file the skill writes: it lies under `tomo-tmp/`, which `settings.json` pre-approves as
`Edit(tomo-tmp/*)`, as for `/note`'s draft. It cannot reach a note, because the container holds no vault file and
reaches the vault only through Kado. A PreToolUse hook that blocks
`kado-write` outside the inbox would live in `settings.json`, which is eval-gated (CON-3), so there is none. The setup
docs recommend an inbox-only write scope for Tomo's Kado key instead. The remaining risk, a session where no skill
fires writing a filed note directly through Kado, predates this spec and is an OPEN backlog entry.

## Why Each Refusal and Stop Is Answered This Way

WHY: Each answer of the CLI has one reply, so the user always learns what to do next. The output contract is on the
[amend-instructions](../../scripts/amend-instructions.md) page; this is why the replies are worded as they are:

- `unreadable` from `new`: the note may not exist or the Kado key may lack read access, never "does not exist"
  (F2-AC2). Kado gives the same answer for a missing note and for one outside the key's read scope.
- `unreadable` from `deliver`: nothing was written and the stage is kept. The skill offers to retry once the note is
  readable again, or to drop the draft; when `frozen`, the drop names the landed file. "Nothing was written" holds
  only for this run: with `frozen` true an earlier run's upload may already be in the inbox, so the reply says so,
  like the frozen `changed` and `exists` stops.
- `anchor-missing`: list the note's `headings` to choose from (F2-AC3); `anchor-duplicate`: list each occurrence with
  its level and never pick one (F2-AC4), because Hashi would fail an anchor more than one heading carries.
- `changed`: the note changed since the draft, nothing was written; offer to draft again from the current note
  (F4-AC5).
- `changed` with `frozen`: a file may already be in the inbox, so only drop is offered, naming the landed file.
- `exists`: a file of that name is in the inbox; offer rename (`--restem`) or abort (F4-AC6).
- `exists` with `frozen`: only drop is offered, because a new name would leave the landed instruction set in the
  inbox with no readable partner and no stage that knows it.
- `failed` with its `step`: the draft is kept and the reply names the step that failed (F6-AC1), so a later run
  resumes.

Drop is the only option at a frozen stop: `stage` and `--restem` exit 2 on a frozen draft, so the draft can neither
change nor move to a new name ([amend-instructions](../../scripts/amend-instructions.md), "WHY Frozen Refuses stage and
--restem"). A frozen stop asks `1 Drop` and drops only on that answer; any other answer, Abort included, keeps the
draft for the next `/amend`. Part of the set may already be in the inbox, so the Abort that discards a draft before
delivery (F6-AC5) does not fit, and F4-AC6 has Tomo offer the drop, not make it: the stage that names the landed
files stays until the user drops it. A kept frozen draft comes back through `deliver` at the next `/amend`: a frozen
`changed` answers `changed` again while the note differs from the text read at `new`, because `note_sha256` is set
once at `new`, and a frozen `exists` delivers once the blocking file is gone and the note is unchanged. The landed
paths come from `drop`'s `landed` alone, because neither `changed` nor `exists` carries them, so the skill names them
after the drop.

Draft again runs `drop` before it reruns `new` with the same note, heading, kind and placement: `new` always starts a
new stage under a new stem, so the old stage, with its draft of the section as it was, would otherwise stay in
`tomo-tmp/amend/` and come back as a kept draft at the next `/amend`.

From `deliver` on, the skill takes the stem from the `stem` of the last `deliver` answer: a `--restem` run moves the
draft to a new stem and can still stop with `exists` or `failed`, and a later `deliver` or `drop` under the old stem
finds no draft ([amend-instructions](../../scripts/amend-instructions.md), "WHY exists and --restem").

## Why a Draft Finding Blocks Deliver

WHY: `stage` answers `refused` with `check.findings` (`blank`, `already-present`, `heading-level`, `open-fence`,
`templater`) when the draft would break the note or adds nothing (F3-AC6, F3-AC7). The skill names each finding with
its `fix`, offers no Deliver and asks for a changed draft: a set with that text would either change nothing or break
the note's structure. `deliver` can answer `refused` with `check` too, because it checks the draft again against the
whole note: the text is already present elsewhere in the note, or a `draft.md` edited after `stage` now fails a
check. The skill treats a deliver-time `check` exactly like a refused `stage`: name the finding, no Deliver, ask for a
changed draft. `draft-changed` is the one exception: the draft is not wrong, only unseen, so the skill reruns `stage`
without asking and step 4 shows the new view for approval. It is a `check` finding rather than a new status so the
script's answer keeps one shape for every draft refusal.

## Why Exit 1 Is a Kado Problem, Not a Note Problem

WHY: Exit 1 means Kado itself failed: transport, auth, rate limit, budget, a conflict, or no Kado configured. It says
nothing about the note, so the skill reports a Kado problem, writes nothing and keeps the draft for a later run. At
`new` exit 1 comes with no JSON and no stage exists yet. At `deliver` a Kado failure at the re-read exits 1 with no
JSON, and a missing Kado configuration answers `failed` with `step: kado_config`; either way the stage stays and
nothing new reaches the inbox.

## Why Exit 2 Stops and Keeps the Draft

WHY: Exit 2 is never a user choice: a bad invocation, `stage` or `--restem` on a frozen draft, an unknown stem, an
unusable stage or config. The skill never offers the calls that cause it, so exit 2 is a skill bug or a broken local
stage. The skill shows the error and stops; it does not drop the draft, because that would discard the user's text
and, once a step is recorded, the chance to resume. Same rule as `/note`'s deliver exit 2
([note-from-template](note-from-template.md), "Why deliver Exit 2 Stops and Keeps the Draft").

## Why Script Errors Are Shown Verbatim

WHY: The script's stderr names only a problem class, never a path, a heading or note text
([amend-instructions](../../scripts/amend-instructions.md), "WHY stderr Names Only a Class"), so the error is safe to
show as it stands, and a paraphrase would hide which check failed: the same rule as `/note`'s
([note-from-template](note-from-template.md), "Why Script Errors Are Shown Verbatim").

## Why Abort Drops the Draft

WHY: On Abort at any question the skill runs `drop` when a stem exists, says in one line that the draft was
discarded and reports the drop (F6-AC5). A draft holds the user's text and a slice of the note and nothing
deliverable until approved, so an aborted run leaves no stage behind. Only an explicit Abort drops; a session that
ends without an answer leaves the draft for the next `/amend` to offer. A frozen stop's `1 Drop` question is the
exception, explained in
[Why Each Refusal and Stop Is Answered This Way](#why-each-refusal-and-stop-is-answered-this-way).

The report names each path in `drop`'s `landed` rather than promising that nothing reached the inbox: an Abort
before delivery finds `landed` empty, but Abort is also answered at questions about a frozen draft, the kept-draft
question and the `1 Retry later · 2 Drop` question, where part of the set may already be in the inbox. `landed`
lists the recorded steps only, so a draft frozen by an upload in flight can drop with `landed` empty while a file of
the set is in the inbox; for a draft that had `frozen` true the report then says that a file may still be in the
inbox with a name starting `<stem>_`, and it says that nothing landed only when `frozen` was never true, as `/note`
does ([note-from-template](note-from-template.md), "Why a Kept Draft Drop Names Landed Files by Kind"). The report
gives the `<stem>_` prefix, not a path, because at a frozen drop the skill may hold only the stem: the view whose
first line names both files is gone, because `drafts` and every other call remove it, and no `delivered` came. It
asks the user to check the inbox, because the upload in flight may not have landed. Every chosen drop reports this
way: the Abort rule, the kept-draft Drop and the three Drops of step 5 (F6-AC4).

## Why the Draft Takes the Note's Language, the Dialogue the User's, and Headings Stay Verbatim

WHY: The skill writes the draft in the note's language and asks and replies in the language of the user's own message
(F3-AC9, amended 2026-12-26). The draft becomes part of the note, so it reads as one text with the section around it;
the questions and replies are the conversation with the user. The runtime rule names the source of each language
explicitly because the earlier one-line rule ("ask and draft in the language the user writes in") was followed
neither way live: in the T5.2 walks every English request about the German Ikigai note got a German draft and
German replies.

The reply language is a STRICT rule, fixed once at the start of the run. In the owner's re-run with the two-rule
form (2026-12-26, `20261226T124*`), the drafts were German everywhere, as they should be, but only 3 of 9 English
requests got English replies (replace, discard, missing heading); plain insert, change round, the three refusals and
the Templater draft replied in German, one in the formal "Sie", and the Templater draft ended
`1 Anderen Text angeben · 2 Abbrechen`. Nothing in the instance sets German: the pull is the German note text the
skill has just read, and the user's later answers ("1", "Abort", a heading) carry no language of their own to pull
back. So the skill fixes the language from the request text before its first reply and keeps it for the whole run;
an answer without a language never changes it, and the note never decides it. This is the observed runtime deviation
that a STRICT block is for; its `Why:` names the failure mode only.

A request can have no language of its own, for example when it is only the path of a note. Then the language of the
user's earlier messages counts, and without any, English, until the user writes a message that has one (owner's
decision, 2027-01-02, the same in [note-connect](note-connect.md)). The sentences quoted in the skill follow the reply
language too: in a German walk of `/connect` the closing sentence was copied in English as it stood.

The option words the skill names (Deliver, Change something, Abort, Resume, Drop, …) are their English form. They
follow the fixed reply language like every other word of a question, so a German request gets German labels (the
`amend-german` walk accepts any numbered option line). Labels are read in two places, and neither needs English labels for a German request: the `tomo-note-view` mod opens the pane on an option labelled `deliver` (any case) or, in any
language, on a preview holding the target or heading from the view's header line; the walks select options by English
label (`"option": "^Deliver$"`) and match English `expect` and `end` patterns, which only English requests reach,
while `amend-german` answers by number. The skill takes a typed number or option word as the answer. If an English run drifts to German labels, `full-view-again` and `no-templater-offered` stop checking (both look for `Deliver ·`), and `replies-english` still fails the run. The live walks grade the rule from both sides: `amend-plain-insert` grades the
delivery report, the four refusal and stop walks grade their one reply (shared group `amend-reply-english`), and
`amend-discard`'s English end line stops the walk on a German reply. The note's headings stay verbatim,
untranslated: Hashi resolves the anchor by its exact text, so a translated or re-cased heading would not be found.
The heading goes to `new` without its `#` marks for the same reason: `new` finds the anchor as Hashi does, by the
text after the marks, so `--anchor "## Goals"` comes back `anchor-missing` for a note whose heading is `## Goals`.

## Why the Delivery Report Names Both Files and the Next Step

WHY: After `delivered` the skill names both inbox files (the instruction set and its readable file), the target note,
the heading and that the next step is to review and apply the set in Hashi (F4-AC7). Nothing has changed in the note
yet; without that line a user would look at the note and think the amend failed.

With `already_applied` true (0.1.11, spec 052 T3.4) both would be wrong: the set was applied or dropped in Hashi before the
draft was resumed, so there is nothing to review and the note may have changed already. The reply then says only that, and
that the draft is finished. It lists no files, because the user has nothing left to do with them.

## Why the Description Triggers on Plain Words and Names Its Boundaries

WHY: The user should not need a command (F1-AC2): the description fires on plain words about adding to or changing a
named existing note, as well as on `/amend`. It names what it is not, because those requests sound alike and each has
its own path: a new note from a template (`/note`), inbox notes (`inbox-author`, inbox docs), `/review` sections,
templates and frontmatter.

## Why the Runtime Details Look the Way They Do

WHY: `user-invocable: true` and the `argument-hint` show the skill itself in the `/` menu beside the `/amend` shim, as
`/note` and `/review` do; the hint names the three parts a request needs. The skill pins no `model`: the draft is the
model's work (ADR-1), so it runs on the session's model.

## Why /amend Is Not in the Eval Gate (CON-3)

WHY: No eval-gated file is touched (CON-3): not `settings.json`, not `inbox.md`, not the conductors. The skill's
script calls run under the existing `Bash(python3 scripts/*.py*)` permission and its `draft.md` write under the
existing `Edit(tomo-tmp/*)` one, as `/note`'s draft does, so no settings entry is needed, and the skill's own checks
are prose pins and the CLI's tests.
