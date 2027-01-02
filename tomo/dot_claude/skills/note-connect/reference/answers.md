# Note Connect — Answers
# version: 0.1.0

The Rules of `SKILL.md` apply here too.

## Findings

Each finding names its `check`, the place in `picks.json` (`item`, counted from 0) or the MOC, and what to do (`detail`).

Correct these yourself as `detail` says, without asking:
- `picks-missing`, `picks-not-json`, `picks-too-large`, `wrong-type`, `missing-key`, `unknown-key`, `duplicate`, `reason-missing`
- `parent-fits-with-moc`, `no-parent-to-fit`, `runners-up-too-many`, `section-place`, `related-too-many`, `related-not-candidate`, `tag-not-proposable`
- `section-missing`: run `look` again when you do not know the headings of that MOC.

These depend on who chose the value:
- `moc-unknown`, `moc-is-note`, `moc-below-note`, `moc-excluded`, `moc-unreadable`: for a MOC Tomo picked, take the next one that fits and choose its section and the related notes again as in step 4, or take `"moc": null` with the hint on `/moc-propose` when none fits. For a MOC of the user, say its sentence below and ask for another MOC, or `0 No MOC`. When the finding is about a row of `runners_up` or `sections`, take that row out.
- `heading-unknown`: run `look` again and take a heading that is there now. When the user named the heading, say that the MOC does not have it, print its headings as a numbered list and ask for one of them or the name of a new section.
- `related-not-found`: take out a note Tomo picked. For a note of the user, say that no note has this path and ask which one is meant.
- `tag-invalid`: correct or take out a tag Tomo picked. For a tag of the user, say that Obsidian does not read it as one tag and ask for another.
- `tag-unknown`: take out a tag Tomo picked. For a tag of the user, say that its fixed list does not hold this value and ask once `1 Use it anyway · 2 Leave it out`. Use it anyway: add `"confirmed": true` to its row.

Ask the user for these:
- `place-heading-unknown`: say that the note does not have this heading, or has it twice. Take that answer out of `place_heading` and run `propose`; it asks for the heading again.
- `replaces-missing`, `replaces-unknown`: print the current parents, numbered in the order in which they stand in the note, and ask which one is replaced. Write the number as `"replaces"`.

These are about the words of `choose`, answered in step 6:
- `choice-malformed`, `number-unknown`, `number-twice`, `choice-unknown`

## Sentences

Say the sentence of a reason, a note or a MOC problem after the thing that `item` names; for `item` `parent` say the parents, for `peer` the related notes, each with their `links`.

- `already-listed`: the MOC lists the note already
- `already-there`: it is there already
- `parent-fits`: the current parent fits, so no other one is proposed
- `parent-there`: it is a parent of the note already
- `no-moc`: no MOC was chosen, so there is no new parent
- `related-there`: it is a related note already
- `related-is-note`: it is the note itself
- `related-is-parent`: it is a parent of the note
- `related-is-chosen-moc`: it is the MOC chosen as parent
- `related-one-only`: the configuration allows one related note only
- `related-from-other-moc`: it came from the section of another MOC
- `related-not-found`: no note has this path any more
- `tag-there`: the note has this tag already
- `links-unknown`: Kado does not know the links of this note, so Tomo cannot tell which notes its parents are, nor propose an entry in the MOC of one
- `two-places`: it stands in a line and in a property, and Tomo cannot tell which one counts
- `two-lines`: it stands in two lines, and Hashi would change the first one only
- `marker-unusual`: its line is written in a way Hashi does not find
- `no-place`: there is no place where it can go
- `needs-heading`: it needs a heading to go under
- `property-not-only-links`: its property holds something else than links
- `same-name`: another note of the same name is there, or it is not certain which note is meant
- `name-not-linkable`: the name of the note cannot be written as a link
- `link-not-there`: the link to take out is not there any more
- `note-unreadable`: the note could not be read
- `relationship-not-configured`: this relationship is not configured, or not in a way that can be used
- `line-without-link`: its line holds text and no link
- `line-unclear`: its line cannot be read for certain
- `line-outside-body`: its line stands in code, in a comment or in the frontmatter
- `no-certain-place`: there is no certain place for its line
- `property-exists`: a property of this name is there already
- `single-link-only`: the configuration allows one link only
- `no-change`: it would change nothing
- `frontmatter-unreadable`: the frontmatter cannot be read
- `not-indexed`: the frontmatter is not saved or not indexed by Obsidian yet; try again in a moment
- `two-keys`: the property stands there twice
- `other-value`: the property holds something else than text
- `single-value-only`: the configuration allows one value only
- `no-value`: there is no value to write
- `old-tag-property`: the note uses the property tag, which Obsidian no longer reads
- `two-tag-properties`: the note has the properties tag and tags
- `several-tags-in-one`: the property holds several tags in one text
- `moc-unknown`: the MOC is not known any more
- `moc-is-note`: the MOC is the note itself
- `moc-below-note`: the MOC lies below the note
- `moc-excluded`: the MOC is kept out by its tag
- `moc-unreadable`: the MOC cannot be read; it may be gone, or the Kado key may lack access
- `listing-unknown`: Kado does not know the links of the MOC, so it may list the note already
- `place-not-named`: no section was chosen
- `heading-unknown`: the heading is not in the MOC any more
