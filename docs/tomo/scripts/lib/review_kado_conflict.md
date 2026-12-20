# WHY: lib/review_kado_conflict.py

> Rationale for decisions in `tomo/scripts/lib/review_kado_conflict.py`.
> The module reads a `KadoError` a `/review` write caught: whether Kado
> refused it with a conflict, the conflict's Tomo name, and the error's
> class and code for a script's output (spec 045 ADR-11; split out of
> `lib/review_delivery.py` at spec 046 T6.2; spec 050 ADR-3). It imports the
> exception classes and `lib/kado_conflict` only; no Kado call.

## WHY a Module of Its Own (spec 046 T6.2)

`review_delivery.py` stood at 348 lines against its 350-line cap and
Phase 6 still adds to the delivery. Its docs had named a resume lib as the
split; the guard reading is the cleaner seam: it depends on nothing else in
the delivery (no `ReviewMeta`, no step names, no plan) and has one caller,
`review-instructions.py` (the document mark's `doc-changed` and `drop`'s
`set-changed`). The resume record, by contrast, shares the step names and
`ReviewMeta` with the rest of `review_delivery` and is called by tests
under its current module, so moving it would have meant re-exports or an
import back into `review_delivery`. The functions and their constants
moved unchanged; the delivery report tests run unchanged.

## WHY the Class Decides, and Kado's Reason Names the Cause (Spec 050)

Since Kado 1.5.0 every CONFLICT carries a closed `reason`, and the client
raises `KadoConflictError` (with `.reason`) for every CONFLICT and sets
`.code` on every `KadoToolError`. `is_conflict` is therefore one
`isinstance` check, and `error_of` takes the code from `exc.code`; nothing
in this module parses the error text any more. The cause comes from
`lib/kado_conflict.cause_of`, the one reader of Kado's reason, so `/review`
and the scripts of Phase 2 can never disagree on what a reason means.

Removed with this: `tool_error_payload`, `tool_error_code`,
`conflict_reason`, `EDITOR_PHRASE`, `GUARD_PHRASE` and `UNKNOWN_CONFLICT`.
They existed because Kado sent no structured cause: the message was the
only source (P6 live walk, owner decision 2026-11-13), and the exact
`"code":"CONFLICT"` token was the fallback for an unparseable payload. With
the client parsing the code and the reason once, a second parser here
could only drift from it. `KadoConcurrencyError` is no longer a conflict
here: the client never raises it (spec 050 Phase 2), and T3.3 removes it.

## WHY Four Names, Not Kado's Five Causes (Spec 050 ADR-3)

`conflict_name` translates the cause into one of four Tomo names, one per
row of the PRD's cause table, so the `/review` prose branches once per
step and never learns Kado's vocabulary:

| Kado cause | Tomo name | PRD F4 row |
|---|---|---|
| `editor-unsaved` | `open-unsaved` | open with unsaved changes: save or close, then Retry |
| `modified-mismatch`, `heading-moved`, unknown | `changed-since-read` | changed since read: Retry reads it again |
| `already-exists` | `name-taken` | name taken: retrying unchanged fails again |
| `modified-required` | `guard-missing` | guard missing: a Tomo problem to report |

`heading-moved` and an unknown cause share the `changed-since-read` row
because both are resolved the same way: a fresh read. An unknown cause is
a newer Kado reason, a missing one (Kado 1.4 and older) or an empty one;
`kado_conflict.retries` treats it as retryable for the same reason.

The names are the only thing that reaches stdout. Kado's message names the
note's path and can change with any Kado release, so no name is ever
derived from it (PRD F1-AC5, CON-4).

The older names `open-unsaved`, `changed-since-read` and `unknown` were
never stored in `meta.json` (the stop's name is computed at the stop and
only printed), so no stored stage carries one: a stage stopped before
spec 050 resumes like any other (PRD F4-AC6, Rule 3).

## WHY `error_of` Lives Here (Spec 047 Walk F-R5-2)

`review-doc.py write` reported a failed write as `{kind, code?}`: the
exception's class name, plus Kado's code only when it is a closed uppercase
token. `review-doc.py discard` (through `lib/review_discard.py`) reports a
failed mark the same way. One function in the module that already reads
Kado's error code keeps the two outputs identical; a second copy of the
token check would drift.
