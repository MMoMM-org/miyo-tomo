# WHY: lib/new_section_place.py

> Rationale for decisions in `tomo/scripts/lib/new_section_place.py` (spec 052 T3.5, ADR-4, consumer contract 5).
> Where Hashi writes the heading of a new section, and which placements a section never gets.

## WHY a Section Needs Places of Its Own

An entry goes right below a heading or an editable callout, above the entries that are there. `## Sleep` written at that
place takes over everything that follows: `- [[Old]]` stood under `Key Concepts` and stands under `Sleep` afterwards. So
a section never goes `after` a heading, and never `inside` a callout, which Hashi refuses. `placement_for` holds this
rule for what the document says. A place found here brings its own placement.

## WHY This Order

1. Before the footer callout, as the suggestions document says.
2. At the end of the note, which is what the document says without a footer, when its last line alone is enough to find
   it.
3. Before a heading of level one or two, the last one first. The note's title is no candidate.
4. At the end of the note, named by its last lines (`block`, see below).

The module only names these places, the best one first (`section_places`, v0.5.0). Which one a section gets is decided
with all other entries of the set, in `moc_entry_place`: the first place at which nothing of the MOC and no other entry
ends up under the new heading. Until v0.4.0 the module decided alone, from a list of the other entries' anchors. That
list knew callouts and lines, but not what Hashi makes of them one after the other, and two review rounds found sets
where the rule for sections and the rule for entries disagreed.

WHY a heading comes before the last lines: there a section takes nothing over, whatever the user writes below in the
meantime. And a Kanban board must end in its settings. The plugin (2.0.51) reads the `%% kanban:settings` block from the
end of the file, and any text below it makes the board lose them. The lanes of a board are `##` headings.

WHY a smaller heading is no place (v0.5.0): `## Sleep` before `### Notes` takes `Notes` in with all it holds. Until
v0.4.0 this was the last choice, for a MOC without a larger heading and without a visible end. It broke the one rule
this module exists for, so such a MOC has no place now.

## WHY the Last Lines Can Name the Place

A MOC without a place costs the user the entry: Hashi reports it as failed. But many ordinary MOCs have no `##` and end
in something that is no firm line: a query, hidden settings, an empty item, the same link as further up, or they hold
nothing but a title. Hashi's `block` anchor compares whole lines, without spaces at their end, and takes the first run
that fits.

- **As few lines as make the run the first one.** Every further line is one more that can change before the set is
  applied, and then Hashi does not find the run. Two longer runs are named after it (v0.5.0), for the set whose own
  entry is the same line as the MOC's last one; `moc_entry_place` takes the shortest that holds.
- **One of them holds a letter or a digit.** The end of a code block or a rule alone fits just as well further up, as
  soon as the user adds another one there.
- **The first one is not blank.** The readable file could not name such a run.
- **A note without any letter or digit is named by all its lines (v0.5.0).** `- ` alone, or a rule: nothing further up
  can fit, because there is nothing further up.

A title with nothing below it is such a line too. So `after` a heading stays forbidden without an exception.

A callout at the end needs no rule of its own: its lines are the last lines. The earlier rule named the callout, also one
with a type that Hashi's pattern does not know, such as `[!multi-column]`.

## WHY an Editable Callout Is No Place

It is where entries go, so the entries stand below it. A section at the callout would take them all over, in every MOC
from the shipped template.

## WHY the Entries of the Same Set Are Not Read Here

One set can also write entries without a section into the MOC. Whether a section takes one of them in depends on what
Hashi has written by then, so it is checked on the applied set: `docs/tomo/scripts/lib/moc_entry_place.md`.

Known limit: an entry that another run has written first. The note of the section could not be filed, and the set is
applied again later; or another set for the same MOC came first. At the end of the note the section then takes that entry
in, and after another set also before the footer. Before a heading it cannot happen.

## WHICH Callout Is the Footer

- **Only callouts, blank lines, rules and headings of level one or two follow it, up to the end of the note.** An
  entry, a table row or a text below it would stand under the new section. A callout of a footer type at the top of a
  MOC is navigation (`up::`), so what follows must be looked at to the end, not only to the next heading. Every type
  counts as a callout, as in Obsidian; a plain quote is a text.
- **A heading of level one or two ends the section, so it may follow (v0.5.0, owner's decision 2026-12-30).** The
  shipped template has `## Related` between its footer callouts, with only callouts below it. Until v0.4.0 only the
  callouts below that heading were the footer, and a new section went below `## Related`, before `[!puzzle]`: among the
  navigation, far from the entries. Now it goes before `[!video] Action Items`, right below the entries. If such a
  heading has a text or an entry below it, it is a content section and the callout above it is no footer, as before. A
  smaller heading would go under the new section, so it does not count.
- **Hashi finds it first, and it can be seen.** Hashi compares type and title without regard to case and takes the
  first one outside code. Of two equal callouts it writes at the upper one. It knows only types of letters, digits and
  `_`, and no comments. Since v0.5.0 `moc_entry_place.fits` says both, for every kind of place alike.

If one of these fails, the next callout of a footer type is looked at, then the next place. In a template a callout or a
heading with template code in it names no place (v0.5.0): `## About {{title}}` is another text in the MOC made from it,
and Hashi would not find it.

## WHAT Obsidian Does Not Show

Moved to `lib/moc_hidden_text.py` in v0.5.0, because the entries without a section need the same answer:
`docs/tomo/scripts/lib/moc_hidden_text.md`.

Since v0.5.1 `Note.hidden` is read when it is first asked for, not when the note is read. `moc_entry_place.fits` reads
a note per trial and asks for a few lines only, often not at all (`docs/tomo/scripts/lib/moc_entry_place.md`, WHAT It
Costs).

WHY code is read twice: Hashi counts every line that begins with three code marks as a start or an end, Obsidian does
not. Below the last line both must see text: Hashi looks there for the heading when the next entry of the section comes,
and the user looks in Obsidian.

## WHEN the Last Line Is Firm Enough

Hashi takes the first line that contains the text of a `line` anchor. So the text must stand in one line only, also not
as a part of another; `moc_entry_place.fits` sees that when Hashi finds the anchor at an upper line (since v0.5.0, also
when the upper line is one that an entry of the same set wrote). A line without a letter or a digit says too little: a
rule, a table's second row, an empty item.
The end of code or of a comment is no such line either; there the last lines name the place, see above. Headings below
the last line are fine when they are of level one or two; a smaller one would be nested.

Template code is another text once the MOC exists, so in a template it names no place. In a MOC that exists it is a text,
but Templater can still replace it. There it counts only among the last lines, when nothing better is left.

## WHY No Place Is an Answer

An empty file has nothing Hashi could find. Below HTML, or below a mark that is never closed, nobody would see the
section. Without a heading of level one or two every place is a guess then. The anchor stays empty, Hashi reports the
entry when the heading is missing, and the readable file says "where it fits".
