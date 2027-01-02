# WHY: amend-instructions.py

> Rationale for decisions in `tomo/scripts/amend-instructions.py`.
> The script owns the lifecycle of one `/amend` draft (spec 051, #299):
> `drafts`, `new`, `stage`, `deliver` and `drop`.

## WHY Its Own Script and Not a /note Subcommand

`/note` creates a new note. `/amend` proposes a change to an existing one, so
almost everything differs: the target is read and checked, the anchor is located
the way Hashi will, the set holds one modify action and no new note, and no
source note is marked. Sharing `note-instructions.py` would put two state
machines behind one argparse. The two scripts share the libraries
(`note_paths`, `staged_delivery`, `note_io`), not the entry point. Spec 051
leaves `/note` untouched.

The script does argparse, dispatch, the output contract and the exit codes.
The checks live in `lib/amend_target.py`, the stage state in
`lib/amend_meta.py`, and the Hashi rules in `lib/hashi_anchor.py`. This keeps
the script within the SDD's limit of about 400 lines.

## WHY `unreadable` and Never "Does Not Exist"

Kado answers NOT_FOUND for a missing note and for one outside the key's read
scope alike. FORBIDDEN and other tool errors leave Tomo just as blind. So the
answer is `refused unreadable`, and the skill says the note may not exist or
the key may lack read access (PRD F2-AC2). Transport, auth, rate-limit, budget
and conflict errors are not about the note. They exit 1 so the skill reports a
Kado problem instead. See `docs/tomo/scripts/lib/amend_target.md`.

## WHY Full Reads Only (CON-7)

`new` stores the SHA-256 of the whole note, and `deliver` compares it with a
fresh read. Only a full read returns the note exactly as Obsidian stores it. A
partial read would hash a different string and report a change that never
happened. Kado's `modified` is kept as a diagnostic only: an edit and its undo
change it, but leave the text the same.

## WHY a Refusal Is Exit 0

A refusal is an answered state: the skill reads `problems` and talks to the
user. Exit codes are reserved for failures the skill cannot resolve in
conversation:

| Exit | Meaning |
|------|---------|
| 0 | Answered state (`ok`, `refused`, `delivered`, `changed`) |
| 1 | Kado transport, auth, rate limit, budget, conflict, or no Kado configured (`deliver`: `failed` with its `step`) |
| 2 | Bad invocation (a target that is not a relative `.md` path, a placement on a replace, an unknown or malformed stem, `stage` or `--restem` on a frozen draft), unusable config or stage, local I/O |
| 3 | Inbox name taken (`deliver`: `exists`) |

A target that is not a relative vault `.md` path is a usage error (exit 2), not
a refusal. The skill builds the path, so a bad one is a skill bug, not a user
choice.

## WHY No Stage After a Refusal

The stage directory is created only after every check passes, so a refused
`new` leaves nothing in `tomo-tmp/amend/` and nothing in the inbox (PRD F2-AC6).
`drafts` then lists only drafts the user can resume. If a write fails after the
stage is created, the stage is removed and the script exits 2.

## WHY `--placement` Defaults to `inside`

When the user names no placement, the PRD puts an insert at the end of the
heading's section (F3-AC1). A replace has no placement: `amend_meta` requires
None for a replace, and a `--placement` given with `--kind replace` is a usage
error, not something silently dropped.

`stage --placement` records the new placement before it checks the draft, and
keeps it when the check then refuses. The placement is the user's choice, not
part of the draft: a refusal asks them to fix the text, and the next `stage`
should not ask for the placement again.

## WHY view.md Is Removed at the Start of Every Subcommand

`tomo-tmp/amend/view.md` is the approval view the mod shows. Removing it first
means a view on screen always belongs to the latest successful `stage`, never to
a draft that a later command refused or replaced.

The removal also covers `tomo-tmp/note/view.md` of `/note` and
`tomo-tmp/connect/view.md` of `/connect` (`lib/amend_meta.remove_view`, which
`note-instructions.py` and `connect-instructions.py` call too), so the three
views never coexist. The mod shows the amend view first, so a view left by
an `/amend` interrupted at its approval question (PRD Secondary User Journey 4,
Interrupted delivery) would win over the next `/note` draft, and a view left by
an interrupted `/note` or `/connect` would wait behind this one. Each workflow
writes its own view again before its approval question (`stage` here, `stage` at
a `/note` Continue, `propose` in `/connect`), so removing the others costs no
resume.

## WHY stage Makes No Kado Call

The spec budgets six Kado calls per amend: one read at `new`, at most five at
`deliver`. So `stage` checks the draft against `section.md`, the section with
its neighbours that `new` stored, and renders the view from it. The anchor was
unique in the whole note, so it is unique in this part of it, and the heading
after the section is included, so the section ends where it does in the note.
A missing `draft.md` is an empty draft and answers the `blank` finding.

## WHY deliver Re-reads and Checks the Draft Again

The note may have changed between `new` and the user's Deliver, and Hashi
would then insert into a section the user did not see. `deliver` reads the
whole note again: Kado cannot show it, `refused unreadable` (nothing written,
stage kept, so the user can drop it or retry once the note is back); its
SHA-256 differs from the one at `new`, `changed` (PRD F4-AC5). The check runs
on every resume too, also once a file has landed: a stale set must not
complete. A frozen draft that answers `changed` can only be dropped, and `drop`
names the landed file; an unfrozen one can be drafted again with `new`.
`changed` and both `refused` answers carry `frozen` and `stem`, so the skill
offers exactly that choice without a `drafts` call first.

When both files have landed but the stage cannot be removed (an OSError), the
answer is still `delivered`, exit 0: the inbox holds the complete set, which
is what the user asked for. The leftover stage shows up in `drafts`; a
`deliver` of it finds both files with identical text, counts them as done,
writes nothing and removes the stage. If the removal failed partway and took
`meta.json` with it, `drafts` lists the stem under `stale`, and only `drop`
cleans it up. Once Hashi has applied the set and cleaned it up, the note no longer
matches the fingerprint from `new`, so a re-deliver answers `changed` with
`frozen: true` and only `drop` is left.

On the full text it then runs the draft checks once more. `stage` saw only the
neighbourhood, so a block already present elsewhere in the note is caught
here, and so is a `draft.md` edited after `stage` that now fails a check. A
finding answers `refused` with the same `check` shape as `stage`: nothing is
written, the stage is kept, and the skill treats it like a refused `stage`.
This costs no Kado call.

An edit that passes the checks would still be text the user never saw. So
`stage` records the SHA-256 of the `draft.md` it checked (`staged_sha256`,
on every run, ok or refused), and an unfrozen `deliver` compares it before
any Kado call: a `draft.md` changed since the last `stage` answers `refused`
with the `check` finding `draft-changed` (nothing written, stage kept). It
reuses the `check` shape so the skill answers it like a refused `stage` and
reruns `stage`, which shows the new view for approval; a new status would
need a new branch for the same cure. A draft with no recorded hash (never
staged) is refused the same way. A frozen draft skips the comparison: it
delivers `payloads.json`, built from the draft that was approved before the
first upload, so `draft.md` no longer matters (T4.6). The hash rule lives in
`lib/note_meta` (`docs/tomo/scripts/lib/note_meta.md`).

## WHY payloads.json

The two inbox files are a pair: Hashi applies the JSON, the user reads the
`.md`. If the JSON landed and the `.md` failed, the resume must upload the `.md`
built from the same draft, even if `draft.md` changed since. So `deliver`
writes both texts to `payloads.json` before the first upload, and once the
draft is frozen it delivers from that file instead of rebuilding. Before it is
frozen, `payloads.json` is rebuilt on every run, so a re-stage or a new stem
never delivers stale text. A frozen draft without a usable `payloads.json`
exits 2. The file lives in the stage, which `deliver` removes on success and
`drop` on abort.

## WHY Frozen Refuses stage and --restem

Frozen means a step is done or an upload may have landed
(`AmendMeta.frozen`). From then on, the delivery has to finish under the same
names and text, or be dropped:

- `stage` on a frozen draft exits 2. A new draft or placement could not reach
  the inbox any more, because the resume uses `payloads.json`.
- `--restem` on a frozen draft exits 2. A new stem would leave the landed JSON
  in the inbox with no `.md` partner and no stage that knows it.

The skill offers neither for a frozen draft (`exists` reports `frozen`), so
exit 2 marks a skill bug, not a user choice.

## WHY an Applied Set Does Not Answer changed (spec 052 T3.4)

A delivery can die after the set landed. If the user applies it before the resume, the note differs from `new`
because of the draft's own change. Answering `changed` left a draft that could only be dropped, although it was
delivered. When the set at the path is this draft's and Hashi applied or dropped its action, the comparison is skipped
and the readable file is written. A set that still waits is compared as before.

A set that is gone proves nothing: Hashi may have cleaned it up, or the user deleted it. The note decides. Unchanged, it
does not hold the amendment, so the set was not applied and `deliver` writes it again, although its step is recorded.
Changed, the edit may be the amendment or the user's own, and the answer is `changed`: a readable file for a set that is
not there would announce a delivery that did not happen. If the amendment was applied, dropping the draft loses nothing.

A Kado error at the set exits 1 like one at the read. Read as "not worked on" it answered `changed`, and the skill then
offers nothing but Drop.

The set has one action. Once that is applied or dropped nothing is left to apply, so `delivered` carries
`already_applied: true` instead of the two paths and the skill does not ask for it. This does not depend on whether the
note changed, because a dropped change leaves the note as it was. The answer comes from the text `deliver_step` compared
and costs no Kado call.

Sets from before the update need no treatment here: `/amend` never deletes, and `insert_under_marker` and
`replace_section` got no new required field.

## WHY exists and --restem

`StagedDelivery` decides per step. A file already at the name with the same
text (one trailing newline normalised) counts as done: it is this draft's own
upload from an earlier run. A file with other text is someone else's, and
nothing overwrites it: `exists`, exit 3, with the step and the path (PRD
F4-AC6). When the draft is not frozen, `deliver --restem` draws a new stem
from the clock, moves the stage to it and delivers under the new names in the
same run. The move happens only after the re-read, the SHA-256 comparison and
the full-note draft check have passed, just before the payloads are built. A
run that answers `changed` or `refused` prints no stem, so the skill still
knows the draft only under its old stem; moving it earlier would leave a draft
that `drop --stem <old>` cannot find. Once moved, the delivery can still stop
with `exists` (the new name is taken too) or `failed` at an upload step. So
`failed` and `exists` always carry `stem`, the draft's stem as the run ended,
and the skill takes the next `deliver` or `drop` from it. The run id and the
times stay, so the set is the same apart from its names. A new name can
collide again, and the user can rename again.

## WHY drop Reports landed

`drop` is the abort: it removes the stage and the view, and the skill tells the
user which inbox files already landed, so they can delete them in Obsidian.
`landed` lists the files of `steps_done` only. An unknown stem answers `ok`
with `removed: false`: the draft is gone either way. A stage whose `meta.json`
is unusable is removed too, with nothing in `landed`.

## WHY at Most Five Kado Calls at deliver

One full read of the target, then per inbox file one existence probe and
either one create or one compare read: 1 + 2 + 2. A resume pays the same: a
landed step costs its probe and its compare read instead of a probe and a
create. Stops (`unreadable`, `changed`, `refused`, `exists`) cost fewer.

## WHY stderr Names Only a Class

Script logs carry metadata only (CON-5). Note text, headings and the target path
reach only stdout, in the fields the user needs to see. Every stderr line names
a problem class or an exception type. That holds for a bad call too: a note name without quotes is not repeated
([cli_parser.md](lib/cli_parser.md)).

## Output Contract

Every subcommand prints one JSON object with `status`:

- `drafts`: `{status: ok, drafts: [{stem, target, anchor, kind, created,
  steps_done, failed_step, frozen}], stale: [stem]}`. It lists only
  `tomo-tmp/amend/` stages, never `/note` stages. A `--restem` that was cut
  short is finished first ([amend_meta.md](lib/amend_meta.md)); when that
  fails: exit 2, no JSON.
- `new`: `{status: ok, stem, target, anchor, level, kind, placement,
  section_file}` or `{status: refused, problems: [...], headings?: [{text,
  level}], occurrences?: [{text, level, line}]}`.
- `stage`: `{status: ok, check: {ok: true, findings: []}, target, anchor,
  kind, placement}` with `tomo-tmp/amend/view.md` written, or `{status:
  refused, check: {ok: false, findings: [{check, status, detail, fix}]},
  target, anchor, kind, placement}` with no view.
- `deliver`: `{status: delivered, instructions_json, instructions_md, target,
  anchor}`; `{status: delivered, already_applied: true, target, anchor}` (the
  set's action is applied or dropped); `{status: changed, frozen, stem}`;
  `{status: refused, problems: [unreadable], frozen, stem}`; `{status:
  refused, check, target, anchor, kind, placement, frozen, stem}` (a draft
  finding on the full note); `{status: failed, step, stem}` (exit 1);
  `{status: exists, step, exists_path, frozen, stem}` (exit 3).
- `drop`: `{status: ok, removed, steps_done, landed: [inbox path]}`.

`problems` of `new` holds one or more of `in-inbox`, `anchor-templater` and
`replace-unavailable` (all checked before any Kado call), or exactly one of
`unreadable`, `anchor-missing`, `anchor-duplicate` and `marked-section`.

## WHY a Set Hashi Would Refuse Stops at `instructions_json` (spec 052 T3.6)

See `lib/set_check.md`. The check runs in `lib/staged_delivery.py`, before the step is recorded, so a new
draft is not frozen and the next run builds its set again.
