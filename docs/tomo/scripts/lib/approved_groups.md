# WHY: lib/approved_groups.py

> Rationale for decisions in `tomo/scripts/lib/approved_groups.py` (spec 052 T5.5).
> The module finds the text and the place of each tag-handler group a suggestions document showed and the user approved.

## WHY Not From `tag-handler-groups/`

Every run numbers those files from 0, and they carry no run id. A group has the same id in every run, because the id is
made of handler and note. Two things went wrong in Pass 2:

- **An older document.** A capture is not marked while its document is open, so each further Pass 1 composes it again,
  together with what arrived since. A document approved after that inserted the newer text, with captures nobody had
  approved. The newer document then inserted them once more, and the approved text was lost.
- **One document after the other.** A run with fewer groups leaves the files with the higher numbers. A group of the
  same note then found two files, and the text of an applied document went in again.

The coverage check read the same files and said OK.

The numbers from 0 had a third effect, already in Pass 1: when the user had kept the notes of an applied document, the
files that stayed behind stood in the next one, ticked, beside the new text for the same note. Hashi has one switch for
both, because their id is the same.

## WHICH Files Are of This Run (v0.3.0)

`of_this_run` compares them with the routing plan, which triage writes at the start of every `/inbox`. A file written
since then counts. An older one counts only when this run has just its notes for just its target, and nothing newer is
there for it.

WHY not by age alone: the files are written by the model. It has to read a file that is there before it can write it,
and may leave one that already says the right thing. The group would then be missing in the document without a word.

WHY the folder is not emptied: a run without tag-handler notes skips the whole step, so nothing there could do it. In
triage it would also hit a look at the plan by hand, in the middle of a run.

## WHY a Record per Run

The document and the wire show text, note, heading and sources of a group, but not where at that heading the text goes:
`placement`, and for a table or list `resolved_anchor` with the lines it was written for. Guessed from what is shown, a
table row could end below the heading instead of below the head of its table. A new field on the wire was no option in
spec 052. So the reducer keeps the groups exactly as it put them into the document, in `tomo-tmp/tag-handler-runs.json`.

One file, with the run id as a key. The user can edit the id in the document, so it never becomes a file name
(`source_run_ids.md`). The texts are note text, therefore `tomo-tmp/` and not `state/`. `PRIVACY.md` names the file.

## WHEN a Run Goes

After 180 days, at the next write. That is the age at which the record of the texts Pass 1 read goes too
(`source_baselines.md`), and without that the document can delete nothing any more either.

It does not go when the set is built: the user can delete the set and have it built again, or change the approved
document. `reset-tomo-tmp.sh --all` removes the file. `--pass1` does not, because an open document can still need it.

## WHY the Structured Document Counts Too

`suggestions-doc.json` holds the same groups, as long as it is the document's own (same run id). A document from before
this module has no record; when it is the last one, its groups are still there. A later run that stopped halfway has
not replaced it yet either.

## WHY Nothing Is Guessed

Without a usable run id in the document, without a record of its run, or with an id the run never had, the text is
unknown. The group is then handed on as the document describes it, without `composed_block`. `render_source_actions`
turns that into a record instead of an action. The user reads "Not changed" for the note and "Not deleted" for each
source, and the coverage check asks for exactly this record. A source that was to stay anyway gets no line.

The captures are still in the inbox and carry no mark, so the next Pass 1 offers them again. The line says so.

## WHY the Parser Looks It Up

It is the one place that knows the run of the document, for the document and for an edited wire. Renderer and coverage
check get the groups from its output and cannot differ. `of_parsed` still knows the folder for a caller that hands
over a parsed file of its own; the parser names the groups whenever the document has one, and an empty list when all are
declined.

## Two Groups With One Id

Two notes whose paths differ only in punctuation give one id (`tag-handler-group.md`). Taken by the id, the text of a
declined group went in with the approved one. The note tells them apart, and their order when the user has renamed it.
The JSON file has to name both notes for that, see `docs/tomo/scripts/suggestions-render.md`.

## What Is Not Compared

A text the user changed in the document. The text of a group is no decision the document offers
(`suggestions-decision-inventory.json`), Hashi shows it read-only, and the set holds it as it was suggested.
