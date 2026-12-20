# WHY: kado-write-file.py

> Rationale for decisions in `tomo/scripts/kado-write-file.py`.
> Uploads a local file to the vault through the embedded Kado client.
> Conflict handling: spec 050 (#304), T2.2.

## A script, not an inline kado-write tool call

WHY the content goes through this script instead of an inline `kado-write` call: the bytes
are read from disk and pushed by the script's own Kado client, so they never pass through the
agent's output-token budget. A large artefact (a 136 KB MOC proposal-doc) cannot travel as
tool-call arguments.

## Exit codes

| Exit | Meaning |
|------|---------|
| 0 | Written. |
| 1 | Any Kado error that is not a conflict: connect, guard read, ACL, `VALIDATION_ERROR`, … |
| 2 | I/O or argument error (unreadable `--local`, empty input, `.md` content that is not UTF-8). |
| 3 | `--no-overwrite` and the vault path exists; stdout `EXISTS:<vault-path>`. |
| 4 | Kado refused the write with `CONFLICT`, any cause. |

WHY exit 3 keeps its exact stdout token: `inbox-author` branches on it without parsing stderr.

## WHY exit 4 covers every conflict cause

Before Kado 1.5.0 the only `CONFLICT` was an `expectedModified` mismatch, and the script
recognised it by the words `expectedModified` and `mismatch` in the error text. Kado 1.5.0
sends a `reason` with every `CONFLICT` and words its messages differently (the mismatch text
is now "File was updated in the background …"), so the text match stopped matching and real
conflicts fell through to exit 1. At the same time a `VALIDATION_ERROR` whose text happened to
contain both words was reported as a conflict.

The client now raises `KadoConflictError` for every `CONFLICT` (spec 050 Phase 1), so the
script needs only the type: `isinstance` is exact in both directions. One exit for all causes
keeps the caller's branch simple; the cause on stderr tells it what to do next.

## WHY the cause and not the message on stderr

The cause comes from `lib/kado_conflict.cause_of`, one of `modified-mismatch`,
`heading-moved`, `editor-unsaved`, `already-exists`, `modified-required` or `unknown`. A fixed
name is something an agent can branch on; Kado's message text can change with any Kado
release and may name the user's note path (spec 050 CON-4). There is no message-text
fallback: Kado >= 1.5.0 is assumed (CON-5); a `CONFLICT` without a reason reads as `unknown`.

## WHY the script does not retry

Whether a re-read can resolve the conflict depends on the cause (`kado_conflict.retries`),
and a retry needs fresh content, which only the caller can produce. The script reports; the
caller (guided by `kado-write-patterns`) re-reads and retries once for a retried cause.

## WHY the guard is auto-resolved

On overwrite Kado requires `expectedModified`. The script fetches the target's current
`modified` before writing (`read_note` for `.md`, `read_file` otherwise); `NOT_FOUND` means a
new file and no guard. `--expected-modified` skips the fetch; `--no-overwrite` wins over both.
