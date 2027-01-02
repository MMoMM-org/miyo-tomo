# WHY: lib/connect_meta.py

> Rationale for decisions in `tomo/scripts/lib/connect_meta.py` (spec 053 T2.5, F9-AC1, F9-AC3, F9-AC5).
> Owns `tomo-tmp/connect/<stem>/`, the working files of one `/connect` run, and the list of unfinished runs.

## WHY an Own Stage Root, but Shared Code

`/connect`, `/amend` and `/note` each list their own unfinished work. A shared root would make each list the runs of the
others as damaged. So the folder is separate (ADR-1).

The rules are not. Stem names, free stems, the two inbox files, `payloads.json` and the state fields are the same as in
`/amend`, so they come from `lib/amend_meta.py`. A second copy could start to differ, and then a resumed delivery
would write a file twice.

## WHY meta.json Holds No Note Text

It is the file that is listed, and its fields go to stdout. It holds identity, paths, steps and one hash. Note text lies
only in the other files of the stage, and they go with the stage.

`target` and `inbox` must be vault paths when the file is read. A damaged file must not lead a read or a write
anywhere else.

## WHY meta.json Is Written Last

A stage without a usable `meta.json` is listed as stale and can only be dropped. So the file says that the stage is
complete:

- `fill_stage` writes the other files first. When one cannot be written, the whole stage is removed.
- `restem_stage` copies the files first, then writes `meta.json`, then removes the old `meta.json`, then the old stage. A
  crash before the new `meta.json` leaves the old run complete. (`/amend` writes `meta.json` first: its new stage would
  look complete without its files.)

The old `meta.json` goes before the rest of the old stage. A folder that cannot be removed is then stale and can only be
dropped. With its `meta.json` both runs could be delivered, and two sets would hold the same changes. When the old
`meta.json` itself cannot be removed, the new stage goes instead. One gap is left: two files cannot change in one move, so
a process that is killed between the new `meta.json` and the old one leaves both runs.

Each single file is replaced in one move, so a reader sees the old or the new text, never a part.

## WHY a Frozen Run Cannot Get a New Stem

After a step landed, or may have landed, a file with the old name can be in the inbox. Under a new name the run would
write a second set for the same changes.

## WHY landed, unsure and reopen Are Three Questions

`deliver` records a step as failed before it uploads, so "failed" means "failed, or landed without an answer".

- `landed` names only what is known to be in the inbox.
- `unsure` names the one file that may be there. Only Kado can tell, so the caller asks. `drop` needs it too: a file
  that reached the inbox must be named (F9-AC3).
- `reopen` is for the answer "the file is not there". Then nothing of this run is in the vault, and the user may
  change it again. It does nothing once a step is done, or when the second file is the unsure one: the first was
  written before it.

## WHY the Hash of picks.json Is Called staged_sha256

It answers the same question as in the two other commands: is this what the user saw? With the same name the shape check in
`lib/amend_meta.py` works for it. Before the first `mark_proposed` nothing matches.

The hash comes from the caller, who has read the file already. An empty one says that the stored list belongs to no
`picks.json`.

## WHY items.json Is an Object

The stage checks only that `items` is a list of objects, because it counts them. Everything else in the file belongs
to `lib/connect_items.py`, such as the next free number: a number is never given twice in a run, also when its item is gone.

## WHY a Damaged items.json Does Not Make the Run Stale

The run may have landed a file already, and finishing it needs `payloads.json`, not the items. So the run stays in
the list, with `items: null` for "not known". No items yet is `0`.

## WHY Errors Name the File and the Class Only

The text of a JSON or Unicode error can carry the text it failed on. So `MetaError` gives the file name and
the class of the error, and is raised without the original error attached to its output.

## WHY Files Are Read as Bytes

Python turns `\r\n` into `\n` when it reads a file as text. `note.md` must be the note as read, because the places in it are
compared with the vault again.

## WHY File Names Come From a Fixed List

`write_file` and `read_file` accept only the names of the design. A name from the model can then never reach a path outside
the stage. They take the folder, not the stem, because in step 2 `/note` keeps the same files in its own
draft folder.
