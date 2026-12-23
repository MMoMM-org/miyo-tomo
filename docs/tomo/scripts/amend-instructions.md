# WHY: amend-instructions.py

> Rationale for decisions in `tomo/scripts/amend-instructions.py`.
> The script owns the lifecycle of one `/amend` draft (spec 051, #299):
> `drafts`, `new` and, in later tasks, `stage`, `deliver` and `drop`.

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
| 0 | Answered state (`ok`, `refused`, and in later tasks `delivered`, `changed`) |
| 1 | Kado transport, auth, rate limit, budget, conflict, or no Kado configured |
| 2 | Bad invocation (a target that is not a relative `.md` path, a placement on a replace), unusable config, local I/O |
| 3 | Inbox name taken (`deliver`, later task) |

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

## WHY view.md Is Removed at the Start of Every Subcommand

`tomo-tmp/amend/view.md` is the approval view the mod shows. Removing it first
means a view on screen always belongs to the latest successful `stage`, never to
a draft that a later command refused or replaced.

## WHY stderr Names Only a Class

Script logs carry metadata only (CON-5). Note text, headings and the target path
reach only stdout, in the fields the user needs to see. Every stderr line names
a problem class or an exception type.

## Output Contract

Every subcommand prints one JSON object with `status`:

- `drafts`: `{status: ok, drafts: [{stem, target, anchor, kind, created,
  steps_done, failed_step, frozen}], stale: [stem]}`. It lists only
  `tomo-tmp/amend/` stages, never `/note` stages.
- `new`: `{status: ok, stem, target, anchor, level, kind, placement,
  section_file}` or `{status: refused, problems: [...], headings?: [{text,
  level}], occurrences?: [{text, level, line}]}`.

`problems` holds one or more of `in-inbox`, `anchor-templater` and
`replace-unavailable` (all checked before any Kado call), or exactly one of
`unreadable`, `anchor-missing`, `anchor-duplicate` and `marked-section`.
