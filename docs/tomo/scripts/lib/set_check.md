# WHY: lib/set_check.py

> Rationale for decisions in `tomo/scripts/lib/set_check.py` (spec 052 T3.6, PRD F7-AC1).
> The rules every instruction set must meet, asked before it is delivered.

## WHY a Gate Before the Delivery

Hashi refuses a whole set for one wrong action. The user learns that only when they apply it, after they approved
everything, and the reason names a field of a file they never wrote. `instructions-dryrun.py` knew the rules, but
nothing in the runtime called it. Now each script that delivers a set asks `require_deliverable` before it writes
the first file:

| Script | Where | What the caller sees | Who answers it |
|---|---|---|---|
| `instruction-render.py` | before `instructions.json`, `instructions.md` and both relay files | exit 2 | `synthesis-conductor.md`: "Exit 2 = fatal, stop." |
| `note-instructions.py` | before the note, when the set is still to be written | `failed` at `instructions_json`, exit 1 | the skill names the step and keeps the draft |
| `amend-instructions.py` | in `deliver_step`, right before the upload of the set, its first file | `failed` at `instructions_json`, exit 1 | the skill names the step and keeps the draft |
| `review-instructions.py` | before `payloads.json` and the first file | exit 1, `SetRefused` on stderr | the skill shows stderr and stops |

`upload-rendered.py` puts the Pass 2 set into the vault and does not ask again: it runs only after
`instruction-render.py`, which has just written that file. The empty set that `/review` writes when a delivery is
withdrawn is not asked about either; it has no action.

WHY `/note` reports the step `instructions_json` and not an empty one: for an empty step the skill tells the user to
repair the draft, and the draft is not what is wrong. WHY nothing is recorded: a recorded step freezes the draft.

## WHY a Set That Has Landed Is Not Asked About

A resumed delivery then only writes the readable file or a mark. Stopping it would leave the user with a set they can
apply and a draft they cannot finish. A `/note` or `/amend` set that was deleted from the inbox is written again: that
is a delivery and is asked about.

## WHY Hashi's Schema as Well as the Rules

The rules know the expectations, but not an unknown field, an id like `X1`, a null path or a missing `profile`.
Hashi refuses the set for each of them. The vendored copy of its schema is the release byte for byte, so it says
exactly what Hashi will say. WHY the rules stay: the schema cannot express a dependency that runs later, one id twice
or a new section inside a callout, and without `jsonschema` they are all there is. The image installs
`python3-jsonschema`; when it is missing, or the schema file is missing or damaged, the schema is skipped, because a
broken install must not stop every delivery.

WHY one line on stderr says so: a skipped check looks like a passed one. It names the file and the remedy, never the
set, and comes once per run. No reader of stderr is disturbed: `synthesis-conductor.md` keeps script stderr out of its
report, and the skills read the JSON on stdout and show stderr only after a non-zero exit. WHY the file is checked for
its parts and as a schema: one that parses but has another shape would crash every delivery instead.

WHY each action is checked against the definition of its kind: the schema chooses the kind with `oneOf`, and an error
there says only that none of 17 forms fits. WHY the whole schema is asked at the end: should a later release add a
rule outside the definitions, the set is still stopped, without a field name.

WHY `pattern` is overridden: Python's `$` also matches before a final line end, JavaScript's does not.

WHY the versions `"3"` and `"4"` pass: `/amend` and `/review` can hold a set that an older Tomo stored, and Hashi
accepts those versions.

## WHY No Message of jsonschema Is Shown

It quotes the value, which can be the user's text. A finding is built from the path and the names of the fields.

## WHY One Id Twice Is an Error

Hashi keeps the first action of that id when it looks for a dependency. The second one would run or wait for the
wrong reason, and the readable file could not name it.
