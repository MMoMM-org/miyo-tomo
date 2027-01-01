# WHY: lib/relationship_producers.py

> Rationale for decisions in `tomo/scripts/lib/relationship_producers.py` (spec 052 T3.2, ADR-7).
> What new MOCs, extended MOCs and `/garden-audit` share when they change a relationship line.

## WHY the Configuration Is Filled Up Here

`relationship_lines.build` refuses a marker without a complete entry, because a guessed separator could damage a line.
Until now the producers used the profile's markers, so a vault without a `relationships` block would have lost every
change. What an entry leaves out, or gives as null, is therefore filled up: the profile's marker, several links, `, `.
This also covers an entry in the shape of the profiles' `relationship_defaults`, which has only `marker` and `format`.

It gets no position. ADR-7 inserts a missing line only at the *configured* place, and nobody configured one.

A marker that is there but blank, null or no text is not filled up: the user wrote something Tomo cannot use.
The change is left out as `relationship-not-configured`, reported under the profile's marker, so that the line has a
name in the report. An empty `marker` on the wire would make Hashi refuse the whole set.

## WHY One Marker for Both Lines Is No Configuration (v0.3.0)

With `up::` for the parent and for the peer, a new MOC took the place of the old parent, and the old parent counted as
kept: the peer line named it already, in the text before the change. It was lost, with no more than a silent
`no-change`. Tomo cannot tell which of the two the line is, so neither entry counts and the user is told.

The markers need not be equal for that. `find_line` takes a line that starts with the marker, after a callout prefix, an
indent and a bullet. So `up` finds the line of `up::`, and `- up::` is a line of `up::` too. The markers are therefore
compared with `find_line` itself, after the profile's marker has filled a gap: it can be the other one as well.

## WHY a Value of the Wrong Type Is Read Like This (v0.2.0)

- **`multi`** (`"no"`, `0`): any non-empty text counts as true in Python, so `multi: "no"` would have allowed several
  links. Only true, or `yes`, `true`, `on` as text, allows several. Everything else means one: a link too few is
  reported to the user, a link too many is not.
- **`separator`** (a number, a list): the usual `, `. It only stands between new links; what is on the line stays.

## WHY One Read per Note

A note can get two lines, and several MOCs or findings can ask for it. Two reads could see two states, and each action
would name a different one. It also keeps Kado's load at one read per note.

A failed read is None and stays None for the run. An empty text would look like "no line", and with a configured place
that becomes an insert into a note nobody has read.

## WHY Every Change Is Accounted For

`instructions-diff` compares what was approved with what is in the set. One action can now stand for several approved
changes. The first is answered by the action itself; if that is an insert or a property, a record says so. Every other
one is recorded as `merged` into it. A line that is already right is recorded as `no-change`; without that the check
could not tell it from a lost action.
