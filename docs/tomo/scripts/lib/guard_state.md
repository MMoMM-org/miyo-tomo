# WHY: lib/guard_state.py

> Rationale for decisions in `tomo/scripts/lib/guard_state.py` (spec 052 T1.5, stale-write guards).
> The module reads and writes the JSON files of `source_baselines`, `review_block_log` and `approved_groups`.

## WHY a Module of Its Own

All stores need the same read, the same handling of a damaged file and the same atomic write.
`lib/squelch.py` has the pattern, but tied to its own entries. The write itself is
`note_io.atomic_write_text`, so no further copy of it exists.

## WHY Damage, Read and Write Errors Never Raise

The files make Tomo certain about something; without them it is uncertain, and the callers then
take the safe way: no deletion, no insert, or a question. A run that stops would be the larger loss. A
missing file is normal on a new instance and gives no warning. A damaged one is named on every
read and replaced by the next write. A file of another version counts as damaged, because its
entries cannot be trusted to mean the same.

## WHY an Unreadable File Is Not a Damaged One

Missing permission, an input/output error or too many open files say nothing about the content.
Treated as empty, an intact file would be overwritten: all other entries would be lost, and a
second record by the same run would no longer meet its first hash and would certify another text.
So `load` answers `None` instead of an empty mapping, and the callers save nothing. The run goes
on without the new entries. A state folder that is really a file belongs here too.

## WHY a Failed Write Only Warns

When the write fails, the old file stays. The warning names the path and the error class only.

## WHY ASCII Escapes in the File

A vault path that carries a lone surrogate cannot be encoded as UTF-8 and would stop the write
for all the others. Umlauts in paths therefore appear as `\u00e4` in the file.

## WHY the Age Stands Here (v0.2.0, spec 052 T5.5)

What Tomo keeps under a run id goes after 180 days. The record of the texts Pass 1 read and that of the tag-handler
groups belong to the same document, so one must not outlive the other. The reason for the number is in
`source_baselines.md`.
