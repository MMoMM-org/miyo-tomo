# WHY: lib/render_io.py

> Rationale for decisions in `tomo/scripts/lib/render_io.py`, the vault reads of the render stage.

## WHY `read_source` Returns None and `note_body` Is Separate (spec 052 T2.3, v0.2.0)

`read_note_body` returned `""` when Kado failed. The caller could not tell that from an empty note, and
the deletion that followed removed the only copy of the text. A reply without `content` counts as a failure
too, as in `source_baselines`.

`certain_deletions` needs the whole text, frontmatter included, because `guard_text` decides itself where
the body starts. `note_body` keeps the older, looser cut for the `{{body}}` token, so rendered notes do not
change. Where the two disagree, the note does not hold the canonical body and the stricter text counts.
