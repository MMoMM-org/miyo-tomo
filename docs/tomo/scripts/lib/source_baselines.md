# WHY: lib/source_baselines.py

> Rationale for decisions in `tomo/scripts/lib/source_baselines.py` (spec 052 T1.5, ADR-2).
> The module keeps, per inbox source and run, the hash of the body the run read, in
> `state/source-baselines.json`.

## WHY a Registry

A source is deleted after its content was filed. If the user adds text after the analysis, the
deletion would destroy it. Pass 2 runs in another session, sometimes days later, and can only see
the current text. The hash from Pass 1 tells whether that is still the text the analysis used.

## WHY Uncertain Means None

A returned hash permits a deletion, a missing one keeps the source. So every doubt gives `None`:
no entry, a null entry, a malformed hash, runs that recorded different hashes. A run without an
entry for the path is ignored instead, because it did not process the source.

An unreadable source is stored as null rather than left out. Left out, it would look like a run
that had nothing to do with the source, and the hash of another run would count for it.

## WHY a Second Record by the Same Run Can Only Lose Certainty

A run may call `record` again for the same path, for example on a retry. The analysts may have
started after the first call, so nothing shows which of the two states they read:

- same hash: the baseline stays;
- different text, or the second read fails: null;
- the first read failed and the second succeeds: still null. The text may have been edited after
  the analysts read it.

Null stays null for the rest of the run. The cost is a source the user deletes by hand; the
alternative could delete text no analyst saw. A new run gets its own entry.

`record` returns only paths that could not be read in this call. A path that lost its baseline
through different texts is not in the list; Pass 2 reports it as "Not deleted".

When the registry itself cannot be read, `record` stores nothing and the old entries stay (see
`guard_state.md`). A hash this run recorded earlier then still counts, even if this call read
another text. Hashi compares it with the body before it deletes.

## WHY an Empty Reply Is Not an Empty Note

`KadoClient` returns `{}` when Kado sends no payload. An existing empty note has a `content` of
`""` and gets a hash; a reply without `content` counts as not read.

## WHY Only Kado and Encoding Errors Are Caught

One source must not stop the run, so every `KadoError` counts as not read, and so does text that
cannot be encoded for the hash. Anything else is a bug and is raised.

## WHY 180 Days, and Undated Entries Go

Suggestions are approved within days. Runs older than 180 days are dropped for all paths on every
write, so the file does not grow forever. An entry without a usable time could never expire, so it
goes too.

A dropped entry no longer takes part in `lookup`. Without any other entry there is no baseline and
no deletion. If the dropped entry was null or held another hash, the hash of a remaining run can
count where the result was `None` before. What holds in every case: Hashi deletes only when the
current body equals the surviving hash, so text changed since that run's read is not deleted.

## WHY `why_uncertain` Beside `lookup` (T2.3, v0.2.0)

`lookup` answers only "certain or not", which is all a deletion needs. The user is told why a source stays,
and "no record", "not readable" and "read with two different texts" are different answers. Both functions
read the same set of hashes, so they cannot disagree.

## WHY Text at the Top Is Stored as Null With a Reason (v0.3.0)

The hash covers the body only. When the source also has text between two `---` lines at its top
(`text_at_top.md`), a returned hash would permit a deletion that loses it. Null blocks the deletion in every
reader, also one that does not know the reason. `"why": "text-at-top"` lies beside it, because "could not be
read" would be the wrong words for the user. The source is not in the list `record` returns: it was read.

Within a run the reason stays, like null itself, even if a second read finds the text gone.
