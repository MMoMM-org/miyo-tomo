# WHY: lib/review_instructions_deliver.py

> Rationale for decisions in `tomo/scripts/lib/review_instructions_deliver.py`.
> Split out of `review-instructions.py` at spec 046 T6.4. Why each delivery
> rule exists (step order, resume, stored payloads, the guarded mark) is in
> `docs/tomo/scripts/review-instructions.md`; this page records only why the
> code is a lib.

## WHY the Write Side Is a Lib

The delivery steps are a unit: they need a loaded `Run` and the Kado client
it carries (`run.vault.client`) and nothing of the CLI. Moving them out took
the script from 510 lines to 242 (constitution L2: 300 to 500) without
touching a rule; the resume, overwrite and mark behaviours are the same code
under the same tests.

## WHY the Constants Are Here

`DOC_CHANGED`, `KADO_WRITE_FAILED`, `NAME_TAKEN`, `NEXT` and `SCRIPT` are the
delivery's own outputs. The script re-reads `KADO_WRITE_FAILED` from here for
`drop`, so the token has one definition.

## WHY `deliver_run` Is Split Into a Refusal Helper and the Fresh Path

`_refusal_output` holds the two refusals that precede a fresh write (a resume
that no longer matches its record, the plan's own problems), so the function
that builds and writes the payloads stays a straight line. The order is the
original's: stored-payload resume first, then the refusals, then the write.

## WHY `_landed_already` Is Asked in `write_steps`

Two ways lead to a set write (`_overwrite_step`, `StagedDelivery.deliver_step`),
and the delivery's own landed set must survive both. One question before the
choice covers them. The rule is in `docs/tomo/scripts/review-instructions.md`,
"WHY a Landed Set Is Recognised Before Any Write".

## WHY a Stored Set Without a Block Hash Is Built Again (spec 052 T3.4)

A resume uploads the texts of the first attempt, so the block hash in them is the one of the lines that attempt read,
and an edit made since is refused by Hashi. Texts stored by an older Tomo have no hash. Uploading them would give a
set Hashi refuses as a whole; adding a hash now would approve whatever stands in the block today. So the stored texts
are treated as missing: the plan is built from the note as it is, an edited block stops as `block-edited`, and the
new texts are stored for the next resume. When the set JSON has already landed, only the readable file and the mark
are left, and the stored texts are used as before.

## WHY `_overwrite_step` Reads the MD's `modified`

Kado refuses an overwrite of an existing file without `expectedModified`
(CONFLICT), and the delivery's probe reads only the set JSON, so the MD over
an earlier run's set costs one frontmatter read for its stamp
(`review_state.md_modified`) right before the write (F-R3b-2).

## WHY Every Step Names the Conflict That Stopped It (Spec 050 T3.1)

PRD F4-AC1 asks for the cause at every step that can meet a conflict, the
set writes included. `_mark_document` and `_overwrite_step` hold the
exception and pass the stop through `_named`, which puts
`review_kado_conflict.conflict_name` on `DeliveryStop.reason`. A fresh set
step (and a new note) goes through `StagedDelivery.deliver_step`, which is
shared with `/note`; `_deliver_step` catches its stop and names it from
`__cause__` (the stop is raised `from` the Kado error), so the shared
class stays unchanged and `/note` never sees a name. `_stop_output` keeps
the problem (`doc-changed` for the mark, `kado-write-failed` for the
others) and prints the name as `conflict`. The full rationale is in
`docs/tomo/scripts/review-instructions.md`, "WHY Every Conflict Stop
Carries a `conflict`".

## WHY the Blocks Are Remembered Last (spec 052 T2.5)

`rbe.remember` runs once every step has landed, the document mark included. A refused or stopped delivery
remembers nothing; its resume runs through the same place and remembers once. Should the process die between the
mark and the log, the next run finds an unknown block and asks one unneeded question. Remembering earlier could
record a set that never reached the inbox. A log that cannot be written costs the same question and never fails a
delivery that has already happened.

## WHY a Refused Set Is an Exception (spec 052 T3.6)

It is a fault of Tomo, not a state the user can answer, so it ends like any other internal failure: exit 1. The
question comes before `payloads.json` is stored; a later run builds the plan again instead of resuming the bad set.
A stored set that has not landed is asked about too, because an older Tomo may have stored it. See `set_check.md`.

## WHY the Staged New Note May Be Written Over (spec 052 T5.0)

A review delivered again for a periodic note that does not exist yet meets the note of its first delivery in the
inbox. `deliver_step` takes any other text at the path for a foreign note and stops with `name-taken`.
`_replace_own_note` runs before it for such a review: it replaces the note only when it is one this review staged,
unchanged, under the `modified` it just read. Everything else goes the usual way.

The readable file is written over too, although only the set JSON was deleted: it belongs to the same closed
delivery, and a stop there would leave a set without its readable half.
