# tomo-help.md (docs mirror of `tomo/dot_claude/commands/tomo-help.md`)

## WHY the /review Entry Says "Tomo's review section" (spec 046 T6.4, 0.2.25)

"A rerun replaces Tomo's section" could be read as covering the mapped sections too (the template headings the review
fills). A rerun replaces the "Tomo Review" section, and each mapped section gets only its own Tomo block replaced
(spec 046 F-sections: edits outside a block are kept). The line says so in one parenthesis.

## WHY /amend Is a Getting-Started Entry (spec 051 T4.2, 0.2.26)

`/amend` is the only way Tomo proposes a change to a note that is already filed, so a user who asks "how do I add
something to an existing note" must find it in the menu. It sits after `/review` because both deliver an instruction
set for Hashi. The topic entry names the two things users get wrong: Tomo changes nothing until the set is applied in
Hashi, and a section maintained by `/review` goes through `/review`. Adding it renumbered the menu items below it; no
step or test refers to an item by number.

## WHY the State Entries Name Hashi's Clean-Up (spec 052 T4.2, 0.2.27)

Three lines said that Hashi sets `applied` after the last `[x] Applied`. Hashi 0.36.0 writes that state in one place,
`src/executor/fullApplyCleanup.ts`: right before it moves a finished set to the trash, and only with **Clean up after
full apply** turned on (off by default). The boxes in the readable file are ticked by the user, or by Hashi for each
action it applied, and no program decides anything by them. With the old lines, a user who asked why a set stays
`pending-apply` was sent to look for a missing tick.

## WHY /connect Is a Getting-Started Entry (spec 053 T4.2, 0.2.28)

`/connect` is the only way to give a filed note its parent, related notes and tags. In the session behind #300, Tomo
recommended `/moc-propose check:moc-uplinks` for that, which looks for MOCs without a parent. The menu line and the topic
entry carry the words a user has for the task (`up::`, parent, related, tags, list a note in a MOC), and the entry says
what belongs to `/moc-propose` instead. It sits after `/amend`, the other change to a filed note. The menu items below it
moved by one; nothing refers to an item by number.
