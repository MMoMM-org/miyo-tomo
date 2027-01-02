# WHY: lib/connect_delivery.py

> Rationale for decisions in `tomo/scripts/lib/connect_delivery.py` (spec 053 T3.4, ADR-6, ADR-11, F8-AC7, F9-AC3, F9-AC4).
> Writes the two inbox files of one `/connect` run, finishes a delivery that stopped, and says what reached the inbox.

## WHY It Stands Beside `staged_delivery`

`lib/staged_delivery.py` knows one file at a time and serves four commands. This module knows the run of `/connect`: what
is stored before the first write, what a set that is gone means, and what the answer says. Whether the list still holds is
decided before, in `lib/connect_items.py`.

## WHY the Set Is Checked Before `payloads.json` Is Stored

A stored set is delivered as it is, later and without any question. One that Hashi would refuse must not get there. So a
refused set leaves the run as it was, and a repaired Tomo builds it again.

The answer names this case (`problem: set-invalid`). The other failures pass when Kado answers again. This one comes back every
time, so "try again" would be wrong advice, and the details stand on stderr only.

## WHY Both Names Are Asked Before the First Write

"If the name is taken, nothing is written" holds for both files. If only the second name were taken and the set were
written first, the run would be frozen with a name that can never be used. So both are looked at, then both are written.

## WHY a Name That Cannot Be Checked Freezes Nothing

Nothing was sent yet, so nothing can have landed. The shared loop marks a step as failed in that case, and that freezes
the run: the user could no longer change the list, although the inbox is empty. So here the question is asked without a
mark. It is still answered with `failed` and the stem, because after `--restem` the caller needs the new one.

## WHY a Set That Is Gone Ends the Delivery (ADR-11)

The set was in the inbox, and now it is not. The user has applied it and cleaned up, or deleted it. Tomo cannot tell, and
a second set next to an applied one would be wrong. The readable file is not written either: it would describe a set that
is not there.

It is different when the first upload failed and no file is there. Then nothing of this run is in the vault. The run is
opened again and compared like any other, with the choices of the user.

## WHY the Answer Is Stored With the Two Texts

A delivery can be finished days later. By then the list may be damaged and the old MOC may have changed, and a frozen run
is not built again. What is said about the set has to belong to the set, so it is stored in the same file and in the same
move.

## WHY the Answer Names Items and Not Lines

A parent line can hold other text of the note, and that stays off stdout. The MOC, the linked note and the tag are enough to
name each change in one line. The full lines stand in the readable file.

One field is text of the note all the same: `replaces` holds what stands inside the old link, with its heading and display
text. The user has to know which link goes. Links may stand on stdout (CON-5), and the privacy test names this field.

## WHY the Old MOC Is Named Only When Kado Is Certain

The user is told to clean up there. Without an answer about the links of that MOC the advice could be wrong.

So a missing `old_moc_lists` has two meanings: the old MOC does not list the note, or nobody could tell. Nothing may be
concluded from it, least of all that the old MOC is clean.

## WHY `already_applied`

The set can land while its answer is lost, and the user can apply it before the delivery is finished. "Apply it in Hashi"
would then send the user to a set in which nothing is left to do. The files are named all the same, because they are there.

## WHY `reached` Asks Kado

A failed upload may have arrived. Only Kado can tell, and a file that is in the inbox has to be named when the run is
dropped. Without an answer it raises. `deliver --restem` stops there, because a second set could follow. `drop` goes on and
says that nobody can tell.
