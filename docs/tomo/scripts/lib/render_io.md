# WHY: lib/render_io.py

> Rationale for decisions in `tomo/scripts/lib/render_io.py`, the vault reads of the render stage.

## WHY `read_source` Returns None and `note_body` Is Separate (spec 052 T2.3, v0.2.0)

`read_note_body` returned `""` when Kado failed. The caller could not tell that from an empty note, and
the deletion that followed removed the only copy of the text. A reply without `content` counts as a failure
too, as in `source_baselines`.

`certain_deletions` needs the whole text, frontmatter included, because `guard_text` decides itself where
the body starts.

## WHY `note_body` Takes the Frontmatter Rule of `guard_text` (v0.2.1)

`note_body` used to end the frontmatter at the first `---` anywhere, even inside a line. A source
`----\nAlpha\n---\nBeta` was filed as `Beta`. Its body had not changed since the analysis, so the source was
deleted and `Alpha` was lost. `{{body}}` and the deletion check must agree on where the text starts, so both
use `guard_text.after_frontmatter`: fences are whole lines, and an unclosed one is text.

The closing `.strip()` stays as it was: it decides the blank lines around `{{body}}` in every template, and
it removes whitespace only. Line ends inside the text are passed on as read.

## WHY Errors Go Through `error_text` (spec 052 T5.5, v0.2.2)

Kado's own message can hold a heading or a value of a note. See `docs/tomo/scripts/lib/kado_client.md`.

## WHY a Template Is Found by Its Exact Name Only (#332)

A template given without a folder took the first search hit: `Note` could render
with `Meeting Note.md`. It now uses `vault_paths.note_named`; without a match
the item fails with "Template not found by name".
