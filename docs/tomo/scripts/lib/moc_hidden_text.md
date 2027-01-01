# WHY: lib/moc_hidden_text.py

> Rationale for decisions in `tomo/scripts/lib/moc_hidden_text.py` (spec 052 T3.5, ADR-4, consumer contract 5).
> Which lines of a note Obsidian does not show as text, so that no MOC entry and no new heading is written there.

## WHY a Module of Its Own (v0.1.0)

The rule lived in `new_section_place` and served new sections only. An entry without a section went after the last line
of the MOC whatever that line was: into the properties, a query or a comment (spec 023, tier 4). Both kinds of entry need
the same answer now, and so does the check of the applied set in `moc_entry_place`.

## WHAT Obsidian Does Not Show

Obsidian 1.15.0's own parser (`worker.js`, run in Node), which makes the reading view and the index, says:

| In the note | What it hides below its line |
|---|---|
| `%%`, `<!--` or `$$` begins a line, after three spaces at most | Everything up to its closing mark. Never closed: everything to the end of the note, headings too |
| `%%` or `$$` with a further `%` or `$` on that line | Nothing |
| Code marks (three or more `` ` `` or `~`) begin a line | Everything up to a line of at least as many of the same marks. Never closed: everything to the end |
| An HTML tag begins a line | Everything up to a blank line. `<https://…>` is no tag |
| `<pre>`, `<script>` or `<style>` begins a line | Everything up to its closing tag, blank lines too. Never closed: everything to the end |
| A mark within a line: in prose, inline code, a list item or a callout | Nothing |
| `-->` alone | Nothing |

So a mark counts only when it begins a line, and inline code needs no rule of its own. A comment that is open to the end
never takes a place. A formula ends only at a line whose first `$` is its closing `$$`. A blank line is one of spaces and
tabs: a line of one non-breaking space ends no HTML.

The editor is stricter: it greys everything after an odd `%%`, also after one in prose. The text stays readable there and
the reading view shows it, so the place is kept.

## WHY Some Marks Are Read Both Ways

What a tag or a formula mark opens depends on the line above it, and the old single reading erred to the unsafe side:
it took hidden text for visible.

| In the note | Obsidian |
|---|---|
| `<br>` right below a text, then `%%` | The tag continues the paragraph and is no HTML. The comment begins |
| `<div>` right below a text, then `%%` | HTML begins and takes the `%%` in. No comment |
| `<b>text`, then `%%` | A paragraph. The comment begins |
| A tag, then a line of `---` or `===` | A heading with the tag as its text. No HTML |
| `$$` right below a list item, or below a line that continues one | No formula. A second `$$` further down begins one |
| `<pre>` right below a list item | No HTML |

Telling these apart needs the paragraphs, the lists and the names of all block tags, which is Obsidian's parser again.
Instead every such mark is read both ways: once as opening, once as plain text. A line counts as hidden when one reading
hides it. With several such marks every combination is read, because the second mark means something else when the
first one is closed. Up to eight marks that is at most 256 readings of a short text; above that only three are taken
(all open, the tags closed, all closed), which a note full of formulas needs to keep any place at all.

WHY a mark that is read as closed keeps closing: `$$` below a formula's last line looks like a mark in doubt, and is
the end of the formula. The private character before it stops it from opening only.

WHY a formula below a plain text is not in doubt: it opens there, always. If it were, a note with one formula below a
sentence would lose its end: the reading in which the first `$$` is text makes the closing one open to the end.

WHY the formula marks of one list item are read alike: `$$`, a line, `$$` right below an item are all its text, or a
formula. Read apart, the reading "first one text, second one opens" would hide the rest of every note that has a
formula in a list. A heading, a quote, a table, code or a tag ends the item's text, and a mark below it opens again.

Measured on 100,000 random notes of such marks, each with an entry appended, against Obsidian's parser: 53 were shown
for Tomo and hidden in Obsidian (0.05 %; 4.9 % before v0.1.0), all with a comment, code or HTML inside or right below a
list item. About 9 % were hidden for Tomo only, which costs a place and no entry.

WHY `hides` beside `hidden` (v0.2.0): `moc_entry_place.fits` wants to know of a few written lines whether one is
hidden, for every place it tries. `hidden` reads all readings to name all lines. `hides` goes through the same parts in
the same order and stops at the first that holds one of the lines. With an open comment near the top that is the first
reading, not the 256th. Both read from `_spans`, so they cannot say different things. The lines of a part are counted on
from the part before: counting from the top for every part took most of the time in a note with many code blocks.

Known limits: lists are not read. What begins in a list item ends with the item, but counts as open here to its closing
mark, which is the careful side. A place can still lie in hidden text when a comment or code begins in a list item and
is closed outside of it, or when a second mark further down is never closed either.
