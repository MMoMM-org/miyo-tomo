# WHY: lib/moc_entry_place.py

> Rationale for decisions in `tomo/scripts/lib/moc_entry_place.py` (spec 052 T3.5, ADR-4, consumer contract 5).
> One decision for all entries that a set writes into one MOC: with a new section, without one, from an extended MOC.

## WHY One Placement Instead of a Rule per Kind

Until v0.9.1 of `render_resolve` an entry without a section got its anchor from `_pick_anchor`, a section from
`section_place`, and a list of anchors connected the two. Each rule was right alone. Together they failed twice in
review: a section took over the entry below the same callout; an `extend_moc` entry ran before the section and was
taken over; a line anchor was found in the section that had just been written.

What must hold is said about the MOC after Hashi has applied the set:

- A. Nothing that stood in the MOC, and no entry without a section, stands under a new section.
- B. Every entry can be seen: not in properties, code, a query, a comment, a formula or HTML.
- C. Every anchor is found at the place that was meant, also after the earlier actions of the set.
- D. Without a safe place the anchor stays empty, and Hashi reports that entry alone.

So the module checks exactly that. The places are named in the order of choice, and `fits` applies the set with
`hashi_link` and reads the result. A rule that is forgotten in a list of places cannot break A to C any more; it can only
cost a place.

## WHY the Entries Without a Section Are Placed First

They had their places before sections existed, and a user's MOC must not change its habits because one entry of the set
brings a section. So their place is chosen first, and a section then takes the first of its places that leaves them
alone. A section gives way, never the reverse.

Hashi writes the sections first all the same (`render_moc_actions` gives them the smaller ids). `fits` runs the entries
in that order, whatever order they were placed in. So the trial for the entries already holds the sections that Hashi
will write without any anchor, because their heading exists. When the sections are placed, an entry whose anchor a new
section has taken would land in that section, which the trial refuses.

## WHY the Lists of Places Do Not Ask What Hashi Finds

`entry_places` and `section_places` name places by what the note is made of: callouts, headings, the last lines.
Whether Hashi takes that very callout (and not an upper one of the same name), and whether Obsidian shows the place,
is asked once, in `fits`, for every kind of place. The lists of v0.4.0 asked it per kind, each with its own condition,
and one was missing where a callout stood in a comment. Only two things stay in the lists, because the applied text
cannot tell them: template code in an anchor, and what may follow a footer.

## WHERE an Entry Without a Section Goes

The four choices of spec 022 and 023, each now only where Hashi finds it and Obsidian shows it:

1. Below an editable callout: `blocks` first, `connect` last, the others between, each group from the top. The entry
   keeps its placement (`after`, or `inside` from Pass 1).
2. Below a content heading (H2 to H6 before the footer), one named Key Concepts, Concepts or Notes first.
3. Before a footer callout.
4. At the end of the note.

What changed in v0.1.0:

- **The end of the note is a safe place or none.** It was the last line that is no heading, whatever it was. With
  properties and a title, or properties only, that line was the closing `---` or a property: the entry broke the YAML.
  Below a query or a `%%` block the entry landed inside it, because a `line` anchor matches the first line that
  contains the text. Now the end is named as for sections (`new_section_place.last_line`, `last_lines`): one line that
  occurs once, or the last lines as a `block`. A MOC that is nothing but a title has a place for the first time.
  Three runs of last lines are offered, each one line longer: an entry of the same set can be the very line that ends
  the MOC, and then the shortest run is found further up.
- **A callout or a heading must be the one Hashi finds.** Hashi takes the first one of a name, also one in other
  letters, and a heading at any level. If another one comes first, the name is no anchor.
- **It must be seen.** Hashi finds a callout in a comment; Tomo found one in code, which Hashi skips. Both are passed
  over, and the next one of the list is tried. Until now only the best callout and the first heading were looked at.
  Both are said by `fits`, not by the list.
- **In a template, template code names no place.** `## About {{title}}` has another text in the MOC.

## WHAT `fits` Checks

- An anchor chosen here is found, at the line it was chosen for. `hashi_link.apply` names the line of the note before;
  two lists carry for every line of the changing text its line in the MOC and the entry that wrote it.
- The lines written for a chosen anchor are not hidden for Obsidian (`moc_hidden_text`), which covers the properties
  and code. What Hashi alone takes for code needs no check here: it finds no callout and no heading there, and the end
  of the note is checked for it where it is named.
- No line of the MOC and no entry of another kind stands under a heading that a section placed here wrote; only that
  section's entries do, directly under it. Lines in a callout do not count: an entry that goes into a callout stays in
  it, and the footer callouts below a section are no entries. A blank line and a rule are no text.

WHY a place is tried twice for a section: when the MOC has the section's heading, Hashi adds the entry there and the
anchor is not used. It stays in the action for the case that the heading is gone by then. So the place must also hold
with the heading missing, and the second trial gives the section a name no note has.

WHY only the headings of sections placed here count: Pass 1 can name a heading for a section itself (`before` it). If
that takes something over, no place of another section can mend it, and that section must not lose its place for it.

WHY an entry with an anchor from Pass 1 is applied too, but not checked: it changes the note the others are written
into. Its own place is Pass 1's decision.

## WHAT It Costs

One trial per place, each a pass over the MOC per entry. A set has a handful of entries per MOC and a MOC a few hundred
lines. 8,000 random sets are placed in about two seconds.

The dear part of a trial is the question what Obsidian hides: a note with eight marks of doubt is read 256 times
(`moc_hidden_text`). In v0.1.0 every trial asked it for the whole note, and asked it first. A long MOC with an open
comment near its top, eight `<br>` and many headings has a place per heading, each of them hidden, and one entry took
25 seconds or more. Since v0.1.1:

- `fits` asks last what is hidden, after the anchors and the headings, which cost one pass each.
- It asks for the written lines only (`moc_hidden_text.hides`), and the answer comes with the first reading that hides
  one. With an open comment that is the first of the 256.
- The entries without a section are tried once per place. The second trial gives a section a name no note has, so
  without a section in `waiting` it is the first trial again.
- `Note.hidden` is read when it is asked for, so a trial that fails earlier does not pay for it.

None of this changes an answer: the conditions are the same, in another order, and each is asked without regard to the
others. Measured too: 30,000 random sets, 14,000 of them with comments, tags and formula marks strewn in, got the same
anchors and the same text as with v0.1.0. The note above went from 25 seconds to 1; a place that fits still costs all
its readings, once.

## Known Limits

- An entry right below a heading can stand right above a formula (`## Notes`, then `$$`). Below a list item Obsidian
  reads the `$$` as text, so the formula is shown as its source. Nothing gets hidden by it. This is as old as the
  heading anchor (spec 022).

- A section whose heading exists is left to Hashi, which takes the first heading of that text. If Obsidian does not
  show that heading (it stands in a comment or in HTML), the entry lands there. No anchor can change that.
- Two sections in one set, one of which exists as a heading whose list ends the note: its entry is written at the
  end, and the place of the other one (after the last line) would now take it in. The sections of a set get one place
  together, so none of them gets an anchor. The one whose heading exists needs none; the other one is reported by Hashi.
  The heading can be a small one at the very end (`### Sleep` as the last line). It can also be the MOC's title:
  `# Sleep` and nothing else, or `# Sleep` and a list, with the sections Sleep, then Food. Hashi takes the title for
  the section Sleep and writes its entry below the title or the list; `## Food` after the last line would stand above
  that entry and take it. The other order of the ids would work (Food, then Sleep: both after the last line), but the
  builder numbers the entries before any MOC is read. With a text below the title (`# Sleep`, a blank line, `text`) both
  have a place: the entry of Sleep stays right below the title, and Food goes after the text.
- An entry that fails in Hashi (its note was not filed) leaves the note as it was. The places were checked for the whole
  set. Sections of one name share one anchor, so the next entry writes the heading at the same place.
