# WHY: lib/note_yaml.py

> Rationale for decisions in `tomo/scripts/lib/note_yaml.py`.
> Used by `moc-tree-builder.py`, `lib/up_parse.py`, `lib/review_doc.py`, `lib/review_doc_parse.py` and
> `lib/render_md.py`.

## WHY `yaml.safe_load` Is Not Enough for a Note

`created: 2024-02-30` is readable YAML, but PyYAML cannot build the date. It raises `ValueError`, and every reader
caught only `yaml.YAMLError`. One such note ended the whole `/explore-vault` run. An impossible time (`25:00:00`) or
number (`0b_`) does the same. The user types these values by hand, so they will come.

## WHY the Values Come Back as Text

An empty mapping would also have stopped the crash, but then the note loses its tags and its title, and a MOC is no
longer described as what it is. Nobody would see why. As text, every value is still there, and the wrong date is shown
as the user wrote it. Readable frontmatter never gets this far: it is what `safe_load` gives, with its types.

In the second reading `2024` is the text `2024`, not a number. YAML merge keys (`<<`) are not resolved.

## WHY Empty Values and `true`/`false` Keep Their Type

`yaml.BaseLoader` alone reads `up: null` as the text `null`. It reads `review_target_exists: false` as the text `false`,
which counts as true: a review without a local record would be put into a note that does not exist. And
`mark_delivered` would write the text back into the document. Both kinds can always be built, so there is no reason to
give up their type. The patterns are taken from `SafeLoader`, so both readings agree on what is empty or boolean.

## WHY a Failure Is a `YAMLError`

An escape such as `"\UFFFFFFFF"` fails while the text is scanned, so the second reading fails too, with `ValueError` or,
in Python 3.11, `OverflowError`. The callers already treat a `YAMLError` as broken frontmatter.

Not covered, as before: a YAML tag written by hand on a value that does not fit (`!!bool x`, `!!timestamp x`) and
thousands of nested brackets. Notes do not hold them.

## WHY Not for Every YAML File

Tomo's config, cache and profile files have rules of their own for an unusable value (see [note_io](note_io.md)).
[source_run_ids](source_run_ids.md) needs every value as text from the start.
