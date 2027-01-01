# WHY: lib/review_landed.py

> Rationale for decisions in `tomo/scripts/lib/review_landed.py` (spec 052 T5.0).
> The module tells what of a delivered review is in the user's note already. `review_state` asks it once
> the instruction set is gone; the next delivery asks it per block. The states themselves stay in
> `review_state` ([review_state.md](review_state.md), "WHY a Deleted Set Is Judged by the Note").

## WHY the Note Is the Witness

A set disappears for two opposite reasons: Hashi refused it and the user deleted it, or it was applied and the
user, or Hashi's clean-up, removed it. Nothing in the inbox tells the two apart, and Hashi keeps no record Tomo
can read. What an applied set leaves behind is its text in the periodic note, between or below Tomo's markers.

## WHY the Delivery Records Section Keys and Hashes

The user may edit the review document after the delivery, so the document does not say what was sent. The log
of delivered blocks (`review_block_log`) does not either: it keeps up to five hashes per block and not which
delivery sent which. `meta.json` therefore gets `delivered_blocks`, one hash per block of the set that is about to
be written. It is saved with the first step, so a delivery that dies on the way has it too. It holds the
row's id or `review`, and hashes, no heading and no text.

## WHY a Delivery Without the Record Is Built From Its Document

The sets Hashi 0.36.0 refuses for their age come from a Tomo that recorded nothing. If the document was not
edited since, it still gives the delivered text, and the comparison works. Two texts cannot be built from
the document alone: an analysis row, and a section that was put into "Tomo Review", because their
sub-headings come from the setup. Then the answer is "not found", which costs a question. Reading the setup for it
was rejected: `stem_state` would need the config for a case that ends with the first new delivery.

## WHY the Answer Errs to One Side

"Landed" needs every block, unchanged. An edited, moved or missing block gives "not found", also when the set was
applied. A wrong "not found" offers a finished review once more, and the preview then asks before it touches an
edited block. A wrong "landed" would hide an approved review for good.

## WHY Blocks Are Left Out of the Next Delivery

A block is finished when the note holds exactly the planned text, or when an earlier set of the review applied or
dropped that text. The second rule matters when the user worked on the block afterwards: it was
applied, the document still says the same, so there is nothing to ask and nothing to write. It also keeps a
dropped change dropped, and a block the user removed removed. A section whose text the user changed in the
document is not finished and lands again.

The rule only holds for a review that was delivered before (`built_again` in `meta.json`). A rerun with a new
Pass 1 keeps the behaviour of specs 045 and 046.

### WHY the Finished Blocks Are Carried Over

The set at the path is the only place that says "applied" or "dropped", and the next delivery writes over it. Read
from the set alone, the answer was gone on the third delivery: a dropped change was sent again, and an applied block the
user had removed came back. `finished_blocks` in `meta.json` therefore takes the decisions over before the set
goes, and with them every block that only the note showed as finished. It is saved with the first step, so a delivery
that breaks off keeps it.

One hash per section is kept, the last one. With all of them, a text applied once, changed, applied, and changed
back would count as finished while the note holds the other one. A new Pass 1 writes a new record without the field.

What was applied by a set the user deleted, and then removed from the note before the next delivery, left no trace.
It is sent again, and the preview shows it.

## WHY Hashes of the Staged Note

A periodic note that does not exist yet is staged in the inbox. When its set is deleted and the document was edited,
the staged note is out of date and has to be replaced, or the delivery stops with `name-taken` for ever. It is
replaced only when it still is what Tomo wrote, under Kado's `modified` guard. The earlier hashes are
kept, because a delivery can die between saving the record and writing the note.
