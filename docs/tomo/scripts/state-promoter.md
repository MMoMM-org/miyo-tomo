# WHY: state-promoter.py

> Rationale for decisions in `tomo/scripts/state-promoter.py`.
> Detects approval ticks and flips `tomo.state` through Kado (spec 017); recovers
> the flip from a Kado conflict by the conflict's cause (spec 050, #304).

## The old retry never fired

WHY the flip catches `KadoConflictError` and not `KadoConcurrencyError`: up to version 0.2.0
the retry caught `KadoConcurrencyError`, which the Kado client never raises against real Kado.
Kado answers a stale write with `CONFLICT`, and since spec 050 the client raises
`KadoConflictError` for every `CONFLICT`. Because of that, a stale read crashed the flip with a
traceback, the retry was dead code, and its tests only passed because they raised the dead
class themselves. The tests now build every conflict through
`tests/kado_conflict_payloads.py`, which runs Kado's real payload through the real parser, so
a fake can no longer raise a conflict that production cannot.

## Retry only when a fresh read can help

WHY the flip retries only when `retries(cause_of(exc))` is true: a re-read resolves a stale
`modified` (`modified-mismatch`) and a moved heading (`heading-moved`). It cannot resolve an
open editor with unsaved changes, a create onto an existing note, or a write without
`expectedModified`. Retrying those would spend a Kado round trip and then fail the same way.
A missing or unrecognised reason (an older Kado, or a reason added later) is `unknown`, and
`unknown` retries, which keeps the pre-reason behaviour. The cause table and the retry rule live
in `tomo/scripts/lib/kado_conflict.py` (see `docs/tomo/scripts/lib/kado_conflict.md`), so
state-promoter has no list of its own.

## Re-read before the second write

WHY the retry re-reads before it writes again: the conflict can mean someone else already
flipped the state (a parallel run, or the user). When the re-read shows the target state, the
flip is done and a second write would only bump `updated_at`. Otherwise the second write uses
the re-read's `modified`. There is exactly one retry: a second refusal means the note keeps
changing under Tomo, and looping would hide that.

## Exit codes keep their meaning

WHY the codes are 0 / 1 / 2 and not a new code per cause: `synthesis-conductor.md` step 3e
reads them as success / transition rejected / concurrency conflict and reports only
`state flip exited <code>`. That file is eval-gated, so the codes keep their meaning:

| Exit | Meaning |
|------|---------|
| 0 | flipped, or a retried conflict found the state already flipped |
| 1 | error: transition rejected, or a conflict whose cause is not retried |
| 2 | a retried conflict refused again (persistent) |

A non-retried conflict is a failure the user must act on (save the note, for example). It is
not a concurrency race, so it goes to 1 and not to 2.

## Only the cause on stderr

WHY stderr says `state-promoter: conflict (<cause>) on <path>` and never `str(exc)`: Kado's
message text is free prose that can change between Kado versions and can contain the note path
or wording that is not Tomo's. Outputs carry the cause name only (spec 050 CON-4). There is no
fallback that reads the message text (CON-5). `PersistentConflictError` is raised with
`from None` for the same reason, so a traceback never chains Kado's text.

## Version 0.3.0

Cause-based conflict recovery (spec 050 T2.1). `PersistentConflictError` added; the
`KadoConcurrencyError` import removed.

WHY `check_tick` reads the first `Approved` box only (v0.4.0): see `docs/tomo/scripts/lib/suggestion_md.md`.
