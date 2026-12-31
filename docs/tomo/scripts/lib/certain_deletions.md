# WHY: lib/certain_deletions.py

> Rationale for decisions in `tomo/scripts/lib/certain_deletions.py` (spec 052 T2.3, ADR-2, ADR-8).
> The module decides which text of an inbox source its deletion rests on, and takes the deletions
> without one out of the instruction set.

## WHY Two Texts Can Count

The filed content comes from the text the analysis read, so that hash (`source_baselines`) is the
normal answer: a summary does not hold what the user added later. When a filed note holds the whole
body Pass 2 read, nothing can be lost with exactly that body, so its hash counts instead. It also
counts without a usable record from Pass 1, and when runs recorded different texts: the
content is in the filed note either way.

Several notes can come from one source, each with its own read. The last text that was carried is
closest to what is in the vault. If the source has another text by then, Hashi refuses.

## WHY Whole Lines in One Piece

`Milch` is not carried by a note that says `Milchkaffee`, and lines scattered over a note are not the
user's text. Both sides are compared as `guard_text.body_lines`, the text Hashi hashes, taken from
the note as it was written, after the attachment embeds were rewritten. A rewritten embed therefore
breaks the match and the stricter Pass 1 text counts. An empty body is in every note and proves
nothing.

## WHY a Failed Read or a Missing Note Outweighs Everything

If Pass 2 cannot read a source, the run goes on and the new note has no body. The record of Pass 1
would still match the unchanged source and delete the only copy. The same holds when an approved
note was not made: its source was not confirmed, or its template could not be read. Another section
or a daily entry of that source can still ask for the deletion.

## WHY Text at the Top Keeps the Source (v0.2.0)

Text between two `---` lines at the top counts as frontmatter: it is not in the filed note and no hash covers
it. A body carried whole proves nothing about it, so the cause outranks that, like a failed read. What counts
as text is decided in `text_at_top.md`.

## WHY One Pass Over the Whole List

Four places build deletions, one of them also for the recording. A check in each could be
forgotten in a fifth. So the builders stay as they were and every `delete_source` passes
`withhold_uncertain_deletes`.

It runs before the guards that withhold moves. They report the deletions a move takes with it, and
`instructions-diff` subtracts those reports and `delete_withdrawals` from what it expects. A
deletion in both would be subtracted twice.

A file that is no note has no text to compare. A recording depends on its transcript's deletion
instead, so `action_dependencies.withdraw` takes it out together with it.

## WHY the Hash Is Written Here (v0.4.0, spec 052 T3.4)

The pass that decides whether a deletion may stay knows the text it rests on, so it writes
`expected_body_sha256` in the same step. A deletion of a note cannot stay without a hash: `expected` returns a
hash or a cause, and both missing only for a file that is no note. The builders would each need the registry, and
a fifth one could forget the field. Hashi refuses the whole set for one such deletion.

Tests that call the builders themselves pass their actions through this function too
(`tests/source_hash_helpers.py`).

## WHY the Causes Are Not in `WITHDRAWAL_GUARDS`

That list names passes that dropped an action another one needs. Here nothing is missing; the source
itself is uncertain. The record names its own `cause`, `render_helpers` has the words for it, and
`instructions-diff` accounts for it through `delete_withdrawals` like every other one.

`content-left-out` is given by `render_dependents`, when a change that carries the content over is not in the
set. Its words stand with the others.

## Consequence: Older Suggestions

Suggestions made before this update, or by another Tomo instance, have no record. Of their sources
only those carried whole are deleted; the user reads why the others stay.

## WHY Every Source Is Looked at Before It May Go (v0.5.0, spec 052 T5.5)

Text typed between two `---` lines at the top is in no hash, neither in the record of Pass 1 nor in the one Hashi
compares. Pass 2 saw it only in the sources it reads for a new note. A source that feeds the daily note or a tag
handler, or whose deletion is ticked, went together with that text. `look_at_unread` reads those once, on the complete
list, so no builder can skip it.

It costs one Kado read per source that would be deleted and was not read yet. A source that stays for another reason is
not read. After a lost connection it asks no more: each read would wait for its own timeout, and keeping is the safe side.

A note that is gone keeps its deletion: there is nothing to lose, Hashi takes it as done, and a recording that waits for
it can go. A note Kado does not show stays. Its cause is `unseen-now` and not `unread-now`, whose words speak of a new
note that may lack the text.

What is typed there after the set was built is not found: the fingerprint is shared with Hashi and leaves the place
out. This is an accepted gap (SDD, Known Technical Issues).

## WHY a Made-Up Path Deletes Nothing (v0.6.0, spec 052 T5.5)

`resolve_source_path` puts a display name into the inbox root when it has no path. That was right while inbox notes only
stood there. A namesake has a baseline of its own, so the hash does not stop such a deletion. The builder marks it
(`render_source_actions.GUESSED_PATH`), because only the builder knows where the path came from, and this pass takes it
out with the cause `no-path`. The mark cannot reach a set: Hashi's schema refuses unknown fields. The made-up path is
still used where nothing is lost by it: to read a source, to name a skipped one, and in this report.

## WHY a Note That Was Asked For Holds the Deletion (v0.7.0, spec 052 T5.6)

The box below the daily entries deletes a note although nothing of it is taken. When the user also ticked "Force Atomic Note" and that
note is not made, the source is the only copy of what they want. `delete_box` writes the cause `note-asked` on the record, and
`add_kept` blocks the source with it. The same way takes `text-behind`, for a box with words behind its link (v0.8.0).
