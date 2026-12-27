# WHY: lib/review_block_log.py

> Rationale for decisions in `tomo/scripts/lib/review_block_log.py` (spec 052 T1.5, ADR-9).
> The module keeps the hashes of the blocks `/review` delivered, in `state/review-blocks.json`.

## WHY a Log Next to the Expectation in the Set

`expected_block_sha256` protects a block from edits made after the run read the note. An edit made
before the run is part of what Tomo reads, so the set would replace it without a word. The log
knows what Tomo delivered, and `/review` asks when the note holds something else.

## WHY Three Answers

`False` lets `/review` replace the block without a question, so only a match gives it. `True` and
`None` both lead to the question; they differ in what the user is told. `None` covers blocks
delivered before this log existed or from another instance, a damaged or unreadable file, malformed
hashes, and text that cannot be hashed.

## WHY Five Hashes

A delivered set may never be applied. The note then still holds an older delivery, which is not
an edit. Five cover several repeated runs for one period. A block older than that leads to one
unneeded question.

## WHY No Expiry

The design gives the entries no time. The file grows by a few hashes per reviewed period, and an
old review may be run again at any time.
