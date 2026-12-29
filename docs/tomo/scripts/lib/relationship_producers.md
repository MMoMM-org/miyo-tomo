# WHY: lib/relationship_producers.py

> Rationale for decisions in `tomo/scripts/lib/relationship_producers.py` (spec 052 T3.2, ADR-7).
> What new MOCs, extended MOCs and `/garden-audit` share when they change a relationship line.

## WHY the Configuration Is Filled Up Here

`relationship_lines.build` refuses a marker without a complete entry, because a guessed separator could damage a line.
Until now the producers used the profile's markers, so a vault without a `relationships` block would have lost every
change. A missing `parent` or `peer` entry therefore gets the profile's marker, several links and `, `.

It gets no position. ADR-7 inserts a missing line only at the *configured* place, and nobody configured one.

An entry that is there but has a blank or missing marker is not filled up: the user wrote something Tomo cannot use.
The change is left out as `relationship-not-configured`, reported under the profile's marker, so that the line has a
name in the report. An empty `marker` on the wire would make Hashi refuse the whole set.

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
