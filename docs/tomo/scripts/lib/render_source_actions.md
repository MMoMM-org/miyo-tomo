# WHY: lib/render_source_actions.py

> Rationale for decisions in `tomo/scripts/lib/render_source_actions.py`.
> The tag-handler insert_under_marker builder and the delete_source builder, with the target gate they share.

## Split Out of `render_actions.py` (#216)

WHY this module exists: `render_actions.py` had grown to 2682 lines. It was split verbatim along its natural seams, and `render_actions.py` re-exports every name moved here. The full module map is in `docs/tomo/scripts/lib/render_actions.md`, section "Module Layout".

ADR-5 made `_tag_handler_group_has_resolvable_target` the single predicate both builders consult. A test patches it once and expects both builders to see the patch. A function resolves names in its own module, so the gate and both builders must live in the same module. That is why the delete builder sits here and not in `render_inbox_actions.py`, and why the test's patch target is `lib.render_source_actions`.

The decisions baked into this code are explained in `docs/tomo/scripts/lib/render_actions.md`:

- WHY the Origin's Delete Waits for Its Attachment Moves (spec 039 T5.2, ADR-10, #186)
- The Delete Bookkeeping Joins on the Note, Not the Filename (spec 034 T5.0b)

## What a Deletion Waits For (spec 052 T2.3, v0.2.0)

WHY the daily actions are in `depends_on` of a source that also became a note: an entry that is not written
exists only in the source. Until now only the moves and attachments were named.

WHY a ticked "Delete source" can name actions: the user can tick it on one section and accept another section
or a daily entry of the same source. Without them the list stays `[]`, which means "delete unconditionally".

WHY the recording names its transcript's deletion as well as everything that one waits for: Hashi may refuse
the transcript because its text changed, and the recording must then stay too. The other ids stay in the
list so that a withdrawal is attributed to the guard that caused it. Hashi deletes in the order of the ids,
so the transcript's comes first.

WHY a source of two tag-handler groups waits for both inserts: it gets one deletion, and that used to name
only the first group's insert.

Whether the text of a source is certain is decided for all deletions in `certain_deletions.md`.

## A Delete Says When Its Path Is Made Up (spec 052 T5.5)

Every place that builds a delete asks `names_its_note`. A path the item carries, or a source with a folder in it, is the
note's own. See `lib/certain_deletions.md`.

## A Group Without a Text (spec 052 T5.5, v0.4.0)

WHY it gets an id but no action: its deletions name that id, and `withdraw_dependents` takes everything out that waits for
a change in `left_out_changes`. So no second rule is needed to keep the sources, also those another section wants to
delete, and each is named to the user.

WHY an empty `composed_block` counts as none: an insert of nothing would let the sources go although nothing of them is
in the note.

## WHY a Deletion Finds Its Insert by Handler and Note (spec 052 T5.5, v0.4.1)

The deletions of a tag-handler group wait for its insert. They were joined by `group_id`, and two notes whose paths differ
only in punctuation give one id: the deletions of both groups then waited for the second insert. When Hashi refused the
first one, for example because the user had renamed the heading, its text was in no note and its source was deleted all
the same. The other way round, one group whose text was missing kept the sources of both.

WHY a list of ids: a document from before v1.74.0 of the reducer can hold two groups for one note, a text of an earlier
run and the new one. A deletion then waits for both.

A pair without an entry still emits no deletion, see "fail-safe" in the code.
