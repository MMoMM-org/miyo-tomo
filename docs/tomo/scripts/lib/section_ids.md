# WHY: lib/section_ids.py

> Rationale for decisions in `tomo/scripts/lib/section_ids.py` (spec 052 T5.5).
> The module holds the one rule which number a suggestion is shown under, for every reader of `suggestions-doc.json`.

## WHY One Place

The reducer counts sources in `sections[].id` and suggestions in `actions[].suggestion_id`. The headings, the wire and
Hashi show the second. The two are equal only while every source before it made exactly one suggestion. A source that
only feeds the daily note, one without a usable result, and one with several suggestions each move them apart.

The parser joined identity by the shown number and the places in a MOC by the source's. A note without a Placement line
then took the place of its neighbour, and the document showed nothing of it. Three readers each had their own copy of
the rule before; now `by_heading`, `by_cluster_key` and `heading_of` answer it.

## WHY the Source's Count Stays in the Document

`proposed_mocs[].items` and the renderer's `member_ids` map use it, and its gaps are what they were. Renumbering would
change every stored document to no one's gain. No number the user or Hashi sees changed.

## Documents Delivered Before the Change

They hold both numbers already, so the new reader reads them right. Only the hint behind a tracker's source, `(S02)`,
can name the wrong heading there; no script reads it. A document from before the flat numbers has no `suggestion_id`:
its headings show the section's id, and it is read by that as before.

## WHY a Tracker's Source Can Have No Number

`source_section` is null when the source made no suggestion. The number shown there before belonged to another note or
to none.
