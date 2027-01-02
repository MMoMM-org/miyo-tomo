# WHY: lib/connect_picks.py

> Rationale for decisions in `tomo/scripts/lib/connect_picks.py` (spec 053 T2.4, ADR-2).
> Reads `picks.json`, the file in which the model says what fits, and says what has to be corrected in it.

## WHY a File of Its Own

`connect_build` needs picks it can trust. A model writes them, so anything can be in there. The check of their form is
long, has nothing to do with the note, and is tested without one. Findings that need the note (a section for the current
parent, the heading for a new line) come from `connect_build`.

## WHY Findings and No Exceptions

The model rewrites `picks.json` from the findings. So all of them are reported at once, each with the place in the file
and what to do there. `detail` is a fixed text per check: nothing from the note or from the file gets into it. `item`
names the place in the file, or the MOC whose section is missing.

An unknown key is a finding too. A misspelled `confirmd` would otherwise be ignored, and the model would try again
without learning why.

## WHY `by` Has No Default

It decides which rules apply. A missing `by` read as `user` would open every tag prefix; read as `tomo` it would refuse
what the user asked for, with a misleading reason.

## WHY a Reason Is Asked for Only From Tomo

The user sees why Tomo proposes something. What the user asked for needs no reason.

## WHY a User's Note Must Be in `Offer.notes`

Tomo may only propose candidates, and those were read in this run. The user may name any note. The caller looks up what
`user_paths` lists and passes the paths Kado knows. The spelling of
the path is Kado's, not the one in the file.

## WHY the Caller Says Which Candidates Are Gone (v0.2.0)

A candidate was read when `candidates.md` was written. Until the delivery the user can delete it, and the link would lead
nowhere. So the caller looks up what `tomo_paths` lists once more and names the ones Kado no longer shows in
`Offer.gone`. Nothing here can find that out: a caller that leaves `gone` empty says that all of them are there.

## WHY a Reason Loses Invisible Characters

It is shown in the terminal. An escape character could change what the user sees of the list, and a direction mark could
turn a line around.

## WHY Some Findings Do Not Count at Delivery

`picks.json` does not change between the proposal and the delivery, but the vault does. The checks in `MAY_CHANGE` can
then fail for a file that was right when it was shown. There the item is blocked and shown again, instead of a demand
to correct a file nobody touched.

## WHY a Runner-up Is Followed Through the Inventory

It is shown by name, so it must not be the note or a MOC below it either (F2-AC6). `look` may not have read it, so only
the inventory is asked. When the user picks it, it is read.

## WHY a Pick From an Earlier Section Is No Finding

After a change of the MOC the old picks still stand in the file, and the new `candidates.md` no longer has them.
`Offer.from_moc` remembers where they came from, and `connect_build` leaves them out (F2-AC9).

## WHY Text Must Be Writable as UTF-8

JSON can hold half of a character pair (`"\ud800"`). Writing it into `items.json` would end in an error later.
