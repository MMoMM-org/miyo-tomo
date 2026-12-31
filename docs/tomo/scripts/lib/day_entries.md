# WHY: lib/day_entries.py

> Rationale for decisions in `tomo/scripts/lib/day_entries.py` (spec 052 T5.6).
> The module changes what the suggestions document says about an inbox note that also has entries for the day.

## The Decision Behind It

An accepted entry for the day deletes its inbox note, also when the note's own suggestion was declined or left open (owner,
2026-12-31, asked with the loss of the remaining text named). `Keep source files` keeps the note. What was wrong were the words: a weak
suggestion said "kept in inbox", and nothing said before the tick what an accepted entry does.

## WHY Once, Above the First Day

That is where the user decides about the entries. A sentence per entry would be read by nobody. Without a note that has both a
suggestion and an entry the lines are left out: the heading of the Delete boxes says it for a note that only feeds the day.

## WHY After the Daily Notes Were Read

A tracker the daily note already holds is told and not offered. A note with only such trackers has nothing to accept, so its words stay
as they were. That is known only after `annotate_daily_notes`, when the suggestions are rendered.

## WHY a `Keep source files` Box in a Weak Suggestion

It is the only way to keep the note, and a weak suggestion offered none. The parser reads the box in every suggestion. The tick also
holds when the note is then made from the companion document, or is not made at all (`suggestion-parser.md`, v0.54.3).

Only suggestions for a note of its own count. The reducer can also render other kinds, but the document gives those no number, so the parser
reads no box there. No analyst makes them today.

## WHY the Line About Links

An entry beside a full suggestion becomes a link to the note that is to be made. When no note is made from that suggestion the link is
still written, and leads nowhere. The set stays as it is; the user is told before the choice.

## Limit: Hashi's Editor

It shows none of these lines, because they are not in the JSON file. The skip in the set says what happens in both cases.
