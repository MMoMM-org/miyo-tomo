# WHY: lib/connect_set.py

> Rationale for decisions in `tomo/scripts/lib/connect_set.py` (spec 053 T3.1, F7-AC1, F8-AC1, F8-AC8, F5-AC7).
> Makes the two inbox files of one `/connect` run, and the list the user approves.

## WHY It Only Adds Ids

`connect_items.deliver` compares what was shown with what is there now, and answers `ready` with the actions. Each was
built from the same reading. A second look at items or choices here could come to another result than the list the user
approved. So the set takes the actions as they are and in their order.

The builders leave the id empty, because they do not know which items are taken in the end. The order says the rest:
Hashi runs inserts of one kind by number and writes each directly below the heading. With both relationships under one
heading the related line comes first, so `up::` ends above it. An action that has an id already comes from somewhere else
and is refused: renumbering it would break whatever refers to that id.

## WHY the Envelope and the Readable File Come From `amend_set`

They are the same but for the actions and one line of text. `amend_set.set_document` and `render_readable` take both.
The readable file has `sources: []`: Hashi offers sources for clean-up, and neither the note nor the MOC may be
among them (F8-AC8).

The set is not checked here. `staged_delivery` asks `set_check` before it uploads, and the command asks before it
stores `payloads.json`.

## WHY Every Value Is a Code Span

The list holds text from notes (lines, headings, tags, names) and reasons by a model that has read notes. Such a text
could look like another item, a choice or the end of the list, and the user would approve something else. So each of them
stands in a code span, longer than any backticks in it, and never starts a line. A line end becomes two spans. Control
and invisible characters become `�`: a right-to-left mark could turn a line around. A tab becomes a space, because lists
in notes are indented with it. The two joiners U+200C and U+200D stay: some languages and emoji need them.

The words outside the spans come from this file only.

## WHY the Numbers Are Not a Markdown List

Markdown counts a list on its own: the items 1, 2 and 5 are drawn as 1, 2 and 3. The user answers with these numbers,
and a wrong one drops another item. So a number is bold text, followed by its lines as bullets.

## WHY Dropped, Kept and Blocked Items Are Shown in Full

The user may take them back (F7-AC3), and needs the value for that. Their line says "nothing changes", and the value is
called `proposed` instead of `new`. A kept parent says `new: unchanged`, because its old and new value are the same. What a
blocked item lacks is said in words, not as an identifier.

An item that is done has no value to take back, so only what is there is shown. When its MOC is lost later, it is
blocked but still has no choice. It then says that it is not possible, and shows no value either.

A related note and a tag show the value that is added, not the whole line: several of them share one line. So the list
says that the value is added, or it would read as if it replaced the old one.

## WHY an Item Says Where a New Line Goes

With nothing there, `now: nothing` does not say where the line will stand. That can be the frontmatter, the callout or
the heading the user named, perhaps days before in a run that is resumed.

## WHY Neighbours Are Cut and Values Are Not

The line above or below an entry only shows the place, and can be a whole paragraph. What is written or taken out is
approved, so it is never cut.

## WHY a User's Own Pick Has No Reason

Tomo did not choose it. A reason the model adds would sound like one, so `by_user` of the item decides and not whether a
reason is there (F7-AC1).

## WHY the Comment Notice Depends on the Items

Obsidian drops all comments of the frontmatter when a property is changed through its API. That happens only when an item
that changes a property is taken, so the notice comes and goes with the choices (F5-AC7).

## WHY `not known` Instead of `nothing` (v0.2.0)

A property that is not indexed yet, broken YAML or a doubled key leave the old value empty, although the note may hold
one. "Nothing" would tell the user that the note has no parent. So `nothing` stands only where the place was read: in an
item that is not blocked, or one whose cause lies in the new value. Every other cause, also one that comes later, says
`not known`.

## WHY Odd Current Parents Have a Line of Their Own (v0.2.0)

A current parent can be no MOC, or a link to a note that is not found. The user should know before choosing between add
and replace. The reason cannot carry it: it is the model's text, and a user's own pick has none. The line says that Tomo
finds no note, not that none exists, because an empty answer of Kado does not prove that. Without any answer
(`links-unknown`) the parent is called unknown (v0.3.0).

## WHY a Kept Parent Is Worded Differently (v0.4.2)

The item is about the MOC that was picked, and `keep` is about the parent that is there. "Parent `Cooking (MOC)` · keep"
read as if Cooking stayed. So the title says first that the current parent stays, and then that the picked MOC is not
taken. A reason of Tomo speaks for the picked MOC, and names it: the user needs it to decide on a replacement.

"You asked for it" is left out for an item that is kept or dropped. Below such a title it reads as the reason for leaving
things as they are.
