# WHY: lib/instructions_diff_expected.py

> Rationale for decisions in `tomo/scripts/lib/instructions_diff_expected.py`.
> Both sides of the Pass-2 coverage comparison: `derive_expected` and
> `summarize_actual`. Split out of `instructions-diff.py` (#216). See
> `docs/tomo/scripts/instructions-diff.md` for the module map.

## Why Both Sides Live Together

WHY: `derive_expected` rebuilds what the renderer should emit from
parsed-suggestions.json alone, and `summarize_actual` flattens instructions.json
into the same shape. The count table compares the two, so they must agree on
shape and key conventions. A change to one side usually needs the matching
change on the other, and keeping them in one file makes that pairing visible.

## Why `tag-handler-group.py` Is Loaded Here

WHY: `derive_expected` keys tag-handler deletes on `group_id`, the same slug the
renderer uses. `tag-handler-group.py` is a hyphenated script, so it is loaded
via importlib, resolved relative to `scripts/lib/` the way
`lib/render_actions.py` does it. `group_id` is re-exported from the CLI.

The rationale for each counting rule (the four delete sources, the audio peer,
attachment dedup, extend_moc members) is in
`docs/tomo/scripts/instructions-diff.md`.

## Why an Extension Says Where Its MOC Goes (v0.2.1)

WHY: the check looks for the MOC in the line it was approved for, and only the
approved item knows which one that is. An item without the choice makes the MOC
the parent, as in `lib/render_moc_actions.py`.

## Why Two Items With One Title Are Compared by Action (v0.3.0, spec 052 T3.5)

WHY: every note has an entry of its own, and an entry carries only the title. Compared by title, two notes of one name
would each show the entries of both, and an entry that stands twice for one of them would hide that the other has
none. The entry's first `depends_on` is the note's own action (`lib/render_moc_actions.py`), and that action names the
source of the item. Other ids do not count: an entry in a new MOC waits for the MOC too, which can have the same title.

WHY an entry counts for its `source_note_title` alone: joined entries are gone, so nothing has to be read from the text.
An action that joins two notes is one entry and leaves the second one missing.
