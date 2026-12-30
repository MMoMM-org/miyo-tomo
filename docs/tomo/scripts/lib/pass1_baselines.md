# WHY: lib/pass1_baselines.py

> Rationale for decisions in `tomo/scripts/lib/pass1_baselines.py` (spec 052 T2.1, ADR-2).
> The module picks the sources of a Pass 1 run out of `routing-plan.json` and has
> `source_baselines` record them. `shared-ctx-builder.py` calls it once per run.

## WHY the Action Chooses the Lists

A plan can hold fresh sources and Force Atomic items at the same time, but a run handles only one
kind: `suggest` the fresh and the tag-handler sources, `fan-resolve` the Force Atomic items. An
entry says "this run processed the source", so recording the others would be wrong. The conductor
branches on the same field. Any other action starts no analyst and records nothing.

`source_path` of a Force Atomic item is the suggestions document; the note is `item_key`. The keys
are the vault paths the analysts receive, unchanged, so Pass 2 finds the entry under the same text.

## WHY Only `.md`

Kado reads nothing else as a note. Triage puts no audio file or attachment into these lists today;
the filter keeps it so that one would not become a failed read and a warning. The transcript of a
recording is a note and is recorded; the audio file follows its transcript's deletion.

## WHY a Stale Plan Does No Harm

`/inbox` writes a new plan on every run and stops when triage fails, so an old one is met only when
someone runs the script by hand. Then the notes are read now, under a fresh run id that no
document names. The entry is never looked up and goes after 180 days.

## WHY Only in an Instance

The state folder is addressed relative to the working directory, as `mark-captured.py` and
`squelch-unticked.py` do. In a checkout that would create `state/` in the repository. The
installer does not create `state/`, so its absence says nothing; `config/vault-config.yaml` in the
working directory does, because every instance has it and the repository does not.

## WHY the User Reads Other Words Than the Log

Both Pass 1 skills repeat each `WARN:` line word for word. `source_baselines` and `guard_state`
name files and error classes, which helps in a log and not in a chat. Their lines, and the Kado
client's retry lines, are printed as `[shared-ctx] baselines: …`; the user gets at most one line per
kind of loss, saying which notes Tomo may keep and what to do. It does not say that they stay: one whose whole
text is in a filed note is deleted without a record (`certain_deletions`):

- notes that could not be read, by path, at most five, then a count;
- nothing could be saved, which concerns all notes of this run;
- the record was damaged, which concerns the notes of earlier suggestions. This is said even when no source
  could be read: the file is rewritten all the same, and the next run would find nothing wrong.

Only a `WARN:` line of the libraries is a loss; a retried read is logged and not told. A path can
hold characters that UTF-8 cannot write; they are escaped, because the warnings go to a UTF-8 file.

A run without a usable plan is only logged. `/inbox` cannot reach this script without one, and
Pass 2 reports every source it keeps. A normal run prints nothing new, so the eval stub of the
script still shows its real output.

## WHY Waiting for a Silent Kado Is Limited

The skill's command is killed after two minutes, and then the whole run fails over a safety net. The
Kado client waits up to 30 seconds for an answer. It also retries a rate limit four times and sleeps
up to 60 seconds before each retry, so a single read can take four minutes. Two limits:

- Two unanswered reads in a row end the reading. One lost answer can be chance. "Not found" or
  "no access" is an answer and resets the count.
- Unanswered reads may take 40 seconds in all. This covers lost answers with good ones in between, and
  through the client's `attempt_gate` it also stops the retries inside one read. 40 leaves
  room for two timeouts of 30 seconds, the second begun before the limit.

A wait that has begun is not cut short, so the total is 40 seconds plus the last one: about one minute
for timeouts, at most about 100 seconds when Kado asks for a pause of 60 just before the limit (130 if
that reply itself takes the full 30). A Kado that does this is not expected; its usual pauses are a few seconds.

Reads that are answered do not count, however many there are and also when they needed a retry: a
large inbox is read to the end. The remaining sources are stored as null like every unread one.
A client that cannot be created is handled in the same place, so its sources get their null too.

## WHY Every Exception Is Caught

The skills abort the run when the script fails, and a missing record only means that Tomo keeps
sources. So a bug here must not cost the user the analysis. Only the exception's type is logged; its
message could hold note text. A failure inside one read costs that source only. A plan that cannot
be used is logged like a missing one, whatever the reason.

When the recording itself fails, it is repeated once without reading, which stores null for every source
of the run. The file is replaced in one piece, so the failed attempt left no hash, but an earlier
call of the script under the same run id may have. Those hashes describe a text that the analysts may
not have read. If the file cannot be written at all, they stay; the user is told that nothing was saved.

## WHY the Client Comes From `lib.kado_client`

`shared-ctx-builder.py` imports the client as `kado_client`, a second module object with its own
exception classes. `source_baselines` catches `lib.kado_client.KadoError`; an error of the other
class would be logged as a bug instead of an unread note.
