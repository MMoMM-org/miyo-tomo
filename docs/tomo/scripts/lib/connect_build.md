# WHY: lib/connect_build.py

> Rationale for decisions in `tomo/scripts/lib/connect_build.py` (spec 053 T2.4, ADR-3, ADR-5, ADR-6).
> Makes the items of one list, and their actions, from the picks and from what was just read.

## WHY Items and Actions Are Made Together

Whether an item can be done is known only when its action was built. An item without an action, or whose builder names a
cause, is blocked and never counts as delivered. The actions that were built for the list are the ones that are
delivered, so nothing is decided twice. They carry an empty id: `connect_set` gives the ids in the order they stand in.

That order matters in one case. When both relationship lines go below one heading, the related line comes first, because
Hashi writes each directly below the heading.

## WHY a Blocked Item Keeps Its Choices

A cause often belongs to one choice. With a parent of the same name in another folder, add is not possible, but replace
is. Without the choices the user could not get there.

## WHY a Parent's Number Is Followed by Its Link

`replace:1` means the parent the user saw as number 1. When the line is sorted anew in Obsidian, number 1 is another
one, and the wrong parent would go. So the item stores its parents. Later the same link is looked up, and the choice
gets its new number. When that link is gone, nothing else is replaced: the choice becomes add or keep.

When the kind of choices changes, the meaning stays: take and add are the same wish, and so are drop and keep. So an item
that stays in the list for the same MOC does not go back to the preset. It starts there again when it left the list and
comes back, when it was done and is open again, and when its MOC is another one: nobody has chosen for that state yet.

## WHY the Entry Keeps Its MOC While It Can

With keep, the entry goes into the first current parent that does not list the note. If the user adds the note there by
hand, or adds another parent in front, the "first" one would be another MOC, with a section nobody approved. So the MOC
of the earlier entry stays as long as it is a current parent.

A MOC whose links Kado does not know is only taken when no other parent is certain. Then the entry is blocked with that
cause.

## WHY Sections Are Asked for in Advance

A later `choose` can move the entry to another MOC, and the model does not run in between. So every MOC the entry can
come to needs a section in the picks. A MOC that lists the note already needs none.

## WHY Tags and Related Notes Are Added One by One

They form one action. If one of them cannot be written, the whole action would fail, and with it all others. So each is
tried alone, and then together with the ones taken before it. Only the one that does not fit is blocked.

## WHY Something That Is There Is Left Out or Done

On the first list it is left out, with a note. When the user has seen the item before, it stays as done: an item that
vanishes would leave a gap in the numbers that nobody explains.

A tag in a property that is not certain is not "there": Obsidian does not read the old `tag`, so the user has to hear the
cause. A tag in the text counts in any case.

## WHY a Blocked Place Is Named Without an Item (v0.2.0)

With "the current parent fits" there is no parent item, but the parent may stand in the text and as a property. The user
has to learn that (F6-AC4). So the cause becomes a note, with the links there. `no-place` is left out: the note simply has
no such line, and none was wanted.

## WHY One Related Note Only, Where the Configuration Allows One

With `multi: false` the line takes one link. What the user asked for goes first. On a filled line there is nothing to
propose. An item that was shown before stays and is blocked.

The MOC chosen as the new parent cannot be a related note too. It is left out even if it was shown before, and also while
the parent is set to keep or drop: a later `choose` could make it both. With keep or drop it does not become a parent, so
the cause is `related-is-chosen-moc`. `related-is-parent` is said only of a note that is a parent already.

A note that cannot be written itself leaves the place to the next one. A dropped one does not: dropping an item must not
bring up another. When the place itself is at fault, the next one would fail just the same.

## WHY Related Picks of the Old MOC Go

A related note from a section was picked because it stands beside the new entry. With another MOC that reason is gone
(F2-AC9). Picks by the user and those found by a tag stay. Without a chosen MOC, the sections of the current parents count.

## WHY a MOC That Cannot Be Read Any More Blocks Its Items

Between the list and the delivery a MOC can be deleted, or be moved below the note. A parent link to it would be wrong,
although the parent line itself did not change. Both items are blocked with the answer of `look`.

## WHY the Basis Is Hashed

It is stored in the stage and holds lines and headings. Only whether it is the same matters. `place` names the kind of
place, never its text.

## WHY an Item Holds `by_user` and `heading` (v0.3.0)

The list says "you asked for it" for a user's own pick, and where a new line goes. A reason alone does not tell who
picked, because the model may give one for a user's pick too. And the basis names only the kind of place, never its text.

## WHY `links-unknown` Is a Note of the List (v0.4.0)

When Kado gives no links for the note, no parent has a path. Each would look like a link that leads nowhere, and no entry
is proposed for it. That is wrong to say, because nobody knows. It is known only after a link was resolved, so the list
asks at the end. The note goes the way all notes go: into the view, the answer and the reasons of `nothing`.

## WHY `numbered_parents` Is Public

`new` shows the parents with numbers, and the model writes one of them as `replaces`. The list counts them again. Two ways
to count could name two parents, and the wrong one would be replaced.
