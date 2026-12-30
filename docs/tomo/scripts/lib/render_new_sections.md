# WHY: lib/render_new_sections.py

> Rationale for decisions in `tomo/scripts/lib/render_new_sections.py` (spec 052 T3.5, ADR-4, PRD F5-AC4).
> The readable view of the MOC entries that belong to one new section.

## WHY One Heading for the Section

Each entry is an action of its own and could describe the heading itself. By hand that reads as if the heading had to
be written once per note. So the place is described once, and each entry only gives its line.

## WHY the Entries Keep Heading and Checkbox

Hashi ticks an applied action between `### <id>` and the next heading of level three or deeper
(`peerCheckboxSync.ts`). The section's heading is therefore of level three as well, stands before the first entry and
has no checkbox: one there would be ticked for nothing, or for the wrong action.

## WHY Both Cases Are Described

Tomo does not look whether the heading exists. Hashi looks when it writes, and an earlier entry or the user can have
written it by then. A user who works by hand has to look too.

## WHY a Block Is Named by Its First and Last Line

A `block` anchor names the end of the MOC by as many of its lines as Hashi needs (`new_section_place`). A user needs no
such count, but wants to know which lines are meant. So the file names the first and the last of them. Several lines do
not fit into the one code span that names every other anchor.

Since v0.3.0 an entry without a section can have a `block` anchor too (`moc_entry_place`), so `end_of_moc` gives
`render_md` the same words.

## WHY the Lines Are Named and Not the End (v0.4.0)

Until v0.3.0 the file said "the last lines of the MOC" for a section, and "go to its end" for an entry without one.
Both were true for the MOC as Tomo read it, and wrong for the user's second step. Hashi finds an anchor again in the
note the earlier entries left and writes right at it. So of two things written after one line, the later one stands
above the earlier one. A user who takes "the end" by its word puts it below:

- `# N` with a section entry and an ordinary one. The section is written first. "Go to its end" then puts the ordinary
  entry under `## Sleep`; Hashi puts it between the title and the section.
- Two sections after one end: by hand Sleep, then Food; Hashi writes Food above Sleep.
- An entry of an extended MOC or a second ordinary entry at the same end: the same, in the order of the lines.

So the words are now:

- for a `block` anchor: "the line `# N` that ended the MOC before the steps in this file added anything to it", or "the
  lines `a` to `b` that ended" it. The user finds the lines, and knows that what the set wrote below them does not count.
- after any place with the placement `after`, for a section: "above anything earlier steps have already added there".
- for an entry without a section at a `line` or `block` anchor (`entry_at_lines`): "Open the MOC and find that line,
  then add the line below immediately after it, above anything earlier steps have already added there."

The words are those of v0.5.0. Until then they were "before this set" and "this set has already added", and nobody but
Tomo and Hashi calls the file a set. WHY not "before the steps above" for the end of the MOC: one of these steps can
create the MOC, so there was none before them.

WHY not for `before`: Hashi writes right before the anchor, so the later one stands below the earlier one, which is
what "immediately before" says to a user who works from the top.

Since v0.6.0 an entry before its lines has a sentence too. There was none, and "placement: before" was all the user
had to go by.

WHY not for an entry after a callout or a heading: "find that callout, then add the line below immediately after it"
names one place however much stands below it. Two such entries end up in the reverse order with Hashi and may not by
hand; no entry changes its heading by it. The sentence is in two golden files and in the pictures of the docs, and was
left as it is.

`tests/test_052_moc_entries_by_hand.py` follows the file by its words (`by_hand`) and compares with what Hashi makes of
the MOC, for sets from the real builder. Its reader knows no sentence about "the end" or "the last line", so such a
sentence fails there.

## WHY a Section Can Be Skipped (v0.6.0)

Every entry waits for its note, and the entries come below the text that introduces the section. Followed from the top,
the heading was written before the user read that none of its notes could be filed. Hashi writes the heading with the
first entry, so without one there is none.

## WHICH Entries Belong Together

Those Hashi puts under one heading: same MOC, same text without closing `#`, trimmed and in lower case. The first one
gives the spelling and the place, because in Hashi it writes the heading. Entries move up to the first of their
section; everything else keeps its order.

## WHY the Indented Lines Below an Item Are Named (v0.5.0)

An entry for a heading that exists goes after its last list item. Taken by its word, that is right below the item's
first line, and the item's own continuation (`  more about it`) would then belong to the new entry. Hashi
(`sectionPlacement.ts`) goes on over the indented lines that follow without a blank line, so the sentence says so.

Known limit: the file puts the entries of a section together, while Hashi runs them by id. When the MOC has the heading
`## Sleep`, nothing but an indented text right below it, and ends there, two entries for Sleep and one for a new section
come out in another order by hand: the new heading goes between that text and the second entry. Nothing is lost, but
that entry stands under the other heading.

Known limit: Hashi takes an indented code block below an item for code and puts the entry between the two. The user puts
it below the code block, which is the better place.

## WHY Note Text Goes Through `code_span` (v0.5.0)

A line such as ``- run `make` `` between two single backticks ends the span at the first backtick of the text, and the
user reads another line than the one to look for or to add.

## WHY a New MOC Names Its Notes From the Set (v0.5.0)

`supporting_items` of a `create_moc` has two forms. From `/inbox` it holds the ids of suggestions (`S01, S02`), which
say nothing to a reader, and one of these notes may not be filed. So `supporting_items_lines` names the notes that the
set really enters into this MOC, and only for them it promises a step. From `/moc-propose` it holds names, and
the template writes their links into the MOC (`{{children}}`): the names are listed without a promise. Until then the
file printed the value as it was, a Python list for the second form, and promised a `link_to_moc` action for each.

The function stands here because it is about the MOC entries of the readable file, and `render_md.py` only gets calls.
