# WHY: lib/render_log_line.py

> Rationale for decisions in `tomo/scripts/lib/render_log_line.py` (spec 052 T4.5, PRD F2-AC1).
> The line a user adds to a daily log, and where.

## WHY the Finished Line

The set holds the bare text, and Hashi writes `- 06:00: Slept`. The file showed `> Slept` under "Content to add" and, for a
link, `- [[Dreams]]` without its time. A user who took that by its word wrote a line without a bullet or a time, in every
file with a log entry. Hashi also compares whole lines: run later over the same set, it added its own line below.

## WHY the Place Is Spelled Out

"In chronological order" leaves open what counts as a time and what happens without one. The sentence says what
`logPosition.ts` does: below the last entry up to that time, below the heading when all are later, at the end when none
begins with a time. "Before the first line" is right below the heading, also when an empty line follows it.

## WHY Not Exactly What Hashi Writes in One Case

An entry can have lines of its own below it:

```markdown
- 05:00: up
  - early
- 08:00: work
```

Hashi puts `- 06:00: Slept` right below `- 05:00: up`, and `- early` then belongs to the new entry. The file sends the user
below the indented lines. To split an entry is a fault, and the file must not ask for it.

## Known Limits

- With an empty line before the next heading, Hashi writes the last entry in its place. By hand the empty line stays.
- A log that is a callout of that title: Hashi writes the bare line behind it. The file knows a heading only, so the user
  finds no place and leaves the step undone.
