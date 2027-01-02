# WHY: lib/connect_check.py

> Rationale for decisions in `tomo/scripts/lib/connect_check.py` (spec 053 T2.1, F1-AC3 to F1-AC9).
> Finds the note the user names and decides whether `/connect` may work on it.

## WHY Another Name Search

`exact_stem_paths` and `note_named` answer "which note does this link mean". Here a person typed a name, so:

- A note spelled in another case is an exact hit too. It is listed after the one spelled the same way, never dropped:
  two notes that differ only in case are two notes, and only the user knows which one is meant.
- Names are compared with `nfc_lower`, the key `vault_paths` gives for names. `Straße` and `Strasse` stay two notes.
- A name with a folder (`Recipes/Okonomiyaki`) is compared with as many path parts as it has. This is how the user
  tells two notes of one name apart.

A link pasted from a note names that note, so brackets, heading and display text are dropped. Only inside `[[…]]`: in a
typed name `#` is a normal character (`C# notes`).

Partial hits are returned only when no name is exact. So `more` has one meaning, and the model gets no list it does not
need. The shortest names come first, because they are closest to what was typed and the list is cut after 20.

## WHY Up to Two Searches for One Name

Kado ignores case but compares characters as they are stored. macOS and some sync tools store `ü` as two characters.
A name that has such a second form is searched in both. A plain name costs one call.

Kado reads `*` and `?` as wildcards and then wants the whole file name. A question mark in a typed name would hide the
note. So only the longest piece without them goes to Kado, and the full name is compared here.

## WHY This Order of Checks

`in-inbox` and `no-moc-list` need no Kado call, so they come first. Then the note is read, because nothing else can be
said about a note that is out of sight. The marker comes before the waiting sets: a review is never connected, whatever
waits.

## WHY the MOC List Is Taken From `inventory`

`shared_ctx.mocs` leaves out excluded MOCs. A vault where every MOC is excluded has a list, and `/explore-vault` would
not change that. `no-moc-list` therefore looks at `inventory.mocs`, which holds all of them.

## WHY the Errors Are Split as in `/amend`

`amend_target.visible` holds the rule once: NOT_FOUND and a refusal by Kado mean "out of sight", everything else is
raised. A lost connection must never look like a missing note, a broken set or "nothing waits". A failed listing of the
inbox is raised in every case, because without it nobody knows what waits.

The frontmatter is read here as well. `new` needs it for the parents, and one place then maps both reads.

## WHY a Marker Anywhere in the Note Counts

`/review` also writes into sections of the user's own notes. A marker at the start of a line is its signature, and
`hashi_anchor.has_marker` is the test `/amend` uses for a section. A fenced marker counts too, as it does there.

## WHY These Fields Name a Waiting Change

`PATH_FIELDS` lists every field of the wire that holds the path of a note or file an action changes. A test walks both
schema files and fails on any field that is neither listed there nor named as "no path" in the test. The list is not
computed at run time: a field name does not tell reliably whether it is a path.

- Paths are compared with `nfc_lower` (v0.2.1), so a set for `Masse.md` does not wait for `Maße.md`. Only the inbox
  folder is checked with `path_key`.
- `source_inbox_item` only says where a note came from. The action does not touch that file.
- `skip` changes nothing, so its `source_path` does not count.
- `link_to_moc` may come without `target_moc_path`. Hashi then takes `target_moc` as a literal path and searches for
  nothing. The wire defines `target_moc` as a name, though, so both are compared: the path, because Hashi would write
  there, and the name, because the set was meant for a note of that name. In doubt Tomo asks once too often.

An action is finished when it is applied or dropped (`landed_set.is_finished`), the same rule as everywhere else. An
action Hashi withholds because of a dropped one has no mark and counts as waiting.

Sets in subfolders of the inbox count, because Hashi offers those too.

## WHY a Set That Cannot Be Read Is a Notice

It may hold a change to this note, but nobody can tell. Stopping would block `/connect` for every note because of one
damaged file; saying nothing would hide the risk. The notice carries the path and no content.

`despite_waiting` skips only the question. The sets are read again and the notices come again, because the first answer
showed the waiting sets alone.

## WHY `exclude/note` Is Only a Notice

Owner decision 2027-01-01: the tag keeps a note out of `/moc-propose`. The user named this note.

## WHY `read_target` Is Public (v0.4.0)

`propose` and `choose` read the note again. What counts as unreadable, and what a frontmatter without properties is, must be
the same there.

## WHY a Wrong Address of Kado Is Not `unreadable` (v0.3.0)

`amend_target.visible` takes every "not found" for the note. Here `connect_moc.shown` decides, and a missing endpoint is
raised.
