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
3. Before the last heading of level one or two. The note's title is no candidate.
4. At the end of the note, named by its last lines (`block`, see below).
5. Before the last smaller heading. That heading would be nested under the section, so this is the last choice.

WHY a heading comes before the last lines: there a section takes nothing over, whatever the user writes below in the
meantime. And a Kanban board must end in its settings. The plugin (2.0.51) reads the `%% kanban:settings` block from the
end of the file, and any text below it makes the board lose them. The lanes of a board are `##` headings.

## WHY the Last Lines Can Name the Place

A MOC without a place costs the user the entry: Hashi reports it as failed. But many ordinary MOCs have no `##` and end
in something that is no firm line: a query, hidden settings, an empty item, the same link as further up, or they hold
nothing but a title. Hashi's `block` anchor compares whole lines, without spaces at their end, and takes the first run
that fits.

- **As few lines as make the run the first one.** Every further line is one more that can change before the set is
  applied, and then Hashi does not find the run.
- **One of them holds a letter or a digit.** The end of a code block or a rule alone fits just as well further up, as
  soon as the user adds another one there.
- **The first one is not blank.** The readable file could not name such a run.

A title with nothing below it is such a line too. So `after` a heading stays forbidden without an exception.

A callout at the end needs no rule of its own: its lines are the last lines. The earlier rule named the callout, also one
with a type that Hashi's pattern does not know, such as `[!multi-column]`.

## WHY an Editable Callout Is No Place

It is where entries go, so the entries stand below it. A section at the callout would take them all over, in every MOC
from the shipped template.

## WHY the Entries of the Same Set Count

One set can also write entries without a section into the MOC, wherever they stand in the document. The builder gives
the sections the smaller ids, and Hashi runs the entries by id.

- **At the end of the note** both can go after the same line, and the later one comes to stand above. That must be the
  entry.
- **Before the footer** the entry would stand in the section. In the MiYo profile the footer callouts are editable, so it
  can go below the very callout the section goes before; without an editable callout it goes right above it. The
  resolver therefore places these entries first and names their callouts and lines, and no section goes above one of
  them.
- An entry that goes into a callout stays in it. One right below a heading is safe, because a section goes before a
  heading, or below a title that has no entries.

Known limit: an entry that another run has written first. The note of the section could not be filed, and the set is
applied again later; or another set for the same MOC came first. At the end of the note the section then takes that entry
in, and after another set also before the footer. Before a heading it cannot happen.

## WHICH Callout Is the Footer

- **Only callouts, blank lines and rules follow it, up to the end of the note.** An entry, a table row or a text below
  it would stand under the new section. A callout of a footer type at the top of a MOC is navigation (`up::`), so what
  follows must be looked at to the end, not only to the next heading. Every type counts as a callout, as in Obsidian; a
  plain quote is a text.
- **Hashi finds it first.** Hashi compares type and title without regard to case and takes the first one outside code.
  Of two equal callouts it would write at the upper one, whatever was checked here. It knows only types of letters,
  digits and `_`.
- **It can be seen.** Hashi does not know comments, and nobody would see the entry.

If one of these fails, the next place decides. With a heading between the footer callouts (`## Related` in the shipped
template) only those below it are the footer, and the section goes below that heading.

## WHAT Obsidian Does Not Show

Obsidian 1.15.0's own parser (`worker.js`, run in Node), which makes the reading view and the index, says:

| In the note | What it hides below its line |
|---|---|
| `%%`, `<!--` or `$$` begins a line, after three spaces at most | Everything up to its closing mark. Never closed: everything to the end of the note, headings too |
| `%%` or `$$` with a further `%` or `$` on that line | Nothing |
| Code marks (three or more `` ` `` or `~`) begin a line | Everything up to a line of at least as many of the same marks. Never closed: everything to the end |
| An HTML tag begins a line | Everything up to a blank line. `<https://…>` is no tag |
| A mark within a line: in prose, inline code, a list item or a callout | Nothing |
| `-->` alone | Nothing |

So a mark counts only when it begins a line, and inline code needs no rule of its own. A comment that is open to the end
never takes the section. A formula ends only at a line whose first `$` is its closing `$$`.

WHY code is read twice: Hashi counts every line that begins with three code marks as a start or an end, Obsidian does
not. Below the last line both must see text: Hashi looks there for the heading when the next entry of the section comes,
and the user looks in Obsidian.

The editor is stricter: it greys everything after an odd `%%`, also after one in prose. The text stays readable there and
the reading view shows it, so the place is kept.

Known limits: lists are not read. What begins in or right below a list item ends with the item, but counts as open here,
which is the careful side. A section can still land in hidden text when it is closed outside of the item, or when a
second mark further down is never closed either. A tag right below a text hides nothing, but counts here.

## WHEN the Last Line Is Firm Enough

Hashi takes the first line that contains the text of a `line` anchor. So the text must stand in one line only, also not
as a part of another. A line without a letter or a digit says too little: a rule, a table's second row, an empty item.
The end of code or of a comment is no such line either; there the last lines name the place, see above. Headings below
the last line are fine when they are of level one or two; a smaller one would be nested.

Template code is another text once the MOC exists, so in a template it names no place. In a MOC that exists it is a text,
but Templater can still replace it. There it counts only among the last lines, when nothing better is left.

## WHY No Place Is an Answer

An empty file has nothing Hashi could find. Below HTML, or below a mark that is never closed, nobody would see the
section. Without a heading every place is a guess then. The anchor stays empty, Hashi reports the entry when the heading
is missing, and the readable file says "where it fits".
