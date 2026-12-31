# WHY: lib/one_line.py

> Rationale for decisions in `tomo/scripts/lib/one_line.py` (spec 052 T5.5).
> The module puts each text the analysis wrote on one line, before the suggestions document is made of it.

## WHY

The document has one line per text: a summary, a reason, an entry for the day. The analysts write these texts as JSON, and
nothing there forbids a line break; an entry is "a cleaned summary", and a list makes several lines of it. The rest of the
text then began a line of its own, and every reader of the document took it for what it looked like:

- `## Notes` ended the part, and the tick below it was lost without a word.
- `### T5.5 done` began a suggestion without a source, and the coverage check stopped the document for good.
- `- [x] Approved …` approved the document.
- `- 10:00 — other` in an entry was one entry more than there is a source for, and `suggestions-render.py` stopped. There
  was no document at all.

A measurement with 48 such lines found this for every text of the analysis that the document shows. The analyst is asked for
one sentence, but a request is no guarantee.

## WHY in the Reducer, and for Every Text

It is the one place where the texts come in, before the page, the structured document and the JSON file are made of them, so
all three say the same. A list of the keys that hold free text would have to grow with every new field.

## WHY the Text Changes

An entry for the day is one line of a list there. A second line was never written: the reader of the document took the first
one and dropped the rest. Now the words are kept, with a blank for the line break. A text without a line break is not touched,
not even two blanks in it.

## WHY So Many Characters

`str.splitlines` also ends a line at a form feed, at U+0085, U+2028 and some more, and all readers of the document use it.

The text of a tag handler is not put on one line. It is meant to have several; see `tag_handler_doc.md` for how it is read.
