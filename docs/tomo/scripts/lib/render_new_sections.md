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

## WHY a Block Is Called the Last Lines

A `block` anchor names the end of the MOC by as many of its lines as Hashi needs (`new_section_place`). A user needs no
such count, but wants to know where the text ends. So the file says "the last lines of the MOC" with the first and the
last of them.

Since v0.3.0 an entry without a section can have a `block` anchor too (`moc_entry_place`), so `end_of_moc` gives
`render_md` the same words. Several lines do not fit into the one code span that names every other anchor.

## WHICH Entries Belong Together

Those Hashi puts under one heading: same MOC, same text without closing `#`, trimmed and in lower case. The first one
gives the spelling and the place, because in Hashi it writes the heading. Entries move up to the first of their
section; everything else keeps its order.
