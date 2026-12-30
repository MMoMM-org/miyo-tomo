# WHY: lib/new_section_place.py

> Rationale for decisions in `tomo/scripts/lib/new_section_place.py` (spec 052 T3.5, ADR-4, consumer contract 5).
> Where Hashi writes the heading of a new section, and which placements a section never gets.

## WHY a Section Needs Places of Its Own

The resolver's tier for a MOC with headings puts an entry right below one. `## Sleep` written there takes over
everything that follows: `- [[Old]]` stood under `Key Concepts` and stands under `Sleep` afterwards. So a section never
goes `after` a heading, and never `inside` a callout, which Hashi refuses. `placement_for` holds this rule once. The
builder applies it to what the document says, the resolver to what it leaves in place.

## WHY This Order

1. Before the footer callout, as the suggestions document says. Not when list entries follow the callout under the same
   heading: they would move to the section. Then the next footer callout is tried.
2. At the end of the note, which is what the document says without a footer.
3. Before the last heading of level one or two. A heading further down would be nested under the section, so it is only
   used when there is no other. The note's title is no candidate.

An editable callout still comes first, in the resolver, as for every entry.

## WHEN the Last Line Is Firm Enough

Hashi takes the first line that contains the anchor's text. So the text must stand in one line only, also not as a part
of another. Blank lines, rules, a table's second row and empty items say too little. In code, a comment or a formula a
heading would be text. A template token is another text once the MOC exists. Headings below the last line are
fine when they are of level one or two; a smaller one would be nested.

## WHY No Place Is an Answer

Without a heading and with an unsure last line every place is a guess. The anchor stays empty then. Hashi reports the
entry when the heading is missing, and the readable file says "where it fits".
