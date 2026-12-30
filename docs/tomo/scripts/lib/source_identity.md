# WHY: lib/source_identity.py

> Rationale for decisions in `tomo/scripts/lib/source_identity.py` (spec 052 T5.5).
> The module says which inbox note a part of an approved suggestions document is about, for every join in the parser.

## WHY Not by Name

Force Atomic Note, the approved sections, the skipped ones and the Force Atomic document were joined by the name the
document shows. With `a/Rest` and `b/Rest` in one run, a tick for the first also promoted the section of the second: a
note nobody had approved was filed and its source deleted. The other way round, an approved `b/Rest` made the tick for
`a/Rest` look done, and its accepted log entry then deleted the source without the note that was asked for.

## WHY the Link Counts Beside the Structured Document

The document shows the path in the link as soon as two notes of a run share a name. So two notes are told apart even
when neither the structured document nor the wire is there. This only joins; a deletion still needs the path from the
structured data (`render_source_actions`).

## WHY a Bare Name Can Be Enough

When everything known about the run has one note of that name, the name means that one. That also keeps documents
without any path working. When several are known, the answer is None, nothing is promoted, and `unclear_sources` gives
the user a line under "Not changed". A daily entry in that state has no path either, so its source is not deleted.
