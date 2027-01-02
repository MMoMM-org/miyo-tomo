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

`/connect Okonomiyaki` has no language of its own, and the name of the note must not decide it. Then the user's earlier
messages do, and without any it is English until a message has a language (owner's decision, 2027-01-02, for `/amend`
too). The sentences quoted in the skill are in English. In a German walk "Next: review and apply …" was copied as it
stood, so the line names sentences as well, and that sentence says it again where it is used.

## Why Unfinished Runs Come First

WHY: Only the user can decide about an unfinished run (F9-AC1). What can be offered depends on its state:

- A run with a list goes on through `propose`, which keeps numbers and choices and compares every place again (F9-AC2).
- A run with `items: 0` never showed a list. The numbered parents and the notices of `new` are told once and by no other
  command, so the run is dropped and started again for the same note. What the user asked for then goes with it: its
  `picks.json` is removed, and a wish such as "replace my parent" never stood there. So the skill says that it has to be
  named again.
- A run with `items: null` has a damaged list. Without a file in the inbox nothing but `drop` works on it.
- A frozen run is finished as it was built (ADR-11). `deliver` asks Kado first; when no file is there, it opens the run
  again and delivers the approved list at once. The user has to know that before they choose, because there is no further
  question. Who wants to change something has to drop it.

Start again drops a run on the way to a new one. So the text says when an entry is done, and not that a dropped run ends
it: read that way, the new run would never start. Step 3 can also end without a run, when it refuses the note or the user
stops at a set that waits. The entry is done then too. Otherwise the next entries and the request would be lost with it.

## Why an Error Ends Everything

WHY: An end inside an entry ends that entry only: delivered, dropped, kept, refused. After exit 1 or 2 the next entry would
mostly meet the same fault, and every one of them would ask a question first. So everything ends there. The unfinished runs
are offered again by the next `/connect`, but nothing remembers the request, so the user hears that it is still open. An
Abort at the first two steps ends everything as well: the user has said so, and no run has begun that could be meant.

## Why a Wish Counts Only for Its Note

WHY: Unfinished runs come before the request. "Replace the parent" of `/connect Ramen, replace the parent` must not reach
the list of another note that is resumed first. So a wish in the request counts only for the note of the request. The
user may name that note only in step 2, as with "connect and tag it topic/japan".

For an unfinished run of that note it does count. Otherwise the tag or the MOC the user has just asked for would be
missing in the resumed list, without a word.

A run can end before a wish is in its list: Kado fails, or the run is frozen and Finish delivers what was approved then.
The next `/connect` does not know that wish. So the skill names it at the end.

## Why a Set That Waits Is Best Applied First

WHY: Both sets were built from the note as it is now. Hashi compares each place before it changes it, so the second set
fails wherever the first one was: a tag the user asked for in the second run would never arrive. For the same reason the
skill does not start a second run for a wish that Finish could not take. "Go on" stays possible, because the two sets can
change different places (F1-AC8).

## Why Name Lookup Never Picks (F1-AC3, F1-AC4)

WHY: Connecting the wrong note of two with the same name writes links into it. Several exact hits are therefore a
question, and so is a single note whose name only contains the text. An empty search can also hide a missing permission
of the Kado key, so the reply never says that the note does not exist (F1-AC5).

## Why a MOC Goes by Its Short Name

WHY: People say "Cooking", and the file is `Cooking (MOC).md`. `look` knows full names only and `find` then has a partial
hit, so every walk had to ask. For the note to connect a partial hit is never taken (F1-AC4), because links would be
written into a note the user did not mean. A MOC stands in the list before the approval. And only the names of MOCs count
here, so a note called `Cooking.md` is not in the way.

## Why at Most Six Nominations and Three Looks

WHY: The MOC names alone are cheap to read and the model chooses among them by meaning, as `inbox-analyst` Step 4 does.
Details are read for at most six. Each look costs two Kado calls and the list shows one MOC and at most two others, so
three are enough. Classification MOCs are left out for the same reason as in `/inbox`: they say where a topic is filed,
not what it is about. When the user names one, it is taken.

## Why Every Possible MOC Needs a Section

WHY: When the user keeps the current parent, the entry moves to that parent's MOC (F3-AC3). `choose` can only build it
when `picks.json` already names a section for it; otherwise it is refused with `section-missing`, one round later. That
holds for a parent that is to go too, since the list still offers `keep`. The row of a MOC that was chosen before may
stay: the script passes over it, and the user can come back to that MOC. `look` answers the current parents without being
asked for them, so their headings are known.

`auto` is for a MOC whose list stands in a callout, as in Tomo's own MOC template: the sections then count no entries.

The title of a MOC is among its headings and fits every note of its topic. An entry there would stand above all sections, so
the skill takes a heading below the title.

## Why No Fitting MOC Is an Answer (F2-AC8)

WHY: A forced parent is worse than none. The skill says so, names `/moc-propose`, which can create a MOC, and still
offers related notes and tags.

## Why Choices and Picks Are Changed in Different Ways

WHY: `choose` changes what happens with an item that is there. New content, such as another MOC or a tag, changes
`picks.json` and goes through `propose`. When one message asks for both, the picks come first: `choose` refuses a
`picks.json` that is not the one of the last list. "Drop the tags" could be done in both ways. The choice is the one rule
for what stands in the list, because the item then stays there as dropped and can be taken again (F7-AC3).

When the user asks for the MOC that is in the list already with `keep`, rewriting `moc_by` would change nothing,
because the choice belongs to the MOC. `choose` is the way then. The view says of such a MOC that it is not taken as parent,
so the rule asks for which MOC the item is, and not which one is "the new parent". Its first line is no sign either: with a
replacement it names the old parent too.

Another MOC takes the related notes of the old one out of the list. "Take Japan (MOC), drop 3 and 5" then has a number
without an item, and `choose` refuses a call with one wrong number as a whole. So that number is left out. The user had
seen those notes and said nothing against them, and the view has no line for what is gone. So the skill names them.

A MOC Tomo picks because a parent has to go is entered like one of the user: its section, the candidates and the related
notes follow it (F2-AC9). Only the preset differs.

The entry has no MOC of its own in `picks.json`; it follows the parent. So "put the entry into Japan (MOC)" is a new MOC
too, also when Japan (MOC) is a parent already. Dropping the entry of the first parent would leave no entry at all.

Every call of the script removes the view, also `find` and `look`. So a change that is given up again needs `propose`
before the next question, and step 6 runs it when the view is not there. The one exception is a wrong number or choice:
the script leaves that list as it was.

## Why "nothing more was written"

WHY: Before `waiting` or an Abort, the same session can have delivered an unfinished run of another note.

## Why Exit 1 Is Read From Its Text

WHY: Python ends with 1 too when the script itself breaks, for example without one of its modules. Blaming Kado would send
the user the wrong way. And only for Kado's failure is it certain that the call wrote nothing.

## Why the Report of a Drop Says "if it still exists"

WHY: `landed` names the files that reached the inbox, not those that are there now. After `set-gone` the file is gone, and
after a clean-up in Hashi too.

## Why Number and Choices Are Read From the View

WHY: `changed` names numbers but no items, and a refused `choose` says nothing about the list, while choices may differ
from the last answer that had `items`. The view shows number, current and other choices of every item whenever a question
is asked. For the same reason the skill looks there, and not at `deliverable`, for a list that changes nothing.

## Why Open Wishes Are Settled Before the Question

WHY: `picks.json` says what fits, not what happens. With several parents allowed the preset is `add`, also for "replace my
second parent with X"; with one allowed it is the replacement, also for "keep my parent and add X". And the script says
nothing about a heading for a new line when the note or the settings have a place for it. So the skill compares the list
with the open wishes before it asks. What the list does not show is made, or the user hears why not.

`nothing` is no exception: everything in a resumed run can be there by now, while the request brings something new. It has
no view. So what stands in `picks.json` counts as answered, and its `reasons` say why nothing changes. Otherwise "no tags"
or "put it into Food (MOC)" would be entered again and again.

A wish stays open while the list does not show it, not only until it was made once. With another MOC the choices start at
the preset again, and "replace my parent" would be gone.

## Why One New Parent per Run

WHY: `picks.json` and the list have one parent item. A second MOC the user asks for would become a runner-up, which looks
like a suggestion and changes nothing. The skill says so and asks which one comes first. Whether the next run can add a
second parent depends on the settings. For a note without a parent no answer of the script tells them, so the sentence
names the condition. It speaks of MOCs and not of parents, because one of them can be a parent already.

"Keep my parent and add a fitting one" names no MOC, but it wants one. It must not be read as "keep my parent", which
wants none.

## Why One Parent Only Is a Question

WHY: Where the settings allow one parent, "keep my parent and add Cooking" cannot be met: the old one goes, or Cooking does
not come. The preset for a MOC of the user is the replacement, so the parent they wanted to keep would go. The finding
`replaces-missing` leads to the same question when the note has several parents. Both stand in one section, since only what
is done with the answer differs. A missing `add` alone does not say it: a note without a parent offers `take` and `drop`.

The user may have said already that the old parent stays. So the question names both consequences. Without them it sounds
as if that had not been heard.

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
refused MOC and for findings. New content and the question about the one parent are needed only when the user asks for
something, a note is seldom refused or has a notice, and a delivery seldom stops. Keeping all this out of `SKILL.md` keeps
its last steps inside what survives a compaction. The sentences are those of the view (`WORDS` in `lib/connect_set.py`),
and a test compares both, so the user reads the same words in both places.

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
- `old_moc_lists` is only there when Kado knows it. Without it the old parent may still list the note, so the report
  hedges. Where `look` has said in this session that it does not, there is nothing to warn of. The report says parent,
  because the one that was replaced need not be a MOC.
- "Keep for later" exists because an Abort drops the run, and a landed file can only be named as long as the run is there.

## Why the Skill Has No kado-write Tool

WHY: `/connect` never writes to a note or a MOC; Hashi applies every change after the user reviewed the set. Same
decision and same remaining risk as in [note-amend](note-amend.md), "Why the Skill Has No kado-write Tool".
