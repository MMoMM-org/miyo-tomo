# WHY: note-connect (skill)

> Rationale for `tomo/dot_claude/skills/note-connect/SKILL.md` and its `reference/answers.md`.
> Spec 053 (issue #300, `docs/XDD/specs/053-note-connect/`). ADR numbers refer to its `solution.md`.
> Entry point: [connect](../commands/connect.md). The CLI the skill calls:
> [connect-instructions](../../scripts/connect-instructions.md) (answers, exit codes, frozen runs).
> The pane beside the approval question: [tomo-note-view](tomo-note-view.md).
> Sibling flow, and the origin of most dialogue rules: [note-amend](note-amend.md).

## Why the Model Only Picks (ADR-2)

WHY: The skill writes two files: `moc-names.txt`, its nominations, and `picks.json`, its choice. The script builds the
numbered list, the presets, the old and new values and the instruction set. List formats and presets kept as prose were
broken live in specs 044 and 051, and a value in the list can only be right when it is read, not written.

## Why /connect Runs in the Main Session

WHY: The flow asks which note is meant, what to do with a waiting set, and for the approval. A dispatched subagent
cannot ask the user (Anthropic platform constraint; revisit if that changes), so the command loads the skill in the
session the user types in and no step dispatches a subagent.

## Why Scripts Run From the Session's Working Directory

WHY: The script reads `config/` and keeps its runs in `tomo-tmp/connect/`, both relative to the working directory. The
skill's base directory holds neither; `/note` saw the model `cd` into it and look for `scripts/` there.

## Why Names Are Quoted as `--flag='<value>'`

WHY: Names, paths and headings come from the vault and hold spaces, apostrophes, `$` and backticks. Single quotes are
the only form in which the shell reads none of them, and `'\''` is the one way to write an apostrophe there. The `=`
keeps a value that begins with `-` from being read as an option.

## Why the Approval Is the Only Dialog

WHY: Text printed just before `AskUserQuestion` does not reach the user (seen live in `/note` and `/amend`). So the one
dialog carries its content itself, the whole `view.md` in the preview of every option (F7-AC2), and every question that
refers to printed content is plain text. A list, a path or a heading to type does not fit four options either.

## Why Hints Go Into the Question Text

WHY: Some facts are not in the view: the tag `exclude/note`, a set that could not be read, tags that were left out,
`/moc-propose` when no MOC fits, and which items changed before delivery. Printed before the dialog they would be lost
for the same reason. The skill collects them and puts them into the `question` text, the one part of the dialog besides
the preview that the user is sure to see.

## Why the Reply Language Is a STRICT Line

WHY: In the live walks of spec 051, replies followed the German note although the request was English; 3 of 9 requests
got an English reply before the strict line, 9 of 9 with it ([note-amend](note-amend.md)). `/connect` reads even more
text of the vault before its first reply. The reasons in `picks.json` are shown to the user, so they follow the same
language. A new section becomes part of the MOC, so its name follows the MOC (F7-AC6). The labels inside the view are
fixed English text of the script.

## Why Unfinished Runs Come First

WHY: Only the user can decide about an unfinished run (F9-AC1). What can be offered depends on its state:

- A run with a list goes on through `propose`, which keeps numbers and choices and compares every place again (F9-AC2).
- A run with `items: 0` never showed a list. The numbered parents and the notices of `new` are told once and by no other
  command, so the run is dropped and started again for the same note.
- A run with `items: null` has a damaged list. Without a file in the inbox nothing but `drop` works on it.
- A frozen run is finished as it was built (ADR-11). `deliver` asks Kado first; when no file is there, it opens the run
  again and delivers the approved list at once. The user has to know that before they choose, because there is no further
  question. Who wants to change something has to drop it.

## Why Name Lookup Never Picks (F1-AC3, F1-AC4)

WHY: Connecting the wrong note of two with the same name writes links into it. Several exact hits are therefore a
question, and so is a single note whose name only contains the text. An empty search can also hide a missing permission
of the Kado key, so the reply never says that the note does not exist (F1-AC5).

## Why at Most Six Nominations and Three Looks

WHY: The MOC names alone are cheap to read and the model chooses among them by meaning, as `inbox-analyst` Step 4 does.
Details are read for at most six. Each look costs two Kado calls and the list shows one MOC and at most two others, so
three are enough. Classification MOCs are left out for the same reason as in `/inbox`: they say where a topic is filed,
not what it is about. When the user names one, it is taken.

## Why Every Possible MOC Needs a Section

WHY: When the user keeps the current parent, the entry moves to that parent's MOC (F3-AC3). `choose` can only build it
when `picks.json` already names a section for it; otherwise it is refused with `section-missing`, one round later.

`auto` is for a MOC whose list stands in a callout, as in Tomo's own MOC template: the sections then count no entries.

The title of a MOC is among its headings and fits every note of its topic. An entry there would stand above all sections, so
the skill takes a heading below the title.

## Why No Fitting MOC Is an Answer (F2-AC8)

WHY: A forced parent is worse than none. The skill says so, names `/moc-propose`, which can create a MOC, and still
offers related notes and tags.

## Why Choices and Picks Are Changed in Different Ways

WHY: `choose` changes what happens with an item that is there. New content, such as another MOC or a tag, changes
`picks.json` and goes through `propose`. When one message asks for both, the picks come first: `choose` refuses a
`picks.json` that is not the one of the last list.

When the user asks for the MOC that is in the list already with `keep`, rewriting `moc_by` would change nothing,
because the choice belongs to the MOC. `choose` is the way then.

Every call of the script removes the view, also `find` and `look`. So a change that is given up again needs `propose`
before the next question, and step 6 runs it when the view is not there. The one exception is a wrong number or choice: the script leaves that list as it was.

## Why the Report of a Drop Says "if it still exists"

WHY: `landed` names the files that reached the inbox, not those that are there now. After `set-gone` the file is gone, and
after a clean-up in Hashi too.

## Why Number and Choices Are Read From the View

WHY: `changed` names numbers but no items, and a refused `choose` says nothing about the list, while choices may differ
from the last answer that had `items`. The view shows number, current and other choices of every item whenever a question
is asked. For the same reason the skill looks there, and not at `deliverable`, for a list that changes nothing.

## Why a Choice in the Request Is Made Before the First Question

WHY: `picks.json` says what fits, not what happens: with several parents allowed the preset is `add`, also when
`replaces` is set. "Replace my second parent with X" would be shown, and maybe approved, as an added parent. So the skill
runs `choose` for it before it asks.

## Why One New Parent per Run

WHY: `picks.json` and the list have one parent item. A second MOC the user asks for would become a runner-up, which looks
like a suggestion and changes nothing. The skill says so and asks which one comes first.

## Why a Wish for New Content Can Be Left Out

WHY: The lookup of step 2 offers Abort, and an Abort drops the run once there is one. A user who gives up one addition
does not mean to lose the approved rest. So the lookup for an addition has `0 Leave it out` instead.

## Why Every Option Names Its Own Call

WHY: "Try again" means `propose`, the same `choose` or `deliver`, depending on what was refused. After a resume, a `deliver`
in place of `propose` could write the set without an approval in this session. When `choose` is refused because the note is
unreadable, its choices are not stored, so that same call is repeated.

## Why a Swapped MOC Is Told

WHY: When a MOC the user has seen in the list is lost before delivery, Tomo takes the next one that fits. Without a word,
the list would show another MOC with the same number, and the user could approve it unread.

## Why a Reference File Holds the Codes and New Content

WHY: The view says every cause in words already. The codes are only needed when there is no view: for `nothing`, for a
refused MOC and for findings. New content is needed only
when the user asks for it. Keeping both out of `SKILL.md` keeps its last steps inside what survives a compaction. The
sentences are those of the view (`WORDS` in `lib/connect_set.py`), and a test compares both, so the user reads the same
words in both places.

## Why `nothing` Ends With a Drop

WHY: `nothing` keeps the run. Left alone, the next `/connect` would offer a finished run. There is nothing to decide, so
the skill does not ask.

## Why Delivery Answers Have These Branches

WHY: Each answer leaves the run in another state, and each offer is one that works in it:

- `changed`: nothing was written. Only the items named are new; approving the list as shown is possible, also when a MOC
  is gone. A list that changes nothing has no Deliver (F7-AC4).
- `failed` with `frozen: false`: the list is as it was, so the same call is right. With `set-invalid` the same call fails
  the same way: this is a fault in Tomo, and the user should not repeat it.
- `failed` with `frozen: true`: a file is or may be in the inbox. Only `deliver` and `drop` work.
- `exists` with `frozen: true`: `--restem` is refused, since it would leave the landed file without its partner. The user
  makes the name free.
- `set-gone`: an old set is never rebuilt (ADR-11), since a second one could follow an applied one.
- `old_moc_lists` is only there when Kado knows it. Without it the old MOC may still list the note, so the report hedges.
- "Keep for later" exists because an Abort drops the run, and a landed file can only be named as long as the run is there.

## Why the Skill Has No kado-write Tool

WHY: `/connect` never writes to a note or a MOC; Hashi applies every change after the user reviewed the set. Same
decision and same remaining risk as in [note-amend](note-amend.md), "Why the Skill Has No kado-write Tool".
