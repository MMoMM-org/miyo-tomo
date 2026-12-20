# WHY: lib/kado_conflict.py

> Rationale for decisions in `tomo/scripts/lib/kado_conflict.py`.
> The module owns the closed set of Kado conflict causes, maps a
> `KadoConflictError` to one of them, and says whether a cause is worth a retry
> (spec 050, T1.2; SDD ADR-2).

## WHY a Module of Its Own

Five callers decide what to do on a Kado `CONFLICT`: the /review scripts,
`state-promoter`, `kado-write-file`, `strip-tomo-frontmatter` and
`live_walk_kado`. If each one read
`exc.reason` and kept its own list of retryable values, the lists would drift
the first time Kado adds a cause. One reader (`cause_of`) and one retry rule
(`retries`) keep that decision in a single place (PRD F1-AC1).

The rule does not live in `kado_client.py`: that file is already past 1000
lines (MiYo Constitution L2, file size), and the client's job ends at building
the typed exception. `kado_client` does not import this module; the callers
import both.

## WHY the Set Is Closed

`CAUSES` holds exactly the five values Kado 1.5.0 sends: `modified-mismatch`,
`heading-moved`, `editor-unsaved`, `already-exists`, `modified-required`.
Anything else, including a non-string, becomes `UNKNOWN`. Callers can then
branch on a fixed set of names and a test can enumerate every branch.

## WHY Unknown Retries

A missing `reason` comes from Kado 1.4 and older, which sent `CONFLICT` only
for a `modified` mismatch. An unrecognised value comes from a newer Kado. In
both cases the safest reading is "the note changed since it was read": the
caller re-reads and tries again, within its own attempt limit. Treating
unknown as a hard stop would turn every old-Kado mismatch into a failed run
(PRD F1-AC2).

`retries` is true for `modified-mismatch`, `heading-moved` and `unknown`, which
a fresh read can resolve. It is false for `editor-unsaved` (the user must save
or close the note first), `already-exists` (the name is taken; retrying writes
nothing new) and `modified-required` (a Tomo bug: the guard was not sent).

## WHY There Is No Fallback to the Message Text

Owner decision, 2026-12-20. Kado's `message` is prose for humans and is not a
contract: it can be reworded or translated in any release. Parsing it would
couple Tomo's retry decisions to sentences Kado never promised to keep. A
missing or unknown `reason` therefore means `unknown`, and `unknown` is handled
as changed-since-read. `tests/test_kado_conflict.py` proves `cause_of` ignores
the message: a conflict with no reason but Kado's editor-unsaved message is
`unknown` and retries, and a conflict with reason `modified-mismatch` but the
editor-unsaved message is `modified-mismatch`.
