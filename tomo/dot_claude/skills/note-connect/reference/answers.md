# Note Connect — Answers
# version: 0.1.6

The Rules of `SKILL.md` apply here too.

## Notices of step 3

Keep a hint for each of these:
- notice `exclude-note`: the tag `MiYo/Tomo/exclude/note` only keeps the note out of `/moc-propose`; connecting goes on.
- notice `set-unreadable`: the set at `path` could not be read, so it may change this note too.
- `tags_left_out` `no-prefixes`: no tags are proposed, since no tag prefixes are configured.
- `tags_left_out` `no-proposable-prefix`: no tags are proposed, since Tomo may propose none of the configured prefixes.
- notice `links-unknown`: keep no hint; the list says it.

## Refusals of step 3

- `in-inbox`: the note is in the inbox; `/inbox` connects such notes when it files them.
- `review-note`: the note is maintained by `/review`; changes to it go through `/review`.
- `no-moc-list`: Tomo has no list of the vault's MOCs yet; run `/explore-vault` first.
- `unreadable`: the note may not exist, or the Kado key may lack access to it.

## Findings

Each finding names its `check`, the place in `picks.json` (`item`, counted from 0) or the MOC, and what to do (`detail`).

Correct these yourself as `detail` says, without asking:
- `picks-missing`, `picks-not-json`, `picks-too-large`, `wrong-type`, `missing-key`, `unknown-key`, `duplicate`, `reason-missing`
- `parent-fits-with-moc`, `no-parent-to-fit`, `runners-up-too-many`, `section-place`, `related-too-many`, `related-not-candidate`, `tag-not-proposable`
- `section-missing`: add its row as in step 4; run `look` again when you do not know the headings of that MOC.

These depend on who chose the value:
- `moc-unknown`, `moc-is-note`, `moc-below-note`, `moc-excluded`, `moc-unreadable`: for a MOC Tomo picked, take the next one that fits and choose its section and the related notes again as in step 4, or take `"moc": null` with the hint on `/moc-propose` when none fits. When the user saw the lost MOC in a list, keep a hint that names it, says its sentence below and names what takes its place. For a MOC of the user, say its sentence below and ask for another MOC, or `0 No MOC`. No MOC: `"moc": null`. When the finding is about a row of `runners_up` or `sections`, take that row out.
- `heading-unknown`: run `look` again and take a heading that is there now. When the user named the heading, say that the MOC does not have it, print its headings as a numbered list and ask for one of them, the name of a new section, or `0 Let Tomo choose`. Let Tomo choose: take the place as in step 4.
- `related-not-found`: take out a note Tomo picked. For a note of the user, say that no note has this path and ask which one is meant, or `0 Leave it out`.
- `tag-invalid`: correct or take out a tag Tomo picked. For a tag of the user, say that Obsidian does not read it as one tag and ask for another, or `0 Leave it out`.
- `tag-unknown`: take out a tag Tomo picked. For a tag of the user, say that its fixed list does not hold this value and ask once `1 Use it anyway · 2 Leave it out`. Use it anyway: add `"confirmed": true` to its row.
- Leave it out: take its row out.

Ask the user for these:
- `place-heading-unknown`: say that the note does not have this heading, or has it twice. Take that answer out of `place_heading` and run `propose`; it asks for the heading again.
- `replaces-missing`, `replaces-unknown`: when the user has said which parent goes, write its number as `"replaces"`. Otherwise do as "One parent only" below says.

These are about the words of `choose`, answered in step 6:
- `choice-malformed`, `number-unknown`, `number-twice`, `choice-unknown`

## One parent only

Say that the settings allow one parent only. Print the current parents, numbered in the order in which they stand in the note, and ask which one the new MOC replaces, or `0 No new parent`. Name both consequences: that parent goes, or all stay and the new MOC is not added.
- After the finding `replaces-missing` or `replaces-unknown`: write the number as `"replaces"`. No new parent: `"moc": null`, `"current_parent_fits": true`, and the related notes picked again as in step 4.
- In a list: choose `replace:<n>` with this number. No new parent: `keep`.

## New content

To take, drop, keep or replace an item of the list, use the choices of step 6 only. For anything else change only what the user asked for in `picks.json` and keep every other row, also that of a MOC that is not chosen any more. Read the file first when it is there, and `note.md` when you have not read it in this session. Write `"by": "user"` in each row of `related` and `tags` the user asked for; it needs no `reason`.

To find a note the user names, run `find` and ask as in step 2, with two differences: the path goes where the case below says, never to step 3, and the last option is `0 Leave it out` in place of Abort. When nothing was found, ask for another name or `0 Leave it out`. Leave it out: change nothing for this wish, keep the run and everything else, and go on; when a list was shown before, run `propose` and show it again.

A MOC the user names goes by the MOC names; load them as in step 4. When exactly one of them is what the user said, also when only a marker such as "(MOC)" is missing, it is that one: take it without asking.

- An old parent is to stay or to go, and the note has none: keep a hint that says so, and choose as if this had not been asked.
- Two or more MOCs the note is to go into, also when one of them is in the list: say that one run takes one of them, and that another `/connect` can take the next one once this set is applied, as a further parent only when the settings allow several. Ask which one to take now, and go on with that one as below. Never put the others into `runners_up`.
- One MOC, by name or by path, and it is the one the item Parent is for, also when it is not taken: only a choice of step 6.
- Another MOC the user names: `look` with its name; the answer has the current parents too. When it is `moc-unknown`, find the note, then run `python3 scripts/connect-instructions.py look --stem <stem> --moc-path='<path>'`. For any other problem, say its sentence and ask for another MOC, or `0 Leave it out`. Then set `moc` with the `name` of the answer, without a `reason`, `"moc_by": "user"`, `"current_parent_fits": false` and `"runners_up": []`. Give it a row in `sections`, unless it lists the note already. Run `candidates` for it, and pick the related notes that are not by the user again, all as in step 4. When the user wants no related notes, pick none. Keep a hint that names each related note that goes from the list by this and that the user had not dropped.
- No MOC is named, but a new parent is wanted: the old one is to go, a further one is to come beside it, or the one in the list does not suit. Choose one as in step 4 that is no parent of the note, and enter it like one the user names, but with `"moc_by": "tomo"` and a `reason`.
- No new parent is wanted, or only that the old one stays: in a list a choice of step 6. Before there is a list, run `look` without `--moc` and write `"moc": null`, and `"current_parent_fits": true` when the note has a parent.
- Which old parent stays beside a new one, or goes for it: a choice of step 6, made once the list is there.
- The entry is to go into the MOC of another parent the note has: enter that MOC like one the user names. No parent changes.
- An entry in a MOC that is no parent and is not to become one: when the note has no parent, take the entry and drop the parent in step 6. Otherwise this cannot be made: the entry goes into the MOC of a parent.
- Another place in the MOC: change its row in `sections`; take the heading from `look`, or a new section with the name the user gives.
- Another place for a new line in the note: write the heading into `place_heading` as `note.md` has it, without `#`. When the list shows another place all the same, the note or the settings have one for it already.
- A related note: find it, then add its path to `related`.
- A tag: add it to `tags` as the user typed it, without `#`.
- No related notes, or no tags: `[]` before there is a list. In a list drop each of them in step 6.

## Stopped deliveries

- `set-gone`: say that the instruction set was in the inbox and is gone, probably applied or removed, and that this run cannot be completed. Ask `1 Drop · 2 Keep for later`.
- `failed`: say which file failed (`step`: the instruction set or the readable file). First match wins:
  - `problem` `set-invalid`: say that this is a fault in Tomo, that nothing was written and that trying again does not help. Ask `1 Drop · 2 Keep for later`.
  - `frozen` false: say that nothing was written and that the list is kept as approved. Ask `1 Try again · 2 Keep for later · 3 Drop`.
  - `frozen` true: say that a file is or may be in the inbox and that the run can no longer be changed. Say what Try again does, as for Finish in step 1. Ask `1 Try again · 2 Keep for later · 3 Drop`.
- `exists`: say that `exists_path` is in the inbox already and that nothing was overwritten.
  - `frozen` false: ask `1 Use another name · 2 Abort`. Use another name: run `python3 scripts/connect-instructions.py deliver --stem <stem> --restem` and answer it as step 7.
  - `frozen` true: say that the user has to rename or remove that file first. Ask `1 Try again · 2 Keep for later · 3 Drop`.

Try again: run `deliver` again.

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
