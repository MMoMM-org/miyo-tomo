# WHY: lib/connect_now.py

> Rationale for decisions in `tomo/scripts/lib/connect_now.py` (spec 053 T3.3, ADR-2, ADR-6).
> Reads `picks.json` and everything Kado has to say about it, before the list is built.

## WHY One Reading for Every List

`propose`, `choose` and `deliver` compare lists with each other. When two of them read in different ways, an item
could look changed although nothing happened in the vault, or the other way round. So there is one function for the
reading, and the decisions stay in `lib/connect_items.py`.

## WHY the Note Is Read Again Each Time

The run can be days old. The list shows old values, and they have to be the ones that stand there now. `note.md` is what
the model judged by; it is not used here.

## WHY the Name Count of the Note Is the Stored One

It decides whether the entry needs the path of the note. `new` has asked for it, and the limit of 40 calls until the list
leaves no room to ask twice.

`deliver` asks again. A note of the same name may have been created since, and then `[[Name]]` in the MOC could lead to
that one. The limit is for the calls until the list, so there is room. The new count is stored when the list is shown again
(`connect_read.remember_count`): with the old one the next `choose` would show the short link, and `deliver` would stop at it
once more.

## WHY a Broken `picks.json` Is a Finding

The model writes this file, so the model can correct it. Exit 2 would end the run for a missing comma. The three
findings `picks-missing`, `picks-not-json` and `picks-too-large` say what to do, as all others do. They come before any
call to Kado: a file that says nothing asks for nothing.

The limit is far above a real file (under 2 KB). It stops a file that was filled by mistake, and every path in it that
Kado would be asked about.

Value and hash come from one read, so the hash that is recorded is that of the picks the list was built from.

## WHY Notes of the User Are Looked Up and Candidates Are Not

A candidate was read through Kado in this run. A path the user typed was not, so a link to it could lead nowhere. The
frontmatter is asked for, because it is the smallest answer that proves the note is there.

A candidate can be deleted later. `deliver` has to look for that before it writes (`Offer.gone`). `propose` and `choose` ask
only for those the last list showed as gone: otherwise the item would be possible again in the next list, and blocked in the
one after. That is at most three calls, and none before the first delivery, so the limit of 40 holds.

## WHY `connect_moc.shown` Decides What "Not There" Means

A note outside the key's access and a note that does not exist are the same to the user: Kado does not show it. A server
that is not there is something else. It would make every note "not found", so it is raised.
