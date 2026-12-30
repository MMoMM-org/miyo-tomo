# WHY: lib/suggestions_doc_source.py

> Rationale for decisions in `tomo/scripts/lib/suggestions_doc_source.py` (spec 052 T5.5).
> The module picks the structured document that tells the notes of an approved suggestions document apart.

## WHY the Run Is Compared

`tomo-tmp/suggestions-doc.json` belongs to the latest Pass 1 run. A document approved after a newer run was read by the
numbers and names of other notes. Most joins failed then and paths were made up from names; a namesake could be hit.

## WHY the Wire Comes Second

It stands beside the document in the vault, is made from the same data, and holds the paths, the numbers, the places and
the members. A wire of another schema version is not read, as everywhere in the parser. So an older document keeps everything it had, its deletions included. The structured document comes first
because it is what the text was rendered from, and a vault without the wire is as before.

## WHY a Text Without a Run Id Takes the Document

It cannot be compared; Tomo always writes the id. Without one there is no baseline either (`source_run_ids`), so a source
can only go when a filed note holds its whole text.

## When a Path Is Unknown

The user changed the Source line to another note, or took the path out of it while two sources of that day share the
name; or neither file is of the document's run, for example because the wire was deleted from the vault. The deletion is
then left out with the cause `no-path`.
