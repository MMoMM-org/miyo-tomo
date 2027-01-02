# WHY: tomo-note-view (mod)

> Rationale for `tomo/dot_claude/skills/tomo-note-view/`, a Claude Code mod
> (function-hooks plugin), not a skill: it has no `SKILL.md`.
> Spec 044 (issue #169) ADR-9, PRD/SDD F4-AC5, SDD "Draft view pane"; answers
> issue #182 ("Look if Claude Mods could be useful").
> Spec 051 (issue #299) adds the `/amend` view (see "Why the Amend View").
> Spec 053 (issue #300) adds the `/connect` view (see "Why the Connect View").
> Producers of the files it draws:
> [amend-instructions.py](../../scripts/amend-instructions.md)
> (`tomo-tmp/amend/view.md`),
> [note-instructions.py](../../scripts/note-instructions.md)
> (`tomo-tmp/note/view.md`) and
> [connect-instructions.py](../../scripts/connect-instructions.md)
> (`tomo-tmp/connect/view.md`).
> Version: 0.3.0 (`dot_claude-plugin/plugin.json` `version` and the
> `// version:` line of `hooks/register.tsx` move together).

## Why a Mod

WHY: `/note` must show the full staged draft before the approval question
(Deliver / Change something / Abort). Every way of showing it through the
model failed or fell short live:

- Printed text before the dialog: the model wrote it into thinking and called
  `AskUserQuestion` with no visible text (sessions 2e8fb1d3, 23125562), even
  under STRICT.
- The dialog's `preview` (note-from-template 0.2.11): the model fills it fully
  (session 8a8f3e67), but the terminal box cuts a long draft ("preview cannot be
  shown in full").

A mod is code the engine runs, not text the model may skip. It reads the file
`note-instructions.py stage` writes (`tomo-tmp/note/view.md`) and opens a side
pane with it when the approval `AskUserQuestion` is called, so what the user
sees no longer depends on the model. The 0.2.11 preview and "show me the draft"
stay as the fallback, so the skill is unchanged.

## Rejected Options

- Longer or split preview: the preview box is the terminal's; its size is not
  ours to set.
- Drawing at the `AskUserQuestion` render site: a mod may draw there, but the
  terminal allows only 12 rows around the question dialog and refuses a
  `Markdown` element there; a draft does not fit.
- A hook `systemMessage`: capped at about 10,000 characters and how a host
  shows it is not documented; no scrolling.
- The IDE bridge (Hashi Tomo Context): it offers the model no `openFile`, and
  the draft is in `tomo-tmp/`, not in the vault, so Obsidian cannot open it.
- Ctrl+O on the transcript or `! cat tomo-tmp/note/<stem>/note.md`: both need
  the user to know and act; the point is that the draft is just there.

## Why view.md and Not note.md

The pane needs the header (template, final name, inbox name, source deleted)
as well as the note, and needs one fixed path. `stage` writes both into one
file and removes it whenever no approval is due (see the script's WHY doc), so
the mod only checks one path and never decides which draft is current.

## Why These Hooks

- `tool.call` on `AskUserQuestion`: the approval question is an
  `AskUserQuestion` call; opening the pane before `next(e)` puts it up while
  the dialog waits. It opens only for the approval dialog: a `view.md` left by
  an abandoned `/note` session would otherwise open the pane at any later,
  unrelated question (`/inbox`, the glob setup, the process offer). The
  approval dialog is recognised by either of two signals:
  - an option label contains `deliver`, case-insensitively (the step 6 options
    `1 Deliver` or `Deliver`);
  - an option's `preview` contains the note's title as `view.md` holds it.
    The skill asks in the user's language (live session 8a8f3e67 asked in
    German), so a label may be `Abliefern`; but the 0.2.11 approval puts the
    full `note.md` into every option's preview, so the title is there in any
    language. The title is the frontmatter `title:` value inside the fence
    (quotes removed), else the first `# ` heading inside the fence; a
    candidate shorter than three characters is not used. No word list per
    language: the signal comes from the draft itself.
  When `view.md` is absent an open pane is closed at any question.
- `tool.call` on `Bash`, after the call: `stage`, `deliver` and `drop` run
  through Bash; re-reading `view.md` then keeps an open pane current and closes
  it once the file is gone (delivered or dropped).
- `/note-draft`: the user can open the pane at any time; it is also the one
  way to get it placed on a narrow terminal (below).
- `$.state` holds the text, not a module variable: a hot reload drops module
  variables, and a state write redraws the pane.
- Control characters other than tab and newline are removed before drawing:
  the `Markdown` element refuses them, and a refused tree draws nothing.
- When `$.ui.open` answers `isPlaced: false`, `$.ui.log` names the reason and
  `/note-draft`, so a missing pane is explained on screen.

## Why the Width Rule Matters

An open the mod makes on its own (the `AskUserQuestion` call is the model's, so
it is not the person's input) is placed only from 144 terminal columns, or
from 110 once the person opened the pane with `/note-draft` in this or an
earlier session and has not closed it by hand; below that it waits undrawn.
An open that answers the person's command is placed at any width: docked
beside the transcript in fullscreen from 110 columns, else inline above the
prompt (a third of the rows by default); arrows scroll it when it has focus.
So on a normal-width terminal the user runs `/note-draft` once, and from then
on the pane appears by itself.

## Why It Ships as a Skills-Folder Plugin

Claude Code auto-loads a plugin folder from the project's
`.claude/skills/<name>` (plugin-authoring reference), and the instance root is
the project in the container, so no `--plugin-dir`, settings entry or
marketplace is needed. The source tree stores the manifest folder as
`dot_claude-plugin/` (hidden source paths trigger sandbox prompts and break git
operations, as for `dot_claude/`); `install-tomo.sh` renames it to
`.claude-plugin/` after its recursive skill copy, and `update-tomo.sh` maps the
leading `dot_claude-plugin/` when it syncs skill support files bytewise (a JSON
or TSX file cannot carry a `# version:` header, so the version gate does not
apply). `.claude-plugin/types/`, which the engine writes beside a loaded mod,
is gitignored, never copied and never compared.

## Why the Amend View (Spec 051)

WHY: `/amend` asks for approval of a change to a filed note the same way `/note`
asks for a new note (Deliver / Change something / Abort), and its view has the
same problem: a terminal preview cuts a long section. `amend-instructions.py
stage` writes `tomo-tmp/amend/view.md` through `lib/amend_set.render_view` (a
first line `Target: … · Heading: … · Placement: … · Inbox files: …`, then a
`diff` fence), and the mod draws it as it draws `/note`'s view.

- `VIEW_PATHS` lists `tomo-tmp/amend/view.md`, then `tomo-tmp/note/view.md`,
  then `tomo-tmp/connect/view.md`; only the first existing file is shown. The one-fixed-path rule above holds
  per workflow: the mod still never decides which draft of one workflow is
  current.
- The three views never coexist: every subcommand of `note-instructions.py`,
  `amend-instructions.py` and `connect-instructions.py` that removes its own
  view also removes the other two (`lib/amend_meta.remove_view`), so a view left
  by an interrupted `/amend`, `/note` or `/connect` never wins over the next
  run's draft; the order in `VIEW_PATHS` is only a fallback order. This was needed because a session may
  end while an `/amend` draft waits for approval (PRD secondary journey 4,
  interrupted delivery), which would otherwise leave a stale view beside the
  next `/note` draft.
- The pane title follows the view shown: "Amend draft", "Note draft" or
  "Connect list". It
  follows after a Bash refresh too: when an open pane's title differs from the
  view now shown (an amend view appeared or went away), the pane is reopened
  with the new title instead of only redrawing its text. The pane id stays
  `note-draft` and the state shape stays `view-1`, so an open pane and the
  engine-written `types/` carry over unchanged.
- The approval dialog is recognised by the shared `deliver` label signal or by
  a mark of the view shown in an option's `preview`. The amend marks are the
  target and the heading from the view's first line: an amend view has no
  frontmatter title or `# ` heading of a new note, and the skill asks in the
  user's language, so the signal comes from the draft itself and works in any
  language (`Abliefern` as well as `Deliver`). The `/note` mark stays its title
  or first heading. Only the winning view's marks count, so a leftover `/note`
  title cannot open the amend pane; a mark shorter than three characters
  (`MIN_TITLE`) is not used.
- The mod never changes the question: the call reaches the engine unchanged,
  pane or not. The skill keeps the view in every option's preview, so without
  the pane (a narrow terminal, `claude -p`, an eval run) the approval still
  shows it; "show me the draft" in plain text stays the fallback.
- `/note-draft` keeps its name and opens whichever view `VIEW_PATHS` finds
  first; its description reads "Show the staged /amend, /note or /connect
  draft in a side pane".
- The mod has no `package.json` and no npm test: its tests run through
  `claude plugin test` on an installed-layout copy, wrapped by
  `tests/test_tomo_note_view_mod.py`.

## Why the Connect View (Spec 053)

WHY: `/connect` asks for one approval of a whole list (parent, entry in the
MOC, related notes, tags), and the full list must be visible beside the question
(PRD F7-AC2). A terminal preview cuts a list of ten items as it cuts a long note.
`connect-instructions.py` writes `tomo-tmp/connect/view.md` through
`lib/connect_set.render_view`, and the mod draws it like the other two.

- The approval dialog is recognised as for `/note` and `/amend`: by the
  `deliver` label, or by a mark of the view in an option's `preview`.
- The mark is the path of the note, from the view's first line
  (``Note: `<path>` · MOC: `<path>` ``; the MOC part is missing when no item has
  one). The MOC is not a mark: a question about the MOC could name it before the
  list is up for approval, and many notes share one MOC.
- The path stands in a code span whose delimiter grows with the backticks in the
  path and which may be padded with a space (`lib/render_helpers.code_span`). The
  regex in `connectMarks` reads both forms, so the mark is the bare path.
  `tests/test_tomo_note_view_mod.py` matches that regex against the header the
  script writes.
- It is the last entry of `VIEW_PATHS`, so the order of the other two is as it
  was.
- The title is "Connect list", not "draft": the user approves a list of changes,
  and no new text is written.

## Limits

- Mods do not run under `claude -p` or in `claude plugin eval`; the eval case
  never sees the pane, and the model-side fallback is what it grades.
- The mod API is early access and moves between releases; `claude plugin
  validate` and `claude plugin test` on an installed-layout copy are the check.
- Hashi's session view draws whatever its host supports; without pane support
  the fallback stands.

## Revisit When

- The terminal preview stops truncating, or the dialog render site takes
  Markdown and more rows: the pane may then be redundant.
- The width floor for unasked panes changes, or a hook-opened pane counts as
  asked.
- Hashi's session view draws mod panes, or the IDE bridge gains an `openFile`
  the model can call.
