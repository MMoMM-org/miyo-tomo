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
kind of loss, saying which notes Tomo will keep and what to do:

- notes that could not be read, by path, at most five, then a count;
- nothing could be saved, so all notes of this run stay;
- the record was damaged and replaced, so notes of earlier suggestions stay.

A run without a usable plan is only logged. `/inbox` cannot reach this script without one, and
Pass 2 reports every source it keeps. A normal run prints nothing new, so the eval stub of the
script still shows its real output.

## WHY Two Unanswered Reads End the Waiting

The Kado client waits up to 30 seconds for an answer and retries a rate limit four times. `record`
asks for every source, so ten sources and a hanging Kado mean five minutes, and the skill's
command is killed after two: the whole run would fail over a safety net. One lost answer can be
chance, so the limit is two in a row, about one minute. "Not found" or "no access" is an answer
and resets the count. The remaining sources are stored as null like every unread one.

A client that cannot be created is handled in the same place, so its sources get their null too.

## WHY the Client Comes From `lib.kado_client`

`shared-ctx-builder.py` imports the client as `kado_client`, a second module object with its own
exception classes. `source_baselines` catches `lib.kado_client.KadoError`; an error of the other
class would pass it and end the run.
