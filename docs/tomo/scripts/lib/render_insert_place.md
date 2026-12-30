# WHY: lib/render_insert_place.py

> Rationale for decisions in `tomo/scripts/lib/render_insert_place.py` (spec 052 T4.5, PRD F2-AC1).
> Where a block goes, for each kind of anchor of an `insert_under_marker`.

## WHY the Words Depend on the Anchor

When the renderer was written, every such action had a heading as its anchor. Two more came, and the words stayed:

- A relationship line that a note does not have goes into its `[!connect]` callout (ADR-7). The file sent the user to "the
  section under `[!connect] Links`". They wrote a bare `up:: [[Rest]]` into the text below, where it belongs to no callout.
- A row that goes on top of a table is anchored on the two lines above it. The file called them a heading line, and
  because they are two lines, they broke the heading of the entry and the code around them.

## WHY "Put `> ` before each line of the block"

The block is shown as the set holds it. Hashi puts the `> ` before each line when it writes into a callout. Without it
the line ends the callout.

## WHY the Last Line That Begins With `>`

It is where a callout ends for Hashi and in Obsidian. "The last line of its body" left open whether an empty line below
belongs to it.

## WHY Both Lines of a Table and "One Right Below the Other"

The separator alone stands in every table of a note. The two lines together name one table, and the row goes below the
second. WHY "as the first row": the entry is the newest one, and it goes above the rows that are there.

## WHY the Heading of the Entry Holds the First Line Only

The heading has to stay one line. Hashi finds the box of an action below the line that begins with `### <id>` and a space
(`peerCheckboxSync.ts`); it still found it when the heading was broken, but the rest of the anchor stood above the box as
text. The place itself is named in full below.

## WHY Words for Places No Producer Sends

The schema allows a line as anchor, and a callout or a block with every placement. The fault here was a word that fits one
kind and was used for all, so none is left to that word. A heading keeps its sentences.
