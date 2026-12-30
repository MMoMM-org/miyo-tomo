# WHY: lib/new_section_place.py

> Rationale for decisions in `tomo/scripts/lib/new_section_place.py` (spec 052 T3.5, ADR-4, consumer contract 5).
> Where Hashi writes the heading of a new section, and which placements a section never gets.

## WHY a Section Needs Places of Its Own

The resolver's tier for a MOC with headings puts an entry right below one. `## Sleep` written there takes over
everything that follows: `- [[Old]]` stood under `Key Concepts` and stands under `Sleep` afterwards. So a section never
goes `after` a heading, and never `inside` a callout, which Hashi refuses. `placement_for` holds this rule once. The
builder applies it to what the document says, the resolver to what it leaves in place.

## WHY This Order

1. Before the footer callout, as the suggestions document says.
2. At the end of the note, which is what the document says without a footer.
3. Before the last heading of level one or two. A heading further down would be nested under the section, so it is only
   used when there is no other. The note's title is no candidate.

An editable callout still comes first, in the resolver, as for every entry.

## WHICH Callout Is the Footer

- **Only callouts, blank lines and rules follow it, up to the end of the note.** An entry, a table row or a text below it
  would stand under the new section. A callout of a footer type at the top of a MOC is navigation (`up::`), so what
  follows must be looked at to the end, not only to the next heading. Every type counts as a callout, as in Obsidian; a
  plain quote is a text.
- **Hashi finds it first.** Hashi compares type and title without regard to case and takes the first one outside code.
  Of two equal callouts it would write at the upper one, whatever was checked here.
- **It stands in no comment.** Hashi does not know comments, and nobody would see the entry.

If one of these fails, the next place decides. With a heading between the footer callouts (`## Related` in the LYT
layout) only those below it are the footer, and the section goes below that heading.

## WHAT a Comment or a Formula Hides

Obsidian 1.15.0's own parser (`worker.js`, run in Node), which makes the reading view and the index, says:

| In the note | What it hides below its line |
|---|---|
| `%%`, `<!--` or `$$` begins a line, after three spaces at most | Everything up to its closing mark. Never closed: everything to the end of the note, headings too |
| The same with a further `%` or `$` on that line | Nothing |
| A mark within a line: in prose, inline code, a list item or a callout | Nothing |
| `-->` alone | Nothing |

So a mark counts only when it begins a line, and inline code needs no rule of its own. A comment that is open to the end
never takes the section. A formula ends only at a line whose first `$` is its closing `$$`.

The editor is stricter: it greys everything after an odd `%%`, also after one in prose. The text stays readable there and
the reading view shows it, so the place is kept.

Known limit: a comment inside a list item ends with the item. Lists are not read here, so such a mark counts as open,
which is the careful side. A section can still land in hidden text when a second comment or formula further down is
never closed either.

## WHEN the Last Line Is Firm Enough

Hashi takes the first line that contains the anchor's text. So the text must stand in one line only, also not as a part
of another. Blank lines, rules, a table's second row and empty items say too little. In code, a comment or a formula a
heading would be text. A template token is another text once the MOC exists. A line that begins with HTML (`</details>`,
`<br>`) takes a heading right below it into the HTML, so Obsidian shows none. Headings below the last line are fine when
they are of level one or two; a smaller one would be nested.

## WHY No Place Is an Answer

Without a heading and with an unsure last line every place is a guess. The anchor stays empty then. Hashi reports the
entry when the heading is missing, and the readable file says "where it fits".
