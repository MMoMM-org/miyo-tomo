# WHY: lib/review_doc_read.py

> Rationale for decisions in `tomo/scripts/lib/review_doc_read.py`.
> The module is the one reader of the review document for every Pass 2
> command (spec 045 T4.2): `review-doc.py parse`, `review-instructions.py
> preview` and `deliver`.

## WHY One Reader for Three Commands

`parse` reports counts, `preview` shows the section, `deliver` lands it. All
three must see the same items with the same `edited` and `deleted` answers,
and those answers depend on handing `meta.json`'s `pass1_links` map to
`review_doc_parse.parse_document` (docs/tomo/scripts/lib/review_doc_parse.md,
"WHY edited Is Structural"). `review-doc.py` held that as a private
`_read_document` plus a few lines of meta lookup; copying them into the
second script would be the day the copies drifted. The reader moved into
this lib with its body unchanged; `review-doc.py parse` calls it, and a test
patches `parse_document` to prove both scripts pass the map.

## WHY It Returns the `modified` Time

`deliver` marks the document as the last step with a guarded write; the
guard must be the `modified` of the text the delivery was built from, not a
later read. The reader is the only place that read that text, so it carries
the stamp along with it.

## WHY `doc_path_of` Is Separate

The path comes from `meta.json` or from the caller (`--doc-path`, the
`start` listing's path for a renamed document). Deciding which is a
one-liner the scripts share; keeping it next to the reader makes the
`not-found` answers of the scripts identical: no path, or nothing at it.

## WHY Kado Failures Map the Way They Do

A missing document is a normal answer (None → `not-found`); a refused key or
a dead connection is `review_vault.Stopped` with the SDD's error kinds, so
the scripts' one `Stopped` handler prints `status: stopped`. Any other
read failure is also a stop: a Pass 2 command cannot guess at the document.
The mapping is `review_vault.kado_stops`, shared with the script's own
reads, so the reader and the script cannot stop for different reasons on
the same failure (docs/tomo/scripts/review-instructions.md, "WHY the Kado
Stop Mapping Is One Helper").

## WHY `pass1_counts` Is Summed Whole (spec 046 T4.2)

With a mapping `pass1_counts` holds the section keys (`s1`, …) beside the
group keys. The reader sums every integer value, so the total handed to the
parser as `pass1_total` counts section items too; summing only known group
names would undercount and report sections' items as never written. Group
words and row ids cannot collide, so no key needs to be told apart here.

## WHY `pass1_sections` Is Handed Over As It Stands (spec 046 T4.3)

The parser reads the user's mapped sections only when `meta.json` lists the
keys Pass 1 rendered (`pass1_sections`, written by `review-doc.py write`
with a mapping only). The reader hands the value over unchecked: the parser
decides what a usable list is (anything but a list means no mapping, spec
045's grammar), so `parse`, `preview` and `deliver` can never disagree on
whether a document has sections. Its reasons are in
`docs/tomo/scripts/lib/review_doc_parse.md`, "WHY Sections Are Read Only
When meta.json Expects Them".

## WHY a Record Can Be Made From the Document (spec 052 T5.0)

`meta.json` lies in `tomo-tmp`, which may be cleaned. An approved review without it was listed, and its Resume or
Continue ended in `not-found`, because the path was read from the record only. The listing finds the document by its
frontmatter and names its path, so the skill passes it as `--doc-path`, and `read_review` makes the rest of
the record from the document: period, kind, run, mode, and the mapped sections from the `%%sN%%` marks on
their headings and boxes. Without the sections the items under them would be read as an unknown group and not land.

An approved document counts as delivered, because the mark is the last step of a delivery. The review then goes the way of
every delivered one: blocks the note holds are left out, a waiting set is not written over. What is lost is which items
Pass 1 wrote, so `edited` and `deleted` are not counted, and what earlier sets finished.

A path that is not the recorded one is only taken when the document there names this review: `--doc-path` comes from a
model, and a wrong one must not deliver another note. `parse` writes nothing and
shows such a document with its `frontmatter-broken` warning, as before. It also covers a document the user renamed.
