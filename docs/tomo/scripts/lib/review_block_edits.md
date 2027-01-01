# WHY: lib/review_block_edits.py

> Rationale for decisions in `tomo/scripts/lib/review_block_edits.py` (spec 052 T2.5, ADR-9).
> The module connects a `/review` delivery with the log of delivered blocks (`review_block_log`):
> it answers "was this block edited?" for the planners and remembers what a delivery uploaded.

## WHY the Planners Get a Question, Not the Log

`review_section_plan` and `review_actions` do no file I/O. They receive a function and ask it about the
lines they are about to replace. The default is `unknown`, which leads to the question to the user: a
caller that forgets to pass the checker asks once too often and never replaces an edited block silently.

## WHY the Uploaded Texts Are Remembered, Not the Plan

A resumed delivery uploads the texts its first attempt stored, while the plan of that run is rebuilt from the
note as it is then. Only the set and the new note say what was really delivered. Both come from the same
payloads for a fresh and a resumed delivery, so there is one path.

## WHY "Tomo Review" Is Hashed Without the Blank Lines at Its End

A mapped block has two markers, and the lines between them are exactly Tomo's. "Tomo Review" has a start
marker only; its text ends at the next heading of the same or a higher level. The blank lines before that heading are a
separator. Their number differs without any edit: a note without a final newline loses the one Tomo sent, and
text added below the section can add one. Counting them would call such a section edited on every run. A
line added below Tomo's last item does count, because a replace would remove it.

This differs on purpose from `expected_section_sha256`, which hashes the whole span: that hash guards the few
moments between Tomo's read and Hashi's write, where every change counts.

## WHY the Log Path Comes From `--config`

The log belongs to the instance, like its config. In the container `config/vault-config.yaml` gives
`state/review-blocks.json`. A run on the host or in a test names another config and keeps its log beside that one,
so it never creates a `state/` folder in the repository.
